"""The narration a member asks for: `LLM-R17` to `LLM-R22`, `LLM-R24`, `LLM-R25` (slice 10.4).

One act, and the order of its steps is the order of the rules:

1. `LLM-R01` — narration that is off makes no call at all, and says so rather than sending anything.
2. `LLM-R17` — the body is built from *this member's* figures, by the preview's own act, so what a
   member reads a narration of and what an Owner approved are one body (`SPD-R36`).
3. `LLM-R18` — an identical request within twenty-four hours is answered from what is stored, and
   leaves no call record (`LLM-R25`).
4. `LLM-R10` — the household's own day's limit is asked *before* the provider is reached, so a
   request beyond it costs nothing and leaves no record. A reused answer is asked for before this,
   because a reuse makes no call and a limit is about calls.
5. `LLM-R19` — the answer is checked against the body's amounts, and one that names an amount of its
   own is discarded whole.
6. `LLM-R20`, `LLM-R24`, `LLM-R25` — what the call came to is recorded, with the reason where there
   is one, and never with the body or the narration.

**A call that fails is recorded before it is raised.** `LLM-R09` has a provider that does not answer
leave every other part of the page working, and `LLM-R24` has every call recorded with its outcome —
so the failure is written in a transaction of its own and the refusal is raised afterwards, rather
than the record being lost with the rollback of the request that made it.

**Nothing here computes a figure, and nothing here holds a key.** The body is the preview's own, the
key is the client factory's, and this act decides only what a member is shown and what the record
says (`SPD-R36`, `LLM-R08`).
"""

from __future__ import annotations

from datetime import datetime

from spendle.narration.application.ports import Database, TheModelClients
from spendle.narration.application.preview import PreviewThePayload
from spendle.narration.application.settings import RequireRoomForANarration
from spendle.narration.domain.amounts import (
    the_amounts_of_its_own,
    the_reason_a_narration_was_discarded,
)
from spendle.narration.domain.calls import CallOutcome, NarrationCall
from spendle.narration.domain.errors import NarrationIsOff, NoNarrationYet
from spendle.narration.domain.exchange import NarrationRequest
from spendle.narration.domain.narrations import REUSE_WINDOW, Narration
from spendle.narration.domain.settings import NarrationSettings
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.errors import ExternalFailure
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer


