"""The shown month's income against the month before it: `DSH-R13`, `DSH-S14`, `SPD-R21`.

`DSH-R13` asks the Monthly Income panel for two things the month's income alone cannot say: its
change from the previous complete month, as a signed amount and a percentage, and — where there is
nothing to compare with — *no* comparison rather than a change of nought.

**The dashboard decides it, and the reason is that a screen cannot.** A month's totals are two
figures and a net over them (`MonthTotals`), with no count of the rows behind them, so a reader
holding only those cannot tell a month that really came to nothing from a month nothing happened in
— which is `SPD-R25`'s own distinction, and the reason an absent figure crosses as absent rather
than as a nought everywhere else in this application. So whether there *was* a month to compare
with comes from the categories area's own count of that month (`CAT-R29`), and the arithmetic of
the comparison is the dashboard's own, exactly as `BIL-R22`'s price change belongs to the bills area
that shows it.

**A percentage with no denominator is nothing** (`SPD-R25`, `SPD-R01`). A month before that held
rows but earned nothing has a change — the whole of this month's income against nothing — and no
percentage, because there is no figure for it to be a share of. Nothing here is a float: the
percentage is carried in **tenths of one per cent** as an integer, which is how the approved screen
draws it (one decimal, `DSH-R13`'s own line under the tile), and it is truncated towards zero, so a
change is never overstated by rounding and a fall mirrors the rise it undoes.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import MonthTotals

#: `DSH-R13`: the tenths of a per cent one whole per cent holds — one decimal is what the approved
#: screen's comparison line draws, and an integer is what `SPD-R01` keeps every figure as.
TENTHS_IN_A_PERCENT = 1000


@dataclass(frozen=True)
class Comparison:
    """`DSH-R13`: one month's income against the month before's, as one record.

    `month` and `income` are the month compared with and its own income, which the screen's line
    names ("Comparison: Oct 2026 +$4,200.00"), `change` is this month's income less that one's, and
    `in_tenths_of_a_percent` is the change as a share of it — or nothing where there is no share to
    take. All four travel together, so a screen draws the line without working anything out.
    """

    month: YearMonth
    income: Money
    change: Money
    in_tenths_of_a_percent: int | None


def the_comparison_of(*, income: Money, the_month_before: MonthTotals) -> Comparison | None:
    """`DSH-R13`: the change from the month before, or nothing when there is nothing to compare.

    Whether there is a month to compare with is that month's own count (`CAT-R29`) read as a fact: a
    month with no rows is a month nothing happened in, which `DSH-R13` answers with no comparison at
    all rather than with a fall of the whole of this month's income. A month that held rows and
    little money is a month to compare with, however small its figure.
    """
    if the_month_before.counted == 0:
        return None
    change = income - the_month_before.income
    return Comparison(
        month=the_month_before.month,
        income=the_month_before.income,
        change=change,
        in_tenths_of_a_percent=the_change_as_a_percentage(change, of=the_month_before.income),
    )


def the_change_as_a_percentage(change: Money, *, of: Money) -> int | None:
    """`DSH-R13`, `SPD-R25`: the change as tenths of a per cent of `of`, or nothing when `of` is
    nought.

    The magnitude of the month before's income is the denominator, so the sign of the answer is the
    sign of the change and a fall is the rise it undoes with a minus in front of it. The division is
    integer and truncated towards zero: 100.00 of a 300.00 month is 33.3 per cent and not 33.4, so a
    percentage never reads as a larger move than the one that happened.
    """
    if of.minor_units == 0:
        return None
    tenths = abs(change.minor_units) * TENTHS_IN_A_PERCENT // abs(of.minor_units)
    return tenths if change.minor_units >= 0 else -tenths
