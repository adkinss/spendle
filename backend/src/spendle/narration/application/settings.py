"""The acts on the narration's settings, and the limit every narration is counted against (10.2).

The rules of `LLM-S01` to `S07` live here, over the ports of this package: the settings are read by
every member, changed by an active Owner alone (`LLM-R02`), the key is encrypted on the way in and
never handed back out (`LLM-R05`, `LLM-R08`), the base URL is judged by the scheme rule of `LLM-R07`
— the resolution of a name is the adapter's, and this layer asks for it — and the household's day's
calls are counted before another one is allowed (`LLM-R10`).

**Every change is recorded** (`LLM-R05`), with the acting member and, for each setting that moved,
its old value beside its new one, in the same transaction as the write (`SPD-R26`) so an act and its
record cannot become one without the other. The key's record says that a key was saved and never
what it is.

**What this slice does not do.** Turning narration *on* is not here: `LLM-R04` makes it the second
step of seeing the payload preview, and `D34` has the server build the body again to check the
fingerprint the Owner confirmed — so the act arrives with the payload itself in slice 10.3. Until
then the switch is off, and a request that tries to turn it on is refused with `LLM-R04`'s rule
stated rather than with nothing at all.

**And slice 10.3 brings it.** `D34`'s check is here now: turning narration on carries the
fingerprint of the body the Owner was shown, the server builds that body again for the same member
and refuses when the two do not match — so `LLM-R04`'s "has seen it and confirmed" is checked
rather than trusted, and a body whose figures have moved is shown again rather than assumed.
"""

from __future__ import annotations

from dataclasses import replace
from urllib.parse import urlsplit

from spendle.narration.application.ports import Database, HostAddresses
from spendle.narration.application.preview import PreviewThePayload
from spendle.narration.domain.errors import PayloadPreviewNotConfirmed
from spendle.narration.domain.settings import (
    DEFAULT_DAILY_LIMIT,
    SETTINGS_CHANGED_KIND,
    NarrationDefaults,
    NarrationSettings,
    a_day_of,
    as_details,
    check_base_url,
    check_base_url_is_local,
    check_daily_limit,
    check_model,
    require_an_owner,
    require_room,
    the_changes,
    the_limit_resets_at,
)
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.viewer import Viewer


class ReadTheNarrationSettings:
    """`LLM-R01`, `LLM-R03`: the settings, which every member reads and only an Owner changes.

    There is no role check on this path, and that is the point: the approved settings screen draws
    the same page for a Member as for an Owner, and what `LLM-R02` reserves is changing one. A
    household that has never changed a setting has no row at all, and what it reads is the
    environment's own defaults with the switch off (`D31`).
    """

    def __init__(self, *, database: Database, defaults: NarrationDefaults) -> None:
        self._database = database
        self._defaults = defaults

    async def __call__(self, *, viewer: Viewer) -> NarrationSettings:
        """The household's settings as they stand, stored or seeded (`D31`)."""
        async with self._database.repositories() as repositories:
            stored = await repositories.settings.find(viewer.household_id)
        if stored is not None:
            return stored
        return NarrationSettings(
            household_id=viewer.household_id,
            enabled=False,
            base_url=self._defaults.base_url,
            model=self._defaults.model,
            daily_limit=self._defaults.daily_limit,
            api_key_saved=False,
        )


