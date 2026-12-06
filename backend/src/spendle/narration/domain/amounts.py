"""The amount check: every amount a narration names has to be one the body holds (`LLM-R19`).

`LLM-R16` tells the provider to use no figure other than the body's own, and `LLM-R19` is the rule
that holds it to that: an answer that names an amount of its own is thrown away whole, and what a
member is left with is the rule-based insights of `007`. This module is that judgement, over two
pieces of text and nothing else — no database, no clock and no provider.

**What counts as a money amount is what a person writes money as** (`SPD-R08`): a currency symbol, a
thousands separator, or a decimal part. A count is written as a whole number — "over 90 days", "24
November 2026", "3 bills" — so it names no amount and is judged as nothing. A number with a decimal
part is read as money even without a symbol, which is the conservative way round: an answer that
writes `9999.00` is discarded rather than shown, and nothing is ever shown that the body lacks.

**And the comparison is by magnitude**, because that is the reading the approved mock rests on. A
body writes spending as a negative decimal (`-286.14`, `ACC-R55`) while the approved `summary.html`
card writes it as a person reads it (`$286.14`), and `INS-R03` prints a figure as what was spent
rather than as a minus. A check that compared signed values would throw away the very card the user
approved, so a sign in an answer is the same amount rather than a different one.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator, Mapping, Sequence

from spendle.shared.domain.errors import InvalidMoney
from spendle.shared.domain.money import Money

#: A number as one is written, with the sign and the symbol a person may put in front of it. Whether
#: a match is *money* is decided below: the symbol, a thousands separator or a decimal part is what
#: makes it an amount rather than a count. The body's own digits come first and last, so a comma
#: that is punctuation — the one after "2026," — is not read as a separator.
_MONEY = re.compile(
    r"(?<![\w.$])(?P<sign>[-+])?\s*(?P<symbol>\$)?\s*(?P<body>\d(?:[\d,]*\d)?(?:\.\d+)?)"
)


def the_amounts_a_narration_names(text: str) -> tuple[Money, ...]:
    """`LLM-R19`, `SPD-R08`: every money amount the answer names, in the order it names them."""
    named: list[Money] = []
    for found in _MONEY.finditer(text):
        body = found.group("body")
        if not (found.group("symbol") or "," in body or "." in body):
            # A whole number with no symbol and no separator is a count or a date, not an amount.
            continue
        try:
            named.append(Money.parse(f"{found.group('sign') or ''}{body}"))
        except InvalidMoney:  # pragma: no cover - the shape above already allows only amounts
            continue
    return tuple(named)


def the_amounts_in_a_payload(payload: str) -> frozenset[int]:
    """`LLM-R19`, `ACC-R55`: every amount the body holds, as the magnitude of what was spent.

    The body is read as the JSON it is and every string in it is tried as an amount, so this rule
    names no field of the body's shape: an amount is an amount wherever the body keeps it
    (`LLM-R12`). The magnitudes are minor units, which is what an answer's own amounts are compared
    against.
    """
    held: set[int] = set()
    for value in _every_string(json.loads(payload)):
        try:
            amount = Money.parse(value)
        except InvalidMoney:
            continue
        held.add(abs(amount.minor_units))
    return frozenset(held)


def the_amounts_of_its_own(*, payload: str, narration: str) -> tuple[Money, ...]:
    """`LLM-R19`: the amounts the answer names that the body does not hold, in the order it names.

    Each one is reported once, however many times an answer repeats it, because what a reason says
    is which amounts were invented rather than how often they were written down.
    """
    held = the_amounts_in_a_payload(payload)
    own: list[Money] = []
    seen: set[int] = set()
    for amount in the_amounts_a_narration_names(narration):
        magnitude = abs(amount.minor_units)
        if magnitude in held or magnitude in seen:
            continue
        seen.add(magnitude)
        own.append(amount)
    return tuple(own)


def the_reason_a_narration_was_discarded(amounts: Sequence[Money]) -> str:
    """`LLM-R20`, `LLM-R25`: the sentence a discarded narration is recorded with.

    It names the amounts, because `LLM-R20` makes a provider that invents figures visible to the
    Owner and a reason that said only "an amount of its own" would leave the Owner to guess which.
    """
    named = ", ".join(amount.format() for amount in amounts)
    return f"it named an amount that is not in the figures it was given: {named}"


def _every_string(value: object) -> Iterator[str]:
    """Every string a parsed JSON body holds, wherever in it the string sits."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for one in value.values():
            yield from _every_string(one)
    elif isinstance(value, Sequence):
        for one in value:
            yield from _every_string(one)
