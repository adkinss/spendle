"""The worker's jobs: `OPS-S10` to `S13`, over the real database (`009` section 4.3).

The pass is the worker's own, driven the way the process drives it: `build_the_days_work` over the
real schema, the real household settings and the fake bank of `003` section 4 over a real socket.
From slice 9.4 that is all four of `OPS-R12`'s jobs, the backup and retention among them. So "one
sync runs and one run record exists for it" is a fact about rows and about requests the fake
received, rather than about a double.

Five things this file is careful about.

- **The hour is the household's, not UTC's.** The sync hour is 06:00 in `America/New_York`, which is
  11:00 UTC in November: every test pins the clock to an instant and reads back what the household's
  own clock said. `OPS-S10`'s second test changes the hour through the route an Owner uses, because
  the claim is that the *setting* decides when a job runs (`OPS-R16`), and its third is the backup's
  own hour — `OPS-R32`'s second hour, which times the backup and the retention pass.
- **Two workers are two compositions.** `OPS-S11` needs them to meet, so the first worker's run is
  held inside its retry wait while the second passes: the bank's dropped call is `SYN-R42`'s, and
  that wait is the sleeper seam. So the second pass arrives while the first is running rather than
  after it, and a test that let the first finish would pass with the lock deleted.
- **A stopped instance is a clock that moved.** Nothing can tell a process that was down from a pass
  that simply has not happened yet, and `OPS-R14` is about the first: the job's own record is older
  than today's hour, so it is owed. `OPS-S12` moves the clock across the hour and passes again,
  which is what a restart at 09:00 looks like from inside.
- **A failing job really fails.** `OPS-S13` runs the worker with a key that is not the one the
  connection was stored with, which is `SYN-R33`'s re-attach case: the sync job raises
  `CredentialUnreadable` out of its own read, before anything is written, so the pass records it and
  goes on to the other three jobs.
- **One hour for four jobs, except where the hours are the point.** The household these tests
  arrange has a sync hour and a backup hour that are both 06:00, so what a pass comes to is the rule
  rather than the calendar; `OPS-S10`'s backup test is the one that gives the two hours their own
  values, and `jobs.a_pass` puts the backups a pass takes in a directory of the test's own.
"""

from __future__ import annotations

import asyncio
import base64
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.operations.domain.jobs import THE_CATCH_UP_WINDOW, JobName, JobOutcome, NotRun
from tests.support import api, identity, jobs, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

#: The household's zone and sync hour (`api.SETUP_FIELDS`, `DEFAULT_SYNC_HOUR`).
NEW_YORK = "America/New_York"
SYNC_HOUR = 6
#: 05:00 on 27 November 2026 where the household is: before the day's hour, so a connection claimed
#: now is owed today's run and has not had it.
NOW = datetime(2026, 11, 27, 10, 0, tzinfo=UTC)
#: 06:00 on 27 November where the household is (11:00 UTC): the hour the instance was up for.
YESTERDAY_AT_THE_HOUR = datetime(2026, 11, 27, 11, 0, tzinfo=UTC)
#: 05:00 on 28 November where the household is: before the hour of the day the scenarios are about.
BEFORE_THE_HOUR = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)
#: 06:00 on 28 November where the household is — `OPS-S10`'s and `OPS-S11`'s own hour.
THE_HOUR = datetime(2026, 11, 28, 11, 0, tzinfo=UTC)
#: `OPS-S12`: 09:00 where the household is, when the instance starts again after being stopped.
NINE = datetime(2026, 11, 28, 14, 0, tzinfo=UTC)
QUARTER_PAST_NINE = datetime(2026, 11, 28, 14, 15, tzinfo=UTC)
HALF_PAST_NINE = datetime(2026, 11, 28, 14, 30, tzinfo=UTC)
THREE_QUARTERS_PAST_NINE = datetime(2026, 11, 28, 14, 45, tzinfo=UTC)
#: The instant every reported transaction in this file posted, which no test here is about.
POSTED = datetime(2026, 11, 30, 14, 0, tzinfo=UTC)
CHECKING = ("1291-8823", "Everyday Checking", "USD")
#: `OPS-S13`: a second key of the right length, which is not the one the connection was stored with.
#: Thirty-two bytes, Base64, exactly as `openssl rand -base64 32` writes one.
ANOTHER_KEY = base64.b64encode(b"a-second-key-of-thirty-two-bytes").decode("ascii")
#: How long a test waits for the first worker to reach its own retry wait. The bank's dropped call
#: makes it immediate; the bound is here so a mistake fails the test rather than hanging the suite.
HOLD_SECONDS = 10.0


