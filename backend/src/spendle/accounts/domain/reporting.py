"""Which rows a figure is made of, and which month it covers: `ACC-R23`, `ACC-R38`.

`ACC-R23` is one sentence about two different readers. A row flagged "leave out of reports" still
appears in the account's list and still counts toward its balance — the balance is `ACC-R15`'s sum
over
the rows the account *holds* — and is excluded from every income and spending figure. This module is
the second reader: the one place that decides a row is not part of one, so a screen, a report and a
forecast cannot each decide a little differently.

`ACC-R28` joins this in slice 2.5, where a transfer link exists: a linked pair is excluded from
income
and spending too. `counted_in_figures` is where that will be read, and nothing here pretends to know
about a link today. A month is `SPD-R06`'s — the household's own calendar month — which is why the
month is a `YearMonth` and not a pair of instants (`shared/domain/timezone.py`).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from spendle.accounts.domain.transactions import Transaction
from spendle.shared.domain.money import Money, sum_money
from spendle.shared.domain.timezone import YearMonth


def counted_in_figures(row: Transaction) -> bool:
    """`ACC-R23`: whether this row counts toward income and spending.

    Two ways a row does not, and they are different in kind: a flagged row is *in* the list and the
    balance and out of the figures, and a deleted row is out of all three (`ACC-R20`). Both are read
    here rather than by a caller, so no caller can leave out one and keep the other.
    """
    if row.is_deleted:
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
