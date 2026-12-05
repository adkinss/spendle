"""Which role the migration step makes, and what it reads the two addresses for (`OPS-R06`).

The decision itself, without a database: the step's whole configuration is two settings, and what it
does with them is one question — is the application's role the owner's own, or a second one to make
and grant? The adapter's half (the statements, and the grants) is proved by the stack test of
`OPS-S01`, which is the only witness to a role that really exists.
"""

from __future__ import annotations

import pytest

from spendle.operations.domain.roles import (
    APPEND_ONLY_TABLE,
    ApplicationRole,
    connection_of,
    the_role_to_make,
)
from spendle.shared.domain.errors import InvalidSetting

#: A dummy in an address, which is what these tests are about: the step reads the name out of it.
ROLE_NAME = "spendle_app"
ROLE_CREDENTIAL = "app-pass"
OWNER_URL = "postgresql+asyncpg://spendle:owner-pass@postgres:5432/spendle"
APPLICATION_URL = f"postgresql+asyncpg://{ROLE_NAME}:{ROLE_CREDENTIAL}@postgres:5432/spendle"


def test_OPS_R06_the_application_role_is_the_role_its_own_address_names() -> None:
    """`OPS-R06`: two roles, which is what `.env.example` ships and what the step has to create."""
    owner = connection_of(OWNER_URL, setting="DATABASE_OWNER_URL")
    application = connection_of(APPLICATION_URL, setting="DATABASE_URL")

    assert the_role_to_make(owner, application) == ApplicationRole(
        name=ROLE_NAME, password=ROLE_CREDENTIAL
    )


def test_OPS_R06_one_role_for_everything_makes_no_second_role() -> None:
    """A household running as the owner is a configuration, not a mistake: nothing is made.

    The step says so rather than failing on a role that already exists, and the difference is
    visible in what an operator reads afterwards.
    """
    owner = connection_of(OWNER_URL, setting="DATABASE_OWNER_URL")

    assert the_role_to_make(owner, owner) is None


def test_OPS_R06_an_address_with_no_user_is_refused_by_name() -> None:
    """A role with an empty name cannot be made, so the address is refused before anything runs."""
    with pytest.raises(InvalidSetting) as refusal:
        connection_of(
            "postgresql+asyncpg://:app-pass@postgres:5432/spendle", setting="DATABASE_URL"
        )

    assert refusal.value.setting == "DATABASE_URL"
    assert "user" in refusal.value.problem


def test_the_trail_is_the_one_table_the_application_may_not_rewrite() -> None:
    """`IDN-R52`: the name the grants take rights back on, in one place (`OPS-R06`)."""
    assert APPEND_ONLY_TABLE == "audit_events"
