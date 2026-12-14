"""A PayPal connection: its way, its credential, its check and its limit (slice 23.3).

`PPL-R01`, `R02`, `R04`, `R05` and `R07`, with `SYN-R06`, `SYN-R58` and `SYN-R54`'s server half.
Every act goes through the real HTTP layer, over a database the real migrations made, against the
fake of `specs/014-paypal.md` section 4 over a real socket — so "exactly one token request" and "the
stored value is not the secret" are facts about a request and a row rather than about a double.

Three things this file decides rather than quotes, and all three are in the slice's note:

- **The way is recorded when the connection is made and never afterwards** (`SYN-R58`). Both ways
  are the service `PAYPAL` (`SYN-R53`) and both count against its number of five (`SYN-R06`), which
  is what `test_PPL_S03` holds: a household with three by sync and two by file is full either way.
- **A connection by file reports one account at once** (`PPL-R04`), keyed by the household's
  currency code, which is the same key `PPL-R09` gives a balance's account: the rows an import
  stores later reach the account a sync's rows would.
- **A connection by file holds no credential** (`SYN-R58`), and that is the schema's own rule
  rather than the code's — `test_SYN_S57` writes a credential into one with SQL and the database
  refuses it.

The check of `PPL-R02` is one token request and nothing else, so the creation is *not* a read: the
connection is stored unchecked (`last_attempt_at` is nothing) and its first read is the validation
call of `SYN-R08`, which is what `test_PPL_S01` does next.
"""

from __future__ import annotations

import asyncio
import io
import json
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
import sqlalchemy as sa

from spendle.operations.adapters.environment import read_settings
from spendle.operations.adapters.logging import configure_logging
from spendle.shared.adapters.encryption import AesGcmCipher
from spendle.shared.domain.money import Currency
from spendle.sync.application.paypal import PAYPAL_CREDENTIAL_LOGGER
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import (
    TestDatabase,
    create_test_database,
    drop_test_database,
    upgrade_to_head,
)
from tests.support.environment import environment_with
from tests.support.fixed_clock import FixedClock
from tests.support.paypal import (
    A_CLIENT_ID,
    A_SECRET,
    a_paypal_connection,
    a_paypal_connection_by_file,
    add_paypal_connection,
    add_paypal_file_connection,
    paypal_app,
    replace_paypal_credential,
)
from tests.support.paypal_fake import BALANCES_PATH, TOKEN_PATH, FakePayPal
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
#: `PPL-R02`: the credential a test pastes, which is `tests.support.paypal`'s and no deployment's.
THE_STORED_TEXT = f'{{"client_id": "{A_CLIENT_ID}", "secret": "{A_SECRET}"}}'
#: `PPL-R07`: the second credential a test replaces the first with. Names rather than literals, so
#: that a value which reads like a secret is not mistaken for one by a linter walking the source.
A_SECOND_CLIENT_ID = "a-second-client-id"
A_SECOND_SECRET = "a-second-secret"
THE_SECOND_STORED_TEXT = f'{{"client_id": "{A_SECOND_CLIENT_ID}", "secret": "{A_SECOND_SECRET}"}}'


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


def the_cipher(database: TestDatabase) -> AesGcmCipher:
    """The instance's own cipher, built the way the composition root builds it (`SYN-R09`)."""
    settings = read_settings(environment_with(DATABASE_URL=database.url))
    return AesGcmCipher(settings.encryption_key)


def lines_of(written: str, *, logger_name: str) -> list[dict[str, object]]:
    """The structured lines one logger wrote, as a reader of the container's output sees them."""
    read = [json.loads(line) for line in written.splitlines() if line.startswith("{")]
    return [line for line in read if line.get("logger") == logger_name]


