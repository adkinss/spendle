"""The month's change from the month before it: `DSH-R13`, `DSH-S14`.

`DSH-R13` asks the Monthly Income panel for two things the month's income alone cannot say: how much
it changed from the previous complete month, as a signed amount and a percentage, and — when there
is nothing to compare with — *no* comparison rather than a change of nought. Both are decided here,
without a database, because both are rules rather than reads.

**Why the dashboard decides it and not the screen.** A month's income totals are two figures and a
net, with no count of the rows behind them, so a reader holding only those cannot tell a month that
really came to nothing from a month nothing happened in (`SPD-R25`) — and the approved screen draws
one line naming the month it compared with, its income and the change. So the fact of whether there
was a month to compare with comes from the categories area (the month's own count, `CAT-R29`), and
the arithmetic of the comparison is the dashboard's own (`BIL-R22`'s price change is the same
reading in the bills area: a change belongs to the area that owns the panel showing it).

**A percentage with no denominator is nothing rather than nought** (`SPD-R25`). A month before that
held rows but earned nothing has a change — the whole of this month's income — and no percentage,
because there is no figure to be a share of. And the tenth of a per cent is truncated towards zero,
so a change is never overstated by rounding and a fall is mirrored exactly by a rise.
"""

from __future__ import annotations

from spendle.dashboard.domain.comparison import the_comparison_of
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import MonthTotals

OCTOBER = YearMonth(2026, 10)


def a_month(*, income: int, spending: int = 0, counted: int = 1) -> MonthTotals:
    """One month of the categories area's own answer, as the comparison reads it.

    `counted` is `CAT-R32`'s count of the rows the month's figures cover, which is what says whether
    there is a month to compare with at all — one by default, so a test that means "this month
    nothing happened in" has to say so.
    """
    return MonthTotals(
        month=OCTOBER,
        counted=counted,
        spending=Money.from_minor(spending),
        income=Money.from_minor(income),
    )


def test_DSH_R13_a_change_is_a_signed_amount_and_a_percentage() -> None:
    """`DSH-S14`, `DSH-R13`: 500.00 against October's 400.00 is +100.00 and +25.0 per cent."""
    comparison = the_comparison_of(
        income=Money.from_minor(50000), the_month_before=a_month(income=40000)
    )

    assert comparison is not None
    assert comparison.month == OCTOBER, "the month compared with is named, not implied"
    assert comparison.income == Money.from_minor(40000)
    assert comparison.change == Money.from_minor(10000)
    assert comparison.in_tenths_of_a_percent == 250, "+25.0 per cent, in tenths of one"


def test_DSH_R13_a_month_with_nothing_in_it_before_has_no_comparison() -> None:
    """`DSH-S14`, `DSH-R13`: no October data is no comparison, not a comparison of nought."""
    assert (
        the_comparison_of(
            income=Money.from_minor(50000), the_month_before=a_month(income=0, counted=0)
        )
        is None
    )


def test_DSH_R13_a_month_before_with_no_income_has_a_change_and_no_percentage() -> None:
    """`DSH-R13`, `SPD-R25`: the change is real and the percentage has no denominator."""
    comparison = the_comparison_of(
        income=Money.from_minor(50000), the_month_before=a_month(income=0, spending=-1234)
    )

    assert comparison is not None
    assert comparison.change == Money.from_minor(50000)
    assert comparison.in_tenths_of_a_percent is None, "no figure to be a share of"


def test_DSH_R13_a_fall_is_a_negative_change_and_a_mirrored_percentage() -> None:
    """`DSH-S14`, `DSH-R13`: 0.00 against October's 42.00 is -42.00, the mock's own -100.0%."""
    comparison = the_comparison_of(
        income=Money.from_minor(0), the_month_before=a_month(income=4200)
    )

    assert comparison is not None
    assert comparison.change == Money.from_minor(-4200)
    assert comparison.in_tenths_of_a_percent == -1000


def test_DSH_R13_a_percentage_is_truncated_towards_zero_and_never_overstates() -> None:
    """`DSH-R13`, `SPD-R01`: a third of 300.00 is 33.3 per cent, and a fall of it is -33.3."""
    rose = the_comparison_of(income=Money.from_minor(40000), the_month_before=a_month(income=30000))
    fell = the_comparison_of(income=Money.from_minor(20000), the_month_before=a_month(income=30000))

    assert rose is not None
    assert fell is not None
    assert rose.in_tenths_of_a_percent == 333, "a third of 100.0 per cent, truncated"
    assert fell.in_tenths_of_a_percent == -333, "the same fall, mirrored rather than rounded"
