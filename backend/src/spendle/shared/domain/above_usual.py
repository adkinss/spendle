"""`INS-R17`, `DSH-R20`, `DSH-S11`: a category whose month is past the household's own usual.

Two areas speak this fact, for the reason `spendle.shared.domain.categorisation` holds the records
the accounts, categories and insights areas share (`PLAN.md` section 3): `INS-R17`'s rule decides
it, in the insights area, and the dashboard's Categorized Spending panel draws the mark it makes
(`DSH-R10`), so the value crosses as a record neither area owns alone.

**The usual is a baseline and the excess is above it.** `usual` is the average of the complete
months behind the one in progress, read by `INS-R17`'s own rule and signed the way every amount is
(`SPD-R03`); `excess` is how much further this month has gone, positive because it is money the
household would not have spent (`spendle.insights.domain.insight.the_excess_of`); and
`in_whole_percent` is that distance as a whole per cent of the baseline, which is the reading
`INS-R17`'s own confidence is measured by.

**Nothing here says which month it is about.** A reader that has a month knows which one it asked
about, and the rule reads *this month to the day* and answers about the month in progress or about
nothing at all — so a month crossing here would be a second, unchecked spelling of the rule's own
reading.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.shared.domain.money import Money


@dataclass(frozen=True)
class AboveItsUsual:
    """`INS-R17`, `DSH-R20`: one category whose month is past the household's own usual."""

    #: `CAT-R02`, `CAT-R33`: the category the month is above its usual in, as a row is keyed by it.
    category_id: str
    #: `INS-R17`: the household's own baseline for that category, signed as every amount is.
    usual: Money
    #: `INS-R17`, `INS-R04`: how far past it the month has gone — money not spent, so positive.
    excess: Money
    #: `INS-R17`: how far above, as a whole per cent of the baseline, and 100 where it is nothing.
    in_whole_percent: int
