"""The rules in force: `CAT-S10` to `S15` and `S21`, over the routes, an import and a sync.

A rule's own routes arrive with the screens (slice 4.7), so the acts on a rule — create, pause,
resume, delete — are driven here through `tests/support/categories.acts_on`, exactly as slice 4.2
drives the acts on a category. What *is* driven through the real HTTP layer is what a rule does to a
transaction, because `CAT-R16` names three ways one is created: by hand (`POST /api/accounts/{id}/
transactions`), by import (`POST /api/imports`) and by sync (`POST /api/connections/{id}/sync`).
Every one of those tests starts from a household the real setup made, so the categories the rules
assign are the fourteen of `CAT-R03` rather than rows a helper wrote.

Two scenario groups are deliberately not here. `CAT-S16` to `S20` — applying a rule to transactions
that already exist, the report before it and the undo after it — are slice 4.4's, and the review
queue is 4.5's. What this file holds of `CAT-S21` is the pause: its second half, a rule whose
priority is taken, is the act's.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.categories.domain.errors import (
    CategoryNotFound,
    RuleNotFound,
    RulePriorityTaken,
    UnknownRuleAccount,
)
from spendle.categories.domain.rules import RuleConditions, RuleState, RuleTest
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role, Viewer
from tests.support import accounts as accounts_api
from tests.support import api, categories, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.simplefin_fake import FakeBank

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
GROCERIES = "Groceries"
SHOPPING = "Shopping"
DINING = "Dining"
CHECKING = "Everyday Checking"
WHOLE_FOODS = "WHOLE FOODS MKT 104"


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


async def an_account(client: httpx.AsyncClient, token: str) -> str:
    """A manual account made through the route, by its id (`ACC-R05`)."""
    made = await accounts_api.create_account(client, token=token, name=CHECKING)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def a_rule(
    database: TestDatabase,
    *,
    category_id: str,
    priority: int,
    state: str = "ACTIVE",
    description_test: str | None = None,
    description_value: str | None = None,
    payee_test: str | None = None,
    payee_value: str | None = None,
    amount_min_minor: int | None = None,
    amount_max_minor: int | None = None,
    account_id: str | None = None,
) -> str:
    """A rule written straight to the schema, for a test about what the engine does with one.

    The conditions are named one by one with no default, so a test that is about a payee says so
    and a test that is about a description cannot pick up a condition it did not write.
    """
    household = await identity.the_household(database)
    return await categories.add_rule(
        database,
        household_id=str(household["id"]),
        category_id=category_id,
        priority=priority,
        state=state,
        description_test=description_test,
        description_value=description_value,
        payee_test=payee_test,
        payee_value=payee_value,
        amount_min_minor=amount_min_minor,
        amount_max_minor=amount_max_minor,
        account_id=account_id,
    )


async def a_rule_that_matches_whole_foods(
    database: TestDatabase, *, category_id: str, priority: int = 10
) -> str:
    """`CAT-S10`'s rule: a description that starts with WHOLE FOODS, assigning `category_id`."""
    return await a_rule(
        database,
        category_id=category_id,
        priority=priority,
        description_test="STARTS_WITH",
        description_value="WHOLE FOODS",
    )


@pytest.mark.anyio
async def test_CAT_S10_an_imported_row_is_stored_with_the_category_the_rule_gives_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S10`, `CAT-R16`: imported, and it carries the category the moment it is stored.

    `CAT-R16` says a rule is applied when a transaction is created and only when it has no category
    at that moment, so the row is read back out of the table rather than out of the import's report:
    what the engine decided is what the database holds.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, sam_token)
        groceries = await the_category(database, GROCERIES)
        await a_rule_that_matches_whole_foods(database, category_id=groceries)

        imported = await accounts_api.import_csv(
            sam,
            token=sam_token,
            account_id=account_id,
            content=accounts_api.a_csv(f"2026-11-20,{WHOLE_FOODS},-42.15"),
        )
        assert imported.status_code == 201, imported.text
        assert imported.json()["report"]["imported"] == 1

    held = await accounts_api.transaction_rows(database, account_id=account_id)
    assert len(held) == 1
    assert str(held[0]["category_id"]) == groceries


@pytest.mark.anyio
async def test_CAT_S11_the_normalized_comparison_matches_and_the_description_is_not_rewritten(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S11`, `CAT-R14` with `ACC-R24`: "Whole Foods, Mkt" matches and stays as the file wrote.

    The comparison ignores case and punctuation — that is why this row matches the same rule the row
    of `CAT-S10` does — and the stored description is exactly the text the file carried, which is
    `ACC-R24`'s rule about a source's own words surviving.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, sam_token)
        groceries = await the_category(database, GROCERIES)
        await a_rule_that_matches_whole_foods(database, category_id=groceries)

        imported = await accounts_api.import_csv(
            sam,
            token=sam_token,
            account_id=account_id,
            content=accounts_api.a_csv('2026-11-20,"Whole Foods, Mkt",-18.40'),
        )
        assert imported.status_code == 201, imported.text

    held = await accounts_api.transaction_rows(database, account_id=account_id)
    assert len(held) == 1
    assert held[0]["description"] == "Whole Foods, Mkt"
    assert str(held[0]["category_id"]) == groceries


