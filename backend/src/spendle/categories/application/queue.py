"""The review queue: reading it a page at a time and narrowed, and answering several rows at once.

`CAT-R24` says what the queue holds and in what order, `CAT-R26` asks for the count beside it,
`CAT-R27` is the one act this area adds, and it is what writes `REVIEWED` into the column slice 4.4
added (`CAT-R36`). The set a queue row offers is not here: a category is set on a transaction by the
transactions screen's own edit (`ACC-R22`), which is the act a queue row's Save button makes, and
`tests/integration/categories/test_review_queue.py` proves the queue's read answers it — the row
leaves, and the count falls by one (`CAT-S23`).

Since D39 there is more: the read takes a window and the five narrowings (`CAT-R38`, `CAT-R39`), and
the plural of the row's act is here too (`CAT-R40`, `AnswerReviewQueue`) — one press over several
chosen rows, each handled by the row's own rules rather than by a second implementation of them.

Five decisions this module takes, each in the amendment's note:

- **The queue's read asks no role** (`CAT-R28`): a Viewer reads the queue, and what a Viewer may not
  do is change a transaction from it.
- **The act asks the role** (`CAT-R28` with `ACC-R13`): leaving a transaction uncategorized is a
  member's act on money data, so a Viewer's attempt is refused before anything is read. The plural
  asks once, for the same reason, so a Viewer's press is refused whole rather than reported as a
  press that did nothing (`CAT-R40`).
- **The act reads and writes through `RuleTransactions`**, the port slice 4.4 added, because they
  are the same two operations: one transaction by its id in the member's own scope (`ACC-R12`), and
  two category columns moving together (`CAT-R36`). A port of its own would be the same read and the
  same write under a second name — and the plural is those same two operations, once per row.
- **The act records nothing in the trail.** `CAT-R10` names the category's own acts and `CAT-R20`
  the application of a rule; this is neither, it replaces nothing (`SPD-R28` is about what an act
  replaced, and this act empties nothing), and a member reverses it with the ordinary act that sets
  a category — exactly as an edit that sets one is recorded nowhere either (`ACC-R22`).
- **A row whose value is in its parts is refused by the plural, not by the single act** (`CAT-R40`
  with `ACC-R31`). The queue never offers such a row, so the refusal exists for a press that names
  one anyway — and the single act's own rules were settled without it (slice 4.5's note:
  `leaving_it_uncategorized` does not refuse a row with parts, because its whole carries no category
  and nothing there is emptied).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from spendle.categories.application.ports import Database, Repositories
from spendle.categories.domain.categories import Actor, require_a_writer
from spendle.categories.domain.errors import (
    AChosenRowsTagWasRefused,
    CategoryNotFound,
    NoCategoryToSet,
    RowCarriesACategory,
    RowCarriesASplit,
    UnknownRuleTransaction,
)
from spendle.categories.domain.queue import QueueFilters, ReviewQueue, leaving_it_uncategorized
from spendle.shared.domain.categorisation import CategorisableRow, CategorySource
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.tagging import TRANSACTION_TAG_ADDED_KIND, RefusedTag
from spendle.shared.domain.viewer import Viewer

#: `CAT-R40`: `CAT-R25`'s two acts, as a press names the one it is making.
SET_CATEGORY = "SET_CATEGORY"
LEAVE_UNCATEGORIZED = "LEAVE_UNCATEGORIZED"

#: `CAT-R40`: the refusals that are about one chosen row rather than about the press. These three
#: : are the row's own rules answering — it carries a category after all, its value is in its parts,
#: or
#: it is not a row this member may read — so the press names the row and carries on. A refusal that
#: : is not one of them (a role that may not write, `ACC-R13`; a category that is not this
#: household's,
#: `CAT-R40`) is about the press and is raised before any row is touched, which is what makes a
#: Viewer's press a refusal rather than a report of nothing done.
QUEUE_ROW_REFUSALS = (
    RowCarriesACategory,
    RowCarriesASplit,
    UnknownRuleTransaction,
    # `TAG-R23` with `TAG-R09`: a tag the press carries that this row may not take is the fourth. It
    # is here rather than beside the press because the rule that refuses it is about the row — the
    # row already carries twenty tags, or the tag is tied to a category the row is not counted in —
    # and its code and sentence are the tags area's, carried across the port.
    AChosenRowsTagWasRefused,
)


@dataclass(frozen=True)
class RefusedRow:
    """`CAT-R40`: one chosen row a press refused, with the refusal's own code and sentence."""

    transaction_id: str
    code: str
    message: str


