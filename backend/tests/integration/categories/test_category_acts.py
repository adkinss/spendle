"""What the acts on a category do, over the real schema and the real trail: slice 4.2 of `PLAN.md`.

`CAT-S02` to `CAT-S09` are held here as far as the server holds them: a create, a rename, a recolour
and a delete with its target, driven through the area's own acts rather than through a route,
because the routes that carry them arrive with the screens (slice 4.7) and what these scenarios are
about is what the acts write. Every layer behind them is real — the store, the rules and the
identity area's trail — and the rows a test starts from are written through the areas' own metadata.

Three of these tests hold something the spec asks for in a way that is easy to lose: `CAT-S05`
counts the trail rather than trusting that it was written, `CAT-S07` moves three kinds of row in one
commit and checks each of them where it landed, and `CAT-S09` reads the same set as three different
members and compares the answers, which is `CAT-R11` only if they are identical.

`CAT-R09`'s fourth refusal is this slice's rather than the spec's: a target of *uncategorized* is
refused while a split part or a rule names the category, because `ACC-R31`'s part and `CAT-R12`'s
rule each have to name a category — neither can be moved to nowhere. Slice 4.2's progress note
records it as the decision it is.
"""

from __future__ import annotations

import asyncio
import inspect
from datetime import UTC, date, datetime

import pytest
import sqlalchemy as sa

from spendle.bills.adapters import tables as bill_tables
from spendle.categories.domain.categories import Category, CategoryColor, CategoryKind
from spendle.categories.domain.errors import (
    CategoryLimitReached,
    CategoryNotFound,
    DuplicateCategoryName,
    NoDeleteTargetGiven,
    TargetIsTheDeletedCategory,
    TargetOfAnotherKind,
    UncategorizedTargetNotAllowed,
)
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Viewer
from tests.support import accounts as accounts_api
from tests.support import bills as bills_api
from tests.support import categories as categories_api
from tests.support import identity
from tests.support import tags as tags_api
from tests.support.database import TestDatabase


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


async def made(
    acts: categories_api.Acts,
    household: categories_api.Household,
    *,
    name: str = "Groceries",
    kind: CategoryKind = CategoryKind.EXPENSE,
    color: CategoryColor = CategoryColor.CHART_3,
    by: Viewer | None = None,
) -> Category:
    """A category, made the way the application makes one (`CAT-R06`'s act)."""
    return await acts.create(
        viewer=household.member if by is None else by, name=name, kind=kind, color=color
    )


async def add_bill_naming(
    database: TestDatabase,
    *,
    household_id: str,
    member_id: str,
    account_id: str,
    category_id: str,
    description: str,
) -> str:
    """A bill that names a category, written through the bills area's own metadata (`BIL-R10`).

    A bill is the fourth kind of row that names a category (`CAT-R08`), and the acts here are judged
    against real rows of other areas — a transaction and a split part through
    `tests.support.accounts` — so a bill is written the same way, by the table that owns it, rather
    than through a route this file would have to stand up.
    """
    bill_id = bills_api.new_id()
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(bill_tables.bills).values(
                id=bill_id,
                household_id=household_id,
                description=description,
                kind="BILL",
                expected_amount_minor=-1599,
                cadence="MONTHLY",
                next_due_date=date(2027, 1, 5),
                account_id=account_id,
                category_id=category_id,
                match_text=description,
                amount_tolerance_percent=10,
                state="CONFIRMED",
                candidate_id=None,
                created_at=datetime(2026, 12, 1, tzinfo=UTC),
                created_by_member_id=member_id,
            )
        )
    return bill_id


@pytest.mark.anyio
async def test_CAT_S02_a_name_the_household_already_holds_is_refused_and_the_count_unchanged(
    database: TestDatabase,
) -> None:
    """`CAT-S02`, `CAT-R02`: `"groceries"` is `"Groceries"`, and nothing is stored for it."""
    household = await categories_api.a_household_of_three(database)
    async with categories_api.acts_on(database) as acts:
        await made(acts, household, name="Groceries")
        with pytest.raises(DuplicateCategoryName) as refused:
            await made(acts, household, name="groceries")

    assert refused.value.code == "duplicate_category_name"
    # The refusal marks the name field rather than the act, which is what phase 2 settled for a
    # value a member is typing (`IDN-S05`, mock decision 11).
    assert refused.value.field == "name"
    assert await categories_api.count_of(database, "categories") == 1


