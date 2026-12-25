"""Turn units as written ("milliseconds") into a standard short form ("ms")."""
import re
from functools import lru_cache

import pint

from .candidates import UNITS

_ureg = pint.UnitRegistry()

# Spellings pint does not know, or reads as something else (C is coulomb, F is farad).
_ALIASES = {
    "msec": "ms", "msecs": "ms", "usec": "us", "sec": "s", "secs": "s", "mins": "min", "hrs": "hour", "hr": "hour",
    "h": "hour", "%": "percent", "\u00b0": "degree", "\u00b0c": "degC", "\u00b0f": "degF",
    "degrees c": "degC", "degree c": "degC", "degrees f": "degF", "degree f": "degF",
    "degrees celsius": "degC", "degree celsius": "degC",
    "degrees fahrenheit": "degF", "degree fahrenheit": "degF",
    "kb": "kilobyte", "mb": "megabyte", "gb": "gigabyte", "tb": "terabyte",
    "bps": "bit/second", "kbps": "kilobit/second", "mbps": "megabit/second", "gbps": "gigabit/second",
    "lbs": "pound", "lb": "pound",
}
# Read case-sensitively first: Mb is megabit, MB is megabyte.
_EXACT = {"Kb": "kilobit", "kb": "kilobit", "Mb": "megabit", "Gb": "gigabit"}
# Units pint cannot convert, or gets wrong (it reads fps as feet per second).
_OWN = {"fps": "fps", "dpi": "dpi", "pixel": "pixel", "pixels": "pixel", "db": "dB", "dbm": "dBm"}
_SHORT = {"percent": "%", "degree_Celsius": "\u00b0C", "degree_Fahrenheit": "\u00b0F", "degree": "deg",
          "hour": "h", "year": "year", "month": "month", "revolutions_per_minute": "rpm"}


# Pint reads ordinary words as units ("units" becomes micro-nits), so every part must be one we know.
_KNOWN = re.compile(rf"(?:{UNITS}|%|[KkMG]b(?:it)?|[KkMG]bit|nm|a|deg|deg[CF]|yr|d|B|bps)(?:\^?[23])?")


# Full words mean the same in any capitals. Pint would read "Min" as mega-inches.
_WORD = re.compile(re.match(r"\(\?i:.*?\)(?=\|ms)", UNITS)[0])


def _part(text):
    if text in _EXACT:
        return _EXACT[text]
    return _ALIASES.get(text.lower()) or (text.lower() if _WORD.fullmatch(text) else text)


@lru_cache(maxsize=512)
def standard_unit(written):
    """Standard short form of a unit. Raises ValueError if it is not known."""
    text = re.sub(r"\s+", " ", written.replace("\u03bc", "\u00b5")).strip()
    text = re.sub(r"([\u00b0\u00b5]) ", r"\1", text)
    text = re.sub(r"\(e?s\)$|(?<=[A-Za-z])\.$", "", text)  # "hour(s)", "min."
    if not text:
        raise ValueError("no unit")
    if text.lower() in _OWN:
        return _OWN[text.lower()]
    parts = re.split(r"\s*(?:/|\bper\b|\*|\u00b7)\s*", text)
    if not all(_KNOWN.fullmatch(p) for p in parts):
        raise ValueError(f"unknown unit: {written!r}")
    name = "/".join(_part(p) for p in parts) if "*" not in text and "\u00b7" not in text else text
    try:
        unit = _ureg.Unit(name)
    except Exception:
        raise ValueError(f"unknown unit: {written!r}") from None
    if str(unit) != "dimensionless":
        # Pint versions differ on which of two identical-looking micro signs they write.
        return _SHORT.get(str(unit), f"{unit:~C}".replace("**", "^").replace("\u03bc", "\u00b5"))
    raise ValueError(f"unknown unit: {written!r}")
