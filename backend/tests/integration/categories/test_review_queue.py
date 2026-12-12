"""The review queue: the transactions waiting for a category, and the act that leaves one out.

`CAT-S22` to `S25`. The queue has no route until the screens arrive (slice 4.7), so the read and the
act are driven through `tests/support/categories.acts_on` over the household the *real* setup made —
its fourteen categories (`CAT-R03`), its real tables, and the accounts area's own reader for the
rows the queue is about. The set a queue row offers is not an act of this slice's: a category is set
by the transactions screen's own edit (`ACC-R22`), so `CAT-S23` and the second half of `CAT-S25` are
driven through the real route a queue row's Save button posts to. Where a scenario says "a synced
transaction" the row is made by a real sync against the fake bank, because that is what makes it a
synced row rather than a row a helper wrote.

The four scenarios are held here as the acts behave:

- `CAT-S22` — three synced rows, one of them matched by a rule at the moment it arrived (`CAT-R16`):
  the queue holds the other two, newest first, and reports two.
- `CAT-S23` — a member sets a category from the queue, and the row leaves it with the count a row
  lower.
- `CAT-S24` — a member leaves a row uncategorized on purpose: it leaves the queue, and a rule that
  matches it afterwards does not fill it in on the next sync.
- `CAT-S25` — a Viewer reads the queue and changes nothing in it.
- `CAT-S34` — several chosen rows answered in one press (`CAT-R40`), each by its own act: a set that
  makes four rows a member's own "Dining" and takes them out of the queue, one row refused with its
  own reason while the others are answered, the same four left uncategorized on purpose, and a
  Viewer's press of either action refused with nothing stored.

One test here is not a scenario's: `CAT-R24`'s second half is that the queue is scoped, so a row of
another member's private account is not a row this member's queue holds.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.accounts import Visibility
from spendle.accounts.domain.transactions import Origin
from spendle.categories.domain.queue import parse_queue_filters
from spendle.shared.domain.categorisation import CategorySource
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_support
from tests.support import api, categories, identity, sync, tags
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
GROCERIES = "Groceries"
DINING = "Dining"
CHECKING = "Everyday Checking"
WHOLE_FOODS = "WHOLE FOODS MKT 104"
COFFEE = "SQ *COFFEE CO."
SHELL = "SHELL OIL 574421"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The application with `SYN-R03`'s test-only setting on, which is how the fake is reached."""
    return api.app_on(database, clock=clock, SIMPLEFIN_ALLOW_LOCAL_ADDRESSES="1")


@pytest.fixture(autouse=True)
def the_household_is_set_up(database: TestDatabase, app: ASGIApp) -> None:
    """The real setup's household, so the fourteen categories of `CAT-R03` are the spec's own."""
    asyncio.run(_set_the_instance_up(app))


async def _set_the_instance_up(app: ASGIApp) -> None:
    """One browser sets the instance up, and signs out again (`IDN-R01`, `IDN-R38`)."""
    async with api.signed_in(app):
        return


async def the_category(database: TestDatabase, name: str) -> str:
    """The id of one of the fourteen categories setup made (`CAT-R03`)."""
    for row in await categories.category_rows(database):
        if row["name"] == name:
            return str(row["id"])
    raise AssertionError(f"the household holds no category named {name}")


async def the_viewer(
    database: TestDatabase, *, login_name: str = "sam", role: Role = Role.OWNER
) -> Viewer:
    """A member of the setup household, as a request carries them (`SPD-R10`, `IDN-R48`)."""
    household = await identity.the_household(database)
    member = await identity.member_row(database, login_name)
    return Viewer(
        household_id=str(household["id"]),
        member_id=str(member["id"]),
        role=role,
        time_zone=str(household["time_zone"]),
    )


async def an_account(
    database: TestDatabase,
    household: Viewer,
    *,
    name: str = CHECKING,
    owner_member_id: str | None = None,
    visibility: Visibility | str = Visibility.SHARED,
) -> str:
    """A manual account of the household, written straight to the schema (`ACC-R05`)."""
    return await accounts_support.add_account(
        database,
        household_id=household.household_id,
        owner_member_id=owner_member_id or household.member_id,
        name=name,
        visibility=visibility,
    )


