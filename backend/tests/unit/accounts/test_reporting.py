"""The figure a row left out of reports is left out of, and the balance it stays in: `ACC-R23`.

`ACC-R23` is one sentence with two halves that pull in opposite directions, and this file holds both
at once: a row whose flag is set still appears in the account's list and still counts toward its
balance, and it is excluded from every income and spending figure. The balance half is `ACC-R15`'s
arithmetic over the rows a reader hands in — the repository's read leaves a deleted row out and an
excluded one in — and the figure half is `month_figures`, which is the one place that decides which
rows a month's income and spending are made of.

`ACC-R28` joins that decision in slice 2.5, where a transfer link exists: a pair linked as a
transfer is excluded from income and spending too, and for the same reason a flagged row is — the
money moved between the household's own accounts, so it is neither income nor spending.
`counted_in_figures` is the one place that reads both, and the last two tests here are the linked
pair: out of the month's figures, and still in each account's balance, because `ACC-R28` says both.

`ACC-R74` joins that decision in phase 22, where the other kind of link exists: the funding of a
paid-through pair is out of the figures for the same reason and with the same consequence, while the
purchase — the other end of the *same* pair — counts as ordinary spending with its own category. The
two ends of that link are not equal halves (`ACC-R72`), which is why the tests at the end of this
file are its pair: the funding is out, the purchase is in, and both stay in their own account's
balance.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from spendle.accounts.domain.balances import current_balance
from spendle.accounts.domain.paid_through import PaidThroughEnd
from spendle.accounts.domain.reporting import counted_in_figures, month_figures
from spendle.accounts.domain.transactions import Transaction, deleted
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


def test_ACC_R38_the_net_is_the_month_income_and_its_spending() -> None:
    """`ACC-R38`: the figure the list's totals row shows as net is income added to spending.

    Spending is negative (`SPD-R03`) and no callers re-sign it, so income + spending *is* the net,
    and the number is exactly `SPD-R01`'s arithmetic over the rows.
    """
    income = transaction(id="transaction-1", amount=Money.from_minor(62000))
    spending = transaction(id="transaction-2", amount=Money.from_minor(-46267))

    figures = month_figures([income, spending], month=YearMonth.from_date(income.posted_date))

    assert figures.net == figures.income + figures.spending
    assert figures.net == Money.from_minor(15733)


#: `ACC-S25`'s pair: money out of checking on 3 November, the same money back to the card on the 5th
#: — and the month both belong to.
OUT_OF_CHECKING = Money.from_minor(-5000)
INTO_THE_CARD = Money.from_minor(5000)
A_LINK = "link-1"


def a_linked_pair() -> list[Transaction]:
    """`ACC-R28`'s two rows, each carrying the link it is an end of, as a read hands one over."""
    return [
        transaction(
            id="transaction-out",
            account_id="account-checking",
            posted_date=date(2026, 11, 3),
            amount=OUT_OF_CHECKING,
            transfer_link_id=A_LINK,
        ),
        transaction(
            id="transaction-back",
            account_id="account-card",
            posted_date=date(2026, 11, 5),
            amount=INTO_THE_CARD,
            transfer_link_id=A_LINK,
        ),
    ]


def test_ACC_R28_a_linked_pair_is_out_of_the_figures_and_in_both_balances() -> None:
    """`ACC-S25`, `ACC-R28`: neither end counts as income or spending, and both moved money."""
    out, back = a_linked_pair()

    figures = month_figures([out, back], month=NOVEMBER)

    assert counted_in_figures(out) is False
    assert counted_in_figures(back) is False
    assert figures.counted == 0
    assert figures.income == sum_money([])
    assert figures.spending == sum_money([])
    # The money did move (`ACC-R28`'s other half): one balance is short by it, the other up by it.
    assert current_balance(OPENING, [out.amount]) == Money.from_minor(5000)
    assert current_balance(OPENING, [back.amount]) == Money.from_minor(15_000)
    assert current_balance(OPENING, [out.amount, back.amount]) == OPENING


