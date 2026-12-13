"""The ports the accounts area needs, so its use cases name no repository and no driver.

Every one of these is what a use case needs and no more. A shape that is only ever read as a
whole — a balance snapshot, a transaction — is passed as the domain's own record, because that
is what the rule that reads it takes; everything a query asks for is a method here, so the SQL
lives in the adapters layer (`PLAN.md` section 3).

`AuditTrail` is a port like the rest, and the trail itself is not this area's table: the acts
of every area are appended to one trail (`IDN-R51`, and the note in `PLAN.md` about its
free-text kind), so an area writes through a port and never through another area's adapter.
Which writer that is, is decided where everything else is: the composition root.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import date, datetime
from typing import Protocol, runtime_checkable

from spendle.accounts.domain.accounts import Account, AccountStatus, Visibility
from spendle.accounts.domain.importing import CsvFile
from spendle.accounts.domain.listing import TransactionFilters
from spendle.accounts.domain.ofx import OfxElement
from spendle.accounts.domain.paid_through import PaidThroughDismissal, PaidThroughLink
from spendle.accounts.domain.snapshots import BalanceSnapshot
from spendle.accounts.domain.splits import SplitPart
from spendle.accounts.domain.transactions import Transaction
from spendle.accounts.domain.transfers import TransferDismissal, TransferLink
from spendle.shared.domain.exporting import AFile
from spendle.shared.domain.matching import MatchableRow
from spendle.shared.domain.money import Money
from spendle.shared.domain.tagging import CarriedTag
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.viewer import Viewer


@runtime_checkable
class Accounts(Protocol):
    """The accounts themselves."""

    async def add(self, account: Account) -> None:
        """Store an account. The name key is the schema's, generated from the name (`ACC-R03`)."""
        ...

    async def find_by_id(self, account_id: str, *, household_id: str) -> Account | None:
        """One account of this household, or nothing (`ACC-R12`).

        Scoped by the household, which is what `ACC-R12` is about: another household's account
        is not found rather than found and refused, so no rule after this one can reach it.
        """
        ...

    async def all_in(
        self, household_id: str, *, status: AccountStatus | None = None
    ) -> list[Account]:
        """The household's accounts, by name, all of them or only one status (`ACC-R06`)."""
        ...

    async def active_names(self, household_id: str) -> list[str]:
        """The names the household's *active* accounts hold, which is what `ACC-R03` compares."""
        ...

    async def archive(self, account_id: str) -> None:
        """`ACC-R06`: the status, and nothing else about the account."""
        ...

    async def save_visibility(self, account_id: str, visibility: Visibility) -> None:
        """`ACC-R04`: the visibility, and nothing else about the account.

        One column, like the archive, because the rule `ACC-R04` is about is who may see an
        account rather than what it holds: its name, its type, its owner and its balance are
        untouched.
        """
        ...

    async def save_name(self, account_id: str, name: str) -> None:
        """`ACC-R63`: the name, and nothing else about the account.

        One column, like the visibility, because `ACC-R63` is about what an account is called rather
        than about what it holds. The name key the schema generates from the name moves with it,
        which is what keeps `ACC-R03`'s case-insensitive uniqueness a property of the row as well as
        of the domain check.
        """
        ...

    async def remove(self, account_id: str) -> None:
        """`ACC-R07`: the row itself, which only an account with nothing behind it reaches."""
        ...

    async def count_transactions(self, account_id: str) -> int:
        """How many transactions the account holds, deleted ones included (`ACC-R06`).

        A deleted row is still a row the account holds, and `ACC-R06`'s history is the rows
        themselves: the undo of `ACC-R20` needs them, so they count here.
        """
        ...

    async def count_links(self, account_id: str) -> int:
        """How many links the account is an end of, by either end (`ACC-R08`, `ACC-R72`).

        Both kinds counted together, which is what `ACC-R08` asks for since 2026-12-12: a transfer's
        link and a paid-through pair block an archive or a delete alike, and a member is told one
        number rather than one per kind.
        """
        ...


