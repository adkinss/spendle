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
- the **transactions waiting for a category** (`CAT-R24`), those rows again: the queue is a read of
  them, and what crosses the port is the record `spendle.categories.domain.queue` names.
- the **transactions a month's figures are made of** (`CAT-R29`), which are those rows once more:
  the month's totals are this area's, and what crosses the port is the record
  `spendle.categories.domain.totals` is written over.
- the **tags a category's acts meet** (`TAG-R18` to `TAG-R20`), which are the tags area's rows
  (`013`): a delete moves the tags tied to the category, an application is skipped for a row
  carrying a tag tied elsewhere, and an undo takes off the tags the restored category does not tie.
  What crosses that port is plain values and one record neither area owns, and the three rules stay
  in the area that owns them — as `TAG-R15`'s and `TAG-R16`'s do behind the accounts area's port.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, runtime_checkable

from spendle.categories.domain.applications import AppliedChange
from spendle.categories.domain.categories import Category, CategoryColor
from spendle.categories.domain.rules import Rule, RuleState
from spendle.shared.domain.categorisation import (
    CategorisableRow,
    CategorySource,
    CountedTransaction,
    WaitingNarrowing,
    WaitingTransaction,
)
from spendle.shared.domain.exporting import AFile
from spendle.shared.domain.pagination import Page
from spendle.shared.domain.tagging import CarriedTag, RefusedTag
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.viewer import Viewer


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
class CategorisedBills(Protocol):
    """`CAT-R08`: the bills area's rows that name a category, counted and moved.

    A port of the same shape as `CategorisedRows` and for the same reason: a bill is the bills
    area's row (`BIL-R10`), so this area names neither its table nor its metadata, and the
    composition root hands in that area's own writer over this transaction's connection, so a move
    commits with the delete that needed it (`SPD-R26`). What crosses it is plain values — a category
    id, and the id it becomes or `None` for uncategorized — because a bill's category is optional
    (`BIL-R10`) and `CAT-R08` lets a bill move to nowhere.
    """

    async def count_bills(self, category_id: str) -> int:
        """How many bills name this category (`CAT-R08`)."""
        ...

    async def move_bills(self, category_id: str, *, to: str | None) -> int:
        """Every bill that names the category, moved to `to`, and how many moved."""
        ...


@runtime_checkable
class TiedTags(Protocol):
    """`TAG-R18` to `TAG-R20`: the tags a category's acts meet, crossed from the tags area.

    A port like `CategorisedRows`, and for the same reason: a tag is the tags area's row (`013`), so
    this area names neither its table nor its record, and the composition root hands in that area's
    own adapter (`spendle.tags.adapters.on_categories.SqlTiedTags`) over this transaction's own
    connection, so a move and the delete that needed it commit together (`SPD-R26`).

    What crosses it is plain values — a category id, the id it becomes or `None` for uncategorized,
    the ids of rows the caller has already read — and one record neither area owns,
    `spendle.shared.domain.tagging.CarriedTag`. The rules stay on the other side: which of a row's
    tags is tied to another category (`TAG-R19`) and which of them a category does not tie
    (`TAG-R20`) are the tags area's own, and `TAG-R18` is a move to a value the member chose.

    One port for the three of them, as `RuleTransactions` is one port for the reads and writes of
    slices 4.4 and 4.5: they are one area's rows, they are read and written in one act's own
    transaction, and a second port of the same shape under another name would be the same code.
    """

    async def move_tags(self, category_id: str, *, to: str | None) -> int:
        """`TAG-R18`: every tag tied to this category, tied to `to` instead, and how many moved.

        `to` is the delete's target, or `None` when that target is uncategorized — the one value
        that keeps every transaction's tags in scope, because a tag left tied to a category that is
        gone is in scope for nothing (`TAG-R04`, `TAG-R11`).
        """
        ...

    async def carrying_a_tag_of_another_category(
        self, *, transaction_ids: Sequence[str], category_id: str
    ) -> set[str]:
        """`TAG-R19`: which of these rows carry a tag tied to a category other than this one.

        The ids are the rows the caller has already read in the member's own scope (`CAT-R23`), so
        which accounts a member may read is not repeated here, exactly as it is not repeated by the
        port that read them.
        """
        ...

    async def remove_out_of_scope(
        self, *, transaction_id: str, category_id: str | None
    ) -> list[CarriedTag]:
        """`TAG-R20`: the tags this category does not tie, taken off, and which went.

        Called inside the undo's own transaction, after the category has been put back, so the
        removal is part of that one act (`CAT-R21`, `SPD-R26`) and the trail's account of it is what
        really went.
        """
        ...


