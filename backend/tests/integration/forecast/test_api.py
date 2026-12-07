"""The forecast over real HTTP — slice 6.6's half of `FCT-S23`, and the route `FCT-R31` needs.

The acts are slices 6.1 to 6.5's; what is new here is that a screen can reach them. These tests
drive the real application (`tests/support/api`, which is the entrypoint's own `build`) over a
database the migrations made and with the clock handed in, so the horizon a request answers about is
a fact about the request rather than about the day the suite ran. Everything behind the route is
real: the store, the rules, the accounts a figure covers and the dates the bills area says are owed.

Three things could not be said before the route existed. `FCT-S23` requires the API caller, the
dashboard's panels and the Forecast page to be handed *identical* figures for every period, and one
of the three callers exists now: what this file proves is that the route's answer and the acts'
answer are the same figures — period by period, evidence, statement and freshness included — so a
page drawn from the route cannot disagree with a panel drawn from the act (`FCT-R31`, `SPD-R36`).
`FCT-S01` and `FCT-S02` are the four months and the days in progress, which a request now carries.
And money data is not served to a request with no identity behind it (`IDN-R40`, `IDN-R48`).
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from datetime import timedelta
from typing import Any

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.forecast.domain.forecast import PeriodFigures
from spendle.forecast.domain.projected import CategoryProjection
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts, api, bills, categories, forecast, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

GROCERIES = "Groceries"
RENT = "RENT - Northfield Property"
CHECKING = "Everyday Checking"
NOVEMBER = "2026-11"
THE_FOUR_MONTHS = ["2026-11", "2026-12", "2027-01", "2027-02"]
TWENTY_HOURS = timedelta(hours=20)
#: The figures the four months carry when nothing has begun: 31 days in December and January, 28 in
#: February, and none of them behind the household yet (`FCT-R02`).
THE_MONTHS_AHEAD = [(0, 31), (0, 31), (0, 28)]


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The phase's own fixed clock (`FCT-S01`): midnight UTC on 15 November 2026."""
    return FixedClock(forecast.NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application a browser sets the instance up through and reads the forecast from.

    `SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1"` is on, because one test asks how fresh the synced input is
    and the fake bank of `003` section 4 sits on a loopback address (`SYN-R03`'s test-only setting,
    off in every deployment).
    """
    return api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


async def the_viewer(
    database: TestDatabase, *, login_name: str = "sam", role: Role = Role.OWNER
) -> Viewer:
    """The member behind a request, as the identity area resolves one (`IDN-R48`, `SPD-R10`)."""
    household = await identity.the_household(database)
    member = await identity.member_row(database, login_name)
    return Viewer(
        household_id=str(household["id"]),
        member_id=str(member["id"]),
        role=role,
        time_zone=str(household["time_zone"]),
    )


async def an_account(client: httpx.AsyncClient, *, token: str) -> str:
    """One account of the household's, made the way a member makes one (`ACC-R05`)."""
    made = await accounts.create_account(client, token=token, name=CHECKING)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def the_category(client: httpx.AsyncClient, name: str) -> str:
    """The id of one of the fourteen categories setup made (`CAT-R03`)."""
    held = (await categories.read_categories(client)).json()["categories"]
    return str(categories.of_name(held, name=name)["id"])


async def a_household_with_a_history(client: httpx.AsyncClient, *, token: str) -> str:
    """Two months of history in one category, this month's row, and a bill due in it.

    September and October are the months a projection is modelled from; August is behind them and
    counted nothing, so it is not a month of history at all (`FCT-R18`). The bill falls due on the
    20th of November, which is a committed date of the month in progress (`FCT-R08`).
    """
    checking = await an_account(client, token=token)
    groceries = await the_category(client, GROCERIES)
    for amount, posted in (
        ("-300.00", "2026-09-12"),
        ("-360.00", "2026-10-12"),
        ("-80.00", "2026-11-05"),
    ):
        written = await accounts.create_transaction(
            client,
            token=token,
            account_id=checking,
            posted_date=posted,
            amount=amount,
            description="WHOLE FOODS",
            category_id=groceries,
        )
        assert written.status_code == 201, written.text
    added = await bills.add_bill(
        client,
        token=token,
        description=RENT,
        expected_amount="-15.99",
        cadence="MONTHLY",
        next_due_date="2026-11-20",
        account_id=checking,
    )
    assert added.status_code == 201, added.text
    return checking


def the_routes_figures(held: list[dict[str, Any]]) -> list[tuple[str, int]]:
    """One side of a period as the route sends it: each figure with the kind of figure it is."""
    return [(str(one["kind"]), int(one["amount_minor"])) for one in held]


def the_answers_spending(period: PeriodFigures) -> list[tuple[str, int]]:
    """`FCT-R26`: the spending side of one period, as this area's own labelled amounts.

    A month that has not begun has no actual figure at all, which is why the two sides are read off
    the optional amounts rather than from a shape of their own (`FCT-R06`, `SPD-R25`).
    """
    held = [period.spending_actual, period.spending_committed, period.spending_projected]
    return [(one.kind.value, one.amount.minor_units) for one in held if one is not None]


def the_answers_income(period: PeriodFigures) -> list[tuple[str, int]]:
    """`FCT-R26`: the income side of one period, which has no committed figure (`FCT-R08`)."""
    held = [period.income_actual, period.income_projected]
    return [(one.kind.value, one.amount.minor_units) for one in held if one is not None]


def the_routes_evidence(
    held: list[dict[str, Any]],
) -> list[tuple[str, str, str | None, str, str, int]]:
    """`FCT-R13`: the dates behind a committed figure, as the route carries them."""
    return [
        (
            str(one["bill_id"]),
            str(one["description"]),
            one["category_id"],
            str(one["occurrence_id"]),
            str(one["due_date"]),
            int(one["amount_minor"]),
        )
        for one in held
    ]


def the_answers_evidence(
    period: PeriodFigures,
) -> list[tuple[str, str, str | None, str, str, int]]:
    """`FCT-R13`: the same dates, as the answer carries them."""
    return [
        (
            one.bill_id,
            one.description,
            one.category_id,
            one.occurrence_id,
            one.due_date.isoformat(),
            one.amount.minor_units,
        )
        for one in period.committed.occurrences
    ]


def the_routes_projections(held: list[dict[str, Any]]) -> list[tuple[str, str, int, int, int]]:
    """`FCT-R21`: the figures a projected total was built from, as the route sends them."""
    return [
        (
            str(one["category_id"]),
            str(one["name"]),
            int(one["average_minor"]),
            int(one["committed_minor"]),
            int(one["amount_minor"]),
        )
        for one in held
    ]


def the_answers_projections(
    projections: Sequence[CategoryProjection],
) -> list[tuple[str, str, int, int, int]]:
    """`FCT-R21`: the same figures, as the answer carries them."""
    return [
        (
            one.category_id,
            one.name,
            one.average.minor_units,
            one.committed.minor_units,
            one.amount.minor_units,
        )
        for one in projections
    ]


@pytest.mark.anyio
async def test_FCT_S23_the_route_answers_the_figures_the_read_answers(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`FCT-S23`, `FCT-R26`, `FCT-R31`, `SPD-R36`: the API caller and the page, one computation.

    The same household is read twice: once through the route a screen calls, and once through
    `ReadForecast`, which is the answer the dashboard's panels of phase 8 are handed. Every period's
    five figures, the dates behind the committed figure, the months the projection used, the
    per-category figures, the statement and the freshness are the same on both sides — which is what
    "one computation" means, rather than two answers that happen to agree today.
    """
    async with api.signed_in(app) as (browser, token):
        await a_household_with_a_history(browser, token=token)
        answered = await forecast.read_forecast(browser)

    assert answered.status_code == 200, answered.text
    facts: dict[str, Any] = answered.json()

    sam = await the_viewer(database)
    async with forecast.acts_on(database) as acts:
        answer = await acts.read_forecast(viewer=sam)

    assert facts["reference_month"] == str(answer.horizon.reference_month)
    assert facts["months"] == [str(one) for one in answer.months]
    assert facts["time_zone"] == "America/New_York"
    assert facts["currency"] == "USD"
    assert len(facts["periods"]) == len(answer.periods)

    for held, period in zip(facts["periods"], answer.periods, strict=True):
        assert held["month"] == str(period.month)
        assert the_routes_figures(held["spending"]) == the_answers_spending(period)
        assert the_routes_figures(held["income"]) == the_answers_income(period)
        assert the_routes_evidence(held["committed_occurrences"]) == the_answers_evidence(period)
        assert held["months_averaged"] == [str(one) for one in period.projected.months_used]
        assert the_routes_projections(held["projected_spending"]) == the_answers_projections(
            period.projected.categories
        )
        assert the_routes_projections(held["projected_income"]) == the_answers_projections(
            period.projected.income_categories
        )

    assert facts["basis"]["statement"] == answer.basis.as_words()
    assert facts["basis"]["bills_counted"] == answer.basis.bills_counted
    assert facts["basis"]["committed_total_minor"] == answer.basis.committed_total.minor_units
    assert facts["basis"]["months_averaged"] == [str(one) for one in answer.basis.months_averaged]
    assert facts["basis"]["categories_counted"] == answer.basis.categories_counted
    assert facts["basis"]["projected_total_minor"] == answer.basis.projected_total.minor_units
    assert facts["freshness"]["last_successful_sync_at"] is None
    assert facts["freshness"]["has_never_succeeded"] is True

    # And the figures themselves, so the test reads as the answer rather than as a comparison of two
    # things that might both be wrong: this month's actual, its bill, and two months of history
    # scaled to the 16 days November has left (`FCT-R16`).
    assert the_routes_figures(facts["periods"][0]["spending"]) == [
        ("ACTUAL", -8000),
        ("COMMITTED", -1599),
        ("PROJECTED", -17600),
    ]
    assert the_routes_figures(facts["periods"][1]["spending"]) == [
        ("COMMITTED", -1599),
        ("PROJECTED", -33000),
    ]
    assert facts["periods"][0]["months_averaged"] == ["2026-09", "2026-10"]
    assert facts["basis"]["bills_counted"] == 1
    assert facts["basis"]["categories_counted"] == 1
    assert facts["basis"]["months_averaged"] == ["2026-09", "2026-10"]
    assert "across 1 category, over the last 2 months" in facts["basis"]["statement"]


@pytest.mark.anyio
async def test_FCT_S01_S02_the_route_answers_the_four_months_and_the_days_in_progress(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`FCT-S01`, `FCT-S02`: the horizon the clock puts the household in, and its days.

    The clock is midnight UTC on 15 November 2026 and the household is in `America/New_York`, so the
    month in progress is 14 days old with 16 still to come (`SPD-R06`) — which is the whole reason
    those two figures are read where the household is rather than where UTC is. A month that has not
    begun has none of its days behind it and all of them ahead.
    """
    async with api.signed_in(app) as (browser, _token):
        answered = await forecast.read_forecast(browser)

    assert answered.status_code == 200, answered.text
    facts: dict[str, Any] = answered.json()
    assert facts["reference_month"] == NOVEMBER
    assert facts["months"] == THE_FOUR_MONTHS
    assert [(one["month"], one["is_in_progress"]) for one in facts["periods"]] == [
        (NOVEMBER, True),
        ("2026-12", False),
        ("2027-01", False),
        ("2027-02", False),
    ]
    assert (facts["periods"][0]["days_elapsed"], facts["periods"][0]["days_remaining"]) == (14, 16)
    assert [
        (one["days_elapsed"], one["days_remaining"]) for one in facts["periods"][1:]
    ] == THE_MONTHS_AHEAD


@pytest.mark.anyio
async def test_FCT_S24_a_viewer_reads_the_route(database: TestDatabase, app: ASGIApp) -> None:
    """`FCT-S24`, `FCT-R27`, `IDN-R12`: the route asks no role, so a Viewer is answered like any
    other member.

    A forecast is a read of the money the viewer may see (`FCT-R14`), and `FCT-R27` makes it
    readable by every member, so there is no role in this route. What a Viewer is refused is a
    *change*, which is proven where the change is (slice 6.5's `FCT-S24`); here the reader is a
    browser whose member may only read.
    """
    async with api.signed_in(app) as (browser, token):
        await a_household_with_a_history(browser, token=token)
    await identity.add_member(database, login_name="vic", created_at=forecast.NOW, role=Role.VIEWER)

    async with api.joined(app, login_name="vic") as (vic, _token):
        answered = await forecast.read_forecast(vic)

    assert answered.status_code == 200, answered.text
    assert answered.json()["months"] == THE_FOUR_MONTHS


@pytest.mark.anyio
async def test_FCT_S28_the_route_states_the_last_successful_sync_and_its_age(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`FCT-S28`, `FCT-R30`, `SPD-R24`: the instant and its age, on the wire.

    The sync is a real one — the connection is claimed and validated through the API against the
    fake bank of `003` section 4, so `SYN-R07`'s instant is one this application wrote — and the
    forecast is read twenty hours later. `FCT-R30` asks the answer to name both the sync and its
    age, and `SPD-R24` puts that on every screen that shows synced data.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (owner, owner_token):
            connection_id = await sync.a_claimed_connection(
                owner, token=owner_token, bank=bank, name="Northfield Bank"
            )
            validated = await sync.validate_connection(owner, connection_id, token=owner_token)
            assert validated.status_code == 200, validated.text

    later = api.app_on(database, clock=FixedClock(forecast.NOW + TWENTY_HOURS))
    async with api.joined(later) as (browser, _token):
        answered = await forecast.read_forecast(browser)

    assert answered.status_code == 200, answered.text
    facts: dict[str, Any] = answered.json()
    assert facts["freshness"]["last_successful_sync_at"] == forecast.NOW.isoformat()
    assert facts["freshness"]["read_at"] == (forecast.NOW + TWENTY_HOURS).isoformat()
    assert facts["freshness"]["age_seconds"] == 72000
    assert facts["freshness"]["has_never_succeeded"] is False


@pytest.mark.anyio
async def test_FCT_S35_the_route_names_the_next_sync_and_how_long_until_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`FCT-S35`, `FCT-R30`, `SYN-R21`: an active connection, and the next 06:00 in New York.

    The connection is claimed and validated through the API, so it is a real active connection, and
    the household keeps the default sync hour of 06:00. Read at the fixed clock (19:00 on the 14th,
    local), the next sync is 06:00 on the 15th, 11:00 UTC; read at 04:00 local on the 15th, it is
    that same morning's, two hours away.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (owner, owner_token):
            connection_id = await sync.a_claimed_connection(
                owner, token=owner_token, bank=bank, name="Northfield Bank"
            )
            validated = await sync.validate_connection(owner, connection_id, token=owner_token)
            assert validated.status_code == 200, validated.text
            evening = await forecast.read_forecast(owner)

    morning = api.app_on(database, clock=FixedClock(forecast.NOW + timedelta(hours=9)))
    async with api.joined(morning) as (browser, _token):
        early = await forecast.read_forecast(browser)

    assert evening.status_code == 200, evening.text
    assert evening.json()["freshness"]["next_sync_at"] == "2026-11-15T11:00:00+00:00"
    assert evening.json()["freshness"]["seconds_until_next_sync"] == 11 * 3600
    assert early.status_code == 200, early.text
    assert early.json()["freshness"]["next_sync_at"] == "2026-11-15T11:00:00+00:00"
    assert early.json()["freshness"]["seconds_until_next_sync"] == 2 * 3600


@pytest.mark.anyio
async def test_FCT_S36_no_sync_is_scheduled_when_the_only_connection_waits_on_its_owner(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`FCT-S36`, `FCT-R30`, `SYN-R26`: a lapsed subscription, and no next sync named.

    The connection succeeds once and is then answered with a `402`, which leaves it `PAYMENT_DUE`
    (`SYN-R32`). A run does not call the bank for that state, so no sync is scheduled: the answer
    still names the last successful sync, and names no next one.
    """
    with FakeBank() as bank:
        async with api.signed_in(app) as (owner, owner_token):
            connection_id = await sync.a_claimed_connection(
                owner, token=owner_token, bank=bank, name="Northfield Bank"
            )
            validated = await sync.validate_connection(owner, connection_id, token=owner_token)
            assert validated.status_code == 200, validated.text
            bank.accounts_status = 402
            lapsed = await sync.validate_connection(owner, connection_id, token=owner_token)
            assert lapsed.json()["connection"]["state"] == "PAYMENT_DUE"
            answered = await forecast.read_forecast(owner)

    assert answered.status_code == 200, answered.text
    freshness = answered.json()["freshness"]
    assert freshness["last_successful_sync_at"] == forecast.NOW.isoformat()
    assert freshness["next_sync_at"] is None
    assert freshness["seconds_until_next_sync"] is None


@pytest.mark.anyio
async def test_FCT_S36_no_sync_is_scheduled_when_no_connection_is_set_up(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`FCT-S36`, `FCT-R30`: a household with no connection at all has no next sync either."""
    async with api.signed_in(app) as (browser, _token):
        answered = await forecast.read_forecast(browser)

    assert answered.status_code == 200, answered.text
    freshness = answered.json()["freshness"]
    assert freshness["has_never_succeeded"] is True
    assert freshness["next_sync_at"] is None
    assert freshness["seconds_until_next_sync"] is None


@pytest.mark.anyio
async def test_the_route_refuses_a_request_with_no_identity_behind_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R40`, `IDN-R48`: a forecast is money data, so nobody is answered with nobody asking."""
    async with api.signed_in(app):
        pass

    async with api.client(app) as stranger:
        refused = await forecast.read_forecast(stranger)

    assert refused.status_code == 401, refused.text
    assert refused.json()["error"]["code"] == "session_expired", "the identity area's own refusal"
