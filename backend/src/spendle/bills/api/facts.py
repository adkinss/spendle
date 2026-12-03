"""What a response tells a client about a bill, its dates, its proposals and its prices.
The conventions are the parent spec's, and the same ones `spendle.accounts.api.facts` and
`spendle.categories.api.facts` follow: money crosses the wire in minor units (`SPD-R01`), every
instant is written as the zone it was stored in (`SPD-R05`), and a date of a bill is a plain
calendar day rather than an instant (`SPD-R04`). What a screen *does* with a figure — the symbol,
the separators, the explicit sign (`SPD-R08`) — belongs to the screen, so nothing here is sent
already formatted.

Three shapes are worth saying out loud. A **state and its text** cross together (`BIL-R29`,
`BIL-R31`): the state is the word a screen branches on and the text is the sentence a member reads,
and the days a due-soon date names are inside that sentence rather than as a figure a screen would
have to count for itself. A **bill's next date** crosses with the bill (`BIL-R29`), which is the
answer the approved `bills.html` needed and no read gave before slice 5.7 — and it is `null` for a
bill whose every date has been answered, which is the state of having nothing to do rather than a
sixth state. And a **reason a row did not pay a date** crosses as the name of the condition
(`spendle.bills.domain.matching.Condition`), never as a sentence: `BIL-R34`'s "suggested match that
the tolerance refused" and the other five are sentences the *screen* writes once each.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from spendle.bills.domain.bills import Bill
from spendle.bills.domain.candidates import StoredCandidate
from spendle.bills.domain.dismissals import Dismissal, ShownDismissal, as_shown
from spendle.bills.domain.matching import LinkCandidate
from spendle.bills.domain.occurrences import Occurrence
from spendle.bills.domain.prices import PriceChange
from spendle.bills.domain.states import BillWithItsNextDate, ShownOccurrence, UpcomingEntry


class BillFacts(BaseModel):
    """`BIL-R10`: one bill, with exactly the facts the requirement lists."""

    id: str
    description: str
    kind: str
    expected_amount_minor: int
    cadence: str | None
    next_due_date: str
    account_id: str | None
    category_id: str | None
    match_text: str
    amount_tolerance_percent: int
    state: str
    candidate_id: str | None
    created_at: str


class OccurrenceFacts(BaseModel):
    """`BIL-R16`: one date a bill falls due on, as the table holds it.

    The amount is the row's own rather than the bill's current expectation, which is what makes
    `BIL-R35`'s accepted price a change to the open rows while a settled row keeps what was actually
    expected of it. The two marks are a member's own: the transaction that pays it (`BIL-R22`) and
    the skip they made (`BIL-R30`).
    """

    id: str
    bill_id: str
    due_date: str
    expected_amount_minor: int
    paid_transaction_id: str | None
    skipped_at: str | None
    skipped_by_member_id: str | None
    created_at: str


class ShownOccurrenceFacts(OccurrenceFacts):
    """`BIL-R29`, `BIL-R31`: one date, with the state it is in and the words a screen shows for it.

    The row's own facts are the row's and sit at one level rather than nested under a second name: a
    date, the amount it expects, the transaction that paid it and the skip a member made are all
    facts of the same row, and a client reading `occurrence.occurrence.due_date` would be reading a
    structure this record does not have. What the derivation adds is the state and its text, the two
    facts `R29` and `R31` are about.
    """

    state: str
    text: str


class BillWithItsNextDateFacts(BaseModel):
    """`BIL-R29`: one bill of the list, with the state of the date it falls due on next.

    `next` is nothing for a bill whose every date has been answered: it is a bill with nothing to do
    rather than one in a state of its own, and the list draws it without a figure rather than with
    an invented one.
    """

    bill: BillFacts
    next: ShownOccurrenceFacts | None


class BillsFacts(BaseModel):
    """`BIL-R19`'s list, soonest due first (`BIL-R36`'s scope already applied)."""

    bills: list[BillWithItsNextDateFacts]


class MadeBillFacts(BaseModel):
    """The bill a confirmation, an addition or a change leaves behind (`BIL-R11`, `R13`, `R19`)."""

    bill: BillFacts


class OccurrencesFacts(BaseModel):
    """`BIL-R16`: one bill's dates, by date, each with its state."""

    occurrences: list[ShownOccurrenceFacts]


class MadeOccurrenceFacts(BaseModel):
    """The date a link, an unlink or a skip leaves behind (`BIL-R26`, `BIL-R30`)."""

    occurrence: OccurrenceFacts


