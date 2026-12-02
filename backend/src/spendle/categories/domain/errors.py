"""The refusals of the categories area, each with a code a client can branch on.

Every one is a `SpendleError` from `shared/domain`, so the API layer translates them in one place
and a rule never becomes an accidental 500 (`SPD-R27`). Slice 4.1 adds the five the set's own rules
raise: a kind that is neither of the two, a colour outside the palette, a name that is not one to 40
characters, a name another category of the household already holds, and the hundred-and-first
category. The slices that follow add theirs where they are written — the delete's target and the
rules' conditions (4.2 and 4.3).

`CategoryLimitReached` carries no field, deliberately: what is refused is the household's state
rather than the value a member typed, so a form marks the act rather than an input, and the sentence
names the limit (`CAT-R04`).
"""

from __future__ import annotations

from spendle.shared.domain.errors import Conflict, ValidationFailed


class UnknownCategoryKind(ValidationFailed):
    """A kind `CAT-R01` does not name, such as `BOTH` (`CAT-S03`)."""

    code = "unknown_category_kind"
    field = "kind"

    def __init__(self, value: str) -> None:
        super().__init__(f"there is no category kind {value!r}")


class UnknownCategoryColor(ValidationFailed):
    """A colour outside the project's chart palette (`CAT-R05`)."""

    code = "unknown_category_color"
    field = "color"

    def __init__(self, value: str) -> None:
        super().__init__(f"there is no palette colour {value!r}")


class InvalidCategoryName(ValidationFailed):
    """A name that is not one to 40 characters (`CAT-R02`)."""

    code = "invalid_category_name"
    field = "name"

    def __init__(self) -> None:
        super().__init__("A category name needs 1 to 40 characters.")


class DuplicateCategoryName(Conflict):
    """A name the household's categories already hold (`CAT-R02`, `CAT-S02`).

    The comparison spans both kinds (`CAT-R02`): the name is what a member reads in a picker, so an
    income category holds it against an expense one too.
    """

    code = "duplicate_category_name"
    field = "name"

    def __init__(self, name: str) -> None:
        super().__init__(f"You already have a category named {name!r}.")


class CategoryLimitReached(Conflict):
    """`CAT-R04`: a household holds at most 100 categories, and this one is full.

    The sentence names the limit, because a member who has to delete a category before this one can
    exist needs to know which number they have reached.
    """

    code = "category_limit_reached"

    def __init__(self, limit: int) -> None:
        self.limit = limit
        super().__init__(f"A household holds at most {limit} categories.")