@pytest.mark.anyio
async def test_CAT_S03_a_viewer_creates_nothing_and_a_member_creates_the_category(
    database: TestDatabase,
) -> None:
    """`CAT-S03`, `CAT-R06`: the Member's row is stored and the Viewer's is not made at all."""
    household = await categories_api.a_household_of_three(database)
    async with categories_api.acts_on(database) as acts:
        with pytest.raises(Forbidden) as refused:
            await made(acts, household, name="Groceries", by=household.viewer)
        # The role is refused before the household is read, so what the Viewer sent is never looked
        # at: `CAT-S03`'s "with no row stored" is about the refusal rather than about a rollback.
        grown = await made(acts, household, name="Groceries")

    assert refused.value.code == "forbidden"
    assert refused.value.role is household.viewer.role
    stored = await categories_api.category_rows(database)
    assert [str(row["id"]) for row in stored] == [grown.id]
    assert await categories_api.count_of(database, "categories") == 1


@pytest.mark.anyio
async def test_CAT_S04_the_hundred_and_first_category_is_refused_naming_the_limit(
    database: TestDatabase,
) -> None:
    """`CAT-S04`, `CAT-R04`: a hundred are stored, the next is refused, and the count stands."""
    household = await categories_api.a_household_of_three(database)
    async with categories_api.acts_on(database) as acts:
        for number in range(100):
            await made(acts, household, name=f"Category {number}")
        assert await categories_api.count_of(database, "categories") == 100

        with pytest.raises(CategoryLimitReached) as refused:
            await made(acts, household, name="The hundred and first")

    assert refused.value.code == "category_limit_reached"
    assert refused.value.limit == 100
    assert "100" in refused.value.message
    assert await categories_api.count_of(database, "categories") == 100


@pytest.mark.anyio
async def test_CAT_S05_a_rename_and_a_recolour_are_two_records_with_the_member_named(
    database: TestDatabase,
) -> None:
    """`CAT-S05`, `CAT-R06`, `CAT-R10`: both change, and the trail holds one record of each act.

    The trail is read rather than assumed: three acts were made — the create, the rename and the
    recolour — and each is one record carrying the member who made it (`IDN-R51`).
    """
    household = await categories_api.a_household_of_three(database)
    async with categories_api.acts_on(database) as acts:
        groceries = await made(acts, household, name="Groceries")
        renamed = await acts.rename(viewer=household.member, category_id=groceries.id, name="Food")
        recolored = await acts.recolor(
            viewer=household.owner, category_id=groceries.id, color=CategoryColor.CHART_5
        )

    assert (renamed.name, renamed.color) == ("Food", CategoryColor.CHART_3)
    assert (recolored.name, recolored.color) == ("Food", CategoryColor.CHART_5)
    held = await categories_api.category_row(database, groceries.id)
    assert held is not None
    assert (held["name"], held["name_key"], held["color"], held["kind"]) == (
        "Food",
        "food",
        "chart-5",
        "EXPENSE",
    )

    trail = await identity.audit_rows(database)
    assert {str(row["kind"]) for row in trail} == {
        "category_created",
        "category_renamed",
        "category_recolored",
    }
    by_kind = {str(row["kind"]): row for row in trail}
    assert str(by_kind["category_renamed"]["acting_member_id"]) == household.member.member_id
    assert by_kind["category_renamed"]["details"]["from"] == "Groceries"
    assert by_kind["category_renamed"]["details"]["to"] == "Food"
    assert str(by_kind["category_recolored"]["acting_member_id"]) == household.owner.member_id
    assert by_kind["category_recolored"]["details"]["from"] == "chart-3"
    assert by_kind["category_recolored"]["details"]["to"] == "chart-5"


