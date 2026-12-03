"""The acts on a bill and on a proposal: `BIL-S10` to `S18`, and `BIL-R10` to `R21` behind them.

Every rule these apply lives in `domain/`; what is here is the order and the transaction — who is
asked first (`IDN-R50`), what is read, and what is written together, which is the row, the
schedule and the record in the trail (`BIL-R38`, `SPD-R26`).

**The role is refused before anything is read.** `BIL-R15` says a Viewer reads bills and confirms,
dismisses, adds, changes, pauses and resumes none of them, so `viewer.require_can_write()` is the
first statement of every act that writes — which is what makes `BIL-S13`'s "each attempt is
refused by role" a fact about the refusal rather than about a rollback.

**The lookups are one shape.** A bill, a candidate and a dismissal are each read by the viewer's own
household (`IDN-R49`), so an id of another household and an id that names nothing get the same
refusal; `readable_bill` is that shape for every read and act of the area
(`spendle.bills.application.readable`, which adds `BIL-R36`'s scope to it), and `readable_candidate`
and the dismissal lookup are it once each here.

**Which bills a member may read is read once per list.** `BIL-R36` is applied by filtering the
household's own list against the ids the accounts area answers with (`BIL-R36`'s port, read through
`readable.the_accounts_the_member_may_read`), so the same one answer is what `ReadBills` filters and
what every single-bill lookup is checked against.

**A bill and its dates are written together.** `BIL-R16` makes the occurrences part of what
confirming and adding a bill means, so `give_the_bill_its_dates` is called inside the act that
made the bill, and `BIL-R19`'s recomputation inside the act that changed it: one transaction, so a
bill is never stored without the dates it falls due in.

**And the dates are matched as soon as they exist.** `BIL-R25` says matching runs when a bill's
due dates are recomputed, which is the same three acts: a bill confirmed from the rows that formed
a group pays those rows' dates where they fall in a window, and a bill whose date a member moved
picks up whatever the household already holds. `match_the_dates_written` is that call, it writes
no record of its own (`BIL-R38` lists the acts on a bill, and a match the rule finds is nobody's
act), and a pause or a resume runs it not at all: neither moves a date.

**Two refusals this slice adds that no requirement names**, each written where it is decided: a
candidate a bill already came from is neither confirmed nor dismissed (`CandidateIsAlreadyABill`),
and a dismissal already restored is not restored again (`DismissalAlreadyRestored`). Both are the
shape phase 4 settled for its own two (`CAT-R08`, `CAT-R21`): the act that cannot mean anything is
refused with a code rather than reaching the schema as a failure. Slice 5.3's pair are the same
shape and live in the domain, where the state move is decided (`paused`, `resumed`).
"""

from __future__ import annotations

from datetime import date, datetime

