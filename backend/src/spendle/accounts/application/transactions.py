"""Making, changing, deleting and bringing back a transaction: `ACC-S15`, `S18` to `S24`.

`ACC-R20` gives all four acts to a member who may see the account the row sits in, so every one of
them runs the same three steps in the same order: the role (`ACC-R13` — a Viewer reads and changes
none), the row scoped to the household and to what the viewer may see (`ACC-R11`, `ACC-R12`), and
then the rule the act is about. Every rule they apply is in `domain/`; what these do is the order
and the transaction — the delete with its record as one act, and the undo with its own (`SPD-R26`,
`SPD-R28`).

Three decisions are the slice's rather than the spec's, and each is in its note:

- **A deleted row is reached by the undo and by nothing else.** The lookup every other act makes
  asks for a live row, so a second delete and an undo of a row that is not deleted are both "there
  is no such transaction" rather than a second act and a second record.
- **Both acts on a row are recorded**, the delete and the undo: `ACC-R20` says a delete is
  reversible and its restoration is recorded, and the trail is where a household reads what
  happened to a row that is not in any list any more (`IDN-R51`).
- **What the trail keeps of a transaction is the act's own account of it** — which row, in which
  account, for what amount, on what day — because the row survives a delete, and the record is
  about the act rather than about reconstructing a row that is gone (`SPD-R28`).

Slice 2.6 adds two rules to the edit, and both are in `EditTransaction`'s own docstring:
`ACC-R32`, which refuses an amount the stored parts do not add up to, and `ACC-R33`, which clears
the splits when a category is set directly. The row-read every act here begins with, and the
account of a row the trail keeps, are `spendle.accounts.application.rows`'s: the split acts need
the same two, and neither module is the other's.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from spendle.accounts.application.accounts import readable_account
from spendle.accounts.application.ports import Database, Repositories
from spendle.accounts.application.rows import (
    matchable_row_of,
    readable_transaction,
    transaction_details,
)
from spendle.accounts.application.splits import (
    TRANSACTION_SPLITS_REMOVED_KIND,
    cleared_details,
)
from spendle.accounts.domain.accounts import Actor, require_a_writer
from spendle.accounts.domain.splits import SplitPart, require_parts_sum_to_the_whole
from spendle.accounts.domain.transactions import (
    Origin,
    Transaction,
    TransactionChanges,
    deleted,
    edited,
    new_transaction,
    require_entry_allowed,
    restored,
)
from spendle.accounts.domain.transfers import require_not_in_transfer
from spendle.shared.domain.categorisation import CategorySource
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51` with `ACC-R20`: the two acts on a transaction the trail records.
TRANSACTION_DELETED_KIND = "transaction_deleted"
TRANSACTION_RESTORED_KIND = "transaction_restored"


class CreateTransaction:
    """`ACC-S18`, `ACC-R19`: a member enters a manual transaction on an account they may see."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self,
        *,
        viewer: Viewer,
        account_id: str,
        posted_date: date,
        amount: Money,
        description: str,
        payee: str | None = None,
        note: str | None = None,
        category_id: str | None = None,
        excluded_from_reports: bool = False,
    ) -> Transaction:
        """The row as it was stored (`ACC-R18`, `ACC-R19`).

        The role is asked first (`ACC-R13`), then the account the viewer may see, then `ACC-R06`'s
        and `ACC-R19`'s rules about entries, and the row is written only once all of them pass —
        which is what makes `ACC-S18`'s refusals store nothing rather than something to clean up.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            account = await readable_account(repositories, viewer=viewer, account_id=account_id)
            require_entry_allowed(account)
            # `CAT-R16`, `CAT-R17`: a rule is asked only about a row that carries no category at
            # this moment, and what it answers is what the row is stored with — one transaction,
            # so the category and the row commit together (`SPD-R26`). `CAT-R36` says whose the
            # category is: the member's own when the request named one, a rule's when the engine
            # did.
            chosen: str | None
            source: CategorySource | None
            if category_id is not None:
                chosen, source = category_id, CategorySource.MEMBER
            else:
                chosen = await repositories.rules.category_for(
                    household_id=viewer.household_id,
                    account_id=account.id,
                    description=description,
                    payee=payee,
                    amount=amount,
                )
                source = None if chosen is None else CategorySource.RULE
            made = new_transaction(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                account_id=account.id,
                posted_date=posted_date,
                amount=amount,
                description=description,
                origin=Origin.MANUAL,
                now=now,
                payee=payee,
                note=note,
                category_id=chosen,
                category_source=source,
                excluded_from_reports=excluded_from_reports,
            )
            # A manual row carries no identity, so `ACC-R25` cannot see it as a duplicate.
            await repositories.transactions.store(made)
            # `BIL-R25`: a row that has just been stored may have paid one of the household's
            # bills, so the bills area is given it inside this act's own transaction — the row and
            # the date it pays commit together (`SPD-R26`), and nothing about the row changes
            # (`BIL-R28`).
            await repositories.bill_matching.match(
                [matchable_row_of(made)], household_id=viewer.household_id
            )

        return made


class EditTransaction:
    """`ACC-S20`, `ACC-R21`, `ACC-R22`: what a member owns of a row changes; a source's does not.

    Slice 2.6 gives this act two more rules, both of them about a row that carries splits:

    - `ACC-R32` — the parts are the whole, so the whole does not move on its own. An amount the
      stored parts do not add up to is refused with the rule's own refusal, before anything is
      written, so the row and its parts are never left disagreeing. The member whose amount really
      did change changes the split as well, which is the act that owns it.
    - `ACC-R33` — a category set directly clears the splits, "so a transaction is counted once and
      in one way". The clearing is part of this act's one commit, and what it destroyed is in the
      trail (`SPD-R28`), exactly as the delete and the undo of `ACC-R20` are.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, transaction_id: str, changes: TransactionChanges
    ) -> Transaction:
        """The row after the change, which is written only when something actually changed.

        A request that repeats what the row already holds — a whole-form submission does — is
        answered with the row and no write at all, so an edit that changes nothing leaves no trace
        of having happened. The splits are read first when there are any, because both of slice
        2.6's rules are about them.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)

        async with self._database.repositories() as repositories:
            held = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_id
            )
            changed = edited(held, changes=changes)
            standing = await repositories.splits.all_for(held.id)
            if standing:
                # `ACC-R32`: the parts are the whole, and the whole is what the request moved.
                require_parts_sum_to_the_whole(standing, whole=changed, field="amount")
            if changed != held:
                await repositories.transactions.save(changed)
            if standing and changed.category_id is not None:
                await _clear_the_splits(
                    repositories,
                    viewer=viewer,
                    whole=changed,
                    standing=standing,
                    clock=self._clock,
                )

        return changed


async def _clear_the_splits(
    repositories: Repositories,
    *,
    viewer: Viewer,
    whole: Transaction,
    standing: Sequence[SplitPart],
    clock: Clock,
) -> None:
    """`ACC-R33` with `SPD-R28`: the parts go, and the trail keeps what they were.

    The clearing is not a second act in the trail: it happens inside the edit, and the record is
    the edit's own account of the state it destroyed — the parts and their categories, which
    nothing else can reconstruct once they are gone.
    """
    now = clock.now()
    await repositories.splits.remove_all(whole.id)
    await repositories.audit.record(
        id=new_id(clock),
        household_id=viewer.household_id,
        acting_member_id=viewer.member_id,
        kind=TRANSACTION_SPLITS_REMOVED_KIND,
        at=now,
        details=cleared_details(whole=whole, removed=standing),
    )


class DeleteTransaction:
    """`ACC-S19`, `ACC-R20`: the row is marked deleted, and the act is recorded."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, transaction_id: str) -> None:
        """The mark, and one record of it, in one transaction (`SPD-R26`, `SPD-R28`).

        The row is looked up live, so one whose delete is already in force is not found: the undo
        is the act that reaches those, and a second delete is `TransactionNotFound` rather than a
        second record of an act that did not happen.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            held = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_id
            )
            # `ACC-R08`'s shape for a row: a link is removed by its own act (`ACC-R29`).
            require_not_in_transfer(held)
            await repositories.transactions.save(deleted(held, now=now))
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=TRANSACTION_DELETED_KIND,
                at=now,
                details=transaction_details(held),
            )


class RestoreTransaction:
    """`ACC-S19`, `ACC-R20`: the undo of a delete, with its own record."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, transaction_id: str) -> Transaction:
        """The row as it is again, every other value as it was (`ACC-R20`).

        This is the one act that looks past the delete — `deleted=True` on the lookup — which is
        what makes `ACC-R20`'s delete reversible at all: the row was never removed, so the undo is
        the mark gone and nothing else, and the record of it is the other half of "its restoration
        is recorded".
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            held = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_id, deleted=True
            )
            back = restored(held)
            await repositories.transactions.save(back)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=TRANSACTION_RESTORED_KIND,
                at=now,
                details=transaction_details(back),
            )

        return back


class ReadTransaction:
    """`ACC-R20`: one row, which is what the edit form and the split editor open.

    A read rather than an act, and here rather than in the list's own module because it is the
    same row the four acts above reach: scoped to the viewer's household and then to the account
    behind it (`ACC-R11`, `ACC-R12`), so a row of an account the viewer may not see is refused as
    absent exactly as the list would leave it out. `application/rows.py` is where that scoping
    lives.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, transaction_id: str) -> Transaction:
        """The row the viewer may read, or the refusal absence gets (`ACC-R12`)."""
        async with self._database.repositories() as repositories:
            return await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_id
            )
