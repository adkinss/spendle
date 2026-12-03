"""One month's spending and income, crossed from the categories area: `CAT-R29`, `CAT-R31`.

`FCT-R06` makes a forecast's actual spending and income *the category totals* of `CAT-R29` and
`CAT-R31` for the month, and `CAT-R34` and `SPD-R36` make those the same figures the categories
endpoint and the dashboard's panel return. The arithmetic is the categories area's
(`spendle.categories.domain.totals`) and the forecast reads it rather than writing a second one, so
the record it crosses the boundary as is here, where both areas can name it — for the reason
`spendle.shared.domain.recurrence` and `spendle.shared.domain.categorisation` are here: no area
reaches into another's layers for it (`PLAN.md` section 3).

**This record is not the categories area's own `MonthlyTotals`, and the difference is deliberate.**
That one is the whole answer a month's screen is drawn from — every category's own figure, the money
no category holds (`CAT-R33`), the part of the viewer's scope the figure could not be made of
(`CAT-R32`) — and it is built in one place (`CAT-R34`). This one carries the three facts `FCT-R06`
names: which month it is about, what its expense categories came to, and what its income categories
came to. Nothing here is added up a second time; a record of this shape is read off that one answer,
by the area that built it (`spendle.categories.domain.totals.MonthlyTotals`).

**What `FCT-R07` leaves out is already out by the time a row reaches either record.** A transfer's
two halves are neither income nor spending (`ACC-R28`), and a transaction marked "leave out of
reports" is in its account's list and balance and in no figure (`ACC-R23`); the categories area
applies both (`CAT-R30`), so nothing here carries a flag saying so — and neither does
`spendle.shared.domain.categorisation.CountedTransaction`, which a row crosses on its way in.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth


@dataclass(frozen=True)
class MonthTotals:
    """`CAT-R29`, `CAT-R31`, `FCT-R06`: one month's spending and income, in minor units (`SPD-R01`).

    `spending` is negative — the amounts as `SPD-R03` signs them — so a reader renders it rather
    than re-signing it (`SPD-R08`), and `income` is `CAT-R31`'s own side of the month, never netted
    against it. The two are separate figures, and nothing here or in the answer they are read off
    adds them together.
    """

    month: YearMonth
    spending: Money
    income: Money
