"""The seven panels over real HTTP — slice 8.2's half of `DSH-S04`, `S13`, `S23` and `S24`.

The acts behind the panels are the areas' own — the categories' one computation of a month
(`CAT-R34`), the forecast's one answer (`FCT-R26`, `FCT-R31`) with section 3.7's projection, the
bills'
next thirty days (`BIL-R33`) and the sync's own freshness (`SYN-R07`) — and what is new here is that
a
screen can reach them: one route per panel (decision **D17**), each answering the same wrapper
(`DSH-R04`). These tests drive the real application (`tests/support/api`, which is the entrypoint's
own
`build`) over a database the migrations made, with the clock handed in and a fake bank for the one
crossing that is not ours.

Three facts could not be said before the routes existed. **The freshness** is `DSH-R03`'s, on every
panel: a sync twenty hours old is named with its age and leaves the figures alone, a household that
has
never synced says so rather than naming an age it does not have, and a sync three days old makes the
six panels that rest on synced data say they are stale while the one that draws a bill's own dates
says
nothing (`DSH-R22`, `DSH-R12`). **A connection waiting on its owner** is `DSH-S24`'s: the figures
are
recent and still stale, because `SYN-R26` stops the run and nothing will arrive until the Owner
acts.
And **an account the viewer may not read** is `DSH-S13`'s: it is in the figures of the member who
owns
it and in nothing at all of the member who does not — not in a figure, a count, a name or a hint.
"""

from __future__ import annotations

import asyncio
import json
from datetime import date, timedelta
from typing import Any

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.dashboard.domain.panels import (
    CATEGORY_TOTALS_PATH,
    FORECAST_PATH,
    INSIGHTS_PATH,
    UPCOMING_BILLS_PATH,
    PanelName,
)
from spendle.forecast.domain.projected import MONTHS_A_PROJECTION_IS_MODELLED_FROM
from spendle.shared.domain.viewer import Role
from tests.support import accounts, api, bills, categories, dashboard, forecast, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

GROCERIES = "Groceries"
SALARY = "Salary"
CHECKING = "Everyday Checking"
RAINY_DAY = "Rainy Day"
BROADBAND = "Broadband"
NOVEMBER = "2026-11"
#: `BIL-R13`: the bill `DSH-S05` reads a figure for, and the date it falls due on: the 20th of the
#: month the household is in, which is inside `BIL-R33`'s thirty days.
THE_BILL_DUE = "2026-11-20"
THE_BILL_AMOUNT = "-64.50"
#: `FCT-R32`: four pays a fortnight apart, which is the three rows `BIL-R04` needs to read a
#: fortnightly cadence and the anchor the period in progress is measured from.
THE_PAY_DAYS = ["2026-09-25", "2026-10-09", "2026-10-23", "2026-11-06"]
#: `FCT-R01`: the four months a forecast read at this clock covers.
THE_HORIZON = ["2026-11", "2026-12", "2027-01", "2027-02"]
#: `DSH-R16`: the six months of history the approved chart draws behind November.
THE_HISTORY_MONTHS = ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10"]
TWENTY_HOURS = timedelta(hours=20)
THREE_DAYS = timedelta(hours=72)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The phase's own fixed clock (`DSH-S01`): the evening of 15 November 2026 in the household's
    zone."""
    return FixedClock(forecast.NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application a test reads the seven panels from.

    `SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1"` is on, because two of the tests make a real connection to
    the
    fake bank of `003` section 4 so that the sync they measure the freshness of is one this
    application
    really wrote (`SYN-R07`, `SYN-R03`'s test-only setting).
    """
    return api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


async def an_account(
    client: httpx.AsyncClient, *, token: str, name: str, visibility: str | None = None
) -> str:
    """One account of the household's, made the way a member makes one (`ACC-R05`)."""
    made = await accounts.create_account(client, token=token, name=name, visibility=visibility)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def the_category(client: httpx.AsyncClient, name: str) -> str:
    """The id of one of the fourteen categories setup made (`CAT-R03`)."""
    held = (await categories.read_categories(client)).json()["categories"]
    return str(categories.of_name(held, name=name)["id"])


async def a_month_of_spending(
    client: httpx.AsyncClient, *, token: str, account_id: str, amount: str, on: str
) -> None:
    """One transaction in one category, written the way a member writes one (`ACC-R19`)."""
    written = await accounts.create_transaction(
        client,
        token=token,
        account_id=account_id,
        posted_date=on,
        amount=amount,
        description="WHOLE FOODS",
        category_id=await the_category(client, GROCERIES),
    )
    assert written.status_code == 201, written.text


async def a_synced_household(browser: httpx.AsyncClient, *, token: str, bank: FakeBank) -> None:
    """A claimed and validated connection, so the household has a real successful sync to name.

    The bank is handed in rather than made here, because a fake bank a test has not opened is one
    nothing can reach: `SYN-R07`'s instant has to be one this application really wrote, through the
    real claim and validation flow and over a real socket.
    """
    connection_id = await sync.a_claimed_connection(
        browser, token=token, bank=bank, name="Northfield Bank"
    )
    validated = await sync.validate_connection(browser, connection_id, token=token)
    assert validated.status_code == 200, validated.text