class UpcomingEntryFacts(BaseModel):
    """`BIL-R33`: one entry of the next thirty days — the bill, the date, its state and its account.

    The five facts `R33` asks an entry to name are all here: the bill, the amount (the date's own),
    the date, the state and the account, which is the bill's own optional one.
    """

    bill: BillFacts
    occurrence: ShownOccurrenceFacts


class UpcomingFacts(BaseModel):
    """`BIL-R33`: the next thirty days, by date."""

    entries: list[UpcomingEntryFacts]


class CandidateFacts(BaseModel):
    """`BIL-R07`, `BIL-R14`: one group detection found, and the four facts a bill is prefilled
    with."""

    id: str
    merchant: str
    account_id: str
    cadence: str
    day: int | None
    expected_amount_minor: int
    occurrences: int
    last_posted_date: str
    first_seen_at: str
    last_seen_at: str


class CandidatesFacts(BaseModel):
    """`BIL-R11`: the proposals no bill has come from yet."""

    candidates: list[CandidateFacts]


class DismissalFacts(BaseModel):
    """`BIL-R11`, `BIL-R12`: one group a member said no to, and the window it holds.

    `keeps_it_away_until` is the instant the six months are up, which is what a member deciding
    whether to restore it by hand is deciding about; `in_force` says whether it is still holding,
    and the two are separate facts because a restored one is not in force while its window is
    unchanged.
    """

    id: str
    merchant: str
    account_id: str
    cadence: str
    dismissed_by_member_id: str
    dismissed_at: str
    keeps_it_away_until: str
    in_force: bool
    restored_by_member_id: str | None
    restored_at: str | None


class DismissalsFacts(BaseModel):
    """`BIL-R12`: the groups a member has answered "no" to."""

    dismissals: list[DismissalFacts]


class MadeDismissalFacts(BaseModel):
    """The record a dismissal or a restore leaves behind (`BIL-R11`, `BIL-R12`)."""

    dismissal: DismissalFacts


class PriceChangeFacts(BaseModel):
    """`BIL-R34`, `BIL-R35`: one price a bill moved to, and whether a member has accepted it."""

    id: str
    bill_id: str
    previous_amount_minor: int
    new_amount_minor: int
    changed_on: str
    transaction_id: str
    recorded_at: str
    accepted_at: str | None
    accepted_by_member_id: str | None


class PricesFacts(BaseModel):
    """`BIL-R34`: one bill's price history, oldest first."""

    prices: list[PriceChangeFacts]


class LinkCandidateFacts(BaseModel):
    """`BIL-R22`, `BIL-R34`: one payment near a date that did not pay it, and what it failed.

    The row crosses as the five facts a member weighs it by — the account it is on, its date, its
    amount, what it says and whether it is left out of reports — because a member deciding whether
    to tie it to the date is deciding about the whole row, and a screen that showed only the failing
    condition would hide the rest.
    """

    transaction_id: str
    account_id: str
    posted_date: str
    amount_minor: int
    description: str
    left_out_of_reports: bool
    failed: list[str]


class LinkCandidatesFacts(BaseModel):
    """`BIL-R22`: the rows near one date that did not pay it, the nearest first."""

    candidates: list[LinkCandidateFacts]


def bill_facts(bill: Bill) -> BillFacts:
    """`BIL-R10`: one bill as a client is told about it."""
    return BillFacts(
        id=bill.id,
        description=bill.description,
        kind=bill.kind.value,
        expected_amount_minor=bill.expected_amount_minor,
        cadence=None if bill.cadence is None else bill.cadence.value,
        next_due_date=bill.next_due_date.isoformat(),
        account_id=bill.account_id,
        category_id=bill.category_id,
        match_text=bill.match_text,
        amount_tolerance_percent=bill.amount_tolerance_percent,
        state=bill.state.value,
        candidate_id=bill.candidate_id,
        created_at=bill.created_at.isoformat(),
    )


def occurrence_facts(occurrence: Occurrence) -> OccurrenceFacts:
    """`BIL-R16`: one date as a client is told about it."""
    return OccurrenceFacts(
        id=occurrence.id,
        bill_id=occurrence.bill_id,
        due_date=occurrence.due_date.isoformat(),
        expected_amount_minor=occurrence.expected_amount_minor,
        paid_transaction_id=occurrence.paid_transaction_id,
        skipped_at=None if occurrence.skipped_at is None else occurrence.skipped_at.isoformat(),
        skipped_by_member_id=occurrence.skipped_by_member_id,
        created_at=occurrence.created_at.isoformat(),
    )


