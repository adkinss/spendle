"""Matching a payment to a due date: `BIL-R22` to `BIL-R24`, and `BIL-R27`'s refusal.

`spendle.bills.domain.occurrences` is the dates a bill falls due on and the room around each of
them; this is what happens when a transaction arrives and one of those dates is what it paid.

**The six conditions of `BIL-R22` are read in one place.** Same account, an amount inside the
tolerance, the bill's text somewhere in the row's, the date inside the window, a date nobody has
settled, and a row that is not marked "leave out of reports" —
**...and they are read by name, not only as a yes or a no.** `the_conditions_a_row_failed` answers
with the clauses a row does not meet, in the order `R22` lists them, and `pays` is the emptiness of
that answer: one implementation rather than two readings that agree by hand. A screen needs the
names rather than the answer — `BIL-R34`'s second way into a price change is a member accepting "a
suggested match that the tolerance refused", and a member looking at the rows near a date decides
about each with every clause in front of them (`the_rows_that_failed_to_pay`).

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
from enum import StrEnum

from spendle.bills.domain.bills import Bill
from spendle.bills.domain.occurrences import Occurrence, the_window_of
from spendle.shared.domain.matching import MatchableRow

#: The pair a refusal is about: one bill and one transaction (`BIL-R27`).
type RefusedPair = tuple[str, str]
#: No refusals at all, which is the state of a household that has unmatched nothing.
NOTHING_REFUSED: frozenset[RefusedPair] = frozenset()


class Condition(StrEnum):
    """`BIL-R22`: one of the six things a transaction and a date have to agree about.

    Each name is the clause it is, named as a word rather than as a sentence, so a screen can write
    the sentence once for each (`SPD-R21`) and a test can hold one clause without the others. The
    order of the members is the order `R22` lists them in, which is the order
    `the_conditions_a_row_failed` reports them in.
    """

    SAME_ACCOUNT = "SAME_ACCOUNT"
    WITHIN_TOLERANCE = "WITHIN_TOLERANCE"
    MATCH_TEXT = "MATCH_TEXT"
    IN_WINDOW = "IN_WINDOW"
    NOT_SETTLED = "NOT_SETTLED"
    COUNTED_IN_REPORTS = "COUNTED_IN_REPORTS"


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


@dataclass(frozen=True)
class LinkCandidate:
    """`BIL-R22`, `BIL-R34`: one payment near a date that did not pay it, and the reasons.

    The reasons are all six clauses answered at once rather than the first that refused, because a
    member deciding whether to tie this row to that date is deciding about the whole row — and
    `BIL-R34`'s "suggested match that the tolerance refused" is the row whose only reason is the
    tolerance, which is why the reasons travel together rather than as one word.
    """

    row: MatchableRow
    failed: tuple[Condition, ...]

    @property
    def transaction_id(self) -> str:
        """`BIL-R26`: the row a link would name."""
        return self.row.transaction_id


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


def the_conditions_a_row_failed(
    bill: Bill, occurrence: Occurrence, row: MatchableRow
) -> tuple[Condition, ...]:
    """`BIL-R22`: which of the six conditions this row does not meet, in the order `R22` lists them.

    The whole of the rule, and the answer `pays` is the emptiness of: a row that failed nothing pays
    the date. Naming the conditions rather than refusing on the first is what lets a screen show a
    member *why* a row did not pay — `BIL-R34`'s second way into a price change is "a member accepts
    a suggested match that the tolerance refused", and the others are what tells a row that is
    nearly right from one that is not. A bill with no account fails the first condition for every
    row, because there is no account for a transaction to share (`BIL-R10` makes an account
    optional).
    """
    failed: list[Condition] = []
    if bill.account_id is None or bill.account_id != row.account_id:
        failed.append(Condition.SAME_ACCOUNT)
    if not is_within_the_tolerance(
        row.amount_minor,
        expected_amount_minor=occurrence.expected_amount_minor,
        tolerance_percent=bill.amount_tolerance_percent,
    ):
        failed.append(Condition.WITHIN_TOLERANCE)
    wanted = the_merchant_form(bill.match_text)
    if not wanted or wanted not in the_merchant_form(row.description):
        failed.append(Condition.MATCH_TEXT)
    if not the_window_of(occurrence, cadence=bill.cadence).holds(row.posted_date):
        failed.append(Condition.IN_WINDOW)
    if occurrence.is_settled:
        failed.append(Condition.NOT_SETTLED)
    if row.left_out_of_reports:
        failed.append(Condition.COUNTED_IN_REPORTS)
    return tuple(failed)


def pays(bill: Bill, occurrence: Occurrence, row: MatchableRow) -> bool:
    """`BIL-R22`: whether this transaction pays this date, on all six conditions.

    One line, because the six conditions are read in exactly one place:
    `the_conditions_a_row_failed` is the whole rule and this is the question a caller usually asks.
    """
    return not the_conditions_a_row_failed(bill, occurrence, row)


def the_rows_that_failed_to_pay(
    *, bill: Bill, occurrence: Occurrence, rows: Sequence[MatchableRow]
) -> list[LinkCandidate]:
    """`BIL-R22`, `BIL-R34`: the rows near this date that did not pay it, the nearest first.

    Every row that failed something is one a screen may offer a member, with the conditions it
    failed beside it (`spendle.bills.application.matching.ReadLinkCandidates`). The order is the
    distance from the date the member is looking at — a payment dated a day before it reads above
    one from three weeks before — and then the date and the row's id, so the same rows always come
    back in the same order whichever way a caller hands them over.
    """
    candidates = [
        LinkCandidate(row=row, failed=the_conditions_a_row_failed(bill, occurrence, row))
        for row in rows
    ]
    return sorted(
        (one for one in candidates if one.failed),
        key=lambda one: (
            abs((one.row.posted_date - occurrence.due_date).days),
            one.row.posted_date,
            one.row.transaction_id,
        ),
    )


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