@runtime_checkable
class ChosenRowsTags(Protocol):
    """`TAG-R23`: the tags the queue's press puts on one chosen row, crossed from the tags area.

    A port like `TiedTags` and for the same reason: a tag is the tags area's row (`013`), so this
    area names neither its table nor its record, and the composition root hands in that area's own
    adapter over this transaction's own connection — which is what makes the tag and the category
    the press sets one act, so a row whose tag is refused keeps no category (`CAT-R40`).

    **The refusal is a value rather than an exception.** The rules that refuse a tag are the tags
    area's own, and this area owns none of its errors to catch (`PLAN.md` section 3), so a refusal
    crosses as `spendle.shared.domain.tagging.RefusedTag` and the act raises its own error with the
    code and the sentence inside it. `TAG-R18` to `TAG-R20` never needed this: none of those three
    refuses anything — a move, a skip and a removal all have an answer.
    """

    async def add(
        self,
        *,
        transaction_id: str,
        tag_id: str,
        household_id: str,
        category_id: str | None,
        at: datetime,
    ) -> CarriedTag | RefusedTag:
        """`TAG-R09` to `TAG-R12`: one tag on this chosen row, or the refusal that says why not.

        `category_id` is the category the press leaves the row with, because the press sets it in
        the same act and a tag's scope is read against the category the row will be counted in
        (`TAG-R11`).
        """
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
        """`CAT-R12`, `CAT-R19`: the state, and nothing else about the rule.

        One column, and its own act, because pausing and resuming are one permission of `CAT-R19`'s
        rather than part of a rule's facts: a save never changes whether a rule is tried at all.
        """
        ...

    async def save(self, rule: Rule) -> None:
        """`CAT-R19`'s "change": the rule as it now stands, under the id it always had.

        The facts a save may change are `CAT-R12`'s category and priority and `CAT-R13`'s
        conditions, and nothing else: the id, the household, the state and the moment it was made
        are the row's own, and `edited` has already decided the rest.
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
class RuleTransactions(Protocol):
    """`CAT-R20`, `CAT-R23`: the transactions an application runs over, and the writes it makes.

    A port like `CategorisedRows`, and for the same reason: these are the accounts area's rows, so
    that area's own adapter is handed in by the composition root, over this transaction's own
    connection. What crosses it is a record neither area owns along with plain values — a category
    id, the member whose scope decides what is read, and how the category came to be set
    (`CAT-R36`).

    `CAT-R23` lives on the other side of this port on purpose: which accounts a member may read is
    `ACC-R09` and `ACC-R11`, that area's own rule, so the selection is made there rather than by a
    caller passing ids in.

    Slice 4.5's queue act reads and writes the same two things through this port — one row by its id
    in the member's own scope, and its two category columns — rather than declaring a second port
    for the same read and the same write under another name.
    """

    async def rows_of_the_accounts_the_member_may_read(
        self, *, household_id: str, member_id: str
    ) -> list[CategorisableRow]:
        """Every transaction of every account this member may read (`CAT-R23`, `ACC-R12`)."""
        ...

    async def accounts_the_member_may_read(self, *, household_id: str, member_id: str) -> int:
        """How many accounts that is, which is what a report names (`CAT-R23`)."""
        ...

    async def read_one(
        self, transaction_id: str, *, household_id: str, member_id: str
    ) -> CategorisableRow | None:
        """One transaction this member may read, or nothing (`CAT-R18`, `ACC-R12`)."""
        ...

    async def set_category(
        self, transaction_id: str, *, category_id: str | None, source: CategorySource | None
    ) -> None:
        """`CAT-R20`, `CAT-R21`: the category, and how it came to be set (`CAT-R36`)."""
        ...


@runtime_checkable
class WaitingTransactions(Protocol):
    """`CAT-R24`, `CAT-R26`, `CAT-R38`, `CAT-R39`: the rows, counted and read a page at a time.

    The accounts area's rows again, and that area's own adapter is what the composition root hands
    in, over this transaction's own connection. `CAT-R24`'s two halves live on the other side of the
    port: which accounts a member may read is `ACC-R09` and `ACC-R11`, that area's rule, and so is
    what "waiting" means for a row that carries a split (`ACC-R31`, `ACC-R33`) — the query selects
    the rows, and `spendle.categories.domain.queue` says what a row of the answer is.

    Three reads cross here since D39, and they are the transaction list's own three (`ACC-R35` to
    `ACC-R39`): how many rows wait in the scope, which is `CAT-R26`'s count and is no narrowing's to
    change, and one page of the rows a narrowing holds together with the total it holds (`CAT-R38`,
    `CAT-R39`). Both are SQL over the accounts area's own tables, because that is where a page of a
    long list belongs in this codebase and because the same list read whole and paged in Python
    would be the same mistake at a second address.
    """

    async def count_in_scope(self, *, household_id: str, member_id: str) -> int:
        """`CAT-R26`: how many transactions wait for a category in this member's scope."""
        ...

    async def a_page_of_waiting(
        self,
        *,
        household_id: str,
        member_id: str,
        narrowing: WaitingNarrowing,
        limit: int,
        offset: int,
    ) -> Page[WaitingTransaction]:
        """`CAT-R38`, `CAT-R39`: one page of the rows a narrowing holds, and the total it holds."""
        ...