async def a_rule_matching_whole_foods(
    database: TestDatabase, *, category_id: str, priority: int = 10
) -> str:
    """A description that starts with WHOLE FOODS, assigning `category_id` (`CAT-S10`'s rule)."""
    household = await identity.the_household(database)
    return await categories.add_rule(
        database,
        household_id=str(household["id"]),
        category_id=category_id,
        priority=priority,
        description_test="STARTS_WITH",
        description_value="WHOLE FOODS",
    )


def the_banks_answer(*rows: dict[str, object]) -> str:
    """An Account Set reporting the checking account with these transactions (`SYN-R24`)."""
    return sync.an_account_set_of(
        sync.a_reported_account("1291-8823", CHECKING, "USD", transactions=rows, balance="4215.60")
    )


def a_reported_row(
    description: str, *, source_id: str, days_ago: int = 1, amount: str = "-42.15"
) -> dict[str, object]:
    """`SYN-R24`, `SYN-R34`: one reported transaction, in the protocol's own fields.

    The date is days back from the instant these tests call now, so a queue of several rows has an
    order of its own to prove (`CAT-R24`) and the second sync of `CAT-S24` still answers inside
    `SYN-R23`'s window.
    """
    return sync.a_reported_transaction(
        source_id,
        posted=sync.epoch_of(NOW - timedelta(days=days_ago)),
        amount=amount,
        description=description,
    )


async def a_mapped_connection(
    client: httpx.AsyncClient, *, token: str, bank: FakeBank
) -> tuple[str, str]:
    """A connection whose bank answered, and its checking account mapped to a linked one."""
    connection_id = await sync.a_claimed_connection(client, token=token, bank=bank, name=CHECKING)
    answered = await sync.validate_connection(client, connection_id, token=token)
    assert answered.status_code == 200, answered.text
    listed = await sync.read_reported_accounts(client, connection_id, token=token)
    assert listed.status_code == 200, listed.text
    row_id = sync.reported_account_id_for(listed, "1291-8823")
    mapped = await sync.map_reported_account(
        client, connection_id, row_id, token=token, name=CHECKING
    )
    assert mapped.status_code == 200, mapped.text
    return connection_id, str(mapped.json()["reported_account"]["spendle_account_id"])


async def a_sync_that_answered(
    client: httpx.AsyncClient, connection_id: str, *, token: str
) -> None:
    """`SYN-R22`: one sync, asserted to have run, so a scenario's rows are really stored."""
    synced = await sync.sync_connection(client, connection_id, token=token)
    assert synced.status_code == 200, synced.text


async def rows_of(database: TestDatabase, account_id: str) -> dict[str, dict[str, object]]:
    """Every row of one account, by its description, as the table holds it (`ACC-R18`)."""
    return {
        str(row["description"]): row
        for row in await accounts_support.transaction_rows(database, account_id=account_id)
    }


