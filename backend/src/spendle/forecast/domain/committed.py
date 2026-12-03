"""What a period commits: `FCT-R08` to `FCT-R14`.

The committed part of a period is the money the household already owes in it. Section 3.3 of the
spec is every rule about that, and this module is the arithmetic and the two decisions left to a
forecast once the bills area has said which dates count
(`spendle.bills.application.forecast`):

- **Which period a date falls in** is the month it falls due in, or — when it is past and still
  unpaid — the month the household is in (`FCT-R11`). That is the rule's whole work: `FCT-R05` keeps
  a past month out of a forecast, so an occurrence that has gone by and been paid nothing would
  otherwise be dropped by the first reading and is kept by the second. It is counted in the *current
  month* rather than in its own, which is what stops an overdue bill vanishing from the picture
  (`SPD-R25`) and what makes a date from before the horizon show up in its first period.
- **What the answer carries** is the figure and the dates behind it (`FCT-R13`), as one record per
  period of the horizon (`FCT-R01`, `FCT-R26`). A period nobody owes anything in is a nought with no
  evidence rather than an absence, and the total is the sum of the amounts carried, so the two
  cannot disagree (`SPD-R36`).

**Nothing is stored, and nothing is rounded.** Every amount is whole minor units by then
(`SPD-R01`) and the sum is a sum of integers (`spendle.shared.domain.money.sum_money`), so
`FCT-R23`'s "the parts always sum exactly to the whole" is a property of the arithmetic rather than
something checked afterwards.

**Two rules of section 3.3 are deliberately not here.** `FCT-R12`'s accepted price is not a rule
this module applies: the amount a date counts at is the one the bills area wrote on it (`BIL-R35`
writes the open rows and leaves the settled ones as they are), so a figure taken from the bill
rather than from the date would be wrong about both. `FCT-R14`'s scope is not applied here either —
the dates arrive already scoped: which accounts a member may read is `ACC-R09` with `ACC-R11`,
and is made where those rules are read.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date

from spendle.forecast.domain.figures import Kind
from spendle.forecast.domain.horizon import Horizon
from spendle.shared.domain.commitments import CommittedOccurrence
from spendle.shared.domain.money import Money, sum_money
from spendle.shared.domain.timezone import YearMonth


@dataclass(frozen=True)
class CommittedAmount:
    """`FCT-R08`, `FCT-R13`: one period of the horizon, what it commits and the dates behind it.

    The occurrences are a tuple rather than a list for the reason `Horizon`'s periods are: the order
    a figure — and the evidence for it — is read in is fixed, so two reads of one month are the same
    answer in every part (`FCT-R22`). They are in the order the dates are read in: the day first,
    then the bill's description and its id, which is the order `committed.html` draws them in.
    """

    month: YearMonth
    amount: Money
    occurrences: tuple[CommittedOccurrence, ...]

    @property
    def kind(self) -> Kind:
        """`FCT-R13`: the money a bill commits, named rather than left to be inferred."""
        return Kind.COMMITTED


def the_month_a_date_counts_in(
    occurrence: CommittedOccurrence, *, reference_month: YearMonth, today: date
) -> YearMonth:
    """`FCT-R08`, `FCT-R11`: which period this date's amount is counted in.

    Its own month, unless it has gone by and nobody has paid it — then the month the household is
    in. The day itself is not past: a date falling due today is one a payment may still pay
    (`BIL-R16`, `spendle.bills.domain.occurrences.is_in_the_past`), and one `BIL-R29` calls due soon
    rather than overdue.
    """
    if occurrence.due_date < today:
        return reference_month
    return YearMonth.from_date(occurrence.due_date)


def the_committed_amounts(
    *, occurrences: Sequence[CommittedOccurrence], horizon: Horizon, today: date
) -> tuple[CommittedAmount, ...]:
    """`FCT-R08`, `FCT-R13`: what each period of the horizon commits, and nothing else.

    One record per period, in the horizon's own order (`FCT-R01`), each the sum of the dates that
    count in it. A date falling after the horizon's last month is in none of them — a forecast
    covers four months (`FCT-R01`), and a figure for a fifth would be a claim the spec does not make
    — while a date from before the horizon is in the first of them, because `FCT-R11` counts an
    overdue one in the current month rather than dropping it.
    """
    counted: dict[YearMonth, list[CommittedOccurrence]] = {month: [] for month in horizon.months}
    for one in occurrences:
        month = the_month_a_date_counts_in(
            one, reference_month=horizon.reference_month, today=today
        )
        if month in counted:
            counted[month].append(one)
    periods: list[CommittedAmount] = []
    for month in horizon.months:
        held = _the_order_they_are_read_in(counted[month])
        periods.append(
            CommittedAmount(
                month=month,
                amount=sum_money(one.amount for one in held),
                occurrences=tuple(held),
            )
        )
    return tuple(periods)


def _the_order_they_are_read_in(
    held: Iterable[CommittedOccurrence],
) -> list[CommittedOccurrence]:
    """The order a period's dates are read in, written once so two reads cannot differ (`FCT-R22`).

    The day first, which is the order the figure is about; then the bill's description and its id,
    then the date's own id — the tie-breaks the upcoming list uses (`the_upcoming_list`), so a date
    read here and a date read on the bills screen come in the same place.
    """
    return sorted(
        held, key=lambda one: (one.due_date, one.description, one.bill_id, one.occurrence_id)
    )
