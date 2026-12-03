"""The findings a member reads: `BIL-R11` and `BIL-R12`, behind the review screen.

`spendle.bills.application.detection` is what writes a proposal; this is the read of them — the
proposals nobody has answered yet, in the member's own scope.

**A candidate a bill came from is not a proposal any more.** `BIL-R11` makes a member's confirmation
create a bill, and that bill names the candidate it came from (`BIL-R10`) rather than removing it,
so the row stays where it is and this read is what leaves it out of the list. The same fact is what
the two acts answer a second attempt with (`CandidateIsAlreadyABill`), and both read it here and
there from the bills table rather than from a column that would have to be kept in step.

**Which proposals a member may read is `BIL-R36`'s scope.** `R36` names every bill list, count and
total; a proposal is a bill-to-be, and `BIL-R01` found it on one account — so a group on another
member's private account is not one this member reads, and the filter says nothing about what it
dropped (`SPD-R12`, `spendle.bills.domain.visibility`).
"""

from __future__ import annotations

from spendle.bills.application.ports import Database
from spendle.bills.application.readable import the_accounts_the_member_may_read
from spendle.bills.domain.candidates import StoredCandidate
from spendle.bills.domain.visibility import the_candidates_a_member_may_read
from spendle.shared.domain.viewer import Viewer


class ReadCandidates:
    """`BIL-R11`, `BIL-R36`: the proposals no bill has come from yet, in the member's own scope.

    A Viewer reads them like anyone else (`BIL-R15`): what a Viewer may not do is answer one, which
    is the two acts' own role check (`spendle.bills.application.bills`).
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> list[StoredCandidate]:
        """The proposals this member may read and answer, by merchant and then id."""
        async with self._database.repositories() as repositories:
            answered = {
                bill.candidate_id
                for bill in await repositories.bills.all_of_household(viewer.household_id)
                if bill.candidate_id is not None
            }
            readable = the_candidates_a_member_may_read(
                await repositories.candidates.all_of_household(viewer.household_id),
                readable_account_ids=await the_accounts_the_member_may_read(
                    repositories, viewer=viewer
                ),
            )
            return [one for one in readable if one.id not in answered]
