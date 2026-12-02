"""The bills area's ports: what its acts need from outside itself (`PLAN.md` section 3).

A use case sees the store, the trail and two of another area's tables as protocols, so nothing in
`application` names a repository, a SQL file or a library. Two of them are satisfied by another
area's own adapter, handed in by the composition root, because the rows they read are that area's:

- the **recurring rows** detection groups (`BIL-R01`), which are the accounts area's
  `transactions`: what crosses the port is the record `spendle.shared.domain.recurrence` names,
  and the selection is the household's own — detection is a computation over what is stored
  (`BIL-R09`), so it is the same answer whoever runs it, and the scope a *read* selects in is
  slice 5.6's (`BIL-R36`);
- the **income categories** (`BIL-R06`), which are `CAT-R01`'s kind in the categories area's
  table: what crosses the port is a set of ids, because that is what the mark the bills area's own
  domain makes needs. It is the same shape as `spendle.categories.application.ports.Accounts`,
  which asks the accounts area a yes or a no about an id for the same reason;
- the **trail** every area appends its acts to (`IDN-R51`), which is the identity area's table.

The four repositories that are this area's own tables are built here rather than handed in.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, runtime_checkable

from spendle.bills.domain.bills import Bill
from spendle.bills.domain.candidates import StoredCandidate
from spendle.bills.domain.dismissals import Dismissal
from spendle.bills.domain.occurrences import Occurrence
from spendle.shared.domain.recurrence import RecurringRow


@runtime_checkable
class Bills(Protocol):
    """The household's bills, as the schema holds them (`BIL-R10`)."""

    async def add(self, bill: Bill) -> None:
        """Write one bill, with the candidate it came from when it came from one."""
        ...

    async def find_by_id(self, bill_id: str, *, household_id: str) -> Bill | None:
        """One bill of this household, or nothing (`IDN-R49`)."""
        ...

    async def find_by_candidate(self, candidate_id: str, *, household_id: str) -> Bill | None:
        """The bill a candidate became, or nothing (`BIL-R10`, `BIL-R11`).

        Confirming a candidate twice and dismissing one a bill came from are both answered by this
        lookup, so the candidate a bill names is never removed underneath the bill.
        """
        ...

    async def all_of_household(self, household_id: str) -> list[Bill]:
        """Every bill of the household (`BIL-R19`'s list, and slice 5.6's scope over it)."""
        ...

    async def save(self, bill: Bill) -> None:
        """`BIL-R19`: the bill as it now stands, under the id it always had."""
        ...


@runtime_checkable
class Candidates(Protocol):
    """The candidates detection has stored (`BIL-R07`, `BIL-R11`)."""

    async def store(self, candidate: StoredCandidate) -> StoredCandidate:
        """`BIL-R07`: the row for this merchant, account and cadence, written however often it runs.

        The write is the store's own act, and it is what makes a repeated run leave one row: the
        id, the household and `first_seen_at` of a row that is already there are kept, and the
        facts a run finds — the amount, the day, the count and the last date and instant — are
        written again. The answer is the row as it now stands, so a caller can say which candidate
        it has either way.
        """
        ...

    async def find_by_id(self, candidate_id: str, *, household_id: str) -> StoredCandidate | None:
        """One candidate of this household, or nothing (`BIL-R11`)."""
        ...

    async def all_of_household(self, household_id: str) -> list[StoredCandidate]:
        """Every candidate the household holds, by merchant and then id (`BIL-R07`)."""
        ...

    async def remove(self, candidate_id: str) -> None:
        """`BIL-R11`: the row a member answered, which is a proposal dismissed rather than kept."""
        ...


