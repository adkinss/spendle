"""A tag, the rules that make one, and the reads a set and a transaction are answered by:
`TAG-R01` to `TAG-R20`.

A tag belongs to a household and to nobody inside it: `TAG-R06` says every member reads the same
names, colours and scopes, so the record carries no owner and no visibility, unlike an account
(`ACC-R09`). Every rule here takes the household's tags as they stand and the acting member, so
a refusal is decided without a database.

**Three rules of this module are about a tag *on a transaction*.** `in_scope_for` is `TAG-R11`'s and
`TAG-R15`'s: a global tag goes on any transaction and a tied one only on a transaction of its own
category. `check_room_for_another_tag` is `TAG-R09`'s twenty. `is_tied_elsewhere` is `TAG-R19`'s,
the rule a rule's application is skipped by. The accounts area's acts are what call the first two,
through the port that area declares (`spendle.accounts.application.ports.TransactionTags`), and the
categories area's acts are what call the third, through its own
(`spendle.categories.application.ports.TiedTags`), because the row is that area's — and the rules
stay here, with the spec they come from, exactly as
`spendle.categories.domain.rules.matching_rule` decides a category for the accounts area's row.

**`TAG-R18` and `TAG-R20` decide nothing, and that is worth writing down.** A delete moves the tags
tied to a category to the target, and an undo takes off the tags the restored category does not tie
— the first is a move to a value the member chose, and the second is `what_the_category_leaves_out`,
which `TAG-R15` and `TAG-R16` already read. Neither has a sentence this module could hold that a
caller could get wrong, so both are the store's and the port's, and no rule is invented for them.

**A tag is not a category.** A category is the one bucket a transaction is counted in, and every
figure the household reads is built from it (`CAT-R29`). A tag is a word a member puts on a
transaction as well, as many as they like, and no figure is built from one. A tag never changes
what a transaction is worth, where it is counted, or what the forecast says about it
(`specs/013-tags.md`).

**The scope is settled when a tag is made** (`TAG-R04`). A tag is global or it is tied to
exactly one category, and nothing here moves it: `renamed` and `recolored` change a name and a
colour and leave the scope alone. Moving one would silently strip it from every transaction
whose category is not the new one, which is an act no member asked for, so no such act is
offered.

**The palette is declared here and in the categories area.** `TAG-R03` draws a tag's colour from
the project's chart palette, which is `CAT-R05`'s, and the two areas declare it apart because no
area reaches into another's layers (`PLAN.md` section 3). The values are the palette's own
names, so both draw the same eight colours, and `PLAN.md` section 7 records the duplication as
this slice's decision.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.tagging import CarriedTag
from spendle.shared.domain.viewer import Role, Viewer
from spendle.tags.domain.errors import (
    DuplicateTagName,
    InvalidTagName,
    InvalidTagNameCharacters,
    InvalidTagNameSpacing,
    TagLimitReached,
    TooManyTagsOnATransaction,
    UnknownTagColor,
)

#: `TAG-R02`: a tag's name is 1 to 30 characters.
NAME_MIN_LENGTH = 1
NAME_MAX_LENGTH = 30

#: `TAG-R05`: a household holds at most this many tags.
TAG_LIMIT = 200

#: `TAG-R09`: a transaction carries at most this many tags.
TAGS_ON_A_TRANSACTION_LIMIT = 20

#: `TAG-R02`: the whole of what a name may hold — the letters, the digits, the underscore, the
#: dash and the space.
NAME_CHARACTERS = re.compile(r"[A-Za-z0-9_ -]+\Z")

#: `TAG-R02`: two spaces in a row, which a name may not hold. One space between two words is what
#: the rule allows, so a run of spaces is refused with a sentence of its own rather than read as
#: another name that a picker would draw alike (`TAG-R13`).
NAME_SPACING = re.compile(r" {2,}")


class TagColor(StrEnum):
    """`TAG-R03` with `CAT-R05`: the project's chart palette, one value per colour a tag may
    carry.

    The values are the palette's own names, so a screen draws a tag with the token of the same
    name: `chart-3` is `--color-chart-3` in `frontend/src/app/tokens.css`, which the phase 0
    mocks spell `--chart-3`. Two tags may share a colour (`TAG-R03`), so a palette smaller than
    the set would not be a problem — but a set of two hundred drawn from one colour is, which is
    why the eight slots are the whole palette rather than a pair.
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
class Actor:
    """The acting member, as this area needs them: an id, a role, and whether they are active.

    The identity area's `Member` is not this: an area talks to its neighbours through its own
    values (`PLAN.md` section 3), and `TAG-R07` asks for two of a member's facts, not for the
    member.
    """

    member_id: str
    role: Role
    is_active: bool = True

    @classmethod
    def of(cls, viewer: Viewer) -> Actor:
        """The actor behind a request.

        A viewer is resolved from a session, and `IDN-R44` ends a deactivated member's sessions,
        so a viewer is an active member: no request carries one for a deactivated member.
        """
        return cls(member_id=viewer.member_id, role=viewer.role, is_active=True)


