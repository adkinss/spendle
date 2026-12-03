"""Matching a payment to a due date, over the real schema: slice 5.4 of `PLAN.md`.

`BIL-S16`'s payment half and `BIL-S19` to `S26` are held here, with `BIL-R22` to `R28` named where
a rule is what an assertion is really about. Two things are driven, and the split is this slice's:
**the acts on a bill** are `tests/support/bills.acts_on`'s, because their routes arrive with the
screens in slice 5.7 — and **the three ways a transaction arrives** (`BIL-R25`) go through the
real HTTP layer, because that is where the wiring is: a member's own entry, an import, and a sync
against the fake bank of `003` section 4. So `BIL-S23` is the test that would notice the
composition root forgetting to hand the matcher to an area.

Nothing here writes a paying transaction by hand: `tests/support/bills.mark_paid` exists for the
state slice 5.3 starts from, and every payment in this file is made by the rule this slice adds.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.bills.domain.bills import (
    DEFAULT_AMOUNT_TOLERANCE_PERCENT,
    EXACT_MATCH_PERCENT,
    BillChanges,
)
from spendle.bills.domain.detection import Cadence
from spendle.bills.domain.errors import OccurrenceIsNotPaid, OccurrenceNotFound
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support import bills as bills_api
from tests.support import categories as categories_api
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
#: `SYN-R35`: the instant a reported row posts at, which is 01:00 on 1 December in New York.
REPORTED_POSTED = datetime(2026, 12, 1, 6, 0, tzinfo=UTC)
REPORTED_LOCAL_DATE = date(2026, 12, 1)
CHECKING = "Everyday Checking"
SAVINGS = "Savings"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application with `SYN-R03`'s test-only setting on, which is how the fake is reached."""
    return api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


async def the_category(database: TestDatabase, name: str) -> str:
    """The id of one of the categories setup made (`CAT-R03`)."""
    for row in await categories_api.category_rows(database):
        if row["name"] == name:
            return str(row["id"])
    raise AssertionError(f"the household holds no category named {name}")


async def the_founder(database: TestDatabase) -> Viewer:
    """The owner setup made, as a request carries them (`SPD-R10`, `IDN-R48`).

    The acts on a bill are driven directly, so the viewer a route would resolve has to be built
    here: the same household and the same member a session belongs to, which is what makes an act
    driven this way the act a request would have made
    (`tests/integration/categories/test_rules.py` builds the same one for the same reason).
    """
    household = await identity.the_household(database)
    member = await identity.member_row(database, "sam")
    return Viewer(
        household_id=str(household["id"]),
        member_id=str(member["id"]),
        role=Role.OWNER,
        time_zone="America/New_York",
    )


async def an_account(client: httpx.AsyncClient, token: str, *, name: str = CHECKING) -> str:
    """A manual account made through the route, by its id (`ACC-R05`)."""
    made = await accounts_api.create_account(client, token=token, name=name)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def a_bill_on(
    database: TestDatabase,
    *,
    viewer: Viewer,
    account_id: str | None,
    description: str,
    next_due_date: date,
    expected_amount_minor: int = -4999,
    cadence: Cadence | None = Cadence.MONTHLY,
    match_text: str | None = None,
    amount_tolerance_percent: int = DEFAULT_AMOUNT_TOLERANCE_PERCENT,
) -> str:
    """One bill added by hand on this account, and the id it was given (`BIL-R13`)."""
    async with bills_api.acts_on(database) as acts:
        made = await acts.add(
            viewer=viewer,
            description=description,
            expected_amount_minor=expected_amount_minor,
            cadence=cadence,
            next_due_date=next_due_date,
            account_id=account_id,
            match_text=match_text,
            amount_tolerance_percent=amount_tolerance_percent,
        )
    return made.id


async def the_row_due(database: TestDatabase, *, bill_id: str, due_date: date) -> dict[str, object]:
    """The one occurrence of this bill that falls on this date, as the table holds it."""
    found = [
        row
        for row in await bills_api.occurrence_rows(database, bill_id=bill_id)
        if row["due_date"] == due_date
    ]
    assert len(found) == 1, f"{len(found)} occurrences of {bill_id} fall on {due_date}"
    return found[0]