@runtime_checkable
class BalanceSnapshots(Protocol):
    """A linked account's dated balances (`ACC-R14`)."""

    async def for_account(self, account_id: str) -> list[BalanceSnapshot]:
        """Every snapshot of one account, in whatever order the database hands them over.

        The order is not promised: which one counts is a rule about the dates they carry
        (`spendle.accounts.domain.snapshots`), not about how they arrived.
        """
        ...


@runtime_checkable
class Transactions(Protocol):
    """The rows behind a balance, the rows a reader or a writer reaches, and the list
    (`ACC-R15`).

    Slice 2.7 adds the list's three reads — the count, one page of the matches, and the
    month's rows — and they are here rather than in a port of their own because they are the
    same rows: the same household scope, the same account scoping and the same leaving-out of
    a deleted row (`ACC-R20`).
    """

    async def amounts_for(self, account_id: str) -> list[Money]:
        """The amounts of the account's live transactions, which `ACC-R15` sums.

        A row whose delete is still in force is not among them (`ACC-R20`, `ACC-R28`); a row
        left out of reports is, because it is only out of the figures for income and spending
        (`ACC-R23`).
        """
        ...

    async def all_for(self, account_id: str) -> list[Transaction]:
        """The account's live transactions, newest posted first (`ACC-R35`, `ACC-R20`)."""
        ...

    async def live_deposits_of_household(self, household_id: str) -> list[Transaction]:
        """`FCT-R32`: the household's live rows of money arriving, oldest first, each with its link.

        One of two household-wide reads this repository has, and the mirror of the expense one
        beside it: a row is a deposit when its amount is positive, which is the sign a pay is read
        by, and nought never reaches a transaction at all (`ACC-R19`, `ACC-R26`). The household
        rather than a member, because which rows a member may read is `ACC-R09`'s and `ACC-R11`'s
        rule and is applied where the read is served (`FCT-R37`).
        """
        ...

    async def find_by_id(
        self, transaction_id: str, *, household_id: str, deleted: bool = False
    ) -> Transaction | None:
        """One row of this household, live unless the undo asks for a deleted one (`ACC-R12`).

        Scoped by the household like every other read (`ACC-R12`), and scoped by the delete
        too: a deleted row is out of the list and out of the balance, so the one act that
        reaches it is the undo, and it is the one caller that passes `deleted=True`
        (`ACC-R20`).
        """
        ...

    async def store(self, row: Transaction) -> bool:
        """Write a row, unless one of its identity is already stored; say whether it was written.

        `ACC-R25`: a row is identified by its account and its source id when a source gave
        one, and otherwise by its account and its fingerprint, so a second sighting of either
        is the same row and this answers `False` rather than writing a second. A manual row
        carries neither, so there is nothing it can be a duplicate of and it is always
        written.
        """
        ...

    async def save(self, row: Transaction) -> None:
        """Write the columns an edit, a delete or an undo changes (`ACC-R20` to `ACC-R22`).

        What a source gave — the origin, the source id and the fingerprint — is not among
        them, which is `ACC-R21`'s rule at the write as well as in the shape a request can
        carry.
        """
        ...

    async def count(
        self,
        *,
        household_id: str,
        account_ids: Sequence[str],
        filters: TransactionFilters,
        carrying: Sequence[str] | None = None,
    ) -> int:
        """`ACC-R36`, `ACC-R37`: how many rows the filters match, over every page and no others.

        The count and the page are one clause read twice rather than two queries that might
        drift: a client is told how many pages there are, and `ACC-S33` asserts the two agree.
        `carrying` is the rows a tag names (`TAG-R22`), resolved by the caller because a tag is
        another area's row; nothing is narrowed when it is nothing.
        """
        ...

    async def a_page(
        self,
        *,
        household_id: str,
        account_ids: Sequence[str],
        filters: TransactionFilters,
        carrying: Sequence[str] | None = None,
        limit: int,
        offset: int,
    ) -> list[Transaction]:
        """`ACC-R35`: one page of the matches, newest posted first, each with its transfer link.

        `carrying` narrows the page to the rows a tag names (`TAG-R22`), the same way it narrows
        the count beside it, so a page and the count of pages are about one set of rows.
        """
        ...

    async def all_matching(
        self,
        *,
        household_id: str,
        account_ids: Sequence[str],
        filters: TransactionFilters,
        carrying: Sequence[str] | None = None,
    ) -> list[Transaction]:
        """`ACC-R54` with `ACC-R36`: every row the filters match, in the list's own order.

        The same clause the count and the page are read with and no page of its own, because
        an export is the whole match rather than a window on it: a file that held one page
        would be a file of twenty rows called the transactions a member may see (`ACC-S51`).
        """
        ...

    async def all_in_month(
        self, *, household_id: str, account_ids: Sequence[str], month: YearMonth
    ) -> list[Transaction]:
        """`ACC-R38`: the month's live rows, which the figures are made of (`ACC-R23`,
        `ACC-R28`).

        The rows rather than a sum, because the figures leave a flagged row and both halves of
        a transfer out and that is a rule about a row (`spendle.accounts.domain.reporting`),
        not about arithmetic a query could do. Each row carries the link it is an end of,
        which is how the figure knows it is a transfer.
        """
        ...

    async def live_rows_between(
        self, household_id: str, *, since: date, until: date
    ) -> list[Transaction]:
        """`INS-R17`, `INS-R20`: the household's live rows posted inside these two days, either
        in.

        The same rows `all_in_month` reads, over a span of days rather than a month, because
        the insights rules read this month to a day and three complete months to the same day
        (`INS-R17`) and a month is not a shape that can be asked for twice over. A row whose
        delete is still in force is not one of them (`ACC-R20`), and the link of `ACC-R27`
        comes back with each row the way every other read here gives it.
        """
        ...

    async def stored_by_fingerprint(
        self, *, account_id: str, fingerprints: Sequence[str]
    ) -> Mapping[str, Transaction]:
        """`ACC-R25`, `ACC-R46`: the rows the account already holds, by the fingerprint naming
        them.

        One read of the rows an import's own rows could collide with, so a preview can count
        the duplicates it would skip and a report can name the row each one already is,
        without a query for every row of a file. `store` remains the writer's own answer: this
        is what the *report* says, and the schema's unique index is what decides (`SPD-R17`).
        """
        ...

    async def stored_by_source_id(
        self, *, account_id: str, source_ids: Sequence[str]
    ) -> Mapping[str, Transaction]:
        """`ACC-R25`, `ACC-R50`: the account's own rows for these source ids, keyed by them.

        The other half of the same read, for the rows a source did give an id (`ACC-R49`'s
        `FITID`): an OFX file's rows are identified by their account and their source id, so a
        preview counts the duplicates of a second import and a report names the row each one
        already is — and a row whose source id is held is a duplicate whether or not its
        fingerprint is (`ACC-R46`).
        """
        ...