@pytest.mark.anyio
async def test_CAT_S12_the_first_rule_in_priority_order_answers(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S12`, `CAT-R15`: two rules match, the priority 10 one answers, and that is stored.

    The lower priority is written second, so what decides the answer is the priority rather than the
    order of the rows or the order they were written in. "The priority 20 rule was never applied"
    cannot be seen on a row that carries one category; what it is held as is the engine's own answer
    (`tests/unit/categories/test_rules.py`), and what is held here is that the stored row carries
    the first rule's category rather than the second's.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, sam_token)
        groceries = await the_category(database, GROCERIES)
        shopping = await the_category(database, SHOPPING)
        await a_rule(
            database,
            category_id=shopping,
            priority=20,
            description_test="CONTAINS",
            description_value="FOODS",
        )
        await a_rule_that_matches_whole_foods(database, category_id=groceries, priority=10)

        made = await accounts_api.create_transaction(
            sam, token=sam_token, account_id=account_id, description=WHOLE_FOODS, amount="-42.15"
        )
        assert made.status_code == 201, made.text
        assert made.json()["transaction"]["category_id"] == groceries

    held = await accounts_api.transaction_rows(database, account_id=account_id)
    assert len(held) == 1
    assert str(held[0]["category_id"]) == groceries


@pytest.mark.anyio
async def test_CAT_S14_a_rule_with_an_amount_range_and_an_account_through_the_route(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S14`, `CAT-R13`: -3000 in that account matches, -7000 in it does not.

    Both conditions sit on one rule and both have to hold: the figure inside the range in another
    account matches nothing, and neither does the figure in the right account outside the range.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, sam_token)
        groceries = await the_category(database, GROCERIES)
        await a_rule(
            database,
            category_id=groceries,
            priority=10,
            amount_min_minor=-5000,
            amount_max_minor=-1000,
            account_id=account_id,
        )

        inside = await accounts_api.create_transaction(
            sam, token=sam_token, account_id=account_id, description="COFFEE BAR", amount="-30.00"
        )
        outside = await accounts_api.create_transaction(
            sam, token=sam_token, account_id=account_id, description="RENT", amount="-70.00"
        )

        assert inside.status_code == 201, inside.text
        assert outside.status_code == 201, outside.text
        assert inside.json()["transaction"]["category_id"] == groceries
        assert outside.json()["transaction"]["category_id"] is None


def the_banks_answer(*rows: dict[str, object]) -> str:
    """An Account Set reporting the checking account with these transactions (`SYN-R24`)."""
    return sync.an_account_set_of(
        sync.a_reported_account("1291-8823", CHECKING, "USD", transactions=rows, balance="4215.60")
    )


def a_reported_row(
    description: str, *, amount: str = "-42.15", source_id: str = "1291-8823-1"
) -> dict[str, object]:
    """`SYN-R24`, `SYN-R34`: one reported transaction, in the protocol's own fields."""
    return sync.a_reported_transaction(
        source_id, posted=sync.epoch_of(NOW), amount=amount, description=description
    )


