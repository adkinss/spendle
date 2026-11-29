"""The ports the operations area needs, so its use cases do not know who answers them."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ReadinessProbe(Protocol):
    """One part of the instance that readiness confirms (`OPS-R09`, `OPS-R11`)."""

    name: str

    async def healthy(self) -> bool:
        """Whether this part answers. Never raises: an unreachable part is simply not healthy."""
        ...
