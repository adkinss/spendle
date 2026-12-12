"""The tags area's use cases: the set, a create, and the three acts on one tag.

`TAG-S04`, `S05` and `S07` to `S10` live here, over the ports of this package. Every rule they apply
is in `domain/`; what these do is the order and the transaction: who is asked first (`TAG-R07`,
`IDN-R50`), what is read, and what is written together — a change with its record in the trail
(`TAG-R07`, `IDN-R51`), and a delete whose rows, whose tag and whose record are one act (`TAG-R08`,
`SPD-R26`).

**A tag is read with the two things a screen draws it by.** `TAG-R04` draws a tag as its name and
its colour together, and its scope is drawn as the category's own name — the approved
`settings-tags.html` shows *Everywhere* or *Dining* in a Scope column, never an id. `TAG-R08` draws
the count of what a delete would remove in a *Transactions* column. So every read here answers a
`TagWithUsage`: the record, how many transactions carry it, and the name of the category it is tied
to, read in one transaction so a row and its count cannot disagree. The name comes from the
categories area through a port, because a category is that area's row (`PLAN.md` section 3).

**The scope's name is read by the acts too, and that is deliberate.** A create, a rename and a
recolour each answer with the tag they leave behind, and each of those answers carries the scope's
name, so a client has one shape to draw rather than two. The read is one household's own set of
categories, which is a small query beside the write it travels with.

**One refusal is this layer's rather than the domain's.** `TAG-R04` ties a tag to a category *of its
household*, and the domain cannot know which ids those are, because it holds no database. The create
reads the household's categories and refuses an id that names none of them (`UnknownTagCategory`),
so a member meets a sentence rather than the key's failed statement (`SPD-R27`).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer
from spendle.tags.application.ports import Database, Repositories, TagWithUsage
from spendle.tags.domain.errors import UnknownTag, UnknownTagCategory
from spendle.tags.domain.tags import (
    Actor,
    Tag,
    TagColor,
    TagUsage,
    check_room_for_another,
    new_tag,
    recolored,
    renamed,
    require_a_creator,
    require_a_writer,
)

#: `IDN-R51`, `TAG-R07`: the four acts of this slice, each under its own name in the trail.
TAG_CREATED_KIND = "tag_created"
TAG_RENAMED_KIND = "tag_renamed"
TAG_RECOLORED_KIND = "tag_recolored"
TAG_DELETED_KIND = "tag_deleted"


def tag_details(tag: Tag) -> dict[str, object]:
    """`TAG-R01`: a tag's whole record, as the trail keeps it.

    Every fact of the requirement is here, and the id among them, because the trail is what
    `SPD-R28` reads to reconstruct a change: this is what a record of a create carries, and what the
    record of the delete that later removed the row holds inside itself.
    """
    return {
        "tag_id": tag.id,
        "name": tag.name,
        "category_id": tag.category_id,
        "color": tag.color.value,
        "created_at": tag.created_at.isoformat(),
    }


async def readable_tag(repositories: Repositories, *, viewer: Viewer, tag_id: str) -> Tag:
    """`TAG-R06`, `TAG-R08`: the tag the viewer asked for, or the refusal absence gets.

    One helper for every act, so no act looks a tag up a little differently from its neighbour: the
    lookup is by the viewer's own household, and a tag that is not there is refused with the same
    answer whatever was asked of it (`TAG-S09`).
    """
    held = await repositories.tags.find_by_id(tag_id, household_id=viewer.household_id)
    if held is None:
        raise UnknownTag()
    return held


async def names_of_the_households_categories(
    repositories: Repositories, *, viewer: Viewer
) -> Mapping[str, str]:
    """`TAG-R04`: every category of this household by id, which is what a scope is drawn from."""
    return await repositories.category_names.names_of(viewer=viewer)


async def checked_scope(
    repositories: Repositories, *, viewer: Viewer, category_id: str | None
) -> str | None:
    """`TAG-R04`: the scope a create named, or the refusal an id of nobody's category gets.

    The domain has already turned a blank scope into no category at all (`parse_scope`), so what
    arrives here is either nothing or an id. An id has to be one of this household's categories:
    the key would refuse the row as well, but a member would meet a failed statement rather than a
    sentence (`SPD-R27`), and an id of another household's category must never be written
    (`SPD-R11`).
    """
    if category_id is None:
        return None
    if category_id not in await names_of_the_households_categories(repositories, viewer=viewer):
        raise UnknownTagCategory()
    return category_id


async def with_usage(
    repositories: Repositories, *, tag: Tag, names: Mapping[str, str]
) -> TagWithUsage:
    """`TAG-R04`, `TAG-R08`: one tag, what its scope is called, and what carries it."""
    return TagWithUsage(
        tag=tag,
        usage=TagUsage(transactions=await repositories.tags.carriers_of(tag.id)),
        category_name=None if tag.category_id is None else names.get(tag.category_id),
    )


@dataclass(frozen=True)
class DeletedTag:
    """`TAG-R08`: what a delete removed, which is what the trail says it removed.

    The count is the one read inside the act, so the record of a delete names the number of rows
    that really went rather than the number a screen was shown a moment earlier (`SPD-R25`).
    """

    tag: Tag
    removed: TagUsage


class ReadTags:
    """`TAG-S05`, `S10`, `TAG-R06`, `TAG-R08`: one set of names, colours, scopes and counts.

    The read takes a viewer and nothing else. There is no member to filter by, because a tag belongs
    to the household and to nobody inside it: `TAG-R06` is this signature rather than a promise,
    which is why `TAG-S05`'s three members are compared with one another.

    Two reads make the answer — the set and the counts — and they are read inside one transaction,
    so a tag and the number of transactions carrying it are one instant's answer. This is also the
    read `TAG-R08` confirms a delete from: every row carries its count.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> list[TagWithUsage]:
        """Every tag, with its scope's name and what carries it, in the household's order."""
        async with self._database.repositories() as repositories:
            held = await repositories.tags.all_of_household(viewer.household_id)
            counts = await repositories.tags.counts_of_household(viewer.household_id)
            names = await names_of_the_households_categories(repositories, viewer=viewer)
        return [
            TagWithUsage(
                tag=tag,
                usage=TagUsage(transactions=counts.get(tag.id, 0)),
                category_name=None if tag.category_id is None else names.get(tag.category_id),
            )
            for tag in held
        ]


