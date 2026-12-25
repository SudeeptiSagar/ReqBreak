"""Find requirements that depend on each other, without reading every pair.

1. Code finds what the authors wrote themselves: "see SRS-159", and sentences that say the same thing twice.
2. Meaning vectors and shared rare words pick the few likely partners of each requirement.
3. The local model answers one multiple-choice question per pair. How sure it is gives the link its strength.
   For the strong ones it also says which of the two is the source.
4. For the strong ones it copies the words that show the link. Code drops any link whose words are not in the text.
A person then accepts or rejects what is left.
"""
import math
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import requests

from .analysis import _key_words
from .extract.model import OLLAMA_URL, ModelError, _chat
from .schema import Link

PARTNERS = 8  # likely partners shown to the model for each requirement
MOST_PAIRS = 8000  # judged by the model in one go, most likely ones first
SURE = 0.1  # weaker links are not shown
_MENTION = re.compile(r"(?:[A-Z][A-Za-z]{0,9}[-_ ]?){1,3}\d(?:[\w.-]*\w)?|(?<![\w.])\d{1,2}(?:\.\d{1,3}){2,5}(?![\w.]*\d)")
_NUMBERS = re.compile(r"\d+(?:[.,]\d+)*")


def body(statement):
    """The sentence without its own number."""
    text = statement.text
    if statement.ref and 0 <= text.find(statement.ref) < 4:
        text = text.split(statement.ref, 1)[1]
    return text.strip(" ]):.\u2022-")


def written(statements):
    """Links the authors wrote themselves. Certain enough to need no model, but still a suggestion."""
    count = Counter((s.doc, s.ref) for s in statements if s.ref)
    named = {(s.doc, s.ref): s for s in statements if s.ref and count[s.doc, s.ref] == 1 and re.search(r"\d", s.ref)}
    links, taken = [], set()
    for s in statements:
        for m in _MENTION.finditer(body(s)):
            other = named.get((s.doc, m[0]))
            if other and other.id != s.id and frozenset((s.id, other.id)) not in taken:
                taken.add(frozenset((s.id, other.id)))
                links.append(Link(a=s.id, b=other.id, kind="depends", quote=m[0], found_by="reference"))
    same = defaultdict(list)
    for s in statements:
        words = _key_words(body(s))
        if len(words) >= 5:
            same[words, tuple(_NUMBERS.findall(body(s)))].append(s)
    tails = defaultdict(list)  # a table often puts column titles in front of a repeated sentence
    plain = {s.id: _plain(body(s)) for s in statements}
    for s in statements:
        if len(plain[s.id].split()) >= 7:
            tails[tuple(plain[s.id].split()[-7:])].append(s)
    for rows in tails.values():
        first = min(rows, key=lambda s: len(plain[s.id]))
        again = [s for s in rows if s.id != first.id and plain[s.id].endswith(plain[first.id])]
        if again:
            same[first.id] = [first, *again]
    for rows in same.values():
        for s in rows[1:6]:
            if frozenset((s.id, rows[0].id)) not in taken:
                taken.add(frozenset((s.id, rows[0].id)))
                links.append(Link(a=rows[0].id, b=s.id, kind="duplicate", quote=body(s), found_by="wording"))
    return links


def _word_vectors(texts):
    """Rare words count more. Kept as {word: weight}, because most words appear in few sentences."""
    words = [_key_words(t) for t in texts]
    seen = Counter(w for row in words for w in row)
    rows = []
    for row in words:
        weights = {w: math.log(1 + len(texts) / seen[w]) for w in row}
        size = math.sqrt(sum(x * x for x in weights.values())) or 1
        rows.append({w: x / size for w, x in weights.items()})
    return rows, seen


