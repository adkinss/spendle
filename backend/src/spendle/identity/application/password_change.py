"""Changing a member's own password: `IDN-R16` to `IDN-R18`.

Three rules meet here, in the order they matter. The current password must be brought (`IDN-R18`),
which is the one place the member proves the request is theirs rather than a session somebody else
got hold of. The new password must satisfy `IDN-R16`, checked before anything is written. And every
session of that member except the one making the change ends with it (`IDN-R18`), in the same
transaction, so a browser left open somewhere else is signed out by the act of changing the
password.

The current session keeps working, and keeps the per-session token it was using: the member is
already signed in, and the token is theirs.
"""

from __future__ import annotations

from spendle.identity.application.ports import Database, PasswordHasher
from spendle.identity.application.who_is_asking import Asking
from spendle.identity.domain.credentials import check_password
from spendle.identity.domain.errors import InvalidCurrentPassword


class ChangePassword:
    """`IDN-R18`: set a new password for the member asking, and end their other sessions."""

    def __init__(self, *, database: Database, hasher: PasswordHasher) -> None:
        self._database = database
        self._hasher = hasher

    async def __call__(self, *, asking: Asking, current_password: str, new_password: str) -> None:
        """Write the new hash and end the other sessions, or refuse and change nothing."""
        if not self._hasher.verify(asking.member.password_hash, current_password):
            raise InvalidCurrentPassword()
        wanted = check_password(
            new_password,
            login_name=asking.member.login_name,
            display_name=asking.member.display_name,
        )

        async with self._database.repositories() as repositories:
            await repositories.members.set_password_hash(
                asking.member.id, password_hash=self._hasher.hash(wanted)
            )
            await repositories.sessions.remove_sessions(
                asking.member.id, except_id=asking.session.id
            )
