"""The lookups every read and every act of this area begins with: `BIL-R10` and `BIL-R36`.

A bill, and a date with the bill that holds it, are asked for by id in the viewer's own household
(`IDN-R49`) and in the viewer's own scope (`BIL-R36`, `ACC-R12`) — and the three small things that
makes are here, rather than in the module of one of the acts that use them, because nine modules use
them and none of them is another's: `spendle.bills.application.bills`, `...states`, `...prices` and
`...matching` all import this one, and this one imports none of them. It is the shape
`spendle.accounts.application.rows` has, and for the same reason.

**Which accounts a member may read is another area's answer.** The ids come from
`spendle.bills.application.ports.ReadableAccounts`, which the composition root satisfies with the
accounts area's own adapter over this transaction's connection, so the rule `ACC-R09` with `ACC-R11`
is read in one place and this area only asks it once per read: one set of ids is what a list is
filtered by and what a single lookup is checked against.

**An id a member may not read is refused as an id nobody holds.** `ACC-R12`'s "as if it did not
exist" is the whole of the refusal, and it is the same sentence for another household's row, for
another member's private one and for nobody's — a difference between them would say that a row the
member may not see exists (`SPD-R12`). Which refusal a caller gets is the subject's own: a bill is
`BillNotFound`, and a date is `OccurrenceNotFound` — what asked about a date reports a date.
"""

from __future__ import annotations

from spendle.bills.application.ports import Repositories
from spendle.bills.domain.bills import Bill
from spendle.bills.domain.errors import BillNotFound, OccurrenceNotFound
from spendle.bills.domain.occurrences import Occurrence
from spendle.bills.domain.visibility import is_readable
from spendle.shared.domain.viewer import Viewer


async def the_accounts_the_member_may_read(
    repositories: Repositories, *, viewer: Viewer
) -> frozenset[str]:
    """`BIL-R36`: the ids of the accounts this member may read, which every read is scoped by."""
    return await repositories.readable_accounts.ids_of_the_accounts_the_member_may_read(
        household_id=viewer.household_id, member_id=viewer.member_id
    )


async def readable_bill(repositories: Repositories, *, viewer: Viewer, bill_id: str) -> Bill:
    """`BIL-R10`, `BIL-R36`: the bill the viewer may read, or the refusal absence gets.

    One helper for every read and every act, so no act looks a bill up a little differently from its
    neighbour: the household is part of the lookup, and a bill whose account is one the member may
    not read is refused exactly as a bill that is not there.
    """
    held = await repositories.bills.find_by_id(bill_id, household_id=viewer.household_id)
    if held is None:
        raise BillNotFound()
    readable_account_ids = await the_accounts_the_member_may_read(repositories, viewer=viewer)
    if not is_readable(held, readable_account_ids=readable_account_ids):
        raise BillNotFound()
    return held


async def the_date_and_its_bill(
    repositories: Repositories, *, viewer: Viewer, occurrence_id: str
) -> tuple[Occurrence, Bill]:
    """`BIL-R26`, `BIL-R30`, `BIL-R36`: one date with the bill it belongs to, both in the scope.

    The shape `readable_bill` has and for the same reason: the household is the bill's own column,
    so an id of another household and an id that names nothing are one refusal rather than two
    answers — and a date of a bill the member may not read is refused as a date that is not there,
    because a date is reached through the bill that holds it.
    """
    held = await repositories.occurrences.find_by_id(occurrence_id)
    bill = (
        None
        if held is None
        else await repositories.bills.find_by_id(held.bill_id, household_id=viewer.household_id)
    )
    if held is None or bill is None:
        raise OccurrenceNotFound()
    readable_account_ids = await the_accounts_the_member_may_read(repositories, viewer=viewer)
    if not is_readable(bill, readable_account_ids=readable_account_ids):
        raise OccurrenceNotFound()
    return held, bill
