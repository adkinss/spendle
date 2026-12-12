"""The refusals of the tags area, each with a code a client can branch on.

Every one is a `SpendleError` from `shared/domain`, so the API layer translates them in one
place and a rule never becomes an accidental 500 (`SPD-R27`). Slice 16.2 adds the six the set's
own rules raise: a colour outside the palette, a name that is not one to 30 characters, a name
holding a character `TAG-R02` does not name, a name another tag of the household already holds,
the two-hundred-and-first tag, and a delete whose tag the household does not hold. Slice 16.4 adds
the seventh, for a create whose scope names no category of the household; slice 16.5 adds the
eighth and ninth, for the two rules about a tag *on a transaction* — one tied to another category,
and the twenty-first tag a transaction may carry; and D59 of 2026-12-12 adds the tenth, for a name
holding two spaces in a row, which `TAG-R02` refuses now that one space between two words is a
character a name may hold. The slices that follow add theirs where they are written.

`InvalidTagNameCharacters` and `InvalidTagNameSpacing` are kinds of `InvalidTagName`, and that is
deliberate: `TAG-R02` states the length, the five kinds of character and the one space as one rule
about one field, so a caller that does not care which of the three it met catches the wider class
and a screen that says one sentence about a name still has the narrower one to point at. All three
carry `name`.

`TagLimitReached` carries no field, deliberately: what is refused is the household's state
rather than the value a member typed, so a form marks the act rather than an input, and the
sentence names the limit (`TAG-R05`). `UnknownTag` carries none either, because it is about the
row asked for rather than about a field a member filled in.
"""

from __future__ import annotations

from spendle.shared.domain.errors import Conflict, NotFound, ValidationFailed


class UnknownTagColor(ValidationFailed):
    """A colour outside the project's chart palette (`TAG-R03`)."""

    code = "unknown_tag_color"
    field = "color"

    def __init__(self) -> None:
        super().__init__("The colour must be one of the eight in the palette.")


class InvalidTagName(ValidationFailed):
    """A name that is not one to 30 characters (`TAG-R02`).

    The sentence is the default so that `InvalidTagNameCharacters` can replace it with its own
    and still be a kind of this one: a name is refused for its length or for a character it
    holds, and both are about the same field.
    """

    code = "invalid_tag_name"
    field = "name"

    def __init__(self, message: str = "A tag name needs 1 to 30 characters.") -> None:
        super().__init__(message)


class InvalidTagNameCharacters(InvalidTagName):
    """A name holding a character `TAG-R02` does not name, such as a `!`, a tab or an accent.

    A space is not one of them since 2026-12-12, so a name holding one is read by the rule below
    instead; a tab and a newline still are, because they are whitespace that is not the one space
    the rule allows.
    """

    code = "invalid_tag_name_characters"

    def __init__(self) -> None:
        super().__init__("A tag name has letters, digits, spaces, the underscore and the dash.")


class InvalidTagNameSpacing(InvalidTagName):
    """A name holding two spaces in a row, which `TAG-R02` refuses.

    One space between two words is what a name may hold, so a run of them is a refusal of its own
    rather than a name that reads as another: *take  out* and *take out* cannot both be stored,
    because a picker would draw the two alike (`TAG-R13`). A tab or a newline is not this, and is
    not a space the rule allows at all — `InvalidTagNameCharacters` is what names it.
    """

    code = "invalid_tag_name_spacing"

    def __init__(self) -> None:
        super().__init__("A tag name has one space between two words.")


class DuplicateTagName(Conflict):
    """A name the household's tags already hold (`TAG-R02`, `TAG-S02`).

    The comparison spans a global tag and a tag of a category (`TAG-R02`): the name is what a
    member reads in a picker (`TAG-R13`), and the household's set is one set.
    """

    code = "duplicate_tag_name"
    field = "name"

    def __init__(self, name: str) -> None:
        super().__init__(f"A tag named {name} is already here.")


class TagLimitReached(Conflict):
    """`TAG-R05`: a household holds at most 200 tags, and this one is full.

    The sentence names the limit, because a member who has to delete a tag before this one can
    exist needs to know which number they have reached.
    """

    code = "tag_limit_reached"

    def __init__(self, limit: int) -> None:
        self.limit = limit
        super().__init__(f"A household holds at most {limit} tags.")


class UnknownTag(NotFound):
    """`TAG-R08`: no tag of this household holds the id a delete named.

    Nothing has changed when a member meets it, which is what `TAG-S09` asks of a delete whose
    tag names nobody.
    """

    code = "unknown_tag"

    def __init__(self) -> None:
        super().__init__("That tag is not here.")


class TagNotInScope(ValidationFailed):
    """`TAG-R11`: a tag tied to a category this transaction is not counted in.

    Slice 16.5 adds it, and it is the scope rule's own refusal rather than the table's: a tag is in
    scope for a transaction when it is global or when its category is the transaction's own, so a
    tag of another category is refused with a sentence a member reads rather than by a key
    (`SPD-R27`).
    """

    code = "tag_not_in_scope"
    field = "tag_id"

    def __init__(self, name: str) -> None:
        super().__init__(f"The tag {name} belongs to another category.")


class TooManyTagsOnATransaction(Conflict):
    """`TAG-R09`: a transaction carries at most 20 tags, and this one is full.

    The sentence names the limit, because a member who has to take a tag off before this one can go
    on needs to know which number they have reached — the shape `TAG-R05`'s own refusal has.
    """

    code = "too_many_tags_on_a_transaction"
    field = "tag_id"

    def __init__(self, limit: int) -> None:
        self.limit = limit
        super().__init__(f"A transaction carries at most {limit} tags.")


class UnknownTagCategory(ValidationFailed):
    """`TAG-R04`: the scope a create named is not a category of this household.

    Slice 16.4 adds it, and it is a refusal rather than the table's: `tags.category_id` is a key to
    `categories`, so a row naming a category that is not there would be refused as a failed
    statement rather than as a sentence a member reads (`SPD-R27`). The act checks the id against
    the household's own set before it writes anything, which is also what keeps another
    household's category from being named (`SPD-R11`).
    """

    code = "unknown_tag_category"
    field = "category_id"

    def __init__(self) -> None:
        super().__init__("That category is not here.")