@runtime_checkable
class CountedTransactions(Protocol):
    """`CAT-R29`, `CAT-R30`, `CAT-R32`: the month's rows a figure is made of, in a member's scope.

    The accounts area's rows once more, and that area's own adapter is what the composition root
    hands in, over this transaction's own connection. Two rules live on the other side of the port,
    because both are that area's: *which rows count at all* — a row whose delete is in force, a row
    marked "leave out of reports" and either half of a transfer are in no figure (`ACC-R20`,
    `ACC-R23`, `ACC-R28`), decided by the same
    `spendle.accounts.domain.reporting.counted_in_figures` the accounts area's own month figures are
    made of — and which accounts a member may read (`ACC-R09`, `ACC-R11`, through
    `spendle.accounts.adapters.scope`, which every read of a transaction is scoped by). What crosses
    it is the record neither area owns (`CountedTransaction`), and the one part of a member's scope
    a figure cannot be made of.
    """

    async def counted_in_the_month(
        self, *, household_id: str, member_id: str, month: YearMonth
    ) -> list[CountedTransaction]:
        """`CAT-R29`, `CAT-R30`: the month's rows a figure counts, each with its parts.

        Read in the household's own month (`SPD-R06`) and over exactly the accounts this member may
        read, so `CAT-R35`'s two members with the same access are read the same rows.
        """
        ...

    async def accounts_without_rows(self, *, household_id: str, member_id: str) -> list[str]:
        """`CAT-R32`: the part of this member's scope the figure could not be made of, by name.

        A linked account this member may read that holds no live transaction: nothing of it has been
        read, so its month is unknown rather than empty, and it is named rather than shown as nought
        (`SPD-R25`). A hand-made account holds exactly what a member entered, so it is not one of
        these, and an account the member may not read is not here either — not even as a part that
        is missing, because that would say a private account exists (`CAT-R35`, `ACC-R11`).
        """
        ...


@runtime_checkable
class Applications(Protocol):
    """`CAT-R20`, `CAT-R21`: what an application of a rule changed, stored so it can be undone.

    One row per transaction an application changed, all sharing the application's id: the undo reads
    them, puts each row back to the category it had, and marks them undone. The act itself is in the
    trail as well (`CAT-R20` records the rule and the count), but the trail is not this port's
    source: `IDN-R53` lets only an `ACTIVE` Owner read it, and undoing is not an Owner's act alone
    (`CAT-R19`).
    """

    async def add(self, changes: Sequence[AppliedChange]) -> None:
        """`CAT-R20`: the rows one application changed, as one write."""
        ...

    async def find_by_id(self, application_id: str, *, household_id: str) -> list[AppliedChange]:
        """One application's rows, or nothing when the id names no application of this household."""
        ...

    async def mark_undone(self, application_id: str, *, at: datetime) -> int:
        """`CAT-R21`: the instant, on every row of the application, and how many they were."""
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
    #: `CAT-R08`: the bills that name a category, counted and moved. The bills area's own writer,
    #: handed in like `categorised` and for the same reason — those rows are its table.
    billed: CategorisedBills
    accounts: Accounts
    #: `CAT-R20`, `CAT-R23`: the rows an application runs over and writes, and the record of what it
    #: changed. Both are handed in by the composition root; the store is this area's own.
    rule_transactions: RuleTransactions
    applications: Applications
    #: `CAT-R24`: the queue's own read, handed in the same way and for the same reason — the
    #: transactions are the accounts area's table, and the queue is a reading of them.
    waiting_transactions: WaitingTransactions
    #: `TAG-R18` to `TAG-R20`: the tags a category's acts meet, handed in by the composition root
    #: because a tag is the tags area's row (`013`) — the arrangement `billed` and `categorised`
    #: have.
    tied_tags: TiedTags
    #: `TAG-R23`: the tags the queue's press adds to one chosen row. The same area's rows again,
    #: over this transaction's own connection, so the tag and the category commit together.
    chosen_rows_tags: ChosenRowsTags
    #: `CAT-R29`: the rows a month's figures are made of, and the accounts it cannot be made of. The
    #: same table again, read once, so a figure and the rows behind it are one reading.
    counted_transactions: CountedTransactions
    audit: AuditTrail
    #: `OPS-R27`: the two files this area contributes to an export, read inside this transaction so
    #: that one export sees one database.
    exporting: Exporting


@runtime_checkable
class Exporting(Protocol):
    """`OPS-R27`: this area's two files, which are the household's and so are every member's.

    `CAT-R06` makes the categories and the rules one set per household that every member reads, so
    there is no member to scope these rows to: the viewer is handed over for the same reason every
    read here is scoped by a household, and no row is filtered.
    """

    async def the_files(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`OPS-R27`: the household's categories and its rules, each in its own order."""
        ...


@runtime_checkable
class Database(Protocol):
    """The database, as a series of transactions (`SPD-R26`)."""

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...
