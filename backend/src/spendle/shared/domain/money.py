"""Money: a signed integer of minor units, parsed once and rendered for people.

`SPD-R01` to `SPD-R03` and `SPD-R08`. A `Money` is never a float, and the sign is part of the value,
not something a screen decides.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import StrEnum

from spendle.shared.domain.errors import InvalidMoney


class Currency(StrEnum):
    """The one currency a household uses (`SPD-R07`). Multi-currency is out of scope."""

    USD = "USD"

    @property
    def symbol(self) -> str:
        return _SYMBOLS[self]


_SYMBOLS: dict[Currency, str] = {Currency.USD: "$"}

# An amount as a source writes it: an optional sign, an optional symbol, then digits with optional
# thousands separators and at most one decimal point.
_PARSE_RE = re.compile(r"^\s*([+-]?)\s*\$?\s*([0-9,]*(?:\.[0-9]+)?)\s*$")
_BODY_RE = re.compile(r"\d*(?:\.\d+)?")
_CENT = Decimal("0.01")


@dataclass(frozen=True, order=True)
class Money:
    """An amount as minor units of its currency. Build one with `from_minor` or `parse`."""

    minor_units: int
    currency: Currency = Currency.USD

    @classmethod
    def from_minor(cls, minor_units: int) -> Money:
        return cls(minor_units=minor_units)

    @classmethod
    def parse(cls, typed: str) -> Money:
        """Turn text from outside into minor units, rounding half away from zero (`SPD-R02`).

        A float is refused: a monetary value is never a floating-point number (`SPD-R01`). Text that
        is not an amount is refused with what the member typed quoted back at them, which is section
        6's own rule for a value a person sent rather than a code the API holds.
        """
        if not isinstance(typed, str):
            raise TypeError("Money.parse takes text; a money value is never a float (SPD-R01)")
        match = _PARSE_RE.match(typed)
        body = match.group(2).replace(",", "") if match else ""
        if not body or not _BODY_RE.fullmatch(body) or not any(char.isdigit() for char in body):
            raise InvalidMoney(f"That is not an amount: {typed!r}.")
        try:
            amount = Decimal(body)
        except InvalidOperation as exc:  # pragma: no cover - the shape above already allows it
            raise InvalidMoney(f"That is not an amount: {typed!r}.") from exc
        if match is not None and match.group(1) == "-":
            amount = -amount
        cents = amount.quantize(_CENT, rounding=ROUND_HALF_UP)
        return cls.from_minor(int(cents * 100))

    @property
    def is_negative(self) -> bool:
        """`SPD-R03`: an expense is negative in the value itself."""
        return self.minor_units < 0

    @property
    def is_zero(self) -> bool:
        return self.minor_units == 0

    def __add__(self, other: Money) -> Money:
        return Money(self.minor_units + other.minor_units, self.currency)

    def __sub__(self, other: Money) -> Money:
        return Money(self.minor_units - other.minor_units, self.currency)

    def __neg__(self) -> Money:
        return Money(-self.minor_units, self.currency)

    def __abs__(self) -> Money:
        return Money(abs(self.minor_units), self.currency)

    def format(self, *, signed: bool = False) -> str:
        """`SPD-R08`: symbol, thousands separators, two decimals and an explicit sign.

        A negative amount always shows its sign. `signed=True` also marks a positive amount with
        `+`, which is what a delta needs so a rise is not read as a plain amount.
        """
        if self.minor_units < 0:
            mark = "-"
        elif signed and self.minor_units > 0:
            mark = "+"
        else:
            mark = ""
        whole, cents = divmod(abs(self.minor_units), 100)
        return f"{mark}{self.currency.symbol}{whole:,}.{cents:02d}"

    def as_a_decimal(self) -> str:
        """`ACC-R55`, `SPD-R01`: the amount as a file writes one — a sign, two decimals, no more.

        Not `format`, which is `SPD-R08`'s rendering for a screen: a file that is read back as a
        number carries no symbol and no thousands separators, so an amount is written exactly as it
        is and a re-import of the file parses the same minor units (`ACC-S52`).
        """
        whole, cents = divmod(abs(self.minor_units), 100)
        return f"{'-' if self.minor_units < 0 else ''}{whole}.{cents:02d}"


def sum_money(values: Iterable[Money]) -> Money:
    """Add amounts as integers, so no cent is lost (`SPD-R01`)."""
    return Money.from_minor(sum(value.minor_units for value in values))
