"""A date that counts as committed money, crossed from the bills area: `FCT-R08`.

`FCT-R08` makes the committed part of a period the sum of the unpaid, non-skipped occurrences of
every confirmed bill falling in it, and the occurrences are the bills area's rows: which of them
count is `BIL-R20`, `BIL-R21` and `BIL-R30`'s own reading
(`spendle.bills.domain.states.counted_as_committed`), and which of them a member may read is
`BIL-R36`'s. What is left over is a forecast's — which period a date falls in (`FCT-R11`) — so what
crosses the boundary is this record, here rather than in either area because both name it, for the
reason `spendle.shared.domain.totals` and `spendle.shared.domain.recurrence` are here
(`PLAN.md` section 3).

**The amount is the occurrence's own, not a fresh reading of the bill.** `BIL-R35` makes an accepted
price write the open rows and leave the settled ones as they are, so a figure taken from the bill
would be wrong about every date a member has already dealt with — and `FCT-R12` is what says the
figure is the expectation the date itself was written with.

**A category is here because `FCT-R15` needs one.** Slice 6.3 carried the bill, its description, the
date and the amount, and said the record would grow by the category when the rule that needed it
arrived: a projection subtracts a category's committed amount from that category's own average, so
the category a bill sits on crosses the boundary with the date. It is nothing for a bill a member
tracks without one, which is why it may be absent (`BIL-R10`).

**And an account for the same reason, one slice later.** `FCT-R34` carries one account's balance
forward a day at a time, so a bill lands in *its own* account's line on its own due date — and
`FCT-R36` is the other half of that: a bill with no account is placed in no line at all, and the
answer says how many were left out. `BIL-R01`'s account is optional, so the field is too, and the
difference between "no account" and "an account the viewer may not read" is kept: the second never
reaches this record at all, because the bills area's read is already scoped (`BIL-R36`, `FCT-R14`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from spendle.shared.domain.money import Money


@dataclass(frozen=True)
class CommittedOccurrence:
    """`FCT-R08`, `FCT-R13`: one date counted as committed money, with the bill that holds it.

    `description` is the bill's own, because that is what names a bill to a member (`BIL-R10`);
    `occurrence_id` and `due_date` are the date's, so the figure can be taken apart to the row it
    was summed from (`SPD-R22`). The amount is signed the way `SPD-R01` signs every amount, so a
    reader renders it rather than re-signing it (`SPD-R08`).
    """

    bill_id: str
    description: str
    #: `BIL-R10`, `FCT-R15`: the category the bill sits on, or nothing for a bill without one.
    category_id: str | None
    occurrence_id: str
    due_date: date
    amount: Money
    #: `BIL-R01`, `FCT-R34`: the account the money leaves, or nothing for a bill that names none —
    #: which is the case `FCT-R36` says is placed in no account's line and is counted instead.
    account_id: str | None = None