@pytest.mark.anyio
async def test_CAT_S06_a_target_of_the_other_kind_is_refused_naming_both_kinds(
    database: TestDatabase,
) -> None:
    """`CAT-S06`, `CAT-R07`, `CAT-R09`: an income target takes no expense rows, and nothing moves.

    The category holds a transaction when the delete is attempted, so "nothing moves" is a fact
    about the rows rather than about the count of categories alone.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await accounts_api.add_account(
        database, household_id=household.id, owner_member_id=household.owner.member_id
    )
    async with categories_api.acts_on(database) as acts:
        groceries = await made(acts, household, name="Groceries")
        salary = await made(
            acts, household, name="Salary", kind=CategoryKind.INCOME, color=CategoryColor.CHART_1
        )
        transaction_id = await accounts_api.add_transaction(
            database, account_id=account_id, amount_minor=-2500, category_id=groceries.id
        )

        with pytest.raises(TargetOfAnotherKind) as refused:
            await acts.delete(viewer=household.member, category_id=groceries.id, target=salary.id)

    assert refused.value.code == "target_of_another_kind"
    assert refused.value.category_kind is CategoryKind.EXPENSE
    assert refused.value.target_kind is CategoryKind.INCOME
    assert "Kinds must match" in refused.value.message
    assert "EXPENSE" not in refused.value.message
    assert "INCOME" not in refused.value.message
    assert await categories_api.count_of(database, "categories") == 2
    held = await accounts_api.transaction_row(database, transaction_id)
    assert held is not None
    assert str(held["category_id"]) == groceries.id


@pytest.mark.anyio
async def test_CAT_S07_a_delete_moves_the_transactions_the_parts_and_the_rules_in_one_commit(
    database: TestDatabase,
) -> None:
    """`CAT-S07`, `CAT-R08`: everything that named Dining names Groceries, and the trail has it.

    Twelve transactions, two split parts and one rule: each is checked where it landed, and the rule
    is read back from this area's own table rather than from the act's answer.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await accounts_api.add_account(
        database, household_id=household.id, owner_member_id=household.owner.member_id
    )
    async with categories_api.acts_on(database) as acts:
        groceries = await made(acts, household, name="Groceries")
        dining = await made(acts, household, name="Dining", color=CategoryColor.CHART_4)
        for number in range(12):
            await accounts_api.add_transaction(
                database,
                account_id=account_id,
                amount_minor=-1000 - number,
                description=f"Meal {number}",
                category_id=dining.id,
            )
        split_id = await accounts_api.add_split_transaction(
            database,
            household_id=household.id,
            account_id=account_id,
            amount_minor=-3000,
            parts=[(dining.id, -2000), (dining.id, -1000)],
        )
        await categories_api.add_rule(
            database, household_id=household.id, category_id=dining.id, priority=10
        )

        deleted = await acts.delete(
            viewer=household.owner, category_id=dining.id, target=groceries.id
        )

    assert deleted.moved.transactions == 12
    assert deleted.moved.split_parts == 2
    assert deleted.moved.rules == 1
    assert deleted.target is not None
    assert deleted.target.id == groceries.id
    assert await categories_api.category_row(database, dining.id) is None

    stored = await accounts_api.transaction_rows(database, account_id=account_id)
    named = [str(row["category_id"]) for row in stored if row["category_id"] is not None]
    assert named == [groceries.id] * 12, f"{len(named)} rows name the target"
    parts = await accounts_api.split_rows(database, transaction_id=split_id)
    assert [str(row["category_id"]) for row in parts] == [groceries.id, groceries.id]
    rules = await categories_api.rule_rows(database)
    assert [str(row["category_id"]) for row in rules] == [groceries.id]

    trail = [
        row for row in await identity.audit_rows(database) if row["kind"] == "category_deleted"
    ]
    assert len(trail) == 1
    details = trail[0]["details"]
    assert str(trail[0]["acting_member_id"]) == household.owner.member_id
    assert details["name"] == "Dining"
    assert str(details["target_category_id"]) == groceries.id
    assert details["target_name"] == "Groceries"
    assert (details["transactions"], details["split_parts"], details["rules"]) == (12, 2, 1)


