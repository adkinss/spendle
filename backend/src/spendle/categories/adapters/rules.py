"""The rule rows, written and read as the domain's own records (`PLAN.md` section 3).

The table is this area's, so it lives here; the rows a rule has nothing to do with — the
transactions it categorizes — are the accounts area's, and this module names none of them.

`state` is written as the enum's own value rather than as an integer, because the column is text
with a check over the two words (`spendle.categories.adapters.tables`), and a rule's conditions are
written exactly as the domain judged them: the trimming and the parsing happened in
`spendle.categories.domain.rules`, so what is stored is what a rule compares.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.categories.adapters import tables
from spendle.categories.domain.rules import Rule, RuleState, RuleTest


class SqlRules:
    """The household's rules, as the schema holds them (`CAT-R12`)."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, rule: Rule) -> None:
        """Write one rule, with the conditions it was made with (`CAT-R13`)."""
        await self._connection.execute(
            sa.insert(tables.category_rules).values(
                id=rule.id,
                household_id=rule.household_id,
                category_id=rule.category_id,
                priority=rule.priority,
                state=rule.state.value,
                description_test=None
                if rule.description_test is None
                else rule.description_test.value,
                description_value=rule.description_value,
                payee_test=None if rule.payee_test is None else rule.payee_test.value,
                payee_value=rule.payee_value,
                amount_min_minor=rule.amount_min_minor,
                amount_max_minor=rule.amount_max_minor,
                account_id=rule.account_id,
                created_at=rule.created_at,
            )
        )

    async def find_by_id(self, rule_id: str, *, household_id: str) -> Rule | None:
        """One rule of this household, or nothing (`IDN-R49`).

        The household is part of the lookup rather than a check afterwards, so another household's
        rule is never loaded: a row that was read and then refused is a row a later rule could still
        reach.
        """
        found = await self._connection.execute(
            sa.select(tables.category_rules).where(
                tables.category_rules.c.id == rule_id,
                tables.category_rules.c.household_id == household_id,
            )
        )
        row = found.mappings().first()
        return None if row is None else _rule(row)

    async def all_of_household(self, household_id: str) -> list[Rule]:
        """`CAT-R15`: every rule of the household, lowest priority first.

        Ordered by the priority rather than by anything a caller passes in, because the priority
        *is* the order rules are tried in, and then by the id so two reads of one household agree.
        """
        found = await self._connection.execute(
            sa.select(tables.category_rules)
            .where(tables.category_rules.c.household_id == household_id)
            .order_by(tables.category_rules.c.priority, tables.category_rules.c.id)
        )
        return [_rule(row) for row in found.mappings()]

    async def save_state(self, rule_id: str, state: RuleState) -> None:
        """`CAT-R12`: the state, and nothing else about the rule."""
        await self._connection.execute(
            sa.update(tables.category_rules)
            .where(tables.category_rules.c.id == rule_id)
            .values(state=RuleState(state).value)
        )

    async def save(self, rule: Rule) -> None:
        """`CAT-R19`'s "change": the facts a member saved, over the row that was already there.

        The statement names the columns a save may change rather than writing the whole record: the
        id and the household are what the row is looked up by, and the state and `created_at` are
        facts of the rule's own that `edited` did not touch. Writing them back unchanged would be a
        statement that could change them by accident.
        """
        await self._connection.execute(
            sa.update(tables.category_rules)
            .where(
                tables.category_rules.c.id == rule.id,
                tables.category_rules.c.household_id == rule.household_id,
            )
            .values(
                category_id=rule.category_id,
                priority=rule.priority,
                description_test=None
                if rule.description_test is None
                else rule.description_test.value,
                description_value=rule.description_value,
                payee_test=None if rule.payee_test is None else rule.payee_test.value,
                payee_value=rule.payee_value,
                amount_min_minor=rule.amount_min_minor,
                amount_max_minor=rule.amount_max_minor,
                account_id=rule.account_id,
            )
        )

    async def remove(self, rule_id: str) -> None:
        """`CAT-R19`: the row itself."""
        await self._connection.execute(
            sa.delete(tables.category_rules).where(tables.category_rules.c.id == rule_id)
        )


def _test(value: object) -> RuleTest | None:
    """A stored test as the domain's own, or nothing when the rule holds no such condition."""
    return None if value is None else RuleTest(str(value))


def _rule(row: RowMapping) -> Rule:
    """A rule as the domain holds one, from the row the database keeps."""
    return Rule(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        category_id=str(row["category_id"]),
        priority=int(row["priority"]),
        state=RuleState(str(row["state"])),
        created_at=row["created_at"],
        description_test=_test(row["description_test"]),
        description_value=None
        if row["description_value"] is None
        else str(row["description_value"]),
        payee_test=_test(row["payee_test"]),
        payee_value=None if row["payee_value"] is None else str(row["payee_value"]),
        amount_min_minor=(
            None if row["amount_min_minor"] is None else int(row["amount_min_minor"])
        ),
        amount_max_minor=(
            None if row["amount_max_minor"] is None else int(row["amount_max_minor"])
        ),
        account_id=None if row["account_id"] is None else str(row["account_id"]),
    )
