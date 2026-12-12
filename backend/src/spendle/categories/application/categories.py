"""The categories area's use cases: reading the set, making one, and the acts on one.

`CAT-S01` to `CAT-S09` live here, over the ports of this package. Every rule they apply is in
`domain/`; what these do is the order and the transaction: who is asked first (`CAT-R06`,
`IDN-R50`), what is read, and what is written together — a change with its record in the trail
(`CAT-R10`), and a delete whose moves, whose row and whose record are one act (`CAT-R08`,
`SPD-R26`).

Three decisions in this module are the slice's rather than the spec's, and each is in its note: the
read takes a viewer and no member, because `CAT-R11` says there is nothing to filter on; the name
comparison leaves the category's own name out of the way, so a member can fix a name's case; and the
delete's target is resolved before anything moves, so a target that names nobody is refused rather
than half-applied.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.categories.application.ports import CategorisedRows, Database, Repositories
from spendle.categories.domain.acts import (
    CategoryUsage,
    checked_target,
    parse_target,
    recolored,
    renamed,
)
from spendle.categories.domain.categories import (
    Actor,
    Category,
    CategoryColor,
    CategoryKind,
    check_room_for_another,
    new_category,
    require_a_creator,
    require_a_writer,
)
from spendle.categories.domain.errors import CategoryNotFound
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51`, `CAT-R10`: the four acts of this slice, each under its own name in the trail.
CATEGORY_CREATED_KIND = "category_created"
CATEGORY_RENAMED_KIND = "category_renamed"
CATEGORY_RECOLORED_KIND = "category_recolored"
CATEGORY_DELETED_KIND = "category_deleted"


@dataclass(frozen=True)
class DeletedCategory:
    """`CAT-R08`: what a delete moved, which is what the report and the trail say."""

    category: Category
    target: Category | None
    moved: CategoryUsage


def category_details(category: Category) -> dict[str, object]:
    """`CAT-R01`: a category's whole record, as the trail keeps it.

    Every fact of the requirement is here, and the id among them, because the trail is what
    `SPD-R28` reads to reconstruct a change: this is what a record of a create carries, and what the
    record of the delete that later removed the row holds inside itself.
    """
    return {
        "category_id": category.id,
        "name": category.name,
        "kind": category.kind.value,
        "color": category.color.value,
        "created_at": category.created_at.isoformat(),
    }


async def readable_category(
    repositories: Repositories, *, viewer: Viewer, category_id: str
) -> Category:
    """`CAT-R11`: the category the viewer asked for, or the refusal absence gets.
     One helper for every act, so no act looks a category up a little differently from its
    neighbour: the lookup is by the viewer's own household, and a category that is not there is
    refused with the same answer whatever was asked of it.
    """
    held = await repositories.categories.find_by_id(category_id, household_id=viewer.household_id)
    if held is None:
        raise CategoryNotFound()
    return held


async def usage_of(repositories: Repositories, category_id: str) -> CategoryUsage:
    """`CAT-R08`: everything that names the category, counted across the areas that hold it.
     The transactions, the split parts and the bills are other areas' rows and the rules are this
    area's, so the counts come from three ports rather than from one query — the price of the rule
    that no area reads another's tables (`PLAN.md` section 3).
    """
    categorised: CategorisedRows = repositories.categorised
    return CategoryUsage(
        transactions=await categorised.count_transactions(category_id),
        split_parts=await categorised.count_split_parts(category_id),
        rules=await repositories.categories.count_rules(category_id),
        bills=await repositories.billed.count_bills(category_id),
    )


async def move_everything(
    repositories: Repositories, category_id: str, *, to: str | None
) -> CategoryUsage:
    """`CAT-R08`: every row that names the category, moved, and the counts of what moved.

    A transaction and a bill move to the target whether it is a category or nowhere at all, because
    each may carry no category (`ACC-R18`, `BIL-R10`). A split part and a rule only move to a
    category, because both have to name one — and `checked_target` has already refused the act
    otherwise, so those two calls happen only when the target is a category. A tag tied to the
    category moves either way (`TAG-R18`), and it is moved before the row goes: made global, it is
    still in scope for every transaction that carries it.
    """
    categorised: CategorisedRows = repositories.categorised
    transactions = await categorised.move_transactions(category_id, to=to)
    bills = await repositories.billed.move_bills(category_id, to=to)
    # `TAG-R18`: the tags tied to the category follow the same target, and `CategoryUsage` does not
    # count them — a tag is not a row that names a category for the report to total, it is a word
    # that has to stay in scope.
    await repositories.tied_tags.move_tags(category_id, to=to)
    if to is None:
        return CategoryUsage(transactions=transactions, split_parts=0, rules=0, bills=bills)
    return CategoryUsage(
        transactions=transactions,
        split_parts=await categorised.move_split_parts(category_id, to=to),
        rules=await repositories.categories.move_rules(category_id, to=to),
        bills=bills,
    )


class ReadCategories:
    """`CAT-S01`, `CAT-S09`, `CAT-R11`: one set of names and colours, for every member.

    The read takes a viewer and nothing else. There is no member to filter by, because a category
    belongs to the household and to nobody inside it: `CAT-R11` is this signature rather than a
    promise, which is why `CAT-S09`'s three members are compared with one another.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> list[Category]:
        """Every category of the household, by name, whoever is asking (`CAT-R11`)."""
        async with self._database.repositories() as repositories:
            return await repositories.categories.all_of_household(viewer.household_id)


@dataclass(frozen=True)
class CategoryWithUsage:
    """`CAT-R08`: one category and everything that names it, read in one transaction.

    The two are one answer because they are one question — the approved `categories.html` says "It
    names 12 transactions, 2 split parts and 1 rule condition today" beside the control that deletes
    the category, and a screen that read the category and then the counts could show a count for a
    category that had already changed.
    """

    category: Category
    usage: CategoryUsage


