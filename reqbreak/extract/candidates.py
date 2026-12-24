"""Candidate filter shared by both overnight runs.

Finds sentences that contain a number followed by a unit. Same PDFs + same seed
= same list in the same order on both laptops.
"""
import hashlib
import random
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import pypdfium2 as pdfium

SEED = 20261225
PILOT_SIZE = 20      # the last 20 positions
LABELLED_SIZE = 100  # positions 1-100: nobody views model output until labelled

UNITS = (
    # longest alternatives first inside each group; short symbols are case-sensitive
    r"(?i:milliseconds?|microseconds?|nanoseconds?|seconds?|minutes?|hours?|days?|weeks?|months?|years?"
    r"|msecs?|secs?|mins?|hrs?"
    r"|kilomet(?:er|re)s?|centimet(?:er|re)s?|millimet(?:er|re)s?|met(?:er|re)s?|inch(?:es)?|feet|foot|miles?"
    r"|kilograms?|milligrams?|grams?|pounds?|lbs?"
    r"|kilowatts?|milliwatts?|watts?|millivolts?|volts?|milliamps?|amps?|amperes?|joules?|newtons?|pascals?"
    r"|kilohertz|megahertz|gigahertz|hertz|degrees?(?:\s+(?:celsius|fahrenheit|c|f)\b)?"
    r"|kilobytes?|megabytes?|gigabytes?|terabytes?|bytes?|bits?|kbps|mbps|gbps|percent|rpm|fps|dpi|pixels?)"
    r"|ms|us|\u00b5s|\u03bcs|ns|s|h|km/h|m/s|km|cm|mm|\u00b5m|m|ft|in|mi|mph|kg|mg|g"
    r"|kW|mW|MW|W|kV|mV|V|mA|A|kWh|Wh|J|N|kPa|MPa|Pa|bar|psi|kHz|MHz|GHz|Hz"
    r"|\u00b0\s?[CF]|\u00b0|KB|kB|MB|GB|TB|dB|dBm|K"
)
NUMBER = r"(?<![\w.,/-])[-+\u00b1]?\d+(?:,\d{3})*(?:\.\d+)?"
QUANTITY = re.compile(rf"{NUMBER}(?:\s?%|[\s-]?(?:{UNITS})(?![\w/]))")
_SPLIT = re.compile(r"(?<=[.!?;])\s+(?=[A-Z0-9(\[\"'])|\n\s*\n|\n(?=\s*(?:[-*\u2022]|\(?[a-z0-9]{1,3}[.)])\s)")


@dataclass(frozen=True)
class Candidate:
    id: str
    position: int
    doc: str
    page: int
    before: str
    sentence: str
    after: str

    def to_dict(self):
        return asdict(self)


def page_texts(path):
    """Text of every page. Raises if the PDF cannot be opened."""
    pdf = pdfium.PdfDocument(path)
    try:
        pages = []
        for i in range(len(pdf)):
            page = pdf[i]
            text_page = page.get_textpage()
            text = text_page.get_text_range()
            text_page.close()
            page.close()
            # pdfium marks a hyphenated line break with U+FFFE / U+0002
            text = re.sub(r"[\ufffe\u0002]\s*", "-", text)
            pages.append(text.replace("\r\n", "\n").replace("\r", "\n"))
        return pages
    finally:
        pdf.close()


def sentences(text):
    parts = (" ".join(p.split()) for p in _SPLIT.split(text))
    return [p for p in parts if p]


def find_candidates(doc, pages):
    """(page, before, sentence, after) for each sentence with a number and unit."""
    found = []
    for number, text in enumerate(pages, 1):
        parts = sentences(text)
        for i, sentence in enumerate(parts):
            if 12 <= len(sentence) <= 600 and QUANTITY.search(sentence):
                before = parts[i - 1][-300:] if i else ""
                after = parts[i + 1][:300] if i + 1 < len(parts) else ""
                found.append((doc, number, before, sentence, after))
    return found


def build_candidates(folder, seed=SEED):
    """Return (shuffled candidates, problems). Repeated sentences in a PDF count once."""
    rows, problems, seen = [], [], set()
    for path in sorted(Path(folder).glob("*.pdf"), key=lambda p: p.name):
        try:
            pages = page_texts(path)
        except Exception as error:
            problems.append({"doc": path.name, "problem": f"cannot open: {error}"})
            continue
        if sum(len(p.strip()) for p in pages) < 200:
            problems.append({"doc": path.name, "problem": "no selectable text"})
            continue
        for row in find_candidates(path.name, pages):
            key = (row[0], row[3].lower())
            if key not in seen:
                seen.add(key)
                rows.append(row)
    random.Random(seed).shuffle(rows)
    result = []
    for position, (doc, page, before, sentence, after) in enumerate(rows, 1):
        digest = hashlib.sha256(f"{doc}|{page}|{sentence}".encode()).hexdigest()[:12]
        result.append(Candidate(digest, position, doc, page, before, sentence, after))
    return result, problems


def fingerprint(candidates):
    """Both laptops should print the same value."""
    return hashlib.sha256("".join(c.id for c in candidates).encode()).hexdigest()[:16]
