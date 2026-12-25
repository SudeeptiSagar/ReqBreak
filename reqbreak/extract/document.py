"""Read a whole requirements document.

read_document: plain code. Finds every requirement sentence and every number in seconds.
improve_names: the local model then gives each number a better name and drops the ones that
are not about the system. People can already review while this runs.
"""
import json
import re
from collections import Counter
from io import BytesIO
from threading import Lock

import pypdfium2 as pdfium
import requests

from reqbreak.groups import by_meaning, by_section
from reqbreak.quality import is_requirement
from reqbreak.schema import Group, Requirement, Statement

from .model import OLLAMA_URL, ModelError, clean, suggest
from .names import guess_name
from .pdf import ExtractionError
from .quantities import find_quantities, quote_around
from .sentences import split_page

EMBEDDER = "all-minilm"
_PDF_LOCK = Lock()  # pdfium cannot run in two threads at once
_HEADING = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,2}){0,4})\.?\s+([A-Z][^\n]{2,70}?)\s*$")
_REF = re.compile(r"^[\s\[(\u2022\u00b7-]*((?:[A-Z][A-Za-z]{0,9}[-_ ]?){1,3}\d[\w.-]*|\d{1,2}(?:\.\d{1,3}){1,5})[\])]?[:.]?\s+(?=\S)")
_TAG = r"\[([A-Z][A-Za-z]{1,9}[-_ ]?\d[\w.-]*)\]"
_TAG_AFTER = re.compile(rf"(?:([.;:])\s*|[ \t]*){_TAG}\.?[ \t]*$", re.M)
_TAG_BEFORE = re.compile(rf"^[ \t]*{_TAG}[ \t]*\S", re.M)
_TAG_END = re.compile(rf"\s*{_TAG}\.$")
_DOC_NUMBER = re.compile(r"\b[A-Z]{2,}[ -]$")
_LEADERS = re.compile(r"\.{5,}|(?:\. ){4,}")


def _pages(source, cancelled, progress):
    pages = []
    with _PDF_LOCK:
        pdf = pdfium.PdfDocument(BytesIO(source))
        total = len(pdf)
    try:
        for i in range(total):
            if cancelled():
                break
            with _PDF_LOCK:
                page = pdf[i]
                text_page = page.get_textpage()
                text = text_page.get_text_range()
                text_page.close()
                page.close()
            pages.append(text)
            progress(i + 1, total)
    finally:
        with _PDF_LOCK:
            pdf.close()
    return pages


def without_headers(pages):
    """Remove lines that repeat at the top or bottom of many pages, such as titles and page numbers."""
    def shape(line):
        return re.sub(r"\d+", "#", " ".join(line.split()).lower())
    edges = Counter()
    split = [p.split("\n") for p in pages]
    def ends(lines):
        full = [i for i, line in enumerate(lines) if line.strip()]
        return set(full[:4] + full[-4:])
    for lines in split:
        edges.update({shape(lines[i]) for i in ends(lines) if not lines[i].lstrip()[:1].islower()})  # not a wrapped sentence
    often = {s for s, n in edges.items() if n >= max(4, 0.25 * len(pages))}
    return ["\n".join(line for i, line in enumerate(lines) if i not in ends(lines) or shape(line) not in often)
            for lines in split]


def _like_a_title(title):
    long = [w for w in title.split() if len(w) > 3]
    return len(title.split()) <= 3 or sum(w[0].isupper() for w in long) >= 0.6 * len(long)


def _headings(text, major=0):
    """[(position in the joined text, number, title)] for lines that look like numbered headings.

    major: the chapter reached so far. Chapters only count up, which rules out most numbered lists.
    """
    joined, found, at = " ".join(text.split()), [], 0
    for line in text.split("\n"):
        m = _HEADING.match(line)
        if not m or is_requirement(line) or _LEADERS.search(line) or re.search(r"\s\d+$", line):
            continue
        title = " ".join(m[2].split())
        chapter = int(m[1].split(".")[0])
        if (title.endswith((".", ",", ";", ":")) or len(title.split()) > 9 or not _like_a_title(title)
                or not major <= chapter <= (major + 2 if major else 4)):
            continue
        place = joined.find(" ".join(line.split()), at)
        if place >= 0:
            at, major = place + 1, chapter
            found.append((place, m[1], title))
    return joined, found


