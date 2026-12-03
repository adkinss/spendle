"""Matching a payment to a due date: `BIL-R22` to `BIL-R24`, and `BIL-R27`'s refusal.

`spendle.bills.domain.occurrences` is the dates a bill falls due on and the room around each of
them; this is what happens when a transaction arrives and one of those dates is what it paid.

**The six conditions of `BIL-R22` are read in one place.** Same account, an amount inside the
tolerance, the bill's text somewhere in the row's, the date inside the window, a date nobody has
settled, and a row that is not marked "leave out of reports" — `pays` is all six, and every caller
that asks whether a row pays a date asks that one function.

**"The merchant or description" is one text, in one form.** A row's merchant is `ACC-R24`'s form
of its description — uppercased, punctuation stripped, whitespace collapsed — and `BIL-R14` makes
a confirmed bill's match text that very merchant, so `the_merchant_form` is applied to both sides
and two spellings of one text are one text here: a bill found among `SQ *COFFEE CO.` rows still
pays `Sq Coffee Co`, and a member's own shorter text pays a row whose description carries it. A
payee is not consulted, because the merchant `BIL-R22` names is the description's own form rather
than a second text (`spendle.shared.domain.matching`). A match text whose own form is nothing
matches nothing rather than everything.

**The room around an amount** is `BIL-R23`'s percentage of the expected amount in whole minor
units: 10 per cent of 1599 is 159, so a payment 160 away from it is outside — a fraction of a
minor unit is not room a payment may use. Nought per cent is the exact match a bill may require.

**One-to-one, and both ties fall the same way.** `BIL-R24` says the nearer occurrence is paid and
the earlier transaction pays it, so `the_payments_of` takes the rows in date order and each takes
the nearest date still open: two dates and one transaction come out as the nearer one, two
transactions and one date as the earlier one, and a date is claimed once for the run (`SPD-R21`).
The order is `(posted_date, transaction_id)`, so the same rows always give the same answer
whichever order a caller hands them over in.

**Two readings this slice takes where the spec is silent, each written here because it is decided
here.** A date a member **skipped** is not paid: `BIL-R22` names the date that is "not yet paid"
and says nothing about a skipped one, and a skip is a member's own answer about that date — the
reading `BIL-R20` already takes for a recomputation, so a payment does not quietly undo what they
said. And a **paused** bill's dates *are* paid: `BIL-R21` stops a paused bill being counted as
committed (`FCT-R09`) and moves nothing else, and the six conditions name no state of a bill.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from spendle.bills.domain.bills import Bill
from spendle.bills.domain.occurrences import Occurrence, the_window_of
from spendle.shared.domain.matching import MatchableRow

#: The pair a refusal is about: one bill and one transaction (`BIL-R27`).
type RefusedPair = tuple[str, str]
#: No refusals at all, which is the state of a household that has unmatched nothing.
NOTHING_REFUSED: frozenset[RefusedPair] = frozenset()


@dataclass(frozen=True)
class OpenDate:
    """`BIL-R22`: a date nobody has settled, with the bill whose date it is."""

    bill: Bill
    occurrence: Occurrence


@dataclass(frozen=True)
class Payment:
    """`BIL-R22`: one date a transaction pays, and which transaction pays it."""

    occurrence: Occurrence
    transaction_id: str


def the_merchant_form(text: str) -> str:
    """`BIL-R22` with `ACC-R24`: the form a bill's text and a row's merchant are compared in.

    `ACC-R24`'s own rule read on this side of the boundary — uppercased, every character that is
    not a letter or a digit turned into a space, runs of spaces collapsed, the ends trimmed — so a
    member's text and a source's description meet in the one form detection groups by rather than
    in two forms that agree by hand.
    """
    as_words = "".join(character if character.isalnum() else " " for character in text.upper())
    return " ".join(as_words.split())


def the_room_in_minor_units(expected_amount_minor: int, *, tolerance_percent: int) -> int:
    """`BIL-R23`: how far a payment may sit from an expected amount, in whole minor units."""
    return abs(expected_amount_minor) * tolerance_percent // 100


def is_within_the_tolerance(
    amount_minor: int, *, expected_amount_minor: int, tolerance_percent: int
) -> bool:
    """`BIL-R22`, `BIL-R23`: whether an amount is close enough to the expected one to pay it.

    The two amounts are compared as signed minor units, which is what `SPD-R01` makes them: a bill
    expecting money to leave and a payment of money leaving are negative on both sides, and a
    payment of the wrong direction is further from the expected amount than any room allows.
    """
    room = the_room_in_minor_units(expected_amount_minor, tolerance_percent=tolerance_percent)
    return abs(amount_minor - expected_amount_minor) <= room


def pays(bill: Bill, occurrence: Occurrence, row: MatchableRow) -> bool:
    """`BIL-R22`: whether this transaction pays this date, on all six conditions.

    The conditions are asked in the order the requirement lists them, so the first one that
    refuses is the one a reader would name — and a bill with no account refuses everything,
    because there is no account for a transaction to share (`BIL-R10` makes an account optional on
    a bill).
    """
    if occurrence.is_settled:
        return False
    if bill.account_id is None or bill.account_id != row.account_id:
        return False
    if row.left_out_of_reports:
        return False
    if not is_within_the_tolerance(
        row.amount_minor,
        expected_amount_minor=occurrence.expected_amount_minor,
        tolerance_percent=bill.amount_tolerance_percent,
    ):
        return False
    wanted = the_merchant_form(bill.match_text)
    if not wanted or wanted not in the_merchant_form(row.description):
        return False
    return the_window_of(occurrence, cadence=bill.cadence).holds(row.posted_date)


def the_days_a_payment_may_fall_in(open_dates: Sequence[OpenDate]) -> tuple[date, date] | None:
    """`BIL-R22`, `BIL-R25`: the earliest and the latest day any of these dates could be paid on.

    What a caller reads before fetching rows to match against: the window is the only condition
    that is about a *day* rather than about a row, so the rows worth reading are the ones inside
    this span and a household's whole history need not be. Nothing open means no span at all.
    """
    if not open_dates:
        return None
    windows = [the_window_of(one.occurrence, cadence=one.bill.cadence) for one in open_dates]
    return (
        min(window.starts_on for window in windows),
        max(window.ends_on for window in windows),
    )


def the_payments_of(
    *,
    open_dates: Sequence[OpenDate],
    rows: Sequence[MatchableRow],
    unmatched: frozenset[RefusedPair] = NOTHING_REFUSED,
) -> list[Payment]:
    """`BIL-R22`, `BIL-R24`, `BIL-R27`: what these rows pay, one date each and no date twice.

    The rows are taken in date order — the earlier one pays the date it could have paid, which is
    `BIL-R24`'s second half — and each takes the nearest date still open, which is its first. What
    a member has unmatched is passed in as the pairs to leave alone (`BIL-R27`), because it is the
    caller that knows the household's refusals and this that knows what a match is.
    """
    claimed: set[str] = set()
    payments: list[Payment] = []
    for row in sorted(rows, key=lambda one: (one.posted_date, one.transaction_id)):
        might_pay = [
            one
            for one in open_dates
            if one.occurrence.id not in claimed
            and (one.bill.id, row.transaction_id) not in unmatched
            and pays(one.bill, one.occurrence, row)
        ]
        if not might_pay:
            continue
        nearest = min(
            might_pay,
            key=lambda one: (
                abs((one.occurrence.due_date - row.posted_date).days),
                one.occurrence.due_date,
                one.occurrence.id,
            ),
        )
        claimed.add(nearest.occurrence.id)
        payments.append(Payment(occurrence=nearest.occurrence, transaction_id=row.transaction_id))
    return payments
