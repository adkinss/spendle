"""What a narration reads from the areas that own the figures: `LLM-R12`, `LLM-R13`, `D30`.

A payload is built from summary figures and from nothing else, and two of its four lists are figures
no other reader of this application asks for: a confirmed bill as its category, its amount and its
due date, and an open insight as its rule, its severity and the amounts its sentence prints. The
records are here, where both areas can name them, for the reason `spendle.shared.domain.upcoming`
and `spendle.shared.domain.above_usual` are: the bills area and the insights area own the rows, the
narration area owns the body, and no area reaches into another's layers for either (`PLAN.md`
section 3).

**Nothing here is the text `LLM-R13` forbids.** A bill's name is prefilled from the merchant
(`BIL-R14`, `ACC-R24`) and two of `007`'s rules open their sentence with that same merchant, so a
bill crosses as its category and an insight as its rule and its figures — never as a description, a
payee, a sentence or an id. That is `D30`, and it is why these records are shaped the way they are
rather than carrying the records the screens read.

**And a category crosses as its name, never as the id a row is keyed by.** `LLM-R13` forbids an
internal id in the body, so the area that owns a bill's category reads the name for it
(`spendle.categories.adapters.narration`) and this record carries what a person reads.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from spendle.shared.domain.money import Money


@dataclass(frozen=True)
class BillForASummary:
    """`LLM-R12`, `D30`: one of a household's confirmed bills, as a payload carries it."""

    #: `BIL-R10`, `CAT-R02`: the category the bill sits on, by the name a member reads — nothing
    #: when the bill names no category, which `D30` sends as nothing rather than as its own text.
    category: str | None
    #: `SPD-R01`, `BIL-R10`: what the bill expects, signed the way every amount is.
    amount: Money
    #: `BIL-R10`, `BIL-R16`: the date the bill falls due on next.
    due: date


@dataclass(frozen=True)
class InsightForASummary:
    """`LLM-R12`, `D30`: one open insight, as a payload carries it."""

    #: `INS-R01`, `INS-R06`: the rule that raised it, as the word the vocabulary uses.
    rule: str
    #: `INS-R01`: how serious it is, as the word the vocabulary uses.
    severity: str
    #: `INS-R03`, `LLM-R12`: the amounts the insight's own sentence prints, in the order it prints
    #: them — the figures a summary may name, and the whole of what a narration may name for this
    #: insight (`LLM-R19`). They are magnitudes, because `INS-R03` prints a figure as what was
    #: spent rather than as a minus.
    figures: tuple[Money, ...]
