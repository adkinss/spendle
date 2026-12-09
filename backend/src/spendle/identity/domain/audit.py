"""The audit trail's record, and who may read one: `IDN-R51` and `IDN-R53`.

A record is what an act leaves behind: the household, the member behind the act where there was
one, the kind of act, the instant it happened (`SPD-R05`), and whatever the act needs to be read
back. It is a record rather than a state that may be revised — that is `IDN-R52` — so nothing here
changes one and there is no rule for changing one, because there is no change to make.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from spendle.identity.domain.members import Member
from spendle.shared.domain.errors import Forbidden, InvalidDate
from spendle.shared.domain.timezone import Zone, start_of_day
from spendle.shared.domain.viewer import Role


@dataclass(frozen=True)
class AuditRecord:
    """`IDN-R51`: one act, the member behind it where there was one, and the time it happened."""

    id: str
    household_id: str
    acting_member_id: str | None
    kind: str
    at: datetime
    details: Mapping[str, object]


def require_an_owner_who_may_read(member: Member) -> None:
    """`IDN-R53`, `IDN-R50`: only an `ACTIVE` Owner reads the trail, and the refusal says so.

    It names the role a reader would need rather than the one they hold, in the words the screen
    uses (`IDN-R50` asks the refusal to name a role; section 6 of the plain-words amendment asks it
    never to print the role's own code, so `VIEWER` is read as *Viewer* and never shown).
    """
    if not (member.is_active and member.role is Role.OWNER):
        raise Forbidden("Only an Owner can read the Activity log.", member.role)


#: `OPS-R34`: the kind of act a change to any of `OPS-R32`'s five settings is recorded under, with
#: the acting member and, for each setting that moved, its old value beside its new one.
SETTINGS_CHANGED_KIND = "settings_changed"

ONE_DAY = timedelta(days=1)


@dataclass(frozen=True)
class TheDatesAnOwnerAskedFor:
    """`OPS-R36`: the two dates of the audit view's From and To fields, as the household's days."""

    since: date | None
    until: date | None

    def the_window(self, zone: Zone) -> tuple[datetime | None, datetime | None]:
        """The two instants those dates are: the start of `since`'s day, and of the day after
        `until`'s.

        A date is the household's own rather than UTC's (`SPD-R06`), so "from 2 November" begins at
        midnight where the household is; and the "To" end is the day *after* it, so asking for the
        1st means the whole of the 1st rather than up to its first instant — which is what a person
        who types a date into a filter means by it.

        A window whose start is after its end can never narrow anything, so it is refused with both
        dates named rather than answered with an empty page: an empty page reads as "nothing
        happened", which is a different thing from "these two dates are the wrong way round".
        """
        if self.since is not None and self.until is not None and self.since > self.until:
            raise InvalidDate(
                "The Activity log can't start after it ends: "
                f"{self.since.isoformat()} is after {self.until.isoformat()}."
            )
        return (
            None if self.since is None else start_of_day(self.since, zone),
            None if self.until is None else start_of_day(self.until + ONE_DAY, zone),
        )
