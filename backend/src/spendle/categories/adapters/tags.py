"""The household's categories as names, crossed from the tags area: `TAG-R04`, `CAT-R02`.

The tags area declares `spendle.tags.application.ports.CategoryNames`, and the names are this area's
own column (`CAT-R02`), so this area's adapter is what the composition root hands it — the same
arrangement as `spendle.categories.adapters.narration` and `spendle.categories.adapters.insights`,
and one module per area that crosses in, so a reader can see who reads this area and why. It is a
class around this area's own read rather than a statement of its own: there is nothing to query that
`ReadCategories` does not already answer.

**Why a tag needs them.** `TAG-R04` draws a tag's scope as the category it is tied to, and the
approved `settings-tags.html` shows *Dining* rather than an id, so what crosses is the name a member
reads. The same set is what the tags area's create checks its scope against: an id that is not a key
of this mapping names no category of this household. A category belongs to the household and to
nobody inside it, which is why the read takes a viewer and narrows nothing (`CAT-R11`).
"""

from __future__ import annotations

from collections.abc import Mapping

from spendle.categories.application.categories import ReadCategories
from spendle.shared.domain.viewer import Viewer


class CategoryNamesForTags:
    """`TAG-R04`, `CAT-R11`: the household's categories, keyed by the id a tag names one by."""

    def __init__(self, *, categories: ReadCategories) -> None:
        self._categories = categories

    async def names_of(self, *, viewer: Viewer) -> Mapping[str, str]:
        """`CAT-R02`: every category's own name, under the id a tag carries for it."""
        return {one.id: one.name for one in await self._categories(viewer=viewer)}
