"""Flag wording that cannot be tested. Plain word lists, so every flag can be explained.

These are warnings for a person, not errors. A flag never changes any maths.
"""
import re
from dataclasses import dataclass
from functools import lru_cache

from .extract.quantities import find_quantities

MODAL = re.compile(r"\b(?:shall|must|should|will|is required to|are required to|needs? to)\b", re.I)
KINDS = {"vague": "Vague word", "escape": "Escape clause", "open": "Unfinished",
         "several": "Several in one", "unit": "Number without a unit"}


@dataclass(frozen=True)
class Flag:
    kind: str
    words: str
    start: int
    end: int
    ask: str


def _words(text):
    return re.compile(rf"(?<![\w-])(?:{text})(?![\w-])", re.I)


# (kind, words, question for the author, is it settled by a number in the same sentence?)
_RULES = [
    ("open", _words(r"TBD|TBC|TBR|TBS|to be (?:determined|decided|confirmed|defined|specified|agreed)"),
     "Not decided yet. Fill this in before anyone builds it.", False),
    ("open", re.compile(r"\betc\b\.?|\band so on\b|\b(?:including )?but not limited to\b|\?{2,}", re.I),
     "The list is open-ended. Name every item it covers.", False),
    ("escape", _words(r"(?:if|where|when|wherever|whenever) (?:possible|practical|practicable|feasible|appropriate|necessary)"
                      r"|as (?:appropriate|necessary|needed|far as (?:possible|practicable))|to the extent (?:possible|practical)"),
     "This lets anyone skip it. Say exactly when it applies.", False),
    ("vague", _words(r"as (?:small|low|high|fast|quickly|soon|short|close|much|many|few|little) as (?:possible|practicable)"
                     r"|minimi[sz]es?|maximi[sz]es?|optimi[sz]es?|optimal(?:ly)?|better|faster|slower|improved?|enhanced?"),
     "Compared with what, and by how much? Give a target number.", True),
    ("vague", _words(r"fast|quick(?:ly)?|rapid(?:ly)?|slow(?:ly)?|timely|promptly|immediate(?:ly)?|instantaneous(?:ly)?"
                     r"|without delay|short time|high[- ]speed"),
     "How fast? Give a time, and what starts and stops the clock.", True),
    ("vague", _words(r"easy|easily|easier|ease of use|user[- ]friendly|intuitive(?:ly)?|simple|convenient(?:ly)?"
                     r"|seamless(?:ly)?|straightforward"),
     "Easy for whom? Give a task, and the time or steps it may take.", False),
    ("vague", _words(r"sufficient(?:ly)?|adequate(?:ly)?|enough|several|numerous|many|few|a number of|significant(?:ly)?"
                     r"|substantial(?:ly)?|minimal|large|small"),
     "How much or how many? Give a number and a unit.", True),
    ("vague", _words(r"appropriate(?:ly)?|suitable|suitably|reasonable|reasonably|acceptable|proper(?:ly)?"),
     "Who decides? Say what passes and what fails.", False),
    ("vague", _words(r"robust|reliable|reliably|flexible|efficient(?:ly)?|effective(?:ly)?|high[- ]quality"
                     r"|high[- ]performance|state[- ]of[- ]the[- ]art|modern|scalable|powerful|good|best"),
     "How would you test this? Name a measure, such as uptime or error rate.", True),
    ("vague", _words(r"approximately|roughly|typically|normally|generally|usually"),
     "How far off is still fine? Give a tolerance or a range.", False),
]
_SEVERAL = re.compile(r"\b(?:shall|must)\b", re.I)
_NO_UNIT = re.compile(r"\b(?:within|at least|at most|no more than|no less than|less than|more than|not exceed)\s+"
                      r"(\d[\d,.]*\d|\d)(?=\s*(?:[;)]|,(?!\s*\d)|\.(?:\s|$)|$))", re.I)
# "minimise the window" is a button, not a goal.
_WINDOW = re.compile(r"\s+(?:\w+\s+){0,3}(?:windows?|screens?|dialogs?|panels?|application|browser)\b", re.I)


def is_requirement(text):
    return MODAL.search(text) is not None


@lru_cache(maxsize=20000)
def check_wording(text):
    """Flags for one sentence, in reading order. Sentences that require nothing are not checked."""
    if not is_requirement(text):
        return ()
    measured = bool(find_quantities(text))
    flags, taken = [], []
    for kind, pattern, ask, settled in _RULES:
        if settled and measured:
            continue
        for m in pattern.finditer(text):
            word = m.group()
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            # A capital in mid-sentence is part of a name, as in "Simple Mail Transfer Protocol".
            if kind == "vague" and word[0].isupper() and m.start() and text[:m.start()].rstrip()[-1:] not in ".:;\u2022\u00b7-)":
                continue
            if word.lower()[:7] in ("minimis", "minimiz", "maximis", "maximiz") and _WINDOW.match(text, m.end()):
                continue
            taken.append(m.span())
            flags.append(Flag(kind, word, *m.span(), ask))
    for m in _NO_UNIT.finditer(text):
        flags.append(Flag("unit", m.group(), *m.span(), "This number has no unit. Say what it counts or measures."))
    modals = list(_SEVERAL.finditer(text))
    if len(modals) > 1:
        flags.append(Flag("several", f"{len(modals)} requirements", *modals[1].span(),
                          "Split this up, so each part can pass or fail alone."))
    return tuple(sorted(flags, key=lambda f: f.start))
