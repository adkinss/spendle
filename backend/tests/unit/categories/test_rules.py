"""A rule, its conditions, and the order they are read in: `CAT-R12` to `CAT-R15` and `R19`.

`matching_rule` takes the household's rules as they stand and a transaction's four facts, so
`CAT-S11` to `S14` and `S21` are decided here without a database. What the slices that have the
storage add on top — that an imported row is stored with the category the engine chose, that a
member's own category survives a sync — is `tests/integration/categories/test_rules.py`, over the
real import and the real sync.

`CAT-S12`'s "the priority 20 rule was never applied" is held here as what it can be held as: the
engine answers with the first match, and a later rule's answer is not consulted because there is
nothing an evaluated second rule could change about the row. The scenario's own row is the storage
test's.

`CAT-R19`'s pause and delete are the acts' — `application.rules` — so what is here is the role check
a rule's creation makes.
"""

from __future__ import annotations

from dataclasses import fields
from datetime import UTC, datetime
from typing import Any

import pytest

from spendle.categories.domain.categories import Actor
from spendle.categories.domain.errors import (
    RuleNeedsACondition,
    RulePriorityTaken,
    RuleRangeIsBackwards,
    RuleTestIsIncomplete,
    RuleTextIsEmpty,
    UnknownRuleTest,
)
from spendle.categories.domain.rules import (
    Candidate,
    Rule,
    RuleConditions,
    RuleState,
    RuleTest,
    matches,
    matching_rule,
    new_rule,
    normalize,
    parse_state,
    paused,
    resumed,
)
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role

HOUSEHOLD_ID = "household-1"
GROCERIES = "category-groceries"
SHOPPING = "category-shopping"
CHECKING = "account-checking"
NOW = datetime(2026, 12, 1, 9, 4, tzinfo=UTC)


def actor(
    member_id: str = "member-sam", *, role: Role = Role.MEMBER, is_active: bool = True
) -> Actor:
    """The acting member, as this area needs them (`CAT-R19`)."""
    return Actor(member_id=member_id, role=role, is_active=is_active)


def a_rule(
    *,
    id: str = "rule-1",
    category_id: str = GROCERIES,
    priority: int = 10,
    state: RuleState | str = RuleState.ACTIVE,
    **conditions: Any,
) -> Rule:
    """A rule already in the household, for a read that only orders and tests them.

    The conditions are passed by name — the columns of `CAT-R13` — so one test says what it is about
    and leaves the rest out, exactly as a stored rule does.
    """
    return Rule(
        id=id,
        household_id=HOUSEHOLD_ID,
        category_id=category_id,
        priority=priority,
        state=RuleState(state),
        created_at=NOW,
        **conditions,
    )


def a_transaction(
    *,
    description: str = "WHOLE FOODS MKT 104",
    payee: str | None = None,
    amount_minor: int = -4215,
    account_id: str = CHECKING,
) -> Candidate:
    """`CAT-R16`: a transaction as a rule reads it — the four facts a condition can be about."""
    return Candidate(
        account_id=account_id, description=description, payee=payee, amount_minor=amount_minor
    )


def whole_foods(**conditions: Any) -> Rule:
    """`CAT-S10`'s rule: a description that starts with WHOLE FOODS (`CAT-R13`)."""
    return a_rule(
        description_test=RuleTest.STARTS_WITH, description_value="WHOLE FOODS", **conditions
    )


def make_rule(
    *,
    priority: int = 10,
    category_id: str = GROCERIES,
    conditions: RuleConditions | None = None,
    held: list[Rule] | None = None,
    by: Actor | None = None,
) -> Rule:
    """A rule made the way the act makes one, for a test that is about the checks themselves."""
    written = (
        RuleConditions(description_test=RuleTest.STARTS_WITH, description_value="WHOLE FOODS")
        if conditions is None
        else conditions
    )
    return new_rule(
        id="rule-1",
        household_id=HOUSEHOLD_ID,
        category_id=category_id,
        priority=priority,
        conditions=written,
        actor=actor() if by is None else by,
        now=NOW,
        held=[] if held is None else held,
    )


def test_CAT_R12_a_rule_holds_the_facts_the_spec_names() -> None:
    """`CAT-R12`: the id, the household, the category, the priority, the state, the conditions."""
    assert {field.name for field in fields(Rule)} == {
        "id",
        "household_id",
        "category_id",
        "priority",
        "state",
        "created_at",
        "description_test",
        "description_value",
        "payee_test",
        "payee_value",
        "amount_min_minor",
        "amount_max_minor",
        "account_id",
    }
    assert [state.value for state in RuleState] == ["ACTIVE", "PAUSED"]
    for state in RuleState:
        assert parse_state(state.value) is state
        assert parse_state(state) is state


