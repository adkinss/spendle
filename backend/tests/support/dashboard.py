"""Support for the dashboard's tests: the seven panel routes of decision **D17**.

A panel is read the way a screen reads it — its own route, with `?month=` when the panel is about a
month — and what a test asserts on is the wrapper `DSH-R04` asks for: the panel's figures, the
endpoint
they came from, the freshness of the synced input, whether it is stale and, when it is, why it is
partial. The routes are named from `spendle.dashboard.domain.panels`, so a test says the panel and
nothing else and a renamed path cannot leave a test pointing at an address nothing answers.

**And the performance scenario's seed (`DSH-S08`, `DSH-R07`).** The budget is measured over twelve
months of history and twenty thousand transactions, so this module also writes them: rows of the
household's own two sides, straight into the accounts area's table. They are rows, not requests
for the reason `tests/support/accounts` writes rows at all — what is being measured is how long a
*read* takes over a household of that size, not how long it takes to fill one.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

import httpx
import sqlalchemy as sa

from spendle.accounts.adapters import tables as accounts_tables
from spendle.accounts.domain.transactions import Origin
from spendle.dashboard.domain.months import MONTH_CONTROL_PATH
from spendle.dashboard.domain.panels import PanelName
from spendle.shared.domain.categorisation import CategorySource
from spendle.shared.domain.timezone import YearMonth
from tests.support.accounts import account_row, new_id
from tests.support.database import TestDatabase

#: `D17`: the seven panels, in the order the approved screen draws them.
THE_SEVEN_PANELS = tuple(PanelName)


async def read_the_month_control(
    client: httpx.AsyncClient, *, month: str | None = None
) -> httpx.Response:
    """`DSH-R02`, `DSH-S02`: the control's own read — the month shown, and the months offered."""
    if month is None:
        return await client.get(MONTH_CONTROL_PATH)
    return await client.get(MONTH_CONTROL_PATH, params={"month": month})


async def read_panel(
    client: httpx.AsyncClient, name: PanelName, *, month: str | None = None
) -> httpx.Response:
    """`DSH-R04`: one panel, through its own route, naming the month only if it takes one."""
    if month is None:
        return await client.get(name.path)
    return await client.get(name.path, params={"month": month})


async def read_every_panel(
    client: httpx.AsyncClient, *, month: str | None = None
) -> dict[PanelName, dict[str, Any]]:
    """`DSH-R11`: all seven panels, each on its own route, as one member's screen reads them.

    Every one of them is asserted to have answered, because a test about what a panel shows is worth
    nothing if the panel answered with a refusal.
    """
    held: dict[PanelName, dict[str, Any]] = {}
    for name in THE_SEVEN_PANELS:
        answered = await read_panel(client, name, month=month)
        assert answered.status_code == 200, (
            f"{name.value} answered {answered.status_code}: {answered.text}"
        )
        held[name] = answered.json()
    return held


def the_figures(panel: dict[str, Any]) -> dict[str, Any]:
    """`DSH-R04`: the figures one panel answered with, whichever shape they are in."""
    figures = panel["figures"]
    assert isinstance(figures, dict)
    return figures


# ----------------------------------------------------------------------------------------------
# The performance scenario's seed (`DSH-S08`, `DSH-R07`)
# ----------------------------------------------------------------------------------------------

#: `DSH-R07`, `SPD-R33`, `DSH-S08`: the size the scenario names — twenty thousand transactions over
#: twelve months of history.
TWENTY_THOUSAND = 20_000
TWELVE_MONTHS = 12
#: `DSH-S08`: the two amounts the seed's rows carry — a charge and a pay — so no month of the twelve
#: is a month nothing happened in.
THE_CHARGE_MINOR = -3_500
THE_PAY_MINOR = 210_000
#: `FCT-R32`: two pays a month, which a pay schedule is read from — and the days of the month
#: they arrive on, alternating so the schedule is a fortnightly one rather than a monthly one.
THE_PAY_DAYS = (6, 20)
#: The largest number of rows one statement carries, so the seed is one round trip per batch rather
#: than one per row.
THE_BATCH = 2_000


async def seed_twelve_months_of_history(
    database: TestDatabase,
    *,
    account_id: str,
    expense_category_id: str,
    income_category_id: str,
    count: int = TWENTY_THOUSAND,
) -> int:
    """`DSH-R07`, `DSH-S08`: twelve months of rows, `count` of them, straight into the schema.

    The rows are a household's two sides and nothing invented: charges on an expense category, and
    pays on an income category — two a month, a fortnight apart, the shape `FCT-R32` reads a
    pay schedule from — spread over the twelve months that end in the month the clock is in. They go
    through the accounts area's own table rather than twenty thousand requests, for the reason
    `tests/support/accounts` writes rows at all: `DSH-R07` is about how long a *read* takes over a
    household of this size, and a request per row would measure the filling instead.

    The household is read off the account, as that area's own row writer reads it: an account knows
    the household it belongs to, and a row that disagreed with its own account would be a state the
    application never writes.
    """
    account = await account_row(database, account_id)
    assert account is not None, f"there is no account {account_id} for these rows to belong to"
    household_id = str(account["household_id"])
    months: list[YearMonth] = []
    month = YearMonth(2026, 11)
    for _ in range(TWELVE_MONTHS):
        months.append(month)
        month = month.previous()
    months.reverse()

    rows: list[dict[str, Any]] = []
    pays = len(months) * len(THE_PAY_DAYS)
    for index in range(pays):
        month = months[index // len(THE_PAY_DAYS)]
        rows.append(
            a_row(
                household_id=household_id,
                account_id=account_id,
                on=date(month.year, month.month, THE_PAY_DAYS[index % len(THE_PAY_DAYS)]),
                amount_minor=THE_PAY_MINOR,
                category_id=income_category_id,
                description="NORTHFIELD PAYROLL",
            )
        )
    for index in range(count - pays):
        month = months[index % len(months)]
        rows.append(
            a_row(
                household_id=household_id,
                account_id=account_id,
                on=date(month.year, month.month, 1 + (index // len(months)) % 27),
                amount_minor=THE_CHARGE_MINOR,
                category_id=expense_category_id,
                description="A SHOP",
            )
        )

    async with database.connect() as connection, connection.begin():
        for start in range(0, len(rows), THE_BATCH):
            await connection.execute(
                sa.insert(accounts_tables.transactions), rows[start : start + THE_BATCH]
            )
    return len(rows)


def a_row(
    *,
    household_id: str,
    account_id: str,
    on: date,
    amount_minor: int,
    category_id: str,
    description: str,
) -> dict[str, Any]:
    """One transaction row as the accounts area's table holds it (`ACC-R18`, `ACC-R19`, `CAT-R36`).

    Written by hand rather than through the domain: the seed is a household's *history* rather
    than an act: every value here is one a member's own request leaves — a manual row, on a category
    a member chose — and nothing about it is a state the application could not have written.
    """
    return {
        "id": new_id(),
        "household_id": household_id,
        "account_id": account_id,
        "posted_date": on,
        "amount_minor": amount_minor,
        "description": description,
        "payee": None,
        "note": None,
        "category_id": category_id,
        "category_source": CategorySource.MEMBER.value,
        "origin": Origin.MANUAL.value,
        "source_id": None,
        "fingerprint": None,
        "excluded_from_reports": False,
        "created_at": datetime(on.year, on.month, on.day, 12, 0, tzinfo=UTC),
        "deleted_at": None,
    }
