"""The values two areas both speak: how a category came to be set, and a transaction as each
reader sees one.

`CAT-R36`, `CAT-R20`, `CAT-R24`, `CAT-R29`.

**How a category came to be set** is a fact about a transaction, and `CAT-R17` and `CAT-R22`
turn on telling a category a member set from one a rule set. The fact is a column of
`transactions`, which the accounts area owns (`ACC-R18`), and it is the categories area that
reads it to decide what an application of a rule may change (`CAT-R20`) — so the value lives
here, where both can name it, exactly as `Viewer` does for the identity area's role (`PLAN.md`
section 3).

**A transaction as the rules area reads one** is the other half: the rows an application runs
over, handed to the categories area by an adapter of the accounts area, because that is whose
table they are. It crosses a port as a record rather than as a handful of values because a
rule's decision needs eight of them, and both areas can name a type that is neither's.

**A transaction as the review queue reads one** is the third, and it is here for the same
reason: `CAT-R24`'s queue is the categories area's, and the query that selects its rows is the
accounts area's adapter's — so the record those rows come back as is one both areas can name,
and neither reaches into the other's layers to get it (`tests/unit/test_layering.py`).
`WaitingNarrowing` is here beside it and for the same reason, since D39: what a request narrowed the
queue to (`CAT-R39`) is a value both areas speak, because the narrowing is the categories area's
reading of a request and the conditions it becomes are the accounts area's query's.

**A transaction a month's figure is made of** is the fourth, and it is the first two of those
reasons again: `CAT-R29`'s totals are the categories area's, the rows are the accounts area's,
the rule that says which rows a figure counts is that area's own (`ACC-R23`, `ACC-R28`), and
what crosses the port is the three facts the arithmetic needs. A row that is out of every
figure never crosses it, which is why nothing here carries a flag about it.

**A transaction the insights rules read** is the fifth, and it is that record with the three
facts a finding needs. `INS-R17`'s evidence is "the month's transactions in that category" and
`INS-R02` makes every row a finding rests on resolvable and readable, so what crosses to that
area is the same counted row the totals are made of, carrying its id, the day it was posted
and how it is named — which is what a member reads on the evidence page, and what
`CountedTransaction` alone cannot say.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from spendle.shared.domain.money import Money


class CategorySource(StrEnum):
    """`CAT-R36`: how a transaction's category came to be set, or nothing at all.

    `MEMBER` and `RULE` come with a category and `REVIEWED` comes without one, which the
    schema holds as well (`0012`). `REVIEWED` is the state `CAT-R27` gives a member who leaves
    a transaction uncategorized on purpose: it is what stops a rule filling that row in, now
    or on the next sync.
    """

    #: `ACC-R22`: a member set or changed it, which no rule may overwrite (`CAT-R17`, `CAT-R22`).
    MEMBER = "MEMBER"
    #: `CAT-R16`, `CAT-R20`: a rule gave it, at the moment the row was made or by an application.
    RULE = "RULE"
    #: `CAT-R27`: a member said, on purpose, that this row is to stay uncategorized.
    REVIEWED = "REVIEWED"


@dataclass(frozen=True)
class CategorisableRow:
    """`CAT-R20`, `CAT-R23`: one transaction as an application of a rule reads it.

    The four facts a rule's conditions are about are here (the account, the description, the
    payee and the amount, which `CAT-R13` names), plus the three the decision needs: the
    category the row carries, how it came to carry it (`CAT-R36`), and whether the row is
    split, which is what makes it one no category may be set on (`ACC-R31`, `ACC-R33`).
    """

    transaction_id: str
    account_id: str
    description: str
    amount_minor: int
    payee: str | None = None
    category_id: str | None = None
    category_source: CategorySource | None = None
    split_part_count: int = 0

    @property
    def a_member_set_it(self) -> bool:
        """`CAT-R17`, `CAT-R22`: the row carries a category a member's own act put there."""
        return self.category_source is CategorySource.MEMBER

    @property
    def carries_a_split(self) -> bool:
        """`ACC-R31`, `ACC-R33`: the row's value is in its parts, so it takes no category."""
        return self.split_part_count > 0


