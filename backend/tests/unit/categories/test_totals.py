"""The month's arithmetic: `CAT-R29` to `CAT-R35`, decided without a database.

Six facts of a month's totals are decisions rather than queries, and each is held here: a split is
counted by its parts and a whole is one transaction (`CAT-R29`); the two sides of the month are the
categories' own kinds, so a refund reduces spending rather than counting as income and the two are
never netted (`CAT-R31`); the answer names every category of the household with its kind and its
figure, a zero included, because an entry left out is a zero the reader supplies for itself
(`CAT-R32`, `SPD-R25`); the uncategorized money is carried beside the categories rather than
folded into one (`CAT-R33`); the part of the viewer's scope the figure could not be made of is
named with it (`CAT-R32`); and the records of a month are built in one module, which is what makes
the categories endpoint, the dashboard's panel and the forecast return the same figure rather
than three (`CAT-R34`, `SPD-R36`).

Two things are deliberately *not* decided here, because the area that owns them decides them. Which
rows count at all — a row whose delete is in force, a row marked "leave out of reports", either half
of a transfer — is `ACC-R23` and `ACC-R28`, read once in
`spendle.accounts.domain.reporting.counted_in_figures` before a row crosses the port; and the rows
themselves are read in SQL by the accounts area's own adapter.
`tests/integration/categories/test_monthly_totals.py` holds `CAT-S26` to `S30` over the real tables.
"""

from __future__ import annotations

import ast
from datetime import UTC, datetime
from pathlib import Path

from spendle.categories.domain.categories import Category, CategoryColor, CategoryKind
from spendle.categories.domain.totals import (
    CategoryTotal,
    MonthlyTotals,
    UncategorizedTotal,
    monthly_totals,
)
from spendle.shared.domain.categorisation import CountedPart, CountedTransaction
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth

HOUSEHOLD_ID = "household-1"
GROCERIES = "category-groceries"
DINING = "category-dining"
SHOPPING = "category-shopping"
SALARY = "category-salary"
NOVEMBER = YearMonth(2026, 11)
ZONE = "America/New_York"
NOW = datetime(2026, 12, 1, 9, 4, tzinfo=UTC)

#: The package the arithmetic lives in, and where in it a month's records are built (`CAT-R34`).
THE_SOURCE_TREE = Path(__file__).resolve().parents[3] / "src" / "spendle"
THE_ONE_PLACE = "categories/domain/totals.py"


def a_category(
    category_id: str, name: str, *, kind: CategoryKind = CategoryKind.EXPENSE
) -> Category:
    """One category of the household, as the store reads them out (`CAT-R01`, `CAT-R11`)."""
    return Category(
        id=category_id,
        household_id=HOUSEHOLD_ID,
        name=name,
        kind=kind,
        color=CategoryColor.CHART_3,
        created_at=NOW,
    )


def the_households_categories() -> list[Category]:
    """The four categories these tests read a month against, in the order the store gives them."""
    return [
        a_category(GROCERIES, "Groceries"),
        a_category(DINING, "Dining"),
        a_category(SHOPPING, "Shopping"),
        a_category(SALARY, "Salary", kind=CategoryKind.INCOME),
    ]


def a_row(
    *,
    category_id: str | None = None,
    amount_minor: int,
    parts: tuple[tuple[str, int], ...] = (),
) -> CountedTransaction:
    """One transaction as the arithmetic receives it: a category, an amount, and any parts."""
    return CountedTransaction(
        category_id=category_id,
        amount_minor=amount_minor,
        parts=tuple(CountedPart(category_id=one, amount_minor=amount) for one, amount in parts),
    )


def a_month(
    *rows: CountedTransaction,
    categories: list[Category] | None = None,
    without: tuple[str, ...] = (),
) -> MonthlyTotals:
    """The month's totals over these rows, with the household's set as it stands."""
    return monthly_totals(
        month=NOVEMBER,
        time_zone=ZONE,
        categories=the_households_categories() if categories is None else categories,
        rows=list(rows),
        accounts_without_rows=list(without),
    )


def the_figure(totals: MonthlyTotals, name: str) -> CategoryTotal:
    """One category's own entry, found by name, which is what a test asserts against."""
    for one in totals.categories:
        if one.name == name:
            return one
    raise AssertionError(f"the answer names no category {name!r}")


def test_CAT_R29_a_split_is_counted_by_its_parts_and_a_whole_is_one_transaction() -> None:
    """`CAT-R29`: -9500 and -1000, and the split counts once because it is one transaction."""
    totals = a_month(
        a_row(category_id=GROCERIES, amount_minor=-5000),
        a_row(category_id=GROCERIES, amount_minor=-2500),
        a_row(amount_minor=-3000, parts=((GROCERIES, -2000), (DINING, -1000))),
    )

    assert the_figure(totals, "Groceries").amount == Money.from_minor(-9500)
    assert the_figure(totals, "Dining").amount == Money.from_minor(-1000)
    # `SPD-R01`: the figure is minor units, and no cent is lost on the way there.
    assert the_figure(totals, "Groceries").amount.minor_units == -9500
    assert totals.counted == 3
    assert totals.spending == Money.from_minor(-10500)