@runtime_checkable
class Transfers(Protocol):
    """The links between two rows, and the pairs a member has answered about (`ACC-R27`, `R30`)."""

    async def add(self, link: TransferLink) -> None:
        """`ACC-R27`: write one link, or refuse a pair one of whose rows is already an end.

        The refusal is the schema's own — the one-to-one trigger and the pair's unique index,
        both of the migration — because the rule's own check is a read, and a second writer
        can overtake a read. It raises `TransactionAlreadyLinked`, so `ACC-S26` is answered
        the same way whether the read saw the existing link or the write did.
        """
        ...

    async def find(self, link_id: str, *, household_id: str) -> TransferLink | None:
        """One link of this household, or nothing (`ACC-R11`, `ACC-R12`).

        Scoped by the household, like every other read of money data: a link is two
        transactions', and the household those rows belong to is the one the query asks for.
        """
        ...

    async def remove(self, link_id: str) -> None:
        """`ACC-R29`: the link's row, which is all a link is; the two transactions are untouched."""
        ...

    async def dismiss(self, dismissal: TransferDismissal) -> None:
        """`ACC-R30`: store one member's answer about one pair.

        The state is one row per pair: a second dismissal of a pair a member has already
        dismissed writes nothing, because the pair's own unique index is what holds one answer
        to one pair.
        """
        ...

    async def dismissed_pairs(self, household_id: str) -> set[frozenset[str]]:
        """`ACC-R30`: every pair of this household a member has dismissed, either way round.

        What the suggestion read leaves out, so a pair a member has answered about is not
        offered again — the whole point of storing a dismissal at all.
        """
        ...


