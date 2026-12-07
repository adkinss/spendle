"""Paging: one shape for every list an endpoint returns.

The sizes a read offers are passed in rather than decided here (`ACC-R35`, `ACC-R57`): this module
keeps the shape and the parsing, and each read names its own numbers (`000` section 7).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from spendle.shared.domain.errors import UnknownPageSize, ValidationFailed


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


def parse_page_size(asked: int | None, *, offered: Sequence[int], default: int) -> int:
    """The size a request asked its page to be read at (`ACC-R35`, `ACC-R57`).

    Both numbers are the read's own: which sizes it answers at, and which one a request that names
    none is answered at. A size the read does not offer is refused rather than answered at another
    size, because the wrong window is worse than a refusal — a member reading page 3 of a list they
    did not ask for would have no way to tell.
    """
    if asked is None:
        return default
    if asked not in offered:
        raise UnknownPageSize(asked, offered=offered)
    return asked


def offset_for(page: int, per_page: int) -> int:
    """`ACC-R35`, `CAT-R38`: the row a page starts at, counting from none for the first.

    The arithmetic two paged reads share — a transaction list's and the review queue's — so that a
    page is the same window whichever table it is a page of.
    """
    return (page - 1) * per_page


def pages_for(*, total: int, per_page: int) -> int:
    """`ACC-R36`, `CAT-R38`: how many pages the matches take, which is none when nothing matches."""
    if total <= 0:
        return 0
    return (total + per_page - 1) // per_page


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