class ChangeTheNarrationSettings:
    """`LLM-R02`, `LLM-R03`, `LLM-R05`, `LLM-R07`: an Owner changes a setting, and the trail
    says so.

    A setting the submission does not name is left as it is, which is what makes the route additive:
    a form that changes only the limit does not write the base URL back to itself as though it had
    moved. An empty `api_key` is the same thing for the key — a form can never show what is
    saved, so an empty box means "leave it" rather than "no key at all".

    **Turning it on is the one change that has to be earned** (`LLM-R04`, `D34`): it carries the
    fingerprint of the body the Owner was shown, and the body is built again here — before anything
    is written — to check it. That read is the preview's own act rather than a second arrangement of
    the figures, so what is confirmed and what would be sent are one body (`SPD-R36`).
    """

    def __init__(
        self,
        *,
        database: Database,
        hosts: HostAddresses,
        clock: Clock,
        preview: PreviewThePayload,
    ) -> None:
        self._database = database
        self._hosts = hosts
        self._clock = clock
        self._preview = preview

    async def __call__(
        self,
        *,
        viewer: Viewer,
        base_url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        daily_limit: int | None = None,
        enabled: bool | None = None,
        previewed_fingerprint: str | None = None,
    ) -> NarrationSettings:
        """The settings as they now stand, or the refusal of a viewer, a value or the switch."""
        require_an_owner(viewer)
        if enabled is True:
            await self._require_the_preview(
                viewer=viewer, previewed_fingerprint=previewed_fingerprint
            )
        async with self._database.repositories() as repositories:
            stored = await repositories.settings.find(viewer.household_id)
            current = stored or NarrationSettings(
                household_id=viewer.household_id,
                enabled=False,
                base_url="",
                model="",
                daily_limit=DEFAULT_DAILY_LIMIT,
                api_key_saved=False,
            )
            wanted = await self._the_settings_the_submission_asks_for(
                current,
                base_url=base_url,
                model=model,
                daily_limit=daily_limit,
                enabled=enabled,
            )
            key = (api_key or "").strip()
            key_saved = current.api_key_saved or bool(key)
            changes = the_changes(current, wanted, api_key_saved=key_saved)
            if not changes and stored is not None:
                # Nothing moved, so there is nothing to write and nothing to record: `LLM-R05` is
                # about changes, and a record of no change would read as one that happened.
                return wanted
            await repositories.settings.save(wanted, api_key=key or None)
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=viewer.household_id,
                acting_member_id=viewer.member_id,
                kind=SETTINGS_CHANGED_KIND,
                at=self._clock.now(),
                details=as_details(changes),
            )
        return replace(wanted, api_key_saved=key_saved)

    async def _the_settings_the_submission_asks_for(
        self,
        current: NarrationSettings,
        *,
        base_url: str | None,
        model: str | None,
        daily_limit: int | None,
        enabled: bool | None,
    ) -> NarrationSettings:
        """Every value judged by its own rule, and the switch by `LLM-R04`'s."""
        return replace(
            current,
            base_url=(
                current.base_url if base_url is None else await self._checked_base_url(base_url)
            ),
            model=current.model if model is None else check_model(model),
            daily_limit=(
                current.daily_limit if daily_limit is None else check_daily_limit(daily_limit)
            ),
            enabled=current.enabled if enabled is None else enabled,
        )

    async def _require_the_preview(
        self, *, viewer: Viewer, previewed_fingerprint: str | None
    ) -> None:
        """`LLM-R04`, `D34`: the body is built again, and the fingerprint shown is checked.

        A submission that carries no fingerprint is the switch being used as the way in, and one
        whose fingerprint is not the body's is a body that has moved since it was drawn: both are
        refused, with the sentence that says which, and neither writes anything — the check is made
        before the transaction is opened (`SPD-R26`).

        The build is the preview's own act, so the body checked here is the body an Owner is shown
        and the body slice 10.4 will send, not a third reading of the same figures (`SPD-R36`).
        """
        if previewed_fingerprint is None:
            raise PayloadPreviewNotConfirmed()
        shown = await self._preview(viewer=viewer)
        if previewed_fingerprint != shown.fingerprint:
            raise PayloadPreviewNotConfirmed(the_body_has_moved=True)

    async def _checked_base_url(self, value: str) -> str:
        """`LLM-R03`, `LLM-R07`: the address as it may be stored, or the refusal that it may not.

        The shape is the domain's, and the scheme rule needs the addresses the host resolves to:
        `https` reaches anything, so only a plain `http` address is looked up — which is why a name
        behind `https` is never resolved here at all.
        """
        wanted = check_base_url(value)
        if urlsplit(wanted).scheme == "http":
            host = urlsplit(wanted).hostname or ""
            check_base_url_is_local(wanted, await self._hosts.addresses_of(host))
        return wanted


class RequireRoomForANarration:
    """`LLM-R10`, `LLM-S03`: the household's daily limit, enforced before a call is made.

    The day is the household's own (`SPD-R06`), so the two instants the count is taken over are
    midnight where the household is and the next one, and the moment the refusal names is that same
    next midnight. It is asked before the provider is reached rather than after, so a request beyond
    the limit costs nothing and leaves no call record: what a limit is for is not calling.
    """

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, household_id: str) -> None:
        """Nothing when another narration is allowed, or `DailyLimitReached` naming the reset."""
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            zone = await repositories.households.time_zone_of(household_id)
            settings = await repositories.settings.find(household_id)
            limit = DEFAULT_DAILY_LIMIT if settings is None else settings.daily_limit
            since, until = a_day_of(zone, now)
            held = await repositories.calls.count_between(household_id, since=since, until=until)
        require_room(held, limit=limit, resets_at=the_limit_resets_at(now, zone), zone=zone)
