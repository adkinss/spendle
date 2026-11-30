"""The figure a row left out of reports is left out of, and the balance it stays in: `ACC-R23`.

`ACC-R23` is one sentence with two halves that pull in opposite directions, and this file holds both
at once: a row whose flag is set still appears in the account's list and still counts toward its
balance, and it is excluded from every income and spending figure. The balance half is `ACC-R15`'s
arithmetic over the rows a reader hands in — the repository's read leaves a deleted row out and an
excluded one in — and the figure half is `month_figures`, which is the one place that decides which
rows a month's income and spending are made of.

`ACC-R28` joins that decision in slice 2.5, where a transfer link exists: a linked pair is excluded
from income and spending too. Nothing here pretends to know about a link today.
"""

from __future__ import annotations

from datetime import date

from spendle.accounts.domain.balances import current_balance
from spendle.accounts.domain.reporting import counted_in_figures, month_figures
from spendle.accounts.domain.transactions import deleted
from spendle.shared.domain.money import Money, sum_money
from spendle.shared.domain.timezone import YearMonth
from tests.support.accounts import CREATED_AT, transaction

#: The month these tests are about, and one that is not it.
NOVEMBER = YearMonth(2026, 11)
OPENING = Money.from_minor(10_000)


def test_ACC_R23_a_row_left_out_of_reports_is_out_of_the_figures_and_in_the_balance() -> None:
    """`ACC-R23` with `ACC-S21`: absent from income and spending, present in the balance.

    The account is `ACC-S15`'s: an opening balance of 10000 with rows of -2500, -1500 and 3000. The
    -1500 row carries the flag, so the month's spending is 2500 rather than 4000, while the balance
    is still 9000 — the flag changes what a figure is made of, not what the account holds.
    """
    flagged = transaction(
        id="transaction-1",
        posted_date=date(2026, 11, 5),
        amount=Money.from_minor(-1500),
        excluded_from_reports=True,
    )
    ordinary = transaction(
        id="transaction-2", posted_date=date(2026, 11, 6), amount=Money.from_minor(-2500)
    )
    income = transaction(
        id="transaction-3", posted_date=date(2026, 11, 7), amount=Money.from_minor(3000)
    )
    held = [flagged, ordinary, income]

    figures = month_figures(held, month=NOVEMBER)

    assert counted_in_figures(flagged) is False
    assert figures.counted == 2
    assert figures.spending == Money.from_minor(-2500)
    assert figures.income == Money.from_minor(3000)
    # The balance counts every row the account still holds, the flagged one among them.
    assert current_balance(OPENING, [row.amount for row in held]) == Money.from_minor(9000)


def test_ACC_R23_a_row_with_the_flag_off_counts_in_both_directions() -> None:
    """`ACC-R23`: the flag is the only thing that leaves a row out, and nothing else does."""
    held = [
        transaction(id="transaction-1", amount=Money.from_minor(-2500)),
        transaction(id="transaction-2", amount=Money.from_minor(3000)),
    ]

    figures = month_figures(held, month=YearMonth.from_date(held[0].posted_date))

    assert figures.counted == 2
    assert figures.spending == Money.from_minor(-2500)
    assert figures.income == Money.from_minor(3000)
    assert figures.income + figures.spending == Money.from_minor(500)


def test_ACC_R23_the_figures_cover_the_month_asked_for_and_no_other() -> None:
    """`SPD-R06`: a month is a calendar month of the household's own days."""
    october = transaction(id="transaction-1", posted_date=date(2026, 10, 31))
    november = transaction(id="transaction-2", posted_date=date(2026, 11, 1))
    december = transaction(id="transaction-3", posted_date=date(2026, 12, 1))

    figures = month_figures([october, november, december], month=NOVEMBER)

    assert figures.month == NOVEMBER
    assert figures.counted == 1
    assert figures.spending == november.amount
    assert month_figures([october], month=NOVEMBER).counted == 0
    assert month_figures([october], month=NOVEMBER).spending == sum_money([])


def test_ACC_R23_a_deleted_row_is_in_no_figure_at_all() -> None:
    """`ACC-R20` with `ACC-R23`: a row whose delete is in force left the figures as the list did."""
    live = transaction(id="transaction-1", amount=Money.from_minor(-2500))
    gone = deleted(transaction(id="transaction-2", amount=Money.from_minor(-1500)), now=CREATED_AT)

    figures = month_figures([live, gone], month=YearMonth.from_date(live.posted_date))

    assert counted_in_figures(gone) is False
    assert figures.counted == 1
    assert figures.spending == Money.from_minor(-2500)
