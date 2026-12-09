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

    @property
    def word(self) -> str:
        """`SPD-R10`: the role as a sentence says it — Owner, Member or Viewer, never `OWNER`.

        `docs/amendments/000-vision-plain-words-second-pass.md` section 6 holds a refusal to words
        rather than to the code the API branches on, so a sentence that names a role reads `Viewer`
        and a client still branches on `role`.
        """
        return ROLE_WORDS[self]


#: `SPD-R10`: the three roles as a member reads them, which every refusal that names one uses.
ROLE_WORDS: dict[Role, str] = {
    Role.OWNER: "Owner",
    Role.MEMBER: "Member",
    Role.VIEWER: "Viewer",
}


@dataclass(frozen=True)
class Viewer:
    """What a request is scoped by: the household, the member, the role and the member's zone."""

    household_id: str
    member_id: str
    role: Role
    time_zone: str

    def require_can_write(self) -> None:
        """Refuse a Viewer before anything else happens, naming the role (`IDN-R50`).

        The sentence is section 6's own example of a refusal by role: *Viewers can't write.*, with
        the role in words rather than the `VIEWER` the API branches on. Only a Viewer is ever
        refused, so the sentence names no other role.
        """
        if not self.role.can_write:
            raise Forbidden("Viewers can't write.", self.role)