from spendle.bills.application.matching import match_the_dates_written
from spendle.bills.application.ports import Database, Repositories
from spendle.bills.application.readable import readable_bill, the_accounts_the_member_may_read
from spendle.bills.domain.bills import (
    DEFAULT_AMOUNT_TOLERANCE_PERCENT,
    NO_CHANGES,
    Bill,
    BillChanges,
    BillKind,
    bill_added_by_hand,
    bill_confirmed_from,
    changed,
    paused,
    resumed,
)
from spendle.bills.domain.candidates import StoredCandidate
from spendle.bills.domain.detection import Cadence
from spendle.bills.domain.dismissals import (
    Dismissal,
    ShownDismissal,
    as_shown,
    dismissal_of,
    restored,
)
from spendle.bills.domain.errors import (
    CandidateIsAlreadyABill,
    CandidateNotFound,
    DismissalNotFound,
)
from spendle.bills.domain.occurrences import (
    Occurrence,
    an_occurrence_of,
    the_dates_of,
    the_day_to_count_from,
    the_settled_ones,
)
from spendle.bills.domain.visibility import (
    the_bills_a_member_may_read,
    the_dismissals_a_member_may_read,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51`, `BIL-R38`: the acts of this slice, each under its own name in the trail.
BILL_CONFIRMED_KIND = "bill_confirmed"
BILL_ADDED_KIND = "bill_added"
BILL_CHANGED_KIND = "bill_changed"
BILL_PAUSED_KIND = "bill_paused"
BILL_RESUMED_KIND = "bill_resumed"
CANDIDATE_DISMISSED_KIND = "candidate_dismissed"
CANDIDATE_RESTORED_KIND = "candidate_restored"


def bill_details(bill: Bill) -> dict[str, object]:
    """`BIL-R10`: a bill's whole record, as the trail keeps it.

    Every fact of the requirement is here, and the id among them, because the trail is what
    `SPD-R28` reads to reconstruct a change: this is what the record of a confirmation and of a
    hand-made bill carries, and what the record of a later change holds inside itself.
    """
    return {
        "bill_id": bill.id,
        "description": bill.description,
        "kind": bill.kind.value,
        "expected_amount_minor": bill.expected_amount_minor,
        "cadence": None if bill.cadence is None else bill.cadence.value,
        "next_due_date": bill.next_due_date.isoformat(),
        "account_id": bill.account_id,
        "category_id": bill.category_id,
        "match_text": bill.match_text,
        "amount_tolerance_percent": bill.amount_tolerance_percent,
        "state": bill.state.value,
        "candidate_id": bill.candidate_id,
        "created_at": bill.created_at.isoformat(),
    }


def dismissal_details(dismissal: Dismissal) -> dict[str, object]:
    """`BIL-R11`: the three facts a dismissal is against, and who made it and ended it."""
    return {
        "dismissal_id": dismissal.id,
        "merchant": dismissal.merchant,
        "account_id": dismissal.account_id,
        "cadence": dismissal.cadence.value,
        "dismissed_by_member_id": dismissal.dismissed_by_member_id,
        "dismissed_at": dismissal.dismissed_at.isoformat(),
    }


async def readable_candidate(
    repositories: Repositories, *, viewer: Viewer, candidate_id: str
) -> StoredCandidate:
    """`BIL-R11`: the candidate the viewer asked for, or the refusal absence gets."""
    held = await repositories.candidates.find_by_id(candidate_id, household_id=viewer.household_id)
    if held is None:
        raise CandidateNotFound()
    return held


async def the_bill_it_became(
    repositories: Repositories, *, viewer: Viewer, candidate_id: str
) -> Bill | None:
    """`BIL-R10`, `BIL-R11`: the bill a candidate became, or nothing while it is still a proposal.

    Read by both acts that answer a candidate, because `BIL-R11`'s two answers are alternatives: a
    candidate that is already a bill is neither confirmed again nor dismissed, and the row
    `BIL-R10` says the bill names is never removed underneath it.
    """
    return await repositories.bills.find_by_candidate(
        candidate_id, household_id=viewer.household_id
    )


def the_fresh_occurrences(bill: Bill, *, day: int, on: datetime, clock: Clock) -> list[Occurrence]:
    """`BIL-R16`: the dates this bill falls due in, each as a row waiting to be written.

    The arithmetic is `spendle.bills.domain.occurrences`'s; what is here is the ids, which are the
    application's to mint from the clock (`SPD-R05`), and the instant the schedule was worked out.
    """
    return [
        an_occurrence_of(bill, id=new_id(clock), due_date=due, on=on)
        for due in the_dates_of(bill, day=day)
    ]


async def the_day_a_bill_keeps(
    repositories: Repositories, bill: Bill, *, a_change_named_the_date: bool
) -> int:
    """`BIL-R03`, `BIL-R17`: the day this bill's later months keep, which February cannot take away.

    A bill confirmed from a candidate keeps the day the group's rows matched — `BIL-R03`'s largest
    day its rows show, which the candidate holds because the transactions' own dates cannot say it
    once a February has clamped them. A bill a member made by hand keeps the day of the date they
    stated, and a change that named the next due date is the day of the date the member gave,
    which is what makes `BIL-R19`'s recomputation follow the date they chose rather than the old
    one.
    """
    if a_change_named_the_date or bill.candidate_id is None:
        return the_day_to_count_from(bill, from_the_candidate=None)
    candidate = await repositories.candidates.find_by_id(
        bill.candidate_id, household_id=bill.household_id
    )
    return the_day_to_count_from(
        bill, from_the_candidate=None if candidate is None else candidate.day
    )


async def give_the_bill_its_dates(
    repositories: Repositories, *, bill: Bill, day: int, now: datetime, clock: Clock
) -> None:
    """`BIL-R16`: the twelve months a bill falls due in, written with the bill itself.

    Called by the two acts that make a bill — a confirmation and a member's own — so a bill exists
    with its dates or not at all (`SPD-R26`).
    """
    await repositories.occurrences.write(the_fresh_occurrences(bill, day=day, on=now, clock=clock))


async def recompute_the_occurrences(
    repositories: Repositories, *, bill: Bill, day: int, now: datetime, clock: Clock
) -> list[Occurrence]:
    """`BIL-R19`, `BIL-R20`: the dates again, with everything a member has settled left alone.

    The fresh schedule is worked out from the bill as it now stands, and the dates a settled row
    already holds are taken out of it: a date a member has paid or skipped is theirs (`BIL-R20`),
    one date is one row (`BIL-R16`), and `replace_the_open` is what moves the rest. The answer is
    every row the bill now holds, which is what an act's own caller may want to report.
    """
    held = await repositories.occurrences.all_of_bill(bill.id)
    settled = the_settled_ones(held)
    dealt_with = {one.due_date for one in settled}
    fresh = [
        one
        for one in the_fresh_occurrences(bill, day=day, on=now, clock=clock)
        if one.due_date not in dealt_with
    ]
    await repositories.occurrences.replace_the_open(bill.id, fresh)
    return [*settled, *fresh]


class ReadBills:
    """`BIL-S13`, `BIL-R15`, `BIL-R36`: the household's bills, which a Viewer reads like anyone.

    The read takes a viewer and returns the bills that viewer may read: the household's own list,
    filtered against the ids the accounts area answers with, so a bill on a private account is
    readable only by the members who may read that account (`ACC-R09`, `ACC-R11`) and a bill on a
    shared one is everybody's (`BIL-R37`). The filter says nothing about what it dropped, which is
    what makes an absence silent rather than informative (`SPD-R12`).

    **There is no count or total here yet.** `R36` scopes "every bill list, count and total", and
    this area serves one list: the counts and totals of committed money are the forecast's
    (`FCT-R08`), and when this area grows one it is scoped by the same ids this read is given.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> list[Bill]:
        """The bills of the viewer's household that the viewer may read, oldest first."""
        async with self._database.repositories() as repositories:
            return the_bills_a_member_may_read(
                await repositories.bills.all_of_household(viewer.household_id),
                readable_account_ids=await the_accounts_the_member_may_read(
                    repositories, viewer=viewer
                ),
            )


class ReadOneBill:
    """`BIL-R10`, `BIL-R36`: one bill, which a Viewer reads like anyone else (`BIL-R15`).

    The bill is read in the viewer's own household and their own scope, which is
    `spendle.bills.application.readable.readable_bill`: another household's bill, another member's
    private one and an id that names nothing are one refusal (`IDN-R49`, `ACC-R12`), and the
    sentence is the same for all three because a difference between them would say that a bill the
    member may not read exists (`SPD-R12`).

    It is the read the bill's own screen begins with — the approved `bill.html` draws the bill's
    facts above its dates — and the four acts that answer with a bill answer with one, so a screen
    that has just changed something reads the same shape.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, bill_id: str) -> Bill:
        """The bill the viewer may read, or the refusal absence gets."""
        async with self._database.repositories() as repositories:
            return await readable_bill(repositories, viewer=viewer, bill_id=bill_id)


class ReadOccurrences:
    """`BIL-S15`, `BIL-R16`: the dates one bill falls due on, which a Viewer reads like anyone else.

    `BIL-R36`'s scope is part of the lookup: the bill is read in the viewer's own household and
    their own scope, so another household's bill, another member's private one and an id that names
    nothing are one refusal (`IDN-R49`, `ACC-R12`). Every date comes back, including the ones
    already past — `BIL-R16` marks those, and nothing trims them away.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, bill_id: str) -> list[Occurrence]:
        """This bill's occurrences, by date, each as the row the table holds."""
        async with self._database.repositories() as repositories:
            bill = await readable_bill(repositories, viewer=viewer, bill_id=bill_id)
            return await repositories.occurrences.all_of_bill(bill.id)


class ConfirmCandidate:
    """`BIL-S10`, `BIL-R11`, `BIL-R14`: a member confirms a candidate, which makes a bill of it.

    The bill, its dates and its record are one transaction (`SPD-R26`), and the candidate stays
    where it is: the bill names it (`BIL-R10`), so what a run found is still readable afterwards —
    and the day it keeps is the group's own, which is what makes `BIL-R17`'s clamp a month's and
    not a drift.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, candidate_id: str, changes: BillChanges = NO_CHANGES
    ) -> Bill:
        """The bill as it was stored, with `BIL-R14`'s prefills and any corrections on it."""
        viewer.require_can_write()
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            candidate = await readable_candidate(
                repositories, viewer=viewer, candidate_id=candidate_id
            )
            if (
                await the_bill_it_became(repositories, viewer=viewer, candidate_id=candidate_id)
                is not None
            ):
                raise CandidateIsAlreadyABill()
            bill = bill_confirmed_from(
                candidate,
                id=new_id(self._clock),
                household_id=viewer.household_id,
                member_id=viewer.member_id,
                now=now,
                changes=changes,
            )
            await repositories.bills.add(bill)
            day = await the_day_a_bill_keeps(
                repositories,
                bill,
                a_change_named_the_date="next_due_date" in changes.sent,
            )
            await give_the_bill_its_dates(
                repositories, bill=bill, day=day, now=now, clock=self._clock
            )
            # `BIL-R25`: the dates exist, so whatever the household already holds may pay them —
            # a confirmation's own group is the first thing that does (`BIL-R22`).
            await match_the_dates_written(repositories, household_id=viewer.household_id)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=BILL_CONFIRMED_KIND,
                at=now,
                details=bill_details(bill),
            )
        return bill


class AddBill:
    """`BIL-S12`, `BIL-R13`: a member adds a bill by hand, including a one-off.

    Every fact `BIL-R10` names is a member's to state, so nothing is prefilled from anywhere: the
    one thing a request may leave out is the match text, which falls back to the description
    because `BIL-R10` requires one. A one-off is a bill whose cadence is nothing, and the single
    due date `BIL-R13` says it has is the one occurrence `BIL-R16` writes for it. The day the bill
    keeps is the day of the date the member stated, because there is no group's rows to read it
    from.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self,
        *,
        viewer: Viewer,
        description: str,
        expected_amount_minor: int,
        cadence: Cadence | str | None,
        next_due_date: date,
        kind: BillKind | str = BillKind.BILL,
        account_id: str | None = None,
        category_id: str | None = None,
        match_text: str | None = None,
        amount_tolerance_percent: int = DEFAULT_AMOUNT_TOLERANCE_PERCENT,
    ) -> Bill:
        """The bill as it was stored, or the refusal that stopped it."""
        viewer.require_can_write()
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            bill = bill_added_by_hand(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                member_id=viewer.member_id,
                now=now,
                description=description,
                expected_amount_minor=expected_amount_minor,
                cadence=cadence,
                next_due_date=next_due_date,
                kind=kind,
                account_id=account_id,
                category_id=category_id,
                match_text=match_text,
                amount_tolerance_percent=amount_tolerance_percent,
            )
            await repositories.bills.add(bill)
            await give_the_bill_its_dates(
                repositories,
                bill=bill,
                day=the_day_to_count_from(bill, from_the_candidate=None),
                now=now,
                clock=self._clock,
            )
            await match_the_dates_written(repositories, household_id=viewer.household_id)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=BILL_ADDED_KIND,
                at=now,
                details=bill_details(bill),
            )
        return bill


class ChangeBill:
    """`BIL-S14`, `BIL-R19`: a member changes a bill's own facts, and its dates follow.

    The change carries the fields a request named (`BillChanges`), so a field left out is a field
    the bill keeps. `BIL-R19`'s second half — "its occurrences SHALL be recomputed from that
    change" — is `recompute_the_occurrences`: the bill, the dates a member has settled and the
    record of the act are one transaction (`SPD-R26`), so a change that failed halfway would not
    leave a bill whose dates belong to an earlier version of itself.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, bill_id: str, changes: BillChanges) -> Bill:
        """The bill as it now stands, and the trail's record of which facts moved."""
        viewer.require_can_write()
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            bill = await readable_bill(repositories, viewer=viewer, bill_id=bill_id)
            as_it_now_stands = changed(bill, changes)
            day = await the_day_a_bill_keeps(
                repositories,
                as_it_now_stands,
                a_change_named_the_date="next_due_date" in changes.sent,
            )
            moved_from, moved_to = the_facts_that_moved(bill, as_it_now_stands)
            await repositories.bills.save(as_it_now_stands)
            await recompute_the_occurrences(
                repositories,
                bill=as_it_now_stands,
                day=day,
                now=now,
                clock=self._clock,
            )
            # `BIL-R25`: a bill whose facts moved has new dates, and a row the household already
            # holds may pay them — which is the half of the rule the arrival paths cannot cover.
            await match_the_dates_written(repositories, household_id=viewer.household_id)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=BILL_CHANGED_KIND,
                at=now,
                details={"bill_id": bill.id, "from": moved_from, "to": moved_to},
            )
        return as_it_now_stands


def the_facts_that_moved(was: Bill, now: Bill) -> tuple[dict[str, object], dict[str, object]]:
    """`BIL-R19`: the facts a change moved, as the trail keeps them — each one's before and after.

    Only the facts that moved, because that is what the record is about: a request that named a
    field and left it where it was changed nothing about that field, and the act is recorded
    either way (`BIL-R38`). The two maps are built from one list, so a key is never in one and not
    in the other.
    """
    before: dict[str, object] = {}
    after: dict[str, object] = {}
    for field, was_value, now_value in (
        ("description", was.description, now.description),
        ("kind", was.kind.value, now.kind.value),
        ("expected_amount_minor", was.expected_amount_minor, now.expected_amount_minor),
        (
            "cadence",
            None if was.cadence is None else was.cadence.value,
            None if now.cadence is None else now.cadence.value,
        ),
        ("next_due_date", was.next_due_date.isoformat(), now.next_due_date.isoformat()),
        ("account_id", was.account_id, now.account_id),
        ("category_id", was.category_id, now.category_id),
        ("match_text", was.match_text, now.match_text),
        (
            "amount_tolerance_percent",
            was.amount_tolerance_percent,
            now.amount_tolerance_percent,
        ),
    ):
        if was_value != now_value:
            before[field] = was_value
            after[field] = now_value
    return before, after


class ReadDismissals:
    """`BIL-R12`, `BIL-R36`: the groups a member has answered "no" to, with the window each holds.

    The read is the dismissals screen's: which groups are away, until when, and which of them a
    member ended by hand. `BIL-R36`'s scope is applied to them for the reason it is applied to bills
    and proposals — a dismissal names an account, and a member who may not read that account may not
    read that the household said no to a group on it (`spendle.bills.domain.visibility`) — and what
    the filter dropped is not mentioned (`SPD-R12`).

    The two derived facts travel with each row (`ShownDismissal`) rather than being worked out by a
    screen: the six months are `BIL-R12`'s rule, and where they are read is the domain that holds
    it.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer) -> list[ShownDismissal]:
        """Every dismissal this member may read, with the window each holds."""
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            held = await repositories.dismissals.all_of_household(viewer.household_id)
            readable = the_dismissals_a_member_may_read(
                held,
                readable_account_ids=await the_accounts_the_member_may_read(
                    repositories, viewer=viewer
                ),
            )
            return [as_shown(one, now=now) for one in readable]


class DismissCandidate:
    """`BIL-S11`, `BIL-R11`, `BIL-R12`: a member says no to a proposal.

    The dismissal is recorded against the merchant, the account and the cadence, and the proposal
    itself goes: what a member refused is not a proposal any more, and `BIL-R12` is what keeps the
    group away for six months. Both writes and the record are one transaction (`SPD-R26`), so a
    dismissal that failed to record would not have removed the candidate either.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, candidate_id: str) -> Dismissal:
        """The dismissal as it was recorded, or the refusal that stopped it."""
        viewer.require_can_write()
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            candidate = await readable_candidate(
                repositories, viewer=viewer, candidate_id=candidate_id
            )
            if (
                await the_bill_it_became(repositories, viewer=viewer, candidate_id=candidate_id)
                is not None
            ):
                raise CandidateIsAlreadyABill()
            dismissal = dismissal_of(
                candidate, id=new_id(self._clock), member_id=viewer.member_id, now=now
            )
            await repositories.dismissals.record(dismissal)
            await repositories.candidates.remove(candidate.id)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=CANDIDATE_DISMISSED_KIND,
                at=now,
                details=dismissal_details(dismissal),
            )
        return dismissal


class RestoreCandidate:
    """`BIL-S11`, `BIL-R12`: a member takes a dismissal back by hand.

    The record stays where it is with the member's restore on it rather than being removed,
    because the two things it can mean — a member changed their mind and a window that ran out —
    are different facts about the same row (`spendle.bills.domain.dismissals`). What the restore
    does is end the window, so the next run proposes the group again: the run is what proposes,
    and this act without one changes no candidate.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, dismissal_id: str) -> Dismissal:
        """The record with the restore on it, or the refusal that stopped it."""
        viewer.require_can_write()
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            held = await repositories.dismissals.find_by_id(
                dismissal_id, household_id=viewer.household_id
            )
            if held is None:
                raise DismissalNotFound()
            ended = restored(held, member_id=viewer.member_id, now=now)
            await repositories.dismissals.save(ended)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=CANDIDATE_RESTORED_KIND,
                at=now,
                details={
                    **dismissal_details(ended),
                    "restored_by_member_id": viewer.member_id,
                    "restored_at": now.isoformat(),
                },
            )
        return ended


class PauseBill:
    """`BIL-S18`, `BIL-R21`: a member stops a bill being counted as committed.

    One fact moves — the state — and everything else the bill holds stays: the dates it has fallen
    due on, the dates it will fall due on, the amount it expects and the moment it was made. That
    is what makes pausing different from deleting (`BIL-R32` shows the pause, `FCT-R09` leaves the
    bill out of the committed figure, and `BIL-R36`'s scoping is unchanged), and it is why the
    occurrences are not recomputed here: there is nothing about them for a pause to change.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, bill_id: str) -> Bill:
        """The bill as it now stands, paused, or the refusal that stopped it."""
        viewer.require_can_write()
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            bill = await readable_bill(repositories, viewer=viewer, bill_id=bill_id)
            stopped = paused(bill)
            await repositories.bills.save(stopped)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=BILL_PAUSED_KIND,
                at=now,
                details=bill_details(stopped),
            )
        return stopped


class ResumeBill:
    """`BIL-S18`, `BIL-R21`: a member counts a paused bill as committed again.

    The same act the other way, and it moves no date either: `BIL-R19` recomputes a bill's
    occurrences when a bill's own facts change, and coming back from a pause changes none of them.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, bill_id: str) -> Bill:
        """The bill as it now stands, counted again, or the refusal that stopped it."""
        viewer.require_can_write()
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            bill = await readable_bill(repositories, viewer=viewer, bill_id=bill_id)
            back = resumed(bill)
            await repositories.bills.save(back)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=BILL_RESUMED_KIND,
                at=now,
                details=bill_details(back),
            )
        return back