@pytest.mark.anyio
async def test_CAT_S08_uncategorized_is_a_target_and_saying_nothing_is_refused(
    database: TestDatabase,
) -> None:
    """`CAT-S08`, `CAT-R08`, `CAT-R09`: the rows carry no category, and nothing is not a target."""
    household = await categories_api.a_household_of_three(database)
    account_id = await accounts_api.add_account(
        database, household_id=household.id, owner_member_id=household.owner.member_id
    )
    async with categories_api.acts_on(database) as acts:
        dining = await made(acts, household, name="Dining")
        transaction_id = await accounts_api.add_transaction(
            database, account_id=account_id, amount_minor=-2500, category_id=dining.id
        )

        with pytest.raises(NoDeleteTargetGiven) as refused:
            await acts.delete(viewer=household.member, category_id=dining.id, target=None)
        with pytest.raises(NoDeleteTargetGiven):
            await acts.delete(viewer=household.member, category_id=dining.id, target="  ")
        # A delete that was refused rather than guessed leaves the row exactly where it was.
        assert await categories_api.category_row(database, dining.id) is not None

        deleted = await acts.delete(
            viewer=household.member, category_id=dining.id, target="uncategorized"
        )

    assert refused.value.code == "no_delete_target_given"
    assert refused.value.field is None
    assert deleted.target is None
    assert deleted.moved.transactions == 1
    assert await categories_api.category_row(database, dining.id) is None
    held = await accounts_api.transaction_row(database, transaction_id)
    assert held is not None
    assert held["category_id"] is None


