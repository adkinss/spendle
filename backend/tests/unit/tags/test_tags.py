"""The tag record and the rules that make one: `TAG-R01` to `TAG-R08`, and `TAG-R19`'s one rule.

These rules are pure: they read the household's tags as they stand and the acting member, so a
refusal is tested without a database. `TAG-S01` to `S09` are named here as well as the requirements
they answer, because what each of them decides — the name and its shape, the palette, the scope
settled at creation, the limit, the role, the count a delete is confirmed from, and the fact that no
part of a tag belongs to a member — is decided in this module. What they add on top, that a refused
create stored no row, that a delete removed the tag from the transactions that carried it and that
three members read three responses, belongs to the slices that have the tables and the routes (16.3
and 16.4); each docstring below names the slice that proves its own half.

`TAG-R19`'s rule is here because it is one sentence decided without a database, and slice 16.6's
integration tests are what prove the read it is applied to (`tests/integration/tags`).

`TAG-S10` is not here: that a household with no tags is answered with no rows rather than with an
error is the read's own decision, and the read is slice 16.4's.
"""

from __future__ import annotations

import inspect
from collections.abc import Sequence
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime

import pytest

from spendle.shared.domain.errors import Forbidden, NotFound
from spendle.shared.domain.viewer import Role
from spendle.tags.domain import tags as rules
from spendle.tags.domain.errors import (
    DuplicateTagName,
    InvalidTagName,
    InvalidTagNameCharacters,
    InvalidTagNameSpacing,
    TagLimitReached,
    UnknownTag,
    UnknownTagColor,
)
from spendle.tags.domain.tags import (
    NAME_MAX_LENGTH,
    NAME_MIN_LENGTH,
    TAG_LIMIT,
    Actor,
    Tag,
    TagColor,
    TagUsage,
    check_room_for_another,
    check_tag_name,
    new_tag,
    parse_tag_color,
    recolored,
    renamed,
    require_a_creator,
    require_a_writer,
)

HOUSEHOLD_ID = "household-1"
DINING = "category-dining"
GROCERIES = "category-groceries"
CREATED_AT = datetime(2026, 12, 1, 9, 4, tzinfo=UTC)


def actor(
    member_id: str = "member-sam", *, role: Role = Role.OWNER, is_active: bool = True
) -> Actor:
    """The acting member as this area needs them: an id, a role and whether they are active."""
    return Actor(member_id=member_id, role=role, is_active=is_active)


def held_tag(
    name: str, *, category_id: str | None = None, color: TagColor = TagColor.CHART_3
) -> Tag:
    """A tag already in the household, for a rule that only reads the set it is in."""
    return Tag(
        id=f"tag-{name.casefold().replace(' ', '-')}",
        household_id=HOUSEHOLD_ID,
        name=name,
        category_id=category_id,
        color=color,
        created_at=CREATED_AT,
    )


def create_tag(
    *,
    name: str = "Horse",
    category_id: str | None = None,
    color: TagColor | str = TagColor.CHART_3,
    held: Sequence[Tag] = (),
    by: Actor | None = None,
    tag_id: str = "tag-1",
) -> Tag:
    """A tag made the way `TAG-S01` and `TAG-S02` make one, for a rule that only reads it."""
    return new_tag(
        id=tag_id,
        household_id=HOUSEHOLD_ID,
        name=name,
        category_id=category_id,
        color=color,
        actor=actor() if by is None else by,
        held=held,
        now=CREATED_AT,
    )


def test_TAG_S01_a_tag_is_stored_with_its_name_colour_scope_and_creation_time() -> None:
    """`TAG-S01`, `TAG-R01`, `TAG-R03`: the facts a made tag carries, global and tied.

    The row read back out of the table is slice 16.3's; what this slice decides is the record
    and the facts a create puts in it.
    """
    made = create_tag(name="horse", color=TagColor.CHART_3)

    assert made.id == "tag-1"
    assert made.household_id == HOUSEHOLD_ID
    assert made.name == "horse"
    assert made.color is TagColor.CHART_3
    assert made.is_global is True
    assert made.category_id is None
    assert made.created_at == CREATED_AT

    tied = create_tag(name="takeout", category_id=DINING, color="chart-6", tag_id="tag-2")
    assert tied.category_id == DINING
    assert tied.is_global is False
    assert tied.color is TagColor.CHART_6