@dataclass(frozen=True)
class WaitingTransaction:
    """`CAT-R24`: one transaction waiting for a category, as the review queue reads it.

    The facts a row of the queue is drawn from: the household's own calendar day (`SPD-R06`),
    what the transaction says it was, the account it sits in as a member reads its name, the
    amount in minor units (`SPD-R01`), and where the row came from — the last of them the
    accounts area's own enum (`ACC-R18`), so what crosses the port is the text the row stores.
    """

    transaction_id: str
    posted_date: date
    description: str
    account_id: str
    account_name: str
    amount_minor: int
    origin: str


@dataclass(frozen=True)
class WaitingNarrowing:
    """`CAT-R39`: what a request narrowed the queue to, as the accounts area's query reads it.

    The five narrowings `ACC-R36` gives the transaction list, said of a row that carries no
    category: a text found in the description, the payee or the note, an account, a source, a range
    of posted dates and a range of amounts. They cross the port as values rather than as words — a
    date is a date and an amount is its own minor units (`SPD-R04`, `SPD-R01`) — so the query
    applies conditions rather than interpreting a request.

    The two the queue does not offer are absent on purpose: the list's month, which exists for
    `ACC-R38`'s total, and a category, because every row of the queue is a row that carries none.
    """

    text: str | None = None
    account_id: str | None = None
    #: `ACC-R18`, `SPD-R16`: the origin the row records, as the text the row stores.
    origin: str | None = None
    from_date: date | None = None
    to_date: date | None = None
    amount_from: Money | None = None
    amount_to: Money | None = None


@dataclass(frozen=True)
class CountedPart:
    """`ACC-R31`, `CAT-R29`: one part of a split, as a month's figure counts it."""

    category_id: str
    amount_minor: int


@dataclass(frozen=True)
class CountedTransaction:
    """`CAT-R29`: one transaction a month's figures are made of, as this area reads it.

    The three facts the arithmetic needs: the category it carries — nothing when it carries
    none, which is `CAT-R33`'s uncategorized money — its amount in minor units (`SPD-R01`),
    and the parts it is split into, which is what `CAT-R29`'s "a split counted by its parts"
    turns on. A row with parts carries no category of its own (`ACC-R33`), so the two never
    both say something.

    Which rows arrive at all is `ACC-R23`'s and `ACC-R28`'s decision, taken by the accounts
    area that owns the rule before a row crosses the port: a row whose delete is in force, a
    row marked "leave out of reports" and either half of a transfer never cross it. Nothing
    here carries a flag saying so, because a reader of this record has nothing left to decide
    about it.
    """

    category_id: str | None
    amount_minor: int
    parts: tuple[CountedPart, ...] = ()


@dataclass(frozen=True)
class SiftedTransaction:
    """`INS-R17`, `INS-R20`: one transaction the insights rules read, as this area read it.

    The row `CountedTransaction` is made of, with the three facts a finding needs: its id and
    the day it was posted, so an evidence row resolves to the transaction it names
    (`INS-R02`), and how it is named to a member, which is its description (`ACC-R18`).

    Which rows arrive at all is decided before one crosses — `counted_in_figures` of
    `spendle.accounts.domain.reporting`, which is `INS-R21`'s three exclusions read where they
    live: a row whose delete is in force (`ACC-R20`), a row marked "leave out of reports"
    (`ACC-R23`) and either half of a transfer (`ACC-R28`). A reader of this record has nothing
    left to decide.
    """

    transaction_id: str
    posted_date: date
    #: `ACC-R18`: the row's description, which is what a member reads and a sentence names.
    description: str
    #: `SPD-R01`: the amount, signed the way every amount is.
    amount_minor: int
    #: `CAT-R33`: the category the row carries, nothing when it carries none.
    category_id: str | None = None
    #: `ACC-R33`, `INS-R17`: the parts a split row's value is in, which name their own categories.
    parts: tuple[CountedPart, ...] = ()