@pytest.mark.anyio
async def test_CAT_R09_uncategorized_is_refused_while_a_part_or_a_rule_names_the_category(
    database: TestDatabase,
) -> None:
    """`CAT-R09` with `ACC-R31`, `CAT-R12`: two rows that must name a category cannot move nowhere.

    This is the slice's own refusal rather than the spec's, and it is forced by two rules the spec
    does state: a split part carries a category (`ACC-R31`, `ACC-R33`) and a rule carries one
    (`CAT-R12`). The act is refused with both counts named, so a screen can say what is in the way,
    and the category is still there afterwards.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await accounts_api.add_account(
        database, household_id=household.id, owner_member_id=household.owner.member_id
    )
    async with categories_api.acts_on(database) as acts:
        dining = await made(acts, household, name="Dining")
        await categories_api.add_rule(
            database, household_id=household.id, category_id=dining.id, priority=10
        )
        await accounts_api.add_split_transaction(
            database,
            household_id=household.id,
            account_id=account_id,
            amount_minor=-3000,
            parts=[(dining.id, -2000), (dining.id, -1000)],
        )

        with pytest.raises(UncategorizedTargetNotAllowed) as refused:
            await acts.delete(
                viewer=household.member, category_id=dining.id, target="uncategorized"
            )

    assert refused.value.code == "uncategorized_target_not_allowed"
    assert (refused.value.split_parts, refused.value.rules) == (2, 1)
    assert await categories_api.category_row(database, dining.id) is not None
    assert await categories_api.count_of(database, "categories") == 1


@pytest.mark.anyio
async def test_CAT_R08_the_target_is_another_category_and_never_the_one_being_deleted(
    database: TestDatabase,
) -> None:
    """`CAT-R08`: a target that names nobody is refused, and so is the category itself.

    The second is the slice's own reading: a delete whose target is the row being deleted is a
    mistake no rule can repair, and refusing it in the domain is what keeps it from reaching the
    database as a key violation, which would be a 500 rather than a sentence (`SPD-R27`).
    """
    household = await categories_api.a_household_of_three(database)
    async with categories_api.acts_on(database) as acts:
        groceries = await made(acts, household, name="Groceries")

        with pytest.raises(CategoryNotFound) as missing:
            await acts.delete(
                viewer=household.member, category_id=groceries.id, target=categories_api.new_id()
            )
        with pytest.raises(TargetIsTheDeletedCategory) as itself:
            await acts.delete(
                viewer=household.member, category_id=groceries.id, target=groceries.id
            )
        with pytest.raises(CategoryNotFound):
            await acts.rename(
                viewer=household.member, category_id=categories_api.new_id(), name="Food"
            )

    assert missing.value.code == "category_not_found"
    assert itself.value.code == "target_is_the_deleted_category"
    assert await categories_api.category_row(database, groceries.id) is not None
    assert await categories_api.count_of(database, "categories") == 1


@pytest.mark.anyio
async def test_CAT_S09_the_owner_the_member_and_the_viewer_read_the_same_set(
    database: TestDatabase,
) -> None:
    """`CAT-S09`, `CAT-R11`: one set of names and colours, and a read that names no member.

    The read takes a viewer and nothing else: there is no member to filter by, which is `CAT-R11`
    written as a signature rather than as a promise, and the three answers are compared with each
    other rather than each checked against a list this file would keep in step by hand.
    """
    household = await categories_api.a_household_of_three(database)
    async with categories_api.acts_on(database) as acts:
        await made(acts, household, name="Groceries")
        await made(
            acts, household, name="Salary", kind=CategoryKind.INCOME, color=CategoryColor.CHART_1
        )
        reads = [
            await acts.read(viewer=who)
            for who in (household.owner, household.member, household.viewer)
        ]

    assert reads[0] == reads[1] == reads[2]
    assert [(one.name, one.color) for one in reads[0]] == [
        ("Groceries", CategoryColor.CHART_3),
        ("Salary", CategoryColor.CHART_1),
    ]
    assert set(inspect.signature(acts.read.__call__).parameters) == {"viewer"}


@pytest.mark.anyio
async def test_CAT_S37_a_deleted_category_moves_the_bills_that_name_it(
    database: TestDatabase,
) -> None:
    """`CAT-S37`, `CAT-R08`, `CAT-R10`: a bill is the fourth kind of row a delete moves.

    Two bills name two different categories, so the first delete is also asked what it left alone:
    only the bill that names the deleted category moves, and the other is untouched. The second
    delete's target is *uncategorized*, which a bill may take because its category is optional
    (`BIL-R10`) — unlike a split part's or a rule's, which is why `CAT-R09`'s refusal does not fire
    here. Both bills stay, because `BIL-R28` says nothing but a member's own act takes a bill away,
    and the trail carries each delete's count, which is the only place a delete's numbers survive
    (`SPD-R28`).
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await accounts_api.add_account(
        database, household_id=household.id, owner_member_id=household.owner.member_id
    )
    async with categories_api.acts_on(database) as acts:
        groceries = await made(acts, household, name="Groceries")
        dining = await made(acts, household, name="Dining", color=CategoryColor.CHART_4)
        shopping = await made(acts, household, name="Shopping", color=CategoryColor.CHART_2)
        dining_bill = await add_bill_naming(
            database,
            household_id=household.id,
            member_id=household.owner.member_id,
            account_id=account_id,
            category_id=dining.id,
            description="DINING OUT",
        )
        shopping_bill = await add_bill_naming(
            database,
            household_id=household.id,
            member_id=household.owner.member_id,
            account_id=account_id,
            category_id=shopping.id,
            description="SHOPPING TRIP",
        )

        moved = await acts.delete(
            viewer=household.owner, category_id=dining.id, target=groceries.id
        )
        emptied = await acts.delete(
            viewer=household.owner, category_id=shopping.id, target="uncategorized"
        )

    assert moved.moved.bills == 1
    assert emptied.moved.bills == 1

    first = await bills_api.bill_row(database, dining_bill)
    second = await bills_api.bill_row(database, shopping_bill)
    assert first is not None, "the bill stays: `BIL-R28`"
    assert second is not None, "the bill stays: `BIL-R28`"
    assert str(first["category_id"]) == groceries.id
    assert second["category_id"] is None
    assert await categories_api.category_row(database, dining.id) is None
    assert await categories_api.category_row(database, shopping.id) is None

    trail = [
        row for row in await identity.audit_rows(database) if row["kind"] == "category_deleted"
    ]
    assert [row["details"]["bills"] for row in trail] == [1, 1]