@dataclass(frozen=True)
class BulkQueueAnswers:
    """`CAT-R40`: what one press did, row by row.

    `answered` holds the rows that were answered and `refused` the rows that were not, each named,
    so a screen can say "Set Dining for 3 · 1 refused: it already carries a category" without
    reading anything else.
    """

    action: str
    answered: tuple[str, ...]
    refused: tuple[RefusedRow, ...]


class ReadReviewQueue:
    """`CAT-R24`, `CAT-R26`, `CAT-R38`, `CAT-R39`: one page of the queue, and the two figures."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, filters: QueueFilters) -> ReviewQueue:
        """`CAT-R38`: the page the request asked for, the narrowing's total, and `CAT-R26`'s count.

        The count is read whether or not the narrowing holds anything, because it is the scope's
        (`CAT-R26`) and a screen showing a narrowed queue still reports the whole figure: the two
        are one query each, and neither is derived from the other.

        No role is asked (`CAT-R28`): reading the queue is a Viewer's as much as a Member's, and
        what a viewer may read is the accounts area's own selection (`CAT-R24` with `ACC-R11`).
        """
        async with self._database.repositories() as repositories:
            held = repositories.waiting_transactions
            page = await held.a_page_of_waiting(
                household_id=viewer.household_id,
                member_id=viewer.member_id,
                narrowing=filters.narrowing(),
                limit=filters.per_page,
                offset=filters.offset(),
            )
            count = await held.count_in_scope(
                household_id=viewer.household_id, member_id=viewer.member_id
            )
        return ReviewQueue(
            rows=page.items,
            number=filters.page,
            per_page=filters.per_page,
            total=page.total,
            count=count,
        )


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


class AnswerReviewQueue:
    """`CAT-R40`: several chosen rows answered in one press, each row by its own act.

    The press is a loop over one row's act and not a second implementation of it: every iteration
    runs the same role check, the same scoped read of the row and the same two columns the row's own
    controls move, in its own transaction, which is what makes a refused row a fact about *that* row
    — the rows after it are still answered, and a row that was categorized on another screen a
    moment ago cannot take the rest of a member's press down with it.

    One class answers both of `CAT-R25`'s actions (`SET_CATEGORY`, `LEAVE_UNCATEGORIZED`), and the
    composition root wires it twice, as it wires the suggestions' two acts.

    **Since D64 the press may carry tags** (`TAG-R23`): each chosen row's own act adds them beside
    the category it sets, through the port the tags area implements over this transaction's own
    connection, so the tag and the category commit together — which is what makes a row whose tag is
    refused a row that keeps no category either (`CAT-R40`).
    """

    def __init__(self, *, database: Database, clock: Clock, action: str) -> None:
        self._database = database
        self._clock = clock
        self._action = action

    async def __call__(
        self,
        *,
        viewer: Viewer,
        transaction_ids: Sequence[str],
        category_id: str | None = None,
        tag_ids: Sequence[str] = (),
    ) -> BulkQueueAnswers:
        """`CAT-R40` with `CAT-R28`: the rows answered and the rows refused, each named.

        The role is checked once, before any row is read, so a Viewer's press is refused as a whole
        (`CAT-S34`) and stores nothing; then the category a set is about is resolved, so a press
        that named no category or one of another household's writes nothing at all. Only the rows a
        member chose are answered, so a press over four rows touches four rows and nothing else. The
        tags are `TAG-R23`'s and are added by each row's own act, so a tag that a row may not take
        refuses that row and no other.
        """
        require_a_writer(Actor.of(viewer))
        chosen = await self._the_category(viewer=viewer, category_id=category_id)
        answered: list[str] = []
        refused: list[RefusedRow] = []
        for transaction_id in transaction_ids:
            try:
                await self._one_row(
                    viewer=viewer,
                    transaction_id=transaction_id,
                    category_id=chosen,
                    tag_ids=tag_ids,
                )
            except QUEUE_ROW_REFUSALS as no:
                refused.append(
                    RefusedRow(transaction_id=transaction_id, code=no.code, message=no.message)
                )
            else:
                answered.append(transaction_id)
        return BulkQueueAnswers(
            action=self._action, answered=tuple(answered), refused=tuple(refused)
        )

    async def _the_category(self, *, viewer: Viewer, category_id: str | None) -> str | None:
        """`CAT-R40`: the category a set is about, resolved before any row is read.

        A set that named none cannot mean anything (`NoCategoryToSet`), and an id that names no
        category of this household is refused as `CAT-R20`'s application refuses one — before any
        row is touched, so a press with a strange category writes nothing at all. A leaving is about
        no category and names none.
        """
        if self._action == LEAVE_UNCATEGORIZED:
            return None
        if category_id is None:
            raise NoCategoryToSet()
        async with self._database.repositories() as repositories:
            found = await repositories.categories.find_by_id(
                category_id, household_id=viewer.household_id
            )
        if found is None:
            raise CategoryNotFound()
        return found.id

    async def _one_row(
        self,
        *,
        viewer: Viewer,
        transaction_id: str,
        category_id: str | None,
        tag_ids: Sequence[str],
    ) -> None:
        """One chosen row's own act: `ACC-R22`'s value for a set, `CAT-R27`'s for a leaving.

        The row is read in the member's own scope (`ACC-R12`), so one that is absent and one they
        may not read are one answer; a row whose value is in its parts is refused because it is not
        a queue row (`RowCarriesASplit`); and a row that carries a category is refused for either
        action, because the queue holds no such row and a set would overwrite a value this press
        never named (`CAT-R17`, `CAT-R40`). What is written is the two category columns and their
        source — `MEMBER` for a set (`CAT-R36`), which is the value `ACC-R22`'s edit writes, and
        `REVIEWED` for a leaving, which is `CAT-R27`'s own — and then the tags the press carries, in
        this same transaction (`TAG-R23`).
        """
        async with self._database.repositories() as repositories:
            row = await repositories.rule_transactions.read_one(
                transaction_id, household_id=viewer.household_id, member_id=viewer.member_id
            )
            if row is None:
                raise UnknownRuleTransaction()
            if row.carries_a_split:
                raise RowCarriesASplit()
            if category_id is None:
                source = leaving_it_uncategorized(row)
            else:
                if row.category_id is not None:
                    raise RowCarriesACategory()
                source = CategorySource.MEMBER
            await repositories.rule_transactions.set_category(
                transaction_id, category_id=category_id, source=source
            )
            await self._add_tags(
                repositories=repositories,
                viewer=viewer,
                row=row,
                category_id=category_id,
                tag_ids=tag_ids,
            )

    async def _add_tags(
        self,
        *,
        repositories: Repositories,
        viewer: Viewer,
        row: CategorisableRow,
        category_id: str | None,
        tag_ids: Sequence[str],
    ) -> None:
        """`TAG-R23`: the tags the press carries, added to this row inside its own transaction.

        Each add is the tags area's own act behind the port (`TAG-R09` to `TAG-R12`), and each is
        recorded with the acting member (`TAG-R10`, `IDN-R51`). A refusal is **raised** rather than
        answered, so the row's transaction ends with it and the category this press was setting is
        not written either: the row is refused whole (`CAT-R40`), which keeps the answer from
        reporting a row it answered by half.

        The record is the fields this area's own read of the row holds. The editor's add records
        the same act (`TRANSACTION_TAG_ADDED_KIND`) and knows the row's posted date and its origin,
        which the queue's read does not carry — so the two records of one act are the same kind and
        the same row, and the queue's is the shorter account.
        """
        now = self._clock.now()
        for tag_id in tag_ids:
            added = await repositories.chosen_rows_tags.add(
                transaction_id=row.transaction_id,
                tag_id=tag_id,
                household_id=viewer.household_id,
                category_id=category_id,
                at=now,
            )
            if isinstance(added, RefusedTag):
                raise AChosenRowsTagWasRefused(code=added.code, message=added.message)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=TRANSACTION_TAG_ADDED_KIND,
                at=now,
                details={
                    "transaction_id": row.transaction_id,
                    "account_id": row.account_id,
                    "description": row.description,
                    "amount_minor": row.amount_minor,
                    "tag_id": added.id,
                    "name": added.name,
                },
            )
