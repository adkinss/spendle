"""The category a household's rules give a transaction that carries none (`CAT-R15`, `CAT-R16`).

Two areas ask this question — the accounts area when a member or a file makes a row, and the sync
area when a source's answer makes one — and each declares the port in its own
`application/ports.py`. This is the one implementation both are handed by the composition root,
exactly as `SqlSyncedRows` and `SqlLinkedAccounts` are handed to a sync: it is built on the
caller's own connection, so the category a rule gives a transaction commits with the row that
transaction is.

Nothing here decides a rule: `spendle.categories.domain.rules.matching_rule` does, and this module
reads the household's rules with the store's own read (`SqlRules.all_of_household`). What crosses
the ports is plain values both ways — five facts of a transaction in, a category id or nothing out
— so neither area names the other's records (`PLAN.md` section 3).
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.categories.adapters.rules import SqlRules
from spendle.categories.domain.rules import Candidate, matching_rule
from spendle.shared.domain.money import Money


class SqlRuleCategories:
    """`CAT-R16`: what a rule gives a transaction that has no category at this moment."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._rules = SqlRules(connection)

    async def category_for(
        self,
        *,
        household_id: str,
        account_id: str,
        description: str,
        amount: Money,
        payee: str | None = None,
    ) -> str | None:
        """The category the first matching rule assigns, or nothing at all (`CAT-R15`).

        Nothing is the answer for a household with no rules, for a transaction no rule matches, and
        for a household whose matching rules are all paused — the three states a screen shows as
        "to review" rather than as a category, which is `CAT-R24`'s queue and not this port's.
        """
        candidate = Candidate(
            account_id=account_id,
            description=description,
            amount_minor=amount.minor_units,
            payee=payee,
        )
        found = matching_rule(await self._rules.all_of_household(household_id), candidate)
        return None if found is None else found.category_id
