"""The three kinds a forecast's figures come in: `FCT-R13`, `FCT-R20`, `FCT-R26`.

A forecast is made of four kinds of figure and three of them are *kinds*: the money that has already
moved, the money a bill commits, and the money modelled from the household's own history. Section 2
of the spec names them — actual, committed and projected — one rule asks each of them to be labelled
as what it is (`FCT-R13`, `FCT-R20`), and `SPD-R22` is behind both: the three are never added
together silently, so a reader is always told which one a figure is.

**The three are the spec's list, complete rather than partial.** An amount is one of three things,
so an enum of three is the whole set rather than a guess at what a later slice might need — the
reading `Role`'s three and `BillKind`'s two are written with. Slice 6.3 reads `COMMITTED`; slice 6.4
reads `PROJECTED`; and 6.5's period record carries all three side by side (`FCT-R26`).
"""

from __future__ import annotations

from enum import StrEnum


class Kind(StrEnum):
    """`FCT-R13`, `FCT-R20`: which of the three kinds of figure an amount is."""

    ACTUAL = "ACTUAL"
    COMMITTED = "COMMITTED"
    PROJECTED = "PROJECTED"
