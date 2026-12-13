"""The pieces one PayPal window is read in (`PPL-R08`), and the halving of a piece too large.

PayPal's transactions search answers at most 31 days per request — "The maximum supported range is
31 days" (`docs/research/paypal.md` section 1) — so a sync asks for the window of `SYN-R23` and
cuts it into consecutive pieces of at most `MAX_PIECE_DAYS`, which together cover the window
exactly, with no gap and no overlap. The window's own boundaries are the household's midnights
(`SYN-R23`), so the pieces' boundaries are too; a piece is `since` inclusive and `until` exclusive,
exactly as the window is.

**A piece PayPal refuses is halved** (`PPL-R11`). PayPal answers a range that holds too much with
`400 RESULTSET_TOO_LARGE`, and the way out is to ask for less: `halved` splits a piece at the middle
of its whole days, and a piece of a single day cannot be split further, so a refusal there is the
run's own failure rather than another halving. The split is at a whole day rather than at an
instant, so every piece stays on the household's own midnight boundaries and a halving never asks
for a fraction of a day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from spendle.sync.domain.window import Window

#: `PPL-R08`: the widest range PayPal answers, and so the widest piece a sync asks for.
MAX_PIECE_DAYS = 31


@dataclass(frozen=True)
class Piece:
    """`PPL-R08`: one request's range, `since` inclusive and `until` exclusive."""

    since: datetime
    until: datetime

    def days(self) -> int:
        """How many whole days this piece spans, which is what `halved` splits."""
        return (self.until - self.since) // timedelta(days=1)


def pieces_of(window: Window) -> tuple[Piece, ...]:
    """`PPL-R08`: the window cut into consecutive pieces of at most 31 days.

    The pieces cover the window exactly: the first begins where the window does, the last ends where
    it does, and each one begins where the one before it ended, so there is no gap and no overlap. A
    window narrower than 31 days is one piece, which is the common case of a sync after the first.
    """
    pieces: list[Piece] = []
    start = window.since
    while start < window.until:
        end = min(start + timedelta(days=MAX_PIECE_DAYS), window.until)
        pieces.append(Piece(since=start, until=end))
        start = end
    return tuple(pieces)


def halved(piece: Piece) -> tuple[Piece, Piece] | None:
    """`PPL-R11`: a piece split at the middle of its whole days, or nothing for a single day.

    `None` is the floor the rule names: "down to a piece of one day", so a piece that is already one
    day wide is not split again, and a refusal of it fails the run rather than halving for ever. The
    split is at a whole day — half of an odd count rounded down for the first half — so every piece
    stays on the household's own midnight boundaries.
    """
    days = piece.days()
    if days < 2:
        return None
    middle = piece.since + timedelta(days=days // 2)
    return Piece(since=piece.since, until=middle), Piece(since=middle, until=piece.until)
