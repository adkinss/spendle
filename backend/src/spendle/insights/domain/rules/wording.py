"""The words two rules count with, and the months they name: `INS-R03`, `INS-R18`, `INS-R19`.

A sentence of `007` says how many times something happened and, in one case, since which
month: the approved folder reads "CLEANPRO has charged $95.00 a month **four times since
July**" and "BROADBAND was paid **twice** inside one billing window". Both are prose rather
than figures — a count is not money and `INS-R03` asks only that the *figures* a sentence
prints be its own evidence's — so the two are written here once instead of in each rule that
needs them.

**The month names are this area's own, as the forecast area's are its.**
`spendle.forecast.domain` keeps its own `MONTHS_IN_WORDS` for the wording of its prose and
says so there; a table is not a shared vocabulary but one area's way of naming a month in a
sentence, so `007` keeps its own rather than reaching into another area for it (`PLAN.md`
section 3). Rendering an instant is `SPD-R05`'s own business and is not what this is.
"""

from __future__ import annotations

from datetime import date

#: `INS-R03`: the months as a sentence writes them, January first.
MONTHS_IN_WORDS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)

#: `INS-R03`: the counts a sentence writes as words rather than as digits.
COUNTS_IN_WORDS = (
    "no",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
)


def the_count_in_words(count: int) -> str:
    """`INS-R03`: how many of something there were, in the words a measure or a sentence uses.

    Up to twelve is a word and anything beyond is the number itself, because a member reading
    "thirteen times" in a sentence is reading a figure a chart would show anyway and a long
    count spelled out is harder to weigh than the digits are.
    """
    if 0 <= count < len(COUNTS_IN_WORDS):
        return COUNTS_IN_WORDS[count]
    return str(count)


def the_times_in_words(count: int) -> str:
    """`INS-R03`, `INS-R18`, `INS-R19`: how many times something happened, as a sentence says it.

    Twice, three times, four times: the folder's two drawn sentences read "was paid **twice**
    for one bill" and "has charged $95.00 a month **four times** since July", so the one count
    English has a word of its own for gets it and every other count is the count and the word.
    """
    if count == 2:
        return "twice"
    return f"{the_count_in_words(count)} times"


def the_month_in_words(month: int) -> str:
    """`INS-R03`, `INS-R19`: one calendar month's name, January first, as a sentence writes it."""
    return MONTHS_IN_WORDS[month - 1]


#: `INS-R18`, `INS-R15`: the months as a date writes them, January first.
MONTHS_ABBREVIATED = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


def the_day_in_words(day: date) -> str:
    """`INS-R03`, `INS-R15`, `INS-R18`: one calendar day as a person reads it — "19 Nov 2026".

    A sentence used to print a date as `date.isoformat()`, which is the form a database writes
    rather than the form a person reads, and it was the worst example of the engineer's voice the
    member found on these cards on 2026-12-07. This is the same rendering the screens use for an
    instant's own day (`SPD-R05` is the instant; a bill's date is a day).
    """
    return f"{day.day} {MONTHS_ABBREVIATED[day.month - 1]} {day.year}"
