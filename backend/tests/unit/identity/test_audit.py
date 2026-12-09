"""The audit trail's own rules: `IDN-R51`, `IDN-R52` and `IDN-R53`.

A record and who may read one are pure rules, so they are tested without a database. `IDN-R51`'s
"with the acting member and the time" is the record's shape; `IDN-R52`'s "nothing may change or
remove one" is the shape of the port that writes and reads them; and `IDN-R53` is the one rule that
refuses a reader, which names the role that may not read.
"""

from __future__ import annotations

from dataclasses import fields
from datetime import UTC, datetime

import pytest

from spendle.identity.application.ports import AuditTrail
from spendle.identity.domain.audit import AuditRecord, require_an_owner_who_may_read
from spendle.identity.domain.members import Member, Status
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role

HOUSEHOLD_ID = "household-1"
AT = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


def member(
    login_name: str,
    *,
    role: Role = Role.MEMBER,
    status: Status = Status.ACTIVE,
) -> Member:
    """A member record with the `IDN-R06` fields, for a rule that only reads them."""
    return Member(
        id=f"member-{login_name}",
        household_id=HOUSEHOLD_ID,
        login_name=login_name,
        display_name=login_name.capitalize(),
        password_hash=f"argon2id-hash-of-{login_name}",
        role=role,
        status=status,
        created_at=AT,
    )


def test_IDN_R51_a_record_holds_the_act_the_member_and_the_instant() -> None:
    """`IDN-R51`: the fields a record keeps, exactly as the requirement lists them."""
    assert {field.name for field in fields(AuditRecord)} == {
        "id",
        "household_id",
        "acting_member_id",
        "kind",
        "at",
        "details",
    }


def test_IDN_R51_an_act_with_no_member_behind_it_names_none() -> None:
    """`IDN-R51`: a failed sign-in for a login name nobody holds has no member to name."""
    record = AuditRecord(
        id="event-1",
        household_id=HOUSEHOLD_ID,
        acting_member_id=None,
        kind="sign_in_failed",
        at=AT,
        details={"login_key": "nobody", "client_address": "203.0.113.7"},
    )

    assert (record.acting_member_id, record.kind, record.at) == (None, "sign_in_failed", AT)


def test_IDN_R52_the_port_holds_one_method_that_reads_and_one_that_appends() -> None:
    """`IDN-R52`: there is no method here that could change or remove a record."""
    assert {name for name in vars(AuditTrail) if not name.startswith("_")} == {"read", "record"}


def test_IDN_R53_only_an_active_owner_may_read_the_trail() -> None:
    """`IDN-R53`, `IDN-R50`: a MEMBER, a VIEWER and a deactivated Owner are refused by role."""
    require_an_owner_who_may_read(member("sam", role=Role.OWNER))

    refused = [
        member("alex"),
        member("rowan", role=Role.VIEWER),
        member("sam", role=Role.OWNER, status=Status.DEACTIVATED),
    ]
    for held in refused:
        with pytest.raises(Forbidden) as raised:
            require_an_owner_who_may_read(held)
        # `IDN-R50` with section 6 of the plain-words amendment: the refusal names the role that may
        # read, and the refused member's own code is not in it.
        assert "Only an Owner can read the Activity log." in str(raised.value)
        assert held.role.value not in str(raised.value)
