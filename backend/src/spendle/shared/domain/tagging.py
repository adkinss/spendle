"""One tag as a transaction's own screen is told about it: `TAG-R04`, `TAG-R09`, `TAG-R17`.

The tags area owns a tag and the accounts area owns the transaction it is put on, and the two speak
about one tag between them — so what crosses is this record, which both areas can name, for the
reason `spendle.shared.domain.matching` holds the row a bill's match is read from (`PLAN.md` section
3). Neither area reaches into the other's layers for it.

**Three facts, and the scope is deliberately not one of them.** `TAG-R04` draws a tag as its name
and its colour together, and `TAG-R09`'s pills are exactly that: an id a request names the tag by, a
name a member reads, and the colour it is drawn in. The scope — the category a tag is tied to — is
what decides whether a tag may be on a transaction at all (`TAG-R11`, `TAG-R15`), and that decision
is the tags area's own rule, applied by that area behind the port the accounts area declares. A
record that carried the scope would invite a second reading of the rule in the area that does not
own it, which is the thing this boundary exists to prevent.
"""

from __future__ import annotations

from dataclasses import dataclass

#: `TAG-R10`, `TAG-R23`: the trail's own name for the act of putting one tag on one transaction
#: (`IDN-R51`). It is declared here because **two areas record that act** — the editor's own add,
#: which is the accounts area's act, and the review queue's press, which is the categories area's
#: — and the trail must hold one name for one act rather than two a later reader cannot tell apart.
TRANSACTION_TAG_ADDED_KIND = "transaction_tag_added"


@dataclass(frozen=True)
class CarriedTag:
    """`TAG-R04`, `TAG-R09`: one tag a transaction carries, as the editor draws one."""

    id: str
    #: `TAG-R02`: the name a member reads, which is what the pill says and what the (x) names.
    name: str
    #: `TAG-R03`: the palette slot the tag is drawn in. A colour alone never names a tag
    #: (`SPD-R34`), so this is never shown without the name beside it.
    color: str


@dataclass(frozen=True)
class RefusedTag:
    """`TAG-R09`, `TAG-R11`: one tag a row may not take, and the code and sentence that say why.

    **A refusal rather than an exception, because it crosses a port.** The rules that refuse a tag —
    a tag of another household, one tied to another category, the twenty-first on a row — are the
    tags area's own, and the act that meets the refusal is the categories area's, which owns no
    error of that area's to catch (`PLAN.md` section 3). So the refusal travels as this record, and
    the caller raises its own error with the code and the sentence inside it.
    """

    code: str
    message: str
