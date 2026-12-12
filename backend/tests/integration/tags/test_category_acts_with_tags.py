"""What the other acts do with a tag, over the real schema: `TAG-R18` to `TAG-R20`.

The three acts here are not the tags area's own: a category's delete is `004`'s, and an application
of a rule and its undo are `CAT-R20` and `CAT-R21`. Each of them meets a tag, and each meets it the
same way — what a tag is tied to is `013`'s rule, and it is applied by that area's own adapter
behind the port `spendle.categories.application.ports.TiedTags`, over the caller's own connection,
so a move and the delete that needed it commit together (`SPD-R26`). What these tests drive is the
categories area's acts; the store, the rules and the trail are real, and what they read back is the
tags area's own tables and the trail.

Three readings are this file's, and each is in slice 16.6's note:

- **A tied tag does not stop a delete to uncategorized.** `CAT-R08` refuses that target while a
  split part or a rule names the category, because each of those has to name one; a tag does not,
  because `TAG-R18` makes it global instead — which is the only choice that keeps every row's tags
  in scope. The second half of `TAG-S21` is that act landing.
- **The third reason to skip is checked after the two `CAT-R22` already had.** A row that is two
  things at once is reported as the earlier one, and in practice the two cannot overlap: a split row
  carries no category, so `TAG-R16` has already taken its category tags off.
- **A removal the undo makes is recorded in the undo's own record**, rather than as a second act:
  `TAG-R20` makes the removal part of the undo and `CAT-R21` makes the undo one act. `TAG-R15`'s
  removal gets a record of its own kind because the edit it happens in records nothing at all.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from spendle.categories.domain.applications import SkipReason
from spendle.shared.domain.categorisation import CategorySource
from spendle.shared.domain.viewer import Viewer
from tests.support import accounts as accounts_support
from tests.support import categories as categories_support
from tests.support import identity
from tests.support import tags as tag_support
from tests.support.database import TestDatabase

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
GROCERIES = "Groceries"
DINING = "Dining"
CHECKING = "Everyday Checking"
WHOLE_FOODS = "WHOLE FOODS MKT 104"
#: `TAG-S22`'s own figures: forty rows the rule matches, five of them tagged elsewhere.
FORTY = 40
FIVE = 5


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


async def a_household(database: TestDatabase) -> categories_support.Household:
    """A household with an Owner, a Member and a Viewer in it (`IDN-R12`, `CAT-R06`)."""
    return await categories_support.a_household_of_three(database)


async def an_account(database: TestDatabase, household: categories_support.Household) -> str:
    """One shared account of the household, written through the accounts area's own support."""
    return await accounts_support.add_account(
        database,
        household_id=household.id,
        owner_member_id=household.member.member_id,
        name=CHECKING,
    )


async def a_category(
    database: TestDatabase, household: categories_support.Household, *, name: str
) -> str:
    """One category of the household, written straight to the schema (`CAT-R01`)."""
    return await categories_support.add_category(database, household_id=household.id, name=name)


async def a_tag(
    database: TestDatabase,
    household: categories_support.Household,
    *,
    name: str,
    category_id: str | None = None,
) -> str:
    """One tag of the household, tied to a category or global (`TAG-R04`)."""
    return await tag_support.add_tag(
        database, household_id=household.id, name=name, category_id=category_id
    )


async def a_rule_matching_whole_foods(
    database: TestDatabase, household: categories_support.Household, *, category_id: str
) -> str:
    """A rule giving `category_id` to a description that starts with WHOLE FOODS (`CAT-S10`'s)."""
    return await categories_support.add_rule(
        database,
        household_id=household.id,
        category_id=category_id,
        priority=10,
        description_test="STARTS_WITH",
        description_value="WHOLE FOODS",
    )


async def some_rows(
    database: TestDatabase,
    *,
    account_id: str,
    count: int,
    description: str = "A hand-written row",
    category_id: str | None = None,
    category_source: CategorySource | None = CategorySource.MEMBER,
    first_day: int = 1,
) -> list[str]:
    """`count` transactions of one account, written straight to the schema (`ACC-R18`).

    `category_source` defaults to a member's own act, which is the state `ACC-R22` leaves, and is
    written explicitly where a test is about a category a rule gave (`CAT-R36`, `CAT-R17`).
    """
    made: list[str] = []
    for index in range(count):
        made.append(
            await accounts_support.add_transaction(
                database,
                account_id=account_id,
                amount_minor=-4215 - index,
                description=f"{description} {index}",
                posted_date=datetime(2026, 11, first_day, tzinfo=UTC).date(),
                category_id=category_id,
                category_source=category_source,
            )
        )
    return made


