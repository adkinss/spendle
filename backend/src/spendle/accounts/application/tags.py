"""The tags on a transaction: `TAG-S11` to `S20`, `TAG-R09` to `TAG-R17`.

The row is this area's, so the acts on it are too (`ACC-R67` to `ACC-R70`); the tags, the rules that
say which of them may be on it and the table that records it are the tags area's, reached through
the `TransactionTags` port. Every act here runs the same three steps in the same order as the acts
on a transaction do: the role (`ACC-R13` — a Viewer reads and changes none), the row scoped to the
household and to what the viewer may see (`ACC-R11`, `ACC-R12`), then the rule — and every rule is
the tags area's, behind the port (`SPD-R27`).

Three decisions are the slice's rather than the spec's, and each is in its note:

- **The add answers with the whole Tags row**, the pills and the picker and the confirmation,
  because that is what the screen redraws: `TAG-R13`'s picker loses the tag that was just put on the
  row, so an answer that named only the tag would leave a client to guess. The removal answers
  `204`, like every other removal here, and the read is what a client makes again.
- **A second add of a tag the row already carries is recorded.** `TAG-R12` makes the *state*
  idempotent and says nothing about the trail; `TAG-R10` says both acts are recorded with the acting
  member, and a member who pressed the button twice made two acts. The picker never offers a tag the
  row carries (`TAG-R13`), so this is a race or a retry rather than an ordinary act.
- **A removal that changes nothing is not an act.** The row is already in the state the request
  asked for, so no record is made — the shape `RemoveTransactionSplits` has for the same reason.

**The two removals a category makes are here too**, and they are not the member's own act: `TAG-R15`
and `TAG-R16` make them part of the act that changed or cleared the category, so
`take_off_what_the_category_leaves_out` is called from `application/transactions.py`'s edit and
`application/splits.py`'s set, inside their own transactions, and records what went with a kind of
its own.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from spendle.accounts.application.ports import Database, Repositories
from spendle.accounts.application.rows import readable_transaction, transaction_details
from spendle.accounts.domain.accounts import Actor, require_a_writer
from spendle.accounts.domain.transactions import Transaction
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.tagging import TRANSACTION_TAG_ADDED_KIND, CarriedTag
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51` with `TAG-R10`: the two acts a member makes on one transaction's tags. The add's own
#: name is declared in `spendle.shared.domain.tagging`, because the review queue's press makes the
#: same act and the trail must hold one name for it (`TAG-R23`).
TRANSACTION_TAG_REMOVED_KIND = "transaction_tag_removed"
#: `IDN-R51` with `TAG-R15` and `TAG-R16`: the tags a category change took off, in the act that
#: changed or cleared the category.
TRANSACTION_CATEGORY_TAGS_REMOVED_KIND = "transaction_category_tags_removed"


@dataclass(frozen=True)
class TaggedTransaction:
    """`ACC-R67`, `TAG-R17`: one row and the tags it carries, read in one transaction.

    The row's own answers carry this rather than the tags being a field of a transaction: a
    transaction is the accounts area's record and a tag is not a fact of one, so the tags travel
    beside it — the shape `MadeSplitsFacts` already has for the parts of a split.
    """

    transaction: Transaction
    tags: list[CarriedTag]


@dataclass(frozen=True)
class TagsOfATransaction:
    """`TAG-R09`, `TAG-R13`, `TAG-R15`: the pills, the picker and the confirmation of one row.

    Three lists, each one clause of the editor's Tags row: what the row carries, in the order the
    tags were added; what a member may add, by name; and what a category the form holds but has not
    saved would take off. The third is empty unless the request asked about another category, which
    is `TAG-S19`'s "nothing has changed yet" written as a fact about the answer.
    """

    carried: list[CarriedTag]
    addable: list[CarriedTag]
    coming_off: list[CarriedTag]


class ReadTransactionTags:
    """`TAG-R09`, `TAG-R13`, `TAG-R15`, `TAG-R17`: the Tags row of one transaction, and nothing
    written.

    One read answers the whole row the editor draws: the pills, the picker and the confirmation,
    each of them a list the tags area's own rules produce (`TAG-R09`, `TAG-R13`, `TAG-R15`).
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(
        self, *, viewer: Viewer, transaction_id: str, category_id: str | None = None
    ) -> TagsOfATransaction:
        """The tags of a row the viewer may read (`ACC-R12`, `TAG-R17`).

        A category the request names is the one the form holds but has not saved: the picker and the
        confirmation are both read against it, and the row itself is untouched (`TAG-S19`).
        """
        async with self._database.repositories() as repositories:
            held = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_id
            )
            return await tags_of(repositories, held, category_id=category_id)


