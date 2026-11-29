"""Money: `SPD-R01` to `SPD-R03` and `SPD-R08` (PLAN.md section 6, slice 0.3).

Every assertion here is about our own `spendle.shared.domain.money`, run against the real module.
"""

from __future__ import annotations

import pytest

from spendle.shared.domain.errors import InvalidMoney
from spendle.shared.domain.money import Currency, Money, sum_money


def test_money_parses_a_plain_amount_to_minor_units() -> None:
    """`SPD-R02`: an amount from outside becomes minor units, once, at the boundary."""
    assert Money.parse("1234.56").minor_units == 123456
    assert Money.parse("12").minor_units == 1200
    assert Money.parse("0.09").minor_units == 9


def test_money_parses_the_shapes_a_source_sends() -> None:
    """A sign, a currency symbol, thousands separators and bare decimals are all accepted."""
    assert Money.parse("$1,234.56").minor_units == 123456
    assert Money.parse("-1,234.56").minor_units == -123456
    assert Money.parse("+1,234.56").minor_units == 123456
    assert Money.parse(" -$1,234.56 ").minor_units == -123456
    assert Money.parse(".5").minor_units == 50
    assert Money.parse("1,000,000.00").minor_units == 100000000


def test_money_rounds_half_away_from_zero() -> None:
    """`SPD-R02`: a conversion rounds half away from zero, in both directions."""
    assert Money.parse("1.005").minor_units == 101
    assert Money.parse("-1.005").minor_units == -101
    assert Money.parse("2.675").minor_units == 268
    assert Money.parse("-2.675").minor_units == -268
    assert Money.parse("0.004").minor_units == 0
    assert Money.parse("0.005").minor_units == 1


def test_money_refuses_a_float() -> None:
    """`SPD-R01`: a monetary value is never held or converted as a floating-point number."""
    with pytest.raises(TypeError):
        Money.parse(1.5)  # type: ignore[arg-type]


def test_money_refuses_text_that_is_not_an_amount() -> None:
    """Text that is not an amount is refused by name, not silently turned into zero."""
    for text in ("", "abc", "--1", "1.2.3", "$"):
        with pytest.raises(InvalidMoney):
            Money.parse(text)


def test_money_adds_subtracts_and_negates_exactly() -> None:
    """`SPD-R01`: computed as integers, so no cent is lost."""
    assert (Money.from_minor(150) + Money.from_minor(-50)).minor_units == 100
    assert (Money.from_minor(150) - Money.from_minor(250)).minor_units == -100
    assert (-Money.from_minor(150)).minor_units == -150
    assert abs(Money.from_minor(-150)).minor_units == 150
    assert sum_money([Money.from_minor(99), Money.from_minor(1)]).minor_units == 100
    assert sum_money([]).minor_units == 0


def test_money_is_not_a_float_and_never_equals_one() -> None:
    """`SPD-R01`: the same amount is never equal to a float, however close the number looks."""
    as_a_float: object = 1.0
    assert Money.from_minor(100) != as_a_float
    assert Money.from_minor(100).minor_units == 100
    assert isinstance(Money.from_minor(100).minor_units, int)


def test_money_carries_its_sign() -> None:
    """`SPD-R03`: an expense is negative and income is positive in the value itself."""
    assert Money.parse("-10.00").is_negative
    assert not Money.parse("10.00").is_negative
    assert Money.from_minor(0).is_zero
    assert not Money.from_minor(1).is_zero


def test_money_renders_with_symbol_separators_two_decimals_and_sign() -> None:
    """`SPD-R08`: symbol, thousands separators, two decimals and an explicit negative sign."""
    assert Money.from_minor(123456).format() == "$1,234.56"
    assert Money.from_minor(-123456).format() == "-$1,234.56"
    assert Money.from_minor(100000000).format() == "$1,000,000.00"
    assert Money.from_minor(-5).format() == "-$0.05"
    assert Money.from_minor(0).format() == "$0.00"
    assert Money.from_minor(100).format() == "$1.00"


def test_money_renders_a_delta_with_an_explicit_sign() -> None:
    """`SPD-R08`: a delta shows its direction, so a rise is not mistaken for a plain amount."""
    assert Money.from_minor(123456).format(signed=True) == "+$1,234.56"
    assert Money.from_minor(-123456).format(signed=True) == "-$1,234.56"
    assert Money.from_minor(0).format(signed=True) == "$0.00"


def test_money_is_the_households_single_currency() -> None:
    """`SPD-R07`: one currency, and its symbol is what rendering uses."""
    assert Money.parse("1.00").currency is Currency.USD
    assert Currency.USD.symbol == "$"


@pytest.mark.parametrize(
    "text",
    ["0.00", "1.00", "-1.00", "123.45", "-123.45", "99999.99", "$1,000,000.00", "-0.01"],
)
def test_money_rendering_round_trips_through_parsing(text: str) -> None:
    """What rendering prints, parsing reads back: the two halves agree."""
    assert Money.parse(Money.parse(text).format()).minor_units == Money.parse(text).minor_units
