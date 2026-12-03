"""One transaction as matching a payment reads it: `BIL-R22`.

Matching is the bills area's and the rows it runs over are the accounts area's `transactions`
table — so the record those rows come back as is one both areas can name, and neither reaches into
the other's layers for it (`PLAN.md` section 3), exactly as `spendle.shared.domain.recurrence` is
for detection and `spendle.shared.domain.categorisation` is for the categories area's readers.

Four facts, and each is one clause of `BIL-R22`. The **account** is the first condition; the
**date** and the **amount** are what its window and its tolerance are read against; and the
**description** is the text the bill's match text is looked for in. It crosses as the row's own
words rather than as `ACC-R24`'s form of them, because the form is the *comparison*'s and
`BIL-R22`'s comparison belongs to the bills area:
`spendle.bills.domain.matching.the_merchant_form` reads both sides, so a row that came from a
bank, from a file or from a member's own typing is compared the same way, and neither this module
nor an adapter has to hold a second reading of `ACC-R24`. The amount is minor units rather than a
`Money`, as it is for every row that crosses an area's boundary: what crosses is plain values, and
a sign is one of them.

The one flag is `BIL-R22`'s last condition: `ACC-R23`'s "leave out of reports" is a column of the
row, so the row carries it rather than the rule reading it from somewhere else. A payee is
deliberately **not** here: `BIL-R22` names the transaction's merchant or description, and the
merchant `ACC-R24` defines is the description's own form rather than a second text.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class MatchableRow:
    """`BIL-R22`: one transaction, as the six conditions of a match are read from it."""

    transaction_id: str
    account_id: str
    posted_date: date
    amount_minor: int
    #: `BIL-R22`: what the row says it was — the merchant or description a bill's match text is
    #: looked for in, as its own source wrote it.
    description: str
    #: `BIL-R22`, `ACC-R23`: a member marked it "leave out of reports", so it pays nothing.
    left_out_of_reports: bool = False
