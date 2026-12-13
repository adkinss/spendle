"""One transaction as a repeating payment is read: `BIL-R01`, `BIL-R06`, `BIL-R08`, `FCT-R32`.

Detection is the bills area's, and the rows it runs over are the accounts area's `transactions`
table — so the record those rows come back as is one both areas can name, and neither reaches into
the other's layers for it (`PLAN.md` section 3), exactly as `spendle.shared.domain.categorisation`
is for the categories area's three readers. The forecast reads the same record for the same job on
the other side of the ledger (`FCT-R32`): a household's income is a repeating payment like any
other, read by the spacing of its own dates, so the facts a group is keyed and spaced by cross here
once rather than twice.

Four facts are the whole of what detection needs. The **merchant** is the first and it is
`ACC-R24`'s normalized one — uppercased, punctuation stripped, whitespace collapsed — rather than
the raw description, so two spellings of one payee are one group (`BIL-R01`); the **account** is
the other half of that key, and the **date** and the **amount** are what a cadence and a threshold
are read from. The amount is minor units rather than a `Money`, as it is for every row that
crosses an area's boundary: what crosses is plain values, and a sign is one of them.

The flags are the ways a row is not part of a candidate at all. `BIL-R01` looks for expenses, so a
positive amount is not one; `BIL-R08` names the other three — an end of a transfer link (`ACC-R28`),
the funding of a paid-through link (`ACC-R74`) and a row a member marked "leave out of reports"
(`ACC-R23`) — and this module holds them rather than `spendle.bills.domain.detection`, because they
are columns of the row and not decisions about it. The funding and the purchase are two flags and
not one, for the reason `ACC-R74` gives: the purchase is the other end of the same link and it
*does* repeat, so a reader that left out every end of a paid-through pair would drop a row that
counts. The fourth is `BIL-R06`'s: whether the category the row carries is one of
the `INCOME` ones, which is `CAT-R01`'s kind in another area's table. The category is read as the
id it is, and the *mark* is made in the bills area's own domain
(`spendle.bills.domain.detection.with_the_income_mark`) from the ids the categories area answers
with — what `BIL-R06` excludes is a group of income, not a named category, and which ids are the
income kind's is that area's answer rather than this row's.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class RecurringRow:
    """`BIL-R01`, `BIL-R08`: one transaction as detection reads it."""

    transaction_id: str
    account_id: str
    #: `ACC-R24`: the merchant as the duplicate check normalizes one, which is what grouping uses.
    merchant: str
    posted_date: date
    amount_minor: int
    #: `ACC-R18`, `CAT-R01`: the category it carries, or nothing. It is read as an id rather than
    #: as a yes or a no because which ids are the income ones is the categories area's answer, and
    #: the mark `BIL-R06` is about is made from it in this area's own domain.
    category_id: str | None = None
    #: `BIL-R08`, `ACC-R28`: this row is an end of a transfer link, so it repeats nothing.
    part_of_a_transfer: bool = False
    #: `BIL-R08`, `ACC-R74`: this row is the funding of a paid-through pair — the row of the account
    #: that paid for a purchase in a wallet — so it repeats nothing either. The purchase is the
    #: other end of the *same* link and it does repeat, so the two ends are two facts and not one,
    #: exactly as `Transaction.is_in_transfer` and `Transaction.is_the_funding` are two facts.
    funding_of_a_paid_through_pair: bool = False
    #: `BIL-R08`, `ACC-R23`: a member marked it "leave out of reports", which takes it out of the
    #: figures for income and spending and out of detection alike.
    left_out_of_reports: bool = False
    #: `BIL-R06`: the category it carries is one of the `INCOME` kind's, so a group of these is
    #: not a bill. A row carrying no category carries no income flag either.
    categorised_as_income: bool = False
