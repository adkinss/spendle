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

**A month taken apart is the same answer, seen more closely.** `FCT-R15` subtracts a category's
committed amount from that category's own average, so a projection needs the figures category by
category as well as the two sides — and `MonthCategories` is that view of the one computation, taken
by the area that computed it, rather than a second sum of someone else's.

**And the money no category holds rides beside the rows (`CAT-R33`).** Slice 8.2 added it, because
the
dashboard's Categorized Spending panel draws uncategorized spending as its own row rather than
folding
it into a category (`DSH-R20`) and the categories area computes that figure in one place. It is not
inside `spending` and never was: `CAT-R33` reports it separately so an incomplete categorisation is
visible where the figure is read, and a reader that wants the month's whole spend adds it
deliberately.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth

#: `SPD-R01`: the figure a month with nothing uncategorized holds, named once because a dataclass
#: default may not be a call (`RUF009`).
NOTHING = Money.from_minor(0)


@dataclass(frozen=True)
class MonthTotals:
    """`CAT-R29`, `CAT-R31`, `FCT-R06`: one month's spending and income, in minor units (`SPD-R01`).

    `spending` is negative — the amounts as `SPD-R03` signs them — so a reader renders it rather
    than re-signing it (`SPD-R08`), and `income` is `CAT-R31`'s own side of the month. The two are
    separate figures, and `net` is the one place they are read together: `DSH-R02` asks a past
    month's dashboard tile for "actual income less actual spending", and over a signed spending
    figure that is one addition rather than a question about direction, so it is decided here
    beside the two figures it is made of (`SPD-R36`).

    **And the count comes with them, added in slice 8.5.** `CAT-R32` makes the answer name the count
    of transactions a month's figures cover, and it is the fact that tells a month nothing happened
    in from a month that really came to nothing (`SPD-R25`) — which `DSH-R13`'s comparison needs to
    know before it compares a month with anything, and which `DSH-R21` needs before a panel draws a
    nought where the reader should be told to add an account. It is the count the categories area
    already computed, read off that one answer rather than counted again.
    """

    month: YearMonth
    counted: int
    spending: Money
    income: Money
    #: `CAT-R33`, `DSH-R13`: the money that came in this month with no category. It is in neither
    #: side above and never in `net`; it rides here so the income panel can say it came in, because
    #: it is in no income figure (`SPD-R25`). Added by the amendment of 2026-12-07.
    uncategorized_income: Money = NOTHING

    @property
    def net(self) -> Money:
        """`DSH-R02`: income added to spending, which is the month's net.

        The same figure and the same reading as the accounts area's own month (`ACC-R38`,
        `spendle.accounts.domain.reporting.MonthFigures.net`): `SPD-R03` keeps spending negative, so
        the net is one addition, and it is the number a past month's Net tile shows without a screen
        re-signing either side of it.
        """
        return self.income + self.spending


@dataclass(frozen=True)
class CategoryAmount:
    """`CAT-R29`, `CAT-R31`, `FCT-R15`: one category's figure for a month, in minor units.

    The two facts a projection needs of one: which category the money is, and what the category came
    to. The sign is the rows' own (`SPD-R03`) and the name is the household's own for it
    (`CAT-R11`); which side of the month it is on is the list it arrives in rather than a fact of
    its own, because the categories area is the area that knows a category's kind (`CAT-R01`).
    """

    category_id: str
    name: str
    amount: Money


@dataclass(frozen=True)
class MonthCategories:
    """`FCT-R15`, `FCT-R18`: one month's figures category by category, and what they were made of.

    `spending` and `income` are the two sides `MonthTotals` names, each taken apart into the
    categories it is the sum of, in the set's own order (`CAT-R11`) — so a reader that has to take
    one category's commitment out of that category's own average can, and a category that holds
    nothing is carried as a nought rather than left out (`CAT-R29`).

    `counted` is `CAT-R29`'s own count of the rows the figures were made of, and it is the fact
    `FCT-R18` reads a month of history by: a month nothing was counted in is a month the household
    has no history for, and averaging its noughts in would drag a projection towards nothing.
    """

    month: YearMonth
    counted: int
    spending: tuple[CategoryAmount, ...]
    income: tuple[CategoryAmount, ...]
    #: `CAT-R33`, `DSH-R20`: the money this month that no category holds, carried on its own so a
    #: reader draws it as a row of its own rather than inside a figure that does not name it.
    uncategorized: Money = NOTHING