async def rows_that_match(
    database: TestDatabase,
    *,
    account_id: str,
    count: int,
    category_id: str | None = None,
    category_source: CategorySource | None = None,
    first_day: int = 1,
) -> list[str]:
    """`count` transactions of one account that the rule matches (`CAT-R20`'s candidates).

    A row a rule had already given a category to is written with `category_source=RULE`, which is
    the state `CAT-R16` and `CAT-R20` leave and the one `CAT-R17` does not protect: a member's own
    category is written with `MEMBER` where a test wants that instead.
    """
    return await some_rows(
        database,
        account_id=account_id,
        count=count,
        description=WHOLE_FOODS,
        category_id=category_id,
        category_source=category_source,
        first_day=first_day,
    )


def the_viewer(household: categories_support.Household) -> Viewer:
    """The Member of this household, as a request carries them (`IDN-R12`)."""
    return household.member


async def the_categories_of(database: TestDatabase, rows: list[str]) -> dict[str, str | None]:
    """Every one of these rows, by id, as the category it carries (`ACC-R18`)."""
    held: dict[str, str | None] = {}
    for one in rows:
        row = await accounts_support.transaction_row(database, one)
        assert row is not None, f"there is no transaction {one}"
        held[one] = None if row["category_id"] is None else str(row["category_id"])
    return held


@pytest.mark.anyio
async def test_TAG_S21_deleting_a_category_moves_the_tags_it_ties_and_no_row_loses_one(
    database: TestDatabase,
) -> None:
    """`TAG-S21`, `TAG-R18` with `CAT-R08`: the tags follow the target, and no row loses one.

    The first half deletes "Dining" with "Groceries" as its target: the two tags tied to it are tied
    to Groceries afterwards, and the three rows keep the tag each of them carried. The second half
    does the same with uncategorized as the target, which is the half that could have gone wrong — a
    tag left tied to a category that is gone would be out of scope for every row, so `TAG-R18` makes
    it global instead, and the rows still keep it.
    """
    household = await a_household(database)
    account_id = await an_account(database, household)

    async with categories_support.acts_on(database) as acts:
        dining = await a_category(database, household, name=DINING)
        groceries = await a_category(database, household, name=GROCERIES)
        takeout = await a_tag(database, household, name="Takeout", category_id=dining)
        delivery = await a_tag(database, household, name="Delivery", category_id=dining)
        rows = await some_rows(database, account_id=account_id, count=3, category_id=dining)
        await tag_support.carry(database, transaction_id=rows[0], tag_id=takeout)
        await tag_support.carry(database, transaction_id=rows[1], tag_id=takeout)
        await tag_support.carry(database, transaction_id=rows[2], tag_id=delivery)

        moved = await acts.delete(viewer=household.member, category_id=dining, target=groceries)

        assert moved.category.id == dining
        assert moved.target is not None
        assert moved.target.id == groceries
        assert moved.moved.transactions == 3
        for tag_id, name in ((takeout, "Takeout"), (delivery, "Delivery")):
            held = await tag_support.tag_row(database, tag_id)
            assert held is not None
            assert held["name"] == name
            assert held["category_id"] == groceries
        assert await tag_support.tags_carried_by(database, rows[0]) == ["Takeout"]
        assert await tag_support.tags_carried_by(database, rows[1]) == ["Takeout"]
        assert await tag_support.tags_carried_by(database, rows[2]) == ["Delivery"]
        assert set((await the_categories_of(database, rows)).values()) == {groceries}

    async with categories_support.acts_on(database) as acts:
        dining_again = await a_category(database, household, name=DINING)
        horse = await a_tag(database, household, name="Horse", category_id=dining_again)
        streaming = await a_tag(database, household, name="Streaming", category_id=dining_again)
        again = await some_rows(database, account_id=account_id, count=3, category_id=dining_again)
        await tag_support.carry(database, transaction_id=again[0], tag_id=horse)
        await tag_support.carry(database, transaction_id=again[1], tag_id=streaming)
        await tag_support.carry(database, transaction_id=again[2], tag_id=horse)

        # `CAT-R08`: a tag does not stop this target the way a split part and a rule do — it is made
        # global instead, so the act lands.
        moved = await acts.delete(
            viewer=household.member, category_id=dining_again, target="uncategorized"
        )

        assert moved.target is None
        assert moved.moved.transactions == 3
        for tag_id in (horse, streaming):
            held = await tag_support.tag_row(database, tag_id)
            assert held is not None
            assert held["category_id"] is None
        assert await tag_support.tags_carried_by(database, again[0]) == ["Horse"]
        assert await tag_support.tags_carried_by(database, again[1]) == ["Streaming"]
        assert await tag_support.tags_carried_by(database, again[2]) == ["Horse"]
        assert set((await the_categories_of(database, again)).values()) == {None}


