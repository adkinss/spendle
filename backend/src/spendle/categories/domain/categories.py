"""A category, the rules that make one, and the set setup creates: `CAT-R01` to `CAT-R07`.

A category belongs to a household and to nobody inside it: `CAT-R11` says every member reads the
same names and colours, so the record carries no owner and no visibility, unlike an account
(`ACC-R09`). Every rule here takes the household's categories as they stand and the acting member,
so a refusal is decided without a database.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from spendle.categories.domain.errors import (
    CategoryLimitReached,
    DuplicateCategoryName,
    InvalidCategoryName,
    UnknownCategoryColor,
    UnknownCategoryKind,
)
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role, Viewer

#: `CAT-R02`: a category name is 1 to 40 characters.
NAME_MIN_LENGTH = 1
NAME_MAX_LENGTH = 40

#: `CAT-R04`: a household holds at most this many categories.
CATEGORY_LIMIT = 100


class CategoryKind(StrEnum):
    """`CAT-R01`, `CAT-R07`: a category is income or expense, and its kind never changes."""

    INCOME = "INCOME"
    EXPENSE = "EXPENSE"


class CategoryColor(StrEnum):
    """`CAT-R05`: the project's chart palette, one value per colour a category may be drawn in.

    The values are the palette's own names, so a screen draws a category with the token of the same
    name: `chart-3` is `--color-chart-3` in `frontend/src/app/tokens.css`, which the phase 0 mocks
    spell `--chart-3`. The first two are the two the approved token sheet holds; the other six are
    the addition phase 4's mocks propose, each measured against the surface it is drawn on
    (`docs/mocks/phase-04-categories/README.md`).
    """

    CHART_1 = "chart-1"
    CHART_2 = "chart-2"
    CHART_3 = "chart-3"
    CHART_4 = "chart-4"
    CHART_5 = "chart-5"
    CHART_6 = "chart-6"
    CHART_7 = "chart-7"
    CHART_8 = "chart-8"


@dataclass(frozen=True)
class DefaultCategory:
    """One row of `CAT-R03`'s set: the name setup gives a category, its kind and its colour."""

    name: str
    kind: CategoryKind
    color: CategoryColor


#: `CAT-R03`: the household's first categories, in the order setup makes them. The income pair takes
#: the first two slots of the palette and the twelve expense names cycle the other six, so each of
#: those six is used exactly twice and the two income colours stay the income pair. `CAT-R03` names
#: each of them, so the list is written out rather than derived.
DEFAULT_CATEGORIES: tuple[DefaultCategory, ...] = (
    DefaultCategory("Salary", CategoryKind.INCOME, CategoryColor.CHART_1),
    DefaultCategory("Other Income", CategoryKind.INCOME, CategoryColor.CHART_2),
    DefaultCategory("Groceries", CategoryKind.EXPENSE, CategoryColor.CHART_3),
    DefaultCategory("Dining", CategoryKind.EXPENSE, CategoryColor.CHART_4),
    DefaultCategory("Housing", CategoryKind.EXPENSE, CategoryColor.CHART_5),
    DefaultCategory("Utilities", CategoryKind.EXPENSE, CategoryColor.CHART_6),
    DefaultCategory("Transportation", CategoryKind.EXPENSE, CategoryColor.CHART_7),
    DefaultCategory("Insurance", CategoryKind.EXPENSE, CategoryColor.CHART_8),
    DefaultCategory("Health", CategoryKind.EXPENSE, CategoryColor.CHART_3),
    DefaultCategory("Entertainment", CategoryKind.EXPENSE, CategoryColor.CHART_4),
    DefaultCategory("Shopping", CategoryKind.EXPENSE, CategoryColor.CHART_5),
    DefaultCategory("Subscriptions", CategoryKind.EXPENSE, CategoryColor.CHART_6),
    DefaultCategory("Fees", CategoryKind.EXPENSE, CategoryColor.CHART_7),
    DefaultCategory("Other Spending", CategoryKind.EXPENSE, CategoryColor.CHART_8),
)


@dataclass(frozen=True)
class Actor:
    """The acting member, as this area needs them: an id, a role, and whether they are active.

    The identity area's `Member` is not this: an area talks to its neighbours through its own values
    (`PLAN.md` section 3), and `CAT-R06` asks for two of a member's facts, not for the member.
    """

    member_id: str
    role: Role
    is_active: bool = True

    @classmethod
    def of(cls, viewer: Viewer) -> Actor:
        """The actor behind a request.

        A viewer is resolved from a session, and `IDN-R44` ends a deactivated member's sessions, so
        a viewer is an active member: no request carries one for a deactivated member.
        """
        return cls(member_id=viewer.member_id, role=viewer.role, is_active=True)


@dataclass(frozen=True)
class Category:
    """`CAT-R01`: a category, with exactly the facts the requirement lists.

    No fact here belongs to a member, which is `CAT-R11` written down: the set is the household's,
    and every member reads the same one.
    """

    id: str
    household_id: str
    name: str
    kind: CategoryKind
    color: CategoryColor
    created_at: datetime


