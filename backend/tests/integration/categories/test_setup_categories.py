"""`CAT-R03`'s rows, made by setup itself: `CAT-S01`'s storage half (slice 4.2).

`CAT-R03` says *setup* creates the household's first categories, and `CAT-S01` reads them back from
a household setup made. Slice 4.1 held the domain's half of that — the fourteen names, kinds and
colours `DEFAULT_CATEGORIES` writes down — and this file holds the other: the real setup route is
driven through the application the entrypoint builds, and the rows are then read out of the database
rather than out of a response, so a set that was only ever drawn on a screen fails here.

Setup writes them in the transaction that makes the household, the Founder and the session, which is
what makes "a household always has a category set" true rather than likely: the categories writer is
handed to the identity area through a port (`spendle.categories.application.ports`'s neighbour in
`spendle.identity.application.ports`) and built on setup's own connection by the composition root.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest
from starlette.types import ASGIApp

from spendle.categories.adapters.defaults import SqlSetupCategories
from spendle.categories.domain.categories import DEFAULT_CATEGORIES
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import api, identity
from tests.support import categories as categories_api
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def app(database: TestDatabase) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database)


@pytest.mark.anyio
async def test_CAT_S01_setup_creates_the_fourteen_categories_the_spec_names(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S01`, `CAT-R03`: two income names and twelve expense ones, each from the palette."""
    async with api.signed_in(app):
        pass  # Setup runs, and the Founder is signed in.

    rows = await categories_api.category_rows(database)
    assert len(rows) == 14, f"setup made {len(rows)} categories, not fourteen"
    made = sorted((row["name"], row["kind"], row["color"]) for row in rows)
    wanted = sorted((one.name, one.kind.value, one.color.value) for one in DEFAULT_CATEGORIES)
    assert made == wanted

    # `CAT-R02`: the name is unique without regard to case, which is the key the row generates.
    assert [row["name_key"] for row in rows] == [str(row["name"]).casefold() for row in rows]
    assert len({row["name_key"] for row in rows}) == 14
    # `CAT-S01` counts them: the two income names and the twelve expense ones.
    assert sum(str(row["kind"]) == "INCOME" for row in rows) == 2
    assert sum(str(row["kind"]) == "EXPENSE" for row in rows) == 12


@pytest.mark.anyio
async def test_CAT_S01_the_set_setup_made_reads_back_the_same_for_every_member(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S01`, `CAT-R11`: the rows are ordinary categories, and one read serves every member."""
    async with api.signed_in(app) as (_founder, _token):
        pass

    household_id = str((await identity.the_household(database))["id"])
    watcher_id = await identity.add_member(
        database, login_name="jordan", created_at=NOW, role=Role.VIEWER
    )
    watcher = Viewer(
        household_id=household_id,
        member_id=watcher_id,
        role=Role.VIEWER,
        time_zone="America/New_York",
    )

    async with categories_api.acts_on(database) as acts:
        read = await acts.read(viewer=watcher)

    assert [one.name for one in read] == sorted(one.name for one in read)
    assert {one.name for one in read} == {one.name for one in DEFAULT_CATEGORIES}
    assert all(one.created_at is not None for one in read)


@pytest.mark.anyio
async def test_CAT_S31_a_renamed_category_still_records_the_name_setup_gave_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S31`, `CAT-R37`: the recorded name outlives the name, and the lookup still answers.

    The rename is the real act, driven through the same application every other test drives, so what
    is proved is a fact about the stored row rather than about a writer a test called. The read the
    lookup uses is the one `INS-R20` is handed, `SqlSetupCategories`: after the rename it still
    answers the category's id from the recorded name, and answers nothing from the name the member
    gave it.
    """
    async with api.signed_in(app) as (browser, token):
        rows = await categories_api.category_rows(database)
        fees = next(row for row in rows if row["name"] == "Fees")
        renamed = await categories_api.rename_category(
            browser, str(fees["id"]), name="Bank charges", token=token
        )
        assert renamed.status_code == 200

    household_id = str(rows[0]["household_id"])
    assert fees["default_name"] == "Fees"
    # Every row setup made records the name setup gave it, and nothing else does.
    assert sorted(str(row["default_name"]) for row in rows) == sorted(
        one.name for one in DEFAULT_CATEGORIES
    )

    after = await categories_api.category_rows(database)
    by_id = {str(row["id"]): row for row in after}
    assert by_id[str(fees["id"])]["name"] == "Bank charges"
    assert by_id[str(fees["id"])]["default_name"] == "Fees"

    async with database.connect() as connection:
        lookup = SqlSetupCategories(connection)
        found = await lookup.find_by_default_name("Fees", household_id=household_id)
        by_the_new_name = await lookup.find_by_default_name(
            "Bank charges", household_id=household_id
        )

    assert found is not None
    assert found[0] == str(fees["id"])
    assert found[1] == "Bank charges"
    assert by_the_new_name is None