def _hold_tags(pages):
    """Some documents print the number after the requirement: "The system shall stop. [SSS036]".

    Glue each number to the sentence it belongs to, or the next sentence would get it.
    """
    after = sum(len(_TAG_AFTER.findall(p)) for p in pages)
    if after < 5 or after < 3 * sum(len(_TAG_BEFORE.findall(p)) for p in pages):
        return pages
    return [_TAG_AFTER.sub(lambda m: f"{m[1] or ''}[{m[2]}].", p) for p in pages]


def read_document(source, doc, first_statement=1, first_item=1, cancelled=lambda: False, progress=lambda n, total: None):
    """Read the bytes of a PDF. Returns the same as read_pages."""
    try:
        pages = _pages(source, cancelled, progress)
    except pdfium.PdfiumError as error:
        raise ExtractionError(f"Cannot open {doc}. It may be damaged or need a password.") from error
    if cancelled():
        return [], [], [], {}
    return read_pages(pages, doc, first_statement, first_item)


def read_pages(pages, doc, first_statement=1, first_item=1):
    """Take the text of each page, as PDFium gives it here or in the browser.

    Return (statements, items, sections, titles). sections has one (number, title) per statement.
    """
    pages = [re.sub(r"[\ufffe\u0002]\s*", "-", p).replace("\r\n", "\n").replace("\r", "\n") for p in pages]
    if not any(p.strip() for p in pages):
        raise ExtractionError(f"{doc} has no selectable text. Scanned PDFs are not supported.")

    statements, items, sections, titles, seen = [], [], [], {}, set()
    section = (None, None)
    for number, text in enumerate(_hold_tags(without_headers(pages)), 1):
        if _LEADERS.search(text) and len(_LEADERS.findall(text)) > 5:
            continue  # table of contents
        joined, headings = _headings(text, int(section[0].split(".")[0]) if section[0] else 0)
        titles.update({n: t for _, n, t in headings if n not in titles})
        at = 0
        for sentence in split_page(text):
            place = joined.find(sentence, at)
            place = at if place < 0 else place
            at = place + 1
            passed = [h for h in headings if h[0] < place + len(sentence)]
            here = [h for h in passed if h[0] <= place]
            if here:
                section = here[-1][1:]
            for start, n, title in passed[len(here) - 1 if here else 0:]:
                # A heading stuck to the front of its first sentence is not part of the requirement.
                if start < place - len(n) - 3:
                    continue
                stuck = re.match(rf"(?:{re.escape(n)}\.?\s+)?{re.escape(title)}\s+(?=\S)", sentence)
                if stuck:
                    sentence, section = sentence[stuck.end():], (n, title)
            tag = _TAG_END.search(sentence)
            if tag:
                sentence = sentence[:tag.start()]
            quantities = [q for q in find_quantities(sentence) if not q.is_name]
            required = is_requirement(sentence)
            if not required:  # "TCS 208 g." in a list of documents is a document number, not 208 grams
                quantities = [q for q in quantities if len(q.unit) > 1 or not _DOC_NUMBER.search(sentence[:q.start])]
            if len(sentence) < 15 or not (required or quantities) or sentence.lower() in seen:
                continue
            seen.add(sentence.lower())
            found = []
            for q in quantities:
                raw = {"name": guess_name(sentence, q.start), "op": q.op, "value": q.value, "unit": q.unit,
                       "quote": quote_around(sentence, q)}
                try:
                    found.append(Requirement(id=f"REQ-{first_item + len(items) + len(found):03d}", source="pdf", doc=doc,
                                             page=number, statement=f"S-{first_statement + len(statements):04d}",
                                             **clean(raw)))
                except ValueError:
                    continue
            if not required and not found:
                continue
            ref = _REF.match(sentence)
            if ref and sentence[ref.end()].islower() and ref[0].rstrip()[-1] not in "]):.":
                ref = None  # "Phase 1 will be ..." starts a sentence, it is not a number
            statements.append(Statement(id=f"S-{first_statement + len(statements):04d}", doc=doc, page=number,
                                        text=sentence, ref=tag[1] if tag else ref[1].strip() if ref else None))
            items += found
            sections.append(section)
    return statements, items, sections, titles


