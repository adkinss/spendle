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

from dataclasses import dataclass
from enum import StrEnum

from spendle.shared.domain.money import Money


class Kind(StrEnum):
    """`FCT-R13`, `FCT-R20`: which of the three kinds of figure an amount is."""

    ACTUAL = "ACTUAL"
    COMMITTED = "COMMITTED"
    PROJECTED = "PROJECTED"


@dataclass(frozen=True)
class LabelledAmount:
    """`SPD-R22`, `FCT-R13`, `FCT-R20`, `FCT-R26`: an amount with the kind of figure it is.

    The three kinds are never added together silently, which means a reader has to be told which one
    each figure is; this is that label travelling *with* the amount rather than beside it, so no
    caller can show the number and forget the kind. The period record of `FCT-R26` carries five of
    these — income and spending, each across the kinds it has — and none of them is invented here:
    every one is read off the figure it labels (`spendle.forecast.domain.forecast`).
    """

    amount: Money
    kind: Kind
