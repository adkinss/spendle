"""How a route of this area asks who is asking: the one thing it needs from the identity area.

`IDN-R48` says every request is resolved to a viewer identity before it reaches code that reads
money
data — and every one of these routes reads money data, so each asks. The rule and its machinery (the
cookie, the session lookup, the role) are the identity area's, so this area takes the *result*: a
`Viewer`, which is `shared/domain`'s value and carries the household, the member, the role and the
zone.

The callable is handed in by the composition root, which is the only layer allowed to know both
sides.
Naming it as a protocol here keeps this area's routes free of the other area's modules (`PLAN.md`
section 3, `tests/unit/test_layering.py`). The accounts, categories, bills, forecast, sync and
insights
areas declare the same protocol for the same reason: an area does not import another's api layer,
and
the few lines it costs are cheaper than the dependency.

**Nothing here passes `writes=True`.** A dashboard is a screen of figures and changes nothing
(`DSH-R11`), so there is no write in this area for `IDN-R41`'s token to guard — and the Viewer's
guarantee, that they see the same screen with no control that changes anything, is exactly this
absence.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from fastapi import Request

from spendle.shared.domain.viewer import Viewer


@runtime_checkable
class RequestViewer(Protocol):
    """Resolve a request to the viewer behind it, or refuse it (`IDN-R40`, `IDN-R48`)."""

    async def __call__(self, request: Request, *, writes: bool = False) -> Viewer:
        """The viewer, or the refusal that there is none."""
        ...
