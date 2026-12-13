"""Which rows a figure is made of, and which month it covers: `ACC-R23`, `ACC-R28`, `ACC-R38`.

`ACC-R23` and `ACC-R28` are two sentences about the same two readers. A row flagged "leave out of
reports" still appears in the account's list and still counts toward its balance — the balance is
`ACC-R15`'s sum over the rows the account *holds* — and is excluded from every income and spending
figure. A pair linked as a transfer is excluded from those figures for a different reason and with
the same consequence: the money moved between the household's own accounts, so it is neither income
nor spending, while both rows stay in their own account's list and balance (`ACC-R28`). This module
is the second reader: the one place that decides a row is not part of a figure, so a screen, a
report and a forecast cannot each decide a little differently.

A month is `SPD-R06`'s — the household's own calendar month — which is why the month is a
`YearMonth` and not a pair of instants (`shared/domain/timezone.py`). What a linked row is, the row
carries: `transfer_link_id` is the link it is an end of, handed over by the read that fetched it.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from spendle.accounts.domain.transactions import Transaction
from spendle.shared.domain.money import Money, sum_money
from spendle.shared.domain.timezone import YearMonth


def counted_in_figures(row: Transaction) -> bool:
    """`ACC-R23`, `ACC-R28`, `ACC-R74`: whether this row counts toward income and spending.

    Three ways a row does not, and they are different in kind. A flagged row is *in* the list and
    the balance and out of the figures; a deleted row is out of all three (`ACC-R20`); and a row
    that is an end of a link is out of the figures as well, while staying in both the list and the
    balance — the money moved between the household's own accounts, so it is neither income nor
    spending (`ACC-R28`). Both kinds of link leave their ends out: a transfer's two halves
    (`ACC-R28`), and the funding of a paid-through pair (`ACC-R74`). The purchase is the other end
    of *that* link and it counts, which is why the question asked here is not "is this row in a
    link?" but the two facts that answer it: the two ends of a paid-through pair are not equal
    halves (`ACC-R72`), so one is left out of a figure and the other is not. All of this is read
    here rather than by a caller, so no caller can leave out one and keep another.
    """
    if row.is_deleted:
        return False
    if row.is_in_transfer or row.is_the_funding:
        return False
    return not row.excluded_from_reports


@dataclass(frozen=True)
class MonthFigures:
    """`ACC-R23`: one month's income and spending, in minor units, and how many rows made them.

    `spending` is negative — the amounts as `SPD-R03` signs them — so `income + spending` is the
    month's net and neither figure has to be re-signed by whatever reads it (`SPD-R08` renders a
    spending figure for people, and that is the screen's own).
    """

    month: YearMonth
    income: Money
    spending: Money
    counted: int

    @property
    def net(self) -> Money:
        """`ACC-R38`: income added to spending, in minor units, which is the month's net.

        `SPD-R03` keeps spending negative and nothing re-signs it on the way here, so the net is one
        addition rather than a question about direction, and it is the same figure whether a screen
        shows it as a total or a forecast compares it (`SPD-R08` renders it, which is the screen's).
        """
        return self.income + self.spending


def month_figures(rows: Iterable[Transaction], *, month: YearMonth) -> MonthFigures:
    """`ACC-R23`: the month's income and spending over the rows that count, in that month.

    The month is the household's (`SPD-R06`) and the arithmetic is over minor units as integers
    (`SPD-R01`), so a cent is one unit and the figure agrees with the rows it came from.
    """
    counted = [row for row in rows if month.contains(row.posted_date) and counted_in_figures(row)]
    return MonthFigures(
        month=month,
        income=sum_money([row.amount for row in counted if not row.amount.is_negative]),
        spending=sum_money([row.amount for row in counted if row.amount.is_negative]),
        counted=len(counted),
    )