class AddTagToTransaction:
    """`TAG-S11` to `S13`, `TAG-R09` to `TAG-R12`: one tag on one row the viewer may see."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, transaction_id: str, tag_id: str
    ) -> TagsOfATransaction:
        """The Tags row after the act, which is what the screen redraws.

        The row is reached before the tag is read, so a request for a row the viewer may not see is
        refused as absent (`ACC-R11`) rather than answered about a tag (`TAG-R17`). The refusals — a
        tag of another household, one tied to another category, and the twenty-first tag — are the
        tags area's, raised behind the port.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            held = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_id
            )
            added = await repositories.transaction_tags.add(
                transaction_id=held.id,
                tag_id=tag_id,
                household_id=viewer.household_id,
                category_id=held.category_id,
                at=now,
            )
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=TRANSACTION_TAG_ADDED_KIND,
                at=now,
                details=tag_details(held, tag=added),
            )
            return await tags_of(repositories, held, category_id=held.category_id)


class RemoveTagFromTransaction:
    """`TAG-R10`, `TAG-R11`, `TAG-R14`: one tag off one row the viewer may see, and its record."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, transaction_id: str, tag_id: str) -> None:
        """The act, or nothing at all when the row was not carrying the tag.

        `TAG-R14`'s confirmation is the screen's and not this act's: what the act must be is
        recorded, which is what `SPD-R28` asks of an act no undo is offered for. A tag the row does
        not carry leaves the row in the state the request asked for, so nothing is written and no
        record is made — what the store answers with is what says which of the two happened.
        """
        actor = Actor.of(viewer)
        require_a_writer(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            held = await readable_transaction(
                repositories, viewer=viewer, transaction_id=transaction_id
            )
            went = await repositories.transaction_tags.remove(
                transaction_id=held.id, tag_id=tag_id, household_id=viewer.household_id
            )
            if went is None:
                return
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=TRANSACTION_TAG_REMOVED_KIND,
                at=now,
                details=tag_details(held, tag=went),
            )


async def tags_of(
    repositories: Repositories, held: Transaction, *, category_id: str | None = None
) -> TagsOfATransaction:
    """`TAG-R09`, `TAG-R13`, `TAG-R15`: the three lists the editor's Tags row is drawn from.

    The category the answer is read against is the row's own unless the request named another, and
    the confirmation is only asked for when the two differ: a category the row already carries takes
    nothing off it, because its tags are in scope for it by `TAG-R04`'s own settlement — so an
    answer that asked would be a query whose answer is always nothing.
    """
    carried = await repositories.transaction_tags.carried_by(held.id)
    asked = held.category_id if category_id is None else category_id
    return TagsOfATransaction(
        carried=carried,
        addable=await repositories.transaction_tags.offered_to(
            household_id=held.household_id,
            category_id=asked,
            carried=[one.id for one in carried],
        ),
        coming_off=(
            []
            if asked == held.category_id
            else await repositories.transaction_tags.coming_off(
                transaction_id=held.id, category_id=asked
            )
        ),
    )


async def take_off_what_the_category_leaves_out(
    repositories: Repositories,
    *,
    viewer: Viewer,
    whole: Transaction,
    category_id: str | None,
    clock: Clock,
) -> list[CarriedTag]:
    """`TAG-R15`, `TAG-R16`: the tags a row is left not carrying, and the record of it.

    Called inside the act that changed or cleared the category, so the removal is part of that act's
    one commit (`SPD-R26`) and the tags a member was shown coming off are the tags that went. The
    record is a kind of its own rather than the edit's, because the edit makes no record of its own
    (`SPD-R28` records what destroys) and this is what it destroyed.
    """
    went = await repositories.transaction_tags.remove_out_of_scope(
        transaction_id=whole.id, category_id=category_id
    )
    if went:
        await repositories.audit.record(
            id=new_id(clock),
            household_id=viewer.household_id,
            acting_member_id=viewer.member_id,
            kind=TRANSACTION_CATEGORY_TAGS_REMOVED_KIND,
            at=clock.now(),
            details=category_tags_details(whole, removed=went, category_id=category_id),
        )
    return went


def tag_details(row: Transaction, *, tag: CarriedTag) -> dict[str, object]:
    """`TAG-R10` with `SPD-R28`: what the trail keeps of one tag put on a row or taken off it.

    The row is `ACC-R20`'s account of one (`spendle.accounts.application.rows`), and beside it stand
    the tag's id and the name it was drawn by: the join row is gone once a tag is taken off, so the
    name is what makes the record readable afterwards (`TAG-R04`, `SPD-R34`).
    """
    return {**transaction_details(row), "tag_id": tag.id, "name": tag.name}


def category_tags_details(
    row: Transaction, *, removed: Sequence[CarriedTag], category_id: str | None
) -> dict[str, object]:
    """`TAG-R15` with `SPD-R28`: what the trail keeps of the tags a category change took off.

    The category the row was left with is the rule the removal was read from, so it is recorded
    beside the tags: `TAG-S18`'s row is left counted in Groceries and `TAG-S20`'s is left with no
    category at all, and the two are told apart by this field.
    """
    return {
        **transaction_details(row),
        "category_id": category_id,
        "removed": [{"tag_id": one.id, "name": one.name} for one in removed],
    }
