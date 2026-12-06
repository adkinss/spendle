"""What the log holds: `OPS-S29`, `OPS-S30` and `OPS-R38` — `OPS-R37` and `OPS-R38`.

`OPS-R37` is a promise about the container's own output and `OPS-R38` is the switch that raises its
level; this file reads the lines the process really writes, through the same handler, formatter and
redactor the process installs, over a stream the test keeps. What is asserted is what a reader of
`docker compose logs api worker` would see rather than a captured record, and nothing of ours is
doubled (`PLAN.md` section 4).

Three things here are decisions rather than quotations, and each is in the slice's note:

- **A sync writes no line of its own, and that is not a hole in the test.** `OPS-S29` is about what
  the log does *not* hold: the bank's figures reach the rows and the run's record and never a line.
  The log is not empty — the claim of the connection wrote its own line — and every line of it is
  read, so the promise is held against a log rather than against nothing.
- **The raised line is written through the process's own formatter.** No use case logs a household
  figure today, so what the switch moves is what a line *may* carry rather than what one does; the
  test writes such a line with the field names `OPS-R37` names and reads it back through the real
  redactor, which is the thing the switch decides.
- **The worker's read is the act it performs before its first pass** (`TheDaysWork.start`), over the
  setting the API's own route wrote. `_pass_after_pass` never returns, so the loop is not what is
  tested; the read, the holder and the setting are.
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
from datetime import UTC, datetime
from urllib.parse import urlsplit

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.identity.domain.audit import SETTINGS_CHANGED_KIND
from spendle.operations.adapters.logging import REDACTED, configure_logging
from spendle.shared.domain.log_detail import LogDetail
from tests.support import api, identity, jobs, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
#: The account the bank reports, as the three parts `sync.a_reported_account` takes.
CHECKING = ("1291-8823", "Everyday Checking", "USD")
#: `OPS-R37`: the household's own figures, as the rows the bank reports carry them — an id, the
#: amount it was sent as, and the description that came with it.
REPORTED = (
    ("1291-8823-1", "100.23", "ACME STORE 12"),
    ("1291-8823-2", "-4.005", "COFFEE BAR"),
    ("1291-8823-3", "2500.00", "PAYROLL"),
)
#: The credential a connection is stored with, in the shape `SYN-R11` names: a field whose name says
#: it holds one, read at both levels so the raise cannot be a way round the redaction.
AN_ACCESS_URL = "https://user:bridge-password@bridge.example/simplefin"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def detail() -> LogDetail:
    """`OPS-R38`: the process's own logging switch, which the application is built around."""
    return LogDetail()


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock, detail: LogDetail) -> ASGIApp:
    """The application with `SYN-R03`'s test-only setting on, holding `detail` as its switch."""
    return api.app_on(database, clock=clock, log_detail=detail, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


@pytest.fixture
def log(app: ASGIApp, detail: LogDetail) -> io.StringIO:
    """The log, over a stream a test reads: the same handler, formatter and holder (`OPS-R37`).

    `build` configures the log as the application is made, and this configures it again over a
    stream of the test's own, handing it the same holder — so what is read is the line the process
    would write, and the switch the process would write it at.
    """
    written = io.StringIO()
    configure_logging(level="info", stream=written, detail=detail)
    return written


def lines_of(written: str) -> list[dict[str, object]]:
    """The structured lines a write left, as a reader of the container's output sees them."""
    read = [json.loads(line) for line in written.splitlines() if line.startswith("{")]
    assert all(isinstance(line, dict) for line in read)
    return read


def fields_of(line: dict[str, object]) -> dict[str, object]:
    """The fields a line carries; a line with nothing to add has no such key at all."""
    fields = line.get("fields", {})
    assert isinstance(fields, dict)
    return fields


def an_answer_with_the_three_rows() -> str:
    """The bank's answer of `SYN-S36`: one account, with the three rows of `REPORTED` on it."""
    return sync.an_account_set_of(
        sync.a_reported_account(
            *CHECKING,
            balance="4215.60",
            transactions=tuple(
                sync.a_reported_transaction(
                    row_id, posted=sync.epoch_of(NOW), amount=amount, description=description
                )
                for row_id, amount, description in REPORTED
            ),
        )
    )


async def a_mapped_connection(
    client: httpx.AsyncClient, *, token: str, bank: FakeBank
) -> tuple[str, str]:
    """A claimed connection whose bank answered, and its checking account mapped (`SYN-R15`)."""
    connection_id = await sync.a_claimed_connection(client, token=token, bank=bank)
    answered = await sync.validate_connection(client, connection_id, token=token)
    assert answered.status_code == 200, answered.text
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    row_id = sync.reported_account_id_for(listed, CHECKING[0])
    mapped = await sync.map_reported_account(
        client, connection_id, row_id, token=token, name=CHECKING[1]
    )
    assert mapped.status_code == 200, mapped.text
    return connection_id, str(mapped.json()["reported_account"]["spendle_account_id"])


def write_a_line_about_a_transaction(written: io.StringIO) -> dict[str, object]:
    """One line of the kind `OPS-R38` raises the level for, through the process's own formatter.

    The fields are the household's own figures `OPS-R37` names — an account's name, a transaction's
    description and its amount — beside a credential, so what is asserted is what the container's
    output holds for such a line: a raise shows the first three and never the fourth. The stream is
    emptied first, so the line read back is this one and not whatever the application wrote before
    it.
    """
    written.truncate(0)
    written.seek(0)
    logging.getLogger("spendle.sync.application.syncing").info(
        "stored a reported transaction",
        extra={
            "fields": {
                "account_name": CHECKING[1],
                "description": REPORTED[0][2],
                "amount": REPORTED[0][1],
                "access_url": AN_ACCESS_URL,
            }
        },
    )
    lines = lines_of(written.getvalue())
    assert len(lines) == 1, f"one line was expected, wrote {written.getvalue()!r}"
    return lines[0]


@pytest.mark.anyio
async def test_OPS_S29_a_successful_sync_and_a_failing_one_hold_no_figure_and_no_credential(
    database: TestDatabase, app: ASGIApp, log: io.StringIO, clock: FixedClock
) -> None:
    """`OPS-S29`, `OPS-R37`: the log after both syncs, held to the five things it may not carry."""
    with FakeBank() as bank:
        bank.account_set = an_answer_with_the_three_rows()
        access_url = bank.access_url
        claim_path = urlsplit(bank.claim_address).path
        password = urlsplit(access_url).password or ""
        assert password, "the fake's Access URL carries no credentials to hold the log to"

        async with api.signed_in(app) as (sam, sam_token):
            connection_id, _account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)

            succeeded = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert succeeded.status_code == 200, succeeded.text
            assert succeeded.json()["run"]["added"] == len(REPORTED), "no rows were stored"

            # The same connection an hour later, with the bank refusing the call: `SYN-R47`'s failed
            # run. One connection is synced at most once an hour (`SYN-R22`), so the second sync
            # waits the hour an Owner would wait.
            bank.accounts_status = 402
            failed = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            assert failed.status_code == 200, failed.text
            assert failed.json()["run"]["outcome"] == "FAILED"

        written = log.getvalue()

    # The log is not empty — the claim wrote its own line, redacted — and every line of it is a
    # structured object rather than a sentence (`OPS-R37`).
    lines = lines_of(written)
    assert lines, "nothing was written at all, so there is no log to hold anything to"
    for line in lines:
        assert {"time", "level", "logger", "message"} <= set(line)

    # None of the five things `OPS-R37` names is anywhere in it: the Access URL the connection was
    # stored with, the password inside it, a transaction's description, an amount, and an account's
    # name.
    for hidden in (
        access_url,
        password,
        *(row[1] for row in REPORTED),
        *(row[2] for row in REPORTED),
        CHECKING[1],
    ):
        assert hidden not in written, f"{hidden!r} reached the log at its normal level"
    # The claim's own line names the host and no more: the path of a claim address is the Bridge's
    # one-time token, which `SYN-R11` forbids a line to hold.
    assert claim_path not in written


