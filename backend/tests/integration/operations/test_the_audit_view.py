"""The audit view: `OPS-S28` — `OPS-R36`, over the real database.

`OPS-R36` asks four things of one read: an Owner can page through the trail, narrow it by act, by
member and by date, and the view is read-only. The trail is `IDN-R51`'s and the read is the identity
area's (`spendle.identity.application.audit`); what phase 9 adds to it is the window and the date
filter, and both are lived here as a client lives them: the route is called, the records are what
real acts really left behind, and nothing of ours is doubled (`PLAN.md` section 4).

Four things here are decisions rather than quotations, and each is in the slice's note:

- **The window is named by the caller.** `pagination.py` says no requirement sets a page size, so
  `limit` and `offset` are parameters the caller gives rather than defaults the application hides,
  and the approved `audit.html` draws the pager its own client fills in. A read that names no window
  is refused by the layer that reads the request.
- **A date is a household date.** "From 2 November" means midnight on 2 November where the household
  is (`SPD-R06`), not UTC's midnight; and "To" includes its own day, because an Owner who asks for
  the 1st means the whole of the 1st rather than up to its first instant.
- **A window that runs backwards is refused**, naming both dates: a filter whose start is after its
  end can never narrow anything, and an empty page would hide the mistake rather than report it.
- **The four filters are the read's own shape**, so they live in `ReadAuditTrail` beside the two
  selects `IDN-R51` already had rather than in a second reader built alongside it.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from datetime import UTC, date, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.identity.adapters import tables
from spendle.identity.domain.audit import SETTINGS_CHANGED_KIND
from spendle.identity.domain.members import Status
from spendle.shared.domain.viewer import Role
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

#: 1 November 2026, 08:00 where the household is (`America/New_York`): the household's first day.
FIRST_DAY = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)
#: 3 November 2026, 08:00 there: the day the other Owner's acts happen on.
SECOND_DAY = datetime(2026, 11, 3, 12, 0, tzinfo=UTC)
#: `OPS-S28`'s trail: the two hundred records the scenario names.
TRAIL = 200
#: The window the approved `audit.html` pages with: ten pages of twenty over two hundred records.
PAGE = 20
#: The acts of the second day, which are another kind by another member.
OTHER_ACTS = 3
#: The two acts a setup and a sign-in leave: what `api.signed_in` makes before a test acts at all.
SIGNING_IN = 2
#: A window nothing falls inside, for the empty page the approved `states.html` draws.
LONG_AFTER = date(2027, 1, 1)
NEW_YORK = str(api.SETUP_FIELDS["time_zone"])


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(FIRST_DAY)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database, clock=clock)


async def add(database: TestDatabase, login_name: str, *, role: Role = Role.MEMBER) -> str:
    """A member written straight to the schema, for the roles and the acts these tests are about."""
    return await identity.add_member(
        database, login_name=login_name, role=role, status=Status.ACTIVE, created_at=FIRST_DAY
    )


def the_trail(response: httpx.Response) -> dict[str, object]:
    """One read of the trail as the client is told about it, or the status it was refused with."""
    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body, dict)
    return body


def the_events(response: httpx.Response) -> list[dict[str, object]]:
    """The records on one page, which is what a screen draws."""
    events = the_trail(response)["events"]
    assert isinstance(events, list)
    return events


def the_ids(response: httpx.Response) -> list[str]:
    """The ids of one page, in the order the read gave them."""
    return [str(event["id"]) for event in the_events(response)]


def the_kinds(response: httpx.Response) -> set[str]:
    """The kinds of act one page holds, which is what a filter by act narrows."""
    return {str(event["kind"]) for event in the_events(response)}


def the_names(response: httpx.Response) -> set[str]:
    """The login names behind one page's records, as the read shows the members now (`IDN-R51`)."""
    names: set[str] = set()
    for event in the_events(response):
        member = event["member"]
        assert isinstance(member, dict), "a record of an act with a member behind it names them"
        names.add(str(member["login_name"]))
    return names


