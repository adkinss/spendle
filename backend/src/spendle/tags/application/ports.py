"""The tags area's use cases: reading the set, making one, and the acts on one.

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
household*, and the domain cannot know which ids that is, because it holds no database. The create
reads the household's categories and refuses an id that names none of them (`UnknownTagCategory`),
so a member meets a sentence rather than the key's failed statement (`SPD-R27`).
"""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, runtime_checkable

from spendle.shared.domain.exporting import AFile
from spendle.shared.domain.viewer import Viewer
from spendle.tags.domain.tags import Tag, TagColor, TagUsage


@runtime_checkable
class Tags(Protocol):
    """The household's tags, as the schema holds them (`TAG-R01`).

    The counts are this port's own, unlike the categories area's: what carries a tag is
    `transaction_tags`, which is this area's table (`TAG-R09`), so nothing of another area is read
    to answer how many transactions carry one.
    """

    async def add(self, tag: Tag) -> None:
        """Write one tag."""
        ...

    async def find_by_id(self, tag_id: str, *, household_id: str) -> Tag | None:
        """One tag of this household, or nothing (`TAG-R06`)."""
        ...

    async def all_of_household(self, household_id: str) -> list[Tag]:
        """Every tag of the household, by name (`TAG-R06`)."""
        ...

    async def counts_of_household(self, household_id: str) -> Mapping[str, int]:
        """`TAG-R08`: how many transactions carry each tag, under the tag's own id.

        One read for the whole set, so the list a member confirms a delete from is one query rather
        than one query per row, and every count in one answer is read at one instant.
        """
        ...

    async def carriers_of(self, tag_id: str) -> int:
        """`TAG-R08`: how many transactions carry this tag, read inside the act that removes it."""
        ...

    async def save_name(self, tag_id: str, name: str) -> None:
        """`TAG-R02`: the name, and nothing else about the tag."""
        ...

    async def save_color(self, tag_id: str, color: TagColor) -> None:
        """`TAG-R03`: the colour, and nothing else about the tag."""
        ...

    async def remove_carriers(self, tag_id: str) -> int:
        """`TAG-R08`: every row that carries the tag, removed, and how many there were."""
        ...

    async def remove(self, tag_id: str) -> None:
        """`TAG-R08`: the row itself, once nothing carries it."""
        ...


@runtime_checkable
class CategoryNames(Protocol):
    """`TAG-R04`: the household's categories as names, for the scope a tag is drawn with.

    A category is the categories area's row (`CAT-R01`), so this area names neither its table nor
    its record: the composition root hands in that area's own adapter, which is a class around that
    area's read (`spendle.categories.adapters.tags`). What crosses is plain strings — an id and the
    name a member reads — because a scope is drawn as a name and never as an id (`SPD-R34`).

    The set is also what a create checks its scope against (`TAG-R04`): an id that is not a key of
    this mapping names no category of this household.
    """

    async def names_of(self, *, viewer: Viewer) -> Mapping[str, str]:
        """`CAT-R02`: every category's own name, under the id a tag carries for it."""
        ...


@runtime_checkable
class AuditTrail(Protocol):
    """The one trail every act is appended to (`IDN-R51`, `TAG-R07`)."""

    async def record(
        self,
        *,
        id: str,
        household_id: str,
        acting_member_id: str | None,
        kind: str,
        at: datetime,
        details: Mapping[str, object],
    ) -> None:
        """Append one act, and nothing here changes or removes one (`IDN-R52`)."""
        ...


@runtime_checkable
class Repositories(Protocol):
    """Every repository one transaction hands over."""

    tags: Tags
    category_names: CategoryNames
    audit: AuditTrail
    #: `OPS-R27`, `TAG-R21`: the two files this area contributes to an export, read inside this
    #: transaction so that one export sees one database.
    exporting: Exporting


@runtime_checkable
class Exporting(Protocol):
    """`OPS-R27`, `TAG-R21`: this area's two files, which are the household's and so are every
    member's.

    `TAG-R06` makes the tags one set per household that every member reads, so there is no member
    to scope these rows to: the viewer is handed over for the same reason every read here is
    scoped by a household, and no row is filtered. An Owner's export holds these two files as well
    (`OPS-R29`).
    """

    async def the_files(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`TAG-R21`: the household's tags, and which transaction carries which."""
        ...


@runtime_checkable
class Database(Protocol):
    """The database, as a series of transactions (`SPD-R26`)."""

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...


@dataclass(frozen=True)
class TagWithUsage:
    """`TAG-R04`, `TAG-R08`: one tag, how many transactions carry it, and what its scope is called.

    The two beside the record are the read model rather than facts of a tag: `TAG-R01` lists six
    facts and neither of these is one, which is why they travel beside it. `category_name` is `None`
    for a global tag, which is how a screen knows to draw *Everywhere* (`TAG-R04`).
    """

    tag: Tag
    usage: TagUsage
    category_name: str | None
