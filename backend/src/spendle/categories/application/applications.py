"""The second act a rule has: giving it to the rows that are already stored (`CAT-R18`, `CAT-R20`).

`CAT-R16` puts a rule to work the moment a transaction is made. This module is the other half of the
same requirement — `CAT-R20`'s explicit application — with the report that changes nothing, the
confirmation that does, and the undo that puts every row back (`CAT-R21`). Everything it decides is
`spendle.categories.domain.applications`; what is here is the order, the two acts, and the record.

Decisions this module takes, each in slice 4.4's note:

- **The report and the application are one act with two answers** (`confirm`), because `CAT-R20`
  makes the second request "a second confirmation" of the first rather than a different act.
- **A Viewer is refused by `CAT-R19`'s role check and by `ACC-R13`'s**: applying a rule writes a
  category on a transaction, which is a member's act on money data, so `require_a_writer` answers it
  — and the approved `apply-to-existing.html` draws the refusal for a Viewer.
- **Both acts are recorded in the trail**, the application with the rule and the counts `CAT-R20`
  asks for and the undo with the application it undid and how many rows came back (`SPD-R28`).
  Neither record *is* the undo's source: that is `rule_application_changes`, read by a member who is
  not an Owner as readily as by one.
- **The tags a row is left with are part of both acts** (slice 16.6). An application is skipped for
  a row carrying a tag tied to another category (`TAG-R19`), and the count of those is recorded with
  the rest of the report; the undo takes off the tags the restored category does not tie (`TAG-R20`)
  and records them inside the undo's own record, because the removal is part of that one act rather
  than a second one. Both are the tags area's rows, reached through `TiedTags`.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from spendle.categories.application.categories import readable_category
from spendle.categories.application.ports import Database, Repositories
from spendle.categories.application.rules import readable_rule, require_a_known_account
from spendle.categories.domain.applications import (
    ApplicationPlan,
    AppliedChange,
    plan_application,
)
from spendle.categories.domain.categories import Actor, require_a_creator, require_a_writer
from spendle.categories.domain.errors import (
    ApplicationNotFound,
    RuleApplicationAlreadyUndone,
    UnknownRuleTransaction,
)
from spendle.categories.domain.rules import Rule, new_rule, prefilled_from
from spendle.shared.domain.categorisation import CategorySource
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer

#: `IDN-R51` with `CAT-R20`: the acts this slice's own rules append to the trail.
RULE_APPLIED_KIND = "rule_applied"
RULE_APPLICATION_UNDONE_KIND = "rule_application_undone"


async def _the_plan(
    repositories: Repositories, *, viewer: Viewer, rule: Rule, held: list[Rule]
) -> ApplicationPlan:
    """`CAT-R23`: the rows in the viewer's scope, decided by the engine (`CAT-R15`)."""
    rows = await repositories.rule_transactions.rows_of_the_accounts_the_member_may_read(
        household_id=viewer.household_id, member_id=viewer.member_id
    )
    accounts = await repositories.rule_transactions.accounts_the_member_may_read(
        household_id=viewer.household_id, member_id=viewer.member_id
    )
    # `TAG-R19`: the third reason to skip, read for the rows this act has just selected — so the
    # fact is one query over one area's rows rather than a column of the plan's own, and which
    # accounts a member may read is not decided a second time.
    carrying = await repositories.tied_tags.carrying_a_tag_of_another_category(
        transaction_ids=[row.transaction_id for row in rows], category_id=rule.category_id
    )
    return plan_application(
        the_rule=rule,
        held=held,
        rows=rows,
        accounts_looked_at=accounts,
        carrying_a_tag_of_another_category=carrying,
    )


