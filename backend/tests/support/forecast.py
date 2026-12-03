"""Support for the forecast area's tests: the acts of `006`, over a real application.

A forecast has no route until the screens arrive (slice 6.6), so a test drives its acts rather than
a path — and the acts are assembled here exactly as `entrypoints/api.py` will assemble them. Nothing
is doubled: the store, the rules and the scope are the real ones, reached through the categories
area's own wired database, because `FCT-R06` makes a forecast's actual figures *the category
totals* that area computes (`CAT-R34`, `SPD-R36`). What the port is satisfied by is the categories
area's own adapter for it, so the wiring here and the wiring in production are the same arrangement.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime

from spendle.categories.adapters.forecast import MonthTotalsForTheForecast
from spendle.forecast.application.actual import ReadActualFigures
from tests.support import categories
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

#: The instant these tests read a forecast at unless they say otherwise: the phase's own fixed clock
#: (`FCT-S01`), midnight UTC on 15 November 2026, which is the evening of the 14th where the
#: household is (`FCT-S02`).
NOW = datetime(2026, 11, 15, 0, 0, tzinfo=UTC)


@dataclass(frozen=True)
class Acts:
    """The area's acts over one application, which is what a test drives instead of a route."""

    read_actual: ReadActualFigures


@asynccontextmanager
async def acts_on(database: TestDatabase, *, now: datetime = NOW) -> AsyncIterator[Acts]:
    """The acts of this area, over the categories area's own wired database (`PLAN.md` §3).

    The month's figures are the categories area's answer (`CAT-R29`, `CAT-R31`) and this area reads
    them rather than writing a second arithmetic, so the port is satisfied by that area's own
    adapter for it — handed in here the way the composition root hands it in, over a real database
    and with the viewer's own scope deciding which accounts the figures cover (`FCT-R14`).
    """
    async with categories.acts_on(database, now=now) as category_acts:
        yield Acts(
            read_actual=ReadActualFigures(
                clock=FixedClock(now),
                month_totals=MonthTotalsForTheForecast(totals=category_acts.read_totals),
            )
        )
