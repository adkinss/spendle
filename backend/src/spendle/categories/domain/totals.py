"""A month's category figures: `CAT-R29` to `CAT-R35`, decided without a database.

The arithmetic is here, and the three things it decides are these.

**A split is counted by its parts** (`CAT-R29`). A row with parts contributes each part to its own
category and nothing to a whole of its own, because `ACC-R33` says a row carries a category or a
split and never both; a row without parts contributes its amount to the category it names. Either
way a row is one transaction in the count, so `CAT-R32`'s count is a count of transactions rather
than of the sums that make it up.

**The kind decides which side of the month a figure is on, and the sign is the rows'**
(`CAT-R31`, and `004`'s own definition of spending). An `EXPENSE` category's figure is spending and
an `INCOME` category's is income, whatever the sign of any one row: a refund carries a positive
amount and lowers what its category spent, and income is never adjusted by spending and spending
never by income. The two are separate figures and nothing here adds them together.

**Uncategorized money is carried beside the categories** (`CAT-R33`) rather than folded into one, so
an incomplete categorisation is visible where the figure is read (`SPD-R25`) — and it is not part of
`spending`, which is the categories' own sum, because a reader that wants the month's whole spend
should add that figure deliberately rather than find it inside a number that does not name it.

What this module is *given* is the part of the work the accounts area owns: which rows count at all
(`ACC-R20`, `ACC-R23`, `ACC-R28`, read once in
`spendle.accounts.domain.reporting.counted_in_figures`) and the rows themselves, read in SQL by that
area's adapter. A row that is out of every figure never arrives, and `CountedTransaction` says so.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from spendle.categories.domain.categories import Category, CategoryKind
from spendle.shared.domain.categorisation import CountedTransaction
from spendle.shared.domain.errors import InvalidDate
from spendle.shared.domain.money import Money, sum_money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import CategoryAmount, MonthCategories, MonthTotals

#: `CAT-R32`: a month is written as two parts, and the second is two digits — `2026-12`.
_MONTH_PARTS = 2
_MONTH_DIGITS = 2


@dataclass(frozen=True)
class CategoryTotal:
    """`CAT-R29`, `CAT-R31`: one category's month, with the kind that says how to read the figure.

    `amount` is the sum of the amounts of the month's transactions that name the category, in minor
    units (`SPD-R01`), with a split counted by its parts. Its sign is the rows' own (`SPD-R03`); the
    kind is what says which side of the month it is on, so a refund in an expense category lowers
    what that category spent rather than appearing as income (`CAT-R31`).
    """

    category_id: str
    name: str
    kind: CategoryKind
    amount: Money


@dataclass(frozen=True)
class UncategorizedTotal:
    """`CAT-R33`: the money no category holds, reported on its own and counted with it.

    `amount` is the uncategorized *spending*: the rows with no category whose amount is money going
    out, signed as `SPD-R03` signs it. `income` is the rows with no category whose amount is money
    coming in. The two are never added together (`CAT-R31`); before the amendment of 2026-12-07
    they were, and a month whose deposits with no category outweighed its purchases with none showed
    a positive figure on a spending panel. `counted` is every row with no category, either side.
    """

    amount: Money
    income: Money
    counted: int


@dataclass(frozen=True)
class MonthlyTotals:
    """`CAT-R29` to `CAT-R35`: one month's category figures, and what they are made of.

    Everything `CAT-R32` asks an answer to name is here: the month, the household's own time zone
    the month was measured in (`SPD-R06`), how many transactions the figures cover, and the part of
    the viewer's scope they could not be made of. The uncategorized money is here rather than in
    `categories`, because `CAT-R33` reports it separately from every category.
    """

    month: YearMonth
    time_zone: str
    counted: int
    categories: tuple[CategoryTotal, ...]
    uncategorized: UncategorizedTotal
    accounts_without_rows: tuple[str, ...] = ()

    @property
    def income(self) -> Money:
        """`CAT-R31`: every income category's figure added up, as integers (`SPD-R01`)."""
        return sum_money(one.amount for one in self.of_kind(CategoryKind.INCOME))

    @property
    def spending(self) -> Money:
        """`CAT-R29`: every expense category's figure added up, and the uncategorized money not one.

        `CAT-R33` keeps the uncategorized figure beside the categories so an incomplete
        categorisation is visible rather than hidden; folding it in here would hide it in a number
        that does not name it.
        """
        return sum_money(one.amount for one in self.of_kind(CategoryKind.EXPENSE))

    def of_kind(self, kind: CategoryKind) -> tuple[CategoryTotal, ...]:
        """The figures of one side of the month, in the order the set was read (`CAT-R31`)."""
        return tuple(one for one in self.categories if one.kind is kind)

    def as_month_totals(self) -> MonthTotals:
        """`FCT-R06`: this month's two sides, as a reader outside this area names them.

        The record that crosses the boundary is `spendle.shared.domain.totals`, and this is the one
        place it is built — so the forecast's actual figures are read off this answer rather than
        summed a second time, which is what `CAT-R34` and `SPD-R36` exist to prevent. What is
        narrowed away is the part a forecast's actual figures have no use for: every category's own
        entry, the uncategorized money (`CAT-R33`) and the accounts the figure could not be made of
        (`CAT-R32`). What stays is the month, its two sides (`CAT-R29`, `CAT-R31`) and the count
        `CAT-R32` says the answer names — which slice 8.5 added to the record, because
        `DSH-R13`'s comparison and `DSH-R21`'s empty panel both have to tell a month nothing
        happened in from a month that really came to nothing (`SPD-R25`).
        """
        return MonthTotals(
            month=self.month,
            counted=self.counted,
            spending=self.spending,
            income=self.income,
            # `CAT-R33`, `DSH-R13`: the money that came in with no category, which is in no income
            # figure, so the income panel can say it came in (`SPD-R25`).
            uncategorized_income=self.uncategorized.income,
        )

    def as_month_categories(self) -> MonthCategories:
        """`FCT-R15`, `FCT-R18`: this month taken apart, as a reader outside this area names it.

        The second view of the one answer, for the reader that has to take a category's own
        commitment out of that category's own average: every category's figure, on the side its kind
        puts it (`CAT-R31`, through `of_kind`), with the count the figures were made of
        (`CAT-R29`). A category holding nothing in the month is a nought here as it is anywhere
        else, so no reader supplies one.
        """
        return MonthCategories(
            month=self.month,
            counted=self.counted,
            spending=tuple(
                CategoryAmount(category_id=one.category_id, name=one.name, amount=one.amount)
                for one in self.of_kind(CategoryKind.EXPENSE)
            ),
            income=tuple(
                CategoryAmount(category_id=one.category_id, name=one.name, amount=one.amount)
                for one in self.of_kind(CategoryKind.INCOME)
            ),
            # `CAT-R33`: the money no category holds crosses with the rows, because the dashboard's
            # Categorized Spending panel draws it as a row of its own (`DSH-R20`) and this is the
            # area that computed it.
            uncategorized=self.uncategorized.amount,
        )