@pytest.mark.anyio
async def test_TAG_S22_the_five_carrying_a_tag_of_another_category_are_skipped_and_reported(
    database: TestDatabase,
) -> None:
    """`TAG-S22`, `TAG-R19` with `CAT-R22`: thirty-five change, five are skipped for their tag.

    The five carry a tag tied to "Dining" while the rule's own category is "Groceries" — the third
    reason to skip — and a rule had given them "Dining" before, so `CAT-R17` does not protect them
    and the tag is the only thing in the way. Skipping rather than removing is the point: an
    application is the one act of this area offered as an undo (`CAT-R21`), and the tag is a
    member's own word.
    """
    household = await a_household(database)
    sam = the_viewer(household)
    account_id = await an_account(database, household)
    groceries = await a_category(database, household, name=GROCERIES)
    dining = await a_category(database, household, name=DINING)
    takeout = await a_tag(database, household, name="Takeout", category_id=dining)
    rule_id = await a_rule_matching_whole_foods(database, household, category_id=groceries)
    eligible = await rows_that_match(database, account_id=account_id, count=FORTY - FIVE)
    theirs = await rows_that_match(
        database,
        account_id=account_id,
        count=FIVE,
        category_id=dining,
        category_source=CategorySource.RULE,
        first_day=2,
    )
    for one in theirs:
        await tag_support.carry(database, transaction_id=one, tag_id=takeout)

    async with categories_support.acts_on(database) as acts:
        reported = await acts.apply_rule(viewer=sam, rule_id=rule_id)

        assert reported.changed == FORTY - FIVE
        assert reported.skipped_a_tag_of_another_category == FIVE
        assert reported.skipped_a_member_set == 0
        assert reported.skipped_a_split == 0
        assert [one.reason for one in reported.skipped] == [
            SkipReason.IT_CARRIES_A_TAG_OF_ANOTHER_CATEGORY
        ] * FIVE
        assert {one.category_id for one in reported.skipped} == {dining}

        applied = await acts.apply_rule(viewer=sam, rule_id=rule_id, confirm=True)

    assert applied.changed == FORTY - FIVE
    assert set((await the_categories_of(database, eligible)).values()) == {groceries}
    assert set((await the_categories_of(database, theirs)).values()) == {dining}
    # None of the five lost a tag: the tag is why they were left alone.
    for one in theirs:
        assert await tag_support.tags_carried_by(database, one) == ["Takeout"]

    recorded = await identity.audit_rows(database, kind="rule_applied")
    assert len(recorded) == 1
    assert recorded[0]["details"]["changed"] == FORTY - FIVE
    assert recorded[0]["details"]["skipped_a_tag_of_another_category"] == FIVE


@pytest.mark.anyio
async def test_TAG_S23_the_undo_takes_off_the_tag_the_restored_category_does_not_tie(
    database: TestDatabase,
) -> None:
    """`TAG-S23`, `TAG-R20` with `CAT-R21`: the row is "Dining" again and loses the "Fresh" tag.

    The row carried the global tag "Horse" before the application, and the "Fresh" tag — tied to
    "Groceries" — was put on it after the application, while "Groceries" was its category, which is
    when `TAG-R11` allows it. The undo restores "Dining", which does not tie "Fresh", so that one
    goes and the global one stays: `TAG-R20` removes what the restored category does not tie, and
    nothing else. The removal is recorded with the undo.
    """
    household = await a_household(database)
    sam = the_viewer(household)
    account_id = await an_account(database, household)
    groceries = await a_category(database, household, name=GROCERIES)
    dining = await a_category(database, household, name=DINING)
    horse = await a_tag(database, household, name="Horse")
    fresh = await a_tag(database, household, name="Fresh", category_id=groceries)
    rule_id = await a_rule_matching_whole_foods(database, household, category_id=groceries)
    row = (
        await rows_that_match(
            database,
            account_id=account_id,
            count=1,
            category_id=dining,
            category_source=CategorySource.RULE,
        )
    )[0]
    await tag_support.carry(database, transaction_id=row, tag_id=horse, added_at=NOW)

    async with categories_support.acts_on(database) as acts:
        applied = await acts.apply_rule(viewer=sam, rule_id=rule_id, confirm=True)
        assert applied.changed == 1
        assert applied.application_id is not None
        assert (await the_categories_of(database, [row]))[row] == groceries

        await tag_support.carry(
            database, transaction_id=row, tag_id=fresh, added_at=NOW + timedelta(seconds=1)
        )
        assert await tag_support.tags_carried_by(database, row) == ["Horse", "Fresh"]

        undone = await acts.undo_application(viewer=sam, application_id=applied.application_id)

    assert len(undone) == 1
    assert (await the_categories_of(database, [row]))[row] == dining
    assert await tag_support.tags_carried_by(database, row) == ["Horse"]

    recorded = await identity.audit_rows(database, kind="rule_application_undone")
    assert len(recorded) == 1
    assert recorded[0]["details"]["application_id"] == applied.application_id
    assert recorded[0]["details"]["tags_removed"] == [
        {"transaction_id": row, "tag_id": fresh, "name": "Fresh"}
    ]
