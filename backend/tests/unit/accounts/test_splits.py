"""The rules that make a split and change one: `ACC-R31` to `ACC-R34`.

A split is not a row of its own either: `ACC-R31` makes it the *parts* of a transaction, so
everything here is about a set of rows rather than about one. `new_parts` holds the three facts a
part has to have — a category, an amount that is not zero, and a count of 2 to 20 parts — and then
the one fact the set has to have: the parts are the whole (`ACC-R32`). Both are checked in the order
a member reads a refusal: the count is answered before the parts are, and a part before the sum is.

`ACC-R33` is the one rule of the three that is a *change* rather than a test: a transaction with a
category set directly carries no splits and one that carries splits has no category, so
`cleared_of_its_category` is what setting a split does to the row it splits. The other direction —
setting a category clearing the splits — is the edit's half and lives in
`spendle.accounts.application.transactions`, where the act that sets a category is.

`ACC-R34` is not a check at all: splits are changeable on a row of any origin, so nothing here reads
the origin, and a test holds that it stays that way. `the_refusal_for` is not a rule either: it is
the schema's own refusal read back in the domain's words, which is how a write the migration's
constraint trigger answered becomes a code rather than a 500 (`SPD-R27`).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date

import pytest

from spendle.accounts.domain.errors import (
    SplitPartCountNotAllowed,
    SplitPartNeedsACategory,
    SplitPartsDoNotSum,
    TransactionIsBothCategorisedAndSplit,
    ZeroSplitPartAmount,
)
from spendle.accounts.domain.splits import (
    SPLIT_MAX_PARTS,
    SPLIT_MIN_PARTS,
    RequestedPart,
    SplitPart,
    cleared_of_its_category,
    new_parts,
    require_parts_sum_to_the_whole,
    the_refusal_for,
)
from spendle.accounts.domain.transactions import Origin, Transaction
from spendle.shared.domain.money import Money
from tests.support.accounts import transaction

FOOD = "category-food"
TRAVEL = "category-travel"
#: `ACC-S29`'s whole, and the day the row it is split from posted on.
WHOLE_MINOR = -10_000
POSTED_ON = date(2026, 11, 20)


def the_whole(
    *,
    amount_minor: int = WHOLE_MINOR,
    category_id: str | None = None,
    origin: Origin = Origin.MANUAL,
) -> Transaction:
    """The transaction a split is of: `ACC-S29`'s row unless a test says otherwise."""
    return transaction(
        id="transaction-whole",
        amount=Money.from_minor(amount_minor),
        description="Weekly shop",
        posted_date=POSTED_ON,
        origin=origin,
        category_id=category_id,
    )


def a_part(*, amount_minor: int, category_id: str | None = FOOD) -> RequestedPart:
    """One part as a request asks for it: a category and an amount, either of which may be wrong."""
    return RequestedPart(category_id=category_id, amount=Money.from_minor(amount_minor))


def parts_of(amounts: Sequence[int]) -> list[RequestedPart]:
    """One part per amount, each of them valid in itself."""
    return [a_part(amount_minor=amount) for amount in amounts]


def built(amounts: Sequence[int], *, whole: Transaction | None = None) -> list[SplitPart]:
    """`new_parts` over these amounts, so a test reads the parts a request would store."""
    rows = parts_of(amounts)
    return new_parts(
        ids=[f"part-{position}" for position in range(len(rows))],
        whole=whole if whole is not None else the_whole(),
        requested=rows,
    )


def stored(amounts: Sequence[int], *, category_id: str = FOOD) -> list[SplitPart]:
    """Parts as the database holds them, built without the rules a request's parts are checked by.

    The translation test below needs states the rules refuse — twenty-one parts, a part of nothing —
    because those are exactly the states the schema's own trigger answers.
    """
    return [
        SplitPart(
            id=f"part-{position}",
            transaction_id="transaction-whole",
            category_id=category_id,
            amount=Money.from_minor(amount),
        )
        for position, amount in enumerate(amounts, start=1)
    ]


def test_ACC_R31_two_parts_each_with_a_category_are_a_split() -> None:
    """`ACC-R31`, `ACC-S29`: the parts are rows of the whole, each with its own amount."""
    whole = the_whole()
    two = new_parts(
        ids=["part-1", "part-2"],
        whole=whole,
        requested=[a_part(amount_minor=-6000), a_part(amount_minor=-4000, category_id=TRAVEL)],
    )

    assert [part.id for part in two] == ["part-1", "part-2"]
    assert [part.amount.minor_units for part in two] == [-6000, -4000]
    assert [part.category_id for part in two] == [FOOD, TRAVEL]
    assert {part.transaction_id for part in two} == {whole.id}
    assert SPLIT_MIN_PARTS == 2
    assert SPLIT_MAX_PARTS == 20


def test_ACC_R31_one_part_and_twenty_one_are_refused_naming_the_limit() -> None:
    """`ACC-R31`, `ACC-S31`: the count is checked, and the sentence names the 20-part limit."""
    with pytest.raises(SplitPartCountNotAllowed) as too_few:
        built([-10_000])
    with pytest.raises(SplitPartCountNotAllowed) as too_many:
        built([-500] * 21)

    for refused in (too_few.value, too_many.value):
        assert refused.code == "split_part_count_not_allowed"
    assert "2" in too_few.value.message
    assert "20" in too_many.value.message, "the 20-part limit is what a member is told about"
    assert "21" in too_many.value.message

    # Twenty parts that sum to the whole are a split, so the limit is a limit and not a fence.
    assert len(built([-500] * 20)) == SPLIT_MAX_PARTS