@pytest.mark.anyio
async def test_PPL_S01_a_client_id_and_secret_make_a_connection_by_sync(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S01`, `PPL-R01`, `R02`: one token request, a connection stored unchecked, and its read.

    The check is one token request and no more, so the fake sees one — and the connection it makes
    is *unchecked*: no attempt is recorded at all, which is what `SYN-R08`'s "before the first
    sync" means. The read that follows is the validation call, and what it lists is the two balance
    currencies the fake reports (`PPL-R09`).
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            made = await add_paypal_connection(
                sam, client_id=A_CLIENT_ID, secret=A_SECRET, token=sam_token, name="Shop PayPal"
            )
            assert made.status_code == 201, made.text
            connection = made.json()["connection"]
            connection_id = str(connection["id"])
            assert connection["name"] == "Shop PayPal"
            assert connection["service"] == "PAYPAL"
            assert connection["way"] == "SYNC"
            assert connection["last_attempt_at"] is None, "the connection was left unchecked"

            # `PPL-R05`: what is stored is a ciphertext, and the instance's own key opens it.
            unchecked = await sync.connection_row(database, connection_id)
            assert unchecked is not None
            assert unchecked["service"] == "PAYPAL"
            assert unchecked["way"] == "SYNC"
            assert unchecked["last_attempt_at"] is None
            assert unchecked["encrypted_access_url"] is not None
            stored = str(unchecked["encrypted_access_url"])
            assert A_CLIENT_ID not in stored
            assert A_SECRET not in stored
            assert the_cipher(database).decrypt(stored) == THE_STORED_TEXT

            listed = await sync.validate_connection(sam, connection_id, token=sam_token)
            assert listed.status_code == 200, listed.text
            assert listed.json()["connection"]["state"] == "ACTIVE"

        # `PPL-R02`: exactly one token request, and it is the check's own. The validation that
        # follows asks for none, because the client still holds the token the check was given
        # (`PPL-R06`), and it reads the balances rather than a window of transactions (`PPL-R09`).
        assert [one.path for one in paypal.requests] == [TOKEN_PATH, BALANCES_PATH]
        assert len(paypal.token_requests) == 1

        # `SYN-R08`: the validation is what records an attempt, and the first read is what it did.
        row = await sync.connection_row(database, connection_id)
        assert row is not None
        assert row["last_attempt_at"] == NOW
        assert row["last_attempt_outcome"] == "SUCCEEDED"

        # `SYN-R14`: the first read reported the balances as accounts, one per currency.
        accounts = await sync.reported_account_rows(database)
        assert {one["currency"] for one in accounts} == {"USD", "EUR"}
        assert {one["source_account_id"] for one in accounts} == {"USD", "EUR"}


@pytest.mark.anyio
async def test_PPL_S02_a_refused_credential_stores_nothing_and_asks_once(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S02`, `PPL-R02`: a `401` stores nothing, sends no second request, and says so."""
    with FakePayPal() as paypal:
        paypal.token_status = 401
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            refused = await add_paypal_connection(
                sam, client_id=A_CLIENT_ID, secret=A_SECRET, token=sam_token, name="Shop PayPal"
            )
            assert refused.status_code == 422, refused.text
            refusal = refused.json()["error"]
            assert refusal["code"] == "paypal_credential_refused"
            assert "did not accept" in refusal["message"], "the refusal does not say what happened"
            assert refusal["field"] == "secret", "the refusal does not name the field it is under"
            # `PPL-R05`: neither value is in the answer, and neither is an Authorization header.
            for secret in (A_CLIENT_ID, A_SECRET, "authorization"):
                assert secret not in refused.text.lower()

        assert len(paypal.token_requests) == 1, "a second request was sent after the refusal"
        assert await sync.connection_rows(database) == [], "a refused check stored something"


@pytest.mark.anyio
async def test_PPL_S03_the_sixth_paypal_connection_is_refused_either_way(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S03`, `SYN-R06`, `PPL-R01`: five PayPal connections, counted over both ways.

    The number belongs to the *service* (`SYN-R53`), and the restated `SYN-R06` counts a service's
    connections of both ways together: three by sync and two by file fill PayPal's room, and the
    sixth is refused whichever way it is made. The refusal happens before anything is asked or
    stored, and it names the service and its number. The other half is that PayPal's room is not
    SimpleFIN's: five PayPal connections held, and a SimpleFIN claim still goes through.
    """
    with FakePayPal() as paypal, FakeBank() as bank:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            for index in range(3):
                await a_paypal_connection(sam, token=sam_token, name=f"Shop {index}")
            for index in range(2):
                await a_paypal_connection_by_file(sam, token=sam_token, name=f"File {index}")
            reached = len(paypal.requests)

            for refused in (
                await add_paypal_connection(
                    sam, client_id=A_CLIENT_ID, secret=A_SECRET, token=sam_token, name="Sixth"
                ),
                await add_paypal_file_connection(sam, token=sam_token, name="Sixth"),
            ):
                assert refused.status_code == 409, refused.text
                refusal = refused.json()["error"]
                assert refusal["code"] == "too_many_connections"
                assert "PayPal" in refusal["message"], "the refusal does not name the service"
                assert "5" in refusal["message"], "the refusal does not name the number"
            assert len(paypal.requests) == reached, "a refused connection reached PayPal"

            # `SYN-R06`, `SYN-R53`: SimpleFIN's room is its own, and five PayPal connections do not
            # fill it.
            claimed = await sync.claim_connection(
                sam, setup_token=sync.setup_token_for(bank.claim_address), token=sam_token
            )
            assert claimed.status_code == 200, claimed.text

        assert len(await sync.connection_rows(database)) == 6


@pytest.mark.anyio
async def test_PPL_S05_a_connection_by_file_reports_one_account_and_makes_no_request(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S05`, `PPL-R04`, `SPD-R29`: a name alone, one account, and no request at all."""
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            made = await add_paypal_file_connection(sam, token=sam_token, name="Alex's PayPal")
            assert made.status_code == 201, made.text
            connection = made.json()["connection"]
            assert connection["service"] == "PAYPAL"
            assert connection["way"] == "FILE"
            assert connection["name"] == "Alex's PayPal"

            listed = await sync.read_reported_accounts(sam, str(connection["id"]))
            assert listed.status_code == 200, listed.text
            accounts = listed.json()["accounts"]
            assert len(accounts) == 1, "a connection by file reports exactly one account"
            assert accounts[0]["currency"] == Currency.USD.value
            assert accounts[0]["name"] == "PayPal"
            assert accounts[0]["state"] == "UNMAPPED"

        assert paypal.requests == (), "a connection by file made a request"

        row = await sync.connection_row(database, str(connection["id"]))
        assert row is not None
        assert row["way"] == "FILE"
        assert row["encrypted_access_url"] is None, "a connection by file holds a credential"


@pytest.mark.anyio
async def test_PPL_S26_the_balance_becomes_a_wallet_and_another_type_is_refused(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S26`, `PPL-R04`, `SYN-R15`: one account, in the household's currency, and a wallet.

    A connection by file reports the household's balance at PayPal, and the type of the account a
    mapping makes of it is that service's own fact rather than the member's answer (amendment 003 of
    2026-12-14): a mapping naming `CHECKING` is refused on the field `type` with nothing created and
    the reported account left unmapped, and the same mapping naming `WALLET` leaves the account the
    approved Edit page draws for this connection (`docs/mocks/phase-23-paypal/edit-paypal.html`).
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            made = await add_paypal_file_connection(sam, token=sam_token, name="Alex's PayPal")
            assert made.status_code == 201, made.text
            connection_id = str(made.json()["connection"]["id"])
            listed = await sync.read_reported_accounts(sam, connection_id)
            assert listed.status_code == 200, listed.text
            reported = sync.reported_account_id_for(listed, Currency.USD.value)
            # `SYN-R17`: the balance is reported in the household's currency, so the account this
            # mapping creates is the household's own money. A new account holds no balance yet, so
            # the currency is read where the source stated it (`ACC-R16` shows it on the balance).
            assert listed.json()["accounts"][0]["currency"] == Currency.USD.value

            refused = await sync.map_reported_account(
                sam,
                connection_id,
                reported,
                token=sam_token,
                name="Alex's PayPal",
                type="CHECKING",
            )
            assert refused.status_code == 422, refused.text
            refusal = refused.json()["error"]
            assert refusal["code"] == "reported_account_type_is_not_the_services"
            assert refusal["field"] == "type"
            assert "PayPal" in refusal["message"], "the refusal does not name the service"
            assert await identity.count(database, "accounts") == 0, "a refused mapping made one"

            row = await sync.reported_account_row(database, reported)
            assert row is not None
            assert row["state"] == "UNMAPPED", "a refused mapping decided the row"
            assert row["spendle_account_id"] is None

            mapped = await sync.map_reported_account(
                sam,
                connection_id,
                reported,
                token=sam_token,
                name="Alex's PayPal",
                type="WALLET",
            )
            assert mapped.status_code == 200, mapped.text
            account_id = str(mapped.json()["reported_account"]["spendle_account_id"])
            accounts = await accounts_api.read_accounts(sam)
            assert accounts.status_code == 200, accounts.text
            by_id = {str(one["id"]): one for one in accounts.json()["accounts"]}
            assert by_id[account_id]["type"] == "WALLET", "the balance is not a wallet account"

        assert paypal.requests == (), "a connection by file made a request"


@pytest.mark.anyio
async def test_PPL_S06_no_answer_a_line_or_a_record_holds_the_secret(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S06`, `PPL-R05`, `SYN-R11`, `SPD-R30`: five places, and none of them holds a secret.

    The connection is made, synced, and then disconnected, so every writer this slice has is
    reached: the API's own answers, the line the check writes, the audit record of the removal, the
    run the failed sync left, and the row itself. The client ID, the secret, the access token the
    fake gave and an `Authorization` header are searched for in all of them.
    """
    stream = io.StringIO()
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        # `build` configures the log when the application is made, so this configures it again over
        # a stream of the test's own — the same handler, the same formatter and the same redactor,
        # so what is read is the line a reader of the container's output would see.
        configure_logging(level="info", stream=stream)
        bodies: list[str] = []
        async with api.signed_in(app) as (sam, sam_token):
            made = await add_paypal_connection(
                sam, client_id=A_CLIENT_ID, secret=A_SECRET, token=sam_token, name="Shop PayPal"
            )
            bodies.append(made.text)
            connection_id = str(made.json()["connection"]["id"])
            # A read that cannot be read: the run fails, and its sentence is what a screen shows.
            paypal.malformed = True
            failed = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert failed.status_code == 200, failed.text
            bodies.append(failed.text)
            paypal.malformed = False
            # A second check with a refused credential, whose own sentence is on the wire too.
            paypal.token_status = 401
            refused = await replace_paypal_credential(
                sam, connection_id, client_id=A_CLIENT_ID, secret=A_SECRET, token=sam_token
            )
            assert refused.status_code == 422, refused.text
            bodies.append(refused.text)
            paypal.token_status = 200
            gone = await sync.disconnect_connection(sam, connection_id, token=sam_token)
            assert gone.status_code == 200, gone.text
            bodies.append(gone.text)
        written = stream.getvalue()

        row = await sync.connection_row(database, connection_id)
        assert row is not None
        assert row["encrypted_access_url"] is None
        runs = await sync.run_rows(database)
        assert len(runs) == 1
        events = await identity.audit_rows(database, "connection_disconnected")
        assert len(events) == 1

    written_down = "\n".join(bodies) + written
    written_down += "\n" + json.dumps(runs, default=str)
    written_down += "\n" + json.dumps(events, default=str)
    written_down += "\n" + json.dumps({name: str(value) for name, value in row.items()})
    for secret in (A_CLIENT_ID, A_SECRET, "fake-access-token"):
        assert secret not in written_down, "a secret is written down somewhere it may not be"
    assert "authorization" not in written_down.lower()
    assert "bearer " not in written_down.lower()
    # The check is one act and writes one line, and that line names the connection rather than any
    # part of the credential (`PPL-R05`).
    lines = lines_of(written, logger_name=PAYPAL_CREDENTIAL_LOGGER)
    assert len(lines) == 1, written


async def a_connection_waiting_to_be_reattached(database: TestDatabase, connection_id: str) -> None:
    """`PPL-R18`: a connection in `NEEDS_REATTACH`, written where a PayPal answer leaves one."""
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.text("UPDATE connections SET state = 'NEEDS_REATTACH' WHERE id = :id"),
            {"id": connection_id},
        )


@pytest.mark.anyio
async def test_PPL_S08_a_new_client_id_and_secret_return_a_connection_to_active(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`PPL-S08`, `PPL-R07`: a fresh credential ends `NEEDS_REATTACH`, and a file one has none.

    The state is put there by the test rather than by a read, because what a PayPal *answer* does to
    a state is `PPL-R18`'s and arrives with slice 23.5: what this scenario is about is the act that
    replaces a credential. The row is the same row afterwards — its name, its creation time and the
    accounts it reported are untouched — and a connection by file refuses the act outright, because
    it holds no credential to replace.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_paypal_connection(sam, token=sam_token)
            listed = await sync.validate_connection(sam, connection_id, token=sam_token)
            assert listed.status_code == 200, listed.text
            before = await sync.connection_row(database, connection_id)
            assert before is not None
            await a_connection_waiting_to_be_reattached(database, connection_id)
            # The second connection is made before the accounts are read, so what is compared
            # afterwards is this connection's own rows rather than the household's whole table.
            by_file = await a_paypal_connection_by_file(sam, token=sam_token)
            accounts_before = await sync.reported_account_rows(database)

            tokens_before = len(paypal.token_requests)
            replaced = await replace_paypal_credential(
                sam,
                connection_id,
                client_id=A_SECOND_CLIENT_ID,
                secret=A_SECOND_SECRET,
                token=sam_token,
            )
            assert replaced.status_code == 200, replaced.text
            assert replaced.json()["connection"]["state"] == "ACTIVE"
            assert len(paypal.token_requests) == tokens_before + 1, "the check is one token request"

            refused = await replace_paypal_credential(
                sam, by_file, client_id=A_CLIENT_ID, secret=A_SECRET, token=sam_token
            )
            assert refused.status_code == 409, refused.text
            assert refused.json()["error"]["code"] == "file_connection_holds_no_credential"

        row = await sync.connection_row(database, connection_id)
        assert row is not None
        assert row["state"] == "ACTIVE"
        assert row["name"] == before["name"]
        assert row["created_at"] == before["created_at"]
        assert row["encrypted_access_url"] != before["encrypted_access_url"]
        replaced_text = the_cipher(database).decrypt(str(row["encrypted_access_url"]))
        assert replaced_text == THE_SECOND_STORED_TEXT
        # `SYN-R33`: the accounts and their history stay.
        assert await sync.reported_account_rows(database) == accounts_before


#: `SYN-S57`: the revision a connection's way arrives at, and the one before it. Both are written
#: down rather than read from the chain, so a revision added later cannot move this test.
BEFORE_THE_WAY = "0028_paid_through_links"
THE_WAY_REVISION = "0029_a_connection_has_a_way"


@pytest.fixture(scope="module")
def database_before_the_way(request: pytest.FixtureRequest) -> Iterator[TestDatabase]:
    """A database of its own, made by the real migrations stopped where no way was recorded."""
    made = create_test_database(
        Path(request.node.path), revision=BEFORE_THE_WAY, suffix="before-the-way"
    )
    try:
        yield made
    finally:
        drop_test_database(made)


async def store_a_connection_the_older_schema_held(
    database: TestDatabase, *, household_id: str, member_id: str, name: str
) -> str:
    """One connection as the version before this change stored one (`SYN-S57`).

    Written with SQL rather than through `spendle.sync.adapters.tables`, because that metadata now
    carries a column the schema this row is written into does not have.
    """
    connection_id = str(uuid.uuid4())
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.text(
                "INSERT INTO connections"
                " (id, household_id, name, service, encrypted_access_url, state,"
                "  created_by_member_id, created_at, last_successful_sync_at, last_attempt_at,"
                "  last_attempt_outcome)"
                " VALUES (:id, :household_id, :name, 'SIMPLEFIN', :credential, 'ACTIVE',"
                "  :member_id, :created_at, NULL, NULL, NULL)"
            ),
            {
                "id": connection_id,
                "household_id": household_id,
                "name": name,
                "credential": "v1.bm9uY2U=.c2VhbGVk",
                "member_id": member_id,
                "created_at": NOW,
            },
        )
    return connection_id


@pytest.mark.anyio
async def test_SYN_S57_a_connection_stored_before_the_way_reads_by_sync(
    database_before_the_way: TestDatabase,
) -> None:
    """`SYN-S57`, `SYN-R58`: the migration gives a connection stored before it the way `SYNC`."""
    older = database_before_the_way
    app = api.app_on(older, clock=FixedClock(NOW), SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")
    async with api.client(app) as sam:
        set_up = await api.set_up(sam)
        assert set_up.status_code == 201, set_up.text
        member = await identity.member_row(older, "sam")
        stored = await store_a_connection_the_older_schema_held(
            older,
            household_id=str(member["household_id"]),
            member_id=str(member["id"]),
            name="Stored before",
        )

        # The migration, and nothing else.
        await upgrade_to_head(older.url)

        granted = await api.sign_in(sam)
        assert granted.status_code == 200, granted.text
        listed = await sync.read_connections(sam)
        assert listed.status_code == 200, listed.text
        ways = {one["id"]: one["way"] for one in listed.json()["connections"]}

    assert ways == {stored: "SYNC"}, "a connection stored before the rule reads another way"


@pytest.mark.anyio
async def test_SYN_S57_a_connection_by_file_holds_no_credential(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`SYN-S57`, `SYN-R58`, `SYN-R12`: the database itself refuses a credential on one by file."""
    app = paypal_app(database, paypal=FakePayPal(), clock=clock)
    async with api.client(app) as browser:
        assert (await api.set_up(browser)).status_code == 201
    household = await identity.the_household(database)
    sam = await identity.member_row(database, "sam")

    with pytest.raises(sa.exc.IntegrityError):
        async with database.connect() as connection, connection.begin():
            await connection.execute(
                sa.text(
                    "INSERT INTO connections"
                    " (id, household_id, name, service, way, encrypted_access_url, state,"
                    "  created_by_member_id, created_at, last_successful_sync_at, last_attempt_at,"
                    "  last_attempt_outcome)"
                    " VALUES (:id, :household_id, 'File with a credential', 'PAYPAL', 'FILE',"
                    "  :credential, 'ACTIVE', :member_id, :created_at, NULL, NULL, NULL)"
                ),
                {
                    "id": str(uuid.uuid4()),
                    "household_id": str(household["id"]),
                    "credential": "v1.bm9uY2U=.c2VhbGVk",
                    "member_id": str(sam["id"]),
                    "created_at": NOW,
                },
            )


@pytest.mark.anyio
async def test_SYN_S58_a_sync_of_a_connection_by_file_is_refused(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`SYN-S58`, `SYN-R54`: a connection by file is refused a sync, and the refusal says why.

    `SYN-R54` puts the refusal on the server rather than on the button, and the words are the ones a
    reader needs: this connection reads files. Nothing is called and no run is written.
    """
    with FakePayPal() as paypal:
        app = paypal_app(database, paypal=paypal, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_paypal_connection_by_file(sam, token=sam_token)
            reached = len(paypal.requests)
            refused = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert refused.status_code == 409, refused.text
            refusal = refused.json()["error"]
            assert refusal["code"] == "file_connection_cannot_sync"
            assert "file" in refusal["message"].lower(), "the refusal does not say it reads files"
            assert len(paypal.requests) == reached, "a connection by file was called"

        assert await sync.run_rows(database) == [], "a refused sync wrote a run"