@runtime_checkable
class PaidThrough(Protocol):
    """The purchase-and-funding links, and the pairs a member has answered about (`ACC-R72`, `R76`).

    The transfers' port said of the other kind of link, with one difference the schema itself makes:
    a pair's two ends have *roles* — the wallet's row is the purchase and the other is the funding —
    so a link is written with the two named rather than as an unordered pair.
    """

    async def add(self, link: PaidThroughLink) -> None:
        """`ACC-R72`: write one link, or refuse a pair one of whose rows is already an end.

        The refusal is the schema's own — the one-link trigger over both link tables and the pair's
        unique index, both of the migration — because the rule's own check is a read, and a second
        writer can overtake a read. It raises `TransactionAlreadyLinked`, so `ACC-S78` is answered
        the same way whether the read saw the existing link or the write did.
        """
        ...

    async def find(self, link_id: str, *, household_id: str) -> PaidThroughLink | None:
        """One link of this household, or nothing (`ACC-R11`, `ACC-R12`).

        Scoped by the household, like every other read of money data: a link is two transactions',
        and the household those rows belong to is the one the query asks for.
        """
        ...

    async def remove(self, link_id: str) -> None:
        """`ACC-R75`: the link's row, which is all a link is; the two transactions are untouched."""
        ...

    async def dismiss(self, dismissal: PaidThroughDismissal) -> None:
        """`ACC-R76`: store one member's answer about one pair.

        The state is one row per pair: a second dismissal of a pair a member has already dismissed
        writes nothing, because the pair's own unique index is what holds one answer to one pair.
        """
        ...

    async def dismissed_pairs(self, household_id: str) -> set[frozenset[str]]:
        """`ACC-R76`: every pair of this household a member has dismissed, either way round."""
        ...


@runtime_checkable
class Splits(Protocol):
    """The parts of a transaction (`ACC-R31` to `ACC-R34`)."""

    async def all_for(self, transaction_id: str) -> list[SplitPart]:
        """`ACC-R31`: one transaction's parts, in the one order two reads of them agree on.

        A part carries neither a creation time nor a position in the schema, so the order is
        the read's own — the amount and then the id — and it is stable rather than meaningful:
        the spec asks for the parts of a split and says nothing about their order.
        """
        ...

    async def all_for_many(
        self, transaction_ids: Sequence[str]
    ) -> dict[str, tuple[SplitPart, ...]]:
        """`ACC-R31`, `INS-R17`: the parts of these transactions, keyed by the row each belongs
        to.

        One read rather than one per row, which is the shape every read of a set has here: a
        span of a household's rows is one query whether it holds two of them or twenty
        thousand (`SPD-R33`). A row with no parts is absent from the answer rather than
        present with nothing in it, so a caller cannot tell a read that found no parts from a
        read that was never made.
        """
        ...

    async def replace(self, *, whole: Transaction, parts: Sequence[SplitPart]) -> None:
        """`ACC-R31`, `ACC-R32`: these parts stand and no others, or nothing changes at all.

        The schema's own check is deferred to the commit, so this is the write that has to
        bring it forward and translate its refusal: a set of parts that breaks `ACC-R31`,
        `ACC-R32` or `R33` arrives as the rule's own refusal rather than as a failure at the
        end of the transaction.
        """
        ...

    async def remove_all(self, transaction_id: str) -> int:
        """`ACC-R33` with `SPD-R28`: every part of one row, and how many there were.

        The count is what the caller needs: giving up a split a row does not have is not an
        act, and the trail of `SPD-R28` records acts.
        """
        ...