def test_CAT_R31_a_refund_reduces_spending_and_the_two_sides_are_never_netted() -> None:
    """`CAT-R31`: a refund lowers what its category spent, and income is its own figure."""
    totals = a_month(
        a_row(category_id=SHOPPING, amount_minor=-4000),
        a_row(category_id=SHOPPING, amount_minor=1500),
        a_row(category_id=SALARY, amount_minor=100000),
    )

    assert the_figure(totals, "Shopping").amount == Money.from_minor(-2500)
    assert totals.spending == Money.from_minor(-2500)
    # Neither side is adjusted by the other: income is not lowered by spending, and no field is the
    # two added together (`CAT-R31`).
    assert totals.income == Money.from_minor(100000)


def test_CAT_R32_every_category_is_named_with_its_kind_and_a_zero() -> None:
    """`CAT-R32`: the set is answered for as it stands, including a category with nothing in it."""
    totals = a_month(a_row(category_id=GROCERIES, amount_minor=-1200))

    assert [one.name for one in totals.categories] == ["Groceries", "Dining", "Shopping", "Salary"]
    assert the_figure(totals, "Dining").amount.is_zero
    assert the_figure(totals, "Dining").kind is CategoryKind.EXPENSE
    assert the_figure(totals, "Salary").kind is CategoryKind.INCOME
    assert totals.counted == 1
    assert totals.spending == Money.from_minor(-1200)
    assert totals.income.is_zero


def test_CAT_R33_uncategorized_is_carried_beside_the_categories() -> None:
    """`CAT-R33`: the money no category holds is reported on its own, not folded into one."""
    totals = a_month(
        a_row(category_id=GROCERIES, amount_minor=-1000),
        a_row(amount_minor=-3000),
        a_row(amount_minor=-2000),
    )

    assert totals.uncategorized.amount == Money.from_minor(-5000)
    assert totals.uncategorized.counted == 2
    assert the_figure(totals, "Groceries").amount == Money.from_minor(-1000)
    # The month's spending is the categories' own: the uncategorized money is not one of them.
    assert totals.spending == Money.from_minor(-1000)
    assert totals.counted == 3


def test_CAT_S36_money_in_with_no_category_is_kept_apart_from_uncategorized_spending() -> None:
    """`CAT-S36`, `CAT-R33`, `CAT-R31`: -4000 out and +50000 in, neither inside the other.

    Before the amendment of 2026-12-07 the two were added together into one figure of +46000, which
    a spending panel then drew as a positive number. The spending is the money going out and the
    money in is its own figure, and both rows are still counted as uncategorized.
    """
    totals = a_month(
        a_row(amount_minor=-4000),
        a_row(amount_minor=50000),
    )

    assert totals.uncategorized.amount == Money.from_minor(-4000)
    assert totals.uncategorized.income == Money.from_minor(50000)
    assert totals.uncategorized.counted == 2
    # Neither side of the categorised month moves: the money with no category is in neither.
    assert totals.spending.is_zero
    assert totals.income.is_zero
    assert totals.counted == 2


def test_CAT_R32_the_part_of_the_scope_it_could_not_read_is_named() -> None:
    """`CAT-R32`: a month, a zone, and the accounts the figure could not be made of."""
    totals = a_month(without=("Rainy Day Savings", "Brokerage Account"))

    assert totals.month == NOVEMBER
    assert str(totals.month) == "2026-11"
    assert totals.time_zone == ZONE
    assert totals.accounts_without_rows == ("Rainy Day Savings", "Brokerage Account")


def test_CAT_R34_a_month_is_built_in_one_place() -> None:
    """`CAT-R34`, `SPD-R36`: the records of a month are constructed in one module and in no other.

    The dashboard's panel and the forecast do not exist yet (phases 8 and 6), so the identity of the
    three answers cannot be read off a running application here. What makes them identical is that
    there is one answer to read: `monthly_totals` and the records it builds live in
    `categories/domain/totals.py`, and nothing else in the package builds them. What this does not
    prove is that no later module re-implements the arithmetic in values of its own — the phases
    that add those two readers name `CAT-S30` for that, and this test would not catch it.
    """
    builders = sorted(path.relative_to(THE_SOURCE_TREE).as_posix() for path in _the_builders())

    assert builders == [THE_ONE_PLACE]


def _the_builders() -> set[Path]:
    """Every module that constructs one of a month's own records."""
    wanted = {one.__name__ for one in (MonthlyTotals, CategoryTotal, UncategorizedTotal)}
    found: set[Path] = set()
    for path in sorted(THE_SOURCE_TREE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and _called_name(node.func) in wanted:
                found.add(path)
    return found


def _called_name(called: ast.expr) -> str | None:
    """What a call names, in either of the two ways Python spells one."""
    if isinstance(called, ast.Name):
        return called.id
    if isinstance(called, ast.Attribute):
        return called.attr
    return None
