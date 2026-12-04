"""The connection area's routes, and the rows a test arranges (`PLAN.md` §4, slices 3.2 to 3.8).
`setup_token_for` makes the Base64 value the SimpleFIN Bridge hands a member (`SYN-R02`), and the
helpers below drive the real HTTP layer with the paths of `spendle.sync.api.connections`, so a test
names an act rather than a string. Nothing here is doubled: the token is the real encoding, and an
act made with it reaches the real client and the fake bank of `tests/support/simplefin_fake/`. The
row readers below them are the other half, and they exist for `SYN-S10`: "WHEN the database is read
directly" is a fact about the ciphertext in the row, so a test has to be able to read it without the
repository in the way. `tests/support/accounts.py` is the same shape for phase 2, and `identity.py`
for phase 1. Slice 3.6 adds the sync itself and the builders an Account Set with transactions in it
needs: `a_reported_account` and `an_account_set_of` are the two a test uses to say what the bank
reported, and `run_rows` reads back what a run left behind (`SYN-R47`). Slice 3.8 adds the day's
work, run through the worker's own composition: `run_the_days_syncs` is `SYN-S20`, `S26` and `S28`
driven the way the process drives them.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

import httpx
import sqlalchemy as sa

from spendle.entrypoints.worker import build_the_days_work
from spendle.shared.domain.clock import Clock
from spendle.sync.adapters import tables
from spendle.sync.application.retrying import Sleeper
from spendle.sync.domain.schedule import MANUAL_LIMIT, DailyRun
from tests.support import api
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

#: `SYN-R01`: the connection resource, and every act this slice has on it.
CONNECTIONS_PATH = "/api/connections"
CLAIM_PATH = f"{CONNECTIONS_PATH}/claim"


def connection_validate_path(connection_id: str) -> str:
    """`SYN-R08`: the validation call of one connection."""
    return f"{CONNECTIONS_PATH}/{connection_id}/validate"


def connection_abandon_path(connection_id: str) -> str:
    """`SYN-R08`: the abandonment of one staged connection."""
    return f"{CONNECTIONS_PATH}/{connection_id}/abandon"


def connection_path(connection_id: str) -> str:
    """`SYN-R12`: one connection, addressed by its own id."""
    return f"{CONNECTIONS_PATH}/{connection_id}"


def setup_token_for(claim_address: str) -> str:
    """`SYN-R02`: the Base64 token that decodes to `claim_address`, as the Bridge hands one over. A
    test makes its own token by encoding the address it wants claimed, which is exactly what the
    Bridge does: what the application decodes is a real Base64 token, and no fixture stands in for
    the encoding a member's paste carries.
    """
    return base64.b64encode(claim_address.encode("utf-8")).decode("ascii")


async def claim_connection(
    client: httpx.AsyncClient,
    *,
    setup_token: str,
    token: str | None,
    connection_id: str | None = None,
    name: str | None = None,
) -> httpx.Response:
    """`POST /api/connections/claim`: a pasted setup token, claimed in one request (`SYN-R04`).
    `connection_id` is `SYN-R33`'s re-attach and `name` is `SYN-R07`'s; each is left out of the body
    unless a test names it, so a test says what it is about and nothing else.
    """
    body: dict[str, object] = {
        "setup_token": setup_token,
        **({} if connection_id is None else {"connection_id": connection_id}),
        **({} if name is None else {"name": name}),
    }
    return await client.post(CLAIM_PATH, json=body, headers=api.headers(token))


async def a_claimed_connection(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    bank: FakeBank,
    name: str = "Northfield Bank",
) -> str:
    """Claim one token through the route and answer the connection's id (`SYN-S06`). One helper for
    every test file that needs a connection to exist, so what a test arranges is a connection rather
    than the JSON of one: the token is the real encoding, and the claim reaches the fake bank over a
    real socket.
    """
    claimed = await claim_connection(
        client, setup_token=setup_token_for(bank.claim_address), token=token, name=name
    )
    assert claimed.status_code == 200, claimed.text
    return str(claimed.json()["claim"]["connection"]["id"])


async def read_connections(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/connections`: the household's connections (`SYN-R07`, `SYN-R13`)."""
    return await client.get(CONNECTIONS_PATH)