def test_CAT_R12_a_rule_with_no_condition_at_all_is_refused() -> None:
    """`CAT-R12`: "at least one condition", counted over the four the requirement names."""
    with pytest.raises(RuleNeedsACondition):
        make_rule(conditions=RuleConditions())

    # One of the four is enough, and each of the four counts as one.
    for written in (
        RuleConditions(description_test=RuleTest.CONTAINS, description_value="MORTGAGE"),
        RuleConditions(payee_test=RuleTest.EQUALS, payee_value="Netflix"),
        RuleConditions(amount_min_minor=-5000),
        RuleConditions(amount_max_minor=-1000),
        RuleConditions(account_id=CHECKING),
    ):
        assert make_rule(conditions=written).priority == 10


def test_CAT_R12_a_priority_the_household_holds_is_refused_naming_it() -> None:
    """`CAT-R12`, `CAT-S21`: one priority, one rule, and the refusal says which one is taken."""
    held = [a_rule(id="rule-taken", priority=20, category_id=SHOPPING)]

    with pytest.raises(RulePriorityTaken) as refused:
        make_rule(priority=20, held=held)

    assert "20" in str(refused.value)
    assert RulePriorityTaken.field == "priority"
    assert make_rule(priority=21, held=held).priority == 21


def test_CAT_R13_the_three_tests_the_requirement_names_and_the_text_they_need() -> None:
    """`CAT-R13`: `CONTAINS`, `EQUALS` and `STARTS_WITH`, each with the text to compare against."""
    assert [test.value for test in RuleTest] == ["CONTAINS", "EQUALS", "STARTS_WITH"]

    made = make_rule(
        conditions=RuleConditions(
            description_test=RuleTest.CONTAINS, description_value="  COFFEE  "
        )
    )
    assert made.description_test is RuleTest.CONTAINS
    assert made.description_value == "COFFEE"

    with pytest.raises(UnknownRuleTest):
        make_rule(conditions=RuleConditions(description_test="MATCHES", description_value="COFFEE"))
    with pytest.raises(RuleTextIsEmpty):
        make_rule(
            conditions=RuleConditions(description_test=RuleTest.CONTAINS, description_value=" ")
        )
    # A test and its text move together, on either side of the pair.
    with pytest.raises(RuleTestIsIncomplete):
        make_rule(conditions=RuleConditions(description_test=RuleTest.CONTAINS))
    with pytest.raises(RuleTestIsIncomplete):
        make_rule(conditions=RuleConditions(description_value="COFFEE"))


def test_CAT_R13_an_amount_range_the_wrong_way_round_is_refused() -> None:
    """`CAT-R13`: a minimum and a maximum, either of them optional, and the right way round."""
    both = make_rule(conditions=RuleConditions(amount_min_minor=-5000, amount_max_minor=-1000))
    assert (both.amount_min_minor, both.amount_max_minor) == (-5000, -1000)

    with pytest.raises(RuleRangeIsBackwards):
        make_rule(conditions=RuleConditions(amount_min_minor=-1000, amount_max_minor=-5000))


def test_CAT_R13_every_condition_of_a_rule_has_to_hold() -> None:
    """`CAT-R13`: "several conditions on one rule SHALL all have to hold" — not one of them."""
    both = a_rule(
        description_test=RuleTest.CONTAINS, description_value="COFFEE", account_id=CHECKING
    )

    assert matches(both, a_transaction(description="COFFEE SHOP", account_id=CHECKING))
    assert not matches(both, a_transaction(description="COFFEE SHOP", account_id="account-other"))
    assert not matches(both, a_transaction(description="TEA SHOP", account_id=CHECKING))


def test_CAT_S14_a_rule_with_an_amount_range_and_an_account() -> None:
    """`CAT-S14`, `CAT-R13`: -3000 in that account matches, -7000 in it does not.

    Both bounds are inclusive, which is how "a minimum and a maximum" is read: a figure the member
    typed is a bound rather than a value to be stepped over.
    """
    ranged = a_rule(amount_min_minor=-5000, amount_max_minor=-1000, account_id=CHECKING)

    assert matches(ranged, a_transaction(amount_minor=-3000))
    assert not matches(ranged, a_transaction(amount_minor=-7000))
    assert not matches(ranged, a_transaction(amount_minor=-3000, account_id="account-savings"))
    # The two bounds themselves are inside the range, and a figure one minor unit outside is not.
    assert matches(ranged, a_transaction(amount_minor=-5000))
    assert matches(ranged, a_transaction(amount_minor=-1000))
    assert not matches(ranged, a_transaction(amount_minor=-5001))
    assert not matches(ranged, a_transaction(amount_minor=-999))