def the_payer(row: dict[str, object]) -> str | None:
    """The transaction a row names, or nothing while it is open (`BIL-R22`)."""
    named = row["paid_transaction_id"]
    return None if named is None else str(named)


async def the_payer_of(database: TestDatabase, *, bill_id: str, due_date: date) -> str | None:
    """The transaction that has paid this bill's date, or nothing while it is open."""
    return the_payer(await the_row_due(database, bill_id=bill_id, due_date=due_date))


def the_transaction_of(answer: httpx.Response) -> str:
    """The id of the transaction a route's own answer carries (`ACC-R19`)."""
    assert answer.status_code == 201, answer.text
    return str(answer.json()["transaction"]["id"])


@pytest.mark.anyio
async def test_BIL_S19_a_payment_inside_the_tolerance_pays_the_date_and_one_outside_it_does_not(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`BIL-S19`, `BIL-R22`, `BIL-R23`: -1600 pays a -1599 date, and -1800 does not.

    Both transactions sit in the bill's account, carry the text the bill matches by, and fall
    inside one of its windows — so the amount is the only thing telling them apart, and what
    refuses the second is the 10 per cent of `BIL-R23` rather than a clause that would have
    refused it anyway. The second arrives on the following month's date rather than a day later,
    so it is judged in a window of its own: 1800 is 201 minor units from 1599, and the room is
    159.
    """
    async with api.signed_in(app) as (sam, sam_token):
        viewer = await the_founder(database)
        account_id = await an_account(sam, sam_token)
        bill_id = await a_bill_on(
            database,
            viewer=viewer,
            account_id=account_id,
            description="NETFLIX",
            match_text="NETFLIX",
            next_due_date=date(2026, 12, 5),
            expected_amount_minor=-1599,
        )
        inside = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            posted_date="2026-12-06",
            amount="-16.00",
            description="NETFLIX.COM",
        )
        outside = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            posted_date="2027-01-05",
            amount="-18.00",
            description="NETFLIX.COM",
        )
        paid_by = the_transaction_of(inside)
        the_transaction_of(outside)

    december = await the_row_due(database, bill_id=bill_id, due_date=date(2026, 12, 5))
    january = await the_row_due(database, bill_id=bill_id, due_date=date(2027, 1, 5))
    assert the_payer(december) == paid_by
    assert the_payer(january) is None, "a payment outside the tolerance pays nothing"


@pytest.mark.anyio
async def test_BIL_S20_another_account_pays_nothing_and_an_exact_match_bill_refuses_1600(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`BIL-S20`, `BIL-R22`, `BIL-R23`: the account, and then the exact match, each on its own.

    The first transaction is the one `BIL-S19` pays with — the same amount, the same text, the
    same day — and the account it sits in is the only thing that differs, so nothing else can be
    what refuses it. The second half is a bill set to require the exact amount (`BIL-R23`), whose
    text is its own so that the -1600 is judged against that bill and no other.
    """
    async with api.signed_in(app) as (sam, sam_token):
        viewer = await the_founder(database)
        checking = await an_account(sam, sam_token)
        savings = await an_account(sam, sam_token, name=SAVINGS)
        netflix = await a_bill_on(
            database,
            viewer=viewer,
            account_id=checking,
            description="NETFLIX",
            match_text="NETFLIX",
            next_due_date=date(2026, 12, 5),
            expected_amount_minor=-1599,
        )
        elsewhere = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=savings,
            posted_date="2026-12-06",
            amount="-16.00",
            description="NETFLIX.COM",
        )
        the_transaction_of(elsewhere)
        assert (
            the_payer(await the_row_due(database, bill_id=netflix, due_date=date(2026, 12, 5)))
            is None
        ), "a transaction of another account pays nothing"

        spotify = await a_bill_on(
            database,
            viewer=viewer,
            account_id=checking,
            description="SPOTIFY",
            match_text="SPOTIFY",
            next_due_date=date(2026, 12, 5),
            expected_amount_minor=-1599,
            amount_tolerance_percent=EXACT_MATCH_PERCENT,
        )
        one_unit_off = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=checking,
            posted_date="2026-12-06",
            amount="-16.00",
            description="SPOTIFY",
        )
        the_transaction_of(one_unit_off)

    assert (
        the_payer(await the_row_due(database, bill_id=spotify, due_date=date(2026, 12, 5))) is None
    ), "a bill that requires the exact amount refuses 1600 for 1599"