async def validate_connection(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/connections/{id}/validate`: one call, and the state it leaves (`SYN-R08`)."""
    return await client.post(connection_validate_path(connection_id), headers=api.headers(token))


async def abandon_connection(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/connections/{id}/abandon`: a staged connection and its credential go (`R08`)."""
    return await client.post(connection_abandon_path(connection_id), headers=api.headers(token))


async def disconnect_connection(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None
) -> httpx.Response:
    """`DELETE /api/connections/{id}`: the credential goes and the history stays (`SYN-R12`)."""
    return await client.delete(connection_path(connection_id), headers=api.headers(token))


async def rename_connection(
    client: httpx.AsyncClient, connection_id: str, *, name: str, token: str | None
) -> httpx.Response:
    """`PATCH /api/connections/{id}`: `SYN-R01`'s edit, which is the name and nothing else.

    Slice 3.9 adds it because the approved Connections screen draws a Rename control
    (`docs/mocks/phase-03-simplefin/connections.html`) and no route changed a connection's own
    facts: `SYN-R01` grants an Owner "create, edit or delete", and this is the edit.
    """
    return await client.patch(
        connection_path(connection_id), json={"name": name}, headers=api.headers(token)
    )


async def rows(database: TestDatabase, table: sa.Table) -> list[dict[str, Any]]:
    """Every row of `table` as the database holds it, read straight from where the request wrote."""
    async with database.connect() as connection:
        result = await connection.execute(sa.select(table))
        return [dict(row) for row in result.mappings()]


async def connection_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored connection, oldest first (`SYN-R07`)."""
    held = await rows(database, tables.connections)
    return sorted(held, key=lambda row: (row["created_at"], str(row["id"])))


async def connection_row(database: TestDatabase, connection_id: str) -> dict[str, Any] | None:
    """One connection as the database holds it, ciphertext and all (`SYN-S10`)."""
    held = [
        row for row in await rows(database, tables.connections) if str(row["id"]) == connection_id
    ]
    assert len(held) <= 1, f"{len(held)} connections share the id {connection_id}"
    return held[0] if held else None


# --- the reported accounts, and what the Owner decided about each (`SYN-R14` to `SYN-R20`) --------


def connection_reported_accounts_path(connection_id: str) -> str:
    """`SYN-R14`: the accounts the connection's bank reported, and what each became."""
    return f"{CONNECTIONS_PATH}/{connection_id}/reported-accounts"


def reported_account_path(connection_id: str, reported_account_id: str) -> str:
    """`SYN-R15`, `SYN-R20`: one reported account, addressed by the row's own id. The id is the
    row's rather than the source's own, because two connections may report the same source account
    id (`SYN-R19`) and a route has to name one of the two.
    """
    return f"{connection_reported_accounts_path(connection_id)}/{reported_account_id}"


def reported_account_map_path(connection_id: str, reported_account_id: str) -> str:
    """`SYN-R15`: the mapping of one reported account to a new linked account."""
    return f"{reported_account_path(connection_id, reported_account_id)}/map"


def reported_account_ignore_path(connection_id: str, reported_account_id: str) -> str:
    """`SYN-R16`: the decision to track nothing of one reported account."""
    return f"{reported_account_path(connection_id, reported_account_id)}/ignore"


def reported_account_unmap_path(connection_id: str, reported_account_id: str) -> str:
    """`SYN-R20`: the removal of a mapping, which stops the syncing and keeps the history."""
    return f"{reported_account_path(connection_id, reported_account_id)}/unmap"


async def read_reported_accounts(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None = None
) -> httpx.Response:
    """`GET /api/connections/{id}/reported-accounts`: what the bank reported (`SYN-R14`, `R19`)."""
    return await client.get(
        connection_reported_accounts_path(connection_id), headers=api.headers(token)
    )


async def map_reported_account(
    client: httpx.AsyncClient,
    connection_id: str,
    reported_account_id: str,
    *,
    token: str | None,
    name: str,
    type: str = "CHECKING",
    visibility: str | None = None,
    owner_member_id: str | None = None,
) -> httpx.Response:
    """`POST .../map`: one reported account becomes one linked account (`SYN-R15`, `R17`, `R18`)."""
    body: dict[str, object] = {
        "name": name,
        "type": type,
        **({} if visibility is None else {"visibility": visibility}),
        **({} if owner_member_id is None else {"owner_member_id": owner_member_id}),
    }
    return await client.post(
        reported_account_map_path(connection_id, reported_account_id),
        json=body,
        headers=api.headers(token),
    )


async def ignore_reported_account(
    client: httpx.AsyncClient, connection_id: str, reported_account_id: str, *, token: str | None
) -> httpx.Response:
    """`POST .../ignore`: nothing of this account is tracked, and nothing is created (`SYN-R16`)."""
    return await client.post(
        reported_account_ignore_path(connection_id, reported_account_id), headers=api.headers(token)
    )


async def unmap_reported_account(
    client: httpx.AsyncClient, connection_id: str, reported_account_id: str, *, token: str | None
) -> httpx.Response:
    """`POST .../unmap`: the mapping goes and the linked account keeps its history (`SYN-R20`)."""
    return await client.post(
        reported_account_unmap_path(connection_id, reported_account_id), headers=api.headers(token)
    )


#: `SYN-R14`: what a fixture Account Set names, so a test arranges the accounts and not the JSON.
CONN_ID = "CON-NORTHFIELD"
INSTITUTION = "Northfield Bank"
#: A balance and its date, which every fixture account carries: what a balance comes to is slice
#: 3.6's, and what a test arranges here is which accounts the bank reports and in what currency.
A_BALANCE = "0.00"
A_BALANCE_DATE = 1795932840


def an_account_set(*accounts: tuple[str, str, str]) -> str:
    """`SYN-R14`: an Account Set the fake answers with, holding the accounts a test names. Each
    account is `(source account id, the name the bank calls it, its currency)`, and the answer names
    one institution. A test that wants the bank to stop reporting an account writes a second set
    without it, which is how `SYN-R45`'s "no longer reported" is met. A test that needs a balance, a
    balance date or transactions says so through `an_account_set_of`.
    """
    return an_account_set_of(*(a_reported_account(*one) for one in accounts))


def a_reported_transaction(
    id: str, *, posted: int, amount: str, description: str, payee: str | None = None
) -> dict[str, object]:
    """`SYN-R24`, `SYN-R34`: one transaction of an Account Set, in the protocol's own fields.

    `posted` is epoch seconds, as the protocol writes an instant, and `amount` is the decimal string
    it was sent as: what those become in the household's zone and in minor units is the sync's own
    rule (`SYN-R35`, `SYN-R36`) and not this helper's.
    """
    return {
        "id": id,
        "posted": posted,
        "amount": amount,
        "description": description,
        **({} if payee is None else {"payee": payee}),
    }


def a_reported_account(
    source_account_id: str,
    name: str,
    currency: str,
    *,
    conn_id: str = CONN_ID,
    balance: str = A_BALANCE,
    balance_date: int = A_BALANCE_DATE,
    transactions: Sequence[Mapping[str, object]] = (),
) -> dict[str, object]:
    """`SYN-R14`, `SYN-R24`: one account of an Account Set, with the rows it reported.

    `conn_id` is the connection the source attributes the account to, and it is settable because
    `SYN-R41` is a rule about which connection an error names: a test that needs an answer holding
    one connection's data while the `errlist` names another says so here.
    """
    return {
        "id": source_account_id,
        "name": name,
        "conn_id": conn_id,
        "currency": currency,
        "balance": balance,
        "balance-date": balance_date,
        "transactions": [dict(one) for one in transactions],
    }


def an_account_set_of(*accounts: Mapping[str, object]) -> str:
    """`SYN-R14`: an Account Set built from whole accounts, which `a_reported_account` makes."""
    return json.dumps(
        {
            "errlist": [],
            "connections": [
                {
                    "conn_id": CONN_ID,
                    "name": INSTITUTION,
                    "org_id": "org-northfield",
                    "org_name": INSTITUTION,
                }
            ],
            "accounts": [dict(one) for one in accounts],
        }
    )


def epoch_of(moment: datetime) -> int:
    """The protocol's own way of writing an instant: Unix epoch seconds (`SYN-R23`)."""
    return int(moment.timestamp())


def reported_account_id_for(answered: httpx.Response, source_account_id: str) -> str:
    """The row id of one reported account, read from the answer that listed it (`SYN-R14`)."""
    held = [
        str(row["id"])
        for row in answered.json()["accounts"]
        if str(row["source_account_id"]) == source_account_id
    ]
    assert held, f"nothing reported an account {source_account_id}"
    assert len(held) == 1, f"{len(held)} rows reported the account {source_account_id}"
    return held[0]


async def reported_account_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored reported account (`SYN-R14`), in a stable order."""
    held = await rows(database, tables.connection_accounts)
    return sorted(held, key=lambda row: (row["source_account_id"], str(row["connection_id"])))


async def reported_account_row(
    database: TestDatabase, reported_account_id: str
) -> dict[str, Any] | None:
    """One reported account as the database holds it (`SYN-R15`, `R18`)."""
    held = [
        row
        for row in await rows(database, tables.connection_accounts)
        if str(row["id"]) == reported_account_id
    ]
    assert len(held) <= 1, f"{len(held)} reported accounts share the id {reported_account_id}"
    return held[0] if held else None


# --- the sync itself, and what a run leaves behind (`SYN-R21` to `SYN-R28`, `SYN-R47`) -----------


def connection_sync_path(connection_id: str) -> str:
    """`SYN-R22`: an Owner starting one sync by hand."""
    return f"{CONNECTIONS_PATH}/{connection_id}/sync"


async def sync_connection(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/connections/{id}/sync`: one sync of one connection, now (`SYN-R22`)."""
    return await client.post(connection_sync_path(connection_id), headers=api.headers(token))


async def sync_an_hour_later(
    client: httpx.AsyncClient, connection_id: str, *, clock: FixedClock, token: str | None
) -> httpx.Response:
    """`SYN-R22`: a second sync of one connection, an hour after the run before it.

    One connection is synced at most once an hour, and the hour is measured from its last *run*, so
    a test that syncs the same connection twice waits the hour an Owner waits. An hour later is the
    same household day, so `SYN-R23`'s window is the same window: what a second sync through this
    helper sees is what the bank answered rather than a different period.
    """
    clock.advance(MANUAL_LIMIT)
    return await sync_connection(client, connection_id, token=token)


async def run_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every run the database holds, oldest first (`SYN-R47`)."""
    held = await rows(database, tables.sync_runs)
    return sorted(held, key=lambda row: (row["started_at"], str(row["id"])))


async def run_row(database: TestDatabase, run_id: str) -> dict[str, Any] | None:
    """One run as the database holds it, counts and all (`SYN-R47`)."""
    held = [row for row in await rows(database, tables.sync_runs) if str(row["id"]) == run_id]
    assert len(held) <= 1, f"{len(held)} runs share the id {run_id}"
    return held[0] if held else None


# --- the record of each run, as an Owner reads it (`SYN-R47` to `SYN-R49`) ------------------------


def connection_runs_path(connection_id: str) -> str:
    """`SYN-R48`: the last runs of one connection, which is a resource of that connection."""
    return f"{CONNECTIONS_PATH}/{connection_id}/runs"


async def read_runs(
    client: httpx.AsyncClient, connection_id: str, *, token: str | None = None
) -> httpx.Response:
    """`GET /api/connections/{id}/runs`: the run history an Owner reads (`SYN-R48`)."""
    return await client.get(connection_runs_path(connection_id), headers=api.headers(token))


# --- the day's work, as the worker runs it (`SYN-R21`, `SYN-R26`, `SYN-R28`) ----------------------


async def run_the_days_syncs(
    database: TestDatabase, *, clock: Clock, sleeper: Sleeper | None = None
) -> DailyRun:
    """`SYN-R21`: one pass of the day's syncs, through the worker's own composition.

    `SYN-S20`, `SYN-S26` and `SYN-S28` are about what a pass of the worker comes to, so the work is
    built the way `spendle.entrypoints.worker` builds it — the same settings, the same seams, the
    same databases — rather than by a test assembling its own. The test-only setting `SYN-R03` names
    is on, because the fake bank of `003` section 4 sits on a loopback address.

    `INS-R09`'s day's insights is built with it and *not* run here: what this asks for is the syncs'
    own answer, and the insights half is run through the same composition by its own tests.
    """
    work = build_the_days_work(
        api.settings_for(database, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1"),
        clock=clock,
        sleeper=sleeper,
    )
    return await work.syncs()
