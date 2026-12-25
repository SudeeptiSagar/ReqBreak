"""PDF in, suggested requirements out. This is what the app calls."""
from io import BytesIO
from pathlib import Path

import requests

from reqbreak.schema import Requirement

from .candidates import Candidate, page_texts
from .model import ModelError
from .quantities import find_quantities
from .run import model_ready, process
from .sentences import split_page


class ExtractionError(Exception):
    """A problem the user can act on. Safe to show on screen."""


def _rows(doc, pages):
    """(doc, page, before, sentence, after) for every sentence with a number and a unit."""
    rows = []
    for number, text in enumerate(pages, 1):
        parts = split_page(text)
        for i, sentence in enumerate(parts):
            if find_quantities(sentence):
                rows.append((doc, number, parts[i - 1][-300:] if i else "", sentence,
                             parts[i + 1][:300] if i + 1 < len(parts) else ""))
    return rows


def suggest_from_pdf(source, doc=None, model="qwen3:8b", prompt="judge", first_id=1, progress=None):
    """Return (list of suggested Requirement, log of dropped or failed sentences).

    source: a path or the PDF bytes. doc: file name to show, needed for bytes.
    first_id: number of the first new REQ id, so uploads can add to a project.
    progress: optional function called with (sentences done, sentences total).
    """
    if isinstance(source, (bytes, bytearray)):
        doc, source = doc or "upload.pdf", BytesIO(source)
    else:
        doc = doc or Path(source).name
    try:
        pages = page_texts(source)
    except Exception as error:
        raise ExtractionError(f"Cannot open {doc}: {error}") from error
    if not any(p.strip() for p in pages):
        raise ExtractionError(f"{doc} has no selectable text. Scanned PDFs are not supported.")
    rows = _rows(doc, pages)
    if not rows:
        return [], []
    if not model_ready():
        raise ExtractionError("Ollama is not running. Start it, or add items by hand.")

    items, log, seen = [], [], set()
    for done, (name, page, before, sentence, after) in enumerate(rows, 1):
        candidate = Candidate("", done, name, page, before, sentence, after)
        try:
            kept, dropped = process(candidate, pages[page - 1], model, prompt, 4096)
        except (requests.RequestException, ModelError) as error:
            if isinstance(error, requests.HTTPError) and error.response.status_code == 404:
                raise ExtractionError(f"Model missing. Run: ollama pull {model}") from error
            log.append({"page": page, "sentence": sentence, "why": f"model error: {error}"})
            kept, dropped = [], []
        log += [{"page": page, "sentence": sentence, "why": d["why"], "item": d["item"]} for d in dropped]
        for item in kept:
            key = (page, item["quote"], item["op"], item["value"], item["unit"])
            if key in seen:
                continue
            seen.add(key)
            if len(sentence) <= 300:
                item = {**item, "quote": sentence}  # the whole sentence is easier to review
            items.append(Requirement(id=f"REQ-{first_id + len(items):03d}", source="pdf", doc=name,
                                     page=page, status="suggested", **item))
        if progress:
            progress(done, len(rows))
    return items, log