# ---------- the local model ----------
def models_ready():
    """Names of the downloaded models, or None if Ollama is not running."""
    try:
        reply = requests.get(f"{OLLAMA_URL}/api/tags", timeout=2).json()
        return [m["name"] for m in reply["models"]]
    except (requests.RequestException, ValueError, KeyError):
        return None


def embed(texts):
    """Meaning vectors from a small local model, or None if it is not installed."""
    vectors = []
    try:
        for i in range(0, len(texts), 64):
            reply = requests.post(f"{OLLAMA_URL}/api/embed", timeout=60, json={
                "model": EMBEDDER, "input": [t[:600] for t in texts[i:i + 64]], "truncate": True})
            reply.raise_for_status()
            vectors += reply.json()["embeddings"]
    except (requests.RequestException, ValueError, KeyError):
        return None
    return vectors


def name_group(model):
    def ask(examples, words, taken):
        listed = "\n".join(f"- {e[:220]}" for e in examples)
        prompt = (f"These requirements belong together:\n{listed}\n\nFrequent words: {', '.join(words)}\n"
                  f"Titles already used: {', '.join(taken) or 'none'}\n"
                  "Give this group a clear title of 2 to 4 words, like a heading in a manual. Be specific. "
                  "Do not use the words requirements, system or management. Do not repeat a used title.")
        try:
            reply = requests.post(f"{OLLAMA_URL}/api/chat", timeout=90, json={
                "model": model, "stream": False, "think": False, "messages": [{"role": "user", "content": prompt}],
                "options": {"temperature": 0, "num_predict": 40},
                "format": {"type": "object", "properties": {"title": {"type": "string"}}, "required": ["title"]}})
            reply.raise_for_status()
            title = " ".join(json.loads(reply.json()["message"]["content"])["title"].split())
        except (requests.RequestException, ValueError, KeyError, TypeError):
            return None
        return title if 3 <= len(title) <= 48 else None
    return ask


def _chapters(sections, titles):
    return by_section([(n, titles.get(n, t)) if n else (None, None) for n, t in sections], titles)


def has_sections(sections, titles):
    return _chapters(sections, titles) is not None


def group_statements(statements, sections, titles, model=None, prefix="G"):
    """Give every statement a group. Returns the groups."""
    if not statements:
        return []
    names = _chapters(sections, titles)
    if names is None:
        names = by_meaning([s.text for s in statements], embed if model else None, name_group(model) if model else None)
    ids = {name: f"{prefix}-{n:02d}" for n, name in enumerate(dict.fromkeys(names), 1)}
    for statement, name in zip(statements, names):
        statement.group = ids[name]
    return [Group(id=i, name=name) for name, i in ids.items()]


def improve_names(statements, items, model, cancelled=lambda: False):
    """Yield (items done, updates). An update is {id, name} or {id, drop: True}."""
    by_statement = {}
    for item in items:
        by_statement.setdefault(item.statement, []).append(item)
    texts = [s.text for s in statements]
    done = 0
    for n, statement in enumerate(statements):
        mine = by_statement.get(statement.id)
        if not mine:
            continue
        if cancelled():
            return
        updates = []
        try:
            answers = suggest(statement.text, texts[n - 1][-300:] if n else "",
                              texts[n + 1][:300] if n + 1 < len(texts) else "", model)
        except ModelError:
            answers = []  # keep the names that plain code gave
        left = list(answers)
        for item in mine:
            answer = next((a for a in left if (a["value"], a["unit"], a["op"]) ==
                           (item.original_value, item.original_unit, item.op)), None)
            if answer is None:
                continue
            left.remove(answer)
            if not answer["keep"]:
                updates.append({"id": item.id, "drop": True})
            elif answer["name"].strip():
                updates.append({"id": item.id, "name": answer["name"].strip()[:90]})
        done += len(mine)
        yield done, updates