@dataclass(frozen=True)
class Tag:
    """`TAG-R01`: a tag, with exactly the facts the requirement lists.

    No fact here belongs to a member, which is `TAG-R06` written down: the set is the
    household's, and every member reads the same one. `category_id` is the one category the tag
    is tied to, or `None` for a global tag (`TAG-R04`); it is settled when the tag is made and
    no act here moves it.
    """

    id: str
    household_id: str
    name: str
    category_id: str | None
    color: TagColor
    created_at: datetime

    @property
    def is_global(self) -> bool:
        """`TAG-R04`: a global tag is tied to no category, so it goes on any transaction."""
        return self.category_id is None


@dataclass(frozen=True)
class TagUsage:
    """`TAG-R08`: what carries a tag — the transactions the join table names.

    One count rather than the four a category needs, because a tag is named by one kind of row:
    the transactions that carry it are the whole of what a delete moves, so the read a member
    confirms from is one number and is never short of what the act removes (`SPD-R25`).
    """

    transactions: int


def require_a_writer(actor: Actor) -> None:
    """`TAG-R07`, `IDN-R12`: a Viewer reads the set and changes none of it.

    One refusal for the four acts — create, rename, recolor and delete — because it is one rule:
    a Viewer changes no tag. Whether the member is active is not read here: `IDN-R44` ends a
    deactivated member's sessions, so no request carries one, and `require_a_creator` reads it
    for the act that makes a row, exactly as `CAT-R06`'s own creator check does.
    """
    if not actor.role.can_write:
        raise Forbidden("Viewers can't change tags.", actor.role)


def require_a_creator(actor: Actor) -> None:
    """`TAG-R07`: an active member makes a tag, and a Viewer makes none.

    The role is refused before the status (`IDN-R50`), and both come before the limit and the
    name are read. That order is what makes `TAG-S07`'s "nothing is stored" true rather than
    lucky: what a caller without the role sent is never read at all.
    """
    require_a_writer(actor)
    if not actor.is_active:
        raise Forbidden(f"A deactivated {actor.role.word} can't create a tag.", actor.role)


def parse_tag_color(value: TagColor | str) -> TagColor:
    """`TAG-R03`: a colour from the chart palette, or a refusal naming the one that was not.

    Parsed here rather than by the request body's own type, so a colour outside the palette is
    the same kind of refusal as a name that is not one: a code a client branches on and a
    sentence a member reads, instead of a difference in how the framework reads the body
    (`SPD-R27`).
    """
    if isinstance(value, TagColor):
        return value
    try:
        return TagColor(value)
    except ValueError as exc:
        raise UnknownTagColor from exc


def parse_scope(category_id: str | None) -> str | None:
    """`TAG-R04`: the one category a tag is tied to, or `None` for a global tag.

    A blank string is no category rather than a category named nothing: the form draws
    *Everywhere* as an empty choice (`TAG-R13`), and a category id is a non-blank id, so there
    is no third reading to invent. Which household that id belongs to is not read here — the
    store that holds the tag is what knows the household's categories (`TAG-R04`), and this
    module holds no database.
    """
    if category_id is None:
        return None
    return category_id.strip() or None


def check_tag_name(name: str, *, held_names: Sequence[str]) -> str:
    """`TAG-R02`: one to 30 characters, five kinds of character, one space between two words, and
    unique without regard to case.

    The comparison ignores case and surrounding space, and it spans the whole set: the name is
    what a member reads in a picker (`TAG-R13`), so a global tag holds a name against a
    category's tag. Only names are passed in, so the rule is the same one whether a tag is being
    created or renamed.

    The three refusals are read in one order, and each has its own sentence: the length, then a
    character outside the five kinds, then two spaces in a row. The length comes first because an
    empty name is a length and not a letter — a member who sent nothing is told what a name needs
    rather than which character is missing — and the characters come before the spacing because a
    single space is one of the five kinds, so it is a character *outside* them that a member has to
    be told about first. The space around a name is removed before any of that is read, so `Take
    out` is stored as it was written and ` Take out ` is the same name.
    """
    trimmed = name.strip()
    if not NAME_MIN_LENGTH <= len(trimmed) <= NAME_MAX_LENGTH:
        raise InvalidTagName()
    if not NAME_CHARACTERS.match(trimmed):
        raise InvalidTagNameCharacters()
    if NAME_SPACING.search(trimmed):
        raise InvalidTagNameSpacing()
    if trimmed.casefold() in {held.strip().casefold() for held in held_names}:
        raise DuplicateTagName(trimmed)
    return trimmed