@pytest.mark.anyio
async def test_DSH_S04_every_panel_names_the_last_successful_sync_and_its_age(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S04`, `DSH-R03`, `SPD-R24`: the sync and its age, on every one of the seven panels.

    The household's only sync was twenty hours ago, so every panel names it, gives its age and is
    not
    stale — `DSH-R11` gives every member all seven panels, and the freshness is the household's own
    fact (`SPD-R24`) rather than something one panel knows and another does not. The sync is one
    this
    application really wrote: the connection is claimed and validated through the API against the
    fake
    bank of `003` section 4.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (browser, token):
            await a_month_of_spending(
                browser,
                token=token,
                account_id=await an_account(browser, token=token, name=CHECKING),
                amount="-80.00",
                on="2026-11-05",
            )
            connection_id = await sync.a_claimed_connection(
                browser, token=token, bank=bank, name="Northfield Bank"
            )
            validated = await sync.validate_connection(browser, connection_id, token=token)
            assert validated.status_code == 200, validated.text

    later = api.app_on(database, clock=FixedClock(forecast.NOW + TWENTY_HOURS))
    async with api.joined(later) as (reading, _token):
        panels = await dashboard.read_every_panel(reading)

    assert len(panels) == 7
    for name, panel in panels.items():
        assert panel["freshness"]["last_successful_sync_at"] == forecast.NOW.isoformat(), name
        assert panel["freshness"]["age_seconds"] == 72000, name
        assert panel["freshness"]["has_never_succeeded"] is False, name
        assert panel["stale"] is None, name


@pytest.mark.anyio
async def test_DSH_S04_a_household_that_has_never_synced_says_so_on_every_panel(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S04`, `DSH-R03`, `DSH-R12`: no sync said as such, rather than an age it does not have.

    The other half of the scenario, and a household of its own: one with an account and a month of
    its
    own spending and no connection at all. Every panel answers with no instant and no age, and the
    six
    that rest on synced data say their figures are stale for the first of `DSH-R12`'s reasons —
    nothing
    has ever synced — while the bills panel, which draws the household's own dates, says nothing
    (`DSH-R22`).
    """
    async with api.signed_in(app) as (reading, token):
        await a_month_of_spending(
            reading,
            token=token,
            account_id=await an_account(reading, token=token, name=CHECKING),
            amount="-80.00",
            on="2026-11-05",
        )
        panels = await dashboard.read_every_panel(reading, month=NOVEMBER)

    for name, panel in panels.items():
        assert panel["freshness"]["last_successful_sync_at"] is None, name
        assert panel["freshness"]["age_seconds"] is None, name
        assert panel["freshness"]["has_never_succeeded"] is True, name
        assert panel["stale"] == (None if name is PanelName.BILLS else "NEVER_SYNCED"), name


@pytest.mark.anyio
async def test_DSH_S23_a_sync_three_days_old_makes_the_synced_panels_stale(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S23`, `DSH-R22`: older than 48 hours is stale, named, and only where it matters.

    The sync is three days old. The six panels made of what a bank reported say their figures are
    stale and name that sync with its age; the seventh draws a bill's own due dates, which a sync
    cannot age, and says nothing — a warning on every panel would say nothing about any of them.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (browser, token):
            await a_synced_household(browser, token=token, bank=bank)

    later = api.app_on(database, clock=FixedClock(forecast.NOW + THREE_DAYS))
    async with api.joined(later) as (reading, _token):
        panels = await dashboard.read_every_panel(reading)

    for name, panel in panels.items():
        assert panel["freshness"]["age_seconds"] == 259200, name
        assert panel["freshness"]["last_successful_sync_at"] == forecast.NOW.isoformat(), name
        assert panel["stale"] == (None if name is PanelName.BILLS else "SYNC_IS_OLD"), name


@pytest.mark.anyio
async def test_DSH_S24_a_connection_waiting_on_its_owner_leaves_the_other_panels_alone(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S24`, `SYN-R26`, `DSH-R12`: figures that will not refresh are stale, and only theirs.

    The household synced twenty hours ago and then the bank answered `402` — the subscription has
    lapsed, so `SYN-R26` stops every later run and nothing will arrive until the Owner settles it.
    The
    figures are recent and still stale, which is the case `DSH-R22`'s age on its own cannot answer:
    the
    six panels that rest on synced data say so and name the states holding the refresh back, while
    the
    bills panel draws the household's own dates and is left alone. Sam's private account is in his
    own
    figures and in nothing robin is told, which is the second half of the scenario.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, token):
            shared = await an_account(sam, token=token, name=CHECKING)
            secret = await an_account(sam, token=token, name=RAINY_DAY, visibility="PRIVATE")
            await a_month_of_spending(
                sam, token=token, account_id=shared, amount="-80.00", on="2026-11-05"
            )
            await a_month_of_spending(
                sam, token=token, account_id=secret, amount="-123.45", on="2026-11-06"
            )
            connection_id = await sync.a_claimed_connection(
                sam, token=token, bank=bank, name="Northfield Bank"
            )
            validated = await sync.validate_connection(sam, connection_id, token=token)
            assert validated.status_code == 200, validated.text

            bank.accounts_status = 402
            lapsed = await sync.validate_connection(sam, connection_id, token=token)
            assert lapsed.status_code == 200, lapsed.text
            assert lapsed.json()["connection"]["state"] == "PAYMENT_DUE"

    await identity.add_member(
        database, login_name="robin", created_at=forecast.NOW, role=Role.VIEWER
    )
    later = api.app_on(database, clock=FixedClock(forecast.NOW + TWENTY_HOURS))
    async with api.joined(later, login_name="robin") as (robin, _token):
        panels = await dashboard.read_every_panel(robin)
        told = json.dumps(list(panels.values()))

    for name, panel in panels.items():
        assert panel["freshness"]["age_seconds"] == 72000, name
        assert panel["freshness"]["states_that_cannot_refresh"] == ["PAYMENT_DUE"], name
        assert panel["stale"] == (None if name is PanelName.BILLS else "WAITING_FOR_THE_OWNER"), (
            name
        )
    assert secret not in told, "an account robin may not read is named somewhere"
    assert RAINY_DAY not in told, "an account robin may not read is named somewhere"


@pytest.mark.anyio
async def test_DSH_S13_no_panel_shows_anything_of_an_account_the_viewer_may_not_read(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S13`, `DSH-R11`, `SPD-R12`: sam's private account is in his figures and in nothing of
    robin's.

    Sam keeps a private account carrying its own November spending. Robin may not read it, so no
    panel
    of robin's shows it — not as a figure, a count, a name or a hint — and nothing robin is told
    claims
    anything is missing. Sam's own panels do count it, which is the other half of the rule: the
    scope is
    `ACC-R09`'s and `ACC-R11`'s, made where those rules live, and a member's own money is not hidden
    from them.
    """
    async with api.signed_in(app) as (sam, token):
        shared = await an_account(sam, token=token, name=CHECKING)
        secret = await an_account(sam, token=token, name=RAINY_DAY, visibility="PRIVATE")
        await a_month_of_spending(
            sam, token=token, account_id=shared, amount="-80.00", on="2026-11-05"
        )
        await a_month_of_spending(
            sam, token=token, account_id=secret, amount="-123.45", on="2026-11-06"
        )
        sams = await dashboard.read_every_panel(sam, month=NOVEMBER)

    await identity.add_member(
        database, login_name="robin", created_at=forecast.NOW, role=Role.VIEWER
    )
    async with api.joined(app, login_name="robin") as (robin, _token):
        robins = await dashboard.read_every_panel(robin, month=NOVEMBER)

    told = json.dumps(list(robins.values()))
    assert secret not in told, "an account robin may not read is named somewhere"
    assert RAINY_DAY not in told, "an account robin may not read is named somewhere"
    assert dashboard.the_figures(robins[PanelName.SPEND])["spending_actual_minor"] == -8000
    assert dashboard.the_figures(sams[PanelName.SPEND])["spending_actual_minor"] == -8000 - 12345
    assert dashboard.the_figures(robins[PanelName.INCOME]) == {
        "month": NOVEMBER,
        "counted": 1,
        "spending_minor": -8000,
        "income_minor": 0,
        "net_minor": -8000,
        "uncategorized_income_minor": 0,
    }


# ----------------------------------------------------------------------------------------------
# `DSH-R10`, `DSH-S11`, `INS-R17`: the one mark a panel is told about rather than counting itself.
# ----------------------------------------------------------------------------------------------


async def a_month_in_one_category(
    client: httpx.AsyncClient,
    *,
    token: str,
    account_id: str,
    category_id: str,
    amount: str,
    on: str,
) -> None:
    """One transaction in one named category, written the way a member writes one (`ACC-R19`)."""
    written = await accounts.create_transaction(
        client,
        token=token,
        account_id=account_id,
        posted_date=on,
        amount=amount,
        description="WHOLE FOODS",
        category_id=category_id,
    )
    assert written.status_code == 201, written.text


async def a_baseline_and_a_month_past_it(
    client: httpx.AsyncClient, *, token: str, account_id: str, category_id: str, this_month: str
) -> None:
    """`INS-R17`: three complete months at a hundred, and the month shown well past all three.

    The amounts are on the fifth of each month, so every one of them is inside the slices the rule
    reads — each complete month from the 1st to the day of the read, which for this clock is the
    15th. A hundred a month for three months is a baseline of a hundred; three hundred by the 15th
    is two hundred above it, which clears both of the rule's bars (25 per cent and $50).
    """
    for on in ("2026-08-05", "2026-09-05", "2026-10-05"):
        await a_month_in_one_category(
            client,
            token=token,
            account_id=account_id,
            category_id=category_id,
            amount="-100.00",
            on=on,
        )
    await a_month_in_one_category(
        client,
        token=token,
        account_id=account_id,
        category_id=category_id,
        amount=this_month,
        on="2026-11-05",
    )


@pytest.mark.anyio
async def test_DSH_R10_the_categories_panel_is_told_a_category_is_above_its_usual(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-R10`, `DSH-S11`, `INS-R17`: the mark the screen draws, and the usual it is above.

    The approved `shortfall.html` draws *over its usual* against a row of Categorized Spending, so
    the panel has to be told which of its rows the household's own three-month baseline is past — a
    fact `INS-R17` computes, in the insights area, and no other area holds (`DSH-R20` names no
    baseline, and the categories area's own month carries none).

    The mark is the panel's own and the row is not: the row is the categories area's answer, figure
    for figure (`DSH-R04`, `CAT-R29`), and this is a fact *about* that row rather than a second
    amount inside it. And a month the household has already lived carries no mark at all, because
    `INS-R17` reads **this month to the day** — a past month is not past its usual in any sense the
    rule can answer, and marking one would be inventing a reading (`SPD-R22`, `DSH-R02`).
    """
    async with api.signed_in(app) as (client, token):
        account_id = await an_account(client, token=token, name=CHECKING)
        groceries = await the_category(client, GROCERIES)
        await a_baseline_and_a_month_past_it(
            client, token=token, account_id=account_id, category_id=groceries, this_month="-300.00"
        )
        this_month = (
            await dashboard.read_panel(client, PanelName.CATEGORIES, month=NOVEMBER)
        ).json()
        already_lived = (
            await dashboard.read_panel(client, PanelName.CATEGORIES, month="2026-10")
        ).json()

    assert [one["category_id"] for one in this_month["over_usual"]] == [groceries], (
        "the panel was told about no row, or about a row the rule found nothing to say of"
    )
    marked = this_month["over_usual"][0]
    assert marked["usual_minor"] == -10_000, "the mark does not name the usual it is above"
    assert marked["excess_minor"] == 20_000, "the mark does not say how far above it is"
    assert marked["in_whole_percent"] == 200, "the mark does not say how far above, in per cent"
    assert already_lived["over_usual"] == [], "a month already lived was marked as above its usual"

    row = next(
        one
        for one in dashboard.the_figures(this_month)["spending"]
        if one["category_id"] == groceries
    )
    assert row["amount_minor"] == -30_000, "the row is not the categories area's own figure"


@pytest.mark.anyio
async def test_DSH_S30_a_category_with_no_usual_carries_no_mark(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S30`, `DSH-R20`: Shopping is $100.00 past a usual of $300.00; Dining has no usual.

    Shopping spent 300.00 by the 15th of each of the three months behind November and 400.00 by
    November's 15th, so it is 100.00 and 33 per cent past its usual, which clears both of
    `INS-R17`'s bars. Dining spent nothing before November and 120.00 in it: the rule reads that as
    120.00 and 100 per cent above a usual of nothing, and the panel draws no mark, because there is
    no usual to be over. Housing spent nothing at all and is no mark either.
    """
    async with api.signed_in(app) as (client, token):
        account_id = await an_account(client, token=token, name=CHECKING)
        shopping = await the_category(client, "Shopping")
        dining = await the_category(client, "Dining")
        for on in ("2026-08-05", "2026-09-05", "2026-10-05"):
            await a_month_in_one_category(
                client,
                token=token,
                account_id=account_id,
                category_id=shopping,
                amount="-300.00",
                on=on,
            )
        await a_month_in_one_category(
            client,
            token=token,
            account_id=account_id,
            category_id=shopping,
            amount="-400.00",
            on="2026-11-05",
        )
        await a_month_in_one_category(
            client,
            token=token,
            account_id=account_id,
            category_id=dining,
            amount="-120.00",
            on="2026-11-06",
        )
        panel = (await dashboard.read_panel(client, PanelName.CATEGORIES, month=NOVEMBER)).json()

    assert [one["category_id"] for one in panel["over_usual"]] == [shopping], (
        "a category with a usual of nothing was marked as over it"
    )
    marked = panel["over_usual"][0]
    assert marked["usual_minor"] == -30_000
    assert marked["excess_minor"] == 10_000, "the mark does not say how much more than usual"


@pytest.mark.anyio
async def test_DSH_R11_a_private_account_cannot_make_a_category_above_its_usual(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-R11`, `DSH-S13`, `INS-R17`: the baseline is the viewer's own accounts and nothing else.

    Sam spends a hundred a month on Groceries in the account both members share, and five thousand
    in November in an account only he may read. If that money reached either side of the rule,
    Robin's Groceries would be thousands above a hundred a month and the panel would mark it — a
    mark made of money Robin may not see (`ACC-R09`, `SPD-R12`), and worse than a wrong figure,
    because a mark names the category the money was spent in.

    Sam's own panel is marked, because the account is his; Robin's is not marked at all, and nothing
    in his answer names the account, its spending or the fact that it exists (`DSH-S13`).
    """
    async with api.signed_in(app) as (sam, token):
        shared = await an_account(sam, token=token, name=CHECKING)
        private = await an_account(sam, token=token, name=RAINY_DAY, visibility="PRIVATE")
        groceries = await the_category(sam, GROCERIES)
        await a_baseline_and_a_month_past_it(
            sam, token=token, account_id=shared, category_id=groceries, this_month="-100.00"
        )
        await a_month_in_one_category(
            sam,
            token=token,
            account_id=private,
            category_id=groceries,
            amount="-5000.00",
            on="2026-11-06",
        )
        sams = (await dashboard.read_panel(sam, PanelName.CATEGORIES, month=NOVEMBER)).json()

    await identity.add_member(
        database, login_name="robin", created_at=forecast.NOW, role=Role.VIEWER
    )
    async with api.joined(app, login_name="robin") as (robin, _token):
        robins = (await dashboard.read_panel(robin, PanelName.CATEGORIES, month=NOVEMBER)).json()

    assert [one["category_id"] for one in sams["over_usual"]] == [groceries], (
        "sam's own account is not in his own figures"
    )
    assert robins["over_usual"] == [], (
        "a category is above its usual for a member who may not read the account it is above in"
    )
    told = json.dumps(robins)
    assert private not in told, "an account robin may not read is named somewhere"
    assert RAINY_DAY not in told, "an account robin may not read is named somewhere"


@pytest.mark.anyio
async def test_every_panel_answers_the_one_wrapper_and_names_the_endpoint_it_read(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`D17`, `DSH-R04`, `DSH-R01`: one shape for seven panels, and the source each one names.

    Every panel answers the same fields, names the endpoints its figures came from and is about the
    month a request asked for — except the three that are about now whatever month is shown: the
    running balance, the next thirty days and, for the month the household is in, the period in
    progress. Those carry no month at all rather than one they ignored. The categories panel carries
    the money no category holds as its own figure (`CAT-R33`, `DSH-R20`), and the chart carries the
    six months of actual spending `DSH-R16` draws beside the forecast's four.
    """
    async with api.signed_in(app) as (reading, token):
        checking = await an_account(reading, token=token, name=CHECKING)
        await a_month_of_spending(
            reading, token=token, account_id=checking, amount="-80.00", on="2026-11-05"
        )
        uncategorized = await accounts.create_transaction(
            reading,
            token=token,
            account_id=checking,
            posted_date="2026-11-06",
            amount="-40.00",
            description="CORNER SHOP",
        )
        assert uncategorized.status_code == 201, uncategorized.text
        panels = await dashboard.read_every_panel(reading, month=NOVEMBER)

    assert len(panels) == 7
    for name, panel in panels.items():
        assert set(panel) == {
            "panel",
            "month",
            "kind",
            "sources",
            "figures",
            "freshness",
            "stale",
            "partial",
            "comparison",
            "stopped_reporting",
            "over_usual",
        }, name
        assert panel["panel"] == name.value, name
        assert panel["sources"] == list(name.sources), name
        # This household has no connection, so the six panels made of synced data say so and the
        # seventh, which draws a bill's own dates, says nothing (`DSH-R12`, `DSH-R22`).
        assert panel["stale"] == (None if name is PanelName.BILLS else "NEVER_SYNCED"), name
        # And it has one month of history, so the four panels that project say the projection is
        # short of the three complete months `FCT-R15` models from (`FCT-R18`, `DSH-R12`), while the
        # three that draw no projection say nothing at all.
        expected_partial = ["TOO_LITTLE_HISTORY"] if name.shows_a_projection else []
        assert panel["partial"] == expected_partial, name
    assert panels[PanelName.BALANCE]["month"] is None
    assert panels[PanelName.BILLS]["month"] is None
    assert panels[PanelName.CHART]["month"] == NOVEMBER
    assert panels[PanelName.CHART]["sources"] == [CATEGORY_TOTALS_PATH, FORECAST_PATH]
    chart = dashboard.the_figures(panels[PanelName.CHART])
    assert [one["month"] for one in chart["history"]] == THE_HISTORY_MONTHS
    assert [one["month"] for one in chart["forecast"]] == THE_HORIZON
    categories_panel = dashboard.the_figures(panels[PanelName.CATEGORIES])
    assert categories_panel["month"] == NOVEMBER
    assert categories_panel["uncategorized_minor"] == -4000
    # Every category of the household's own set is carried, nought and all (`CAT-R29`), so the row
    # this month spent in is found by name rather than by being the only one there.
    groceries = next(one for one in categories_panel["spending"] if one["name"] == GROCERIES)
    assert groceries["amount_minor"] == -8000


# ----------------------------------------------------------------------------------------------
# `DSH-S05`: every panel's figures, held against the endpoint that owns them.
# ----------------------------------------------------------------------------------------------


async def a_pay_arriving(
    client: httpx.AsyncClient, *, token: str, account_id: str, amount: str, on: str
) -> None:
    """`FCT-R32`: one pay in the account, which is what a household's schedule is read from."""
    written = await accounts.create_transaction(
        client,
        token=token,
        account_id=account_id,
        posted_date=on,
        amount=amount,
        description="NORTHFIELD PAYROLL",
        category_id=await the_category(client, SALARY),
    )
    assert written.status_code == 201, written.text


async def a_bill_due_soon(client: httpx.AsyncClient, *, token: str, account_id: str) -> None:
    """`BIL-R13`: one bill with a date inside `BIL-R33`'s thirty days, as a member makes one."""
    made = await bills.add_bill(
        client,
        token=token,
        description=BROADBAND,
        expected_amount=THE_BILL_AMOUNT,
        cadence="MONTHLY",
        next_due_date=THE_BILL_DUE,
        account_id=account_id,
    )
    assert made.status_code == 201, made.text


async def the_panels_and_the_endpoints_they_name(
    client: httpx.AsyncClient, *, month: str
) -> tuple[
    dict[PanelName, dict[str, Any]],
    dict[str, Any],
    dict[str, Any],
    dict[str, Any],
    dict[str, dict[str, Any]],
]:
    """`DSH-R04`, `DSH-S05`: the seven panels, and the three endpoints they name, for one viewer.

    The endpoints are read by the same caller that read the panels, which is what "the same viewer"
    means: a panel and its endpoint are two answers to one question and this reader asks both. The
    chart's six history months are read from the categories endpoint one month at a time, because
    those six months are that endpoint's own answer (`DSH-R16`) — and the months are taken from the
    panel's own history rather than worked out here, so the test cannot ask about a month the panel
    did not draw.
    """
    panels = await dashboard.read_every_panel(client, month=month)
    totals = await categories.read_totals(client, month=month)
    assert totals.status_code == 200, totals.text
    forecast_answer = await forecast.read_forecast(client)
    assert forecast_answer.status_code == 200, forecast_answer.text
    upcoming = await bills.read_upcoming(client)
    assert upcoming.status_code == 200, upcoming.text
    history: dict[str, dict[str, Any]] = {}
    for one in dashboard.the_figures(panels[PanelName.CHART])["history"]:
        read = await categories.read_totals(client, month=one["month"])
        assert read.status_code == 200, read.text
        history[one["month"]] = read.json()
    return panels, totals.json(), forecast_answer.json(), upcoming.json(), history


def the_figure(held: list[dict[str, Any]], kind: str) -> int | None:
    """`FCT-R26`: one side's figure of one kind, or nothing at all when that side has none of it."""
    return next((one["amount_minor"] for one in held if one["kind"] == kind), None)


def a_month_of_the_forecast(month: str, *, of: dict[str, Any]) -> dict[str, Any]:
    """`DSH-R14`, `FCT-R26`: one month of the forecast endpoint's answer, as a panel carries it.

    The mapping is the requirement's own and nothing is summed: an actual is the `ACTUAL` figure of
    its side, the committed and projected figures are theirs, and whether there was history to
    project from is `FCT-R15`'s three months read off the months the answer says it modelled from
    (`FCT-R18`, `DSH-R12`).
    """
    period = next(one for one in of["periods"] if one["month"] == month)
    return {
        "month": month,
        "income_actual_minor": the_figure(period["income"], "ACTUAL"),
        "income_projected_minor": the_figure(period["income"], "PROJECTED"),
        "spending_actual_minor": the_figure(period["spending"], "ACTUAL"),
        "spending_committed_minor": the_figure(period["spending"], "COMMITTED"),
        "spending_projected_minor": the_figure(period["spending"], "PROJECTED"),
        "has_enough_history_to_project_from": (
            len(period["months_averaged"]) == MONTHS_A_PROJECTION_IS_MODELLED_FROM
        ),
    }


def a_month_of_the_categories_endpoint(month: str, *, of: dict[str, Any]) -> dict[str, Any]:
    """`CAT-R29` to `CAT-R33`: one month of the categories endpoint's answer, as a tile reads it.

    The endpoint's own two sides are the figures, the count is `CAT-R32`'s own, and the net is
    `DSH-R02`'s reading of them — actual income less actual spending, which over a spending figure
    `SPD-R03` keeps negative is one addition. The money no category holds is in neither side
    (`CAT-R33`), so it is left out here exactly as the endpoint leaves it out of the two figures it
    answers with.
    """
    return {
        "month": month,
        "counted": of["counted"],
        "spending_minor": of["spending_minor"],
        "income_minor": of["income_minor"],
        "net_minor": of["income_minor"] + of["spending_minor"],
        # `CAT-R33`, `DSH-R13`: and the money in with no category, as the endpoint answers it.
        "uncategorized_income_minor": of["uncategorized"]["income_minor"],
    }


def the_category_rows(of: dict[str, Any], *, kind: str) -> list[dict[str, Any]]:
    """`CAT-R29`, `CAT-R31`: one side of a month, category by category, in the set's own order."""
    return [
        {
            "category_id": one["category_id"],
            "name": one["name"],
            "amount_minor": one["amount_minor"],
        }
        for one in of["categories"]
        if one["kind"] == kind
    ]


def the_line_the_panel_named(
    figures: dict[str, Any], *, of: dict[str, Any]
) -> dict[str, Any] | None:
    """`DSH-R25`, `FCT-R34`: the account line a panel drew, found by the id the panel itself named.

    Found rather than worked out, because *which* account a household's periods are about is
    `FCT-R34`'s own reading and not this test's: what is held is that the panel named an account
    the endpoint really answered a line for, and that every figure about that account is its line's.
    """
    if figures["account_id"] is None:
        return None
    lines: list[dict[str, Any]] = of["accounts"]
    assert any(one["account_id"] == figures["account_id"] for one in lines), (
        "the panel draws an account the forecast endpoint answered no line for"
    )
    return next(one for one in lines if one["account_id"] == figures["account_id"])


def every_panel_equals_the_endpoint_that_owns_it(
    panels: dict[PanelName, dict[str, Any]],
    *,
    month: str,
    totals: dict[str, Any],
    forecast_answer: dict[str, Any],
    upcoming: dict[str, Any],
    history: dict[str, dict[str, Any]],
) -> None:
    """`DSH-S05`, `DSH-R04`: the seven panels' figures, each against the endpoint that owns them.

    Every assertion here is an equality rather than a sum, and the endpoint read beside a panel is
    the one the panel itself names as its source (`DSH-R04`) — so a panel that worked a figure out
    for itself, read another month, or answered over a viewer's other accounts comes out as a
    difference rather than as a rounding the test tolerates.

    One fact a panel carries is not held here: `has_enough_history_to_project_from` on the cash-flow
    and running-balance panels — `DSH-R12`'s reason for calling a projection short of history
    rather than a figure the endpoint's own `cash_flow` half states — the partial assertions of
    `test_every_panel_answers_the_one_wrapper_and_names_the_endpoint_it_read` hold that one.
    """
    # `DSH-R13`, `CAT-R31`: the month's two sides and the net over them, from the area that computed
    # them — and the money no category holds is in neither of the two (`CAT-R33`).
    assert panels[PanelName.INCOME]["figures"] == a_month_of_the_categories_endpoint(
        month, of=totals
    )

    # `DSH-R20`, `CAT-R29`, `CAT-R33`: the month taken apart, category by category, with what no
    # category holds beside the rows. The rows are the endpoint's own, one for one and figure for
    # figure — held keyed by their category, so a panel that invented, dropped or changed one comes
    # out as a difference — and their *order* is the panel's own: `DSH-R20`'s largest first, held as
    # the magnitudes running down from the largest rather than by sorting them again here.
    categories_panel = dashboard.the_figures(panels[PanelName.CATEGORIES])
    assert categories_panel["month"] == month
    assert categories_panel["counted"] == totals["counted"]
    assert categories_panel["uncategorized_minor"] == totals["uncategorized"]["amount_minor"]
    spending_rows = the_category_rows(totals, kind="EXPENSE")
    assert {one["category_id"]: one for one in categories_panel["spending"]} == {
        one["category_id"]: one for one in spending_rows
    }, "the same rows the endpoint answered, figure for figure"
    assert [abs(one["amount_minor"]) for one in categories_panel["spending"]] == sorted(
        (abs(one["amount_minor"]) for one in spending_rows), reverse=True
    ), "largest first (`DSH-R20`)"
    assert categories_panel["income"] == the_category_rows(totals, kind="INCOME")

    # `DSH-R14`, `FCT-R26`: the month's five figures, actual, committed and projected, each as the
    # forecast endpoint answered it for that month.
    assert panels[PanelName.SPEND]["figures"] == a_month_of_the_forecast(month, of=forecast_answer)

    # `DSH-R16`: the chart's two halves — six months of actual spending behind the month shown, and
    # the forecast's own months — each month the answer of the endpoint the panel names.
    chart = dashboard.the_figures(panels[PanelName.CHART])
    assert chart["history"] == [
        a_month_of_the_categories_endpoint(one["month"], of=history[one["month"]])
        for one in chart["history"]
    ]
    assert chart["forecast"] == [
        a_month_of_the_forecast(one, of=forecast_answer) for one in forecast_answer["months"]
    ]

    # `DSH-R24`, `DSH-R25`, `FCT-R33`, `FCT-R35`: the period in progress, its low point, the balance
    # the period starts from and the account it is drawn on, every one the forecast's own figure.
    cash_flow = forecast_answer["cash_flow"]
    assert cash_flow is not None, "the endpoint serves the dashboard with no cash-flow half"
    figures = dashboard.the_figures(panels[PanelName.CASH_FLOW])
    assert figures["has_a_pay_schedule"] == cash_flow["has_a_pay_schedule"]
    assert figures["bills_without_an_account"] == cash_flow["bills_without_an_account"]
    in_progress = next((one for one in cash_flow["periods"] if one["is_in_progress"]), None)
    assert figures["period_first_day"] == (None if in_progress is None else in_progress["opens_on"])
    assert figures["period_last_day"] == (None if in_progress is None else in_progress["last_day"])
    schedule = cash_flow["schedule"]
    assert figures["next_pay_day"] == (None if schedule is None else schedule["next_income_date"])
    line = the_line_the_panel_named(figures, of=cash_flow)
    assert figures["account_name"] == (None if line is None else line["name"])
    assert figures["balance_it_starts_from_minor"] == (
        None if line is None else line["starts_from_minor"]
    )
    low_point = (
        None
        if line is None
        else next((one for one in line["low_points"] if one["is_in_progress"]), None)
    )
    assert figures["low_point_on"] == (None if low_point is None else low_point["on"])
    assert figures["low_point_minor"] == (None if low_point is None else low_point["amount_minor"])
    assert figures["is_shortfall"] == (low_point is not None and low_point["is_shortfall"])

    # `DSH-R27`, `FCT-R34`: the running balance, day for day, over the span the answer walked — and
    # an account no source reported a balance for draws no line rather than a line of noughts
    # (`FCT-R25`).
    balance = dashboard.the_figures(panels[PanelName.BALANCE])
    balance_line = the_line_the_panel_named(balance, of=cash_flow)
    assert balance["account_id"] == (None if balance_line is None else balance_line["account_id"])
    assert balance["account_name"] == (None if balance_line is None else balance_line["name"])
    days = [] if balance_line is None else balance_line["days"]
    assert balance["days"] == days
    assert balance["has_no_balance"] == (not days)
    assert balance["starts_on"] == (cash_flow["starts_on"] if days else None)
    assert balance["ends_on"] == (cash_flow["ends_on"] if days else None)

    # `DSH-R19`, `BIL-R33`: the next thirty days, each date with its bill and the state
    # that date is in — read off the one read the bills area answered, in its own date order.
    assert panels[PanelName.BILLS]["figures"]["bills"] == [
        {
            "bill_id": one["bill"]["id"],
            "description": one["bill"]["description"],
            "occurrence_id": one["occurrence"]["id"],
            "due_date": one["occurrence"]["due_date"],
            "amount_minor": one["occurrence"]["expected_amount_minor"],
            "state": one["occurrence"]["state"],
            "state_text": one["occurrence"]["text"],
            "account_id": one["bill"]["account_id"],
        }
        for one in upcoming["entries"]
    ]

    # `DSH-R04`: and every panel named as its source one of the four endpoints this read beside it:
    # the three that own a figure, and the insights area's own address, where the one fact a panel
    # is told rather than computing — that a category is above the household's usual — comes from
    # (`INS-R17`).
    the_four = {CATEGORY_TOTALS_PATH, FORECAST_PATH, UPCOMING_BILLS_PATH, INSIGHTS_PATH}
    for name, panel in panels.items():
        assert set(panel["sources"]) <= the_four, name
    assert panels[PanelName.CATEGORIES]["sources"] == [CATEGORY_TOTALS_PATH, INSIGHTS_PATH]


@pytest.mark.anyio
async def test_DSH_S05_every_panels_figures_equal_the_endpoint_that_owns_them(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`DSH-S05`, `DSH-R04`, `SPD-R36`: one computation per figure, held panel by panel.

    A household with both sides of a month, a row no category holds, a bill due inside the next
    thirty days, four pays a fortnight apart and a real sync — so no panel is empty and
    the comparison has something to hold. Each panel is then read on its own route and the endpoint
    its own `sources` name is read beside it, for the same month, and every figure the panel carries
    is asserted *equal* to what that endpoint answered for it.

    The second half is the same comparison for a member who may read fewer accounts. "The same month
    and the same viewer" is the requirement's phrase, so a viewer's figures are compared with the
    endpoints read *by that viewer*: robin's month is sam's month less the private account's
    spending, on both sides of the comparison (`DSH-R11`, `ACC-R09`).
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (sam, token):
            checking = await an_account(sam, token=token, name=CHECKING)
            private = await an_account(sam, token=token, name=RAINY_DAY, visibility="PRIVATE")
            await a_month_of_spending(
                sam, token=token, account_id=checking, amount="-80.00", on="2026-11-05"
            )
            await a_month_of_spending(
                sam, token=token, account_id=private, amount="-123.45", on="2026-11-06"
            )
            uncategorized = await accounts.create_transaction(
                sam,
                token=token,
                account_id=checking,
                posted_date="2026-11-07",
                amount="-40.00",
                description="CORNER SHOP",
            )
            assert uncategorized.status_code == 201, uncategorized.text
            for on in THE_PAY_DAYS:
                await a_pay_arriving(sam, token=token, account_id=checking, amount="2100.00", on=on)
            await a_bill_due_soon(sam, token=token, account_id=checking)
            # `ACC-R14`: the balance the running-balance panel draws from, on the day the household
            # is in — an account no source reported a balance for is a panel with no line at all
            # (`FCT-R25`), which would make two of these comparisons empty ones.
            await accounts.add_snapshot(
                database,
                account_id=checking,
                balance_minor=250_000,
                balance_date=date(2026, 11, 14),
            )
            await a_synced_household(sam, token=token, bank=bank)

    async with api.joined(app) as (reading, _token):
        (
            panels,
            totals,
            forecast_answer,
            upcoming,
            history,
        ) = await the_panels_and_the_endpoints_they_name(reading, month=NOVEMBER)

    every_panel_equals_the_endpoint_that_owns_it(
        panels,
        month=NOVEMBER,
        totals=totals,
        forecast_answer=forecast_answer,
        upcoming=upcoming,
        history=history,
    )

    await identity.add_member(
        database, login_name="robin", created_at=forecast.NOW, role=Role.VIEWER
    )
    async with api.joined(app, login_name="robin") as (robin, _token):
        robins = await the_panels_and_the_endpoints_they_name(robin, month=NOVEMBER)

    every_panel_equals_the_endpoint_that_owns_it(
        robins[0],
        month=NOVEMBER,
        totals=robins[1],
        forecast_answer=robins[2],
        upcoming=robins[3],
        history=robins[4],
    )
    # `DSH-R11`, `ACC-R09`: the scope was the viewer's on both sides — the private
    # account's November spending is in sam's month and in nothing robin was answered.
    assert totals["spending_minor"] == robins[1]["spending_minor"] - 12_345
