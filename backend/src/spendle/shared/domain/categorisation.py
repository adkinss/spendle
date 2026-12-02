"""Three values two areas both speak: how a category came to be set, and a transaction as read.

`CAT-R36`, `CAT-R20`.

**How a category came to be set** is a fact about a transaction, and `CAT-R17` and `CAT-R22` turn on
telling a category a member set from one a rule set. The fact is a column of `transactions`, which
the accounts area owns (`ACC-R18`), and it is the categories area that reads it to decide what an
application of a rule may change (`CAT-R20`) — so the value lives here, where both can name it,
exactly as `Viewer` does for the identity area's role (`PLAN.md` section 3).

**A transaction as the rules area reads one** is the other half: the rows an application runs over,
handed to the categories area by an adapter of the accounts area, because that is whose table they
are. It crosses a port as a record rather than as a handful of values because a rule's decision
needs eight of them, and both areas can name a type that is neither's.

**A transaction as the review queue reads one** is the third, and it is here for the same reason:
`CAT-R24`'s queue is the categories area's, and the query that selects its rows is the accounts
area's adapter's — so the record those rows come back as is one both areas can name, and neither
reaches into the other's layers to get it (`tests/unit/test_layering.py`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class CategorySource(StrEnum):
    """`CAT-R36`: how a transaction's category came to be set, or nothing at all.

    `MEMBER` and `RULE` come with a category and `REVIEWED` comes without one, which the schema
    holds as well (`0012`). `REVIEWED` is the state `CAT-R27` gives a member who leaves a
    transaction uncategorized on purpose: it is what stops a rule filling that row in, now or on the
    next sync.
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

    The four facts a rule's conditions are about are here (the account, the description, the payee
    and the amount, which `CAT-R13` names), plus the three the decision needs: the category the row
    carries, how it came to carry it (`CAT-R36`), and whether the row is split, which is what makes
    it one no category may be set on (`ACC-R31`, `ACC-R33`).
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

    The facts a row of the queue is drawn from: the household's own calendar day (`SPD-R06`), what
    the transaction says it was, the account it sits in as a member reads its name, the amount in
    minor units (`SPD-R01`), and where the row came from — the last of them the accounts area's own
    enum (`ACC-R18`), so what crosses the port is the text the row stores.
    """

    transaction_id: str
    posted_date: date
    description: str
    account_id: str
    account_name: str
    amount_minor: int
    origin: str
