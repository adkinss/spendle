"""Reading, setting and giving up the parts of a transaction: `ACC-S29` to `S31`, `ACC-R31`-`R34`.

Every act of the slice runs the same three steps in the same order as the acts on a transaction do:
the role (`ACC-R13` — a Viewer reads and changes none), the row scoped to the household and to what
the viewer may see (`ACC-R11`, `ACC-R12`), then the rule the act is about, which is in `domain/`.
What these do is the order and the transaction: `ACC-R33`'s clearing of the row's own category and
the parts that stand are one commit, and so is the parts' replacement.

Three decisions are the slice's rather than the spec's, and each is in its note:

- **A split act is recorded in the trail** (`SPD-R28`'s second half). `ACC-R31` makes the parts of a
  transaction the whole set of them, so setting a split replaces whatever parts stood there and
  giving one up destroys them: the amounts and the categories that were there are reconstructible
  from nothing else, which is exactly the case `SPD-R28` asks a record for. The record of a set
  names the parts it replaced as well as the parts it wrote; the record of a clearing names the
  parts it took away.
- **Giving up a split a row does not have changes nothing.** The row is whole already, so there is
  no act to record and nothing to write: a client that retries a removal is answered `204` both
  times, and the trail does not claim two acts. The count `RemoveTransactionSplits` answers with is
  what says which of the two happened.
- **The clearing of the row's own category is this act's** (`ACC-R33`), not a refusal: setting a
  split on a categorised row clears the category, so a transaction is counted one way, and the
  transaction the response hands back shows the clearing.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence

from spendle.accounts.application.ports import Database
from spendle.accounts.application.rows import readable_transaction, transaction_details
from spendle.accounts.application.tags import take_off_what_the_category_leaves_out
from spendle.accounts.domain.accounts import Actor, require_a_writer
from spendle.accounts.domain.splits import (
    RequestedPart,
    SplitPart,
    cleared_of_its_category,
    new_parts,
)
from spendle.accounts.domain.transactions import Transaction
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51` with `ACC-R31` and `ACC-R33`: the two acts on a split the trail records.
TRANSACTION_SPLIT_KIND = "transaction_split"
TRANSACTION_SPLITS_REMOVED_KIND = "transaction_splits_removed"


class ReadTransactionSplits:
    """`ACC-R31`: the parts of a row the viewer may read, and nothing written."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, transaction_id: str) -> list[SplitPart]:
        """The parts as they stand, in the order the repository gives them (`ACC-R31`)."""
        async with self._database.repositories() as repositories:
            held = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_id
            )
            return await repositories.splits.all_for(held.id)


class SetTransactionSplits:
    """`ACC-S29`, `ACC-S31`, `ACC-R31` to `ACC-R34`: the parts of a row, or nothing written."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self,
        *,
        viewer: Viewer,
        transaction_id: str,
        parts: Sequence[RequestedPart],
    ) -> tuple[Transaction, list[SplitPart]]:
        """The row as it is left and the parts as they were stored (`ACC-R31`, `ACC-R33`).

        The parts are built and checked before anything is written, so `ACC-S29`'s and `ACC-S31`'s
        refusals store nothing at all; then the row's own category goes, if it had one, and the
        parts replace whatever stood. All of it is one commit (`SPD-R26`), which is what `ACC-R33`
        needs: the category and the parts are never both there when the schema's own check runs.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            held = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_id
            )
            replaced = await repositories.splits.all_for(held.id)
            made = new_parts(
                ids=[new_id(self._clock) for _ in range(len(parts))],
                whole=held,
                requested=parts,
            )
            cleared = cleared_of_its_category(held)
            await repositories.transactions.save(cleared)
            await repositories.splits.replace(whole=cleared, parts=made)
            # `TAG-R16`, `ACC-R70`: a split clears the row's own category, so the tags tied to it
            # come off in this same act — before the record below, which is the act's own account of
            # itself, and in this commit, so a split and the tags it took off are never half done.
            await take_off_what_the_category_leaves_out(
                repositories,
                viewer=viewer,
                whole=cleared,
                category_id=cleared.category_id,
                clock=self._clock,
            )
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=TRANSACTION_SPLIT_KIND,
                at=now,
                details=split_details(whole=cleared, replaced=replaced, parts=made),
            )

        return cleared, made


class RemoveTransactionSplits:
    """`ACC-R33` with `SPD-R28`: the parts go and the row is whole again, or nothing changed."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, transaction_id: str) -> int:
        """How many parts were given up, which is what says whether this was an act at all.

        A row that holds no parts is a row this act found nothing to do to: nothing is written, no
        record is made, and the answer is `0` rather than a refusal, because the row is already in
        the state the request asked for.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            held = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_id
            )
            standing = await repositories.splits.all_for(held.id)
            if not standing:
                return 0
            await repositories.splits.remove_all(held.id)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=TRANSACTION_SPLITS_REMOVED_KIND,
                at=now,
                details=cleared_details(whole=held, removed=standing),
            )

        return len(standing)


def split_details(
    *, whole: Transaction, replaced: Collection[SplitPart], parts: Collection[SplitPart]
) -> dict[str, object]:
    """`SPD-R28` with `ACC-R31`: what the trail keeps of a split written.

    The row is `ACC-R20`'s account of one (`spendle.accounts.application.rows`), and beside it stand
    the parts the act replaced and the parts it wrote: a replacement is the one act here whose
    previous state nothing else in the database keeps.
    """
    return {
        **transaction_details(whole),
        "replaced": [part_details(part) for part in replaced],
        "parts": [part_details(part) for part in parts],
    }


def cleared_details(*, whole: Transaction, removed: Collection[SplitPart]) -> dict[str, object]:
    """`SPD-R28` with `ACC-R33`: what the trail keeps of a clearing — the parts that went."""
    return {
        **transaction_details(whole),
        "removed": [part_details(part) for part in removed],
    }


def part_details(part: SplitPart) -> dict[str, object]:
    """One part as the trail keeps it: its id, the category it was counted under, and its amount."""
    return {
        "split_id": part.id,
        "category_id": part.category_id,
        "amount_minor": part.amount.minor_units,
    }
