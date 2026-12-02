"""The acts on a bill and on a proposal: `BIL-S10` to `S14`, and `BIL-R10` to `R19` behind them.

Every rule these apply lives in `domain/`; what is here is the order and the transaction — who is
asked first (`IDN-R50`), what is read, and what is written together, which for every act of this
slice is the row and its record in the trail (`BIL-R38`, `SPD-R26`).

**The role is refused before anything is read.** `BIL-R15` says a Viewer reads bills and confirms,
dismisses, adds and changes none of them, so `viewer.require_can_write()` is the first statement
of every act that writes — which is what makes `BIL-S13`'s "each attempt is refused by role" a
fact about the refusal rather than about a rollback.

**The three lookups are one shape.** A bill, a candidate and a dismissal are each read by the
viewer's own household (`IDN-R49`), so an id of another household and an id that names nothing get
the same refusal; `readable_*` below is that shape, once.

**Two refusals this slice adds that no requirement names**, each written where it is decided: a
candidate a bill already came from is neither confirmed nor dismissed (`CandidateIsAlreadyABill`),
and a dismissal already restored is not restored again (`DismissalAlreadyRestored`). Both are the
shape phase 4 settled for its own two (`CAT-R08`, `CAT-R21`): the act that cannot mean anything is
refused with a code rather than reaching the schema as a failure.
"""

from __future__ import annotations

from datetime import date

from spendle.bills.application.ports import Database, Repositories
from spendle.bills.domain.bills import (
    DEFAULT_AMOUNT_TOLERANCE_PERCENT,
    NO_CHANGES,
    Bill,
    BillChanges,
    BillKind,
    bill_added_by_hand,
    bill_confirmed_from,
    changed,
)
from spendle.bills.domain.candidates import StoredCandidate
from spendle.bills.domain.detection import Cadence
from spendle.bills.domain.dismissals import Dismissal, dismissal_of, restored
from spendle.bills.domain.errors import (
    BillNotFound,
    CandidateIsAlreadyABill,
    CandidateNotFound,
    DismissalNotFound,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51`, `BIL-R38`: the acts of this slice, each under its own name in the trail.
BILL_CONFIRMED_KIND = "bill_confirmed"
BILL_ADDED_KIND = "bill_added"
BILL_CHANGED_KIND = "bill_changed"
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


async def readable_bill(repositories: Repositories, *, viewer: Viewer, bill_id: str) -> Bill:
    """`BIL-R10`: the bill the viewer asked for, or the refusal absence gets.

    One helper for every act, so no act looks a bill up a little differently from its neighbour.
    """
    held = await repositories.bills.find_by_id(bill_id, household_id=viewer.household_id)
    if held is None:
        raise BillNotFound()
    return held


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


class ReadBills:
    """`BIL-S13`, `BIL-R15`: the household's bills, which a Viewer reads like anybody else.

    The read takes a viewer and returns the household's bills. Which of them a member may see is
    `BIL-R36`: a bill on a private account is readable only by the members who may read that
    account, and every list, count and total is scoped that way. That scoping is slice 5.6's —
    `ACC-R09` and `ACC-R11` are the accounts area's rules, read there — so this read is the
    household's own list, and its one caller today is the test that holds `BIL-S13`'s first
    clause.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> list[Bill]:
        """Every bill of the viewer's household, oldest first."""
        async with self._database.repositories() as repositories:
            return await repositories.bills.all_of_household(viewer.household_id)


class ConfirmCandidate:
    """`BIL-S10`, `BIL-R11`, `BIL-R14`: a member confirms a candidate, which makes a bill of it.

    The bill and its record are one transaction (`SPD-R26`), and the candidate stays where it is:
    the bill names it (`BIL-R10`), so what a run found is still readable afterwards. The
    occurrences `BIL-R16` computes from the bill are slice 5.3's.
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
    due date `BIL-R13` says it has is the occurrence slice 5.3 computes from the date given here.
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
    """`BIL-S14`, `BIL-R19`: a member changes a bill's own facts.

    The change carries the fields a request named (`BillChanges`), so a field left out is a field
    the bill keeps. `BIL-R19`'s second half — "its occurrences SHALL be recomputed from that
    change" — is slice 5.3's arithmetic; what is here is the row and its record.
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
            moved_from, moved_to = the_facts_that_moved(bill, as_it_now_stands)
            await repositories.bills.save(as_it_now_stands)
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
