"""The audit trail's record, and who may read one: `IDN-R51` and `IDN-R53`.

A record is what an act leaves behind: the household, the member behind the act where there was
one, the kind of act, the instant it happened (`SPD-R05`), and whatever the act needs to be read
back. It is a record rather than a state that may be revised — that is `IDN-R52` — so nothing here
changes one and there is no rule for changing one, because there is no change to make.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from spendle.identity.domain.members import Member
from spendle.shared.domain.errors import Forbidden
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
    """`IDN-R53`, `IDN-R50`: only an `ACTIVE` Owner reads the trail; the refusal names the role."""
    if not (member.is_active and member.role is Role.OWNER):
        raise Forbidden(f"a {member.role.value} may not read the audit trail", member.role)


#: `OPS-R34`: the kind of act a change to any of `OPS-R32`'s five settings is recorded under, with
#: the acting member and, for each setting that moved, its old value beside its new one.
SETTINGS_CHANGED_KIND = "settings_changed"