class AskForANarration:
    """`LLM-R17`, `LLM-R18`, `LLM-R19`: a narration of one member's own figures, or the refusal."""

    def __init__(
        self,
        *,
        clock: Clock,
        database: Database,
        clients: TheModelClients,
        preview: PreviewThePayload,
        require_room: RequireRoomForANarration,
    ) -> None:
        self._clock = clock
        self._database = database
        self._clients = clients
        self._preview = preview
        self._require_room = require_room

    async def __call__(self, *, viewer: Viewer) -> Narration:
        """`LLM-R17`: the narration this member has now, whether it was made or reused.

        What comes back is always a `Narration`, even when the answer was thrown away: a discarded
        one is that fact with the reason (`LLM-R20`), which is what the card draws as a state rather
        than as a failure of the request. A provider that did not answer is the one failure that
        leaves by an exception, because there is no narration to describe (`LLM-R09`).
        """
        settings = await self._the_settings_of(viewer.household_id)
        if settings is None or not settings.enabled:
            raise NarrationIsOff()
        body = await self._preview(viewer=viewer)
        now = self._clock.now()
        stored = await self._the_stored_answer(
            viewer=viewer, payload_fingerprint=body.fingerprint, now=now
        )
        if stored is not None:
            return stored
        await self._require_room(household_id=viewer.household_id)
        client = await self._clients.for_the(settings)
        try:
            answer = await client.complete(
                NarrationRequest(instruction=body.instruction, payload=body.payload)
            )
        except ExternalFailure as failure:
            await self._record(
                viewer=viewer,
                call=NarrationCall(
                    at=now,
                    model=settings.model,
                    outcome=CallOutcome.FAILED,
                    payload_fingerprint=body.fingerprint,
                    reason=str(failure),
                ),
            )
            raise
        own = the_amounts_of_its_own(payload=body.payload, narration=answer.text)
        if own:
            reason = the_reason_a_narration_was_discarded(own)
            await self._record(
                viewer=viewer,
                call=NarrationCall(
                    at=now,
                    model=answer.model,
                    outcome=CallOutcome.DISCARDED,
                    payload_fingerprint=body.fingerprint,
                    prompt_tokens=answer.prompt_tokens,
                    completion_tokens=answer.completion_tokens,
                    reason=reason,
                ),
            )
            return Narration(
                text=None,
                model=answer.model,
                made_at=now,
                payload_fingerprint=body.fingerprint,
                prompt_tokens=answer.prompt_tokens,
                completion_tokens=answer.completion_tokens,
                outcome=CallOutcome.DISCARDED,
                reason=reason,
            )
        narration = Narration(
            text=answer.text,
            model=answer.model,
            made_at=now,
            payload_fingerprint=body.fingerprint,
            prompt_tokens=answer.prompt_tokens,
            completion_tokens=answer.completion_tokens,
        )
        # `SPD-R26`: the answer and the record of the call that made it are one transaction, so a
        # stored narration with no call behind it — or the other way round — cannot happen.
        async with self._database.repositories() as repositories:
            await repositories.narrations.store(
                narration,
                id=new_id(self._clock),
                household_id=viewer.household_id,
                member_id=viewer.member_id,
            )
            await repositories.calls.record(
                NarrationCall(
                    at=now,
                    model=answer.model,
                    outcome=CallOutcome.SUCCEEDED,
                    payload_fingerprint=body.fingerprint,
                    prompt_tokens=answer.prompt_tokens,
                    completion_tokens=answer.completion_tokens,
                ),
                id=new_id(self._clock),
                household_id=viewer.household_id,
                member_id=viewer.member_id,
            )
        return narration

    async def _the_settings_of(self, household_id: str) -> NarrationSettings | None:
        """`LLM-R01`: the household's settings, which say whether narration is on at all."""
        async with self._database.repositories() as repositories:
            return await repositories.settings.find(household_id)

    async def _the_stored_answer(
        self, *, viewer: Viewer, payload_fingerprint: str, now: datetime
    ) -> Narration | None:
        """`LLM-R18`: what this member was already given for this body, within the window."""
        async with self._database.repositories() as repositories:
            return await repositories.narrations.the_last_for(
                household_id=viewer.household_id,
                member_id=viewer.member_id,
                payload_fingerprint=payload_fingerprint,
                since=now - REUSE_WINDOW,
            )

    async def _record(self, *, viewer: Viewer, call: NarrationCall) -> None:
        """`LLM-R24`: one call written in a transaction of its own, so a refusal cannot lose it."""
        async with self._database.repositories() as repositories:
            await repositories.calls.record(
                call,
                id=new_id(self._clock),
                household_id=viewer.household_id,
                member_id=viewer.member_id,
            )


class ReadTheLastNarration:
    """`LLM-R18`, `LLM-R22`: the narration this member was last given, which is a read.

    Nothing is asked of a provider by reading it: the answer was stored when it was made, and the
    card a member reads it on says when that was (`LLM-R22`), so a reader can judge how current it
    is. Narration that is off has no narration to read, which is the same refusal the ask gives
    (`LLM-R01`) — a screen then draws nothing at all rather than an empty card.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> Narration:
        """The newest narration for this member, or the refusal that there is none."""
        async with self._database.repositories() as repositories:
            settings = await repositories.settings.find(viewer.household_id)
            if settings is None or not settings.enabled:
                raise NarrationIsOff()
            held = await repositories.narrations.the_last(
                household_id=viewer.household_id, member_id=viewer.member_id
            )
        if held is None:
            raise NoNarrationYet()
        return held
