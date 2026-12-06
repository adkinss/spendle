"""The port the narration asks a model provider through (`LLM-R06`, `LLM-R09`, `LLM-R11`), and the
five reads the payload is built from (`LLM-R12`, `LLM-R14`).

One method on the provider port, and the client in `adapters/openai.py` is its only implementation:
`LLM-R06` names a protocol rather than a service — any OpenAI-style chat completion endpoint, a
public one or a local server — so this port is what a second protocol would implement, exactly as
`BankProvider` is for the bank (`PLAN.md` §3). What crosses it is the two pieces of text that go
out and the four facts that come back (`narration.domain.exchange`), so a use case names no JSON
key, no header, no status code and no timeout: the deadline, the single retry, and the translation
of everything that can go wrong on the wire are the adapter's (`LLM-R09`, `D32`).

The key is deliberately not a parameter here. It is one of the settings of `LLM-R03`, stored
encrypted (`LLM-R08`), and it reaches the client when the client is built — by the composition root,
from the settings — so no use case ever holds it (`SYN-R11`).

**The five reads at the end are the payload's own** (`LLM-R12`, `LLM-R14`): the month's category
totals, the forecast's months and the pay period, the next thirty days, the household's category
names and the insights that are open for the member asking. Every one of them is a port for the
reason the settings' two are: the figures are other areas' rows, so this area names no table of them
and the composition root hands in the area that owns each read — the same objects the forecast route
and the dashboard's panels are handed, so a figure an Owner approves and a figure a screen draws are
one computation (`SPD-R36`).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, runtime_checkable

from spendle.narration.domain.exchange import NarrationAnswer, NarrationRequest
from spendle.narration.domain.settings import NarrationSettings
from spendle.shared.domain.forecast_figures import CashFlowFigures, MonthFigures
from spendle.shared.domain.summary import InsightForASummary
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.totals import MonthCategories
from spendle.shared.domain.upcoming import UpcomingBill
from spendle.shared.domain.viewer import Viewer


@runtime_checkable
class NarrationProvider(Protocol):
    """`LLM-R06`, `LLM-R09`: the model provider, as the application calls it: one completion."""

    async def complete(self, request: NarrationRequest) -> NarrationAnswer:
        """`LLM-R06`: one OpenAI-style call, and the narration it answered with.

        Raises `ProviderUnreachable` when the provider did not answer within the deadline or
        answered a `5xx` — after the single retry `LLM-R09` allows — `ProviderRefused` for a status
        this client does not accept, and `ProviderAnswerUnreadable` when what it answered is not a
        chat completion. The answer's text is passed on as it was written: whether it may be shown
        is `LLM-R19`'s rule, and it is the caller's.
        """
        ...


@runtime_checkable
class TheSettings(Protocol):
    """`LLM-R01` to `LLM-R05`: the household's narration settings, and the one secret among them.

    The port is the only thing that ever sees the key. `save` is handed the key a form carried and
    stores it encrypted (`LLM-R08`), `key_for` reads it back for the one call that needs it, and
    nothing here returns a ciphertext or a key to a use case that is not about to make a call, so a
    rule cannot write one down by accident (`LLM-R05`).
    """

    async def find(self, household_id: str) -> NarrationSettings | None:
        """The household's settings, or nothing when no change has written a row yet (`D31`)."""
        ...

    async def save(self, settings: NarrationSettings, *, api_key: str | None) -> None:
        """Write the settings, encrypting `api_key` when one was given (`LLM-R08`).

        `api_key` is `None` when the submission carried no key at all, which is how a form that can
        never show a saved key leaves it as it is: an empty box is not a key of no characters.
        """
        ...

    async def key_for(self, household_id: str) -> str | None:
        """`LLM-R08`: the key, decrypted, for the one call that needs it, or nothing if none is
        stored. Raises `CredentialUnreadable` when this instance cannot read what is stored.
        """
        ...


@runtime_checkable
class TheCalls(Protocol):
    """`LLM-R10`, `LLM-R24`: the record each call leaves, read as the day's count.

    One read for now, because that is what this slice's rule needs: the daily limit is enforced by
    counting the household's own day (`LLM-R10`). The write, and the record's own fields, arrive
    with the narration that leaves one in slice 10.4.
    """

    async def count_between(self, household_id: str, *, since: datetime, until: datetime) -> int:
        """`LLM-R10`: how many calls this household made between two instants.

        `since` is inclusive and `until` exclusive, and which instants those are is the caller's
        rule (`SPD-R06`): the day the limit counts is the household's own, so nothing behind this
        port decides a day boundary.
        """
        ...


