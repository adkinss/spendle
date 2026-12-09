"""The acts on a category — its rename, its recolour and its delete: `CAT-R06` to `R09`.

`CAT-R02` and `CAT-R05` say what a rename and a recolour may become, and `CAT-R07` to `CAT-R09` say
what a delete needs: a target of another category of the same kind, or uncategorized, with
everything that names the category moved before the row goes. Every rule here is decided from values
the caller passes in — the household's categories as they stand, and the counts of what names one —
so a refusal is reachable without a database and the store's only job is to have counted honestly.

The order the delete's refusals are checked in is the order a member meets them: nothing said at all
(`CAT-R09`, refused by `parse_target` before anything is read), then the category itself, then the
other kind (`CAT-R07`), and then — for uncategorized — the two kinds of row that have to keep a
category (`ACC-R31`, `CAT-R12`). An earlier answer is always the more basic mistake, so a member who
would meet two of them meets the one about what they actually asked for first.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from spendle.categories.domain.categories import (
    Category,
    CategoryColor,
    check_category_name,
    parse_category_color,
)
from spendle.categories.domain.errors import (
    NoDeleteTargetGiven,
    TargetIsTheDeletedCategory,
    TargetOfAnotherKind,
    UncategorizedTargetNotAllowed,
)

#: `CAT-R08`: the word a delete uses for "nowhere at all" — a row that carries no category.
UNCATEGORIZED = "uncategorized"


@dataclass(frozen=True)
class CategoryUsage:
    """`CAT-R08`: what names a category — the transactions, split parts, rules and bills it moves.

    Four kinds of row name a category and they live in three areas: the transactions and the split
    parts are the accounts area's (`ACC-R18`, `ACC-R31`), the rules are this area's (`CAT-R12`) and
    the bills are the bills area's (`BIL-R10`). One rule says what a delete does with each of them,
    so the four counts travel together and the moves are one transaction (`SPD-R26`).
    """

    transactions: int
    split_parts: int
    rules: int
    bills: int


def parse_target(said: str | None) -> str | None:
    """`CAT-R09`: the target a delete named, as a category id or `None` for uncategorized.

    Saying nothing is refused rather than guessed, and a blank string is saying nothing: a category
    id is a non-blank id, so an empty target has no third reading to invent.
    """
    if said is None or not said.strip():
        raise NoDeleteTargetGiven()
    trimmed = said.strip()
    return None if trimmed == UNCATEGORIZED else trimmed


def renamed(category: Category, *, name: str, held: Sequence[Category]) -> Category:
    """`CAT-R02`, `CAT-R06`: the same category under a new name, or the refusal a taken name gets.

    The comparison is against the household's other categories: a category never holds its own name
    against itself, so fixing the case of a name — `"groceries"` becoming `"Groceries"` — is an act
    a member can make. Nothing else about the category changes, and its kind in particular cannot
    (`CAT-R07`).
    """
    others = [other for other in held if other.id != category.id]
    return replace(
        category, name=check_category_name(name, held_names=[one.name for one in others])
    )


def recolored(category: Category, *, color: CategoryColor | str) -> Category:
    """`CAT-R05`, `CAT-R06`: the same category in another colour from the palette."""
    return replace(category, color=parse_category_color(color))


def checked_target(
    deleted: Category, *, target: Category | None, usage: CategoryUsage
) -> Category | None:
    """`CAT-R07` to `CAT-R09`: where a deleted category's rows go, or the refusal that stops it.

    `target` is the category the rows move to, or `None` for uncategorized. Each refusal is complete
    on its own, and a caller that passes a target of the right kind and a category no split part and
    no rule names gets that target back unchanged.
    """
    if target is None:
        if usage.split_parts or usage.rules:
            # `CAT-R08` allows uncategorized, but these two have to name a category: a split part
            # (`ACC-R31`, `ACC-R33`) and a rule (`CAT-R12`) cannot be moved to nowhere. A
            # transaction (`ACC-R18`) and a bill (`BIL-R10`) can, because each may carry no
            # category, which is why neither is counted here.
            raise UncategorizedTargetNotAllowed(split_parts=usage.split_parts, rules=usage.rules)
        return None
    if target.id == deleted.id:
        raise TargetIsTheDeletedCategory(deleted.name)
    if target.kind is not deleted.kind:
        raise TargetOfAnotherKind(deleted.kind, target.kind)
    return target
