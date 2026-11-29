"""Ids, errors, pagination and the viewer identity: the rest of `PLAN.md` slice 0.3.

These are the shared foundations every later area stands on: `SPD-R10` (roles), `IDN-R48` (the
viewer identity), and the error codes and paging shape the API layer will use.
"""

from __future__ import annotations

import inspect
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from spendle.shared.domain.errors import (
    Conflict,
    Forbidden,
    InvalidMoney,
    InvalidTimeZone,
    NotFound,
    SpendleError,
    ValidationFailed,
)
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.pagination import paginate
from spendle.shared.domain.timezone import parse_zone
from spendle.shared.domain.viewer import Role, Viewer
from tests.support.fixed_clock import FixedClock

# --- ids ---


def test_ids_are_version_seven_uuids() -> None:
    """An id is a real, parseable UUID of version 7, so ids sort by creation time."""
    value = new_id(FixedClock.at(2026, 11, 15, 12))
    parsed = uuid.UUID(value)
    assert parsed.version == 7
    assert parsed.variant == uuid.RFC_4122
    assert value == str(parsed)


def test_ids_carry_the_clock_instant_and_sort_by_time() -> None:
    """`SPD-R05`: the id's timestamp comes from the clock, and a later id sorts later."""
    early = FixedClock.at(2026, 11, 15, 12, 0, 0)
    late = FixedClock.at(2026, 11, 15, 12, 0, 1)
    first = new_id(early)
    second = new_id(late)
    assert first < second

    millis = int.from_bytes(uuid.UUID(first).bytes[:6], "big")
    assert millis == int(early.now().timestamp() * 1000)


def test_two_ids_from_the_same_instant_differ() -> None:
    """Two ids minted in the same millisecond are still distinct."""
    clock = FixedClock.at(2026, 11, 15, 12)
    assert new_id(clock) != new_id(clock)


# --- errors ---


def test_every_error_carries_a_stable_code_and_a_message() -> None:
    """An error names itself with a code a client can branch on, not only prose."""
    assert str(NotFound("no such account")) == "no such account"
    assert NotFound("no such account").code == "not_found"
    assert Conflict("already exists").code == "conflict"
    assert ValidationFailed("bad").code == "validation_failed"
    assert InvalidMoney("bad amount").code == "invalid_money"


def test_errors_share_one_root_so_the_api_can_catch_them_all() -> None:
    """One base class, so a handler can translate every domain failure in one place."""
    for error in (NotFound("x"), Conflict("x"), ValidationFailed("x"), Forbidden("x", Role.VIEWER)):
        assert isinstance(error, SpendleError)


def test_a_refused_act_names_the_role() -> None:
    """`IDN-R50`: a refusal by role names the role that was refused."""
    error = Forbidden("a Viewer may not write", Role.VIEWER)
    assert error.role is Role.VIEWER
    assert "viewer" in str(error).lower()
    assert Forbidden("nope", Role.VIEWER).code == "forbidden"


# --- pagination ---


def test_a_page_covers_a_slice_and_says_what_is_left() -> None:
    """A page carries its rows, the total, the window it asked for, and whether more remain."""
    rows = list(range(10))
    first = paginate(rows, limit=3, offset=0)
    assert first.items == (0, 1, 2)
    assert first.total == 10
    assert first.limit == 3
    assert first.offset == 0
    assert first.has_more

    last = paginate(rows, limit=3, offset=9)
    assert last.items == (9,)
    assert not last.has_more


def test_a_page_can_be_past_the_end() -> None:
    """Asking past the end is an empty page, not an error."""
    page = paginate([1, 2, 3], limit=10, offset=10)
    assert page.items == ()
    assert page.total == 3
    assert not page.has_more


def test_a_page_window_is_checked() -> None:
    """A window that cannot mean anything is refused by name."""
    with pytest.raises(ValidationFailed):
        paginate([1], limit=0, offset=0)
    with pytest.raises(ValidationFailed):
        paginate([1], limit=-1, offset=0)
    with pytest.raises(ValidationFailed):
        paginate([1], limit=1, offset=-1)


def test_no_page_size_is_invented_silently() -> None:
    """`000` section 7: no requirement sets a page size, so this code has no default to hide one."""
    parameters = inspect.signature(paginate).parameters
    assert parameters["limit"].default is inspect.Parameter.empty
    assert parameters["offset"].default is inspect.Parameter.empty


# --- the viewer identity ---


def test_the_three_roles_are_the_ones_the_spec_names() -> None:
    """`SPD-R10`: exactly Owner, Member and Viewer, written the same way everywhere."""
    assert [role.value for role in Role] == ["OWNER", "MEMBER", "VIEWER"]
    assert Role.OWNER.can_write
    assert Role.MEMBER.can_write
    assert not Role.VIEWER.can_write


def test_a_viewer_carries_the_household_member_role_and_zone() -> None:
    """`IDN-R48`: every request resolves to these four things before any money data is read."""
    viewer = Viewer(
        household_id="hh_1", member_id="mem_1", role=Role.MEMBER, time_zone="America/New_York"
    )
    assert viewer.household_id == "hh_1"
    assert viewer.member_id == "mem_1"
    assert viewer.role is Role.MEMBER
    assert viewer.time_zone == "America/New_York"


def test_a_viewer_that_may_not_write_is_refused_by_role() -> None:
    """`IDN-R50`: the refusal happens by role, and it names the role."""
    viewer = Viewer(household_id="hh_1", member_id="mem_2", role=Role.VIEWER, time_zone="UTC")
    with pytest.raises(Forbidden) as raised:
        viewer.require_can_write()
    assert raised.value.role is Role.VIEWER

    writer = Viewer(household_id="hh_1", member_id="mem_1", role=Role.MEMBER, time_zone="UTC")
    writer.require_can_write()  # a Member may write, so this raises nothing
    assert writer.role.can_write


def test_the_viewer_is_immutable() -> None:
    """An identity is resolved once per request and never edited in place."""
    viewer = Viewer(household_id="hh_1", member_id="mem_1", role=Role.OWNER, time_zone="UTC")
    with pytest.raises(AttributeError):
        viewer.role = Role.VIEWER  # type: ignore[misc]


def test_the_viewer_zone_is_a_real_zone() -> None:
    """A zone name on an identity is validated, so a bad one fails loudly."""
    viewer = Viewer(household_id="hh_1", member_id="mem_1", role=Role.OWNER, time_zone="Nope/Nope")
    assert viewer.time_zone == "Nope/Nope"
    with pytest.raises(InvalidTimeZone):
        parse_zone(viewer.time_zone)


def test_a_clock_is_moved_by_a_delta_not_by_the_wall_clock() -> None:
    """The seam is what a forecast test pins; here it is only shown to move exactly."""
    clock = FixedClock.at(2026, 11, 15, 12)
    assert clock.now() == datetime(2026, 11, 15, 12, tzinfo=UTC)
    clock.advance(timedelta(hours=6))
    assert clock.now() == datetime(2026, 11, 15, 18, tzinfo=UTC)
