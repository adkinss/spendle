"""The household's categories as names, crossed from the narration area: `CAT-R11`, `LLM-R12`.

The narration area declares `spendle.narration.application.ports.TheCategoryNames`, and the names
are this area's own column (`CAT-R02`), so this area's adapter is what the composition root hands it
— the same arrangement as `spendle.categories.adapters.forecast` and
`spendle.categories.adapters.income`, and it is a class around this area's own read rather than a
statement of its own: there is nothing to query that `ReadCategories` does not already answer.

**Why a payload needs them.** `LLM-R12` sends a bill's category and `LLM-R13` forbids an internal
id, so what crosses to the body is the name a member reads rather than the id the row is keyed by —
and the set a member's own screens are drawn from is where that name comes from (`CAT-R11`). A
category belongs to the household and to nobody inside it, which is why the read takes a viewer and
narrows nothing.
"""

from __future__ import annotations

from collections.abc import Mapping

from spendle.categories.application.categories import ReadCategories
from spendle.shared.domain.viewer import Viewer


class CategoryNamesForTheNarration:
    """`CAT-R11`, `LLM-R12`: the household's categories, keyed by the id a bill names one by."""

    def __init__(self, *, categories: ReadCategories) -> None:
        self._categories = categories

    async def names_of(self, *, viewer: Viewer) -> Mapping[str, str]:
        """`CAT-R02`: every category's own name, under the id a row carries for it."""
        return {one.id: one.name for one in await self._categories(viewer=viewer)}