@runtime_checkable
class HostAddresses(Protocol):
    """`LLM-R07`: the addresses a host resolves to, which is the only I/O the scheme rule needs.

    A port rather than a function, because resolution is I/O and a rule is not: the domain judges
    the addresses it is handed, and `spendle.narration.adapters.hosts` is what finds them.
    """

    async def addresses_of(self, host: str) -> Sequence[str]:
        """Every address `host` resolves to. Raises `BaseUrlNotResolvable` when it resolves to
        nothing, which is a refusal of what was typed rather than a failure of the call.
        """
        ...


@runtime_checkable
class Households(Protocol):
    """`SPD-R06`: the household's own time zone, which every day boundary here is read in.

    A port for the reason every port here is one: the household is the identity area's row, so this
    area names no table of it, and the composition root hands in that area's own reader.
    """

    async def time_zone_of(self, household_id: str) -> str:
        """The zone the household keeps its dates in (`IDN-R11`)."""
        ...


@runtime_checkable
class AuditTrail(Protocol):
    """The one trail every act is appended to (`IDN-R51`, `LLM-R05`). A port like the sync area's,
    and the trail is not this area's table: which writer it is, is decided where everything else is,
    the composition root.
    """

    async def record(
        self,
        *,
        id: str,
        household_id: str,
        acting_member_id: str | None,
        kind: str,
        at: datetime,
        details: Mapping[str, object],
    ) -> None:
        """Append one act, and nothing here changes or removes one (`IDN-R52`)."""
        ...


@runtime_checkable
class Repositories(Protocol):
    """Every repository one transaction hands over."""

    settings: TheSettings
    calls: TheCalls
    households: Households
    audit: AuditTrail


@runtime_checkable
class Database(Protocol):
    """The database, as a series of transactions (`SPD-R26`)."""

    def repositories(self) -> AbstractAsyncContextManager[Repositories]:
        """The repositories of one transaction, which commits when the block ends well."""
        ...


@runtime_checkable
class TheMonthCategories(Protocol):
    """`CAT-R29`, `CAT-R33`, `LLM-R12`: one month's figures, category by category.

    The narration area owns no figure (`SPD-R36`), so the month's category totals arrive from the
    area that computed them — the same read the forecast and the dashboard's panels are handed, so
    the body an Owner approves and the panel beside it cannot be two readings of one month.
    """

    async def per_category_for_month(self, *, viewer: Viewer, month: YearMonth) -> MonthCategories:
        """`CAT-R29`, `CAT-R33`: the month's figures per category, and the money no category
        holds."""
        ...


@runtime_checkable
class TheForecast(Protocol):
    """`FCT-R26`, `FCT-R33`, `FCT-R35`, `LLM-R12`: the horizon's months and the period in
    progress."""

    async def month_figures(self, *, viewer: Viewer) -> tuple[MonthFigures, ...]:
        """`FCT-R26`: every month of the horizon, each with the five figures it is made of."""
        ...

    async def cash_flow_figures(self, *, viewer: Viewer) -> CashFlowFigures:
        """`FCT-R33`, `FCT-R35`: the pay period in progress and its low point."""
        ...


@runtime_checkable
class TheUpcomingBills(Protocol):
    """`BIL-R33`, `LLM-R12`: the next thirty days, each with the category its bill sits on."""

    async def upcoming(self, *, viewer: Viewer) -> tuple[UpcomingBill, ...]:
        """`BIL-R33`: the dates nobody has settled in the next thirty days, in date order."""
        ...


@runtime_checkable
class TheCategoryNames(Protocol):
    """`CAT-R02`, `CAT-R11`, `LLM-R12`: the household's categories, by the names a member reads.

    A payload sends a bill's category as its name and never as the id the row is keyed by
    (`LLM-R13`), so the ids are turned into names here rather than by the body's builder, which
    would have to hold a second reading of the household's set to do it.
    """

    async def names_of(self, *, viewer: Viewer) -> Mapping[str, str]:
        """`CAT-R11`: every category of the household, keyed by the id a row names it by."""
        ...


@runtime_checkable
class TheOpenInsights(Protocol):
    """`INS-R12`, `INS-R23`, `LLM-R12`: the insights that are open for the member asking."""

    async def open_ones(self, *, viewer: Viewer) -> tuple[InsightForASummary, ...]:
        """`INS-R22`, `LLM-R12`: each open insight as its rule, its severity and its figures."""
        ...