def test_TAG_S02_a_name_taken_without_regard_to_case_is_refused_and_a_shaped_one_is_not() -> None:
    """`TAG-S02`, `TAG-R02`: "horse" is taken by "Horse", and `horse 2`, `horse-2` and `horse_2`
    are names.

    The comparison is over the household's names, so it spans a global tag and a tag of a category:
    the name is what a member reads in a picker (`TAG-R13`), and the set is one set. It is over the
    whole name as well, so a name holding a space is another name — *take out* is not *Takeout* —
    and two spaces in a row are refused with a sentence of their own, so a picker never shows two
    names that read the same. What this level shows of "the count is unchanged" is that the refusal
    comes before a tag is made — the row that is not written is slice 16.3's.
    """
    held = [held_tag("Horse"), held_tag("Takeout", category_id=DINING)]

    for taken in ("horse", "  HORSE  ", "hOrSe"):
        with pytest.raises(DuplicateTagName):
            create_tag(name=taken, held=held)
    # A name a category's tag holds is taken for a global tag too (`TAG-R02`).
    with pytest.raises(DuplicateTagName):
        create_tag(name="takeout", held=held)

    for allowed in ("horse-2", "horse_2", "horse 2"):
        assert create_tag(name=allowed, held=held).name == allowed
    # A space is a character of the name, so this is a new name rather than a taken one.
    assert create_tag(name="take out", held=held).name == "take out"
    assert [tag.name for tag in held] == ["Horse", "Takeout"]

    for doubled in ("horse  2", "take  out", "hors  e"):
        with pytest.raises(InvalidTagNameSpacing):
            create_tag(name=doubled, held=held)

    for misshapen in ("horse!", "horses/hooves", "héllo", "horse\t2", "horse\n2"):
        with pytest.raises(InvalidTagNameCharacters):
            create_tag(name=misshapen, held=held)


def test_TAG_S03_a_name_of_thirty_characters_is_the_most_and_an_empty_one_is_refused() -> None:
    """`TAG-S03`, `TAG-R02`: thirty characters, thirty-one, and nothing at all."""
    assert (NAME_MIN_LENGTH, NAME_MAX_LENGTH) == (1, 30)

    assert create_tag(name="a" * 30).name == "a" * 30
    assert create_tag(name="  Horse  ").name == "Horse"
    # The space around a name is removed before the name is checked or stored, whether or not the
    # name holds one (`TAG-R02`).
    assert create_tag(name="  Take out  ").name == "Take out"

    for refused in ("", "   ", "a" * 31):
        with pytest.raises(InvalidTagName):
            create_tag(name=refused)
    assert check_tag_name("Horse", held_names=[]) == "Horse"


def test_TAG_S04_a_tags_scope_is_settled_when_it_is_made_and_a_rename_never_moves_it() -> None:
    """`TAG-S04`, `TAG-R04`: tied to "Dining", global, and still tied after a rename and a recolour.

    `TAG-R04` settles the scope at creation and gives no act that moves one: renaming and
    recolouring are offered and a change of scope is not, so a tag cannot be silently stripped
    from the transactions that carry it.
    """
    tied = create_tag(name="Takeout", category_id=DINING)
    loose = create_tag(name="Horse", tag_id="tag-2")

    assert tied.category_id == DINING
    assert loose.is_global is True

    again = renamed(tied, name="Takeout_night", held=[tied])
    assert again.name == "Takeout_night"
    assert again.category_id == DINING

    recoloured = recolored(again, color=TagColor.CHART_7)
    assert recoloured.color is TagColor.CHART_7
    assert recoloured.category_id == DINING
    assert recoloured.name == "Takeout_night"

    # A rename holds the household's other names and not its own, so fixing the case of a name is an
    # act a member can make.
    assert renamed(tied, name="takeout", held=[tied]).name == "takeout"
    with pytest.raises(DuplicateTagName):
        renamed(tied, name="Horse", held=[tied, loose])
    # A space is a character of a name, so this is an ordinary rename; two in a row are refused.
    assert renamed(tied, name="Take out", held=[tied]).name == "Take out"
    with pytest.raises(InvalidTagNameSpacing):
        renamed(tied, name="Take  out", held=[tied])
    with pytest.raises(UnknownTagColor):
        recolored(tied, color="pink")


