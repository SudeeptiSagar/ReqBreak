"""Turn units as written ("milliseconds") into a standard short form ("ms")."""
import re
from functools import lru_cache

import pint

_ureg = pint.UnitRegistry()

# Spellings pint does not know, or reads as something else (C is coulomb, F is farad).
_ALIASES = {
    "msec": "ms", "msecs": "ms", "usec": "us", "sec": "s", "secs": "s", "mins": "min", "hrs": "hour", "hr": "hour",
    "h": "hour", "%": "percent", "\u00b0": "degree", "\u00b0c": "degC", "\u00b0f": "degF",
    "degrees c": "degC", "degree c": "degC", "degrees f": "degF", "degree f": "degF",
    "degrees celsius": "degC", "degree celsius": "degC",
    "degrees fahrenheit": "degF", "degree fahrenheit": "degF",
    "kb": "kilobyte", "mb": "megabyte", "gb": "gigabyte", "tb": "terabyte",
    "kbps": "kilobit/second", "mbps": "megabit/second", "gbps": "gigabit/second",
    "lbs": "pound", "lb": "pound",
}
# Read case-sensitively first: Mb is megabit, MB is megabyte.
_EXACT = {"Kb": "kilobit", "kb": "kilobit", "Mb": "megabit", "Gb": "gigabit"}
# Units pint cannot convert, or gets wrong (it reads fps as feet per second).
_OWN = {"fps": "fps", "dpi": "dpi", "pixel": "pixel", "pixels": "pixel", "db": "dB", "dbm": "dBm"}
_SHORT = {"percent": "%", "degree_Celsius": "\u00b0C", "degree_Fahrenheit": "\u00b0F", "degree": "deg",
          "hour": "h", "year": "year", "month": "month", "revolutions_per_minute": "rpm"}


@lru_cache(maxsize=512)
def standard_unit(written):
    """Standard short form of a unit. Raises ValueError if it is not known."""
    text = re.sub(r"\s+", " ", written.replace("\u03bc", "\u00b5")).strip()
    text = re.sub(r"\u00b0 ", "\u00b0", text)
    if not text:
        raise ValueError("no unit")
    if text.lower() in _OWN:
        return _OWN[text.lower()]
    name = _EXACT.get(text) or _ALIASES.get(text.lower(), text)
    for attempt in (name, name.lower()):
        try:
            unit = _ureg.Unit(attempt)
        except Exception:
            continue
        if str(unit) == "dimensionless":
            break
        return _SHORT.get(str(unit), f"{unit:~C}".replace("**", "^"))
    raise ValueError(f"unknown unit: {written!r}")
