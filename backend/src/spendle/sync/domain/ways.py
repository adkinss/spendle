"""The way a connection reads: `SYN-R58`, the second fact a connection records about itself.

A connection is made one of two ways and the way never changes: **by sync**, where Spendle asks the
source's own API on a schedule, or **by file**, where a member hands it a file the source wrote. The
way decides three things — whether the connection holds a credential at all, which act its third
button is (`SYN-R54`), and what its Edit page offers (`SYN-R57`) — and it is a fact of the row
rather than of the service, because a later service may offer both ways (`PPL-R01`) while every
SimpleFIN connection reads by sync.

**It is a vocabulary rather than a flag.** The words are here, once, so the column's own check, the
refusal a file connection's sync gets (`SYN-R54`) and the fact every read answers with are one list
rather than three that can drift apart.
"""

from __future__ import annotations

from enum import StrEnum


class Way(StrEnum):
    """`SYN-R58`: how a connection reads, and no third way in this version."""

    SYNC = "SYNC"
    FILE = "FILE"


#: `SYN-R58`: what every connection the household held before the way was recorded reads by, and
#: what every SimpleFIN connection reads by. It is also the column's default, so the migration gives
#: it to every row already stored in a single statement.
THE_ONLY_WAY_BEFORE = Way.SYNC