def parse_month(value: str) -> YearMonth:
    """`CAT-R29`, `CAT-R32`: a month as a request writes one — `2026-12` — or the refusal.

    Slice 4.7 adds it with the endpoint, because a month is the one thing a request for a figure has
    to say and `CAT-R32` makes the answer name it. The rule is the accounts area's own
    (`spendle.accounts.domain.listing.parse_month`), written again rather than imported: an area
    does not reach into another area's layers (`PLAN.md` section 3), and the few lines it costs are
    the same price the three areas already pay for their own viewer protocol.
    """
    written = value
    parts = written.split("-")
    if len(parts) != _MONTH_PARTS or not all(part.isdigit() for part in parts):
        raise InvalidDate(f"That is not a month: {written!r}. A month is written like 2026-11.")
    if len(parts[1]) != _MONTH_DIGITS:
        raise InvalidDate(f"That is not a month: {written!r}. A month is written like 2026-11.")
    try:
        return YearMonth(int(parts[0]), int(parts[1]))
    except InvalidDate as exc:
        raise InvalidDate(
            f"That is not a month: {written!r}. A month is written like 2026-11."
        ) from exc


def monthly_totals(
    *,
    month: YearMonth,
    time_zone: str,
    categories: Sequence[Category],
    rows: Iterable[CountedTransaction],
    accounts_without_rows: Sequence[str] = (),
) -> MonthlyTotals:
    """`CAT-R29` to `CAT-R33`: the month's figures, made of the rows and the set as they stand.

    The set is answered for as it stands — a category with nothing in the month is a figure of zero
    rather than a missing entry, so no reader supplies the zero itself (`SPD-R25`) — and in the
    order it was read, which is the household's own (`CAT-R11`); a screen that wants the largest
    first sorts them (`DSH-R20`). The arithmetic is over minor units as integers, so a cent is one
    unit and the figure agrees with the rows it came from (`SPD-R01`).

    A row's category is looked up rather than guarded: the schema holds every row's category to a
    real one (`0011`) and `CAT-R08` moves the rows before a category is deleted, so a row naming a
    category the set does not hold is a state the database refuses. Answering with that money
    quietly missing from the figure it belongs to would be worse than failing, so nothing here
    catches it.
    """
    amounts: dict[str, int] = {one.id: 0 for one in categories}
    uncategorized_minor = 0
    uncategorized_income_minor = 0
    uncategorized_counted = 0
    counted = 0
    for row in rows:
        counted += 1
        if row.parts:
            for part in row.parts:
                amounts[part.category_id] += part.amount_minor
        elif row.category_id is None:
            # `CAT-R33`, `CAT-R31`: with no category there is no kind to say which side a row is
            # on, so its sign says it — money in on one side, money out on the other, never netted.
            if row.amount_minor > 0:
                uncategorized_income_minor += row.amount_minor
            else:
                uncategorized_minor += row.amount_minor
            uncategorized_counted += 1
        else:
            amounts[row.category_id] += row.amount_minor
    return MonthlyTotals(
        month=month,
        time_zone=time_zone,
        counted=counted,
        categories=tuple(
            CategoryTotal(
                category_id=one.id,
                name=one.name,
                kind=one.kind,
                amount=Money.from_minor(amounts[one.id]),
            )
            for one in categories
        ),
        uncategorized=UncategorizedTotal(
            amount=Money.from_minor(uncategorized_minor),
            income=Money.from_minor(uncategorized_income_minor),
            counted=uncategorized_counted,
        ),
        accounts_without_rows=tuple(accounts_without_rows),
    )