def shown_occurrence_facts(shown: ShownOccurrence) -> ShownOccurrenceFacts:
    """`BIL-R29`, `BIL-R31`: one date with its state and the words a screen shows for it.

    Built from the row's own facts rather than beside them, so the two shapes cannot drift apart:
    the list, a bill's dates and the upcoming entries all answer a date this way, and one builder is
    what makes them one shape.
    """
    return ShownOccurrenceFacts(
        **occurrence_facts(shown.occurrence).model_dump(), state=shown.state.value, text=shown.text
    )


def bills_with_next_dates_facts(listed: list[BillWithItsNextDate]) -> BillsFacts:
    """`BIL-R29`: the list, each bill with the state of its next date."""
    return BillsFacts(
        bills=[
            BillWithItsNextDateFacts(
                bill=bill_facts(one.bill),
                next=None if one.next is None else shown_occurrence_facts(one.next),
            )
            for one in listed
        ]
    )


def upcoming_facts(entries: list[UpcomingEntry]) -> UpcomingFacts:
    """`BIL-R33`: the next thirty days, each entry naming the five facts the requirement lists."""
    return UpcomingFacts(
        entries=[
            UpcomingEntryFacts(
                bill=bill_facts(one.bill), occurrence=shown_occurrence_facts(one.shown)
            )
            for one in entries
        ]
    )


def candidate_facts(candidate: StoredCandidate) -> CandidateFacts:
    """`BIL-R07`, `BIL-R14`: one proposal as a client is told about it."""
    return CandidateFacts(
        id=candidate.id,
        merchant=candidate.merchant,
        account_id=candidate.account_id,
        cadence=candidate.cadence.value,
        day=candidate.day,
        expected_amount_minor=candidate.expected_amount_minor,
        occurrences=candidate.occurrences,
        last_posted_date=candidate.last_posted_date.isoformat(),
        first_seen_at=candidate.first_seen_at.isoformat(),
        last_seen_at=candidate.last_seen_at.isoformat(),
    )


def dismissal_facts(shown: ShownDismissal) -> DismissalFacts:
    """`BIL-R12`: one dismissal as a client is told about it, with the window it holds."""
    held = shown.dismissal
    return DismissalFacts(
        id=held.id,
        merchant=held.merchant,
        account_id=held.account_id,
        cadence=held.cadence.value,
        dismissed_by_member_id=held.dismissed_by_member_id,
        dismissed_at=held.dismissed_at.isoformat(),
        keeps_it_away_until=shown.keeps_it_away_until.isoformat(),
        in_force=shown.in_force,
        restored_by_member_id=held.restored_by_member_id,
        restored_at=None if held.restored_at is None else held.restored_at.isoformat(),
    )


def made_dismissal_facts(dismissal: Dismissal, *, now: datetime) -> DismissalFacts:
    """`BIL-R11`, `BIL-R12`: the record a dismiss or a restore leaves, read as the list reads one.

    The window is worked out by the domain's own `as_shown` rather than again here, so the answer to
    an act and the answer to a read cannot disagree about when a group comes back.
    """
    return dismissal_facts(as_shown(dismissal, now=now))


def price_change_facts(change: PriceChange) -> PriceChangeFacts:
    """`BIL-R34`, `BIL-R35`: one price entry as a client is told about it."""
    return PriceChangeFacts(
        id=change.id,
        bill_id=change.bill_id,
        previous_amount_minor=change.previous_amount_minor,
        new_amount_minor=change.new_amount_minor,
        changed_on=change.changed_on.isoformat(),
        transaction_id=change.transaction_id,
        recorded_at=change.recorded_at.isoformat(),
        accepted_at=None if change.accepted_at is None else change.accepted_at.isoformat(),
        accepted_by_member_id=change.accepted_by_member_id,
    )


def link_candidate_facts(candidate: LinkCandidate) -> LinkCandidateFacts:
    """`BIL-R22`: one row near a date that did not pay it, with the conditions it failed."""
    return LinkCandidateFacts(
        transaction_id=candidate.row.transaction_id,
        account_id=candidate.row.account_id,
        posted_date=candidate.row.posted_date.isoformat(),
        amount_minor=candidate.row.amount_minor,
        description=candidate.row.description,
        left_out_of_reports=candidate.row.left_out_of_reports,
        failed=[condition.value for condition in candidate.failed],
    )
