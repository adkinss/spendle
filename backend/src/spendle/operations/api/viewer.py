"""How a route of this area asks who is asking: the one thing it needs from the identity area.
 `IDN-R48` says every request is resolved to a viewer identity before it reaches code that reads

money data, and `IDN-R41` says a request that changes data must carry the session's own token. Both
are the identity area's rules and its machinery — the cookie, the header, the session lookup — so
this area takes the *result*: a `Viewer`, which is `shared/domain`'s value and carries the
household, the member, the role and the zone (`OPS-R27` reads the role, which is why an Owner's
export holds three more files than a Member's). The callable is handed in by the composition root,
which is the only layer allowed to know both sides. Naming it as a protocol here is what keeps this
area's routes free of the other area's modules (`PLAN.md` section 3, `tests/unit/test_layering.py`),
exactly as `spendle.accounts.api.viewer` does for the accounts area's routes.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from fastapi import Request

from spendle.shared.domain.viewer import Viewer


@runtime_checkable
class RequestViewer(Protocol):
    """Resolve a request to the viewer behind it, or refuse it (`IDN-R40`, `IDN-R41`, `IDN-R48`)."""

    async def __call__(self, request: Request, *, writes: bool = False) -> Viewer:
        """The viewer, or the refusal that there is none, or that this write was unsafe."""
        ...
