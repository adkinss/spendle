"""The month control: which month is shown, and which months it offers — `DSH-R01`, `DSH-R02`.

`DSH-R02` gives the control its window: the current month and up to the twelve months before it, and
no future month at all, because a month that has not begun belongs to the chart and to the Forecast
page (`FCT-R01`) rather than to a month a household can select. `DSH-R01` gives the screen the month
to open on, which is the current one — and both are months of the household's own calendar
(`SPD-R06`), so the window is read from the month the household is in and not from a month in UTC.

**The window is anchored at the current month, not at the month shown.** `DSH-S02` selects
November 2025 and asks that it be the *oldest* month offered, which is only true while the twelve
behind are the current month's twelve: a control whose window followed the shown month would offer
November 2024 the moment a member stepped back a year, and the screen would walk backwards for ever.

**A selected month outside the window is still the selected month.** `DSH-R02` says what the control
*offers*, and a request that names a month the chips do not hold — one older than the window — is
answered with that month as the one shown and with the thirteen chips unchanged, because the rule
constrains the control's own drawing rather than what a member's browser may ask for. Nothing here
invents a month: `DSH-R01`'s default is the current one and every month that crosses is a
`YearMonth`.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.shared.domain.timezone import YearMonth

#: `DSH-R02`: how many months before the current one the control offers, so thirteen in all — the
#: current month and the twelve behind it.
MONTHS_BEFORE_THE_CURRENT_ONE = 12
#: `DSH-R02`: the address the control is read at, named as the panels' own addresses are.
MONTH_CONTROL_PATH = "/api/dashboard/months"


def the_months_the_control_offers(current: YearMonth) -> tuple[YearMonth, ...]:
    """`DSH-R02`, `DSH-S02`: the thirteen months the chips draw, oldest first.

    Oldest first because that is how the approved `past-month.html` lays them out, left to right,
    and because the oldest one is then the first rather than the last — which is what `DSH-S02`
    reads when it asks whether November 2025 is the oldest month offered.
    """
    months = [current]
    for _ in range(MONTHS_BEFORE_THE_CURRENT_ONE):
        months.append(months[-1].previous())
    return tuple(reversed(months))


@dataclass(frozen=True)
class MonthControl:
    """`DSH-R01`, `DSH-R02`: the month the screen is showing, and the months it may show.

    `selected` and `current` are the same month until a member chooses another, and they are two
    facts rather than one: what the screen is about, and what the control counts its twelve back
    from — the month the household is in, which the clock and the zone decide (`SPD-R06`).
    """

    selected: YearMonth
    current: YearMonth
    #: `DSH-R02`: the thirteen months, oldest first, one of which is `selected` unless a member has
    #: asked for a month outside the window.
    offered: tuple[YearMonth, ...]