@pytest.mark.anyio
async def test_OPS_S30_the_switch_raises_the_detail_and_the_credentials_stay_out(
    database: TestDatabase, app: ASGIApp, log: io.StringIO
) -> None:
    """`OPS-S30`, `OPS-R38`: the setting is the switch, the detail appears, the trail says so."""
    async with api.signed_in(app) as (owner, owner_token):
        # `OPS-R37`: at the normal level a line carries none of the household's figures, though the
        # credential it names is redacted there as much as at the raised level...
        at_the_normal_level = fields_of(write_a_line_about_a_transaction(log))
        assert "account_name" not in at_the_normal_level
        assert "description" not in at_the_normal_level
        assert "amount" not in at_the_normal_level
        assert at_the_normal_level["access_url"] == REDACTED

        # ...and the fifth setting is what raises it (`OPS-R38`).
        turned_on = await api.change_household(
            owner,
            name=str(api.SETUP_FIELDS["household_name"]),
            time_zone=str(api.SETUP_FIELDS["time_zone"]),
            token=owner_token,
            detailed_logging=True,
        )
        assert turned_on.status_code == 200, turned_on.text

        # The raise takes effect on the next line rather than at the next restart: the switch and
        # the setting are one holder, and moving the setting moved it.
        raised = fields_of(write_a_line_about_a_transaction(log))
        assert raised["account_name"] == CHECKING[1]
        assert raised["description"] == REPORTED[0][2]
        assert raised["amount"] == REPORTED[0][1]

        # `OPS-R38`'s third clause: a credential is still redacted at the raised level.
        assert raised["access_url"] == REDACTED

        # And the change is in the trail, with the member and both values (`OPS-R34`).
        recorded = await identity.audit_rows(database, SETTINGS_CHANGED_KIND)
        assert [one["details"]["changes"] for one in recorded] == [
            [{"setting": "detailed_logging", "from": False, "to": True}]
        ]


