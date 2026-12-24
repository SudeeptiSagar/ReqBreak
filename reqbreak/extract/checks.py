"""Plain-code checks on model suggestions (PRD section 4)."""
import re

_DASHES = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-",
                         "\u2212": "-", "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
                         "\u03bc": "\u00b5"})


def squash(text):
    """Remove all spacing and unify dashes and quotes."""
    return re.sub(r"\s+", "", text.translate(_DASHES))


def exact_quote(quote, source):
    """The matching words copied from the source, ignoring spacing and capitals. None if absent."""
    wanted = squash(quote).lower()
    kept = [(i, c.lower()) for i, c in enumerate(source.translate(_DASHES)) if not c.isspace()]
    # lower() can lengthen rare characters; keep one character per position
    start = "".join(c[0] for _, c in kept).find(wanted)
    if not wanted or start < 0:
        return None
    return source[kept[start][0]: kept[start + len(wanted) - 1][0] + 1]


def has_number(value, quote):
    """The number appears as a whole number: 5 does not match 15 or 5.1."""
    wanted = value.strip().replace(",", "").lstrip("+")
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", quote.translate(_DASHES))
    # A minus sign after a space is a negative number; after a digit it is a range (5-8).
    not_negative = "" if wanted.startswith("-") else r"(?<!^-)(?<![^\w.)]-)"
    return re.search(rf"(?<![\d.]){not_negative}{re.escape(wanted)}(?!\d|\.\d)", text) is not None


def has_unit(unit, quote):
    wanted = squash(unit)
    if not wanted:
        return False
    text = quote.translate(_DASHES)
    pattern = r"\s*".join(re.escape(c) for c in wanted)
    return re.search(rf"(?<![A-Za-z]){pattern}(?![A-Za-z])", text) is not None


def problem_with(item, page_text, sentence=None):
    """Return why a raw suggestion must be dropped, or None if it is fine."""
    quote = item.get("quote") or ""
    if not quote.strip():
        return "empty quote"
    if exact_quote(quote, page_text) is None:
        return "quote not on page"
    if sentence is not None and exact_quote(quote, sentence) is None:
        return "quote not in target sentence"
    if not has_number(str(item.get("value", "")), quote):
        return "number not in quote"
    if not has_unit(str(item.get("unit", "")), quote):
        return "unit not in quote"
    return None
