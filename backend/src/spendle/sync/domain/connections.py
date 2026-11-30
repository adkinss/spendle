"""Who may make, change and delete a connection (`SYN-R01`).

Only an Owner, and an active one: the role is `IDN-R07`'s, and a deactivated member holds no session
to make a request with (`IDN-R44`), so the viewer a route resolves is always an active member's and
the rule left to state is the role.

It is stated once, here, so every act on a connection — the claim of slice 3.2, and the mapping, the
disconnect and the manual sync of the slices after it — is refused in the same words (`IDN-R50`).
"""

from __future__ import annotations

from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role, Viewer


def require_an_owner(viewer: Viewer) -> None:
    """`SYN-R01`, `IDN-R50`: only an active Owner manages a connection, and the refusal says so."""
    if viewer.role is not Role.OWNER:
        raise Forbidden(f"a {viewer.role.value} may not manage a connection", viewer.role)