def require_a_writer(actor: Actor) -> None:
    """`CAT-R06`, `CAT-R19`, `IDN-R12`: a Viewer reads the set and changes none of it.

    One refusal for the two places the rule is stated — a category and a rule — because it is one
    rule: a Viewer creates, renames, recolours, deletes, pauses and unpauses neither (`CAT-R06`,
    `CAT-R19`). Whether the member is active is not read here: `IDN-R44` ends a deactivated member's
    sessions, so no request carries one, and `require_a_creator` reads it for the act that makes a
    row, exactly as `ACC-R05`'s own creator check does.
    """
    if not actor.role.can_write:
        raise Forbidden(f"a {actor.role.value} may not change a category", actor.role)


def require_a_creator(actor: Actor) -> None:
    """`CAT-R06`: an active member makes a category, and a Viewer makes none.

    The role is refused before the status (`IDN-R50`), and both come before the limit and the name
    are read. That order is what makes `CAT-S03`'s "no row stored" true rather than lucky: what a
    caller without the role sent is never read at all.
    """
    require_a_writer(actor)
    if not actor.is_active:
        raise Forbidden(f"a deactivated {actor.role.value} may not create a category", actor.role)


def parse_category_kind(value: CategoryKind | str) -> CategoryKind:
    """`CAT-R01`, `CAT-R07`: one of the two kinds, or a refusal naming the one that was not."""
    if isinstance(value, CategoryKind):
        return value
    try:
        return CategoryKind(value)
    except ValueError as exc:
        raise UnknownCategoryKind(value) from exc


def parse_category_color(value: CategoryColor | str) -> CategoryColor:
    """`CAT-R05`: a colour from the chart palette, or a refusal naming the one that was not.

    Parsed here rather than by the request body's own type, so a colour outside the palette is the
    same kind of refusal as an unknown kind: a code a client branches on and a sentence a member
    reads, instead of a difference in how the framework reads the body (`SPD-R27`).
    """
    if isinstance(value, CategoryColor):
        return value
    try:
        return CategoryColor(value)
    except ValueError as exc:
        raise UnknownCategoryColor(value) from exc


def check_category_name(name: str, *, held_names: Sequence[str]) -> str:
    """`CAT-R02`: one to 40 characters, and unique in the household without regard to case.

    The comparison ignores case and surrounding space, and it spans both kinds: the name is what a
    member reads in a picker, so an income category holds it against an expense one. Only names are
    passed in, so the rule is the same one whether a category is being created or renamed.
    """
    trimmed = name.strip()
    if not NAME_MIN_LENGTH <= len(trimmed) <= NAME_MAX_LENGTH:
        raise InvalidCategoryName()
    if trimmed.casefold() in {held.strip().casefold() for held in held_names}:
        raise DuplicateCategoryName(trimmed)
    return trimmed


def check_room_for_another(held_count: int) -> None:
    """`CAT-R04`: a household holds at most a hundred categories, and the refusal names the limit.

    The count is passed in rather than derived, so the rule is one sentence in one place and a
    caller that has already counted the set does not count it twice.
    """
    if held_count >= CATEGORY_LIMIT:
        raise CategoryLimitReached(CATEGORY_LIMIT)


def new_category(
    *,
    id: str,
    household_id: str,
    name: str,
    kind: CategoryKind | str,
    color: CategoryColor | str,
    actor: Actor,
    now: datetime,
    held: Sequence[Category] = (),
) -> Category:
    """Make a category: `CAT-R01` to `CAT-R06`, checked in an order a refusal can be read from.

    The role is checked first (`CAT-R06`), then the limit (`CAT-R04`), then the name (`CAT-R02`),
    the kind (`CAT-R01`) and the colour (`CAT-R05`). The limit comes before the request's own
    fields, because it is the household's state rather than the member's mistake: at a hundred
    categories, a complaint about a name is not what the member has to act on first.

    The kind is settled here and nothing in this area changes one afterwards (`CAT-R07`), and the
    colour has no default: `CAT-R05` says it comes from the palette, so the form or the caller names
    the slot rather than this module inventing one.
    """
    require_a_creator(actor)
    check_room_for_another(len(held))
    return Category(
        id=id,
        household_id=household_id,
        name=check_category_name(name, held_names=[category.name for category in held]),
        kind=parse_category_kind(kind),
        color=parse_category_color(color),
        created_at=now,
    )


def default_categories(
    *, household_id: str, make_id: Callable[[], str], now: datetime
) -> list[Category]:
    """`CAT-R03`: the household's first categories, made at setup like any other row.

    They are made from the spec's own list rather than through `new_category`: at setup there is no
    acting member for `CAT-R06` to read a role from, and the names, the kinds and the colours are
    the spec's rather than a request's. What setup makes is ordinary rows, so `CAT-R03` says each
    is renameable, recolorable and deletable like any other.

    The id comes from the caller, as it does everywhere (`SPD-R05`): an id carries the instant it
    was minted, and the clock is the seam a test pins.
    """
    return [
        Category(
            id=make_id(),
            household_id=household_id,
            name=row.name,
            kind=row.kind,
            color=row.color,
            created_at=now,
        )
        for row in DEFAULT_CATEGORIES
    ]