class RecordedWaits:
    """`SYN-R42`: the waits a run's retries made, in order, and no real sleeping."""

    def __init__(self) -> None:
        self.waits: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


class WaitsThatHold:
    """`OPS-R13`: a wait the test decides when to end, so two workers really overlap.

    The first worker's run sits inside this wait while the second worker passes, which is what makes
    "the second attempt does nothing" a fact about the lock rather than about the order the two
    happened to run in. It records the waits like `RecordedWaits`, so the run it belongs to is
    unchanged from the process's point of view.
    """

    def __init__(self) -> None:
        self.waits: list[float] = []
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.entered.set()
        await self.release.wait()


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test moves forward between two acts."""
    return FixedClock(NOW)


@pytest.fixture
def waits() -> RecordedWaits:
    """The sleeper the pass is built with, so a retry waits nothing (`SYN-R42`)."""
    return RecordedWaits()


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The API process's app, which is how these tests arrange a household and a connection.

    The household starts with both of `OPS-R32`'s hours at 06:00, so the three tests that are about
    the rule (`OPS-S11` to `S13`) have one moment to arrange rather than two. `OPS-S10`'s backup
    test builds an app of its own, because the two hours being *different* is what that test is
    about.
    """
    return api.app_on(
        database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1", DEFAULT_BACKUP_HOUR="6"
    )


def an_answer_with(
    transactions: tuple[dict[str, object], ...] = (),
    *,
    account: tuple[str, str, str] = CHECKING,
) -> str:
    """An Account Set reporting one account with these transactions (`SYN-R14`, `SYN-R24`)."""
    return sync.an_account_set_of(sync.a_reported_account(*account, transactions=transactions))


def a_reported_row(id: str, description: str, amount: str) -> dict[str, object]:
    """One reported transaction, on the instant every test in this file reports (`SYN-R34`)."""
    return sync.a_reported_transaction(
        id, posted=sync.epoch_of(POSTED), amount=amount, description=description
    )


async def a_connection_the_bank_answered_for(
    client: httpx.AsyncClient, *, token: str, bank: FakeBank, name: str
) -> str:
    """A claimed connection whose validation succeeded, so its accounts are written down (`R14`)."""
    connection_id = await sync.a_claimed_connection(client, token=token, bank=bank, name=name)
    answered = await sync.validate_connection(client, connection_id, token=token)
    assert answered.status_code == 200, answered.text
    return connection_id


async def map_an_account(
    client: httpx.AsyncClient,
    connection_id: str,
    *,
    token: str | None,
    source_account_id: str = CHECKING[0],
    name: str = "Everyday Checking",
) -> str:
    """Map one reported account to a linked account, and answer that account's id (`SYN-R15`)."""
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    assert listed.status_code == 200, listed.text
    row_id = sync.reported_account_id_for(listed, source_account_id)
    mapped = await sync.map_reported_account(client, connection_id, row_id, token=token, name=name)
    assert mapped.status_code == 200, mapped.text
    return str(mapped.json()["reported_account"]["spendle_account_id"])


def the_outcome(outcomes: tuple[JobOutcome, ...], job: JobName) -> JobOutcome:
    """One job's answer out of a pass, which is how a test reads what happened to it (`OPS-R12`)."""
    found = [one for one in outcomes if one.job is job]
    assert len(found) == 1, f"the pass answered {len(found)} times for {job}"
    return found[0]


