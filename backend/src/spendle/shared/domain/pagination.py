"""Paging: one shape for every list an endpoint returns.

No requirement sets a page size, so nothing here has a default to hide one: a caller passes the
window its own specification names (`000` section 7).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from spendle.shared.domain.errors import ValidationFailed


@dataclass(frozen=True)
class Page[T]:
    """A window over a longer list, with the total, so a screen can say what is left."""

    items: tuple[T, ...]
    total: int
    limit: int
    offset: int

    @property
    def has_more(self) -> bool:
        return self.offset + len(self.items) < self.total


def paginate[T](items: Sequence[T], *, limit: int, offset: int) -> Page[T]:
    """Take the window `offset` to `offset + limit` out of `items`."""
    if limit < 1:
        raise ValidationFailed(f"limit must be at least 1, not {limit}")
    if offset < 0:
        raise ValidationFailed(f"offset must not be negative, not {offset}")
    return Page(
        items=tuple(items[offset : offset + limit]),
        total=len(items),
        limit=limit,
        offset=offset,
    )
