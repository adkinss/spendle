"""The household's own settings, and the acts `IDN-R11` and `OPS-R32` reserve to an Owner.

`IDN-R11` says only an `OWNER` changes membership, roles, household settings or the bank connection,
so this module checks the role before it reads anything (`IDN-R50`) and writes the five settings
`OPS-R32` names — amended on 2026-12-05 so that detailed logging (`OPS-R38`) is the fifth. The
currency is not among them: `IDN-R03` fixes it at USD for this version, and no value here can reach
it.

**Every change is recorded** (`OPS-R34`), with the acting member and, for each setting that moved,
its old value beside its new one. The record is written inside the same transaction as the write, so
an act and its record commit together (`SPD-R26`) and a change the trail does not hold is a change
that did not happen.

**The display time zone is the one setting that takes two steps.** `OPS-R33` has it shown before it
is saved and confirmed separately, so the preview is a use case here beside the write rather than
something the route computes: the two halves of one act belong together.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.identity.application.ports import Database
from spendle.identity.application.who_is_asking import Asking
from spendle.identity.domain.audit import SETTINGS_CHANGED_KIND
from spendle.identity.domain.errors import ConfirmationRequired
from spendle.identity.domain.households import (
    Household,
    check_backup_hour,
    check_household_name,
    check_household_time_zone,
    check_sync_hour,
    the_changes,
)
from spendle.identity.domain.members import require_an_owner_who_may_act
from spendle.identity.domain.time_zone_change import WhatMoves, what_moves
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.ids import new_id
from spendle.shared.domain.log_detail import LogDetail


class ReadTheHouseholdSettings:
    """`OPS-R32`, `OPS-R35`: the settings, which *every* member reads and only an Owner changes."""

    async def __call__(self, asking: Asking) -> Household:
        """The settings as the request's identity already read them (`IDN-R48`).

        There is no role check on this path, and that is the point: `OPS-R35` makes the settings
        readable by every member, so a Member and a Viewer are answered here exactly as an Owner is.
        The household is the one `IDN-R48` resolved before this request reached any use case, so a
        second read would be a second answer to a question already answered.
        """
        return asking.household


@dataclass(frozen=True)
class TimeZonePreview:
    """`OPS-R33`: what a change of display time zone would move, before anything is saved."""

    from_zone: str
    to_zone: str
    moves: tuple[WhatMoves, ...]


class PreviewTheTimeZoneChange:
    """`OPS-R33`: the first half of the change — what will move, shown before it is saved."""

    def __init__(self, *, clock: Clock) -> None:
        self._clock = clock

    async def __call__(self, asking: Asking, *, time_zone: str) -> TimeZonePreview:
        """The rows an Owner reads before confirming. Nothing is written and nothing is saved.

        The zone is checked here rather than at the write, so the dialog cannot be shown for a name
        that no zone answers to (`SPD-R07`) and then refused on the next screen.
        """
        require_an_owner_who_may_act(asking.member)
        wanted = check_household_time_zone(time_zone)
        household = asking.household
        return TimeZonePreview(
            from_zone=household.time_zone,
            to_zone=wanted,
            moves=what_moves(
                from_zone=household.time_zone,
                to_zone=wanted,
                sync_hour=household.sync_hour,
                backup_hour=household.backup_hour,
                at=self._clock.now(),
            ),
        )


class ReadTheLogDetail:
    """`OPS-R38`: whether this household's log carries the extra detail, as a process starts.

    Both processes ask it, in the same words, for the same reason: a worker that started at
    `OPS-R37`'s normal level while the API wrote at the raised one would be two answers to one
    household's setting. It is not a read a member makes — it is what a *process* is told as it
    starts — so no role is checked here, and a household that does not exist yet answers
    `OPS-R37`'s normal level rather than refusing a process that has not had the chance to be set
    up.
    """

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self) -> bool:
        """The household's own switch, or `False` when there is no household yet."""
        async with self._database.repositories() as repositories:
            household = await repositories.households.the_one()
        return household is not None and household.detailed_logging


class ChangeHouseholdSettings:
    """`IDN-R11`, `OPS-R32` to `OPS-R38`: an Owner changes the settings, and the trail says so.

    An hour or the switch that is not named is left as it is, which is what makes the route
    additive: a form that changes only the name sends only the name, and the settings it did not
    mention are not written back to themselves as though they had moved.
    """

    def __init__(
        self, *, database: Database, clock: Clock, detail: LogDetail | None = None
    ) -> None:
        self._database = database
        self._clock = clock
        #: `OPS-R38`: the process's own log switch, turned to follow the setting this writes. It is
        #: optional so a use case can be built without a logging adapter to hand it — a test of the
        #: write alone does not need one.
        self._detail = detail

    async def __call__(
        self,
        *,
        asking: Asking,
        name: str,
        time_zone: str,
        sync_hour: int | None = None,
        backup_hour: int | None = None,
        detailed_logging: bool | None = None,
        confirm_time_zone_change: bool = False,
    ) -> Household:
        """The household as the client is told about it, once every setting has been written.

        `confirm_time_zone_change` is `OPS-R33`'s second step: a submission that moves the display
        zone without it is refused, with nothing written, because the change is not finished until
        the Owner has seen what it moves and said so.
        """
        require_an_owner_who_may_act(asking.member)
        before = asking.household
        wanted = Household(
            id=before.id,
            name=check_household_name(name),
            currency=before.currency,
            time_zone=check_household_time_zone(time_zone),
            created_at=before.created_at,
            sync_hour=before.sync_hour if sync_hour is None else check_sync_hour(sync_hour),
            backup_hour=(
                before.backup_hour if backup_hour is None else check_backup_hour(backup_hour)
            ),
            detailed_logging=(
                before.detailed_logging if detailed_logging is None else detailed_logging
            ),
        )
        if wanted.time_zone != before.time_zone and not confirm_time_zone_change:
            raise ConfirmationRequired()
        changes = the_changes(before, wanted)
        if not changes:
            # Nothing moved, so there is nothing to write and nothing to record: `OPS-R34` is about
            # changes, and a record of no change would read as one that happened.
            return wanted
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            await repositories.households.change_settings(
                before.id,
                name=wanted.name,
                time_zone=wanted.time_zone,
                sync_hour=wanted.sync_hour,
                backup_hour=wanted.backup_hour,
                detailed_logging=wanted.detailed_logging,
            )
            await repositories.audit.record(
                id=new_id(self._clock),
                household_id=before.id,
                acting_member_id=asking.member.id,
                kind=SETTINGS_CHANGED_KIND,
                at=now,
                details={
                    "changes": [
                        {"setting": change.setting, "from": change.before, "to": change.after}
                        for change in changes
                    ]
                },
            )
        if self._detail is not None and wanted.detailed_logging != before.detailed_logging:
            # `OPS-R38`: the setting is the switch, and this is where the two are kept in step. A
            # raise takes effect on the next line rather than at the next restart.
            self._detail.follow(detailed=wanted.detailed_logging)
        return wanted