@pytest.mark.anyio
async def test_OPS_S10_the_sync_runs_once_at_the_households_own_hour(
    database: TestDatabase, app: ASGIApp, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`OPS-S10`, `OPS-R12`, `OPS-R16`: at 06:00 where the household is, the day's sync runs once.

    The connection is claimed on the 27th, before the day's hour has come, and the pass is made at
    06:00 on the 28th — 11:00 UTC rather than 06:00 UTC, because the hour is the household's own
    (`SPD-R06`). The pass before the hour came and did nothing, which is the other half of the same
    claim; at the hour all four of `OPS-R12`'s jobs ran, once each, and each left a record of its
    own.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Northfield Bank"
            )
            await map_an_account(sam, connection_id, token=sam_token)
            reached = len(bank.requests)

            clock.set(BEFORE_THE_HOUR)
            early = await jobs.a_pass(database, clock=clock, sleeper=waits)

            clock.set(THE_HOUR)
            at_the_hour = await jobs.a_pass(database, clock=clock, sleeper=waits)

        runs = await sync.run_rows(database)
        records = await jobs.job_run_rows(database)

    assert {one.job: one.skipped for one in early} == dict.fromkeys(
        list(JobName), NotRun.BEFORE_THE_HOUR
    )
    assert [one.job for one in at_the_hour] == list(JobName)
    synced = the_outcome(at_the_hour, JobName.SYNC).run
    assert synced is not None
    assert synced.failure is None, "the day's sync failed"
    assert synced.started_at == THE_HOUR
    assert [(row["outcome"], row["started_at"]) for row in runs] == [("SUCCEEDED", THE_HOUR)]
    # Which jobs ran and how each went, as one fact rather than a sequence: all four ran at the same
    # instant, so the order the four rows come back in is not something this scenario claims.
    assert {row["job"]: row["failure"] for row in records} == dict.fromkeys(
        job.value for job in JobName
    )
    assert [row["started_at"] for row in records] == [THE_HOUR] * len(JobName)
    assert len(bank.requests) == reached + 1, "one run is one call to the bank"


