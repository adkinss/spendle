"""Support for the tags area's tests: the requests a screen makes, and the rows it starts from.

Slice 16.5 adds the acts on a transaction's own tags (`TAG-R09` to `TAG-R17`): the requests below
are the pills, the picker and the two acts of the editor, and `tags_carried_by` reads back which
tags a row carries after them.

`PLAN.md` section 4 asks for the real database and the real tables, so a test that needs a stored
tag writes it through `spendle.tags.adapters.tables` — the metadata the repositories use — and the
file fails the moment the migration and that metadata disagree. The household, the member, the
account and the transaction those rows point at are written through their own areas' support,
because an area's metadata cannot name another area's table (`tests/unit/test_layering.py`).

The requests are named after the acts rather than written out at each call site, so a test says what
a member did and one file knows the addresses. Every one carries the session's own token on a write
(`IDN-R41`), because a request that changes data has to.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import sqlalchemy as sa

from spendle.tags.adapters import tables
from spendle.tags.domain.tags import TagColor
from tests.support import identity
from tests.support.api import headers
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)

#: `TAG-R01`, `TAG-R06`: the set, and the acts that change it.
TAGS_PATH = "/api/tags"


def tag_path(tag_id: str) -> str:
    """`TAG-R08`: one tag, which is also where its delete is asked for."""
    return f"{TAGS_PATH}/{tag_id}"


def tag_rename_path(tag_id: str) -> str:
    """`TAG-R02`, `TAG-R07`: the act that changes a tag's name."""
    return f"{TAGS_PATH}/{tag_id}/rename"


def tag_recolor_path(tag_id: str) -> str:
    """`TAG-R03`, `TAG-R07`: the act that changes a tag's colour."""
    return f"{TAGS_PATH}/{tag_id}/recolor"


