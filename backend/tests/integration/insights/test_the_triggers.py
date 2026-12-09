"""`INS-R09`'s events and its ask: `INS-S09`, the sync, the import and the member who asks (7.4g2).

The engine has a run of its own (`RunTheInsights`, slice 7.3) and `INS-R09` gives it four moments.
Three are here: a sync that succeeded, an import that stored its file, and a member who asked for
the recomputation. The fourth is a new day, which is 7.4g3's — the once-a-day job the worker runs —
and that half of `INS-S09` is proved where that job is written.


Everything goes through the real application: the real routes, the fake bank of `003` section 4
over a real socket, a file read by the real import, and databases the real migrations made. What
each test watches is the one thing a trigger can be judged by — a finding that is present *only*
because the moment happened — because nothing else in these requests writes an insight.


The finding is always `BANK_FEES`, and its size is how a test tells whose row it holds. `INS-R20`
makes one finding per household out of the fees category, so a second fee row does not make a
second finding: it makes the one finding bigger (`INS-R11`). The rule's month is a twelfth of four
quarters (`INS-R20`), so a row of `-12.00` is `400` minor units a month and two are `800` — which is
how each moment says what it stored. Every row is inside the ninety days counted back from the
reference day, the 16th of December, and the household's days are its own (`SPD-R05`).

**The fee is deliberately small, and that is not an accident of arithmetic.** `INS-R17` needs a
month at least `5000` minor units and 25 per cent above the household's own three-month average, and
a household that has just been set up has no average at all — so a first month of any size would
make `CATEGORY_ABOVE_USUAL` fire beside the fees, and a test about *when the engine ran* would be
reading two findings and guessing which row is whose. At `$12.00` a row the fees category's month is
under the rule's bar however many rows these tests store, so `BANK_FEES` is the one finding a run
makes over this household — which its own `evidence` confirms, one row per moment.


The fees category comes from setup, as `CAT-R03` makes it, and the rule that puts a row in it is the
household's own (`CAT-R16`): a synced row carries no category and a CSV maps no category column
(`ACC-R39`), so both ask the household's rules. That rule is written straight to the schema, the way
`tests/support/categories.py` writes the state a test starts from — the subject here is the moment
the engine runs and not the rule that fed it.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import api, categories, identity, insights, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

#: `SPD-R05`: the instant these tests call now, and the day `INS-R20`'s ninety days are counted back
#: from, because the household's days are its own.
NOW = datetime(2026, 12, 16, 13, 0, tzinfo=UTC)
#: `INS-R27`: a window wide enough for the one finding these tests have.
A_PAGE = 20
#: `INS-R20`: the fee each moment stores, and the day the sync's and the ask's are posted on. It is
#: small on purpose, so the fees keep under `INS-R17`'s bar and `BANK_FEES` is the one finding.
THE_FEE_MINOR = -1200
THE_SYNCED_ON = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)
THE_IMPORTED_ROW = "2026-12-11,SERVICE FEE,-12.00"
THE_ASKED_FOR_ON = date(2026, 12, 12)
#: `INS-R20`: what one row of that fee is worth a month, and what two of them are.
ONE_FEE_A_MONTH = 400
TWO_FEES_A_MONTH = 800
#: `SYN-R14`: the account a fake bank reports, as the source names it.
THE_CHECKING = ("1291-8823", "Everyday Checking", "USD")


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the day the ninety days are counted back from."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application, with `SYN-R03`'s test-only setting on so the fake bank is reachable."""
    return api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


async def the_fees_category_id(database: TestDatabase) -> str:
    """`CAT-R03`, `CAT-R37`: the category setup made as "Fees", which `INS-R20` tracks by id."""
    found = [
        row
        for row in await categories.category_rows(database)
        if row["default_name"] == insights.THE_FEES_NAME
    ]
    assert len(found) == 1, f"{len(found)} categories carry the setup name of the fees category"
    return str(found[0]["id"])


async def a_rule_for_the_fees(database: TestDatabase) -> None:
    """`CAT-R15`, `CAT-R16`: the rule that gives a row whose description says FEE the fees category.

    Neither a synced row nor an imported one carries a category of its own, so this is what makes
    either of them a row `INS-R20` can see.
    """
    household_id = str((await identity.the_household(database))["id"])
    await categories.add_rule(
        database,
        household_id=household_id,
        category_id=await the_fees_category_id(database),
        priority=1,
        description_test="CONTAINS",
        description_value="FEE",
    )


def a_reported_fee() -> str:
    """`SYN-R24`: an Account Set whose checking account holds one fee and nothing else."""
    return sync.an_account_set_of(
        sync.a_reported_account(
            *THE_CHECKING,
            transactions=(
                sync.a_reported_transaction(
                    "1291-8823-1",
                    posted=sync.epoch_of(THE_SYNCED_ON),
                    amount="-12.00",
                    description="MONTHLY ACCOUNT FEE",
                ),
            ),
        )
    )


async def a_mapped_connection(client: httpx.AsyncClient, *, token: str, bank: FakeBank) -> str:
    """`SYN-S06`, `SYN-R15`: a claimed connection whose checking account is mapped, so a run stores.

    `SYN-R14`'s validation is what writes the reported accounts down and `SYN-R15`'s mapping is what
    makes this connection's rows ones the sync may store, so both are acts a test makes rather than
    rows it writes.
    """
    connection_id = await sync.a_claimed_connection(client, token=token, bank=bank)
    assert (await sync.validate_connection(client, connection_id, token=token)).status_code == 200
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    row_id = sync.reported_account_id_for(listed, THE_CHECKING[0])
    mapped = await sync.map_reported_account(
        client, connection_id, row_id, token=token, name=THE_CHECKING[1]
    )
    assert mapped.status_code == 200, mapped.text
    return connection_id