def test_TAG_S05_every_member_reads_the_same_names_colours_and_scopes() -> None:
    """`TAG-S05`, `TAG-R04`, `TAG-R06`: an Owner, a Member and a Viewer read one set.

    Why that is true is what this level decides. A tag holds the six facts `TAG-R01` lists and
    not one of them is a member's: there is no owning member and no visibility as an account
    has (`ACC-R09`), so there is nothing for a read to filter on. The rule is held two ways —
    the record's exact field set, and the fact that the only functions taking a member are the
    three acts that write. Three members reading three responses is slice 16.4's routes.
    """
    assert {field.name for field in fields(Tag)} == {
        "id",
        "household_id",
        "name",
        "category_id",
        "color",
        "created_at",
    }
    # No function that reads takes a member or a role, so no two members can be answered
    # differently.
    takes_a_member = {
        name
        for name, function in vars(rules).items()
        if inspect.isfunction(function) and "actor" in inspect.signature(function).parameters
    }
    assert takes_a_member == {"require_a_writer", "require_a_creator", "new_tag"}


def test_TAG_S06_the_two_hundred_and_first_tag_is_refused_naming_the_limit() -> None:
    """`TAG-S06`, `TAG-R05`: two hundred tags is the household's limit, and it is named."""
    assert TAG_LIMIT == 200
    full = [held_tag(f"Tag {number}") for number in range(TAG_LIMIT)]

    with pytest.raises(TagLimitReached) as refused:
        create_tag(name="One more", held=full)
    assert str(TAG_LIMIT) in str(refused.value)

    # At a hundred and ninety-nine the same call is made, so what is refused is the limit
    # rather than a count in general (`TAG-R05`).
    two_hundredth = create_tag(name="The_two_hundredth", held=full[: TAG_LIMIT - 1])
    assert two_hundredth.name == "The_two_hundredth"
    check_room_for_another(TAG_LIMIT - 1)
    with pytest.raises(TagLimitReached):
        check_room_for_another(TAG_LIMIT)


def test_TAG_S07_a_viewer_changes_no_tag_and_an_active_member_changes_each_one() -> None:
    """`TAG-S07`, `TAG-R07`, `IDN-R12`, `IDN-R50`: the four acts a Viewer is refused, in the role.

    The role is refused before anything else is read, which is what makes "nothing is stored" a
    consequence rather than a coincidence: this call's name is taken and its colour is unknown, and
    neither is read. The Member's own calls are made, and the trail records each one — the
    records are slice 16.4's, where the acts have a store to write them through (`IDN-R51`).
    """
    viewer = actor("member-vic", role=Role.VIEWER)
    member = actor("member-alex", role=Role.MEMBER)
    tied = create_tag(name="Takeout", category_id=DINING)
    held = [tied, held_tag("Horse")]

    with pytest.raises(Forbidden) as refused:
        create_tag(name="takeout", color="pink", held=held, by=viewer)
    assert "Viewer" in str(refused.value)
    assert Role.VIEWER.value not in str(refused.value)

    with pytest.raises(Forbidden):
        require_a_writer(viewer)
    with pytest.raises(Forbidden):
        require_a_creator(actor("member-kim", is_active=False))
    # A Viewer who is not active is refused by role first, which is `IDN-R50`'s order.
    with pytest.raises(Forbidden) as refused:
        require_a_creator(actor("member-kim", role=Role.VIEWER, is_active=False))
    assert "Viewer" in str(refused.value)

    for allowed in (Role.OWNER, Role.MEMBER):
        require_a_writer(actor("member-sam", role=allowed))
        require_a_creator(actor("member-sam", role=allowed))
    assert create_tag(name="Takeout_night", held=held, by=member).name == "Takeout_night"


