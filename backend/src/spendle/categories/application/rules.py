"""The acts on a rule, and the rule a transaction is given the moment it is made.

`CAT-R12`, `CAT-R13` and `CAT-R19` live here, over the ports of this package. Every rule they apply
is in `domain/rules.py`; what these do is the order, and the two lookups the domain cannot make: the
category a rule assigns (`CAT-R12`) and the account a condition names (`CAT-R13`) are ids, and only
the act that has the database can ask whether either is this household's.

Four decisions in this module are the slice's rather than the spec's, and each is in its note:

- **A rule's own acts are not appended to the audit trail.** `IDN-R51` lists the acts the trail
  records and `CAT-R10` names a category's; neither names a rule's, and `SPD-R28` asks for a record
  of every *monetary* mutation, which a rule is not — it decides what a later transaction is
  categorized as. What `CAT-R20` does require recorded is recorded, and that is slice 4.4's.
- **A rule's category and its account are checked here**, before the row is written, so a mistyped
  id is this area's refusal rather than the key's failure (`SPD-R27`).
- **The state is one act with two values**, because `CAT-R19` lists pausing and unpausing as one
  permission and the approved `rules.html` draws them as one control.
- **A delete answers with the rule it removed**, the record `SPD-R28` does not ask for above, so a
  screen that has just deleted one still holds what it showed.
"""

from __future__ import annotations

from spendle.categories.application.categories import readable_category
from spendle.categories.application.ports import Database, Repositories
from spendle.categories.domain.categories import Actor, require_a_creator, require_a_writer
from spendle.categories.domain.errors import RuleNotFound, UnknownRuleAccount
from spendle.categories.domain.rules import (
    Rule,
    RuleConditions,
    RuleState,
    edited,
    new_rule,
    parse_state,
    paused,
    resumed,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer


async def readable_rule(repositories: Repositories, *, viewer: Viewer, rule_id: str) -> Rule:
    """`CAT-R12`, `IDN-R49`: the rule the viewer asked for, or the refusal absence gets.

    The lookup is by the viewer's own household, so another household's rule is not found rather
    than found and refused — the same answer an id that names nothing gets, and the only answer that
    tells a member nothing about another household's rows.
    """
    held = await repositories.rules.find_by_id(rule_id, household_id=viewer.household_id)
    if held is None:
        raise RuleNotFound()
    return held


async def require_a_known_account(
    repositories: Repositories, *, viewer: Viewer, account_id: str | None
) -> None:
    """`CAT-R13`: the account a condition names is one this household holds, or the refusal.

    An account condition naming no account of the household could never match anything — every
    transaction sits in one — so the act refuses it rather than storing a rule that is silently
    dead. A rule with no account condition asks nothing and is checked against nothing.
    """
    if account_id is None:
        return
    if not await repositories.accounts.holds(account_id, household_id=viewer.household_id):
        raise UnknownRuleAccount()


class ReadRules:
    """`CAT-R12`, `CAT-R15`: the household's rules, in the order they are tried in.

    A read rather than an act, and it takes a viewer and nothing else: a rule belongs to the
    household and to nobody inside it, exactly as a category does (`CAT-R11`), so there is no member
    to filter by and every member reads the same set.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> list[Rule]:
        """Every rule of the household, lowest priority first (`CAT-R15`)."""
        async with self._database.repositories() as repositories:
            return await repositories.rules.all_of_household(viewer.household_id)


class ReadOneRule:
    """`CAT-R12`: one rule of the household, which is what the rule editor is shown.

    Slice 4.7 adds it with the editor: the list answers what every rule is, and a screen opened on
    one rule — from a link, or after a reload — asks for that one rather than reading them all and
    picking. The lookup is `readable_rule`'s, so another household's rule is not found rather than
    found and refused, which is the answer an id that names nothing gets as well.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, rule_id: str) -> Rule:
        """The rule, or the refusal absence gets (`CAT-R12`, `IDN-R49`)."""
        async with self._database.repositories() as repositories:
            return await readable_rule(repositories, viewer=viewer, rule_id=rule_id)