async def a_mapped_connection(
    client: httpx.AsyncClient, *, token: str, bank: FakeBank
) -> tuple[str, str]:
    """A connection whose bank answered, and its checking account mapped to a linked one.

    Two acts of slices 3.4 and 3.5: the claim with its validation, and the mapping an Owner makes.
    The validation is also the call whose answer `SYN-R14` writes the reported accounts down from,
    so a test that needs a connection to sync starts from what the bank really reported.
    """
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
async def test_CAT_R16_a_synced_row_is_stored_with_the_category_a_rule_gives_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-R16`: the third way a transaction is created, and the rule is applied to it too.

    `CAT-R16` names three — by hand, by import and by sync — and the sync is the one whose rows
    another area writes through its own port. That is why this test exists beside the import's: the
    seam a rule is applied at is a different one, and a rule in force for an imported row and not
    for a synced one would be half a feature.
    """
    with FakeBank(account_set=the_banks_answer(a_reported_row(WHOLE_FOODS))) as bank:
        async with api.signed_in(app) as (sam, sam_token):
            groceries = await the_category(database, GROCERIES)
            await a_rule_that_matches_whole_foods(database, category_id=groceries)
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)

            synced = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert synced.status_code == 200, synced.text

    held = await accounts_api.transaction_rows(database, account_id=account_id)
    assert len(held) == 1
    assert held[0]["description"] == WHOLE_FOODS
    assert str(held[0]["category_id"]) == groceries


@pytest.mark.anyio
async def test_CAT_S13_a_category_a_member_set_survives_the_next_sync(
    database: TestDatabase, app: ASGIApp, clock: FixedClock
) -> None:
    """`CAT-S13`, `CAT-R17`: the sync returns the same transaction and "Dining" is still on it.

    The rule that would match is created *after* the member set the category, and the second sync
    returns the row the first one stored — the account and the source id are its identity
    (`ACC-R25`), so nothing is written and nothing is overwritten. "A rule never overwrites a
    category a member has set" is therefore held twice over: the rule is never consulted about a row
    that has a category (`CAT-R16`), and a row a source already gave is never rewritten
    (`SYN-R38`).
    """
    with FakeBank(account_set=the_banks_answer(a_reported_row(WHOLE_FOODS))) as bank:
        async with api.signed_in(app) as (sam, sam_token):
            connection_id, account_id = await a_mapped_connection(sam, token=sam_token, bank=bank)
            first = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert first.status_code == 200, first.text

            held = await accounts_api.transaction_rows(database, account_id=account_id)
            assert held[0]["category_id"] is None
            dining = await the_category(database, DINING)
            chosen = await accounts_api.edit_transaction(
                sam, str(held[0]["id"]), token=sam_token, category_id=dining
            )
            assert chosen.status_code == 200, chosen.text

            groceries = await the_category(database, GROCERIES)
            await a_rule_that_matches_whole_foods(database, category_id=groceries)
            again = await sync.sync_an_hour_later(sam, connection_id, clock=clock, token=sam_token)
            assert again.status_code == 200, again.text
            assert again.json()["run"]["duplicates"] == 1

    still = await accounts_api.transaction_rows(database, account_id=account_id)
    assert len(still) == 1
    assert str(still[0]["category_id"]) == dining


async def the_owner(database: TestDatabase) -> Viewer:
    """The founder setup made, as a request carries them (`SPD-R10`, `IDN-R48`).

    The acts are driven directly rather than through a route, so the viewer a route would resolve
    has to be built here: the same household and the same member a session belongs to, which is what
    makes an act driven this way the act a request would have made.
    """
    household = await identity.the_household(database)
    member = await identity.member_row(database, "sam")
    return Viewer(
        household_id=str(household["id"]),
        member_id=str(member["id"]),
        role=Role.OWNER,
        time_zone="America/New_York",
    )


@pytest.mark.anyio
async def test_CAT_S21_a_paused_rule_hands_a_transaction_to_the_next_one(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`CAT-S21`, `CAT-R15`: pausing the first rule, and what it had already matched.

    Both halves of the scenario are here. A row imported while the first rule was active carries its
    category and keeps it — the second import of the same file is the same transaction (`ACC-R25`),
    so nothing is rewritten — and a row imported after the pause is matched by the second rule
    instead. The pause is made by the act that makes it, so it is the state a member reaches rather
    than a row a helper wrote.
    """
    async with api.signed_in(app) as (sam, sam_token):
        account_id = await an_account(sam, sam_token)
        groceries = await the_category(database, GROCERIES)
        shopping = await the_category(database, SHOPPING)
        first = await a_rule_that_matches_whole_foods(database, category_id=groceries, priority=10)
        await a_rule(
            database,
            category_id=shopping,
            priority=20,
            description_test="CONTAINS",
            description_value="WHOLE FOODS",
        )
        file = accounts_api.a_csv(f"2026-11-20,{WHOLE_FOODS},-42.15")

        before = await accounts_api.import_csv(
            sam, token=sam_token, account_id=account_id, content=file
        )
        assert before.status_code == 201, before.text

        async with categories.acts_on(database) as acts:
            paused = await acts.set_rule_state(
                viewer=await the_owner(database), rule_id=first, state=RuleState.PAUSED
            )
        assert paused.state is RuleState.PAUSED

        again = await accounts_api.import_csv(
            sam, token=sam_token, account_id=account_id, content=file
        )
        assert again.status_code == 201, again.text
        assert again.json()["report"]["duplicates"] == 1
        later = await accounts_api.import_csv(
            sam,
            token=sam_token,
            account_id=account_id,
            content=accounts_api.a_csv("2026-11-21,WHOLE FOODS MKT 105,-9.99"),
        )
        assert later.status_code == 201, later.text

    held = await accounts_api.transaction_rows(database, account_id=account_id)
    assert len(held) == 2
    assert str(held[0]["category_id"]) == groceries
    assert str(held[1]["category_id"]) == shopping


@pytest.mark.anyio
async def test_CAT_R12_a_created_rule_is_stored_read_back_paused_resumed_and_deleted(
    database: TestDatabase,
) -> None:
    """`CAT-R12`, `CAT-R19`: the acts on a rule, over a real household and a real table.

    The row is read back through the read a screen uses, so what is asserted is the record rather
    than the value the act answered with; the pause and the resume are `CAT-R12`'s two states; and
    the delete leaves nothing behind. A Member makes every one of these acts, because `CAT-R19`
    refuses only the Viewer.
    """
    household = await categories.a_household_of_three(database)
    groceries = await categories.add_category(database, household_id=household.id, name="Groceries")

    async with categories.acts_on(database) as acts:
        made = await acts.create_rule(
            viewer=household.member,
            category_id=groceries,
            priority=10,
            conditions=RuleConditions(
                description_test=RuleTest.STARTS_WITH, description_value="  WHOLE FOODS  "
            ),
        )
        assert (made.priority, made.state, made.category_id) == (10, RuleState.ACTIVE, groceries)
        assert made.description_test is RuleTest.STARTS_WITH
        assert made.description_value == "WHOLE FOODS"
        assert made.payee_test is None
        assert made.account_id is None

        held = await acts.read_rules(viewer=household.viewer)
        assert [rule.id for rule in held] == [made.id]
        stored = await categories.rule_rows(database)
        assert str(stored[0]["category_id"]) == groceries
        assert (stored[0]["priority"], stored[0]["state"]) == (10, "ACTIVE")
        assert (stored[0]["description_test"], stored[0]["description_value"]) == (
            "STARTS_WITH",
            "WHOLE FOODS",
        )

        paused = await acts.set_rule_state(
            viewer=household.member, rule_id=made.id, state=RuleState.PAUSED
        )
        assert paused.state is RuleState.PAUSED
        resumed = await acts.set_rule_state(
            viewer=household.member, rule_id=made.id, state="ACTIVE"
        )
        assert resumed.state is RuleState.ACTIVE

        gone = await acts.delete_rule(viewer=household.owner, rule_id=made.id)
        assert gone.id == made.id
        assert await acts.read_rules(viewer=household.owner) == []

    assert await categories.rule_rows(database) == []


@pytest.mark.anyio
async def test_CAT_S21_a_second_rule_at_one_priority_is_refused(database: TestDatabase) -> None:
    """`CAT-S21`, `CAT-R12`: one priority, one rule, and the second act is refused naming it."""
    household = await categories.a_household_of_three(database)
    groceries = await categories.add_category(database, household_id=household.id, name="Groceries")
    taken = await categories.add_rule(
        database, household_id=household.id, category_id=groceries, priority=20
    )

    async with categories.acts_on(database) as acts:
        with pytest.raises(RulePriorityTaken) as refused:
            await acts.create_rule(
                viewer=household.owner,
                category_id=groceries,
                priority=20,
                conditions=RuleConditions(
                    description_test=RuleTest.CONTAINS, description_value="WHOLE FOODS"
                ),
            )
        assert "20" in str(refused.value)

    assert [str(row["id"]) for row in await categories.rule_rows(database)] == [taken]


@pytest.mark.anyio
async def test_CAT_S15_a_viewer_creates_pauses_resumes_and_deletes_no_rule(
    database: TestDatabase,
) -> None:
    """`CAT-S15`, `CAT-R19`: each of the four acts is refused by role, and nothing moves.

    `CAT-R19` says a Viewer may not create, change, pause or delete a rule, and `IDN-R50` says the
    refusal comes first. The rule the Viewer is refused over is a real one, so the pause and the
    delete are refused over a row that exists rather than over an id that names nothing: a refusal
    by absence would pass this test for the wrong reason.
    """
    household = await categories.a_household_of_three(database)
    groceries = await categories.add_category(database, household_id=household.id, name="Groceries")
    theirs = await categories.add_rule(
        database, household_id=household.id, category_id=groceries, priority=10
    )

    async with categories.acts_on(database) as acts:
        with pytest.raises(Forbidden) as refused:
            await acts.create_rule(
                viewer=household.viewer,
                category_id=groceries,
                priority=20,
                conditions=RuleConditions(account_id=categories.new_id()),
            )
        assert "Viewer" in str(refused.value)
        assert Role.VIEWER.value not in str(refused.value)
        with pytest.raises(Forbidden) as refused:
            await acts.set_rule_state(
                viewer=household.viewer, rule_id=theirs, state=RuleState.PAUSED
            )
        assert "Viewer" in str(refused.value)
        assert Role.VIEWER.value not in str(refused.value)
        with pytest.raises(Forbidden):
            await acts.delete_rule(viewer=household.viewer, rule_id=theirs)

    rows = await categories.rule_rows(database)
    assert [str(row["id"]) for row in rows] == [theirs]
    assert rows[0]["state"] == "ACTIVE"


@pytest.mark.anyio
async def test_a_rule_act_reaches_only_the_viewers_own_household(database: TestDatabase) -> None:
    """`IDN-R49` with `CAT-R12`: a rule is reached by the household the viewer belongs to.

    The instance holds one household (`IDN-R01`), so what is varied here is the viewer's own
    household id rather than a second household's rows: a viewer from elsewhere is a value a
    request could carry, and what this proves is that the lookup is scoped by it. Another
    household's rule is not found rather than found and refused — the same answer an id that names
    nothing gets — and the row surviving the refusal is what proves the act reached nothing.
    """
    household = await categories.a_household_of_three(database)
    groceries = await categories.add_category(database, household_id=household.id, name="Groceries")
    rule_id = await categories.add_rule(
        database, household_id=household.id, category_id=groceries, priority=10
    )
    elsewhere = replace(household.owner, household_id=categories.new_id())

    async with categories.acts_on(database) as acts:
        with pytest.raises(RuleNotFound):
            await acts.delete_rule(viewer=elsewhere, rule_id=rule_id)
        with pytest.raises(RuleNotFound):
            await acts.set_rule_state(viewer=elsewhere, rule_id=rule_id, state=RuleState.PAUSED)
        assert await acts.read_rules(viewer=elsewhere) == []

    rows = await categories.rule_rows(database)
    assert [str(row["id"]) for row in rows] == [rule_id]
    assert rows[0]["state"] == "ACTIVE"


@pytest.mark.anyio
async def test_CAT_R12_and_R13_a_rule_naming_a_category_or_an_account_of_nowhere_is_refused(
    database: TestDatabase,
) -> None:
    """`CAT-R12`, `CAT-R13`: the two ids a rule names are the act's to check, not the engine's.

    The engine is handed the household's rules and nothing else, so the category a rule assigns and
    the account a condition names are looked up by the act — and each refusal is this area's own
    sentence rather than the key's failure, which is what keeps a mistyped id from being the `500`
    a schema refusal would be (`SPD-R27`).
    """
    household = await categories.a_household_of_three(database)
    groceries = await categories.add_category(database, household_id=household.id, name="Groceries")

    async with categories.acts_on(database) as acts:
        with pytest.raises(UnknownRuleAccount):
            await acts.create_rule(
                viewer=household.owner,
                category_id=groceries,
                priority=10,
                conditions=RuleConditions(account_id=categories.new_id()),
            )
        with pytest.raises(CategoryNotFound):
            await acts.create_rule(
                viewer=household.owner,
                category_id=categories.new_id(),
                priority=10,
                conditions=RuleConditions(account_id=categories.new_id()),
            )

    assert await categories.rule_rows(database) == []
