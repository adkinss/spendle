"""A transaction: `ACC-R18`'s record, and the origin that decides which edits are refused.

`ACC-R18` lists every fact a transaction has, and the column the origin becomes allows only three
words, so the origin is held here from the schema's slice (2.2) and the record joins it in 2.3: the
read of one account's transactions is `ACC-R12`'s, and answering it needs the shape. The rules that
make and change one — `ACC-R19` to `ACC-R26` — arrive with the slices that write them: manual entry
in 2.4, import in 2.8, the sync in Phase 3.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from spendle.shared.domain.money import Money


class Origin(StrEnum):
    """`ACC-R18`, `SPD-R16`: how a transaction came to exist, which is what its edits turn on.

    `ACC-R21` protects a `SYNC` or `IMPORT` row's date, amount, description and source id, so
    this is also the fact that decides which changes are refused.
    """

    MANUAL = "MANUAL"
    IMPORT = "IMPORT"
    SYNC = "SYNC"


@dataclass(frozen=True)
class Transaction:
    """`ACC-R18`: a transaction, with exactly the facts the requirement lists.

    The deleted marker is on the record rather than a separate list because `ACC-R20`'s delete is
    reversible: the row stays, the marker is what takes it out of the list and out of the balance,
    and setting it back is the undo. It is not the same as `ACC-R23`'s flag, which leaves the row in
    both the list and the balance and takes it out of the figures for income and spending.
    """

    id: str
    household_id: str
    account_id: str
    posted_date: date
    amount: Money
    description: str
    origin: Origin
    created_at: datetime
    payee: str | None = None
    note: str | None = None
    category_id: str | None = None
    source_id: str | None = None
    fingerprint: str | None = None
    excluded_from_reports: bool = False
    deleted_at: datetime | None = None

    @property
    def is_deleted(self) -> bool:
        """`ACC-R20`, `ACC-R28`: whether this row's delete is still in force."""
        return self.deleted_at is not None