def test_ACC_R31_a_part_without_a_category_or_with_no_amount_is_refused() -> None:
    """`ACC-R31`: every part has a category and an amount that is not zero."""
    without_a_category = parts_of([-6000, -4000])
    without_a_category[1] = a_part(amount_minor=-4000, category_id=None)
    blank_category = parts_of([-6000, -4000])
    blank_category[1] = a_part(amount_minor=-4000, category_id="   ")

    with pytest.raises(SplitPartNeedsACategory) as no_category:
        new_parts(ids=["part-1", "part-2"], whole=the_whole(), requested=without_a_category)
    with pytest.raises(SplitPartNeedsACategory) as blank:
        new_parts(ids=["part-1", "part-2"], whole=the_whole(), requested=blank_category)
    with pytest.raises(ZeroSplitPartAmount) as no_amount:
        new_parts(
            ids=["part-1", "part-2"],
            whole=the_whole(),
            requested=[a_part(amount_minor=-10_000), a_part(amount_minor=0)],
        )

    assert no_category.value.code == "split_part_needs_a_category"
    assert blank.value.code == "split_part_needs_a_category"
    assert no_amount.value.code == "zero_split_part_amount"
    # The refusals a form marks are about the parts rather than about one of the row's own fields.
    assert {no_category.value.field, blank.value.field, no_amount.value.field} == {"parts"}
    # The sentence says which part, because a form holds up to twenty of them.
    assert "2" in no_category.value.message
    assert "2" in no_amount.value.message


def test_ACC_R32_the_parts_must_sum_to_the_whole() -> None:
    """`ACC-R32`, `ACC-S29`: -60.00 and -40.00 are the -100.00 they are parts of."""
    assert [part.amount.minor_units for part in built([-6000, -4000])] == [-6000, -4000]

    with pytest.raises(SplitPartsDoNotSum) as refused:
        built([-6000, -3999])

    assert refused.value.code == "split_parts_do_not_sum"
    assert refused.value.field == "splits"
    assert "-$99.99" in refused.value.message, "the sentence names what the parts add up to"
    assert "-$100.00" in refused.value.message, "and what the transaction is"


def test_ACC_R32_an_amount_the_parts_do_not_add_up_to_is_refused_as_the_amount() -> None:
    """`ACC-R32`: changing the amount alone would leave the parts disagreeing, so it is refused.

    This is the half an edit meets: the parts are already stored and the request changes the whole.
    The refusal is the same rule, and its `field` is the whole's amount rather than the parts.
    """
    parts = built([-6000, -4000])

    with pytest.raises(SplitPartsDoNotSum) as refused:
        require_parts_sum_to_the_whole(parts, whole=the_whole(amount_minor=-11_000), field="amount")

    assert refused.value.code == "split_parts_do_not_sum"
    assert refused.value.field == "amount"
    # The parts add up to what they always did, and the new amount is the odd one out.
    assert "-$100.00" in refused.value.message
    assert "-$110.00" in refused.value.message


def test_ACC_R33_setting_splits_clears_the_category_on_the_whole() -> None:
    """`ACC-R33`: a transaction is counted one way, so the row a member splits keeps no category."""
    categorised = the_whole(category_id=FOOD)

    cleared = cleared_of_its_category(categorised)

    assert cleared.category_id is None
    assert cleared != categorised
    assert replace(cleared, category_id=FOOD) == categorised, "nothing else about the row changed"


def test_ACC_R34_a_row_of_any_origin_can_be_split() -> None:
    """`ACC-R34`: the origin decides what an *edit* may change and nothing about its splits."""
    for origin in (Origin.MANUAL, Origin.IMPORT, Origin.SYNC):
        whole = the_whole(origin=origin)
        two = built([-6000, -4000], whole=whole)

        assert len(two) == 2
        assert cleared_of_its_category(whole).origin is origin


def refusal_code(*, whole: Transaction, parts: Sequence[SplitPart]) -> str:
    """The code the schema's refusal reads back as, for the test below that asserts codes."""
    refused = the_refusal_for(whole=whole, parts=parts)
    assert refused is not None, "a state the schema refused read back as no refusal at all"
    return refused.code


def test_the_schema_s_own_refusal_reads_back_as_the_rule_it_broke() -> None:
    """The translation `SqlSplits` makes, which is what keeps a backstop refusal a refusal.

    The deferred constraint trigger of the migration answers a write that breaks `ACC-R31`, `R32` or
    `R33`, and that answer has to arrive as the code a client branches on rather than as a 500
    (`SPD-R27`). These are the states the schema can refuse, read back in the domain's words.
    """
    whole = the_whole()
    stored_parts = built([-6000, -4000])
    a_zero_part = replace(stored_parts[1], amount=Money.from_minor(0))
    categorised = the_whole(category_id=FOOD)

    assert refusal_code(whole=categorised, parts=stored_parts) == (
        "transaction_categorised_and_split"
    )
    assert refusal_code(whole=whole, parts=[]) == "split_part_count_not_allowed"
    assert refusal_code(whole=whole, parts=stored([-500] * 21)) == "split_part_count_not_allowed"
    assert refusal_code(whole=whole, parts=stored([-6000, -3999])) == "split_parts_do_not_sum"
    assert refusal_code(whole=whole, parts=[stored_parts[0], a_zero_part]) == (
        "zero_split_part_amount"
    )
    # A state nothing is wrong with is not a refusal: the write it describes is the split itself.
    assert the_refusal_for(whole=whole, parts=stored_parts) is None
    assert TransactionIsBothCategorisedAndSplit().code == "transaction_categorised_and_split"
