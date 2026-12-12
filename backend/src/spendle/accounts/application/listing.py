"""The list, one page at a time, and the month it adds up to: `ACC-S32` to `S36`.

`ACC-R35` to `ACC-R38` over the ports of this package. The list is three reads that have to agree: a
count over every match, one page of them, and the month's rows for the figures. They agree because
they are composed here rather than by a caller — the same account scope, the same filters and the
same month — and because `ACC-R36`'s count and `ACC-R35`'s page are one clause in the adapter, read
twice.

Three decisions are the slice's rather than the spec's, and each is in its note:

- **The month's figures cover the month, not the list's own filters.** `ACC-R38` asks them to agree
  with "the same month's dashboard figure", and the dashboard has no filters: a total narrowed by a
  text search or an amount range would be a different figure for the same month and viewer, which
  is the disagreement `SPD-R36` exists to prevent. A filtered list still reports the month's own
  income, spending and net over the accounts the viewer may see.
- **A viewer with no account to see is answered, not read for.** The count, the page and the month
  are all empty when the visible set is empty, and no query is made at all: `ACC-R37` says every
  figure covers exactly what the viewer may see, and what such a viewer may see is nothing.
- **A filter by an account is read as every other read of one is.** `readable_account` refuses an
  account the viewer may not see, so the filter is `ACC-R12`'s refusal rather than a list that
  quietly holds nothing, and the scope is the one account the request named.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.accounts.application.accounts import readable_account
from spendle.accounts.application.ports import Database, Repositories
from spendle.accounts.domain.listing import (
    Page,
    TransactionFilters,
    the_month_it_totals,
)
from spendle.accounts.domain.reporting import MonthFigures, month_figures
from spendle.accounts.domain.transactions import Transaction
from spendle.accounts.domain.visibility import visible_accounts
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.pagination import offset_for, pages_for
from spendle.shared.domain.timezone import YearMonth, current_year_month
from spendle.shared.domain.viewer import Viewer


@dataclass(frozen=True)
class TransactionList:
    """`ACC-R35` to `ACC-R38`: one page, the count over every page, and the month's figures.

    `month` is nothing when the request named an explicit range, because `ACC-R38`'s total is a
    month's and a range has not named one (`spendle.accounts.domain.listing.the_month_it_totals`).
    """

    rows: list[Transaction]
    page: Page
    total: int
    month: MonthFigures | None


async def visible_account_ids(repositories: Repositories, *, viewer: Viewer) -> list[str]:
    """`ACC-R09`, `ACC-R37`: the accounts this viewer may see, as the ids a query is scoped by.

    One place decides it, so the count, the page and the month's figures cannot each decide a little
    differently — which is what `ACC-R37` asks of a list that returns three figures at once.
    """
    held = visible_accounts(
        await repositories.accounts.all_in(viewer.household_id),
        viewer_member_id=viewer.member_id,
        grants_by_account=await repositories.grants.by_account(viewer.household_id),
    )
    return [one.id for one in held]


async def the_accounts_it_covers(
    repositories: Repositories, *, viewer: Viewer, filters: TransactionFilters
) -> list[str]:
    """`ACC-R36` with `ACC-R12`: the accounts the list is read over, one named or every visible one.

    A request that filters by an account is asking about one account, and asking about one the
    viewer may not see is answered the way every other read of an account is answered — as if it
    were not there. A request that names none covers every account the viewer may see, archived ones
    included, because `ACC-R06` keeps an archived account's history.
    """
    if filters.account_id is None:
        return await visible_account_ids(repositories, viewer=viewer)
    account = await readable_account(repositories, viewer=viewer, account_id=filters.account_id)
    return [account.id]


async def the_rows_a_tag_names(
    repositories: Repositories, *, filters: TransactionFilters
) -> list[str] | None:
    """`TAG-R22` with `ACC-R36`: the rows the list's tag filter names, or nothing when it names
    none.

    A tag is the tags area's row, so a query of this area's may not name it (`PLAN.md` section 3):
    the word is resolved to the rows that carry it, through this area's own port, and the list's
    clause is narrowed by those. Nothing to narrow is not the same as narrowing to nothing, so a
    request that names no tag answers `None` rather than an empty list.
    """
    if filters.tag_id is None:
        return None
    return await repositories.transaction_tags.carrying(filters.tag_id)


async def the_month_figures(
    repositories: Repositories, *, viewer: Viewer, account_ids: list[str], month: YearMonth
) -> MonthFigures:
    """`ACC-R38`: the month's income, spending and net, made of the rows themselves.

    The rows are read and the figure is summed from them (`ACC-R23`, `ACC-R28` decide which rows
    count), so the total and the rows a client can see are the same facts rather than two
    computations that might drift (`SPD-R01`, `SPD-R36`).
    """
    if not account_ids:
        return month_figures([], month=month)
    held = await repositories.transactions.all_in_month(
        household_id=viewer.household_id, account_ids=account_ids, month=month
    )
    return month_figures(held, month=month)


class ReadTransactions:
    """`ACC-S32` to `S36`: the list, one page at a time, with the month's figures beside it."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, filters: TransactionFilters) -> TransactionList:
        """`ACC-R35` to `ACC-R38`: the page, the count, and the month over the viewer's accounts."""
        async with self._database.repositories() as repositories:
            account_ids = await the_accounts_it_covers(repositories, viewer=viewer, filters=filters)
            total, rows = await self._a_page_of(
                repositories, viewer=viewer, account_ids=account_ids, filters=filters
            )
            month = the_month_it_totals(
                filters, current=current_year_month(self._clock, viewer.time_zone)
            )
            figures = (
                None
                if month is None
                else await the_month_figures(
                    repositories, viewer=viewer, account_ids=account_ids, month=month
                )
            )
        return TransactionList(
            rows=rows,
            page=Page(
                number=filters.page,
                per_page=filters.per_page,
                rows=len(rows),
                pages=pages_for(total=total, per_page=filters.per_page),
            ),
            total=total,
            month=figures,
        )

    async def _a_page_of(
        self,
        repositories: Repositories,
        *,
        viewer: Viewer,
        account_ids: list[str],
        filters: TransactionFilters,
    ) -> tuple[int, list[Transaction]]:
        """`ACC-R35`, `ACC-R36`: the count and the page, or nought and nothing to read them over.

        A viewer who may see no account is not read for at all: there is no row the filters could
        match, and saying so without a query is the honest way to say it (`ACC-R37`).
        """
        if not account_ids:
            return 0, []
        carrying = await the_rows_a_tag_names(repositories, filters=filters)
        total = await repositories.transactions.count(
            household_id=viewer.household_id,
            account_ids=account_ids,
            filters=filters,
            carrying=carrying,
        )
        rows = await repositories.transactions.a_page(
            household_id=viewer.household_id,
            account_ids=account_ids,
            filters=filters,
            carrying=carrying,
            limit=filters.per_page,
            offset=offset_for(filters.page, filters.per_page),
        )
        return total, rows


class ReadMonthFigures:
    """`ACC-S35`, `ACC-R38`: the month the dashboard reads, which is the list's own figure."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer, month: YearMonth) -> MonthFigures:
        """`ACC-R38`: the month's income, spending and net over the accounts the viewer may see.

        The scenario asks for the same figure from the list and from here (`ACC-S35`), so both go
        through `the_month_figures`: one computation, two routes, and no way for the two to disagree
        (`SPD-R36`).
        """
        async with self._database.repositories() as repositories:
            return await the_month_figures(
                repositories,
                viewer=viewer,
                account_ids=await visible_account_ids(repositories, viewer=viewer),
                month=month,
            )