@pytest.mark.anyio
async def test_CAT_S38_a_deleted_category_moves_the_tags_tied_to_it(database: TestDatabase) -> None:
    """`CAT-S38`, `CAT-R08` with `TAG-R18`: a tag tied to the category is the fifth kind of row.

    The scenario is `TAG-S21`'s, said of this area's own read: the delete's answer names the target
    and the three transactions it moved, the set afterwards holds no "Dining", and each row keeps
    the tag it carried. The second half deletes the same way with uncategorized as the target, which
    a tag may take — `TAG-R18` makes it global rather than refusing the act, and `CAT-R09`'s refusal
    is about the two kinds of row that have to name a category.
    """
    household = await categories_api.a_household_of_three(database)
    account_id = await accounts_api.add_account(
        database, household_id=household.id, owner_member_id=household.owner.member_id
    )
    async with categories_api.acts_on(database) as acts:
        groceries = await made(acts, household, name="Groceries")
        dining = await made(acts, household, name="Dining", color=CategoryColor.CHART_4)
        takeout = await tags_api.add_tag(
            database, household_id=household.id, name="Takeout", category_id=dining.id
        )
        delivery = await tags_api.add_tag(
            database, household_id=household.id, name="Delivery", category_id=dining.id
        )
        rows = [
            await accounts_api.add_transaction(
                database, account_id=account_id, amount_minor=-1599 - index, category_id=dining.id
            )
            for index in range(3)
        ]
        await tags_api.carry(database, transaction_id=rows[0], tag_id=takeout)
        await tags_api.carry(database, transaction_id=rows[1], tag_id=takeout)
        await tags_api.carry(database, transaction_id=rows[2], tag_id=delivery)

        moved = await acts.delete(
            viewer=household.member, category_id=dining.id, target=groceries.id
        )

        assert moved.category.id == dining.id
        assert moved.target is not None
        assert moved.target.id == groceries.id
        assert moved.moved.transactions == 3
        assert [one.name for one in await acts.read(viewer=household.viewer)] == ["Groceries"]
        for tag_id, name in ((takeout, "Takeout"), (delivery, "Delivery")):
            held = await tags_api.tag_row(database, tag_id)
            assert held is not None
            assert held["name"] == name
            assert str(held["category_id"]) == groceries.id
        assert await tags_api.tags_carried_by(database, rows[0]) == ["Takeout"]
        assert await tags_api.tags_carried_by(database, rows[1]) == ["Takeout"]
        assert await tags_api.tags_carried_by(database, rows[2]) == ["Delivery"]

        # `CAT-R08`, `TAG-R18`: uncategorized is a target a tag may take — it is made global.
        dining_again = await made(acts, household, name="Dining", color=CategoryColor.CHART_4)
        horse = await tags_api.add_tag(
            database, household_id=household.id, name="Horse", category_id=dining_again.id
        )
        again = [
            await accounts_api.add_transaction(
                database,
                account_id=account_id,
                amount_minor=-2599 - index,
                category_id=dining_again.id,
            )
            for index in range(3)
        ]
        for one in again:
            await tags_api.carry(database, transaction_id=one, tag_id=horse)

        emptied = await acts.delete(
            viewer=household.member, category_id=dining_again.id, target="uncategorized"
        )

        assert emptied.target is None
        assert emptied.moved.transactions == 3
        held = await tags_api.tag_row(database, horse)
        assert held is not None
        assert held["category_id"] is None
        for one in again:
            assert await tags_api.tags_carried_by(database, one) == ["Horse"]

    assert await categories_api.category_row(database, dining.id) is None
    assert await categories_api.category_row(database, dining_again.id) is None
