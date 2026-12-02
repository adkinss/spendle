"""The refusals of the categories area, each with a code a client can branch on.

Every one is a `SpendleError` from `shared/domain`, so the API layer translates them in one place
and a rule never becomes an accidental 500 (`SPD-R27`). Slice 4.1 adds the five the set's own rules
raise: a kind that is neither of the two, a colour outside the palette, a name that is not one to 40
characters, a name another category of the household already holds, and the hundred-and-first
category. Slice 4.2 adds the five the acts on a category raise: one for a row that is not there, and
four for the delete's target — none given (`CAT-R09`), the category being deleted, one of the other
kind (`CAT-R07`), and uncategorized while a split part or a rule still names the category. The
slices that follow add theirs where they are written — the rules' conditions are 4.3's.

`CategoryLimitReached` carries no field, deliberately: what is refused is the household's state
rather than the value a member typed, so a form marks the act rather than an input, and the sentence
names the limit (`CAT-R04`). The four the delete meets carry none either, which is what phase 4's
mock decision 11 settled: they are drawn as banners beside the form, not against a field.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from spendle.shared.domain.errors import Conflict, NotFound, ValidationFailed

if TYPE_CHECKING:
    # `CAT-R07`'s refusal names both kinds, and the kinds are the domain's own. The import is for
    # the annotation only: `spendle.categories.domain.categories` imports this module, so a runtime
    # import here would be a cycle.
    from spendle.categories.domain.categories import CategoryKind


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


class CategoryNotFound(NotFound):
    """A category that is not there (`CAT-R08`, `CAT-R09`).

    A category is household configuration every member reads (`CAT-R11`), so no fact has to be kept
    back and the sentence is the same whether the id belongs to another household or to nobody.
    """

    code = "category_not_found"

    def __init__(self) -> None:
        super().__init__("There is no such category.")


class NoDeleteTargetGiven(ValidationFailed):
    """`CAT-R09`: a delete says where its rows go, and this one said nothing.

    Saying nothing is refused rather than guessed, and the sentence names both answers a caller has.
    The refusal belongs to the act rather than to a field, which is what phase 4's mock decision 11
    settled for every refusal the delete meets: it marks the act, not an input.
    """

    code = "no_delete_target_given"

    def __init__(self) -> None:
        super().__init__(
            "Say where the transactions should go: another category of the same kind, or"
            " uncategorized."
        )


class TargetIsTheDeletedCategory(Conflict):
    """`CAT-R08`: a delete whose target is the category being deleted.

    Slice 4.2's own refusal rather than the spec's: `CAT-R08` says the target is *another* category,
    and a delete that names itself is a mistake no later rule can repair. Refusing it here is also
    what keeps it from reaching the database as a key violation, which would be a 500 rather than a
    sentence a member can act on (`SPD-R27`).
    """

    code = "target_is_the_deleted_category"

    def __init__(self, name: str) -> None:
        super().__init__(f"{name} cannot be its own target: choose another category.")


class TargetOfAnotherKind(Conflict):
    """`CAT-R07`, `CAT-R09`: a target of the other kind, naming both kinds.

    Both kinds are in the sentence because that is the whole content of the refusal: the member has
    to see that the two categories are different sorts of thing, not that an id was mistyped.
    """

    code = "target_of_another_kind"

    def __init__(self, category_kind: CategoryKind, target_kind: CategoryKind) -> None:
        self.category_kind = category_kind
        self.target_kind = target_kind
        super().__init__(
            f"An {category_kind.value} category cannot move its rows to an {target_kind.value} one:"
            " choose a category of the same kind, or uncategorized."
        )


class UncategorizedTargetNotAllowed(Conflict):
    """`CAT-R09` read with `ACC-R31` and `CAT-R12`: a split part or a rule still names the category.

    Uncategorized is a target `CAT-R08` allows, but a split part (`ACC-R31`, `ACC-R33`) and a rule
    (`CAT-R12`) each have to name a category: neither can be moved to nowhere, so the act is refused
    rather than guessed at. Both counts travel with the refusal, so a screen can say what is in the
    way instead of only that something is.
    """

    code = "uncategorized_target_not_allowed"

    def __init__(self, *, split_parts: int, rules: int) -> None:
        self.split_parts = split_parts
        self.rules = rules
        super().__init__(
            "A split part and a rule have to name a category, so this one cannot be deleted to"
            " uncategorized: choose another category of the same kind, or clear them first."
        )
