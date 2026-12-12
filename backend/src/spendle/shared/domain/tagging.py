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


@dataclass(frozen=True)
class CarriedTag:
    """`TAG-R04`, `TAG-R09`: one tag a transaction carries, as the editor draws one."""

    id: str
    #: `TAG-R02`: the name a member reads, which is what the pill says and what the (x) names.
    name: str
    #: `TAG-R03`: the palette slot the tag is drawn in. A colour alone never names a tag
    #: (`SPD-R34`), so this is never shown without the name beside it.
    color: str
