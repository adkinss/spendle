"""The parts of a transaction, and the rules that make and change them: `ACC-R31` to `ACC-R34`.

`ACC-R31` makes a split the *parts* of a transaction rather than a row of its own: at least 2, at
most 20, each with a category and an amount that is not zero. `ACC-R32` binds the set to the row it
is of — the parts sum exactly to the whole — and both checks run here, in the order a member reads a
refusal: the count, then each part's own two facts, then the sum.

`ACC-R33` is the one rule of the three that is a change rather than a check: a transaction carries a
category or a split and never both, so setting one clears the other. The split's half of that is
`cleared_of_its_category`, what setting the parts does to the row it splits; the other half, setting
a category that clears the parts, is the edit's, in `spendle.accounts.application.transactions`,
because that is where the act that sets a category is.

`ACC-R34` is not a check at all: the origin of a row decides what an *edit* may change (`ACC-R21`)
and nothing about its splits, so nothing here reads it.

`the_refusal_for` is not a rule either. The migration's deferred constraint trigger is the schema's
own half of `ACC-R31` to `ACC-R33`, and a write it refuses has to arrive as the code a client
branches on rather than as a 500 (`SPD-R27`): the function reads the refusal back in the domain's
words, and `spendle.accounts.adapters.splits` is where it is used.

Nothing here reads a table or a clock: the caller passes the row, the parts and the ids.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace

from spendle.accounts.domain.errors import (
    SplitPartCountNotAllowed,
    SplitPartNeedsACategory,
    SplitPartsDoNotSum,
    TransactionIsBothCategorisedAndSplit,
    ZeroSplitPartAmount,
)
from spendle.accounts.domain.transactions import Transaction
from spendle.shared.domain.errors import SpendleError
from spendle.shared.domain.money import Money, sum_money

#: `ACC-R31`: a split holds at least two parts and at most twenty.
SPLIT_MIN_PARTS = 2
SPLIT_MAX_PARTS = 20


@dataclass(frozen=True)
class RequestedPart:
    """`ACC-R31`: one part as a request asks for it, either of whose facts may be wrong.

    This is the shape a request's own body takes: a category and an amount, with nothing about the
    row it belongs to, because that is the row the request is addressed to.
    """

    category_id: str | None
    amount: Money


@dataclass(frozen=True)
class SplitPart:
    """`ACC-R31`: one stored part — the transaction it is part of, a category and an amount."""

    id: str
    transaction_id: str
    category_id: str
    amount: Money


def total_of(parts: Collection[SplitPart]) -> Money:
    """`ACC-R32` with `SPD-R01`: the parts added up as integers, so no cent is lost."""
    return sum_money(part.amount for part in parts)


def require_usable_parts(parts: Collection[SplitPart]) -> None:
    """`ACC-R31`: a split is 2 to 20 parts, and no part of it is zero.

    The count is the first thing a member can fix, so it is the first refusal; the amount of a part
    is the second, and the sentence says which part it is, because a form holds up to twenty parts.
    """
    if not SPLIT_MIN_PARTS <= len(parts) <= SPLIT_MAX_PARTS:
        raise SplitPartCountNotAllowed(len(parts))
    for position, part in enumerate(parts, start=1):
        if part.amount.is_zero:
            raise ZeroSplitPartAmount(position)


def require_parts_sum_to_the_whole(
    parts: Collection[SplitPart], *, whole: Transaction, field: str = "splits"
) -> None:
    """`ACC-R32`: the parts are exactly the transaction's amount, and nothing else is a split.

    The refusal names the field it is about, because the same rule is met from two sides: a request
    that carries parts the row does not add up to (`field` is the splits), and an edit that moves
    the row's amount out from under parts that already stand (`field` is the amount).
    """
    total = total_of(parts)
    if total != whole.amount:
        raise SplitPartsDoNotSum(total, whole.amount, field=field)


def new_parts(
    *, ids: Sequence[str], whole: Transaction, requested: Sequence[RequestedPart]
) -> list[SplitPart]:
    """`ACC-R31`, `ACC-R32`: the parts a request asks for, as the rows a split is made of.

    Every part is built and then the set is checked, so a refusal is raised before any of it reaches
    a write — which is what makes `ACC-S29`'s "nothing is stored" true of the sum as well as of the
    count. A category is a fact the parts must carry (`ACC-R31`) and its existence is not asked
    here: the categories belong to the area that owns them, and a part points at one the way a
    transaction's own category does.
    """
    checked = [
        _part(id=part_id, whole=whole, asked=asked, position=position)
        for position, (part_id, asked) in enumerate(zip(ids, requested, strict=True), start=1)
    ]
    require_usable_parts(checked)
    require_parts_sum_to_the_whole(checked, whole=whole)
    return checked


def the_refusal_for(*, whole: Transaction, parts: Collection[SplitPart]) -> SpendleError | None:
    """The migration's own refusal, read back as the rule it broke (`SPD-R27`).

    The deferred constraint trigger answers a write that breaks `ACC-R31`, `R32` or `R33`, and what
    a caller needs is the code rather than the database's message. Each rule is asked in the order
    the trigger asks them — the count, a part of nothing, the sum, and the row's own category beside
    its parts — and `None` is the honest answer when nothing about the parts or the row is wrong.
    """
    if not SPLIT_MIN_PARTS <= len(parts) <= SPLIT_MAX_PARTS:
        return SplitPartCountNotAllowed(len(parts))
    for position, part in enumerate(parts, start=1):
        if part.amount.is_zero:
            return ZeroSplitPartAmount(position)
    total = total_of(parts)
    if total != whole.amount:
        return SplitPartsDoNotSum(total, whole.amount)
    if whole.category_id is not None:
        return TransactionIsBothCategorisedAndSplit()
    return None


def cleared_of_its_category(row: Transaction) -> Transaction:
    """`ACC-R33`: the row a member split, which is counted one way and so keeps no category.

    The other half of the rule — a category set on a split row clearing its parts — cannot be done
    here, because it is a write rather than a value, and it lives with the act that sets a category
    (`spendle.accounts.application.transactions`).

    `CAT-R36` goes with the category it describes: a row that keeps no category has no source
    either, and `0012`'s check refuses the pair — so the fact that once said a member set this row
    is dropped with the value it was about.
    """
    return replace(row, category_id=None, category_source=None)


def _part(*, id: str, whole: Transaction, asked: RequestedPart, position: int) -> SplitPart:
    """One part of a request, checked for the two facts of `ACC-R31` that are its own.

    The position is 1-based, because that is how a form numbers the parts a member is looking at.
    """
    if asked.category_id is None or not asked.category_id.strip():
        raise SplitPartNeedsACategory(position)
    return SplitPart(
        id=id,
        transaction_id=whole.id,
        category_id=asked.category_id,
        amount=asked.amount,
    )
