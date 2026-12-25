"""Split a PDF page into sentences and list items for the app.

candidates.py has an older splitter that drops very long pieces. It stays as it is,
because the published scores use its fixed list of sentences.
"""
import re

LONGEST = 500
_BULLET = r"[-*\u2022\u00b7\u25aa\u25cf\u25a0\u25e6\uf0b7\u2212\u2013]"
_SPLIT = re.compile(
    r"(?<=[.!?;])\s+(?=[A-Z0-9(\[\"'\u2022\u00b7])"  # end of a sentence
    r"|\n\s*\n"  # blank line
    rf"|\n(?=\s*(?:{_BULLET}|\(?\d{{1,3}}[.)])\s)"  # bullet or 1.
    r"|(?<!\d)(?<!\d\s)\n(?=\s*\(?(?:[a-z]|[ivx]{1,4})[.)]\s)"  # a) or iv., but not "5 m." cut after the 5
    r"|\n(?=\s*\d+(?:\.\d+)+\.?\s+[A-Z])"  # numbered heading or clause: 5.2 Safety
    r"|\n(?=\s*(?:[A-Z]{2,}[-_])+\d{1,4}(?:\.\d+)*\s+[A-Z][\w&-]*\s+\w)"  # a new row in a table: SUB-CDH-15 The unit
)


def _shorten(part):
    """Cut an over-long piece between lines, never between a number and its unit."""
    pieces, current = [], ""
    for line in part.split("\n"):
        if current and len(current) + len(line) > LONGEST and not re.search(r"\d\s*$", current):
            pieces.append(current)
            current = ""
        current += "\n" + line
    return [*pieces, current]


def split_page(text):
    parts = [p for part in _SPLIT.split(text) for p in (_shorten(part) if len(part) > LONGEST else [part])]
    return [p for p in (" ".join(part.split()) for part in parts) if p]
