"""The viewer identity: who is asking, with what role, in which household and time zone.

`SPD-R10`, `SPD-R11` and `IDN-R48`. Every read of money data is scoped by the household id of one of
these, and a refusal by role happens before any data is read (`IDN-R50`).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from spendle.shared.domain.errors import Forbidden


class Role(StrEnum):
    """The three roles of `SPD-R10`, written Owner, Member and Viewer everywhere."""

    OWNER = "OWNER"
    MEMBER = "MEMBER"
    VIEWER = "VIEWER"

    @property
    def can_write(self) -> bool:
        """A Viewer reads shared data and writes none of it (`SPD-R10`)."""
        return self is not Role.VIEWER


@dataclass(frozen=True)
class Viewer:
    """What a request is scoped by: the household, the member, the role and the member's zone."""

    household_id: str
    member_id: str
    role: Role
    time_zone: str

    def require_can_write(self) -> None:
        """Refuse a Viewer before anything else happens, naming the role (`IDN-R50`)."""
        if not self.role.can_write:
            raise Forbidden(f"a {self.role.value} may not write", self.role)