async def a_statement_account(client: httpx.AsyncClient, *, token: str) -> str:
    """`ACC-R05`: a manual account, which is where an imported statement's rows go."""
    made = await accounts_api.create_account(client, token=token, name="Statement Account")
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def the_one_finding(client: httpx.AsyncClient) -> dict[str, Any]:
    """`INS-R20`, `INS-R29`: the household's one finding, as this member's list answers it."""
    read = await insights.read_the_list(client, limit=A_PAGE)
    assert read.status_code == 200, read.text
    held = read.json()["insights"]
    assert [one["insight"]["rule"] for one in held] == ["BANK_FEES"], held
    return dict(held[0])


def the_monthly_estimate(one: dict[str, Any]) -> int:
    """`INS-R20`, `INS-R29`: what that finding is worth a month — its window over three months."""
    estimate = one["insight"]["estimate"]
    assert estimate is not None, "a BANK_FEES finding carries an estimate (`INS-R04`)"
    return int(estimate["amount_minor"])


async def the_fee_a_member_arranged(database: TestDatabase, *, account_id: str) -> None:
    """`ACC-R18`, `INS-R20`: one fee row written as the real row it is, for a moment to find."""
    household_id = str((await identity.the_household(database))["id"])
    async with insights.committed(database) as connection:
        await insights.add_fee_charge(
            connection,
            household_id,
            account_id,
            on=THE_ASKED_FOR_ON,
            category_id=await the_fees_category_id(database),
            amount_minor=THE_FEE_MINOR,
        )


@pytest.mark.anyio
async def test_INS_S09_the_engine_runs_after_a_sync_and_after_an_import(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`INS-S09`, `INS-R09`: the two events, each proved by the finding its own row made.

    Nothing else in either request writes an insight, so what the list holds afterwards is what the
    moment stored: the sync's fee row is the first, the file's is the second, and between them the
    one finding is a month bigger rather than a second finding (`INS-R11`).


    The arrangement is what makes the first assertion worth making. The row lives in a database the
    sync's own transaction wrote, and the engine reads it through a transaction of its own, so a
    trigger called *inside* the sync's transaction would find nothing and this test would fail —
    which is the ordering the design note pins as the load-bearing part of this slice.
    """
    with FakeBank(account_set=a_reported_fee()) as bank:
        async with api.signed_in(app) as (sam, sam_token):
            await a_rule_for_the_fees(database)
            assert (await insights.read_the_list(sam, limit=A_PAGE)).json()["insights"] == [], (
                "no run has happened yet, so the household holds no finding"
            )

            connection_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text
            assert synced.json()["run"]["outcome"] == "SUCCEEDED", synced.text
            assert the_monthly_estimate(await the_one_finding(sam)) == ONE_FEE_A_MONTH

            account_id = await a_statement_account(sam, token=sam_token)
            imported = await accounts_api.import_csv(
                sam,
                token=sam_token,
                account_id=account_id,
                content=accounts_api.a_csv(THE_IMPORTED_ROW),
            )
            assert imported.status_code == 201, imported.text
            assert the_monthly_estimate(await the_one_finding(sam)) == TWO_FEES_A_MONTH


@pytest.mark.anyio
async def test_INS_S09_the_engine_runs_when_a_member_asks_for_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`INS-R09`'s fourth moment, `INS-R07`: the ask is what ran it, and asking twice finds once.

    The fee is arranged where a row is (`ACC-R18`) and no other call in this test runs the engine,
    so the finding is there because of the ask and nothing else. The second ask changes nothing:
    the deduplication key makes a repeated run one finding rather than two.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await a_statement_account(sam, token=sam_token)
        await the_fee_a_member_arranged(database, account_id=account_id)
        assert (await insights.read_the_list(sam, limit=A_PAGE)).json()["insights"] == []

        asked = await insights.run_the_insights(sam, token=sam_token)
        assert asked.status_code == 204, asked.text
        assert the_monthly_estimate(await the_one_finding(sam)) == ONE_FEE_A_MONTH

        again = await insights.run_the_insights(sam, token=sam_token)
        assert again.status_code == 204, again.text
        assert the_monthly_estimate(await the_one_finding(sam)) == ONE_FEE_A_MONTH


@pytest.mark.anyio
async def test_INS_R09_a_viewer_may_not_ask_and_no_engine_runs(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`IDN-R50`, `SPD-R10`: the ask has a role, and the refusal comes before the engine runs.

    `INS-R25` opens the acts on a finding to a `VIEWER`; asking for a recomputation is not one of
    them, so the writer's refusal of `IDN-R50` stands and names the role. The fee that would be
    found is arranged and the viewer's list is empty afterwards: a refusal that ran the engine
    anyway would not be a refusal.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await a_statement_account(sam, token=sam_token)
        await the_fee_a_member_arranged(database, account_id=account_id)
        await identity.add_member(database, login_name="robin", created_at=NOW, role=Role.VIEWER)

        async with api.joined(app, login_name="robin") as (robin, robin_token):
            refused = await insights.run_the_insights(robin, token=robin_token)

            assert refused.status_code == 403, refused.text
            assert refused.json()["error"]["code"] == "forbidden"
            assert "Viewer" in refused.json()["error"]["message"]
            assert "VIEWER" not in refused.json()["error"]["message"]
            assert (await insights.read_the_list(robin, limit=A_PAGE)).json()["insights"] == []
