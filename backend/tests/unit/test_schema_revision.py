"""The revision the database is at, against the one this version expects (`OPS-R06`, `OPS-R09`).

Two halves, and neither needs a database the migrations made: the rule that writes the sentence an
operator acts on, and the reader that answers with nothing rather than raising when the database
cannot be asked at all. The probe over a real database, the start that refuses on a real one and
the readiness body are `tests/integration/operations/test_migration_and_health.py`'s — a rule tested
only against itself proves nothing about a database (`PLAN.md` section 4).
"""

from __future__ import annotations

import pytest
from alembic.script import ScriptDirectory

from spendle.operations.adapters.migrating import expected_revision
from spendle.operations.adapters.schema import SchemaProbe, read_revision
from spendle.operations.domain.migrations import the_refusal_for
from tests.support.database import alembic_config

#: A database that is not there: one closed port, and nothing listening on it.
UNREACHABLE_DATABASE_URL = "postgresql+asyncpg://spendle:spendle_test@127.0.0.1:1/spendle"
#: Two revisions, and which of them is which does not matter: the rule compares them.
THE_OLDER = "0017_insight_runs"
THE_NEWER = "0018_migration_records"


def test_OPS_R06_a_database_at_another_revision_is_refused_naming_both() -> None:
    """`OPS-R06`: the sentence names what the database is at and what this version expects."""
    refusal = the_refusal_for(THE_OLDER, THE_NEWER)

    assert refusal is not None
    assert THE_OLDER in refusal, "the refusal does not say what the database is at"
    assert THE_NEWER in refusal, "the refusal does not say what this version expects"


def test_OPS_R06_a_database_that_records_no_revision_is_refused_too() -> None:
    """A database the migrations have never touched is the same refusal, in its own words.

    `alembic_version` holds nothing until a migration writes it, so `read_revision` answers None for
    a database that has never been migrated, and None is not the revision this version expects.
    """
    refusal = the_refusal_for(None, THE_NEWER)

    assert refusal is not None
    assert THE_NEWER in refusal
    assert "no schema revision" in refusal


def test_OPS_R06_the_revision_it_expects_has_nothing_to_refuse() -> None:
    """The ordinary answer: nothing to say, which is what lets a process go on and serve."""
    assert the_refusal_for(THE_NEWER, THE_NEWER) is None


def test_OPS_R06_the_expected_revision_is_the_head_of_the_chain_it_ships() -> None:
    """`OPS-R06`: what the application expects is read from the migrations in the image.

    Not a constant: a second copy of the chain's head would be one more thing to keep in step, and
    the chain is what knows. `tests/integration/*/test_migration.py` holds the same head against the
    revision the real database records.
    """
    script = ScriptDirectory.from_config(alembic_config(UNREACHABLE_DATABASE_URL))

    assert expected_revision() == script.get_current_head()


@pytest.mark.anyio
async def test_OPS_R06_a_revision_that_cannot_be_read_is_nothing_rather_than_a_crash() -> None:
    """`OPS-R06`: a database that cannot be asked is an answer, not an exception.

    A start and a readiness check both ask a database that may be gone; neither may die on it, and
    None is what "not the revision this version expects" is said with.
    """
    assert await read_revision(UNREACHABLE_DATABASE_URL) is None


@pytest.mark.anyio
async def test_OPS_R09_the_schema_probe_is_not_healthy_over_a_database_it_cannot_read() -> None:
    """`OPS-R09`: an unreadable revision is not one the check can vouch for, so it fails."""
    probe = SchemaProbe(UNREACHABLE_DATABASE_URL, expected=THE_NEWER)

    assert probe.name == "schema"
    assert await probe.healthy() is False
    await probe.dispose()