def test_CAT_S11_the_comparison_ignores_case_and_punctuation_and_rewrites_nothing() -> None:
    """`CAT-S11`, `CAT-R14`: "Whole Foods, Mkt" matches, and the text is exactly what it was.

    The comparison is made on a normalized form of both sides — no case, no punctuation, one space
    between words — and it is a form of the *comparison* only: the stored description (`ACC-R24`)
    and the text the rule was written with are handed back unchanged, which is what the assertions
    after the matches are about.
    """
    assert normalize("WHOLE FOODS MKT 104") == "whole foods mkt 104"
    assert normalize("Whole Foods, Mkt") == "whole foods mkt"
    assert normalize("  Trader   Joe's  #123 ") == "trader joe s 123"
    assert normalize("CASH WITHDRAWAL") == "cash withdrawal"
    assert normalize("") == ""

    rule = whole_foods()
    written = a_transaction(description="Whole Foods, Mkt")
    assert matches(rule, written)
    assert matches(rule, a_transaction(description="WHOLE FOODS MKT 104"))
    assert matches(rule, a_transaction(description="whole foods"))
    assert not matches(rule, a_transaction(description="SHOP AT WHOLE FOODS"))

    assert written.description == "Whole Foods, Mkt"
    assert rule.description_value == "WHOLE FOODS"


def test_CAT_R13_the_three_operators_differ_where_they_should() -> None:
    """`CAT-R13`: `CONTAINS` finds the text anywhere, `EQUALS` is the whole of it."""
    contains = a_rule(description_test=RuleTest.CONTAINS, description_value="TRADER JOE")
    equals = a_rule(description_test=RuleTest.EQUALS, description_value="CASH WITHDRAWAL")

    assert matches(contains, a_transaction(description="Trader Joe's #123"))
    assert matches(equals, a_transaction(description="cash withdrawal"))
    assert not matches(equals, a_transaction(description="CASH WITHDRAWAL FEE"))
    # A payee test is the same three operators over the payee, and a row with no payee matches none.
    by_payee = a_rule(payee_test=RuleTest.CONTAINS, payee_value="NETFLIX")
    assert matches(by_payee, a_transaction(payee="NETFLIX, INC"))
    assert not matches(by_payee, a_transaction(payee=None))
    assert not matches(by_payee, a_transaction(payee="SPOTIFY"))


def test_CAT_R15_the_first_match_in_priority_order_wins() -> None:
    """`CAT-R15`, `CAT-S12`: the lowest priority that matches, whatever order they arrive in."""
    late = a_rule(
        id="rule-30",
        priority=30,
        category_id=SHOPPING,
        description_test=RuleTest.CONTAINS,
        description_value="WHOLE FOODS",
    )
    first = whole_foods(id="rule-10", priority=10)
    middle = a_rule(
        id="rule-20",
        priority=20,
        category_id=SHOPPING,
        description_test=RuleTest.CONTAINS,
        description_value="FOODS",
    )

    chosen = matching_rule([late, middle, first], a_transaction())

    assert chosen is not None
    assert chosen.id == "rule-10"
    assert chosen.category_id == GROCERIES


def test_CAT_R15_a_rule_no_transaction_matches_is_not_chosen() -> None:
    """`CAT-R15` read the other way: nothing matches, and the answer is nothing."""
    assert matching_rule([whole_foods()], a_transaction(description="CORNER SHOP")) is None
    assert matching_rule([], a_transaction()) is None


def test_CAT_S21_a_paused_rule_is_passed_over_and_the_next_one_matches() -> None:
    """`CAT-S21`, `CAT-R15`: pausing the first rule hands the transaction to the second.

    A paused rule is `CAT-R12`'s second state rather than a deleted one, so it is still there and
    still holds its priority: what changes is that the engine passes over it. The same rule resumed
    answers again, which is what makes a pause reversible rather than a delete.
    """
    first = whole_foods(id="rule-10", priority=10)
    second = a_rule(
        id="rule-20",
        priority=20,
        category_id=SHOPPING,
        description_test=RuleTest.CONTAINS,
        description_value="WHOLE FOODS",
    )

    paused_first = paused(first)
    assert paused_first.state is RuleState.PAUSED
    chosen = matching_rule([paused_first, second], a_transaction())
    assert chosen is not None
    assert chosen.id == "rule-20"
    assert chosen.category_id == SHOPPING

    assert resumed(paused_first).state is RuleState.ACTIVE
    back = matching_rule([resumed(paused_first), second], a_transaction())
    assert back is not None
    assert back.id == "rule-10"
    # What the rule matched before it was paused is untouched by the pause: it holds its priority,
    # and it is the same rule (`CAT-S21`'s second half is the storage test's, where a row keeps a
    # category it was given).
    assert paused_first.priority == first.priority == 10


def test_CAT_R19_a_viewer_creates_no_rule() -> None:
    """`CAT-R19`, `IDN-R12`: the role is refused in words, and before anything else is read."""
    viewer = actor("member-vic", role=Role.VIEWER)

    with pytest.raises(Forbidden) as refused:
        make_rule(conditions=RuleConditions(), by=viewer)

    assert "Viewer" in str(refused.value)
    assert Role.VIEWER.value not in str(refused.value)
    # The same call by an Owner and by a Member is made; the pause and the delete are the acts',
    # because they reach a rule that exists (`tests/integration/categories/test_rules.py`).
    for allowed in (Role.OWNER, Role.MEMBER):
        assert make_rule(by=actor("member-sam", role=allowed)).priority == 10
