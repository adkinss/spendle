"""The review queue: reading it, and the act that leaves a transaction out of it (`CAT-R24`-`R28`).

`CAT-R24` says what the queue holds and in what order, and `CAT-R26` asks for the count beside it;
`CAT-R27` is the one act this area adds, and it is what writes `REVIEWED` into the column slice 4.4
added (`CAT-R36`). The set a queue row offers is not here: a category is set on a transaction by the
transactions screen's own edit (`ACC-R22`), which is the act a queue row's Save button makes, and
`tests/integration/categories/test_review_queue.py` proves the queue's read answers it — the row
leaves, and the count falls by one (`CAT-S23`).

Four decisions this module takes, each in slice 4.5's note:

- **The queue's read asks no role** (`CAT-R28`): a Viewer reads the queue, and what a Viewer may not
  do is change a transaction from it.
- **The act asks the role** (`CAT-R28` with `ACC-R13`): leaving a transaction uncategorized is a
  member's act on money data, so a Viewer's attempt is refused before anything is read.
- **The act reads and writes through `RuleTransactions`**, the port slice 4.4 added, because they
  are the same two operations: one transaction by its id in the member's own scope (`ACC-R12`), and
  two category columns moving together (`CAT-R36`). A port of its own would be the same read and the
  same write under a second name.
- **The act records nothing in the trail.** `CAT-R10` names the category's own acts and `CAT-R20`
  the application of a rule; this is neither, it replaces nothing (`SPD-R28` is about what an act
  replaced, and this act empties nothing), and a member reverses it with the ordinary act that sets
  a category — exactly as an edit that sets one is recorded nowhere either (`ACC-R22`).
"""

from __future__ import annotations

from spendle.categories.application.ports import Database
from spendle.categories.domain.categories import Actor, require_a_writer
from spendle.categories.domain.errors import UnknownRuleTransaction
from spendle.categories.domain.queue import ReviewQueue, leaving_it_uncategorized
from spendle.shared.domain.viewer import Viewer


class ReadReviewQueue:
    """`CAT-R24`, `CAT-R26`: the transactions waiting for a category, newest first."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> ReviewQueue:
        """The queue in this viewer's scope, and with it the count `CAT-R26` asks for.

        No role is asked (`CAT-R28`): reading the queue is a Viewer's as much as a Member's, and
        what a viewer may read is the accounts area's own selection (`CAT-R24` with `ACC-R11`).
        """
        async with self._database.repositories() as repositories:
            rows = await repositories.waiting_transactions.waiting_in_the_scope_of(
                household_id=viewer.household_id, member_id=viewer.member_id
            )
        return ReviewQueue(rows=tuple(rows))


class LeaveUncategorized:
    """`CAT-R27`: a member says, on purpose, that a transaction is to stay uncategorized."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, transaction_id: str) -> None:
        """The fact is written, and the row leaves the queue (`CAT-R27`, `CAT-R36`).

        The row is read first, in the member's own scope (`ACC-R12`), so a transaction they may not
        read is refused with the answer absence gets — one answer for both, as everywhere a row is
        read by its id. What is written is the source and no category: `REVIEWED` is the one value
        `CAT-R36` allows beside no category at all, and a row that carries a category is refused
        rather than emptied (`row_carries_a_category`).
        """
        require_a_writer(Actor.of(viewer))

        async with self._database.repositories() as repositories:
            row = await repositories.rule_transactions.read_one(
                transaction_id, household_id=viewer.household_id, member_id=viewer.member_id
            )
            if row is None:
                raise UnknownRuleTransaction()
            await repositories.rule_transactions.set_category(
                transaction_id,
                category_id=None,
                source=leaving_it_uncategorized(row),
            )