def check_room_for_another(held_count: int) -> None:
    """`TAG-R05`: a household holds at most two hundred tags, and the refusal names the limit.

    The count is passed in rather than derived, so the rule is one sentence in one place and a
    caller that has already counted the set does not count it twice.
    """
    if held_count >= TAG_LIMIT:
        raise TagLimitReached(TAG_LIMIT)


def new_tag(
    *,
    id: str,
    household_id: str,
    name: str,
    category_id: str | None,
    color: TagColor | str,
    actor: Actor,
    now: datetime,
    held: Sequence[Tag] = (),
) -> Tag:
    """Make a tag: `TAG-R01` to `TAG-R05`, checked in an order a refusal can be read from.

    The role is checked first (`TAG-R07`), then the limit (`TAG-R05`), then the name (`TAG-R02`)
    and the colour (`TAG-R03`). The limit comes before the request's own fields, because it is
    the household's state rather than the member's mistake: at two hundred tags, a complaint
    about a name is not what the member has to act on first.

    The scope is settled here and nothing in this area moves one afterwards (`TAG-R04`), and the
    colour has no default: `TAG-R03` says it comes from the palette, so the form or the caller
    names the slot rather than this module inventing one.
    """
    require_a_creator(actor)
    check_room_for_another(len(held))
    return Tag(
        id=id,
        household_id=household_id,
        name=check_tag_name(name, held_names=[tag.name for tag in held]),
        category_id=parse_scope(category_id),
        color=parse_tag_color(color),
        created_at=now,
    )


def renamed(tag: Tag, *, name: str, held: Sequence[Tag]) -> Tag:
    """`TAG-R02`, `TAG-R04`, `TAG-R07`: the same tag under a new name, its scope untouched.

    The comparison is against the household's other tags: a tag never holds its own name against
    itself, so fixing the case of a name — `"takeout"` becoming `"Takeout"` — is an act a member
    can make. Nothing else about the tag changes, and its scope in particular cannot
    (`TAG-R04`).
    """
    others = [other for other in held if other.id != tag.id]
    return replace(tag, name=check_tag_name(name, held_names=[one.name for one in others]))


def recolored(tag: Tag, *, color: TagColor | str) -> Tag:
    """`TAG-R03`, `TAG-R04`, `TAG-R07`: the same tag in another colour from the palette."""
    return replace(tag, color=parse_tag_color(color))


def in_scope_for(scope: str | None, *, category_id: str | None) -> bool:
    """`TAG-R11`, `TAG-R15`: whether a tag of this scope belongs on a transaction of this category.

    A global tag (`scope` is nothing) is in scope for every transaction; a tied tag is in scope only
    for the one category it names. That is the whole of the rule, and it is one sentence because
    `TAG-R04` settles a tag's scope when the tag is made: nothing moves one afterwards, so a row's
    tags are in scope for the category it carries unless the *category* is what changed — which is
    `TAG-R15`'s act and the two that clear a category (`TAG-R16`).
    """
    return scope is None or scope == category_id


def is_tied_elsewhere(scope: str | None, *, category_id: str) -> bool:
    """`TAG-R19`: whether a tag of this scope is tied to a category other than this one.

    The rule `CAT-R22`'s third reason turns on, and it is one sentence for the reason `in_scope_for`
    is: a global tag is tied to no category at all, so it is nobody's and never stands in the way of
    a rule — only a tag tied to a *different* category does.
    """
    return scope is not None and scope != category_id


def what_the_category_leaves_out(carried: Sequence[Tag], *, category_id: str | None) -> list[Tag]:
    """`TAG-R15`, `TAG-R16`: the tags a transaction keeps not carrying once this is its category.

    Read by the confirmation a member answers (`TAG-S19`) and by the act that removes them, so the
    tags a member is shown and the tags that go are one list from one rule.
    """
    return [one for one in carried if not in_scope_for(one.category_id, category_id=category_id)]


def check_room_for_another_tag(carried_count: int) -> None:
    """`TAG-R09`: a transaction carries at most twenty tags, and the refusal names the limit.

    The count is passed in rather than derived, for the reason `TAG-R05`'s own check gives: the rule
    is one sentence in one place, and a caller that has already read the tags does not read them
    twice.
    """
    if carried_count >= TAGS_ON_A_TRANSACTION_LIMIT:
        raise TooManyTagsOnATransaction(TAGS_ON_A_TRANSACTION_LIMIT)


def as_carried(tag: Tag) -> CarriedTag:
    """`TAG-R04`, `TAG-R09`: one tag as a transaction's screen is told about it.

    The three facts `spendle.shared.domain.tagging` names, and no fourth: the scope is this area's
    rule and stays behind the port the accounts area declares.
    """
    return CarriedTag(id=tag.id, name=tag.name, color=tag.color.value)