async def read_tags(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/tags`: the set, which every member reads the same (`TAG-R06`)."""
    return await client.get(TAGS_PATH)


async def read_tag(client: httpx.AsyncClient, tag_id: str) -> httpx.Response:
    """`GET /api/tags/{id}`: one tag and how many transactions carry it (`TAG-R08`)."""
    return await client.get(tag_path(tag_id))


async def create_tag(
    client: httpx.AsyncClient,
    *,
    name: str,
    color: str = TagColor.CHART_3.value,
    category_id: str | None = None,
    token: str | None,
) -> httpx.Response:
    """`POST /api/tags`: an active member's new tag, global or tied (`TAG-R01`, `TAG-R04`)."""
    body: dict[str, object] = {"name": name, "color": color, "category_id": category_id}
    return await client.post(TAGS_PATH, json=body, headers=headers(token))


async def rename_tag(
    client: httpx.AsyncClient, tag_id: str, *, name: str, token: str | None
) -> httpx.Response:
    """`POST /api/tags/{id}/rename` (`TAG-R02`)."""
    return await client.post(tag_rename_path(tag_id), json={"name": name}, headers=headers(token))


async def recolor_tag(
    client: httpx.AsyncClient, tag_id: str, *, color: str, token: str | None
) -> httpx.Response:
    """`POST /api/tags/{id}/recolor` (`TAG-R03`)."""
    return await client.post(
        tag_recolor_path(tag_id), json={"color": color}, headers=headers(token)
    )


async def delete_tag(
    client: httpx.AsyncClient, tag_id: str, *, token: str | None
) -> httpx.Response:
    """`DELETE /api/tags/{id}`: the rows that carry it go, and then the tag (`TAG-R08`)."""
    return await client.delete(tag_path(tag_id), headers=headers(token))


#: `TAG-R09`, `TAG-R13`: the tags one transaction carries, the ones it may be given, and the ones a
#: category it is asked about would take off. The acts of `TAG-R10` are on the same address.
TRANSACTION_TAGS_PATH = "/api/transactions/{transaction_id}/tags"


def transaction_tags_path(transaction_id: str) -> str:
    """`TAG-R09`, `TAG-R13`: the tags of one transaction, which is the editor's own row."""
    return TRANSACTION_TAGS_PATH.format(transaction_id=transaction_id)


def transaction_tag_path(transaction_id: str, tag_id: str) -> str:
    """`TAG-R10`: one tag on one transaction, which is what a removal addresses."""
    return f"{transaction_tags_path(transaction_id)}/{tag_id}"


async def read_transaction_tags(
    client: httpx.AsyncClient, transaction_id: str, *, category_id: str | None = None
) -> httpx.Response:
    """`GET /api/transactions/{id}/tags`: the pills, the picker, and the confirmation (`TAG-R13`,
    `TAG-R15`).

    A category the request names is the one the form holds but has not saved, which is what the
    confirmation read of `TAG-S19` asks with: nothing is written by asking.
    """
    return await client.get(
        transaction_tags_path(transaction_id),
        params={} if category_id is None else {"category_id": category_id},
    )


async def add_tag_to_transaction(
    client: httpx.AsyncClient, transaction_id: str, *, tag_id: str, token: str | None
) -> httpx.Response:
    """`POST /api/transactions/{id}/tags`: one tag put on one transaction (`TAG-R10`)."""
    return await client.post(
        transaction_tags_path(transaction_id),
        json={"tag_id": tag_id},
        headers=headers(token),
    )


async def remove_tag_from_transaction(
    client: httpx.AsyncClient, transaction_id: str, tag_id: str, *, token: str | None
) -> httpx.Response:
    """`DELETE /api/transactions/{id}/tags/{tag_id}`: one tag taken off (`TAG-R10`)."""
    return await client.delete(transaction_tag_path(transaction_id, tag_id), headers=headers(token))


async def tags_carried_by(database: TestDatabase, transaction_id: str) -> list[str]:
    """`TAG-R09`: the names of the tags one transaction carries, in the order they were added.

    Read from the join itself rather than from an answer, so a test can say what a refused act left
    behind: the order is `added_at`'s, which is what `TAG-S11` reads and what the pills are drawn
    in.
    """
    carried = [
        row
        for row in await rows(database, tables.transaction_tags)
        if str(row["transaction_id"]) == transaction_id
    ]
    by_id = {str(row["id"]): str(row["name"]) for row in await rows(database, tables.tags)}
    return [
        by_id[str(row["tag_id"])]
        for row in sorted(carried, key=lambda row: (row["added_at"], str(row["tag_id"])))
    ]


async def rows(database: TestDatabase, table: sa.Table) -> list[dict[str, Any]]:
    """Every row of `table` as the database holds it, read straight from where the request wrote."""
    async with database.connect() as connection:
        result = await connection.execute(sa.select(table))
        return [dict(row) for row in result.mappings()]


async def tag_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored tag, by name and then id (`TAG-R02`).

    The order is the one the repository reads in — the generated name key — so a set read twice
    holds one order both times.
    """
    held = await rows(database, tables.tags)
    return sorted(held, key=lambda row: (row["name_key"], str(row["id"])))


async def tag_row(database: TestDatabase, tag_id: str) -> dict[str, Any] | None:
    """One tag as the database holds it, or nothing when it is gone (`TAG-R08`)."""
    held = [row for row in await rows(database, tables.tags) if str(row["id"]) == tag_id]
    assert len(held) <= 1, f"{len(held)} tags share the id {tag_id}"
    return held[0] if held else None


async def carrying_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every row of the join — which transaction carries which tag (`TAG-R09`)."""
    held = await rows(database, tables.transaction_tags)
    return sorted(held, key=lambda row: (str(row["transaction_id"]), str(row["tag_id"])))


async def count_of(database: TestDatabase, table: str) -> int:
    """How many rows one of this area's tables holds, counted by the database."""
    counted = {"tags": tables.tags, "transaction_tags": tables.transaction_tags}[table]
    async with database.connect() as connection:
        found = await connection.execute(sa.select(sa.func.count()).select_from(counted))
        return int(found.scalar_one())


def new_id() -> str:
    """An id, shaped like the one the application mints (`SPD-R05`)."""
    return str(uuid.uuid4())


async def household_of(database: TestDatabase) -> str:
    """The one household of `IDN-R01`, which every tag belongs to (`TAG-R01`)."""
    return str((await identity.the_household(database))["id"])


async def add_tag(
    database: TestDatabase,
    *,
    household_id: str,
    name: str,
    category_id: str | None = None,
    color: TagColor | str = TagColor.CHART_3,
    created_at: datetime = NOW,
    tag_id: str | None = None,
) -> str:
    """A tag written straight to the schema, for the state a test needs to start from.

    The row is written the way a migration's own column list allows, one statement and one commit,
    so a caller can ask what the schema does with a row no rule would have made — and so a test that
    needs two hundred tags does not make two hundred requests.
    """
    made_id = new_id() if tag_id is None else tag_id
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.tags).values(
                id=made_id,
                household_id=household_id,
                name=name,
                category_id=category_id,
                color=TagColor(color).value,
                created_at=created_at,
            )
        )
    return made_id


async def add_tags(
    database: TestDatabase,
    *,
    household_id: str,
    count: int,
    first: int = 0,
    category_id: str | None = None,
) -> list[str]:
    """`TAG-R05`: as many tags as a test needs, in one statement, named `Tag_0`, `Tag_1` and on."""
    made = [new_id() for _ in range(count)]
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.tags),
            [
                {
                    "id": one,
                    "household_id": household_id,
                    "name": f"Tag_{number + first}",
                    "category_id": category_id,
                    "color": TagColor.CHART_3.value,
                    "created_at": NOW,
                }
                for number, one in enumerate(made)
            ],
        )
    return made


async def carry(
    database: TestDatabase, *, transaction_id: str, tag_id: str, added_at: datetime = NOW
) -> None:
    """One row of the join: this transaction carries this tag (`TAG-R09`)."""
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.transaction_tags).values(
                transaction_id=transaction_id, tag_id=tag_id, added_at=added_at
            )
        )


async def carried_by(database: TestDatabase, *, tag_id: str, transaction_ids: list[str]) -> None:
    """`TAG-R09`: one tag carried by each of these transactions, in the order they are given."""
    for number, transaction_id in enumerate(transaction_ids):
        await carry(
            database,
            transaction_id=transaction_id,
            tag_id=tag_id,
            added_at=NOW.replace(second=number),
        )


async def carry_in_order(
    database: TestDatabase, *, transaction_id: str, tag_ids: Sequence[str]
) -> None:
    """`TAG-R09`: these tags on one transaction, in the order they are given.

    `added_at` is what `TAG-S11` reads — the pills are drawn in the order the tags were added — so a
    test that starts from a row already carrying some writes them a second apart.
    """
    for number, tag_id in enumerate(tag_ids):
        await carry(
            database,
            transaction_id=transaction_id,
            tag_id=tag_id,
            added_at=NOW + timedelta(seconds=number),
        )


def of_name(held: list[dict[str, Any]], *, name: str) -> dict[str, Any]:
    """One tag of an answer's set by name, which is how a test says which one it means."""
    found = [one for one in held if one["name"] == name]
    assert len(found) == 1, f"the set holds {len(found)} tags named {name!r}"
    return found[0]


def what_is_the_same_for_every_member(
    held: list[dict[str, Any]],
) -> list[tuple[object, object, object]]:
    """`TAG-R06`: the name, the colour and the scope of each tag, in the answer's own order."""
    return [(one["name"], one["color"], one["category_name"]) for one in held]


#: The date the transactions a tag is carried by are posted on, which no rule here reads.
POSTED = date(2026, 11, 20)