@pytest.mark.anyio
async def test_OPS_S10_the_sync_hour_is_the_households_own_setting(
    database: TestDatabase, app: ASGIApp, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`OPS-S10`, `OPS-R16`: an Owner's hour is when these jobs run, and not the default 06:00.

    The hour is a household setting (`OPS-R32`), changed through the route `IDN-R11` gives an Owner,
    and the pass reads it rather than assuming one: at 02:30 the sync has not come, and at 03:00 it
    has. Nothing about the schedule is a screen's decision (`SYN-R46`) or a constant in the worker,
    which is what these two instants are here to show.
    """
    # 02:30 and 03:00 where the household is, which is 07:30 and 08:00 UTC in November.
    two_thirty = datetime(2026, 11, 28, 7, 30, tzinfo=UTC)
    three = datetime(2026, 11, 28, 8, 0, tzinfo=UTC)
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Northfield Bank"
            )
            await map_an_account(sam, connection_id, token=sam_token)

            changed = await api.change_household(
                sam, name="The Smiths", time_zone=NEW_YORK, token=sam_token, sync_hour=3
            )
            assert changed.status_code == 200, changed.text
            reached = len(bank.requests)

            clock.set(two_thirty)
            early = await jobs.a_pass(database, clock=clock, sleeper=waits)

            clock.set(three)
            on_time = await jobs.a_pass(database, clock=clock, sleeper=waits)

        runs = await sync.run_rows(database)
        records = await jobs.job_run_rows(database)

    assert the_outcome(early, JobName.SYNC).skipped is NotRun.BEFORE_THE_HOUR
    assert the_outcome(on_time, JobName.SYNC).run is not None
    assert [row["started_at"] for row in runs] == [three], "the day ran at the Owner's hour"
    assert [row["started_at"] for row in records] == [three, three]
    assert len(bank.requests) == reached + 1


@pytest.mark.anyio
async def test_OPS_S11_two_workers_at_the_hour_start_one_sync_and_leave_one_run_record(
    database: TestDatabase, app: ASGIApp, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`OPS-S11`, `OPS-R13`: two workers pass at 06:00, and exactly one of them syncs.

    The first worker's run is held inside its own retry wait — `SYN-R42`'s dropped call — while the
    second worker passes, so the two are running at one time rather than one after the other. A test
    that let the first finish would pass with the lock deleted. What the second leaves behind *for
    that job* is nothing at all: no call to the bank, no run row, no second record of a job already
    running.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Northfield Bank"
            )
            await map_an_account(sam, connection_id, token=sam_token)

            clock.set(THE_HOUR)
            bank.drops = 1
            holding = WaitsThatHold()
            the_first_worker = jobs.a_worker(database, clock=clock, sleeper=holding)
            the_second_worker = jobs.a_worker(database, clock=clock, sleeper=waits)

            running = asyncio.create_task(the_first_worker())
            await asyncio.wait_for(holding.entered.wait(), timeout=HOLD_SECONDS)
            reached = len(bank.requests)

            while_running = await the_second_worker()
            while_the_first_ran = len(bank.requests)

            holding.release.set()
            the_first = await running

        runs = await sync.run_rows(database)
        records = await jobs.job_run_rows(database)

    assert while_the_first_ran == reached, "the second worker called the bank"
    assert the_outcome(while_running, JobName.SYNC).skipped is NotRun.ALREADY_RUNNING
    assert the_outcome(the_first, JobName.SYNC).run is not None
    assert [row["outcome"] for row in runs] == ["SUCCEEDED"], "one sync is one run"
    sync_records = [row for row in records if row["job"] == JobName.SYNC.value]
    assert len(sync_records) == 1, "one run record exists for the sync"
    assert sync_records[0]["started_at"] == THE_HOUR
    assert sync_records[0]["failure"] is None
    assert len(bank.requests) == reached + 1, "the held run finished with its own retry"


@pytest.mark.anyio
async def test_OPS_S12_a_run_missed_while_the_instance_was_stopped_happens_once_and_in_the_window(
    database: TestDatabase, app: ASGIApp, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`OPS-S12`, `OPS-R14`: a start at 09:00 catches the 06:00 run up once, and not once an hour.

    The instance was up yesterday at its hour and stopped across today's, which from inside is one
    fact: the sync's own record is older than today's hour. The first pass after the start therefore
    runs it — inside the fifteen minutes the requirement gives — and the three passes that follow
    that morning find the day done: one run, not one for each hour that has passed.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Northfield Bank"
            )
            await map_an_account(sam, connection_id, token=sam_token)

            clock.set(YESTERDAY_AT_THE_HOUR)
            yesterday = await jobs.a_pass(database, clock=clock, sleeper=waits)

            clock.set(NINE)
            the_start = clock.now()
            caught_up = await jobs.a_pass(database, clock=clock, sleeper=waits)
            reached = len(bank.requests)

            later = []
            for moment in (QUARTER_PAST_NINE, HALF_PAST_NINE, THREE_QUARTERS_PAST_NINE):
                clock.set(moment)
                later.append(await jobs.a_pass(database, clock=clock, sleeper=waits))
            after_the_morning = len(bank.requests)

        runs = await sync.run_rows(database)
        records = [
            row for row in await jobs.job_run_rows(database) if row["job"] == JobName.SYNC.value
        ]

    assert the_outcome(yesterday, JobName.SYNC).run is not None
    caught_up_run = the_outcome(caught_up, JobName.SYNC).run
    assert caught_up_run is not None, "the run the stopped instance missed did not happen"
    assert caught_up_run.started_at - the_start <= THE_CATCH_UP_WINDOW
    assert all(the_outcome(one, JobName.SYNC).skipped is NotRun.ALREADY_RUN_TODAY for one in later)
    assert [row["started_at"] for row in runs] == [YESTERDAY_AT_THE_HOUR, NINE], "it ran four times"
    assert [row["started_at"] for row in records] == [YESTERDAY_AT_THE_HOUR, NINE]
    assert after_the_morning == reached, "a pass after the catch-up called the bank"


@pytest.mark.anyio
async def test_OPS_S13_a_failing_job_is_recorded_and_the_other_job_still_runs(
    database: TestDatabase, app: ASGIApp, clock: FixedClock, waits: RecordedWaits
) -> None:
    """`OPS-S13`, `OPS-R15`: the sync job cannot read the stored credential, and the pass goes on.

    The worker is run with a key that is not the one the connection was stored with, which is the
    state `SYN-R33` describes: the sync's own read refuses, before the bank is called and before any
    run is written, and the pass records what happened — the job, the instant and the error's own
    words — and runs the other three jobs in the same pass rather than stopping at the first
    failure.
    """
    with FakeBank() as bank:
        bank.account_set = an_answer_with((a_reported_row("t-1", "ACME STORE 12", "100.23"),))
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_connection_the_bank_answered_for(
                sam, token=sam_token, bank=bank, name="Northfield Bank"
            )
            await map_an_account(sam, connection_id, token=sam_token)

            clock.set(THE_HOUR)
            outcomes = await jobs.a_pass(
                database, clock=clock, sleeper=waits, ENCRYPTION_KEY=ANOTHER_KEY
            )

        runs = await sync.run_rows(database)
        records = await jobs.job_run_rows(database)

    failed = the_outcome(outcomes, JobName.SYNC).run
    assert failed is not None
    assert failed.failure is not None, "a job that failed was recorded as one that ran"
    assert failed.failure.startswith("CredentialUnreadable: ")
    assert "could not be opened with this instance's key" in failed.failure
    assert failed.started_at == THE_HOUR
    other = the_outcome(outcomes, JobName.INSIGHTS).run
    assert other is not None
    assert other.failure is None, "the pass stopped at the failing job"
    assert runs == [], "a job that never reached the bank wrote a run"
    assert {row["job"]: row["failure"] is not None for row in records} == {
        JobName.SYNC.value: True,
        JobName.INSIGHTS.value: False,
        JobName.BACKUP.value: False,
        JobName.RETENTION.value: False,
    }
    assert [row["started_at"] for row in records] == [THE_HOUR] * len(JobName)


@pytest.mark.anyio
async def test_OPS_S10_the_backup_runs_at_the_households_own_backup_hour(
    database: TestDatabase, clock: FixedClock, waits: RecordedWaits, tmp_path: Path
) -> None:
    """`OPS-S10`, `OPS-R18`, `OPS-R32`: the backup's hour is its own, and the sync's is the sync's.

    The household is set up with the instance's own defaults — the sync at 06:00 and the backup at
    03:00, in `America/New_York` — so the two hours really are two. At 02:30 neither has come; at
    03:00 the backup and the retention pass run and the sync has not; at 06:00 the two sync-side
    jobs run while the backup has already had its day. One day, two hours, four jobs — one dump is
    what says the backup ran once.
    """
    # 02:30, 03:00 and 06:00 where the household is: 07:30, 08:00 and 11:00 UTC in November.
    two_thirty = datetime(2026, 11, 28, 7, 30, tzinfo=UTC)
    three = datetime(2026, 11, 28, 8, 0, tzinfo=UTC)
    # An app of this test's own: `DEFAULT_BACKUP_HOUR` is left at the example's 03:00, because two
    # different hours are the whole of what this test is about.
    app = api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")
    async with api.signed_in(app):
        pass

    clock.set(two_thirty)
    early = await jobs.a_pass(database, clock=clock, sleeper=waits, backup_dir=tmp_path)
    clock.set(three)
    the_backups_hour = await jobs.a_pass(database, clock=clock, sleeper=waits, backup_dir=tmp_path)
    clock.set(THE_HOUR)
    the_syncs_hour = await jobs.a_pass(database, clock=clock, sleeper=waits, backup_dir=tmp_path)

    assert the_outcome(early, JobName.BACKUP).skipped is NotRun.BEFORE_THE_HOUR
    assert the_outcome(early, JobName.SYNC).skipped is NotRun.BEFORE_THE_HOUR
    ran = {one.job for one in the_backups_hour if one.run is not None}
    assert ran == {JobName.BACKUP, JobName.RETENTION}
    assert the_outcome(the_backups_hour, JobName.SYNC).skipped is NotRun.BEFORE_THE_HOUR
    taken = the_outcome(the_backups_hour, JobName.BACKUP).run
    assert taken is not None
    assert taken.started_at == three
    assert the_outcome(the_syncs_hour, JobName.SYNC).run is not None
    assert the_outcome(the_syncs_hour, JobName.INSIGHTS).run is not None
    assert the_outcome(the_syncs_hour, JobName.BACKUP).skipped is NotRun.ALREADY_RUN_TODAY
    assert [path.name for path in tmp_path.glob("*.dump")] != [], "the backup wrote no dump"
    assert len(list(tmp_path.glob("*.dump"))) == 1, "the day's backup was taken twice"
