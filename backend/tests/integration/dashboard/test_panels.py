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
from datetime import timedelta

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.dashboard.domain.panels import CATEGORY_TOTALS_PATH, FORECAST_PATH, PanelName
from spendle.shared.domain.viewer import Role
from tests.support import accounts, api, categories, dashboard, forecast, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

GROCERIES = "Groceries"
CHECKING = "Everyday Checking"
RAINY_DAY = "Rainy Day"
NOVEMBER = "2026-11"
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
        "spending_minor": -8000,
        "income_minor": 0,
        "net_minor": -8000,
    }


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
