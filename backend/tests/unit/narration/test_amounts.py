"""The amount check, and the window a stored answer is reused in: `LLM-R18`, `LLM-R19` (slice 10.4).

`LLM-R19` is the one rule of this area that judges a provider rather than calling one: every money
amount in a narration has to equal one of the amounts in the payload it was given, and an answer
that names an amount of its own is thrown away whole. It is decided here, over two pieces of text
and nothing else, because it is the rule that decides whether a member reads the provider's words.

**The comparison is by magnitude, and that is the reading the approved mock rests on.** A payload
writes spending as a negative decimal (`-286.14`, `ACC-R55`) while the approved `summary.html` card
writes it the way a person reads it (`$286.14`), and `INS-R03` prints a figure as what was spent
rather than as a minus — so a check that compared signed values would throw away the very card the
user approved. A sign in an answer is therefore the same amount, not a different one.

**A money amount is what a person writes money as** (`SPD-R08`): a currency symbol, thousands
separators, or a decimal part. A count is written as a whole number, so "over 90 days", "24 November
2026" and "3 bills" name no amount and are judged as nothing. A number with a decimal part is read
as money even without a symbol, which is the conservative way round: an answer that writes `9999.00`
is discarded rather than shown, and nothing is ever shown that the body does not hold.
"""

from __future__ import annotations

from datetime import timedelta

from spendle.narration.domain.amounts import (
    the_amounts_a_narration_names,
    the_amounts_in_a_payload,
    the_amounts_of_its_own,
    the_reason_a_narration_was_discarded,
)
from spendle.narration.domain.narrations import REUSE_WINDOW
from spendle.shared.domain.money import Money

#: `LLM-R12`: a body of the shape the approved `preview.html` draws, holding the amounts the
#: approved `summary.html` card names.
PAYLOAD = (
    '{"as_of": "2026-11-15", "month": "2026-11",'
    ' "categories": [{"name": "Groceries", "spent": "-286.14"},'
    ' {"name": "Uncategorized", "spent": "-80.00"}],'
    ' "forecast": [{"label": "November 2026, actual", "amount": "-812.47"}],'
    ' "bills": [{"category": "Internet", "amount": "-64.50", "due": "2026-11-19"}],'
    ' "insights": [{"rule": "BANK_FEES", "severity": "INFO", "figures": ["90.00", "30.00"]}]}'
)
#: `LLM-R19`: the card's own prose, whose every amount is one the body holds.
SOUND = (
    "November has cost $812.47 so far. Groceries is the largest category at $286.14, and a bill of "
    "$64.50 is due on 19 November 2026. Fees have cost $90.00 over 90 days, about $30.00 a month."
)
#: `LLM-R19`: an answer that names one amount the body holds and one it does not.
INVENTED = "November has cost $812.47 so far, and $9,999.00 on something else entirely."


def test_the_amounts_in_a_payload_are_read_as_magnitudes() -> None:
    """`LLM-R19`, `ACC-R55`: the body's decimals, as what was spent rather than as a sign."""
    assert the_amounts_in_a_payload(PAYLOAD) == {28614, 8000, 81247, 6450, 9000, 3000}


def test_the_amounts_a_narration_names_are_the_amounts_a_person_writes() -> None:
    """`LLM-R19`, `SPD-R08`: a symbol, separators or a decimal part — and a sign is a sign."""
    assert the_amounts_a_narration_names("$1,204.00") == (Money.from_minor(120400),)
    assert the_amounts_a_narration_names("1204.00") == (Money.from_minor(120400),)
    assert the_amounts_a_narration_names("1,204") == (Money.from_minor(120400),)
    assert the_amounts_a_narration_names("$90") == (Money.from_minor(9000),)
    assert the_amounts_a_narration_names("-$64.20") == (Money.from_minor(-6420),)


def test_a_count_or_a_date_is_not_a_money_amount() -> None:
    """`LLM-R19`: a whole number with no symbol is a count or a date, so it names no amount."""
    assert the_amounts_a_narration_names("over 90 days, on 24 November 2026, 3 bills") == ()
    assert the_amounts_a_narration_names("due 2026-11-19") == ()


def test_an_answer_that_names_only_the_bodys_own_amounts_names_none_of_its_own() -> None:
    """`LLM-R19`: the approved card's own prose, which is kept as it stands."""
    assert the_amounts_of_its_own(payload=PAYLOAD, narration=SOUND) == ()


def test_an_answer_that_names_an_amount_of_its_own_is_found() -> None:
    """`LLM-R19`: the invented amount, and only it, is what the check reports."""
    assert the_amounts_of_its_own(payload=PAYLOAD, narration=INVENTED) == (
        Money.from_minor(999900),
    )


def test_the_reason_a_narration_was_discarded_names_the_amounts() -> None:
    """`LLM-R20`, `LLM-R25`: the sentence the record keeps, which makes a discard visible."""
    reason = the_reason_a_narration_was_discarded((Money.from_minor(999900),))
    assert "$9,999.00" in reason
    assert "not in the figures it was given" in reason


def test_LLM_R18_a_stored_answer_is_reused_for_twenty_four_hours() -> None:
    """`LLM-R18`: the window is the domain's own, so the one number is written in one place."""
    assert timedelta(hours=24) == REUSE_WINDOW