class ReadOneCategory:
    """`CAT-R11` with `CAT-R08`: one category of the household, and what a delete would move.

    Slice 4.7 adds it, because the counts belong to the same panel as the category they are about:
    `usage_of` is what a delete checks before it moves anything, and this is the same read made
    before the act rather than during it.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, category_id: str) -> CategoryWithUsage:
        """The category and its counts, or the refusal absence gets (`CAT-R11`)."""
        async with self._database.repositories() as repositories:
            category = await readable_category(repositories, viewer=viewer, category_id=category_id)
            usage = await usage_of(repositories, category_id)
        return CategoryWithUsage(category=category, usage=usage)


class CreateCategory:
    """`CAT-S01` to `CAT-S04`, `CAT-R01` to `R06`: an active member makes a category."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self,
        *,
        viewer: Viewer,
        name: str,
        kind: CategoryKind | str,
        color: CategoryColor | str,
    ) -> Category:
        """The category as it was stored, or the refusal that stopped it.
         The role is checked before the household is read (`CAT-R06`), which is what makes
        `CAT-S03`'s "no row stored" a fact about the refusal rather than about a rollback. The
        household's set is read once, for the count of `CAT-R04` and the names of `CAT-R02` both,
        and the row and its record in the trail are written in one transaction (`CAT-R10`,
        `SPD-R26`).
        """
        actor = Actor.of(viewer)
        require_a_creator(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            held = await repositories.categories.all_of_household(viewer.household_id)
            check_room_for_another(len(held))
            category = new_category(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                name=name,
                kind=kind,
                color=color,
                actor=actor,
                now=now,
                held=held,
            )
            await repositories.categories.add(category)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=CATEGORY_CREATED_KIND,
                at=now,
                details=category_details(category),
            )
        return category


class RenameCategory:
    """`CAT-S05`, `CAT-R02`, `CAT-R06`, `CAT-R10`: a member renames a category."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, category_id: str, name: str) -> Category:
        """`CAT-R02`, `CAT-R06`: the name changes, the kind does not, and the act is recorded."""
        require_a_writer(Actor.of(viewer))
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            category = await readable_category(repositories, viewer=viewer, category_id=category_id)
            # Every name of the household, so the comparison is complete; `renamed` leaves this
            # category's own name out of it, which is what lets a member fix a name's case.
            held = await repositories.categories.all_of_household(viewer.household_id)
            under_a_new_name = renamed(category, name=name, held=held)
            await repositories.categories.save_name(category_id, under_a_new_name.name)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=CATEGORY_RENAMED_KIND,
                at=now,
                details={
                    "category_id": category_id,
                    "from": category.name,
                    "to": under_a_new_name.name,
                },
            )
        return under_a_new_name


class RecolorCategory:
    """`CAT-S05`, `CAT-R05`, `CAT-R06`, `CAT-R10`: a member recolours a category."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, category_id: str, color: CategoryColor | str
    ) -> Category:
        """`CAT-R05`, `CAT-R06`: the colour changes from the palette, and the act is recorded."""
        require_a_writer(Actor.of(viewer))
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            category = await readable_category(repositories, viewer=viewer, category_id=category_id)
            in_another_colour = recolored(category, color=color)
            await repositories.categories.save_color(category_id, in_another_colour.color)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=CATEGORY_RECOLORED_KIND,
                at=now,
                details={
                    "category_id": category_id,
                    "from": category.color.value,
                    "to": in_another_colour.color.value,
                },
            )
        return in_another_colour


class DeleteCategory:
    """`CAT-S06` to `CAT-S08`, `CAT-R07` to `CAT-R10`: a member deletes a category with a target."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, category_id: str, target: str | None
    ) -> DeletedCategory:
        """`CAT-R08`, `CAT-R09`: the row goes, and everything that named it names the target.

        `target` is a category id, or `uncategorized` for nowhere at all (`CAT-R08`); saying nothing
        is refused before anything is read (`CAT-R09`). The target is resolved to a real category
        before anything moves, so a target that names nobody — or the category being deleted — is
        refused with the rows exactly where they were. The moves, the row and the record are one
        transaction (`SPD-R26`), and the answer carries the counts a report reads.
        """
        require_a_writer(Actor.of(viewer))
        now = self._clock.now()
        named = parse_target(target)

        async with self._database.repositories() as repositories:
            category = await readable_category(repositories, viewer=viewer, category_id=category_id)
            held_target = (
                None
                if named is None
                else await readable_category(repositories, viewer=viewer, category_id=named)
            )
            checked_target(
                category,
                target=held_target,
                usage=await usage_of(repositories, category_id),
            )
            moved = await move_everything(repositories, category_id, to=named)
            await repositories.categories.remove(category_id)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=CATEGORY_DELETED_KIND,
                at=now,
                details=deletion_details(category, target=held_target, moved=moved),
            )
        return DeletedCategory(category=category, target=held_target, moved=moved)


def deletion_details(
    category: Category, *, target: Category | None, moved: CategoryUsage
) -> dict[str, object]:
    """`CAT-R08`, `CAT-R10`: what the trail keeps of a delete — the record, the target, the counts.

    The row is gone afterwards, so the trail is the only place its facts survive (`SPD-R28`); the
    target is part of what it keeps because a delete is the one act of this area that cannot be read
    back out of the schema afterwards.
    """
    return {
        **category_details(category),
        "target_category_id": None if target is None else target.id,
        "target_name": None if target is None else target.name,
        "uncategorized": target is None,
        "transactions": moved.transactions,
        "split_parts": moved.split_parts,
        "rules": moved.rules,
        "bills": moved.bills,
    }
