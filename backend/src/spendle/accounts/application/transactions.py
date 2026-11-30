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
  account, for what amount, on what day — because the row survives a delete, and the record is about
  the act rather than about reconstructing a row that is gone (`SPD-R28`).
"""

from __future__ import annotations

from datetime import date

from spendle.accounts.application.accounts import readable_account
from spendle.accounts.application.ports import Database, Repositories
from spendle.accounts.domain.accounts import Actor, require_a_writer
from spendle.accounts.domain.errors import TransactionNotFound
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
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51` with `ACC-R20`: the two acts on a transaction the trail records.
TRANSACTION_DELETED_KIND = "transaction_deleted"
TRANSACTION_RESTORED_KIND = "transaction_restored"


def transaction_details(row: Transaction) -> dict[str, object]:
    """`ACC-R20` with `SPD-R28`: what the trail keeps of a transaction an act moved.

    The row itself survives a delete — the mark is what took it out — so the record is the act's own
    account of what happened: which row, in which account, for what amount, and where it sat.
    """
    return {
        "transaction_id": row.id,
        "account_id": row.account_id,
        "posted_date": row.posted_date.isoformat(),
        "amount_minor": row.amount.minor_units,
        "description": row.description,
        "origin": row.origin.value,
    }


async def readable_transaction(
    repositories: Repositories,
    *,
    viewer: Viewer,
    transaction_id: str,
    deleted: bool = False,
) -> Transaction:
    """`ACC-R11`, `ACC-R12`: the row the viewer may reach, or the refusal absence gets.

    The row is scoped to the viewer's household, and then the account behind it is what decides: the
    visibility rules are a statement about accounts, and a transaction is as visible as the account
    it sits in — including the refusal, which is the one an id nobody holds gets.
    """
    held = await repositories.transactions.find_by_id(
        transaction_id, household_id=viewer.household_id, deleted=deleted
    )
    if held is None:
        raise TransactionNotFound()
    await readable_account(repositories, viewer=viewer, account_id=held.account_id)
    return held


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
                category_id=category_id,
                excluded_from_reports=excluded_from_reports,
            )
            # A manual row carries no identity, so `ACC-R25` cannot see it as a duplicate.
            await repositories.transactions.store(made)

        return made


class EditTransaction:
    """`ACC-S20`, `ACC-R21`, `ACC-R22`: what a member owns of a row changes; a source's does not."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(
        self, *, viewer: Viewer, transaction_id: str, changes: TransactionChanges
    ) -> Transaction:
        """The row after the change, which is written only when something actually changed.

        A request that repeats what the row already holds — a whole-form submission does — is
        answered with the row and no write at all, so an edit that changes nothing leaves no trace
        of having happened.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)

        async with self._database.repositories() as repositories:
            held = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_id
            )
            changed = edited(held, changes=changes)
            if changed != held:
                await repositories.transactions.save(changed)

        return changed


class DeleteTransaction:
    """`ACC-S19`, `ACC-R20`: the row is marked deleted, and the act is recorded."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, transaction_id: str) -> None:
        """The mark, and one record of it, in one transaction (`SPD-R26`, `SPD-R28`).

        The row is looked up live, so one whose delete is already in force is not found: the undo is
        the act that reaches those, and a second delete is `TransactionNotFound` rather than a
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
