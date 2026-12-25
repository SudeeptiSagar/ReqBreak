"""Exact unit conversion. Everything is a Fraction, so nothing is ever rounded."""
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from functools import lru_cache

import pint

_ureg = pint.UnitRegistry(non_int_type=Fraction)

# Only comparable with themselves. Pint would treat % and degrees as plain numbers, and
# would turn rpm into radians per second.
_ALONE = {"%", "deg", "rpm", "fps", "dpi", "pixel", "dB", "dBm"}


@dataclass(frozen=True)
class Unit:
    family: str
    scale: Fraction
    offset: Fraction = Fraction(0)
    can_sum: bool = True

    def to_base(self, value):
        return (value + self.offset) * self.scale

    def from_base(self, value):
        return value / self.scale - self.offset


_SPECIAL = {
    "\u00b0C": Unit("kelvin^1", Fraction(1), Fraction("273.15"), can_sum=False),
    "\u00b0F": Unit("kelvin^1", Fraction(5, 9), Fraction("459.67"), can_sum=False),
    # Adding dBm values multiplies powers, so a plain sum would be wrong.
    "dBm": Unit("dBm", Fraction(1), can_sum=False),
}


@lru_cache(maxsize=512)
def get_unit(text):
    """Raises ValueError if the unit is not known."""
    if text in _SPECIAL:
        return _SPECIAL[text]
    if text in _ALONE:
        return Unit(text, Fraction(1))
    try:
        # Root units keep bits separate from plain numbers, so kbps is never Hz.
        scale, root = _ureg.get_root_units(_ureg.Unit(text))
    except Exception:
        raise ValueError(f"unknown unit: {text!r}") from None
    # Built by hand because pint cannot print Fraction powers.
    family = " ".join(f"{name}^{power}" for name, power in sorted(root._units.items()))
    if not family:
        raise ValueError(f"unknown unit: {text!r}")
    return Unit(family, Fraction(scale))


def family(text):
    """Kind of unit, for finding things that can be compared. Units the engine cannot use only match themselves."""
    try:
        return get_unit(text).family
    except ValueError:
        return f"unknown {text}"


def number(text):
    return Fraction(Decimal(text))


def show(value):
    """Exact decimal text when one exists, otherwise 'about' and 6 digits."""
    rest = value.denominator
    places = 0
    for prime in (2, 5):
        count = 0
        while rest % prime == 0:
            rest //= prime
            count += 1
        places = max(places, count)
    if rest != 1:
        return "about " + format(Decimal(f"{float(value):.6g}"), "f")
    digits = str(abs(value.numerator) * 10**places // value.denominator).zfill(places + 1)
    text = digits[:-places] + "." + digits[-places:] if places else digits
    return ("-" if value < 0 else "") + text