class ApplyRule:
    """`CAT-R20` to `CAT-R23`: what applying a rule would change, and the act that changes it."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, rule_id: str, confirm: bool = False
    ) -> ApplicationPlan:
        """The report, which changes nothing, or the application, which is the one it reported.

        The rows are read and the plan is made for both answers, so what a member confirmed is what
        the act does: the second request is not a second decision, and a rule or a row that moved
        between the two is read as it stands now — which is what `CAT-R15` and `CAT-R36` are about
        rather than a snapshot of the report.
        """
        require_a_writer(Actor.of(viewer))
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            rule = await readable_rule(repositories, viewer=viewer, rule_id=rule_id)
            held = await repositories.rules.all_of_household(viewer.household_id)
            plan = await _the_plan(repositories, viewer=viewer, rule=rule, held=held)
            # `CAT-R20`: the first request reports and stops here, having changed nothing.
            if not confirm:
                return plan
            application_id = new_id(self._clock)
            await _write_the_changes(
                repositories,
                viewer=viewer,
                rule=rule,
                plan=plan,
                application_id=application_id,
                now=now,
                clock=self._clock,
            )
        return replace(plan, application_id=application_id)


async def _write_the_changes(
    repositories: Repositories,
    *,
    viewer: Viewer,
    rule: Rule,
    plan: ApplicationPlan,
    application_id: str,
    now: datetime,
    clock: Clock,
) -> None:
    """`CAT-R20`, `CAT-R21`, `SPD-R26`: the rows, the record of them and the trail, as one act."""
    for change in plan.changes:
        await repositories.rule_transactions.set_category(
            change.transaction_id,
            category_id=rule.category_id,
            source=CategorySource.RULE,
        )
    await repositories.applications.add(
        [
            AppliedChange(
                id=new_id(clock),
                application_id=application_id,
                household_id=viewer.household_id,
                rule_id=rule.id,
                transaction_id=change.transaction_id,
                category_id=rule.category_id,
                previous_category_id=change.previous_category_id,
                applied_by_member_id=viewer.member_id,
                applied_at=now,
            )
            for change in plan.changes
        ]
    )
    await repositories.audit.record(
        id=new_id(clock),
        household_id=viewer.household_id,
        acting_member_id=viewer.member_id,
        kind=RULE_APPLIED_KIND,
        at=now,
        details={
            "application_id": application_id,
            "rule_id": rule.id,
            "category_id": rule.category_id,
            "changed": plan.changed,
            "already_carried": len(plan.already_carried),
            "skipped_a_member_set": plan.skipped_a_member_set,
            "skipped_a_split": plan.skipped_a_split,
            # `TAG-R19`: the third reason, which `CAT-R22` asks the report to name.
            "skipped_a_tag_of_another_category": plan.skipped_a_tag_of_another_category,
            "accounts_looked_at": plan.accounts_looked_at,
        },
    )


class UndoRuleApplication:
    """`CAT-R21`: one application of a rule, undone as one act, and nothing else touched."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, application_id: str) -> tuple[AppliedChange, ...]:
        """The rows that came back, or the refusal the id and the moment deserve.

        The rows are read first, so an id that names nothing and an application that has already
        been undone are both refused before anything is written — the second of them because "one
        act" (`CAT-R21`) is not true of an application a member could undo twice.

        Each row is put back to the category it had and then loses the tags that category does not
        tie (`TAG-R20`), in the same transaction, so what a row is left with is what its restored
        category allows. The removal is recorded with the undo rather than as a second act: the
        removal *is* part of this act, and this act is one.
        """
        require_a_writer(Actor.of(viewer))
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            changes = await repositories.applications.find_by_id(
                application_id, household_id=viewer.household_id
            )
            if not changes:
                raise ApplicationNotFound()
            if any(change.undone_at is not None for change in changes):
                raise RuleApplicationAlreadyUndone()
            removed: list[dict[str, object]] = []
            for change in changes:
                # `CAT-R21` with `CAT-R36`: the category the row had, and whose it was then.
                await repositories.rule_transactions.set_category(
                    change.transaction_id,
                    category_id=change.previous_category_id,
                    source=change.the_source_it_had,
                )
                # `TAG-R20`: the tags the category it is left with does not tie, taken off.
                went = await repositories.tied_tags.remove_out_of_scope(
                    transaction_id=change.transaction_id, category_id=change.previous_category_id
                )
                removed.extend(
                    {
                        "transaction_id": change.transaction_id,
                        "tag_id": tag.id,
                        "name": tag.name,
                    }
                    for tag in went
                )
            await repositories.applications.mark_undone(application_id, at=now)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=RULE_APPLICATION_UNDONE_KIND,
                at=now,
                details={
                    "application_id": application_id,
                    "rule_id": changes[0].rule_id,
                    "restored": len(changes),
                    "tags_removed": removed,
                },
            )
        return tuple(changes)


class CreateRuleFromATransaction:
    """`CAT-R18`: a member starts a rule from a transaction they are looking at."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(
        self, *, viewer: Viewer, transaction_id: str, category_id: str, priority: int
    ) -> Rule:
        """The rule as it was stored, with the conditions the transaction prefilled.

        The row is read in the member's own scope (`CAT-R23`, `ACC-R12`), so a transaction they may
        not see is not a row this act can start from — one refusal for that and for a row that is
        not there, as everywhere a row is read by its id. What is created is an ordinary rule:
        `CAT-R19` asks the role, `CAT-R12` the priority, and `CAT-R13` the conditions `CAT-R18`
        prefilled.
        """
        require_a_creator(Actor.of(viewer))
        now = self._clock.now()

        async with self._database.repositories() as repositories:
            await readable_category(repositories, viewer=viewer, category_id=category_id)
            row = await repositories.rule_transactions.read_one(
                transaction_id, household_id=viewer.household_id, member_id=viewer.member_id
            )
            if row is None:
                raise UnknownRuleTransaction()
            await require_a_known_account(repositories, viewer=viewer, account_id=row.account_id)
            held = await repositories.rules.all_of_household(viewer.household_id)
            rule = new_rule(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                category_id=category_id,
                priority=priority,
                conditions=prefilled_from(row),
                actor=Actor.of(viewer),
                now=now,
                held=held,
            )
            await repositories.rules.add(rule)
        return rule