class CreateTag:
    """`TAG-S01` to `S04`, `S06`, `TAG-R01` to `R05`: an active member makes a tag."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self,
        *,
        viewer: Viewer,
        name: str,
        color: TagColor | str,
        category_id: str | None,
    ) -> TagWithUsage:
        """The tag as it was stored, or the refusal that stopped it.

        The role is checked before the household is read (`TAG-R07`), which is what makes
        `TAG-S07`'s "nothing is stored" a fact about the refusal rather than about a rollback. The
        household's set is read once, for the count of `TAG-R05` and the names of `TAG-R02` both,
        and the scope is checked against the household's categories before anything is written
        (`TAG-R04`). The row and its record in the trail are one transaction (`TAG-R07`, `SPD-R26`).
        """
        actor = Actor.of(viewer)
        require_a_creator(actor)
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            held = await repositories.tags.all_of_household(viewer.household_id)
            check_room_for_another(len(held))
            names = await names_of_the_households_categories(repositories, viewer=viewer)
            scope = await checked_scope(repositories, viewer=viewer, category_id=category_id)
            tag = new_tag(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                name=name,
                category_id=scope,
                color=color,
                actor=actor,
                now=now,
                held=held,
            )
            await repositories.tags.add(tag)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=TAG_CREATED_KIND,
                at=now,
                details=tag_details(tag),
            )
        # `TAG-R08`: nothing can carry a tag that did not exist a moment ago, so the count is
        # nought without a second read.
        return TagWithUsage(
            tag=tag,
            usage=TagUsage(transactions=0),
            category_name=None if tag.category_id is None else names.get(tag.category_id),
        )


class RenameTag:
    """`TAG-S04`, `TAG-R02`, `TAG-R04`, `TAG-R07`: a member renames a tag."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, tag_id: str, name: str) -> TagWithUsage:
        """`TAG-R02`, `TAG-R04`: the name changes, the scope does not, and the act is recorded."""
        require_a_writer(Actor.of(viewer))
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            tag = await readable_tag(repositories, viewer=viewer, tag_id=tag_id)
            # Every name of the household, so the comparison is complete; `renamed` leaves this
            # tag's own name out of it, which is what lets a member fix a name's case.
            held = await repositories.tags.all_of_household(viewer.household_id)
            under_a_new_name = renamed(tag, name=name, held=held)
            await repositories.tags.save_name(tag_id, under_a_new_name.name)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=TAG_RENAMED_KIND,
                at=now,
                details={"tag_id": tag_id, "from": tag.name, "to": under_a_new_name.name},
            )
            names = await names_of_the_households_categories(repositories, viewer=viewer)
            return await with_usage(repositories, tag=under_a_new_name, names=names)


class RecolorTag:
    """`TAG-S04`, `TAG-R03`, `TAG-R04`, `TAG-R07`: a member recolours a tag."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, tag_id: str, color: TagColor | str) -> TagWithUsage:
        """`TAG-R03`, `TAG-R04`: the colour changes from the palette, and the act is recorded."""
        require_a_writer(Actor.of(viewer))
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            tag = await readable_tag(repositories, viewer=viewer, tag_id=tag_id)
            in_another_colour = recolored(tag, color=color)
            await repositories.tags.save_color(tag_id, in_another_colour.color)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=TAG_RECOLORED_KIND,
                at=now,
                details={
                    "tag_id": tag_id,
                    "from": tag.color.value,
                    "to": in_another_colour.color.value,
                },
            )
            names = await names_of_the_households_categories(repositories, viewer=viewer)
            return await with_usage(repositories, tag=in_another_colour, names=names)


class DeleteTag:
    """`TAG-S08`, `S09`, `TAG-R08`: a member deletes a tag, and every row carrying it goes first."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, tag_id: str) -> DeletedTag:
        """`TAG-R08`: the rows that carry the tag, then the tag, in one act.

        The count is read inside this transaction rather than taken from a screen's earlier answer,
        so the record names what the act really removed (`SPD-R25`). The rows go before the tag
        because the key holds the tag until they are gone (`fk_transaction_tags_tag_id`), and all
        three writes are one transaction (`SPD-R26`).
        """
        require_a_writer(Actor.of(viewer))
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            tag = await readable_tag(repositories, viewer=viewer, tag_id=tag_id)
            removed = await repositories.tags.remove_carriers(tag_id)
            await repositories.tags.remove(tag_id)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=TAG_DELETED_KIND,
                at=now,
                details={**tag_details(tag), "transactions": removed},
            )
        return DeletedTag(tag=tag, removed=TagUsage(transactions=removed))
