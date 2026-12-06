"""The payload preview: the body an Owner sees before narration is turned on (slice 10.3).

`LLM-R14` makes the Owner able to see the exact payload that would be sent, `LLM-R12` makes it one
function's answer from summary figures, `LLM-R15` makes it reproducible, and `LLM-R16` puts the
instruction sent with it in the same answer. This is the act that gathers those figures: five reads,
each of the area that owns it, and one call to the builder — so the body an Owner approves and the
body a call sends in slice 10.4 are one body rather than two that agree today (`SPD-R36`).

**The figures are read in the viewer's own scope and about the viewer's own month.** `LLM-R17` makes
a narration a description of *that member's* figures, and every read here is answered that way by
the area that owns it (`ACC-R09`, `BIL-R36`, `INS-R13`) — so a preview is what this member's summary
would carry, which for an Owner is the household's own figures and for a Member is what they may
read. The month and the day come from the member's own zone (`IDN-R13`, `SPD-R06`), as the bills and
insights reads already read *the day it is*: the body is about the month the person asking is in.

**Nothing here writes, and nothing here sends.** A preview is a read: no setting moves, no call is
recorded, and no provider is reached — `LLM-R01`'s "no outbound request until an Owner turns it on"
is kept by this act being a read and by the switch being the only thing that changes it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from spendle.narration.application.ports import (
    TheCategoryNames,
    TheForecast,
    TheMonthCategories,
    TheOpenInsights,
    TheUpcomingBills,
)
from spendle.narration.domain.payload import THE_INSTRUCTION, the_fingerprint, the_payload
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.timezone import YearMonth, current_year_month, to_local
from spendle.shared.domain.viewer import Viewer


@dataclass(frozen=True)
class ThePayloadPreview:
    """`LLM-R14`, `LLM-R16`, `D34`: the body that would be sent, and what goes with it.

    `payload` is the body as text rather than as a parsed object, because it is what a call sends
    (`narration.domain.exchange`) and because `D34`'s fingerprint is the digest of that text: a
    client renders it as it stands, and the fingerprint it carries back is the digest of exactly
    what it showed.
    """

    #: `LLM-R15`: the reference date the figures were read at, where the member asking is.
    as_of: date
    #: `LLM-R12`: the month the figures are about.
    month: YearMonth
    #: `LLM-R16`: the requirements text sent to the provider beside the body.
    instruction: str
    #: `LLM-R12`, `LLM-R14`: the exact JSON body.
    payload: str

    @property
    def fingerprint(self) -> str:
        """`D34`: the body's SHA-256, which turning narration on has to carry back."""
        return the_fingerprint(self.payload)


class PreviewThePayload:
    """`LLM-R12`, `LLM-R14`: the body that would be sent, for one member."""

    def __init__(
        self,
        *,
        clock: Clock,
        categories: TheMonthCategories,
        forecast: TheForecast,
        bills: TheUpcomingBills,
        category_names: TheCategoryNames,
        insights: TheOpenInsights,
    ) -> None:
        self._clock = clock
        self._categories = categories
        self._forecast = forecast
        self._bills = bills
        self._category_names = category_names
        self._insights = insights

    async def __call__(self, *, viewer: Viewer) -> ThePayloadPreview:
        """The month this member is in, as the body that would be sent (`LLM-R14`)."""
        month = current_year_month(self._clock, viewer.time_zone)
        as_of = to_local(self._clock.now(), viewer.time_zone).date()
        figures = await self._forecast.month_figures(viewer=viewer)
        payload = the_payload(
            month=month,
            as_of=as_of,
            categories=await self._categories.per_category_for_month(viewer=viewer, month=month),
            month_figures=next((one for one in figures if one.month == month), None),
            cash_flow=await self._forecast.cash_flow_figures(viewer=viewer),
            bills=await self._bills.upcoming(viewer=viewer),
            category_names=await self._category_names.names_of(viewer=viewer),
            insights=await self._insights.open_ones(viewer=viewer),
        )
        return ThePayloadPreview(
            as_of=as_of, month=month, instruction=THE_INSTRUCTION, payload=payload
        )