def test_ACC_R28_a_pair_without_a_link_is_ordinary_spending_and_income_again() -> None:
    """`ACC-R29`: the same two rows with no link count once more, each in its own direction."""
    linked_out, linked_back = a_linked_pair()
    out = replace(linked_out, transfer_link_id=None)
    back = replace(linked_back, transfer_link_id=None)

    figures = month_figures([out, back], month=NOVEMBER)

    assert counted_in_figures(out) is True
    assert counted_in_figures(back) is True
    assert figures.counted == 2
    assert figures.spending == OUT_OF_CHECKING
    assert figures.income == INTO_THE_CARD


#: `ACC-S76`'s pair: the purchase in the wallet and the row of the account that paid for it, both
#: of them -2500, which is the amount `ACC-R72` requires the two to share.
THE_PURCHASE = Money.from_minor(-2500)
THE_FUNDING = Money.from_minor(-2500)
A_PAID_THROUGH_LINK = "link-2"


def a_paid_through_pair() -> list[Transaction]:
    """`ACC-R74`'s two rows, each carrying the link it is an end of and which end of it it is."""
    return [
        transaction(
            id="transaction-purchase",
            account_id="account-paypal",
            posted_date=date(2026, 11, 4),
            amount=THE_PURCHASE,
            category_id="category-dining",
            paid_through=PaidThroughEnd(link_id=A_PAID_THROUGH_LINK, is_funding=False),
        ),
        transaction(
            id="transaction-funding",
            account_id="account-checking",
            posted_date=date(2026, 11, 2),
            amount=THE_FUNDING,
            category_id="category-shopping",
            paid_through=PaidThroughEnd(link_id=A_PAID_THROUGH_LINK, is_funding=True),
        ),
    ]


def test_ACC_R74_the_funding_is_out_of_the_figures_and_the_purchase_counts() -> None:
    """`ACC-S76`, `ACC-R74`: the month's spending holds the -2500 once, and once is the purchase.

    The two rows are the two ends of one pair and the money moved once, so a figure that counted
    both would say the household spent 5000. `counted` says which reading this is: one row counted,
    and the purchase is that row — the funding is out of the figures while staying in the balance of
    the account that paid, which is the half `ACC-R74` keeps.
    """
    purchase, funding = a_paid_through_pair()

    figures = month_figures([purchase, funding], month=NOVEMBER)

    assert counted_in_figures(funding) is False
    assert counted_in_figures(purchase) is True
    assert figures.counted == 1
    assert figures.spending == THE_PURCHASE
    # The money did move (`ACC-R74`'s other half): each row is still in its own account's balance.
    assert current_balance(OPENING, [purchase.amount]) == Money.from_minor(7500)
    assert current_balance(OPENING, [funding.amount]) == Money.from_minor(7500)


def test_ACC_R74_the_two_ends_are_asked_about_separately() -> None:
    """`ACC-R72`, `ACC-R74`: which end a row is decides the figure, and nothing else does.

    The same row read as the purchase counts and read as the funding does not, so a reader that
    asked only "is this row in a pair?" would count the funding — which is the mistake this pair of
    assertions is written to catch. A row in no pair counts either way (`ACC-R75`).
    """
    purchase, funding = a_paid_through_pair()
    the_same_row_as_a_purchase = replace(
        funding, paid_through=PaidThroughEnd(link_id=A_PAID_THROUGH_LINK, is_funding=False)
    )
    free = replace(funding, paid_through=None)

    assert counted_in_figures(purchase) is True
    assert counted_in_figures(the_same_row_as_a_purchase) is True
    assert counted_in_figures(free) is True
    assert month_figures([free], month=NOVEMBER).counted == 1
    assert month_figures([purchase, free], month=NOVEMBER).spending == Money.from_minor(-5000)