@runtime_checkable
class TransactionTags(Protocol):
    """`TAG-R09` to `TAG-R17`, `ACC-R67` to `ACC-R70`: the tags one transaction carries.

    A port of this area's, satisfied by the tags area's own adapter
    (`spendle.tags.adapters.on_transactions.SqlTransactionTags`) over this transaction's own
    connection, so a tag and the act that put it there commit together (`SPD-R26`) — the
    arrangement `RuleCategories` and `BillMatching` already have. Every rule is the tags area's:
    which tags are in scope for a row (`TAG-R11`), that a row carries each at most once
    (`TAG-R12`) and at most twenty of them (`TAG-R09`), and which of them a category it is left
    with does not tie (`TAG-R15`, `TAG-R16`). Nothing here decides one of those, and the refusals
    are the tags area's own.

    What crosses is `spendle.shared.domain.tagging.CarriedTag` — an id, a name and a colour — so a
    screen has one shape to draw a pill with (`TAG-R04`, `SPD-R34`) and the scope the rules turn
    on never leaves the area that owns it.
    """

    async def carried_by(self, transaction_id: str) -> list[CarriedTag]:
        """`TAG-R09`, `TAG-R17`: the tags this row carries, in the order they were added."""
        ...

    async def carrying(self, tag_id: str) -> list[str]:
        """`TAG-R22`: the ids of the transactions that carry this tag, and none when nothing does.

        The read behind the list's tag filter, and it is here rather than in this area's own query
        because a tag is the tags area's row: the accounts area may not name `transaction_tags`
        (`PLAN.md` section 3), so the list resolves the filter's word to these rows and is narrowed
        by them.
        """
        ...

    async def offered_to(
        self, *, household_id: str, category_id: str | None, carried: Sequence[str]
    ) -> list[CarriedTag]:
        """`TAG-R13`: the tags in scope for this row that it does not already carry, by name.

        The ids the row already carries are passed in rather than read again, because the caller
        that offers a picker has just read them (`TAG-R13` is one read of a row and one of a
        household's tags).
        """
        ...

    async def coming_off(self, *, transaction_id: str, category_id: str | None) -> list[CarriedTag]:
        """`TAG-R15`: the tags this row would lose if this were its category, and nothing written.

        The read a member answers a confirmation from (`TAG-S19`, `ACC-S69`), so what it answers is
        what the act will do rather than a prediction of it.
        """
        ...

    async def add(
        self,
        *,
        transaction_id: str,
        tag_id: str,
        household_id: str,
        category_id: str | None,
        at: datetime,
    ) -> CarriedTag:
        """`TAG-R09`, `TAG-R11`, `TAG-R12`: one tag on this row, and the tags area's refusals.

        The category is the row's own at this moment, because that is what the scope rule is read
        against; the household is the viewer's, so a tag of another household is refused as absent
        (`SPD-R11`).
        """
        ...

    async def remove(
        self, *, transaction_id: str, tag_id: str, household_id: str
    ) -> CarriedTag | None:
        """`TAG-R10`, `TAG-R11`: one tag off this row, or nothing when it did not carry it."""
        ...

    async def remove_out_of_scope(
        self, *, transaction_id: str, category_id: str | None
    ) -> list[CarriedTag]:
        """`TAG-R15`, `TAG-R16`: the tags this category does not tie, taken off, and which went.

        Called inside the act that changed or cleared the category, so the removal is part of that
        act's one commit (`SPD-R26`) and the trail's account of it is what really went.
        """
        ...


@runtime_checkable
class Grants(Protocol):
    """The members one account has been opened to (`ACC-R10`)."""

    async def add(self, *, account_id: str, member_id: str, at: datetime) -> None:
        """Write one grant, or refuse a member id that names nobody (`ACC-R10`)."""
        ...

    async def remove(self, *, account_id: str, member_id: str) -> bool:
        """Take one grant away, and say whether there was one (`ACC-R10`)."""
        ...

    async def members_with_access(self, account_id: str) -> list[str]:
        """The members this account has been granted to (`ACC-R09`)."""
        ...

    async def by_account(self, household_id: str) -> Mapping[str, list[str]]:
        """Every grant of the household, keyed by account, so a list is filtered in one read."""
        ...


@runtime_checkable
class RuleCategories(Protocol):
    """`CAT-R16`: the category a household's rules give a transaction that carries none.

    A port of this area's, satisfied by the categories area's own adapter
    (`spendle.categories.adapters.choosing.SqlRuleCategories`), handed in by the composition
    root over this transaction's own connection — so the category a rule gives a row commits
    with the row, and this area names no rule, no condition and none of that area's tables.
    What crosses the port are plain values: the transaction's own five facts in, a category id
    or nothing out.

    Asking is this area's rule rather than the port's (`CAT-R16`): a row that already carries
    a category is not put to the engine at all, because a rule never overwrites what a member
    set (`CAT-R17`). A caller that has a category passes it and this is never consulted.
    """

    async def category_for(
        self,
        *,
        household_id: str,
        account_id: str,
        description: str,
        amount: Money,
        payee: str | None = None,
    ) -> str | None:
        """`CAT-R15`: the first matching rule's category, or nothing at all.

        Nothing is the answer for a household with no rules, for a transaction no rule
        matches, and for one every matching rule has been paused away from: the three states
        `CAT-R24`'s queue shows rather than a category.
        """
        ...