@pytest.mark.anyio
async def test_BIL_S21_one_transaction_pays_the_nearer_date_and_the_other_stays_open(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`BIL-S21`, `BIL-R24`: two open dates, one payment, and the date it is nearest to.

    The two dates are the bill's December and January ones and the schedule is trimmed to them, so
    the "two open occurrences" the scenario names are exactly what the match is handed. Which of
    two dates *both* of which could be paid wins is the rule's own shape, and it is held in
    `tests/unit/bills/test_matching.py`: `BIL-R18`'s rooms do not overlap for one bill's
    consecutive dates, so a schedule one cadence produces never offers that choice.
    """
    async with api.signed_in(app) as (sam, sam_token):
        viewer = await the_founder(database)
        account_id = await an_account(sam, sam_token)
        bill_id = await a_bill_on(
            database,
            viewer=viewer,
            account_id=account_id,
            description="GYM",
            next_due_date=date(2026, 12, 5),
        )
        await bills_api.keep_only_the_occurrences(
            database,
            bill_id=bill_id,
            due_dates=[date(2026, 12, 5), date(2027, 1, 5)],
        )
        made = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            posted_date="2026-12-06",
            amount="-49.99",
            description="GYM",
        )
        paid_by = the_transaction_of(made)

    held = await bills_api.occurrence_rows(database, bill_id=bill_id)
    december = await the_row_due(database, bill_id=bill_id, due_date=date(2026, 12, 5))
    january = await the_row_due(database, bill_id=bill_id, due_date=date(2027, 1, 5))
    assert the_payer(december) == paid_by, "the nearer date is the one paid"
    assert the_payer(january) is None, "and the other stays open"
    assert len(held) == 2


@pytest.mark.anyio
async def test_BIL_S22_a_transaction_marked_leave_out_of_reports_pays_nothing(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`BIL-S22`, `BIL-R22` with `ACC-R23`: the row is stored, and it pays nothing.

    The transaction meets every other condition — the account, the amount, the text and the day —
    so `BIL-R22`'s last clause is the one refusing it. The row itself is what `ACC-R23` leaves:
    still stored, still in the account's list, and out of the figures.
    """
    async with api.signed_in(app) as (sam, sam_token):
        viewer = await the_founder(database)
        account_id = await an_account(sam, sam_token)
        bill_id = await a_bill_on(
            database,
            viewer=viewer,
            account_id=account_id,
            description="GYM",
            next_due_date=date(2026, 12, 5),
        )
        marked = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            posted_date="2026-12-06",
            amount="-49.99",
            description="GYM",
            excluded_from_reports=True,
        )
        the_transaction_of(marked)

    assert await the_payer_of(database, bill_id=bill_id, due_date=date(2026, 12, 5)) is None
    stored = await accounts_api.transaction_rows(database, account_id=account_id)
    assert len(stored) == 1
    assert stored[0]["description"] == "GYM"
    assert stored[0]["excluded_from_reports"] is True