async def the_two_hundred_records(owner: httpx.AsyncClient, *, token: str) -> None:
    """`OPS-S28`'s 200 records: a setting an Owner really changes, moved 200 times over.

    The switch is moved on, off, on, so every submission moves it and every one of them is a change
    `OPS-R34` records. A submission that moved nothing would write nothing, which is `OPS-S27`'s own
    rule and the reason these acts alternate rather than repeat.
    """
    for moved in range(TRAIL):
        changed = await api.change_household(
            owner,
            name=str(api.SETUP_FIELDS["household_name"]),
            time_zone=NEW_YORK,
            token=token,
            detailed_logging=bool(moved % 2 == 0),
        )
        assert changed.status_code == 200, changed.text


@pytest.mark.anyio
async def test_OPS_S28_an_owner_pages_through_the_trail_and_each_filter_narrows_it(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`OPS-S28`, `OPS-R36`: 200 records, a pager over them, and four filters that narrow them."""
    async with api.signed_in(app) as (owner, owner_token):
        alex = await add(database, "alex")
        casey = await add(database, "casey", role=Role.OWNER)
        sam = str((await identity.member_row(database, "sam"))["id"])

        await the_two_hundred_records(owner, token=owner_token)

        # The second Owner acts on another day and of another kind, so each of the four filters has
        # something to narrow: a day, a member, and a kind of act only some records carry.
        clock.advance(SECOND_DAY - FIRST_DAY)
        async with api.joined(app, login_name="casey") as (other, other_token):
            for moved in range(OTHER_ACTS):
                changed = await api.change_role(
                    other, alex, role="VIEWER" if moved % 2 == 0 else "MEMBER", token=other_token
                )
                assert changed.status_code == 200, changed.text

        whole = await api.read_audit(owner, limit=1000, offset=0)
        total = int(str(the_trail(whole)["total"]))

        # `OPS-R36`: the total is what the filters matched rather than what one page holds, which is
        # what a screen draws its pager from — and the 200 records the scenario names are there.
        assert total == len(the_events(whole))
        counted = Counter(str(event["kind"]) for event in the_events(whole))
        assert counted[SETTINGS_CHANGED_KIND] == TRAIL
        assert counted["role_change"] == OTHER_ACTS
        assert total == TRAIL + OTHER_ACTS + SIGNING_IN + 1

        # The window travels beside the rows, and the pages are windows over one order rather than
        # views of their own: no record is on two of them, and the second holds what follows the
        # first.
        first = await api.read_audit(owner, limit=PAGE, offset=0)
        second = await api.read_audit(owner, limit=PAGE, offset=PAGE)
        assert (the_trail(first)["limit"], the_trail(first)["offset"]) == (PAGE, 0)
        assert the_trail(first)["total"] == total
        assert len(the_ids(first)) == PAGE
        assert the_trail(first)["has_more"] is True
        assert the_trail(second)["has_more"] is True
        assert not set(the_ids(first)) & set(the_ids(second))
        assert the_ids(first) + the_ids(second) == [
            str(event["id"]) for event in the_events(whole)[: 2 * PAGE]
        ]

        last_offset = total - (total % PAGE or PAGE)
        last = await api.read_audit(owner, limit=PAGE, offset=last_offset)
        assert len(the_ids(last)) == total - last_offset
        assert the_trail(last)["has_more"] is False, "a last page that says more comes after it"

        # By act: only the role changes, and a window over them still pages.
        by_kind = await api.read_audit(owner, kind="role_change", limit=PAGE, offset=0)
        assert the_trail(by_kind)["total"] == OTHER_ACTS
        assert the_kinds(by_kind) == {"role_change"}
        assert the_trail(by_kind)["has_more"] is False
        narrow = await api.read_audit(owner, kind="role_change", limit=1, offset=0)
        assert (len(the_ids(narrow)), the_trail(narrow)["total"]) == (1, OTHER_ACTS)
        assert the_trail(narrow)["has_more"] is True

        # By member: one member's acts, and not another's. Casey's are her three role changes and
        # the sign-in that let her make them, which is an act of hers as well.
        by_casey = await api.read_audit(owner, member=casey, limit=1000, offset=0)
        the_kinds_of_casey = Counter(str(event["kind"]) for event in the_events(by_casey))
        assert the_kinds_of_casey == {"role_change": OTHER_ACTS, "sign_in": 1}
        assert the_names(by_casey) == {"casey"}
        by_sam = await api.read_audit(owner, member=sam, limit=1000, offset=0)
        assert the_names(by_sam) == {"sam"}
        assert the_trail(by_sam)["total"] == total - (OTHER_ACTS + 1)

        # By date: the household's own days, with both ends included.
        from_the_second = await api.read_audit(owner, since=date(2026, 11, 2), limit=1000, offset=0)
        assert the_trail(from_the_second)["total"] == OTHER_ACTS + 1
        assert the_kinds(from_the_second) == {"role_change", "sign_in"}
        to_the_first = await api.read_audit(owner, until=date(2026, 11, 1), limit=1000, offset=0)
        assert the_trail(to_the_first)["total"] == TRAIL + SIGNING_IN
        assert SETTINGS_CHANGED_KIND in the_kinds(to_the_first)
        # The filters combine, because a screen's filter bar sends them together.
        together = await api.read_audit(
            owner, kind="role_change", since=date(2026, 11, 2), limit=PAGE, offset=0
        )
        assert the_trail(together)["total"] == OTHER_ACTS

        # `IDN-R52`, `OPS-S28`: the view offers no way to change a record. The trail answers one
        # method, and every other one meets no route at all.
        stored = await identity.rows(database, tables.audit_events)
        posted = await owner.post(api.AUDIT_PATH, json={}, headers=api.headers(owner_token))
        assert posted.status_code == 405
        removed = await owner.delete(api.AUDIT_PATH, headers=api.headers(owner_token))
        assert removed.status_code in {404, 405}
        assert await identity.rows(database, tables.audit_events) == stored


@pytest.mark.anyio
async def test_OPS_S28_a_member_is_refused_and_a_window_that_runs_backwards_is_refused_too(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`OPS-S28`, `OPS-R36`: the role refusal, the unnamed window, the backwards one, no records."""
    async with api.signed_in(app) as (owner, _owner_token):
        await add(database, "alex")

        # `OPS-S28`: a Member who asks for the trail is refused, and nothing of the trail is in the
        # answer — the refusal names the role that may not read it (`IDN-R50`).
        async with api.joined(app, login_name="alex") as (member, _token):
            refused = await api.read_audit(member, limit=PAGE, offset=0)
            assert refused.status_code == 403
            assert refused.json()["error"]["code"] == "forbidden"
            assert "Only an Owner" in refused.json()["error"]["message"]
            assert "MEMBER" not in refused.json()["error"]["message"]
            assert "events" not in refused.json()

        # `OPS-R36`: the window is the caller's to name, so a read that names none is refused.
        assert (await owner.get(api.AUDIT_PATH)).status_code == 422

        # A window that runs backwards can never narrow anything, and both dates are named so the
        # filter bar can be told which two are the wrong way round.
        backwards = await api.read_audit(
            owner, since=date(2026, 11, 15), until=date(2026, 11, 1), limit=PAGE, offset=0
        )
        assert backwards.status_code == 422
        assert backwards.json()["error"]["code"] == "invalid_date"
        assert "2026-11-15" in backwards.json()["error"]["message"]
        assert "2026-11-01" in backwards.json()["error"]["message"]

        # A window nothing falls inside is an empty page rather than a refusal — the state the
        # approved `states.html` draws — and it says so in the total rather than by answering a page
        # with nothing in it and no way to tell that from a page that was paged past the end.
        nothing = the_trail(await api.read_audit(owner, since=LONG_AFTER, limit=PAGE, offset=0))
        assert nothing["events"] == []
        assert (nothing["total"], nothing["has_more"]) == (0, False)