def test_TAG_S08_the_count_a_delete_is_confirmed_from_counts_transactions() -> None:
    """`TAG-S08`, `TAG-R08`: the read before a delete reports how many transactions carry the tag.

    What this level decides is the shape of that read and what it counts: one number, of the
    transactions that carry the tag, so a member is never told a smaller number than the act removes
    (`SPD-R25`). Reading the three rows out of the join table, and the delete that removes the
    tag from them in one transaction while they keep their other tags, are slices 16.3 and 16.4.
    """
    assert {field.name for field in fields(TagUsage)} == {"transactions"}
    assert TagUsage(transactions=3).transactions == 3
    assert TagUsage(transactions=0).transactions == 0


def test_TAG_S09_a_delete_of_a_tag_that_is_not_there_is_refused() -> None:
    """`TAG-S09`, `TAG-R08`: a delete whose tag names nobody is refused, and nothing changes.

    The refusal is this module's, because it is the rule that a delete names a tag the household
    holds; the store that answers "no row" with it, and the trail it leaves untouched, are slices
    16.3 and 16.4.
    """
    refused = UnknownTag()

    assert isinstance(refused, NotFound)
    assert refused.code == "unknown_tag"
    assert str(refused)[:1].isupper()
    assert str(refused)[-1] == "."
    assert refused.field is None


def test_TAG_R01_a_tag_holds_the_facts_the_spec_names() -> None:
    """`TAG-R01`: the six facts, and the record a create makes of them."""
    made = create_tag(name="  Horse  ", category_id=DINING, color="chart-3")

    assert made.id == "tag-1"
    assert made.household_id == HOUSEHOLD_ID
    assert made.name == "Horse"
    assert made.category_id == DINING
    assert made.color is TagColor.CHART_3
    assert made.created_at == CREATED_AT


def test_TAG_R02_a_tag_name_is_one_to_thirty_characters_of_five_kinds_and_one_space() -> None:
    """`TAG-R02`: the length, the five kinds of character, the one space, the trimming, and the
    case-folding comparison."""
    for allowed in (
        "a",
        "A",
        "0",
        "_",
        "-",
        "horse_2",
        "horse-2",
        "Horse2",
        "a" * 30,
        "Take out",
        "hors e",
        "horse 2",
        "Take out 2",
    ):
        assert check_tag_name(allowed, held_names=[]) == allowed

    for misshapen in (
        "",
        "   ",
        "a" * 31,
        "horse!",
        "horses/hooves",
        "héllo",
        "hørse",
        "horse\t2",
        "horse\n2",
    ):
        with pytest.raises(InvalidTagName):
            check_tag_name(misshapen, held_names=[])
    with pytest.raises(InvalidTagNameCharacters):
        check_tag_name("horse!", held_names=[])
    for doubled in ("horse  2", "take  out", " Take  out "):
        with pytest.raises(InvalidTagNameSpacing):
            check_tag_name(doubled, held_names=[])

    # The refusal of two spaces is a kind of `invalid_tag_name`, so a form that marks the name
    # field marks it for either refusal (`SPD-R27`).
    spacing = InvalidTagNameSpacing()
    assert isinstance(spacing, InvalidTagName)
    assert (spacing.code, spacing.field) == ("invalid_tag_name_spacing", "name")
    assert str(spacing) == "A tag name has one space between two words."
    assert str(InvalidTagNameCharacters()) == (
        "A tag name has letters, digits, spaces, the underscore and the dash."
    )

    for taken in ("Horse", "  horse ", "HORSE"):
        with pytest.raises(DuplicateTagName):
            check_tag_name("horse", held_names=["Takeout", taken])