@runtime_checkable
class BillMatching(Protocol):
    """`BIL-R22`, `BIL-R25`: the dates of the household's bills a stored row may have paid.

    A port of this area's, satisfied by the bills area's own adapter
    (`spendle.bills.adapters.matching.SqlBillMatching`) over this transaction's own
    connection, so the payment a row makes commits with the row (`SPD-R26`) — exactly as
    `RuleCategories` is satisfied by the categories area for the category a rule gives a row.
    What crosses it is the record `spendle.shared.domain.matching` names: the account, the
    day, the amount, the merchant `ACC-R24` makes and `ACC-R23`'s flag, which are the facts a
    match is read from.

    Nothing here decides a match — the bills area's own domain does — and nothing comes back:
    what a payment changes is a bill's date, which is that area's row rather than this one's.
    """

    async def match(self, rows: Sequence[MatchableRow], *, household_id: str) -> None:
        """`BIL-R22`: pay whatever these rows pay, and change nothing about them (`BIL-R28`)."""
        ...


@runtime_checkable
class ReportedNames(Protocol):
    """`ACC-R64`, `SYN-R14`: the name a connection reported for the account it feeds.

    A port of this area's, satisfied by the sync area's own adapter
    (`spendle.sync.adapters.reported.SqlReportedNames`) and handed in by the composition root over
    this transaction's own connection — the arrangement `RuleCategories` and `BillMatching` already
    have. The reported names are the sync area's rows (`003`), so this area may not read them; what
    crosses the port is plain values rather than this area's own record, a link being the two
    strings that name it, `(connection_id, source_account_id)`, for the reason `RuleCategories`
    passes five plain facts: a module of one area may not name another area's domain, and the sync
    area may not import this one's (`tests/unit/test_layering.py`).
    """

    async def reported_names(
        self, links: Sequence[tuple[str, str]]
    ) -> Mapping[tuple[str, str], str]:
        """The name the source reported for each of these links, for the ones it has reported.

        A link the source has never reported is absent from the answer rather than present with
        nothing in it, so a caller cannot tell a report that was never made from one that carried no
        name — the shape `Splits.all_for_many` already has. One read for the whole set, because a
        list of accounts is one query here as it is everywhere (`SPD-R33`).
        """
        ...


@runtime_checkable
class TheInsightsRun(Protocol):
    """`INS-R09`: the engine run this area asks for after a file of its own has been stored.

    A port of this area's, satisfied by the insights area's run through
    `spendle.insights.adapters.after_an_import` — the arrangement `BillMatching` above already has,
    of one area demanding a fact and the area that owns what answers it satisfying the demand. It
    answers nothing, because this area's own answer is its `ImportedFile` and a finding is no fact
    about a file, and it is handed nothing, because a run resolves the household itself (`IDN-R04`).

    **It is asked after this act's transaction, not inside it.** The engine reads the rows the
    import has just written, through a transaction of its own, and a second transaction cannot see
    rows the first has not committed: a call made inside the import's block would read the
    household's old data and `INS-S09`'s "any new finding is present" would be false. So the two
    imports ask it once the file's rows are committed (`SPD-R26`), and only where the file was
    stored — an import that was refused (`ACC-R45`) raised before anything was written.
    """

    async def __call__(self) -> None:
        """`INS-R09`: run the engine over the household's data as it now stands."""
        ...


