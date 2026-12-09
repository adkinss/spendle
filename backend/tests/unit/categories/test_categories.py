"""The category record, the rules that make one, and the set setup creates: `CAT-R01` to `CAT-R07`.

These rules are pure: they read the household's categories as they stand and the acting member, so a
refusal is tested without a database. `CAT-S01` to `S04` and `S09` are named here as well as the
requirements they answer, because what each of the five decides — the default set, the duplicate
name, the role, the limit, and the fact that no part of a category belongs to a member — is decided
in this module. What they add on top, that a refused create stored no row and that three members
read three responses, belongs to the slices that have the table and the routes (4.2 and 4.7); this
slice is what a category *is*.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable, Iterator, Sequence
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime
from itertools import count

import pytest

from spendle.categories.domain.categories import (
    CATEGORY_LIMIT,
    DEFAULT_CATEGORIES,
    Actor,
    Category,
    CategoryColor,
    CategoryKind,
    check_category_name,
    check_room_for_another,
    default_categories,
    new_category,
    parse_category_color,
    parse_category_kind,
    require_a_creator,
    require_a_writer,
)
from spendle.categories.domain.errors import (
    CategoryLimitReached,
    DuplicateCategoryName,
    InvalidCategoryName,
    UnknownCategoryColor,
    UnknownCategoryKind,
)
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role

HOUSEHOLD_ID = "household-1"
CREATED_AT = datetime(2026, 12, 1, 9, 4, tzinfo=UTC)

#: `CAT-R03`'s set, in the order the requirement names it: two income, then the twelve expense ones.
DEFAULT_SET: tuple[tuple[str, CategoryKind, CategoryColor], ...] = (
    ("Salary", CategoryKind.INCOME, CategoryColor.CHART_1),
    ("Other Income", CategoryKind.INCOME, CategoryColor.CHART_2),
    ("Groceries", CategoryKind.EXPENSE, CategoryColor.CHART_3),
    ("Dining", CategoryKind.EXPENSE, CategoryColor.CHART_4),
    ("Housing", CategoryKind.EXPENSE, CategoryColor.CHART_5),
    ("Utilities", CategoryKind.EXPENSE, CategoryColor.CHART_6),
    ("Transportation", CategoryKind.EXPENSE, CategoryColor.CHART_7),
    ("Insurance", CategoryKind.EXPENSE, CategoryColor.CHART_8),
    ("Health", CategoryKind.EXPENSE, CategoryColor.CHART_3),
    ("Entertainment", CategoryKind.EXPENSE, CategoryColor.CHART_4),
    ("Shopping", CategoryKind.EXPENSE, CategoryColor.CHART_5),
    ("Subscriptions", CategoryKind.EXPENSE, CategoryColor.CHART_6),
    ("Fees", CategoryKind.EXPENSE, CategoryColor.CHART_7),
    ("Other Spending", CategoryKind.EXPENSE, CategoryColor.CHART_8),
)


def actor(
    member_id: str = "member-sam", *, role: Role = Role.OWNER, is_active: bool = True
) -> Actor:
    """The acting member as this area needs them: an id, a role and whether they are active."""
    return Actor(member_id=member_id, role=role, is_active=is_active)


def id_maker() -> Callable[[], str]:
    """A fresh id each time, so a set of fourteen is fourteen different categories."""
    numbers: Iterator[int] = count(1)
    return lambda: f"category-{next(numbers)}"


def held_category(
    name: str,
    *,
    kind: CategoryKind = CategoryKind.EXPENSE,
    color: CategoryColor = CategoryColor.CHART_3,
) -> Category:
    """A category already in the household, for a rule that only reads the set it is in."""
    return Category(
        id=f"category-{name.casefold().replace(' ', '-')}",
        household_id=HOUSEHOLD_ID,
        name=name,
        kind=kind,
        color=color,
        created_at=CREATED_AT,
    )


def create_category(
    *,
    name: str = "Groceries",
    kind: CategoryKind | str = CategoryKind.EXPENSE,
    color: CategoryColor | str = CategoryColor.CHART_3,
    held: Sequence[Category] = (),
    by: Actor | None = None,
) -> Category:
    """A category made the way `CAT-S02` and `CAT-S03` make one, for a rule that only reads it."""
    return new_category(
        id="category-1",
        household_id=HOUSEHOLD_ID,
        name=name,
        kind=kind,
        color=color,
        actor=actor() if by is None else by,
        held=held,
        now=CREATED_AT,
    )


def test_CAT_S01_setup_creates_two_income_categories_and_the_twelve_expense_ones() -> None:
    """`CAT-S01`, `CAT-R01` to `CAT-R03`: the fourteen setup makes, their kinds and their colours.

    `CAT-R03` names "Salary" and "Other Income" and then the twelve expense names, and `CAT-S01`
    counts them the same way, so the set is fourteen. The rows read back out of the table are slice
    4.2's; what this slice decides is the list and the facts each row carries.
    """
    made = default_categories(household_id=HOUSEHOLD_ID, make_id=id_maker(), now=CREATED_AT)

    facts = [(category.name, category.kind, category.color) for category in made]
    assert facts == list(DEFAULT_SET)
    assert len(made) == 14
    assert len({category.name.casefold() for category in made}) == 14
    assert len({category.id for category in made}) == 14
    assert {category.household_id for category in made} == {HOUSEHOLD_ID}
    assert {category.created_at for category in made} == {CREATED_AT}


def test_CAT_S02_a_name_taken_without_regard_to_case_is_refused_and_nothing_is_added() -> None:
    """`CAT-S02`, `CAT-R02`: "groceries" is taken by "Groceries", and the set stays as it was.

    `CAT-R02`'s uniqueness spans both kinds, so the income name "Salary" blocks an expense category
    from taking it: the comparison is over the household's names rather than over one kind's. What
    this level shows of "the count is unchanged" is that the refusal comes before a category is made
    — the row that is not written is slice 4.2's.
    """
    held = [held_category("Groceries"), held_category("Salary", kind=CategoryKind.INCOME)]

    for taken in ("groceries", "  GROCERIES  ", "gRoCeRiEs"):
        with pytest.raises(DuplicateCategoryName):
            create_category(name=taken, held=held)
    with pytest.raises(DuplicateCategoryName):
        create_category(name="salary", kind=CategoryKind.EXPENSE, held=held)

    made = create_category(name="Travel", held=held)
    assert made.name == "Travel"
    assert [category.name for category in held] == ["Groceries", "Salary"]


def test_CAT_S03_a_viewer_creating_a_category_is_refused_by_role_before_anything_is_read() -> None:
    """`CAT-S03`, `CAT-R06`, `IDN-R50`: the Viewer is refused, and it is the role that refuses them.

    The role coming first is what makes "no row stored" a consequence rather than a coincidence:
    this call's name is taken and its kind is unknown, and neither is read, so a Viewer is told
    nothing about either. The Member's own call is made.
    """
    viewer = actor("member-vic", role=Role.VIEWER)

    with pytest.raises(Forbidden) as refused:
        create_category(name="groceries", kind="BOTH", held=[held_category("Groceries")], by=viewer)

    assert "Viewer" in str(refused.value)
    assert Role.VIEWER.value not in str(refused.value)
    made = create_category(name="Travel", by=actor("member-alex", role=Role.MEMBER))
    assert made.name == "Travel"


def test_CAT_S04_the_hundred_and_first_category_is_refused_naming_the_limit() -> None:
    """`CAT-S04`, `CAT-R04`: a hundred categories is the most a household holds, and it is named."""
    assert CATEGORY_LIMIT == 100
    full = [held_category(f"Category {number}") for number in range(CATEGORY_LIMIT)]

    with pytest.raises(CategoryLimitReached) as refused:
        create_category(name="One more", held=full)
    assert str(CATEGORY_LIMIT) in str(refused.value)

    # At ninety-nine the same call is made, so what is refused is the limit and not a count in
    # general (`CAT-R04`).
    made = create_category(name="The hundredth", held=full[: CATEGORY_LIMIT - 1])
    assert made.name == "The hundredth"
    check_room_for_another(CATEGORY_LIMIT - 1)
    with pytest.raises(CategoryLimitReached):
        check_room_for_another(CATEGORY_LIMIT)


def test_CAT_S09_the_set_is_the_households_and_no_part_of_it_belongs_to_a_member() -> None:
    """`CAT-S09`, `CAT-R11`: an Owner, a Member and a Viewer read the same names and colours.

    Why that is true is what this level decides. A category holds the six facts `CAT-R01` lists and
    not one of them is a member's: there is no owning member and no visibility as an account has
    (`ACC-R09`), so there is nothing for a read to filter on, and the set setup makes is a function
    of the household alone. Three members reading three responses is slice 4.2's table and 4.7's
    routes.
    """
    assert {field.name for field in fields(Category)} == {
        "id",
        "household_id",
        "name",
        "kind",
        "color",
        "created_at",
    }
    # The read takes no member and no role, so no two members can be answered differently.
    assert set(inspect.signature(default_categories).parameters) == {
        "household_id",
        "make_id",
        "now",
    }


def test_CAT_R01_a_category_holds_the_facts_the_spec_names() -> None:
    """`CAT-R01`: the six facts, and the record a create makes of them."""
    made = create_category(name="  Groceries  ", kind="EXPENSE", color="chart-3")

    assert made.id == "category-1"
    assert made.household_id == HOUSEHOLD_ID
    assert made.name == "Groceries"
    assert made.kind is CategoryKind.EXPENSE
    assert made.color is CategoryColor.CHART_3
    assert made.created_at == CREATED_AT


def test_CAT_R02_a_category_name_is_one_to_forty_characters() -> None:
    """`CAT-R02`: the length rule, the trimming, and the comparison that ignores case."""
    assert check_category_name("  Groceries  ", held_names=[]) == "Groceries"
    assert check_category_name("a" * 40, held_names=[]) == "a" * 40
    assert check_category_name("Groceries", held_names=["Dining", "Salary"]) == "Groceries"

    for name in ("", "   ", "a" * 41):
        with pytest.raises(InvalidCategoryName):
            check_category_name(name, held_names=[])
    for taken in ("Groceries", "  groceries ", "GROCERIES"):
        with pytest.raises(DuplicateCategoryName):
            check_category_name("groceries", held_names=["Dining", taken])


def test_CAT_R05_a_colour_comes_from_the_chart_palette_and_two_may_share_one() -> None:
    """`CAT-R05`: the palette a colour is drawn from, and that sharing one is allowed."""
    assert [colour.value for colour in CategoryColor] == [
        f"chart-{number}" for number in range(1, 9)
    ]
    for slot in CategoryColor:
        assert parse_category_color(slot.value) is slot
        assert parse_category_color(slot) is slot
    for unknown in ("pink", "", "chart-9"):
        with pytest.raises(UnknownCategoryColor):
            parse_category_color(unknown)

    # `CAT-R05`: two categories may share a colour, and the default set does — Health carries
    # Groceries' colour, and each of the six expense slots is used twice (`CAT-R03`).
    colours = [row.color for row in DEFAULT_CATEGORIES]
    assert len(set(colours)) == len(CategoryColor)
    assert colours.count(CategoryColor.CHART_3) == 2


def test_CAT_R06_a_viewer_creates_nothing_and_a_deactivated_member_creates_none() -> None:
    """`CAT-R06`, `IDN-R12`: the role refusal, and the active member the requirement names."""
    for allowed in (Role.OWNER, Role.MEMBER):
        require_a_writer(actor("member-sam", role=allowed))
        require_a_creator(actor("member-sam", role=allowed))

    with pytest.raises(Forbidden) as refused:
        require_a_writer(actor("member-vic", role=Role.VIEWER))
    assert "Viewer" in str(refused.value)
    assert Role.VIEWER.value not in str(refused.value)
    with pytest.raises(Forbidden):
        require_a_creator(actor("member-kim", is_active=False))
    # A Viewer who is not active is refused by role first, which is `IDN-R50`'s order.
    with pytest.raises(Forbidden) as refused:
        require_a_creator(actor("member-kim", role=Role.VIEWER, is_active=False))
    assert "Viewer" in str(refused.value)
    assert Role.VIEWER.value not in str(refused.value)


def test_CAT_R07_a_kind_is_one_of_the_two_and_a_made_category_is_never_edited_in_place() -> None:
    """`CAT-R07`: a category is `INCOME` or `EXPENSE`, and its kind is settled when it is made.

    The act `CAT-R07` refuses — moving a category's transactions to a category of the other kind —
    is the delete's target, and that act is slice 4.2's (`CAT-S06`). What this slice holds is that a
    kind is one of the two and that a made record cannot be edited in place, so no later act moves
    one by accident.
    """
    assert parse_category_kind("INCOME") is CategoryKind.INCOME
    assert parse_category_kind(CategoryKind.EXPENSE) is CategoryKind.EXPENSE
    for unknown in ("BOTH", "", "income"):
        with pytest.raises(UnknownCategoryKind):
            parse_category_kind(unknown)

    made = create_category(name="Salary", kind=CategoryKind.INCOME)
    assert made.kind is CategoryKind.INCOME
    with pytest.raises(FrozenInstanceError):
        made.__setattr__("kind", CategoryKind.EXPENSE)