def test_TAG_R03_a_colour_comes_from_the_chart_palette_and_two_tags_may_share_one() -> None:
    """`TAG-R03` with `CAT-R05`: the palette, and that two tags may share one.

    The eight slots are the project's chart palette, which the categories area draws from as
    well. The two areas declare it apart, because no area reaches into another's layers
    (`PLAN.md` section 3); the values are the palette's own names, so both draw the same eight
    colours.
    """
    assert [colour.value for colour in TagColor] == [f"chart-{number}" for number in range(1, 9)]
    for slot in TagColor:
        assert parse_tag_color(slot.value) is slot
        assert parse_tag_color(slot) is slot
    for unknown in ("pink", "", "chart-9", "CHART-1"):
        with pytest.raises(UnknownTagColor):
            parse_tag_color(unknown)

    # Two tags may share a colour (`TAG-R03`), and the two below do.
    shared = [held_tag("Horse"), held_tag("Streaming")]
    assert {tag.color for tag in shared} == {TagColor.CHART_3}


def test_TAG_R04_a_tag_is_global_or_of_one_category_and_a_made_tag_is_never_edited() -> None:
    """`TAG-R04`: the two scopes, and that a made record cannot be edited in place."""
    assert create_tag(name="Horse").is_global is True
    assert create_tag(name="Takeout", category_id=DINING).is_global is False

    made = create_tag(name="Horse")
    with pytest.raises(FrozenInstanceError):
        made.__setattr__("category_id", DINING)
    with pytest.raises(FrozenInstanceError):
        made.__setattr__("name", "Streaming")


def test_TAG_R05_the_limit_is_the_households_and_is_read_before_the_name() -> None:
    """`TAG-R05`: the limit is the household's state, so it is refused before the request's fields.

    At two hundred tags a complaint about a name is not what a member has to act on first, so the
    refusal names the limit even when the name is taken as well.
    """
    full = [held_tag(f"Tag {number}") for number in range(TAG_LIMIT)]
    assert len({tag.id for tag in full}) == TAG_LIMIT

    with pytest.raises(TagLimitReached):
        create_tag(name="Horse", held=[*full, held_tag("Horse")])
    assert TAG_LIMIT == 200


def test_TAG_R06_a_viewer_is_refused_by_role_and_the_word_is_the_members_own() -> None:
    """`TAG-R06`, `TAG-R07`, `SPD-R10`: the sentence names the role as a member reads it."""
    with pytest.raises(Forbidden) as refused:
        require_a_writer(actor("member-vic", role=Role.VIEWER))
    assert str(refused.value) == "Viewers can't change tags."

    with pytest.raises(Forbidden) as refused:
        require_a_creator(actor("member-kim", role=Role.MEMBER, is_active=False))
    assert str(refused.value) == "A deactivated Member can't create a tag."


def test_TAG_R07_the_four_acts_are_the_ones_a_viewer_is_refused() -> None:
    """`TAG-R07`: create, rename, recolour and delete are one refusal, because they are one rule."""
    writer = actor("member-sam", role=Role.MEMBER)
    require_a_writer(writer)
    require_a_creator(writer)

    for role in (Role.OWNER, Role.MEMBER):
        assert role.can_write is True
    assert Role.VIEWER.can_write is False


def test_TAG_R08_the_two_reads_of_a_set_are_scoped_by_the_household_and_by_nothing_else() -> None:
    """`TAG-R08`, `TAG-R06`: the set read and the count read answer from the household's own rows.

    A tag's id is minted by the caller and its household is the only scope a read is narrowed by, so
    the set a member reads and the count a delete is confirmed from are the same for every member
    (`TAG-R06`) and are never short of what the act removes (`TAG-R08`).
    """
    assert "household_id" in inspect.signature(new_tag).parameters
    assert "held" in inspect.signature(new_tag).parameters
    assert "household_id" not in inspect.signature(TagUsage).parameters


def test_TAG_R19_only_a_tag_tied_to_another_category_stands_in_a_rules_way() -> None:
    """`TAG-R19`: a global tag is nobody's, and a tag of the rule's own category is not another's.

    The rule `CAT-R22`'s third reason is read from, and it is one sentence: a tag tied to the
    category a rule gives is in scope for the rows it would change, and a tag tied to no category at
    all belongs to none of them — so neither of those is the "another category" the reason names.
    """
    assert rules.is_tied_elsewhere(None, category_id=GROCERIES) is False
    assert rules.is_tied_elsewhere(GROCERIES, category_id=GROCERIES) is False
    assert rules.is_tied_elsewhere(DINING, category_id=GROCERIES) is True
