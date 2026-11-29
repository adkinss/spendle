"""Fixtures the whole suite shares (`PLAN.md` section 4).

The one here is the database: a test file that needs the real PostgreSQL asks for `database` and
gets a database of its own, made by the migrations and dropped when the file is done.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.support.database import TestDatabase, create_test_database, drop_test_database


@pytest.fixture(scope="module")
def database(request: pytest.FixtureRequest) -> Iterator[TestDatabase]:
    """A database of this test file's own, brought up by the real migrations.

    One per file, so files never meet and `pytest-xdist` can run them in parallel; dropped on the
    way out, so a run leaves nothing behind. A file that asks for it and never uses it still gets
    the schema, because a test that wanders in later should find it ready.
    """
    created = create_test_database(Path(request.node.path))
    try:
        yield created
    finally:
        drop_test_database(created)