class CreateRule:
    """`CAT-R12`, `CAT-R13`, `CAT-R19`: an active member writes a rule."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self,
        *,
        viewer: Viewer,
        category_id: str,
        priority: int,
        conditions: RuleConditions,
    ) -> Rule:
        """The rule as it was stored, or the refusal that stopped it.

        The role is asked first (`CAT-R19`, `IDN-R50`), then the category (`CAT-R12`), then the
        account a condition names (`CAT-R13`), and only then is the household's set of rules read,
        for the priority the household holds and the conditions the rule was written with. Writing
        a rule changes no transaction: what a rule does to the rows already stored is `CAT-R20`'s
        second act, with its own report and its own confirmation.
        """
        require_a_creator(Actor.of(viewer))
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            await readable_category(repositories, viewer=viewer, category_id=category_id)
            await require_a_known_account(
                repositories, viewer=viewer, account_id=conditions.account_id
            )
            held = await repositories.rules.all_of_household(viewer.household_id)
            rule = new_rule(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                category_id=category_id,
                priority=priority,
                conditions=conditions,
                actor=Actor.of(viewer),
                now=now,
                held=held,
            )
            await repositories.rules.add(rule)
        return rule


class SetRuleState:
    """`CAT-R12`, `CAT-R19`, `CAT-S21`: a member pauses a rule, or resumes it."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, rule_id: str, state: RuleState | str) -> Rule:
        """The rule in its new state, or the refusal that stopped it (`CAT-S21`).

        The state is read before the rule is, so a state that is neither of the two is refused
        without a lookup: what the member asked for is wrong whatever rule they asked it of.
        """
        require_a_writer(Actor.of(viewer))
        asked = parse_state(state)

        async with self._database.repositories() as repositories:
            held = await readable_rule(repositories, viewer=viewer, rule_id=rule_id)
            moving = resumed(held) if asked is RuleState.ACTIVE else paused(held)
            await repositories.rules.save_state(rule_id, moving.state)
        return moving


class EditRule:
    """`CAT-R19`'s "change", with `CAT-R12` and `CAT-R13`: a member saves a rule as it now stands.

    The act slice 4.7 adds, and the one the approved `rule-editor.html` had drawn a Save for since
    its first render. `CAT-R19` lists "create, **change**, pause or delete a rule" as what a Viewer
    may not do, and until this slice "change" had nothing behind it — slice 4.3 read the four words
    as covering pausing alone, and its port said so. This act is the other reading, and the smaller
    one: the facts a member may change are the three a rule is made of, and its state stays the
    pausing act's own.

    Everything is checked the way a create checks it — the role, the category (`CAT-R12`), the
    account a condition names (`CAT-R13`) and the priority (`CAT-R12`, with the rule's own row left
    out) — so a rule a member saves is a rule the household could have written from nothing.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(
        self,
        *,
        viewer: Viewer,
        rule_id: str,
        category_id: str,
        priority: int,
        conditions: RuleConditions,
    ) -> Rule:
        """The rule as it was stored under the facts that were saved."""
        require_a_writer(Actor.of(viewer))

        async with self._database.repositories() as repositories:
            held = await readable_rule(repositories, viewer=viewer, rule_id=rule_id)
            await readable_category(repositories, viewer=viewer, category_id=category_id)
            await require_a_known_account(
                repositories, viewer=viewer, account_id=conditions.account_id
            )
            all_of_the_household = await repositories.rules.all_of_household(viewer.household_id)
            saved = edited(
                held,
                category_id=category_id,
                priority=priority,
                conditions=conditions,
                held=all_of_the_household,
            )
            await repositories.rules.save(saved)
        return saved


class DeleteRule:
    """`CAT-R19`: a member deletes a rule."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, rule_id: str) -> Rule:
        """The rule as it was, and the row gone (`CAT-R12`).

        Nothing else moves: a rule has no rows pointing at it, unlike a category (`CAT-R08`), so a
        delete is one statement and no move — and no transaction is rewritten, because what a rule
        wrote it wrote when the row was made.
        """
        require_a_writer(Actor.of(viewer))

        async with self._database.repositories() as repositories:
            held = await readable_rule(repositories, viewer=viewer, rule_id=rule_id)
            await repositories.rules.remove(rule_id)
        return held