@pytest.mark.anyio
async def test_BIL_S16_a_payment_six_days_early_pays_the_monthly_bill_and_not_the_weekly_one(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`BIL-S16`, `BIL-R18` read by `BIL-R22`: the window decides which bill a payment pays.

    The window half of this scenario is `test_due_dates.py`'s, where `BIL-R18` is read on its own;
    this is the `THEN` it deferred to slice 5.4. Both bills fall due on the same day and share an
    account, and each transaction carries its own bill's text, so the only thing between the two
    payments is the cadence of the bill each is judged against.
    """
    async with api.signed_in(app) as (sam, sam_token):
        viewer = await the_founder(database)
        account_id = await an_account(sam, sam_token)
        monthly = await a_bill_on(
            database,
            viewer=viewer,
            account_id=account_id,
            description="RENT",
            next_due_date=date(2027, 1, 10),
        )
        weekly = await a_bill_on(
            database,
            viewer=viewer,
            account_id=account_id,
            description="MARKET",
            cadence=Cadence.WEEKLY,
            next_due_date=date(2027, 1, 10),
        )
        early_for_the_monthly = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            posted_date="2027-01-04",
            amount="-49.99",
            description="RENT",
        )
        early_for_the_weekly = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            posted_date="2027-01-04",
            amount="-49.99",
            description="MARKET",
        )
        paid_by = the_transaction_of(early_for_the_monthly)
        the_transaction_of(early_for_the_weekly)

    assert (
        the_payer(await the_row_due(database, bill_id=monthly, due_date=date(2027, 1, 10)))
        == paid_by
    ), "six days early is inside a monthly window"
    assert {
        the_payer(row) for row in await bills_api.occurrence_rows(database, bill_id=weekly)
    } == {None}, "six days early is outside a weekly window"


SYNC_ACCOUNT_ID = "1291-8823"
LINKED_NAME = "Northfield Checking"


def an_answer_reporting(*rows: dict[str, object]) -> str:
    """An Account Set in which the source reports these transactions on one account (`SYN-R24`)."""
    return sync.an_account_set_of(
        sync.a_reported_account(SYNC_ACCOUNT_ID, CHECKING, "USD", transactions=rows)
    )


async def a_mapped_connection(
    client: httpx.AsyncClient, *, token: str, bank: FakeBank
) -> tuple[str, str]:
    """A connection the bank answered for, and its account mapped to a linked one (`SYN-R15`)."""
    connection_id = await sync.a_claimed_connection(client, token=token, bank=bank)
    answered = await sync.validate_connection(client, connection_id, token=token)
    assert answered.status_code == 200, answered.text
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    assert listed.status_code == 200, listed.text
    row_id = sync.reported_account_id_for(listed, SYNC_ACCOUNT_ID)
    mapped = await sync.map_reported_account(
        client, connection_id, row_id, token=token, name=LINKED_NAME
    )
    assert mapped.status_code == 200, mapped.text
    return connection_id, str(mapped.json()["reported_account"]["spendle_account_id"])


@pytest.mark.anyio
async def test_BIL_S23_matching_runs_for_a_new_transaction_an_import_and_a_sync(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`BIL-S23`, `BIL-R25`: the three ways a transaction is created, and each one pays its date.

    A member's own entry and an import reach the accounts area's own acts; a sync reaches the same
    matcher from another area, through the port the composition root hands it. Each row carries
    its own bill's text and falls on its own bill's date, so a path that forgot to run matching
    leaves one date open and this test says which. The reported row is stored on the linked
    account the mapping made, which is why that bill is added after the mapping and before the
    sync.
    """
    with FakeBank(
        account_set=an_answer_reporting(
            sync.a_reported_transaction(
                "1291-8823-1",
                posted=sync.epoch_of(REPORTED_POSTED),
                amount="-49.99",
                description="BANK FEE",
            )
        )
    ) as bank:
        async with api.signed_in(app) as (sam, sam_token):
            viewer = await the_founder(database)
            account_id = await an_account(sam, sam_token)

            by_hand = await a_bill_on(
                database,
                viewer=viewer,
                account_id=account_id,
                description="GYM",
                next_due_date=date(2026, 12, 5),
            )
            typed = await accounts_api.create_transaction(
                sam,
                token=sam_token,
                account_id=account_id,
                posted_date="2026-12-05",
                amount="-49.99",
                description="GYM",
            )
            by_hand_paid_by = the_transaction_of(typed)

            imported_bill = await a_bill_on(
                database,
                viewer=viewer,
                account_id=account_id,
                description="CLOUD",
                match_text="CLOUD",
                next_due_date=date(2027, 1, 10),
            )
            imported = await accounts_api.import_csv(
                sam,
                token=sam_token,
                account_id=account_id,
                content=accounts_api.a_csv("2027-01-10,CLOUD STORAGE,-49.99"),
            )
            assert imported.status_code == 201, imported.text
            assert imported.json()["report"]["imported"] == 1

            connection_id, linked_account_id = await a_mapped_connection(
                sam, token=sam_token, bank=bank
            )
            synced_bill = await a_bill_on(
                database,
                viewer=viewer,
                account_id=linked_account_id,
                description="BANK FEE",
                match_text="BANK FEE",
                next_due_date=REPORTED_LOCAL_DATE,
            )
            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text
            assert synced.json()["run"]["added"] == 1

    assert (
        the_payer(await the_row_due(database, bill_id=by_hand, due_date=date(2026, 12, 5)))
        == by_hand_paid_by
    ), "a transaction a member entered"
    assert (
        the_payer(await the_row_due(database, bill_id=imported_bill, due_date=date(2027, 1, 10)))
        is not None
    ), "a transaction an import stored"
    assert (
        the_payer(await the_row_due(database, bill_id=synced_bill, due_date=REPORTED_LOCAL_DATE))
        is not None
    ), "a transaction a sync stored"


async def a_paid_date_of(
    database: TestDatabase,
    client: httpx.AsyncClient,
    token: str,
    *,
    viewer: Viewer,
    account_id: str,
    due_date: date,
    description: str = "GYM",
) -> tuple[str, dict[str, object], str]:
    """A bill due on this date, a transaction that pays it, and both ids.

    Three of the scenarios below start from a paid date, and this is the same three steps each
    time: the bill, the transaction through the route, and the row the payment landed on — so what
    they prove afterwards is about the act each is named for rather than about how the payment was
    made.
    """
    bill_id = await a_bill_on(
        database,
        viewer=viewer,
        account_id=account_id,
        description=description,
        next_due_date=due_date,
    )
    made = await accounts_api.create_transaction(
        client,
        token=token,
        account_id=account_id,
        posted_date=due_date.isoformat(),
        amount="-49.99",
        description=description,
    )
    paid_by = the_transaction_of(made)
    row = await the_row_due(database, bill_id=bill_id, due_date=due_date)
    assert the_payer(row) == paid_by
    return bill_id, row, paid_by


@pytest.mark.anyio
async def test_BIL_S24_unlinking_a_paid_date_by_hand_opens_it_and_records_the_act(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`BIL-S24`, `BIL-R26`, `BIL-R27`: the date opens, the transaction is untouched, one record.

    The refusals `BIL-R26`'s own act makes are held here too: a date no transaction pays has
    nothing to unlink, and an id that names no occurrence is not found — so a member cannot unlink
    their way into a state the rule does not describe.
    """
    async with api.signed_in(app) as (sam, sam_token):
        viewer = await the_founder(database)
        account_id = await an_account(sam, sam_token)
        bill_id, paid_row, paid_by = await a_paid_date_of(
            database,
            sam,
            sam_token,
            viewer=viewer,
            account_id=account_id,
            due_date=date(2026, 12, 5),
        )
        before = await accounts_api.transaction_row(database, paid_by)
        assert before is not None

        async with bills_api.acts_on(database) as acts:
            opened = await acts.unlink(viewer=viewer, occurrence_id=str(paid_row["id"]))
            assert opened.id == str(paid_row["id"])
            assert opened.paid_transaction_id is None

            with pytest.raises(OccurrenceIsNotPaid):
                await acts.unlink(viewer=viewer, occurrence_id=str(paid_row["id"]))
            with pytest.raises(OccurrenceNotFound):
                await acts.unlink(viewer=viewer, occurrence_id=bills_api.new_id())

    assert await the_payer_of(database, bill_id=bill_id, due_date=date(2026, 12, 5)) is None
    assert await accounts_api.transaction_row(database, paid_by) == before, "unchanged in every way"
    recorded = await identity.audit_rows(database, kind="bill_occurrence_unlinked")
    assert len(recorded) == 1, "one record names the act"
    assert str(recorded[0]["acting_member_id"]) == viewer.member_id
    assert [
        (str(row["bill_id"]), str(row["transaction_id"]))
        for row in await bills_api.unmatch_rows(database)
    ] == [(bill_id, paid_by)], "and the pair is refused from then on"


@pytest.mark.anyio
async def test_BIL_S25_a_transaction_a_member_unmatched_is_not_matched_to_that_bill_again(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`BIL-S25`, `BIL-R27`: matching runs again, and the refused pair is left where it is.

    The second run comes from `BIL-R25`'s recomputation — a change of the bill — rather than from
    a second transaction, because a second transaction would pay the date and hide which pair was
    refused. The change moves the description and leaves the match text, the amount, the account
    and the date where they were, so the row still meets every condition of `BIL-R22` and only the
    member's own refusal stands between it and the date.
    """
    async with api.signed_in(app) as (sam, sam_token):
        viewer = await the_founder(database)
        account_id = await an_account(sam, sam_token)
        bill_id, paid_row, paid_by = await a_paid_date_of(
            database,
            sam,
            sam_token,
            viewer=viewer,
            account_id=account_id,
            due_date=date(2026, 12, 5),
        )
        async with bills_api.acts_on(database) as acts:
            await acts.unlink(viewer=viewer, occurrence_id=str(paid_row["id"]))
        async with bills_api.acts_on(database) as acts:
            await acts.change(
                viewer=viewer,
                bill_id=bill_id,
                changes=BillChanges(sent=frozenset({"description"}), description="GYM PLUS"),
            )

    held = await bills_api.occurrence_rows(database, bill_id=bill_id)
    assert [the_payer(row) for row in held] == [None] * len(held), "nothing was paid again"
    assert (
        the_payer(await the_row_due(database, bill_id=bill_id, due_date=date(2026, 12, 5))) is None
    )
    assert await bills_api.count_of(database, "bill_unmatches") == 1
    still_open = await the_row_due(database, bill_id=bill_id, due_date=date(2026, 12, 5))
    assert still_open["due_date"] == date(2026, 12, 5)
    assert paid_by not in {str(row["paid_transaction_id"]) for row in held}


@pytest.mark.anyio
async def test_BIL_S26_matching_changes_nothing_about_the_transaction_it_paid_with(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`BIL-S26`, `BIL-R28`: the four facts a member owns, and a bill that is still there.

    Matching runs a second time over the same row, and what is held is that the row's category,
    its payee, its note and its amount are exactly what they were — and that the bill and every
    date it was holding are still there, which is the other half of `BIL-R28`.
    """
    async with api.signed_in(app) as (sam, sam_token):
        viewer = await the_founder(database)
        account_id = await an_account(sam, sam_token)
        groceries = await the_category(database, "Groceries")
        bill_id = await a_bill_on(
            database,
            viewer=viewer,
            account_id=account_id,
            description="GYM",
            next_due_date=date(2026, 12, 5),
        )
        made = await accounts_api.create_transaction(
            sam,
            token=sam_token,
            account_id=account_id,
            posted_date="2026-12-06",
            amount="-49.99",
            description="GYM",
            payee="The Gym",
            note="monthly",
            category_id=groceries,
        )
        paid_by = the_transaction_of(made)
        before = await accounts_api.transaction_row(database, paid_by)
        assert before is not None
        assert (
            the_payer(await the_row_due(database, bill_id=bill_id, due_date=date(2026, 12, 5)))
            == paid_by
        )

        async with bills_api.acts_on(database) as acts:
            await acts.change(
                viewer=viewer,
                bill_id=bill_id,
                changes=BillChanges(sent=frozenset({"description"}), description="GYM PLUS"),
            )

    after = await accounts_api.transaction_row(database, paid_by)
    assert after is not None
    for fact in ("category_id", "payee", "note", "amount_minor", "description"):
        assert after[fact] == before[fact], fact
    assert str(after["category_id"]) == groceries
    held = await bills_api.occurrence_rows(database, bill_id=bill_id)
    assert await bills_api.bill_row(database, bill_id) is not None
    assert len({row["due_date"] for row in held}) == 12
    assert [the_payer(row) for row in held if row["due_date"] == date(2026, 12, 5)] == [paid_by], (
        "the date it paid is still paid, and by it"
    )
