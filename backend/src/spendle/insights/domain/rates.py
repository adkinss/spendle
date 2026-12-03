"""What an amount is over a month, and how a cadence makes one: `INS-R04`, `INS-R15`, `INS-R18`.

`INS-R04` makes an estimate a whole number of minor units *a month*, and the rules of `007` section
3.3 hold amounts that are not a month's own: `INS-R15`'s price difference is scaled from the bill's
cadence, and `INS-R16` and `INS-R19` each state a bill's or a candidate's own amount. So the one
arithmetic they share is written here once rather than three times over.

**A cadence is read as how many times a year it falls due**, which is the fact the arithmetic needs
and one a rule can be handed without naming another area's vocabulary (`PLAN.md` section 3):
`times_a_year` is 12 for a monthly bill, 4 for a quarterly one, 26 and 52 for a fortnightly and a
weekly one. Turning the bills area's own cadence into that number is the read's business, where a
bill is read, so no rule reaches into another area for it.

**The rounding is `SPD-R02`'s**: a month's worth of an amount is a whole number of minor units, the
half rounded away from zero, which is the rounding a parsed amount gets — and a figure a member
reads rather than a fraction kept anywhere.
"""

from __future__ import annotations

MONTHS_IN_A_YEAR = 12


def the_monthly_amount(*, amount_minor: int, times_a_year: int) -> int:
    """`INS-R15`, `INS-R04`: what an amount of a cadence comes to in one month, whole minor units.

    A yearly total is `amount_minor * times_a_year`, and a month is a twelfth of it, rounded half
    away from zero so the answer is a figure a member reads (`SPD-R02`). The sign travels with the
    amount, because a rate of spending is spending (`SPD-R01`).

    A cadence falls due at least once a year, so a caller with a count of nought has a bug rather
    than an amount: a one-off bill has no cadence at all and is skipped before it reaches here
    (`INS-R15`).
    """
    if times_a_year < 1:
        raise ValueError("a cadence falls due at least once a year (INS-R15)")
    a_year = amount_minor * times_a_year
    rounded = (abs(a_year) + MONTHS_IN_A_YEAR // 2) // MONTHS_IN_A_YEAR
    return -rounded if a_year < 0 else rounded
