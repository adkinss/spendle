"""The categories area's ports: what its acts need from outside itself (`PLAN.md` section 3).

A use case sees the store, the trail and two columns of another area's tables as protocols, so
nothing in `application` names a repository, a SQL file or a library. Two of them are satisfied by
another area's own adapter, handed in by the composition root, because the rows they write are that
area's:

- the **trail** every area appends its acts to (`IDN-R51`), which is the identity area's table;
- the **rows that name a category**, which are the accounts area's — a transaction's
  `category_id` and a split part's (`ACC-R18`, `ACC-R31`) — and which `CAT-R08` makes a delete move.
  What crosses that port is plain values: a category id, and the id it becomes or `None` for
  uncategorized. Neither area names the other's types, and neither reaches for the other's metadata.
- the **account a rule's condition may name** (`CAT-R13`), which is that area's table too: the
  answer is a yes or a no about an id, which is all the rule's own check needs.
"""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, runtime_checkable

from spendle.categories.domain.categories import Category, CategoryColor
from spendle.categories.domain.rules import Rule, RuleState


@runtime_checkable
class Categories(Protocol):
    """The household's categories, as the schema holds them (`CAT-R01`)."""

    async def add(self, category: Category) -> None:
        """Write one category."""
        ...

    async def find_by_id(self, category_id: str, *, household_id: str) -> Category | None:
        """One category of this household, or nothing (`CAT-R11`)."""
        ...

    async def all_of_household(self, household_id: str) -> list[Category]:
        """Every category of the household, by name (`CAT-R11`)."""
        ...

    async def save_name(self, category_id: str, name: str) -> None:
        """`CAT-R02`: the name, and nothing else about the category."""
        ...

    async def save_color(self, category_id: str, color: CategoryColor) -> None:
        """`CAT-R05`: the colour, and nothing else about the category."""
        ...

    async def count_rules(self, category_id: str) -> int:
        """How many rules name this category (`CAT-R08`, `CAT-R12`)."""
        ...

    async def move_rules(self, category_id: str, *, to: str) -> int:
        """`CAT-R08`: every rule that names the category, moved to `to`, and how many moved."""
        ...

    async def remove(self, category_id: str) -> None:
        """`CAT-R08`: the row itself, once nothing names it."""
        ...


@runtime_checkable
class CategorisedRows(Protocol):
    """`CAT-R08`: the accounts area's rows that name a category, counted and moved.

    A transaction and a split part are the accounts area's tables (`ACC-R18`, `ACC-R31`), so this
    area names neither of them: the composition root hands in that area's own writer, over this
    transaction's connection, so a move commits with the delete that needed it (`SPD-R26`).
    """

    async def count_transactions(self, category_id: str) -> int:
        """How many transactions name this category (`CAT-R08`)."""
        ...

    async def count_split_parts(self, category_id: str) -> int:
        """How many split parts name this category (`CAT-R08`)."""
        ...

    async def move_transactions(self, category_id: str, *, to: str | None) -> int:
        """Every transaction that names the category, moved to `to`, and how many moved."""
        ...

    async def move_split_parts(self, category_id: str, *, to: str) -> int:
        """Every split part that names the category, moved to `to`, and how many moved."""
        ...


@runtime_checkable
class Rules(Protocol):
    """The household's rules, as the schema holds them (`CAT-R12`, `CAT-R13`).

    One repository for the whole record, because a rule is read as a whole: the engine tests every
    condition it holds (`CAT-R13`), and the read that serves a screen orders them by priority
    (`CAT-R15`). Nothing here evaluates one — that is `spendle.categories.domain.rules`, which takes
    records the store has already read.
    """

    async def add(self, rule: Rule) -> None:
        """Write one rule, with the conditions it was made with."""
        ...

    async def find_by_id(self, rule_id: str, *, household_id: str) -> Rule | None:
        """One rule of this household, or nothing (`IDN-R49`)."""
        ...

    async def all_of_household(self, household_id: str) -> list[Rule]:
        """Every rule of the household, lowest priority first (`CAT-R15`)."""
        ...

    async def save_state(self, rule_id: str, state: RuleState) -> None:
        """`CAT-R12`: the state, and nothing else about the rule.

        One column, because pausing a rule is the only way a stored rule changes: `CAT-R13`'s
        conditions and `CAT-R12`'s priority are the rule, and a member who wants a different rule
        writes one.
        """
        ...

    async def remove(self, rule_id: str) -> None:
        """`CAT-R19`: the row itself."""
        ...


@runtime_checkable
class Accounts(Protocol):
    """The accounts area's rows this area reads: the account a rule's condition can name.

    A port like `CategorisedRows`, built on the caller's own connection by the composition root.
    What crosses it is a yes or no about an id, because that is all `CAT-R13` needs: whether the
    account a condition names is one of this household's, which is what keeps an id that names no
    account from reaching the table's key (`SPD-R27`).
    """

    async def holds(self, account_id: str, *, household_id: str) -> bool:
        """Whether this household holds an account with this id (`ACC-R12`)."""
        ...


@runtime_checkable
class AuditTrail(Protocol):
    """The one trail every act is appended to (`IDN-R51`, `CAT-R10`)."""

    async def record(
        self,
        *,
        id: str,
        household_id: str,
        acting_member_id: str | None,
        kind: str,
        at: datetime,
        details: Mapping[str, object],
    ) -> None:
        """Append one act, and nothing here changes or removes one (`IDN-R52`)."""
        ...


@runtime_checkable
class Repositories(Protocol):
    """Every repository one transaction hands over."""

    categories: Categories
    rules: Rules
    categorised: CategorisedRows
    accounts: Accounts
    audit: AuditTrail


@runtime_checkable
class Database(Protocol):
    """The database, as a series of transactions (`SPD-R26`)."""

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...