@pytest.mark.anyio
async def test_OPS_R38_the_worker_reads_the_households_switch_before_its_first_pass(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`OPS-R38`: a worker starts at the level the household's own setting is at, both ways.

    What is asked is the act the worker performs before its first pass (`TheDaysWork.start`), over
    the setting the API's own route wrote — so "the worker reads the switch" is a fact about a
    setting, a use case over the real database and a holder rather than about a second reader built
    for the test.
    """
    async with api.signed_in(app) as (owner, owner_token):
        turned_on = await api.change_household(
            owner,
            name=str(api.SETUP_FIELDS["household_name"]),
            time_zone=str(api.SETUP_FIELDS["time_zone"]),
            token=owner_token,
            detailed_logging=True,
        )
        assert turned_on.status_code == 200, turned_on.text

        # A household whose detailed logging an Owner has turned on is one whose worker starts at
        # the raised level, and the holder the log writes through is moved to it.
        switched_on = LogDetail()
        assert await jobs.a_worker(database, clock=clock, detail=switched_on).start() is True
        assert switched_on.detailed is True

        # Turned off again, the next start is back at `OPS-R37`'s normal level: the holder is moved
        # in both directions rather than left at whichever way it was first set.
        turned_off = await api.change_household(
            owner,
            name=str(api.SETUP_FIELDS["household_name"]),
            time_zone=str(api.SETUP_FIELDS["time_zone"]),
            token=owner_token,
            detailed_logging=False,
        )
        assert turned_off.status_code == 200, turned_off.text
        switched_off = LogDetail(detailed=True)
        assert await jobs.a_worker(database, clock=clock, detail=switched_off).start() is False
        assert switched_off.detailed is False


@pytest.mark.anyio
async def test_OPS_R38_a_worker_that_starts_before_setup_logs_at_the_normal_level(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`OPS-R38`, `OPS-R37`: a clean checkout has no setting yet, and the normal level is what
    it gets.
    """
    unswitched = LogDetail(detailed=True)
    worker = jobs.a_worker(database, clock=clock, detail=unswitched)

    assert await worker.start() is False
    assert unswitched.detailed is False, "the holder was left where it was rather than read"
