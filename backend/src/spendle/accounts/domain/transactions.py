"""The origin of a transaction: `ACC-R18` with `SPD-R16`.
 `ACC-R18` lists every fact a transaction has; this module holds the one of them the schema must
know before any rule is written, because the column it becomes allows only three words. The
record itself, and the rules that make and change one (`ACC-R19` to `ACC-R26`), arrive with the
slices that write them: manual entry in 2.4, import in 2.8, the sync in Phase 3.
"""

from __future__ import annotations

from enum import StrEnum


class Origin(StrEnum):
    """`ACC-R18`, `SPD-R16`: how a transaction came to exist, which is what its edits turn on.
    `ACC-R21` protects a `SYNC` or `IMPORT` row's date, amount, description and source id, so
    this is also the fact that decides which changes are refused.
    """

    MANUAL = "MANUAL"
    IMPORT = "IMPORT"
    SYNC = "SYNC"
