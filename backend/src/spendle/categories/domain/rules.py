"""A rule, the conditions it holds, and the order they are read in: `CAT-R12` to `CAT-R15`.

The engine is four decisions, and each is the spec's own sentence turned into a function. `CAT-R13`
is `matches`: the conditions are alternatives, several of them may sit on one rule, and *all* of
them have to hold. `CAT-R14` is `normalize`: a description and a payee are compared in a form of
themselves — no case, no punctuation, one space between words — and it is a form of the comparison,
so nothing a source or a member wrote is rewritten (`ACC-R24`). `CAT-R15` is `matching_rule`: the
lowest priority that matches, with nothing after the first match consulted. `CAT-R12` and `CAT-R19`
are `new_rule`: a Viewer creates nothing, a rule has at least one condition, and its priority is one
the household does not already hold. `CAT-R18`'s prefill is `prefilled_from`: the three facts a
transaction has that a rule's conditions can be about, as the conditions a rule made from it starts
with.

Two readings are this module's rather than the spec's, and both are in slice 4.3's note. An amount
range **includes** its two bounds, because a minimum and a maximum are bounds rather than values to
step over. And a test and its text **move together**: a test with no text is refused rather than
read as a test that matches everything, which is what the schema's own check says as well
(`spendle.categories.adapters.tables`).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from spendle.categories.domain.categories import Actor, require_a_creator
from spendle.categories.domain.errors import (
    RuleNeedsACondition,
    RulePriorityTaken,
    RuleRangeIsBackwards,
    RuleTestIsIncomplete,
    RuleTextIsEmpty,
    UnknownRuleState,
    UnknownRuleTest,
)
from spendle.shared.domain.categorisation import CategorisableRow


class RuleTest(StrEnum):
    """`CAT-R13`: the three tests a description or a payee condition may be written with."""

    CONTAINS = "CONTAINS"
    EQUALS = "EQUALS"
    STARTS_WITH = "STARTS_WITH"


class RuleState(StrEnum):
    """`CAT-R12`: a rule is tried, or it is paused and passed over (`CAT-R15`, `CAT-S21`)."""

    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"


def normalize(text: str) -> str:
    """`CAT-R14`: what a description or a payee is compared as.

    Every character that is not a letter or a digit becomes a space, runs of spaces become one, the
    ends are trimmed, and the whole is case-folded — so `"Whole Foods, Mkt"` and
    `"WHOLE FOODS MKT 104"` begin with the same two words. It is a form of the *comparison* only:
    the caller's text and the rule's text are handed back to the caller untouched, which is what
    keeps a stored description exactly what its source said (`ACC-R24`).
    """
    as_words = "".join(character if character.isalnum() else " " for character in text)
    return " ".join(as_words.split()).casefold()


def parse_state(value: RuleState | str) -> RuleState:
    """`CAT-R12`: one of the two states, or a refusal naming the one that was not."""
    if isinstance(value, RuleState):
        return value
    try:
        return RuleState(value)
    except ValueError as exc:
        raise UnknownRuleState(value) from exc


@dataclass(frozen=True)
class RuleConditions:
    """`CAT-R13`: the conditions a rule was written with, before any of them is judged.

    The four alternatives are the spec's, and each pair moves together: a test and the text it
    compares, and the two ends of an amount range. Every one of them is optional here — `CAT-R12`'s
    "at least one" is a fact about the set rather than about any one of its members.
    """

    description_test: RuleTest | str | None = None
    description_value: str | None = None
    payee_test: RuleTest | str | None = None
    payee_value: str | None = None
    amount_min_minor: int | None = None
    amount_max_minor: int | None = None
    account_id: str | None = None


@dataclass(frozen=True)
class Rule:
    """`CAT-R12`: a rule, with exactly the facts the requirement lists.

    No fact here belongs to a member: a rule assigns a category to a transaction of the household
    (`CAT-R16`), so the record carries no owner, and the read that serves it takes no member.
    """

    id: str
    household_id: str
    category_id: str
    priority: int
    state: RuleState
    created_at: datetime
    description_test: RuleTest | None = None
    description_value: str | None = None
    payee_test: RuleTest | None = None
    payee_value: str | None = None
    amount_min_minor: int | None = None
    amount_max_minor: int | None = None
    account_id: str | None = None


@dataclass(frozen=True)
class Candidate:
    """`CAT-R16`: a transaction as a rule reads it — the four facts a condition can be about."""

    account_id: str
    description: str
    amount_minor: int
    payee: str | None = None


def text_matches(operator: RuleTest, wanted: str, text: str | None) -> bool:
    """`CAT-R13`, `CAT-R14`: one test against one piece of text, compared in normalized form.

    A row with no payee matches no payee test: there is nothing to compare, and a condition that
    matched an absent value would assign a category for a fact nobody stated.
    """
    if text is None:
        return False
    haystack = normalize(text)
    needle = normalize(wanted)
    if operator is RuleTest.EQUALS:
        return haystack == needle
    if operator is RuleTest.STARTS_WITH:
        return haystack.startswith(needle)
    return needle in haystack


def matches(rule: Rule, candidate: Candidate) -> bool:
    """`CAT-R13`: every condition this rule holds is true of this transaction.

    The conditions are read in the order the requirement names them, and the first that fails
    answers: they are joined by "and", so the order cannot change the answer.
    """
    if rule.description_test is not None and not text_matches(
        rule.description_test, rule.description_value or "", candidate.description
    ):
        return False
    if rule.payee_test is not None and not text_matches(
        rule.payee_test, rule.payee_value or "", candidate.payee
    ):
        return False
    if rule.account_id is not None and rule.account_id != candidate.account_id:
        return False
    if rule.amount_min_minor is not None and candidate.amount_minor < rule.amount_min_minor:
        return False
    return not (
        rule.amount_max_minor is not None and candidate.amount_minor > rule.amount_max_minor
    )


def matching_rule(rules: Sequence[Rule], candidate: Candidate) -> Rule | None:
    """`CAT-R15`: the first rule that matches, in priority order, lowest first.

    A rule the household has paused is passed over rather than dropped: `CAT-R12` gives it a state
    and `CAT-S21` says pausing it hands its transactions to the next rule, so what it matched before
    the pause is unchanged and what it would match now is the next rule's. Nothing after the first
    match is read, because there is nothing a later rule could change by then.
    """
    for rule in sorted(rules, key=lambda one: one.priority):
        if rule.state is not RuleState.ACTIVE:
            continue
        if matches(rule, candidate):
            return rule
    return None


def paused(rule: Rule) -> Rule:
    """`CAT-S21`: the same rule, passed over by the engine until it is resumed."""
    return replace(rule, state=RuleState.PAUSED)


def resumed(rule: Rule) -> Rule:
    """`CAT-S21`: the same rule, tried again at the priority it always held."""
    return replace(rule, state=RuleState.ACTIVE)


def nothing_said(said: RuleConditions) -> bool:
    """`CAT-R12`: whether a rule was given no condition at all, counted over all four.

    A text with no test counts as something said, deliberately: the member did write a condition,
    and what is wrong with it is the half of the pair that is missing rather than the whole rule.
    That refusal is `check_test`'s, and it is the one a member can act on.
    """
    return all(
        condition is None
        for condition in (
            said.description_test,
            said.description_value,
            said.payee_test,
            said.payee_value,
            said.amount_min_minor,
            said.amount_max_minor,
            said.account_id,
        )
    )


def parse_test(value: RuleTest | str | None, *, field: str) -> RuleTest | None:
    """`CAT-R13`: one of the three tests, or a refusal naming the one that was not.

    Parsed here rather than by the request body's own type, so a test outside the three is the same
    kind of refusal as an unknown kind of category is: a code a client branches on and a sentence a
    member reads, instead of a difference in how the framework reads the body (`SPD-R27`).
    """
    if value is None or isinstance(value, RuleTest):
        return value
    try:
        return RuleTest(value)
    except ValueError as exc:
        raise UnknownRuleTest(field, value) from exc


def check_test(
    test: RuleTest | str | None,
    text: str | None,
    *,
    test_field: str,
    text_field: str,
) -> tuple[RuleTest | None, str | None]:
    """`CAT-R13`: one of the four conditions as a pair — the operator, and the text it compares.

    The pair moves together, so half of one is refused rather than filled in: a test with no text
    would match nothing a member could predict, and a text with no test is a condition that would be
    stored and never read. The text is trimmed here, so what a rule holds is what it compares.
    """
    if test is None and text is None:
        return None, None
    if test is None or text is None:
        raise RuleTestIsIncomplete(test_field if test is None else text_field)
    operator = parse_test(test, field=test_field)
    trimmed = text.strip()
    if not trimmed:
        raise RuleTextIsEmpty(text_field)
    return operator, trimmed


def check_the_range(minimum: int | None, maximum: int | None) -> None:
    """`CAT-R13`: an amount range, either end of it optional, and the right way round.

    A range with one end stated is a range: a member who says only "at least -5000" has said
    something the engine can read. Only a range stating both can be the wrong way round.
    """
    if minimum is not None and maximum is not None and minimum > maximum:
        raise RuleRangeIsBackwards(minimum=minimum, maximum=maximum)


def check_priority_is_free(priority: int, *, held: Sequence[Rule]) -> None:
    """`CAT-R12`, `CAT-S21`: one priority, one rule, in the household the rule belongs to.

    `CAT-R15` makes the priority the order rules are tried in, so two rules at one priority would
    leave that order undecided. The comparison spans the household's whole set, paused rules among
    them: a paused rule still holds the priority it will be resumed at.
    """
    if priority in {rule.priority for rule in held}:
        raise RulePriorityTaken(priority)


def conditions_of(said: RuleConditions) -> RuleConditions:
    """`CAT-R12`, `CAT-R13`: the conditions a rule was written with, judged, or the refusal.

    At least one of the four is required (`CAT-R12`), then each pair is read (`CAT-R13`), then the
    range. That order is the order a member can act on: a rule that says nothing at all is refused
    before anything is read, and after that each mistake is about the condition it is in.
    """
    if nothing_said(said):
        raise RuleNeedsACondition()
    description_test, description_value = check_test(
        said.description_test,
        said.description_value,
        test_field="description_test",
        text_field="description_value",
    )
    payee_test, payee_value = check_test(
        said.payee_test, said.payee_value, test_field="payee_test", text_field="payee_value"
    )
    check_the_range(said.amount_min_minor, said.amount_max_minor)
    return RuleConditions(
        description_test=description_test,
        description_value=description_value,
        payee_test=payee_test,
        payee_value=payee_value,
        amount_min_minor=said.amount_min_minor,
        amount_max_minor=said.amount_max_minor,
        account_id=said.account_id,
    )


def prefilled_from(row: CategorisableRow) -> RuleConditions:
    """`CAT-R18`, `CAT-S16`: the conditions a transaction hands a rule made from it.

    The three facts `CAT-R18` names are the three that become conditions: the description, compared
    with `CONTAINS` against the whole of it, the payee, compared with `EQUALS` when the row has one,
    and the account the row sits in. `CONTAINS` of the whole description is deliberate — the text
    the source wrote is the only text this act has, and a rule built from a trimmed first word or
    two would be inventing a merchant nobody stated (`ACC-R24`). A row with no payee prefills no
    payee condition, because a condition that could never hold is not one a member asked for. What
    comes back is a starting point: the member edits it before the rule is created.
    """
    return RuleConditions(
        description_test=RuleTest.CONTAINS,
        description_value=row.description,
        payee_test=None if row.payee is None else RuleTest.EQUALS,
        payee_value=row.payee,
        account_id=row.account_id,
    )


def edited(
    rule: Rule,
    *,
    category_id: str,
    priority: int,
    conditions: RuleConditions,
    held: Sequence[Rule],
) -> Rule:
    """`CAT-R19`'s "change": the same rule under the facts a member saved, or the refusal.

    The same rules as `new_rule`, read in the same order and against the same set, with one thing
    left out: the rule's own row. `CAT-R12` makes a priority unique in the household, and a rule
    already holds the priority it is being saved at — so the comparison is over the household's
    *other* rules, exactly as `CAT-R02`'s name comparison is over a category's other names. Without
    that, saving a rule without touching its priority would be impossible.

    Its id, its household, its state and the moment it was made are the rule's own and are not among
    the facts a save may change: `CAT-R12` gives a rule a state and `CAT-R19` gives pausing its own
    act, and an edit is about what the rule does rather than about whether it is tried at all.
    """
    others = [one for one in held if one.id != rule.id]
    check_priority_is_free(priority, held=others)
    checked = conditions_of(conditions)
    return replace(
        rule,
        category_id=category_id,
        priority=priority,
        description_test=parse_test(checked.description_test, field="description_test"),
        description_value=checked.description_value,
        payee_test=parse_test(checked.payee_test, field="payee_test"),
        payee_value=checked.payee_value,
        amount_min_minor=checked.amount_min_minor,
        amount_max_minor=checked.amount_max_minor,
        account_id=checked.account_id,
    )


def new_rule(
    *,
    id: str,
    household_id: str,
    category_id: str,
    priority: int,
    conditions: RuleConditions,
    actor: Actor,
    now: datetime,
    state: RuleState | str = RuleState.ACTIVE,
    held: Sequence[Rule] = (),
) -> Rule:
    """Make a rule: `CAT-R12`, `CAT-R13` and `CAT-R19`, in an order a refusal can be read from.

    The role is asked first (`CAT-R19`, `IDN-R50`), then the priority (`CAT-R12`), then the
    conditions (`CAT-R13`). The priority comes before the conditions for the reason `CAT-R04`'s
    limit comes before a category's name: it is the household's state rather than the member's
    mistake, and at a taken priority a complaint about a condition is not what the member has to
    act on first.

    The category a rule assigns and the account it names are checked by the act that has the
    database rather than here: this module is handed the household's rules and nothing else, so a
    category (`CAT-R12`) and an account (`CAT-R13`) are ids it cannot look up.
    """
    require_a_creator(actor)
    check_priority_is_free(priority, held=held)
    checked = conditions_of(conditions)
    return Rule(
        id=id,
        household_id=household_id,
        category_id=category_id,
        priority=priority,
        state=parse_state(state),
        created_at=now,
        description_test=parse_test(checked.description_test, field="description_test"),
        description_value=checked.description_value,
        payee_test=parse_test(checked.payee_test, field="payee_test"),
        payee_value=checked.payee_value,
        amount_min_minor=checked.amount_min_minor,
        amount_max_minor=checked.amount_max_minor,
        account_id=checked.account_id,
    )