@pytest.mark.anyio
async def test_CAT_S22_the_queue_holds_the_uncategorized_rows_newest_first(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S22`, `CAT-R24` with `CAT-R26`: two of three rows wait, newest first, and it says two.

    The rule exists before the bank is asked, so the row it matches is given its category at the
    moment it arrives (`CAT-R16`) and is never a row the queue holds. The two that wait are the rows
    the scenario counts, and the queue carries the facts a screen draws — the household's own
    calendar day, the account's name, the amount in minor units and where the row came from.
    """
    with FakeBank(
        account_set=the_banks_answer(
            a_reported_row(WHOLE_FOODS, source_id="1291-8823-1", days_ago=3),
            a_reported_row(COFFEE, source_id="1291-8823-2", days_ago=1, amount="-4.75"),
            a_reported_row(SHELL, source_id="1291-8823-3", days_ago=2, amount="-48.20"),
        )
    ) as bank:
        async with api.joined(app) as (sam, sam_token):
            groceries = await the_category(database, GROCERIES)
            await a_rule_matching_whole_foods(database, category_id=groceries)
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            await a_sync_that_answered(sam, connection_id, token=sam_token)

    sam_viewer = await the_viewer(database)
    async with categories.acts_on(database) as acts:
        queue = await acts.read_queue(filters=parse_queue_filters(), viewer=sam_viewer)

    held = await rows_of(database, account_id)
    assert len(held) == 3
    assert queue.count == 2
    assert [one.description for one in queue.rows] == [COFFEE, SHELL]
    assert [one.transaction_id for one in queue.rows] == [
        str(held[COFFEE]["id"]),
        str(held[SHELL]["id"]),
    ]
    assert [one.posted_date for one in queue.rows] == [date(2026, 11, 30), date(2026, 11, 29)]
    assert {one.account_name for one in queue.rows} == {CHECKING}
    assert {one.amount_minor for one in queue.rows} == {-475, -4820}
    assert {one.origin for one in queue.rows} == {Origin.SYNC.value}
    # `CAT-R16`: the third row is not waiting, because a rule gave it a category as it was stored.
    assert str(held[WHOLE_FOODS]["category_id"]) == groceries
    assert held[WHOLE_FOODS]["category_source"] == CategorySource.RULE.value


@pytest.mark.anyio
async def test_CAT_S23_setting_a_category_from_the_queue_takes_the_row_out(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S23`, `CAT-R25`: one choice and one Save, and the row is answered for good.

    The Save is the transactions screen's own edit (`ACC-R22`), which is the act `CAT-R25` gives the
    queue's row: what the queue's read answers afterwards is the half this slice owns — the row is
    gone and the count is one lower, because a category a member set is a category the row carries
    (`CAT-R36`) and `CAT-R24` holds only the rows that carry none.
    """
    with FakeBank(
        account_set=the_banks_answer(
            a_reported_row(COFFEE, source_id="1291-8823-1", days_ago=1, amount="-4.75"),
            a_reported_row(SHELL, source_id="1291-8823-2", days_ago=2, amount="-48.20"),
        )
    ) as bank:
        async with api.joined(app) as (sam, sam_token):
            dining = await the_category(database, DINING)
            connection_id, _ = await a_mapped_connection(sam, token=sam_token, bank=bank)
            await a_sync_that_answered(sam, connection_id, token=sam_token)
            sam_viewer = await the_viewer(database)
            async with categories.acts_on(database) as acts:
                before = await acts.read_queue(filters=parse_queue_filters(), viewer=sam_viewer)
            assert before.count == 2
            coffee = next(one for one in before.rows if one.description == COFFEE)

            saved = await accounts_support.edit_transaction(
                sam, coffee.transaction_id, token=sam_token, category_id=dining
            )
            assert saved.status_code == 200, saved.text

            async with categories.acts_on(database) as acts:
                after = await acts.read_queue(filters=parse_queue_filters(), viewer=sam_viewer)

    assert after.count == before.count - 1
    assert [one.transaction_id for one in after.rows] == [
        one.transaction_id for one in before.rows if one.transaction_id != coffee.transaction_id
    ]
    held = await accounts_support.transaction_row(database, coffee.transaction_id)
    assert held is not None
    assert str(held["category_id"]) == dining
    assert held["category_source"] == CategorySource.MEMBER.value


@pytest.mark.anyio
async def test_CAT_S24_a_row_left_uncategorized_leaves_the_queue_and_stays_that_way(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`CAT-S24`, `CAT-R27` with `CAT-R17`: the act, and a rule afterwards does not undo it.

    The rule is made *after* the act, so it is one that would have matched the row the member left
    alone — and the sync that follows proves the rule is live by categorizing a new row of its own
    (`CAT-R16`) while the row the member decided about keeps no category, now or then: `SPD-R18`
    stores an existing row no second time, and no rule reaches a row that is already stored.
    """
    with FakeBank(
        account_set=the_banks_answer(
            a_reported_row(WHOLE_FOODS, source_id="1291-8823-1", days_ago=3)
        )
    ) as bank:
        async with api.joined(app) as (sam, sam_token):
            groceries = await the_category(database, GROCERIES)
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            await a_sync_that_answered(sam, connection_id, token=sam_token)
            held = await rows_of(database, account_id)
            assert len(held) == 1
            left_alone = str(held[WHOLE_FOODS]["id"])

            sam_viewer = await the_viewer(database)
            async with categories.acts_on(database) as acts:
                before = await acts.read_queue(filters=parse_queue_filters(), viewer=sam_viewer)
                assert before.count == 1
                await acts.leave_uncategorized(viewer=sam_viewer, transaction_id=left_alone)
                after = await acts.read_queue(filters=parse_queue_filters(), viewer=sam_viewer)
            assert after.count == 0

            decided = await accounts_support.transaction_row(database, left_alone)
            assert decided is not None
            assert decided["category_id"] is None
            assert decided["category_source"] == CategorySource.REVIEWED.value

            # The rule the member's own act answered `CAT-R18`'s question about, and a sync whose
            # bank answers with the same row again along with a new one the rule does match.
            await a_rule_matching_whole_foods(database, category_id=groceries)
            bank.account_set = the_banks_answer(
                a_reported_row(WHOLE_FOODS, source_id="1291-8823-1", days_ago=3),
                a_reported_row("WHOLE FOODS MKT 105", source_id="1291-8823-2", days_ago=2),
            )
            # `SYN-R22`: one connection is synced at most once an hour, so the second sync of the
            # same day waits the hour an Owner waits — the same window, `SYN-R23`, asked again.
            again = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            assert again.status_code == 200, again.text

            async with categories.acts_on(database) as acts:
                still_empty = await acts.read_queue(
                    filters=parse_queue_filters(), viewer=sam_viewer
                )

    assert still_empty.count == 0
    after_the_sync = await rows_of(database, account_id)
    assert set(after_the_sync) == {WHOLE_FOODS, "WHOLE FOODS MKT 105"}
    assert after_the_sync[WHOLE_FOODS]["category_id"] is None
    assert after_the_sync[WHOLE_FOODS]["category_source"] == CategorySource.REVIEWED.value
    # `CAT-R16`: the rule is live, which is what makes the row above a rule's own business if
    # nothing kept it away from it.
    assert str(after_the_sync["WHOLE FOODS MKT 105"]["category_id"]) == groceries
    assert after_the_sync["WHOLE FOODS MKT 105"]["category_source"] == CategorySource.RULE.value


@pytest.mark.anyio
async def test_CAT_S25_a_viewer_reads_the_queue_and_changes_nothing_in_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S25`, `CAT-R28`: the read is theirs, and every act in a row is refused by role.

    Both refusals are here: this slice's own act, and the edit the row's Save makes — the second of
    them through the real route, because `ACC-R13` is what refuses a Viewer there (`CAT-R19`'s
    spirit for every act on money data). Nothing is written by either attempt.
    """
    with FakeBank(
        account_set=the_banks_answer(
            a_reported_row(COFFEE, source_id="1291-8823-1", days_ago=1, amount="-4.75"),
            a_reported_row(SHELL, source_id="1291-8823-2", days_ago=2, amount="-48.20"),
        )
    ) as bank:
        async with api.joined(app) as (sam, sam_token):
            await identity.add_member(
                database, login_name="jordan", created_at=NOW, role=Role.VIEWER
            )
            connection_id, _ = await a_mapped_connection(sam, token=sam_token, bank=bank)
            await a_sync_that_answered(sam, connection_id, token=sam_token)

            jordan = await the_viewer(database, login_name="jordan", role=Role.VIEWER)
            async with categories.acts_on(database) as acts:
                queue = await acts.read_queue(filters=parse_queue_filters(), viewer=jordan)
                assert queue.count == 2
                with pytest.raises(Forbidden):
                    await acts.leave_uncategorized(
                        viewer=jordan, transaction_id=queue.rows[0].transaction_id
                    )

            async with api.joined(app, login_name="jordan") as (viewer, viewer_token):
                dining = await the_category(database, DINING)
                refused = await accounts_support.edit_transaction(
                    viewer, queue.rows[0].transaction_id, token=viewer_token, category_id=dining
                )

    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "forbidden"
    held = await accounts_support.transaction_row(database, queue.rows[0].transaction_id)
    assert held is not None
    assert held["category_id"] is None
    assert held["category_source"] is None


@pytest.mark.anyio
async def test_CAT_R24_the_queue_is_the_accounts_the_viewer_may_read(
    database: TestDatabase,
) -> None:
    """`CAT-R24`'s scope with `ACC-R11`: a private account of another member's is not in the queue.

    The row is in the household and waiting for a category, and the viewer here is the household's
    Owner — `ACC-R11` makes no exception for one, so the row is not counted, not read and not named.
    """
    sam = await the_viewer(database)
    alex = await identity.add_member(database, login_name="alex", created_at=NOW, role=Role.MEMBER)
    mine = await an_account(database, sam, name=CHECKING)
    theirs = await an_account(
        database, sam, name="Alex's Own", owner_member_id=alex, visibility=Visibility.PRIVATE
    )
    waiting_here = await accounts_support.add_transaction(
        database, account_id=mine, amount_minor=-475, description=COFFEE
    )
    await accounts_support.add_transaction(
        database, account_id=theirs, amount_minor=-4820, description=SHELL
    )

    async with categories.acts_on(database) as acts:
        queue = await acts.read_queue(filters=parse_queue_filters(), viewer=sam)

    assert queue.count == 1
    assert [one.transaction_id for one in queue.rows] == [waiting_here]
    assert [one.account_id for one in queue.rows] == [mine]


async def four_waiting_rows(
    database: TestDatabase, account_id: str, *, description: str = "Row"
) -> list[str]:
    """Four transactions of one account, each waiting for a category (`CAT-R40`'s chosen set)."""
    return [
        await accounts_support.add_transaction(
            database,
            account_id=account_id,
            amount_minor=-100 - number,
            description=f"{description} {number}",
        )
        for number in range(4)
    ]


@pytest.mark.anyio
async def test_CAT_S34_chosen_rows_are_answered_in_one_press(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S34`, `CAT-R40` with `CAT-R25`, `CAT-R27`: four rows in one press, each by its own act.

    The press is `SET_CATEGORY` with "Dining" and the four rows a member ticked, so each of the four
    carries "Dining" as a member's own setting (`CAT-R36`) and leaves the queue — and a fifth row
    nobody ticked is untouched, because only the rows that were chosen are answered. Then four other
    rows are left uncategorized on purpose in one press: each records `REVIEWED`, which is
    `CAT-R27`'s own act, and each leaves the queue.
    """
    async with api.joined(app) as (sam, sam_token):
        dining = await the_category(database, DINING)
        sam_viewer = await the_viewer(database)
        account_id = await an_account(database, sam_viewer)
        chosen = await four_waiting_rows(database, account_id)
        not_chosen = await accounts_support.add_transaction(
            database, account_id=account_id, amount_minor=-900, description="Not chosen"
        )

        pressed = await categories.answer_review_queue_bulk(
            sam,
            action="SET_CATEGORY",
            category_id=dining,
            transaction_ids=chosen,
            token=sam_token,
        )
        after = await categories.read_review_queue(sam)

    assert pressed.status_code == 200, pressed.text
    answer = pressed.json()
    assert answer["action"] == "SET_CATEGORY"
    assert sorted(answer["answered"]) == sorted(chosen)
    assert answer["refused"] == []
    for one in chosen:
        held = await accounts_support.transaction_row(database, one)
        assert held is not None
        assert str(held["category_id"]) == dining
        assert held["category_source"] == CategorySource.MEMBER.value
    # The row nobody ticked is as it was, and the four answered rows are out of the queue.
    unharmed = await accounts_support.transaction_row(database, not_chosen)
    assert unharmed is not None
    assert unharmed["category_id"] is None
    assert after.json()["count"] == 1
    assert [one["id"] for one in after.json()["transactions"]] == [not_chosen]

    # The same kind of press, the other action: four rows left uncategorized on purpose.
    async with api.joined(app) as (sam, sam_token):
        others = await four_waiting_rows(database, account_id, description="Left alone")
        left = await categories.answer_review_queue_bulk(
            sam,
            action="LEAVE_UNCATEGORIZED",
            transaction_ids=others,
            token=sam_token,
        )
        still = await categories.read_review_queue(sam)

    assert left.status_code == 200, left.text
    assert left.json()["action"] == "LEAVE_UNCATEGORIZED"
    assert sorted(left.json()["answered"]) == sorted(others)
    assert left.json()["refused"] == []
    for one in others:
        decided = await accounts_support.transaction_row(database, one)
        assert decided is not None
        assert decided["category_id"] is None
        assert decided["category_source"] == CategorySource.REVIEWED.value
    assert [one["id"] for one in still.json()["transactions"]] == [not_chosen]


@pytest.mark.anyio
async def test_CAT_S34_a_refused_row_is_named_and_stops_nobody(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S34`, `CAT-R40` with `CAT-R28`: one refused row among several, a Viewer answers none.

    The fourth row carries a category by the time the press lands — a member set one from another
    screen in between — so that row is refused with its own reason and its own name while the other
    three are answered and recorded: a press is several of one act, and one row's refusal is a fact
    about that row rather than about the press. `CAT-R28` is the other half: a Viewer's press of
    either action is refused before anything is read, and nothing is stored.
    """
    await identity.add_member(database, login_name="jordan", created_at=NOW, role=Role.VIEWER)
    async with api.joined(app) as (sam, sam_token):
        dining = await the_category(database, DINING)
        groceries = await the_category(database, GROCERIES)
        sam_viewer = await the_viewer(database)
        account_id = await an_account(database, sam_viewer)
        chosen = await four_waiting_rows(database, account_id)
        still_waiting = await accounts_support.add_transaction(
            database, account_id=account_id, amount_minor=-900, description="Still waiting"
        )
        # `CAT-R40`: the row carries a category by the time the press lands.
        changed = await accounts_support.edit_transaction(
            sam, chosen[3], token=sam_token, category_id=groceries
        )
        assert changed.status_code == 200, changed.text

        pressed = await categories.answer_review_queue_bulk(
            sam,
            action="SET_CATEGORY",
            category_id=dining,
            transaction_ids=chosen,
            token=sam_token,
        )

    assert pressed.status_code == 200, pressed.text
    answer = pressed.json()
    assert sorted(answer["answered"]) == sorted(chosen[:3])
    assert [one["transaction_id"] for one in answer["refused"]] == [chosen[3]]
    assert answer["refused"][0]["code"] == "row_carries_a_category"
    assert answer["refused"][0]["message"]
    for one in chosen[:3]:
        held = await accounts_support.transaction_row(database, one)
        assert held is not None
        assert str(held["category_id"]) == dining
        assert held["category_source"] == CategorySource.MEMBER.value
    # Nothing about the refused row changed: what it carries is what the member set there.
    refused_row = await accounts_support.transaction_row(database, chosen[3])
    assert refused_row is not None
    assert str(refused_row["category_id"]) == groceries
    assert refused_row["category_source"] == CategorySource.MEMBER.value

    # `CAT-R28`: a Viewer answers none, either action, and nothing is stored.
    async with api.joined(app, login_name="jordan") as (jordan, jordan_token):
        a_set = await categories.answer_review_queue_bulk(
            jordan,
            action="SET_CATEGORY",
            category_id=dining,
            transaction_ids=[still_waiting],
            token=jordan_token,
        )
        a_leaving = await categories.answer_review_queue_bulk(
            jordan,
            action="LEAVE_UNCATEGORIZED",
            transaction_ids=[still_waiting],
            token=jordan_token,
        )

    for refused_press in (a_set, a_leaving):
        assert refused_press.status_code == 403, refused_press.text
        assert refused_press.json()["error"]["code"] == "forbidden"
    unchanged = await accounts_support.transaction_row(database, still_waiting)
    assert unchanged is not None
    assert unchanged["category_id"] is None
    assert unchanged["category_source"] is None


@pytest.mark.anyio
async def test_TAG_S26_a_press_carries_the_tags_it_adds(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`TAG-S26`, `TAG-R23` with `TAG-R09`, `TAG-R10`: three chosen rows given a category and a tag.

    The bar held "Groceries" and the global tag "Horse" when the press was made, so each chosen row
    carries both afterwards — the tag in the act that answered the row rather than in a request of
    its own — and each add is recorded with the acting member. A row nobody ticked carries neither,
    and the queue's count falls by the three that were chosen.
    """
    household = await identity.the_household(database)
    horse = await tags.add_tag(database, household_id=str(household["id"]), name="Horse")
    async with api.joined(app) as (sam, sam_token):
        groceries = await the_category(database, GROCERIES)
        sam_viewer = await the_viewer(database)
        account_id = await an_account(database, sam_viewer)
        chosen = (await four_waiting_rows(database, account_id))[:3]
        not_chosen = await accounts_support.add_transaction(
            database, account_id=account_id, amount_minor=-900, description="Not chosen"
        )
        before = await categories.read_review_queue(sam)
        pressed = await categories.answer_review_queue_bulk(
            sam,
            action="SET_CATEGORY",
            category_id=groceries,
            transaction_ids=chosen,
            tag_ids=[horse],
            token=sam_token,
        )
        after = await categories.read_review_queue(sam)

    assert pressed.status_code == 200, pressed.text
    assert sorted(pressed.json()["answered"]) == sorted(chosen)
    assert pressed.json()["refused"] == []
    for one in chosen:
        held = await accounts_support.transaction_row(database, one)
        assert held is not None
        assert str(held["category_id"]) == groceries
        assert await tags.tags_carried_by(database, one) == ["Horse"]
    # The row nobody ticked carries no category and no tag, and the count fell by three.
    untouched = await accounts_support.transaction_row(database, not_chosen)
    assert untouched is not None
    assert untouched["category_id"] is None
    assert await tags.tags_carried_by(database, not_chosen) == []
    assert after.json()["count"] == before.json()["count"] - 3

    # Each add is that row's own act, recorded with the acting member (`TAG-R10`, `IDN-R51`).
    recorded = await identity.audit_rows(database, kind="transaction_tag_added")
    assert sorted(one["details"]["transaction_id"] for one in recorded) == sorted(chosen)
    assert {str(one["acting_member_id"]) for one in recorded} == {sam_viewer.member_id}


@pytest.mark.anyio
async def test_TAG_S28_a_row_that_may_not_take_the_tag_is_refused_whole(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`TAG-S28`, `TAG-R23` with `TAG-R09` and `CAT-R40`: the twenty-first tag refuses the row.

    One of the two chosen rows already carries the twenty tags a transaction may hold, so its own
    act is refused with the limit named. A row's act is one act, so that row keeps the category it
    had (none) rather than being answered by half; the other row carries "Groceries" and "Horse",
    and the press's answer names the refused row with its refusal.
    """
    household = await identity.the_household(database)
    horse = await tags.add_tag(database, household_id=str(household["id"]), name="Horse")
    async with api.joined(app) as (sam, sam_token):
        groceries = await the_category(database, GROCERIES)
        sam_viewer = await the_viewer(database)
        account_id = await an_account(database, sam_viewer)
        chosen = (await four_waiting_rows(database, account_id))[:2]
        full, room_to_spare = chosen
        # `TAG-R09`: a transaction carries at most twenty tags, and this row is full.
        for one in await tags.add_tags(database, household_id=str(household["id"]), count=20):
            await tags.carry(database, transaction_id=full, tag_id=one)
        pressed = await categories.answer_review_queue_bulk(
            sam,
            action="SET_CATEGORY",
            category_id=groceries,
            transaction_ids=chosen,
            tag_ids=[horse],
            token=sam_token,
        )

    assert pressed.status_code == 200, pressed.text
    answer = pressed.json()
    assert answer["answered"] == [room_to_spare]
    assert [one["transaction_id"] for one in answer["refused"]] == [full]
    assert answer["refused"][0]["message"] == "A transaction carries at most 20 tags."

    # Refused whole: the row carries no category and did not gain the tag, so nothing about it
    # changed while the other row was answered.
    held = await accounts_support.transaction_row(database, full)
    assert held is not None
    assert held["category_id"] is None
    assert "Horse" not in await tags.tags_carried_by(database, full)
    decided = await accounts_support.transaction_row(database, room_to_spare)
    assert decided is not None
    assert str(decided["category_id"]) == groceries
    assert await tags.tags_carried_by(database, room_to_spare) == ["Horse"]


@pytest.mark.anyio
async def test_CAT_S40_the_leaving_is_chosen_in_the_picker_and_carries_tags(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S40`, `CAT-R40` with `CAT-R27`, `TAG-R23`: the leaving chosen in the picker, with a tag.

    Three chosen rows and the picker holding *Uncategorized*: each carries no category, each records
    `REVIEWED` as its own act, and each leaves the queue. The bar may hold tags at the same time, so
    the same press carries "Horse" — a leaving and a tag are not alternatives.
    """
    household = await identity.the_household(database)
    horse = await tags.add_tag(database, household_id=str(household["id"]), name="Horse")
    async with api.joined(app) as (sam, sam_token):
        sam_viewer = await the_viewer(database)
        account_id = await an_account(database, sam_viewer)
        chosen = (await four_waiting_rows(database, account_id))[:3]
        before = await categories.read_review_queue(sam)
        pressed = await categories.answer_review_queue_bulk(
            sam,
            action="LEAVE_UNCATEGORIZED",
            transaction_ids=chosen,
            tag_ids=[horse],
            token=sam_token,
        )
        after = await categories.read_review_queue(sam)

    assert pressed.status_code == 200, pressed.text
    assert sorted(pressed.json()["answered"]) == sorted(chosen)
    assert pressed.json()["refused"] == []
    for one in chosen:
        left = await accounts_support.transaction_row(database, one)
        assert left is not None
        assert left["category_id"] is None
        assert left["category_source"] == CategorySource.REVIEWED.value
        assert await tags.tags_carried_by(database, one) == ["Horse"]
    assert after.json()["count"] == before.json()["count"] - 3
