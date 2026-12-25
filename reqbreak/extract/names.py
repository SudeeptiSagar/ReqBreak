"""Name a number from the words around it. Used at once, and when there is no model."""
import re

_MODAL = re.compile(r"\b(?:shall|must|should|will|can|may|is|are)\b", re.I)
_LEAD = re.compile(r"^\W*(?:\[?[A-Z]{2,}[\w-]*\d[\w.-]*\]?:?|\(?[A-Z]\)|\d+(?:\.\d+)*[.)]?)\s+")
_SKIP = set("""a an the this that these those each every all any its it be been being have has had not no never able to of
in on at by for from with and or as than then within least most more less minimum maximum min max up under over below above
between about approximately exceed exceeding greater longer later capable provide provided do does so such per if when only
shall must should will can may is are was were there which who""".split())


def guess_name(sentence, start):
    """2 to 6 words saying what the number at `start` is about."""
    before = re.split(r"[;:]\s|\.\s+(?=[A-Z])", sentence[:start])[-1]
    before = _LEAD.sub("", before)
    modal = _MODAL.search(before)
    def useful(text):
        return [w for w in re.findall(r"[A-Za-z][\w'/&-]*", text) if w.lower() not in _SKIP]
    if modal:
        words = useful(before[:modal.start()])[-3:] + useful(before[modal.end():])[:3]
    else:
        words = useful(before)[-5:]
    if not words:
        words = useful(sentence[start:])[1:5] or useful(sentence)[:4]
    name = " ".join(dict.fromkeys(words))
    return (name[:1].lower() + name[1:] if name[1:2].islower() else name) or "unnamed"
