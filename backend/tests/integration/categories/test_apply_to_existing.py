"""Applying a rule to transactions that already exist, and undoing it: `CAT-S16` to `S20`.

A rule's own application has no route until the screens arrive (slice 4.7), so the three acts are
driven through `tests/support/categories.acts_on` over the household the *real* setup made — its
fourteen categories (`CAT-R03`), its real tables, its real trail, and the accounts area's own reader
and writer for the rows an application runs over and changes (`CAT-R23`). Where a scenario says
"a synced transaction" (`CAT-S16`) the row is made by a real sync against the fake bank, because
that is what makes it a synced row rather than a row a helper wrote.

The four scenarios are held here as the acts behave:

- `CAT-S17` — the first request reports and changes nothing; the confirmed request changes every row
  it reported, and the trail holds one record naming the rule and the counts.
- `CAT-S18` — of forty matching rows, the five a member set are skipped and reported as skipped, and
  none of their categories moves (`CAT-R17`).
- `CAT-S19` — the undo restores what every one of the rows had, including one that another rule had
  categorized, and touches no other row.
- `CAT-S20` — a member's own scope is the whole of it: another member's private account is not
  counted, not changed, and not mentioned.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.accounts import Visibility
from spendle.accounts.domain.transactions import Origin
from spendle.categories.domain.applications import SkipReason
from spendle.categories.domain.errors import (
    ApplicationNotFound,
    RuleApplicationAlreadyUndone,
)
from spendle.categories.domain.rules import RuleTest
from spendle.shared.domain.categorisation import CategorySource
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_support
from tests.support import api, categories, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
GROCERIES = "Groceries"
DINING = "Dining"
CHECKING = "Everyday Checking"
WHOLE_FOODS = "WHOLE FOODS MKT 104"
#: `CAT-S17`, `CAT-S18`: the scenario's own figure, and the five of the forty a member set.
FORTY = 40
FIVE = 5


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


async def rows_that_match(
    database: TestDatabase,
    *,
    account_id: str,
    count: int,
    category_id: str | None = None,
    category_source: CategorySource | None = None,
    first_day: int = 1,
) -> list[str]:
    """`count` transactions of one account that the rule matches.

    A row a scenario says "a member set" is written with `category_source=MEMBER`, which is the
    state a member's own request leaves (`ACC-R22`, `CAT-R36`) — no act here is needed to arrange
    it, and none could: what a member did is a fact about a row, not an application to be replayed.
    """
    made: list[str] = []
    for index in range(count):
        made.append(
            await accounts_support.add_transaction(
                database,
                account_id=account_id,
                amount_minor=-4215 - index,
                description=f"{WHOLE_FOODS} {index}",
                posted_date=datetime(2026, 11, first_day, tzinfo=UTC).date(),
                category_id=category_id,
                category_source=category_source,
            )
        )
    return made


async def categories_of(database: TestDatabase, account_id: str) -> dict[str, str | None]:
    """Every row of one account, by id, as the category it carries (`ACC-R18`)."""
    return {
        str(row["id"]): None if row["category_id"] is None else str(row["category_id"])
        for row in await accounts_support.transaction_rows(database, account_id=account_id)
    }


def the_banks_answer(*rows: dict[str, object]) -> str:
    """An Account Set reporting the checking account with these transactions (`SYN-R24`)."""
    return sync.an_account_set_of(
        sync.a_reported_account("1291-8823", CHECKING, "USD", transactions=rows, balance="4215.60")
    )


def a_reported_row(
    description: str,
    *,
    amount: str = "-42.15",
    source_id: str = "1291-8823-1",
    payee: str | None = None,
) -> dict[str, object]:
    """`SYN-R24`, `SYN-R34`: one reported transaction, in the protocol's own fields."""
    return sync.a_reported_transaction(
        source_id, posted=sync.epoch_of(NOW), amount=amount, description=description, payee=payee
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


@pytest.mark.anyio
async def test_CAT_S16_a_rule_made_from_a_synced_transaction_is_prefilled_from_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S16`, `CAT-R18`: the three facts of a synced row become a rule's conditions.

    The row is a real sync's, so what is prefilled is the description and the payee the bank
    reported and the account it was reported into. The rule carries a priority of its own, which
    `CAT-R12` asks of every rule: the row prefills conditions and nothing else.
    """
    with FakeBank(
        account_set=the_banks_answer(a_reported_row(WHOLE_FOODS, payee="Whole Foods Market"))
    ) as bank:
        async with api.joined(app) as (sam, sam_token):
            groceries = await the_category(database, GROCERIES)
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text

    held = await accounts_support.transaction_rows(database, account_id=account_id)
    assert len(held) == 1
    assert str(held[0]["origin"]) == Origin.SYNC.value

    sam_viewer = await the_viewer(database)
    async with categories.acts_on(database) as acts:
        made = await acts.create_rule_from_a_transaction(
            viewer=sam_viewer,
            transaction_id=str(held[0]["id"]),
            category_id=groceries,
            priority=30,
        )

    assert made.priority == 30
    assert made.category_id == groceries
    assert made.description_test is RuleTest.CONTAINS
    assert made.description_value == WHOLE_FOODS
    assert made.payee_test is RuleTest.EQUALS
    assert made.payee_value == "Whole Foods Market"
    assert made.account_id == account_id


@pytest.fixture(autouse=True)
def the_household_is_set_up(database: TestDatabase, app: ASGIApp) -> None:
    """The real setup's household, so the fourteen categories of `CAT-R03` are the spec's own.

    Every act here runs over the household the setup route made — the same household `tests/
    integration/categories/test_rules.py` starts from — because a category id and a member id that
    came from a helper would be this file's own fiction rather than the application's.
    """
    asyncio.run(_set_the_instance_up(app))


async def _set_the_instance_up(app: ASGIApp) -> None:
    """One browser sets the instance up, and signs out again (`IDN-R01`, `IDN-R38`)."""
    async with api.signed_in(app):
        return


@pytest.mark.anyio
async def test_CAT_S17_the_report_changes_nothing_and_the_second_request_changes_all_of_them(
    database: TestDatabase,
) -> None:
    """`CAT-S17`, `CAT-R20`: forty is reported first, and only the confirmation changes them.

    Both halves are asserted against the table rather than against the act's answer: after the
    report no row carries a category, and after the second request all forty do — with one record in
    the trail naming the rule and the count, which is the half of `CAT-R20` a screen cannot show.
    """
    sam = await the_viewer(database)
    account_id = await an_account(database, sam)
    groceries = await the_category(database, GROCERIES)
    rule_id = await a_rule_matching_whole_foods(database, category_id=groceries)
    made = await rows_that_match(database, account_id=account_id, count=FORTY)

    async with categories.acts_on(database) as acts:
        reported = await acts.apply_rule(viewer=sam, rule_id=rule_id)
        assert reported.changed == FORTY
        assert reported.already_carried == ()
        assert reported.skipped == ()
        assert reported.application_id is None
        assert reported.accounts_looked_at == 1

        # `CAT-R20`: the first request changed nothing at all.
        assert set((await categories_of(database, account_id)).values()) == {None}
        assert await identity.audit_rows(database, kind="rule_applied") == []

        applied = await acts.apply_rule(viewer=sam, rule_id=rule_id, confirm=True)

    assert applied.application_id is not None
    assert applied.changed == FORTY
    assert set((await categories_of(database, account_id)).values()) == {groceries}
    assert set(made) == set(await categories_of(database, account_id))

    recorded = await identity.audit_rows(database, kind="rule_applied")
    assert len(recorded) == 1
    assert recorded[0]["acting_member_id"] == sam.member_id
    assert recorded[0]["details"]["rule_id"] == rule_id
    assert recorded[0]["details"]["changed"] == FORTY
    assert recorded[0]["details"]["application_id"] == applied.application_id


@pytest.mark.anyio
async def test_CAT_S18_the_five_a_member_set_are_skipped_and_reported_as_skipped(
    database: TestDatabase,
) -> None:
    """`CAT-S18`, `CAT-R17` with `CAT-R22`: thirty-five change, five are skipped, and none moves.

    The five carry a category a member set (`CAT-R36`), so they are the rows `CAT-R17` protects: the
    report names five skipped for that reason, the second request leaves their categories and their
    source exactly as they were, and the trail's record carries the count.
    """
    sam = await the_viewer(database)
    account_id = await an_account(database, sam)
    groceries = await the_category(database, GROCERIES)
    dining = await the_category(database, DINING)
    rule_id = await a_rule_matching_whole_foods(database, category_id=groceries)
    eligible = await rows_that_match(database, account_id=account_id, count=FORTY - FIVE)
    theirs = await rows_that_match(
        database,
        account_id=account_id,
        count=FIVE,
        category_id=dining,
        category_source=CategorySource.MEMBER,
        first_day=2,
    )

    async with categories.acts_on(database) as acts:
        reported = await acts.apply_rule(viewer=sam, rule_id=rule_id)
        assert reported.changed == FORTY - FIVE
        assert reported.skipped_a_member_set == FIVE
        assert reported.skipped_a_split == 0
        assert [one.reason for one in reported.skipped] == [SkipReason.A_MEMBER_SET_IT] * FIVE
        assert {one.category_id for one in reported.skipped} == {dining}

        applied = await acts.apply_rule(viewer=sam, rule_id=rule_id, confirm=True)

    assert applied.changed == FORTY - FIVE
    after = await categories_of(database, account_id)
    assert {after[one] for one in eligible} == {groceries}
    assert {after[one] for one in theirs} == {dining}
    for one in theirs:
        held = await accounts_support.transaction_row(database, one)
        assert held is not None
        assert held["category_source"] == CategorySource.MEMBER.value

    recorded = await identity.audit_rows(database, kind="rule_applied")
    assert len(recorded) == 1
    assert recorded[0]["details"]["changed"] == FORTY - FIVE
    assert recorded[0]["details"]["skipped_a_member_set"] == FIVE


@pytest.mark.anyio
async def test_CAT_S19_the_undo_puts_every_row_back_to_what_it_had(database: TestDatabase) -> None:
    """`CAT-S19`, `CAT-R21`: every one of the rows goes back, and nothing else is touched.

    One of the thirty-five carried a category another rule had given it before this application ran,
    so the undo has two answers to restore: a category, and an absence. The row that does not match
    the rule at all is not in the application, and after the undo it still is not.
    """
    sam = await the_viewer(database)
    account_id = await an_account(database, sam)
    groceries = await the_category(database, GROCERIES)
    dining = await the_category(database, DINING)
    rule_id = await a_rule_matching_whole_foods(database, category_id=groceries)
    others = await rows_that_match(database, account_id=account_id, count=FORTY - FIVE - 1)
    was_dining = await rows_that_match(
        database,
        account_id=account_id,
        count=1,
        category_id=dining,
        category_source=CategorySource.RULE,
        first_day=2,
    )
    untouched = await accounts_support.add_transaction(
        database, account_id=account_id, amount_minor=-399, description="SQ *COFFEE"
    )

    async with categories.acts_on(database) as acts:
        applied = await acts.apply_rule(viewer=sam, rule_id=rule_id, confirm=True)
        assert applied.changed == FORTY - FIVE
        assert applied.application_id is not None
        assert set((await categories_of(database, account_id)).values()) == {groceries, None}

        undone = await acts.undo_application(viewer=sam, application_id=applied.application_id)

    assert len(undone) == FORTY - FIVE
    after = await categories_of(database, account_id)
    assert {after[one] for one in others} == {None}
    assert {after[one] for one in was_dining} == {dining}
    assert after[untouched] is None
    # `CAT-R36`: the category the undo put back is a rule's, and the row it never touched has none.
    restored = await accounts_support.transaction_row(database, was_dining[0])
    assert restored is not None
    assert restored["category_source"] == CategorySource.RULE.value

    recorded = await identity.audit_rows(database, kind="rule_application_undone")
    assert len(recorded) == 1
    assert recorded[0]["details"]["application_id"] == applied.application_id
    assert recorded[0]["details"]["restored"] == FORTY - FIVE

    # `CAT-R21`: one application is one act, so undoing it twice is refused rather than repeated.
    async with categories.acts_on(database) as acts:
        with pytest.raises(RuleApplicationAlreadyUndone):
            await acts.undo_application(viewer=sam, application_id=applied.application_id)
        with pytest.raises(ApplicationNotFound):
            await acts.undo_application(viewer=sam, application_id=categories.new_id())


@pytest.mark.anyio
async def test_CAT_S20_only_the_accounts_the_member_may_see_are_counted_and_changed(
    database: TestDatabase,
) -> None:
    """`CAT-S20`, `CAT-R23` with `ACC-R11`: another member's private account is not this act's.

    The member here is the household's Owner, and `ACC-R11` makes no exception for one: the private
    account is not counted, not read and not changed — and the report says nothing about it, so a
    member cannot learn from it that the account exists (`SPD-R12`).
    """
    sam = await the_viewer(database)
    alex = await identity.add_member(database, login_name="alex", created_at=NOW, role=Role.MEMBER)
    mine = await an_account(database, sam, name=CHECKING)
    theirs = await an_account(
        database, sam, name="Alex's Own", owner_member_id=alex, visibility=Visibility.PRIVATE
    )
    groceries = await the_category(database, GROCERIES)
    rule_id = await a_rule_matching_whole_foods(database, category_id=groceries)
    mine_rows = await rows_that_match(database, account_id=mine, count=FORTY)
    their_rows = await rows_that_match(database, account_id=theirs, count=FIVE)

    async with categories.acts_on(database) as acts:
        reported = await acts.apply_rule(viewer=sam, rule_id=rule_id, confirm=True)

    assert reported.accounts_looked_at == 1
    assert reported.changed == FORTY
    after_mine = await categories_of(database, mine)
    after_theirs = await categories_of(database, theirs)
    assert set(after_mine) == set(mine_rows)
    assert set(after_theirs) == set(their_rows)
    assert set(after_mine.values()) == {groceries}
    assert set(after_theirs.values()) == {None}
    # `CAT-R23` with `CAT-R21`: the record holds the forty rows of the scope, and no row of the
    # other.
    recorded = await categories.rule_application_rows(database)
    assert len(recorded) == FORTY
    assert {str(row["transaction_id"]) for row in recorded} == set(mine_rows)


@pytest.mark.anyio
async def test_CAT_R19_a_viewer_may_not_apply_a_rule_or_start_one_from_a_transaction(
    database: TestDatabase,
) -> None:
    """`CAT-R19` with `ACC-R13`: a Viewer changes no transaction, so neither act is theirs.

    Both are refused before anything is read, and the rows are exactly as they were: an application
    writes a category on other rows, and a rule made from a transaction is a rule — which is the two
    acts `CAT-R19` and `ACC-R13` refuse a Viewer between them.
    """
    await identity.add_member(database, login_name="jordan", created_at=NOW, role=Role.VIEWER)
    jordan = await the_viewer(database, login_name="jordan", role=Role.VIEWER)
    sam = await the_viewer(database)
    account_id = await an_account(database, sam, name=CHECKING)
    groceries = await the_category(database, GROCERIES)
    rule_id = await a_rule_matching_whole_foods(database, category_id=groceries)
    made = await rows_that_match(database, account_id=account_id, count=3)

    async with categories.acts_on(database) as acts:
        with pytest.raises(Forbidden):
            await acts.apply_rule(viewer=jordan, rule_id=rule_id)
        with pytest.raises(Forbidden):
            await acts.apply_rule(viewer=jordan, rule_id=rule_id, confirm=True)
        with pytest.raises(Forbidden):
            await acts.create_rule_from_a_transaction(
                viewer=jordan, transaction_id=made[0], category_id=groceries, priority=40
            )

    assert set((await categories_of(database, account_id)).values()) == {None}
    assert await identity.audit_rows(database, kind="rule_applied") == []
    assert len(await categories.rule_rows(database)) == 1
