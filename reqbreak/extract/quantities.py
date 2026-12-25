"""Find every number with a unit, and its rule (at most, at least...). Plain code, so nothing is misread."""
import re
from dataclasses import dataclass

from .candidates import UNITS
from .normalize import standard_unit

_SIGN = r"(?:(?<![\w.)])[-+\u2212\u00b1]\s?)?"
_DIGITS = r"(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)"
# "8 in total" and "1 in 5.2" are not inches, and "Table 5A-3" is not 5 amps
_ONE = rf"(?:%|(?:{UNITS})(?<!\bin)|in(?!\s+[a-z\d]))"
_UNIT = rf"{_ONE}(?:\s?/\s?(?:sec|s|min|hour|h|day|d)\b|\s+per\s+(?:second|minute|hour|day|week|month|year)\b)?(?![\w/]|-\d)"
_GAP = r"[\s-]?"
_QUANTITY = re.compile(
    rf"(?<![\w.,/$^])(?<![A-Za-z^]-)(?P<a>{_SIGN}{_DIGITS})(?:{_GAP}(?P<ua>{_UNIT}))?\s*(?:-|\u2013|\u2014|\bto\b|\bor\b|\band\b)\s*"
    rf"(?P<b>[-+\u2212]?{_DIGITS}){_GAP}(?P<ub>{_UNIT})"
    rf"|(?<![\w.,/$^])(?<![A-Za-z^]-)(?P<v>{_SIGN}{_DIGITS}){_GAP}(?P<u>{_UNIT})")


@dataclass(frozen=True)
class Quantity:
    value: str
    unit: str
    start: int
    end: int
    op: str = "=="
    is_name: bool = False  # part of a name, as in "the Hale 5m Telescope"


def _number(text):
    return re.sub(r"\s", "", text).replace("\u2212", "-").lstrip("+\u00b1")


# Words that set the rule. Loose ones may stand a few words before the number
# ("a minimum data rate of 10 Hz"); tight ones must touch it ("over 5 kg", not "over the 5 kg range").
_NO = r"(?:\b(?:no|not|never|cannot|nor|without)|n['\u2019]t)\b[^.;]{0,60}?"
_CUES = [(op, re.compile(pattern, re.I)) for op, pattern in (
    ("<=", rf"{_NO}\b(?:more|greater|longer|later|higher|larger|over|above)\b(?:\s+than)?"),
    ("<=", r"\bnot\s+(?:to\s+)?exceed(?:ing)?\b|\bwithout\s+exceeding\b"),
    (">=", r"(?:\b(?:no|not|never|cannot)|n['\u2019]t)\s+(?:be\s+)?(?:less|fewer|lower|shorter|smaller)\s+than\b"),
    ("<=", r"\bwithin\b|\bat\s+most\b|\bup\s+to\b|\bmax(?:imum|\.)?(?!\w)|\blimited\s+to\b|\u2264|<\s?/?\s?="),
    (">=", r"\bat\s+least\b|\bmin(?:imum|\.)(?!\w)|\u2265|>\s?/?\s?="),
    ("<", r"\b(?:less|fewer|shorter|lower|smaller)\s+than\b|(?:\bunder|\bbelow|<)\s*$"),
    (">", r"\b(?:more|greater|longer|higher|larger)\s+than\b|\bexceed(?:s|ing)?\b|(?:\bover|\babove|>)\s*$"),
)]
_AFTER = [("<=", re.compile(r"\s*\(?(?:or\s+(?:less|fewer|lower|below|under|shorter)|max(?:imum)?)\b", re.I)),
          (">=", re.compile(r"\s*\(?(?:or\s+(?:more|greater|higher|above|longer)|min(?:imum))\b", re.I))]


def find_rule(sentence, start, end, since=0):
    """The rule for the number at start..end, from the closest wording. "==" if nothing limits it."""
    for op, pattern in _AFTER:
        if pattern.match(sentence, end):
            return op
    before = sentence[max(since, start - 90):start]
    before = re.split(r"[;:]\s|\.\s+(?=[A-Z])", before)[-1]
    best, best_end, best_start = "==", -1, 0
    for op, pattern in _CUES:
        for m in pattern.finditer(before):
            # The closest cue wins; if two end together, the longer one ("no more than") does.
            if m.end() > best_end or (m.end() == best_end and m.start() < best_start):
                best, best_end, best_start = op, m.end(), m.start()
    return best if best_end >= 0 and len(before) - best_end <= 45 else "=="


# "Appendix 5A shows" is a reference, not 5 amps.
_REFERENCE = re.compile(r"\b(?:appendix|annex|table|figure|fig\.?|section|chapter|step|option|version)\s*$", re.I)


def _inside_name(sentence, start, end):
    """Written together between two capitalised words, as in "Hale 5m Telescope"."""
    return (" " not in sentence[start:end] and re.search(r"\b[A-Z][a-z]+\s$", sentence[:start]) is not None
            and re.match(r"\s[A-Z][a-z]+", sentence[end:]) is not None)


def find_quantities(sentence):
    """Every number whose unit ReqBreak knows. In "3-5 km" both numbers get the unit."""
    found, since = [], 0
    for m in _QUANTITY.finditer(sentence):
        if _REFERENCE.search(sentence[:m.start()]):
            since = m.end()
            continue
        if m["v"]:
            section = m.start() == 0 and "." in m["v"] and m["u"] == "A"  # "17.2 A selection..."
            rows = [] if section else [("v", m["u"], find_rule(sentence, m.start("v"), m.end(), since))]
        else:
            joiner = sentence[m.end("ua") if m["ua"] else m.end("a"):m.start("b")].strip().lower()
            between = re.search(r"\bbetween\s*$", sentence[:m.start("a")], re.I)
            if joiner in ("-", "\u2013", "\u2014", "to") or (joiner == "and" and between):
                first, second = ">=", "<="
            else:
                first = second = find_rule(sentence, m.start("a"), m.end(), since)
            rows = [("a", m["ua"] or m["ub"], first), ("b", m["ub"], second)]
        for group, unit, op in rows:
            try:
                standard_unit(unit)
            except ValueError:
                continue
            found.append(Quantity(_number(m[group]), unit, m.start(group), m.end(), op,
                                  _inside_name(sentence, m.start(group), m.end())))
        since = m.end()
    return found


def quote_around(sentence, quantity, before=160, after=100):
    """The whole sentence, or the words around the number if the sentence is very long."""
    if len(sentence) <= 300:
        return sentence
    start = max(0, quantity.start - before)
    end = min(len(sentence), quantity.end + after)
    if start:
        start = sentence.find(" ", start, quantity.start) + 1 or quantity.start
    if end < len(sentence):
        end = max(sentence.rfind(" ", quantity.end, end), quantity.end)
    return sentence[start:end].strip()