@runtime_checkable
class Occurrences(Protocol):
    """The dates a bill falls due on (`BIL-R16` to `BIL-R20`)."""

    async def write(self, occurrences: Sequence[Occurrence]) -> None:
        """`BIL-R16`: the whole schedule of a bill new to the household, as one act.

        Called where a bill is first written — a confirmation and a bill a member made — so the
        rows of a schedule arrive with the bill they belong to and not a moment later (`SPD-R26`).
        """
        ...

    async def all_of_bill(self, bill_id: str) -> list[Occurrence]:
        """One bill's occurrences, by date, which is what a read and a recomputation both need."""
        ...

    async def replace_the_open(self, bill_id: str, occurrences: Sequence[Occurrence]) -> None:
        """`BIL-R19`, `BIL-R20`: the bill's open rows go, and these take their place.

        The settled ones — paid and skipped — are left exactly as they are, which is the whole of
        `BIL-R20`, and the two halves are one statement pair so that a recomputation that failed
        would not have removed the rows it was about to write again.
        """
        ...


@runtime_checkable
class Dismissals(Protocol):
    """The dismissals recorded against a merchant, an account and a cadence (`BIL-R11`)."""

    async def record(self, dismissal: Dismissal) -> None:
        """`BIL-R11`: the dismissal, one row per key, moving the row of one already recorded.

        A member who dismisses a group that was dismissed and restored before dismisses it again,
        and the record is the same row with the new act's instants on it — the trail keeps every
        act (`BIL-R38`), and "is this group away?" stays one row's answer.
        """
        ...

    async def find_by_id(self, dismissal_id: str, *, household_id: str) -> Dismissal | None:
        """One dismissal of this household, or nothing (`BIL-R12`)."""
        ...

    async def all_of_household(self, household_id: str) -> list[Dismissal]:
        """Every dismissal the household holds, which is what a run reads its keys from."""
        ...

    async def save(self, dismissal: Dismissal) -> None:
        """`BIL-R12`: the record with the member's restore on it."""
        ...


@runtime_checkable
class RecurringTransactions(Protocol):
    """`BIL-R01`: the rows detection groups, as the accounts area reads them.

    A port satisfied by another area's own adapter for the same reason `IncomeCategories` is: a
    transaction is the accounts area's table (`ACC-R18`), so this area names none of it. What
    crosses is the record `spendle.shared.domain.recurrence` names — the facts a group is keyed
    and spaced by, the category, and the two flags `BIL-R08` is about.
    """

    async def rows_of_household(self, household_id: str) -> list[RecurringRow]:
        """`BIL-R01`: every live expense row of the household, whatever account it sits on.

        The household's rows rather than a member's: detection is one computation over what is
        stored (`BIL-R07`, `BIL-R09`), so two members' runs cannot disagree about a group — and
        the scope a *read* is limited to is slice 5.6's (`BIL-R36`).
        """
        ...


@runtime_checkable
class IncomeCategories(Protocol):
    """`BIL-R06`: which of the household's categories are the income kind's.

    The categories area's own answer about its own column (`CAT-R01`), read through this port so
    the mark a group is refused by is made in this area's domain
    (`spendle.bills.domain.detection.with_the_income_mark`) from the ids, rather than by a second
    reading of what "income" means written into a query.
    """

    async def income_category_ids(self, *, household_id: str) -> frozenset[str]:
        """The ids of the household's `INCOME` categories (`CAT-R01`, `CAT-R03`)."""
        ...


@runtime_checkable
class AuditTrail(Protocol):
    """The one trail every act is appended to (`IDN-R51`, `BIL-R38`)."""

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

    bills: Bills
    candidates: Candidates
    dismissals: Dismissals
    #: `BIL-R16`: this area's other table, the dates a bill falls due on.
    occurrences: Occurrences
    #: `BIL-R01`: the rows detection groups, handed in by the composition root because they are
    #: the accounts area's table, and read once per run.
    recurring: RecurringTransactions
    #: `BIL-R06`: the ids of the household's income categories, handed in the same way and for the
    #: same reason — the kind is the categories area's column.
    income_categories: IncomeCategories
    audit: AuditTrail


@runtime_checkable
class Database(Protocol):
    """The database, as a series of transactions (`SPD-R26`)."""

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...
