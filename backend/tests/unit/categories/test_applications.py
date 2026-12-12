"""What an application of a rule to existing rows would change: `CAT-R20` to `CAT-R23`.

An application is a decision about rows, so `plan_application` takes the household's rules, the rule
being applied and the rows as the accounts area handed them over, and answers with the changes and
the reasons the rest were left alone. Nothing here has a database: `CAT-S16` to `S20` are decided
here in so far as they are decisions, and
`tests/integration/categories/test_apply_to_existing.py` holds the other half — that the act writes
what the plan said, that the second request is what changes the rows, and that the undo puts every
one of them back.

Three readings are this module's and are in slice 4.4's note:

- **Only the rows this rule is the winner for are planned** (`CAT-R15`): a row a higher-priority
  rule matches is what that rule already decided (`CAT-S12`), so applying a later rule to it would
  leave the stored answer disagreeing with the engine's. A paused rule wins nothing (`CAT-R15`), so
  applying one plans no changes rather than being refused — the spec gives a paused rule no refusal.
- **A row already carrying the rule's category is counted apart from the skips** (`CAT-R22` names
  two reasons to skip, and "it is already what you asked for" is neither of them).
- **The previous category is kept for every change** (`CAT-R21`), which for a row a rule had
  categorized earlier is a category, not an absence.
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import UTC, datetime
from typing import Any

from spendle.categories.domain.applications import (
    ApplicationPlan,
    SkipReason,
    plan_application,
)
from spendle.categories.domain.rules import (
    Rule,
    RuleConditions,
    RuleState,
    RuleTest,
    prefilled_from,
)
from spendle.shared.domain.categorisation import CategorisableRow, CategorySource

HOUSEHOLD_ID = "household-1"
GROCERIES = "category-groceries"
DINING = "category-dining"
CHECKING = "account-checking"
NOW = datetime(2026, 12, 1, 9, 4, tzinfo=UTC)


def a_rule(
    *,
    id: str = "rule-1",
    category_id: str = GROCERIES,
    priority: int = 10,
    state: RuleState | str = RuleState.ACTIVE,
    **conditions: Any,
) -> Rule:
    """A stored rule, as `tests/unit/categories/test_rules.py` writes one."""
    return Rule(
        id=id,
        household_id=HOUSEHOLD_ID,
        category_id=category_id,
        priority=priority,
        state=RuleState(state),
        created_at=NOW,
        **conditions,
    )


def a_row(
    *,
    transaction_id: str = "transaction-1",
    account_id: str = CHECKING,
    description: str = "WHOLE FOODS MKT 104",
    amount_minor: int = -13248,
    payee: str | None = None,
    category_id: str | None = None,
    category_source: CategorySource | None = None,
    split_part_count: int = 0,
) -> CategorisableRow:
    """One transaction as the accounts area hands it to this decision."""
    return CategorisableRow(
        transaction_id=transaction_id,
        account_id=account_id,
        description=description,
        amount_minor=amount_minor,
        payee=payee,
        category_id=category_id,
        category_source=category_source,
        split_part_count=split_part_count,
    )


def a_plan(
    *rows: CategorisableRow,
    applied: Rule | None = None,
    held: list[Rule] | None = None,
    tagged_elsewhere: Collection[str] = (),
) -> ApplicationPlan:
    """The plan for one rule over these rows, with the rule's household as it stands.

    `tagged_elsewhere` is `TAG-R19`'s fact as the caller hands it over: the rows that carry a tag
    tied to a category other than the rule's own, which is what the tags area answered for.
    """
    rule = applied or a_rule(description_test=RuleTest.CONTAINS, description_value="WHOLE FOODS")
    return plan_application(
        the_rule=rule,
        held=held if held is not None else [rule],
        rows=list(rows),
        accounts_looked_at=2,
        carrying_a_tag_of_another_category=tagged_elsewhere,
    )


def test_CAT_R20_a_row_a_higher_priority_rule_wins_is_left_alone() -> None:
    """`CAT-R15` with `CAT-S12`: the first match wins, so a later rule plans nothing for it."""
    first = a_rule(
        id="rule-groceries",
        priority=10,
        description_test=RuleTest.CONTAINS,
        description_value="WHOLE FOODS",
    )
    later = a_rule(
        id="rule-shopping",
        category_id=DINING,
        priority=20,
        description_test=RuleTest.CONTAINS,
        description_value="WHOLE FOODS",
    )

    plan = a_plan(a_row(), applied=later, held=[first, later])

    assert plan.changes == ()
    assert plan.already_carried == ()
    assert plan.skipped == ()


def test_CAT_R20_the_rows_this_rule_matches_are_the_changes_and_no_other_row_is_counted() -> None:
    """`CAT-R20`: the plan is about the rows this rule matches, and about nothing else."""
    matching = a_row(transaction_id="transaction-matching")
    other = a_row(transaction_id="transaction-other", description="SQ *COFFEE")

    plan = a_plan(matching, other)

    assert [change.transaction_id for change in plan.changes] == ["transaction-matching"]
    assert plan.changed == 1


def test_CAT_R22_a_category_a_member_set_is_skipped_and_counted_with_its_reason() -> None:
    """`CAT-R17`, `CAT-R22`: a member's own category is never the application's to change."""
    plan = a_plan(
        a_row(transaction_id="transaction-1"),
        a_row(
            transaction_id="transaction-2",
            category_id=DINING,
            category_source=CategorySource.MEMBER,
        ),
    )

    assert [change.transaction_id for change in plan.changes] == ["transaction-1"]
    assert plan.skipped_a_member_set == 1
    assert [skipped.reason for skipped in plan.skipped] == [SkipReason.A_MEMBER_SET_IT]
    assert plan.skipped[0].transaction_id == "transaction-2"
    assert plan.skipped[0].category_id == DINING


def test_CAT_R22_a_transaction_carrying_a_split_is_skipped_for_its_own_reason() -> None:
    """`ACC-R31`, `ACC-R33`: a row with parts carries no category, so it cannot be given one."""
    plan = a_plan(
        a_row(transaction_id="transaction-1"),
        a_row(transaction_id="transaction-2", split_part_count=3),
    )

    assert [change.transaction_id for change in plan.changes] == ["transaction-1"]
    assert plan.skipped_a_split == 1
    assert [skipped.reason for skipped in plan.skipped] == [SkipReason.IT_CARRIES_A_SPLIT]
    assert plan.skipped[0].transaction_id == "transaction-2"


def test_CAT_R22_a_row_carrying_a_tag_of_another_category_is_skipped_for_its_own_reason() -> None:
    """`TAG-R19`, `CAT-R22`: the third reason, and the row keeps the category it had.

    The fact is the tags area's and arrives as the set of rows it answered for, so what this decides
    is only that a row of that set is left alone and counted apart. A row whose tag is tied to the
    rule's *own* category is not in the set, which is the whole of the rule: a global tag is
    nobody's and never stands in a rule's way.
    """
    plan = a_plan(
        a_row(transaction_id="transaction-1"),
        a_row(
            transaction_id="transaction-2",
            category_id=DINING,
            category_source=CategorySource.RULE,
        ),
        tagged_elsewhere=["transaction-2"],
    )

    assert [change.transaction_id for change in plan.changes] == ["transaction-1"]
    assert plan.skipped_a_tag_of_another_category == 1
    assert plan.skipped_a_member_set == 0
    assert plan.skipped_a_split == 0
    assert [skipped.reason for skipped in plan.skipped] == [
        SkipReason.IT_CARRIES_A_TAG_OF_ANOTHER_CATEGORY
    ]
    assert plan.skipped[0].transaction_id == "transaction-2"
    # `CAT-R22`: the row keeps the category it had, because nothing was done about it.
    assert plan.skipped[0].category_id == DINING


def test_CAT_R22_a_row_a_member_set_is_the_reason_reported_when_two_of_them_apply() -> None:
    """`CAT-R22`: the third reason is checked last, so a row that is two is the earlier one."""
    plan = a_plan(
        a_row(transaction_id="transaction-1"),
        a_row(
            transaction_id="transaction-2",
            category_id=DINING,
            category_source=CategorySource.MEMBER,
        ),
        tagged_elsewhere=["transaction-2"],
    )

    assert [change.transaction_id for change in plan.changes] == ["transaction-1"]
    assert [skipped.reason for skipped in plan.skipped] == [SkipReason.A_MEMBER_SET_IT]
    assert plan.skipped_a_member_set == 1
    assert plan.skipped_a_tag_of_another_category == 0


def test_CAT_R22_a_row_already_carrying_the_category_is_counted_apart_from_a_skip() -> None:
    """A row the rule already gave its category to has nothing to change and no skip reason."""
    plan = a_plan(
        a_row(transaction_id="transaction-1"),
        a_row(
            transaction_id="transaction-2",
            category_id=GROCERIES,
            category_source=CategorySource.RULE,
        ),
    )

    assert [change.transaction_id for change in plan.changes] == ["transaction-1"]
    assert plan.already_carried == ("transaction-2",)
    assert plan.skipped == ()


def test_CAT_R21_the_previous_category_of_every_change_is_kept() -> None:
    """`CAT-R21`: what a row carried before is what the undo puts back.

    A row a rule had categorized earlier carries a category the application changes, so the previous
    value is a category rather than an absence, and the undo restores that one.
    """
    plan = a_plan(
        a_row(transaction_id="transaction-1"),
        a_row(
            transaction_id="transaction-2",
            category_id=DINING,
            category_source=CategorySource.RULE,
        ),
    )

    assert [(change.transaction_id, change.previous_category_id) for change in plan.changes] == [
        ("transaction-1", None),
        ("transaction-2", DINING),
    ]


def test_CAT_R15_a_paused_rule_plans_no_change_at_all() -> None:
    """`CAT-R15`: a paused rule is passed over, so applying one plans nothing and refuses none."""
    plan = a_plan(a_row(), applied=a_rule(state=RuleState.PAUSED))

    assert plan.changes == ()
    assert plan.changed == 0
    assert plan.skipped == ()


def test_CAT_R23_the_accounts_the_reader_looked_at_travel_with_the_plan() -> None:
    """`CAT-R23`: the report names how many accounts it looked at, the scope it ran over."""
    plan = a_plan(a_row())

    assert plan.accounts_looked_at == 2
    assert plan.rule_id == "rule-1"
    assert plan.category_id == GROCERIES
    assert plan.application_id is None


def test_CAT_R18_a_transactions_description_payee_and_account_prefill_a_rule() -> None:
    """`CAT-S16`: the three facts of a row become the conditions of a rule made from it."""
    conditions = prefilled_from(
        a_row(
            description="WHOLE FOODS MKT 104",
            payee="Whole Foods Market",
            account_id=CHECKING,
        )
    )

    assert conditions == RuleConditions(
        description_test=RuleTest.CONTAINS,
        description_value="WHOLE FOODS MKT 104",
        payee_test=RuleTest.EQUALS,
        payee_value="Whole Foods Market",
        account_id=CHECKING,
    )


def test_CAT_R18_a_row_with_no_payee_prefills_no_payee_condition() -> None:
    """A condition that could never hold is not prefilled: no payee matches no payee test."""
    conditions = prefilled_from(a_row(payee=None))

    assert conditions.payee_test is None
    assert conditions.payee_value is None
    assert conditions.description_test is RuleTest.CONTAINS
    assert conditions.account_id == CHECKING