def partners(texts, vectors=None, count=PARTNERS):
    """For each text, the numbers of its most likely partners, best first."""
    rows, seen = _word_vectors(texts)
    holders = defaultdict(list)
    for n, row in enumerate(rows):
        for w, x in row.items():
            if seen[w] <= max(60, len(texts) // 8):
                holders[w].append((n, x))
    meaning = None
    if vectors is not None:
        meaning = np.asarray(vectors, dtype=np.float32)
        meaning /= np.linalg.norm(meaning, axis=1, keepdims=True) + 1e-9
    found = []
    for n, row in enumerate(rows):
        words = defaultdict(float)
        for w, x in row.items():
            for other, y in holders.get(w, ()):
                words[other] += x * y
        words.pop(n, None)
        ranked = [sorted(words, key=lambda k: -words[k])[:30]]
        if meaning is not None:
            near = meaning @ meaning[n]
            near[n] = -1
            top = np.argpartition(-near, min(30, len(near) - 1))[:30]
            ranked.append([int(k) for k in top[np.argsort(-near[top])] if k != n])
        score = defaultdict(float)  # a partner that both lists rank high wins
        for order in ranked:
            for place, k in enumerate(order):
                score[k] += 1 / (8 + place)
        found.append(sorted(score, key=lambda k: -score[k])[:count])
    return found


def questions(statements, vectors, known=()):
    """Pairs of numbers for the model to judge, the likeliest first. No pair is asked twice."""
    place = {s.id: n for n, s in enumerate(statements)}
    asked = {frozenset((place[x.a], place[x.b])) for x in known if x.a in place and x.b in place}
    near, pairs = partners([body(s) for s in statements], vectors), []
    for rank in range(PARTNERS):
        for n, row in enumerate(near):
            if rank < len(row) and frozenset((n, row[rank])) not in asked:
                asked.add(frozenset((n, row[rank])))
                pairs.append((n, row[rank]))
    return pairs[:MOST_PAIRS]


RATE = """You check whether two requirements from one engineering document are linked. Answer with one letter.
A: the FIRST needs the SECOND. It uses a function, signal, value, mode or definition that the second one provides or sets.
B: the SECOND needs the FIRST, in the same way.
C: they conflict. Both cannot be true at once.
D: they ask for the same thing twice.
E: no direct link. They only share a topic, a part or a way of writing, or are two separate functions.
Most pairs are E."""
SOURCE = """Two requirements from one engineering document are linked. If one changes, the other may have to change too.
Which one is the source: the one that provides, sends, sets or defines something that the other uses, reacts to or repeats?
Answer with one letter.
A: the FIRST is the source.
B: the SECOND is the source."""
PROVE = """One requirement is linked to another. Copy the exact 2 to 12 words that show the link, from either of them.
Copy them letter by letter. Do not explain."""
_KINDS = {"A": "depends", "B": "depends", "C": "conflict", "D": "duplicate"}
_ONE_QUOTE = {"type": "object", "properties": {"items": {"type": "array", "minItems": 1, "maxItems": 1, "items": {"type": "string"}}},
              "required": ["items"]}
_NOT = re.compile(r"\b(?:not|no|never|only|without|except)\b", re.I)


def _plain(text):
    return " ".join(re.sub(r"[^\w.%]+", " ", text.lower()).split()).rstrip(".")


def _letter(system, letters, one, two, model, timeout=120):
    """{letter: how sure the model is} for one pair. It writes a single letter, so this is quick."""
    reply = requests.post(f"{OLLAMA_URL}/api/chat", timeout=timeout, json={
        "model": model, "stream": False, "think": False, "keep_alive": "30m", "logprobs": True, "top_logprobs": 12,
        "options": {"temperature": 0, "num_ctx": 2048, "num_predict": 1, "seed": 1},
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": f"FIRST: {body(one)[:600]}\nSECOND: {body(two)[:600]}"}]})
    reply.raise_for_status()
    sure = dict.fromkeys(letters, 0.0)
    try:
        for guess in reply.json()["logprobs"][0]["top_logprobs"]:
            letter = guess["token"].strip().upper()
            if letter in sure:
                sure[letter] += math.exp(guess["logprob"])
    except (KeyError, IndexError, TypeError):
        raise ModelError("Links need a newer Ollama. Update it, then try again.") from None
    total = sum(sure.values()) or 1
    return {k: v / total for k, v in sure.items()}


def rate(one, two, model):
    return _letter(RATE, "ABCDE", one, two, model)


def first_is_source(one, two, model):
    """Which way a change travels. Asked once, the model nearly always picks the same place in the list,
    so it is asked both ways round and only the difference counts."""
    return _letter(SOURCE, "AB", one, two, model)["A"] > _letter(SOURCE, "AB", two, one, model)["A"]


def _possible(kind, one, two):
    """Code's own check on what the model says. Two sentences can only clash or repeat if they are about the same thing."""
    first, second = _key_words(body(one)), _key_words(body(two))
    alike = len(first & second) / (min(len(first), len(second)) or 1)
    if kind == "duplicate":
        return alike >= 0.5
    if kind == "conflict":  # and something in them has to differ: a number, or a word such as "not"
        return alike >= 0.4 and (set(_NUMBERS.findall(body(one))) != set(_NUMBERS.findall(body(two)))
                                 or bool(_NOT.search(one.text)) != bool(_NOT.search(two.text)))
    return True


def prove(one, two, model, chat=_chat):
    """The words that show the link, or None if the model cannot copy them from the text."""
    try:
        answer = chat(model, PROVE, f"FIRST: {body(one)[:600]}\nSECOND: {body(two)[:600]}", _ONE_QUOTE, 2048, 120)
    except ModelError:
        return None
    quote = str(answer[0] if answer else "").strip(" .\"'")
    words = _plain(quote)
    real = len(words) >= 4 and any(words in _plain(s.text) for s in (one, two))
    return quote[:300] if real else None


def judge(pairs, model, rate=rate, prove=prove, first_is_source=first_is_source):
    """pairs of statements. Returns [(link, strength)] for the ones that are strong and have proof in the text."""
    def one(pair):
        a, b = pair
        sure = rate(a, b, model)
        letter = max("ABCD", key=sure.get)
        if 1 - sure["E"] < SURE or not _possible(_KINDS[letter], a, b):
            return None
        quote = prove(a, b, model)
        if quote and letter in "AB" and first_is_source(a, b, model):
            a, b = b, a  # a needs b, so b is the source
        return quote and (Link(a=a.id, b=b.id, kind=_KINDS[letter], quote=quote, found_by="model"), 1 - sure["E"])
    with ThreadPoolExecutor(4) as pool:
        return [x for x in pool.map(one, pairs) if x]


__all__ = ["ModelError", "body", "judge", "partners", "questions", "written"]
