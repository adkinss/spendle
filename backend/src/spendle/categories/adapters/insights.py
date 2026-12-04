"""The categories area's side of the insights read: `INS-R17`, `CAT-R02`.

The insights area declares the port
(`spendle.insights.application.ports.TheCategoriesOfTheHousehold`) and the categories are
this area's rows, so this is where the two are joined — the same arrangement as
`spendle.categories.adapters.defaults` beside it, and for the same reason: no area reaches
into another's layers (`PLAN.md` section 3), so a crossing is a small adapter in the area
that owns the reading.

**What crosses is pairs of plain strings.** The id each transaction carries (`CAT-R33`) and
the name a member reads (`CAT-R02`) are both already named by both areas, so nothing here
hands the insights area a record of this area's domain, and nothing in this area imports the
area that asks. A rename needs no special answer: the pairs are read when a run runs, so they
carry the names the household has then.

**The household's whole list crosses, not only the categories a rule is about.** Which
categories have spending is the accounts area's answer about its own rows, so this read does
not decide it; a category whose name is here is one a finding can name.
"""

from __future__ import annotations

from spendle.categories.application.ports import Database


class TheCategoriesForTheInsights:
    """`INS-R17`: the household's categories, as `(id, name)` for each of them."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def all_of_household(self, *, household_id: str) -> tuple[tuple[str, str], ...]:
        """`CAT-R02`, `CAT-R11`: every category this household holds, in the area's order.

        One transaction for the one reading (`SPD-R26`), and the household is part of the
        lookup rather than a filter afterwards (`CAT-R11`), so another household's categories
        are never loaded. The order is the repository's own — by name and then id — so one
        household answers in one order whoever asks (`SPD-R36`).
        """
        async with self._database.repositories() as repositories:
            held = await repositories.categories.all_of_household(household_id)
        return tuple((one.id, one.name) for one in held)