@runtime_checkable
class AuditTrail(Protocol):
    """The one trail every act is appended to (`IDN-R51`, `ACC-R07`)."""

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
class Exporting(Protocol):
    """`OPS-R27`, `OPS-R28`: this area's five files, scoped to one member (`ACC-R09`, `ACC-R11`).

    The scope is this area's own rule and it is answered here rather than by the caller: an export
    is a read of these tables, and two copies of a visibility rule are two chances to disagree about
    who may see what (`spendle.accounts.adapters.scope` keeps the one function for the same reason).
    """

    async def the_files(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`OPS-R27`: the accounts, snapshots, transactions, splits and links they may read."""
        ...


@runtime_checkable
class Repositories(Protocol):
    """Every repository one transaction hands over."""

    accounts: Accounts
    grants: Grants
    transactions: Transactions
    transfers: Transfers
    #: `ACC-R72`, `ACC-R76`: the purchases paid through a wallet, and the pairs a member has
    #: answered about. Beside `transfers` because the two are the two kinds of link one row may be
    #: an end of, and `ACC-R73`'s rule reads both.
    paid_through: PaidThrough
    splits: Splits
    snapshots: BalanceSnapshots
    rules: RuleCategories
    #: `ACC-R67` to `ACC-R70`: the tags one transaction carries, and the acts on them. Handed in by
    #: the composition root because a tag is the tags area's row (`013`), and read and written
    #: inside this transaction so a tag and the act that put it there commit together (`SPD-R26`).
    transaction_tags: TransactionTags
    #: `BIL-R25`: the dates a row just stored may have paid. Handed in by the composition root
    #: because the bills are that area's rows, and run inside this transaction so that a row and
    #: the date it paid commit together (`SPD-R26`).
    bill_matching: BillMatching
    #: `ACC-R64`: the name a connection reported for a linked account. Handed in by the composition
    #: root because the reported accounts are the sync area's rows (`003`), and read inside this
    #: transaction so an account and the name it is shown with come back from one consistent read.
    reported_names: ReportedNames
    audit: AuditTrail
    #: `OPS-R27`, `OPS-R28`: the five files this area contributes to an export, read inside this
    #: transaction so one export sees one database rather than five reads that could interleave.
    exporting: Exporting


@runtime_checkable
class CsvFiles(Protocol):
    """The files a member imports, read whole (`ACC-R39`, `ACC-R45`).

    A port rather than a function the use cases import, because `PLAN.md` section 3 puts a
    file reader in the adapters layer and the layering rule keeps `application` away from it.
    What crosses the port is the domain's own shape — a header and rows, each with the line it
    was read from — so the reader decides nothing and the mapping's rules stay in one place.
    """

    def read(self, content: bytes) -> CsvFile:
        """`ACC-R39`, `ACC-R45`: the file's header and rows, or a refusal of a file that stops.

        A file that cannot be read to its end is refused here rather than half-answered, which
        is what makes `ACC-R45`'s "nothing from it was stored" true rather than lucky.
        """
        ...


@runtime_checkable
class OfxFiles(Protocol):
    """The OFX and QFX files a member imports, read whole (`ACC-R49`, `ACC-R52`).

    A port like `CsvFiles`, and for the same reason: `PLAN.md` section 3 puts a file reader in
    the adapters layer. What crosses it is the file's own elements — the domain's `OfxElement`
    — so the reader decides nothing about which tag is an account, a currency or a
    transaction.
    """

    def read(self, content: bytes) -> tuple[OfxElement, ...]:
        """`ACC-R49`, `ACC-R52`: the file's own elements, or the refusal of a file that is not
        one.

        A file that is malformed, or that does not announce itself as an OFX file, is refused
        here rather than half-answered, which is what makes `ACC-R52`'s "nothing was stored"
        true rather than lucky.
        """
        ...


@runtime_checkable
class CsvWriter(Protocol):
    """A file written down: the rows of `ACC-R54`, as the bytes a browser saves.

    A port like the two readers, and for the same reason: `PLAN.md` section 3 puts the `csv`
    module in the adapters layer. What crosses it is text — the domain decided which columns
    there are and what each field says (`spendle.accounts.domain.exporting`) — so the writer
    decides nothing about a transaction, and nothing here can disagree with what the domain
    wrote down.
    """

    def write(self, rows: Sequence[Sequence[str]]) -> bytes:
        """`ACC-R55`: the rows as a file's bytes, the header row first and every value text."""
        ...


@runtime_checkable
class Database(Protocol):
    """The database, as a series of transactions (`SPD-R26`)."""

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...
