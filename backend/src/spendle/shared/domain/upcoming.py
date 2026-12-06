"""One date of the next thirty days, crossed from the bills area: `BIL-R33`, `DSH-R19`.

`BIL-R33` makes the upcoming list the dates nobody has settled that fall in the next thirty days,
each
naming the bill, the amount the date expects, the date, the state and the account — and the rows are
the bills area's, so the five facts are that area's own answer (`spendle.bills.application.states.
ReadUpcoming`, which reads the state through the same `BIL-R29` every other date is shown by). What
crosses the boundary is this record, here rather than in either area because both name it, for the
reason `spendle.shared.domain.commitments` and `spendle.shared.domain.totals` are here (`PLAN.md`
section 3) — the dashboard's Upcoming Bills panel draws it (`DSH-R19`) and may not read the bills
area's domain for it.

**The account crosses as itself, and the name does not.** `BIL-R10` makes a bill's account optional
and
`Account` is the accounts area's record, so what a bill knows is an id: a screen that draws a name
reads
it from the accounts endpoint it already reads, rather than this area inventing a second lookup. A
bill
with no account answers with nothing, which is `BIL-R33`'s own case and not a hidden one.

**The state crosses as its word and its sentence.** `BIL-R29` derives the state and `BIL-R31` gives
it
the text a screen shows — *Due soon · 19 Nov 2026*'s own words — and `DSH-R10` is why the text
travels:
a screen that had to write its own sentence for a state could disagree with the Bills screen about
it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from spendle.shared.domain.money import Money


@dataclass(frozen=True)
class UpcomingBill:
    """`BIL-R33`, `DSH-R19`: one date in the next thirty days, with the bill that holds it."""

    bill_id: str
    description: str
    occurrence_id: str
    due_date: date
    amount: Money
    #: `BIL-R29`: which of the states the date is in, as the word the vocabulary uses.
    state: str
    #: `BIL-R31`: that state as the sentence a screen shows, built by the area that derives it.
    state_text: str
    #: `BIL-R10`, `BIL-R33`: the account the bill sits on, or nothing for a bill without one.
    account_id: str | None = None
    #: `BIL-R10`, `LLM-R12`: the category the bill sits on, as the row is keyed by it, or nothing
    #: for a bill without one. It is here for the narration, which sends a bill's category by its
    #: *name* and may not send an id (`LLM-R13`), so the reader of this record is what turns the id
    #: into the name — `spendle.categories.adapters.narration` answers with the household's own.
    #: The dashboard's Upcoming Bills panel draws none of it (`DSH-R19`).
    category_id: str | None = None
