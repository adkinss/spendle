"""The ports the operations area needs, so its use cases do not know who answers them."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from spendle.operations.domain.roles import ApplicationRole


@runtime_checkable
class ReadinessProbe(Protocol):
    """One part of the instance that readiness confirms (`OPS-R09`, `OPS-R11`)."""

    name: str

    async def healthy(self) -> bool:
        """Whether this part answers. Never raises: an unreachable part is simply not healthy."""
        ...


@runtime_checkable
class MigratingDatabase(Protocol):
    """What the migration step does to a database (`OPS-R06`).

    Three calls in the order they have to happen: the role the application connects as, the
    migrations themselves, and the grants that let that role use what the migrations made.
    """

    async def make_or_update_role(self, role: ApplicationRole) -> None:
        """Create the application's role, or bring its password up to date (`OPS-R06`)."""
        ...

    async def upgrade_to_head(self) -> None:
        """Run the migrations the application expects, as the owner (`OPS-R06`)."""
        ...

    async def grant_to(self, role: ApplicationRole) -> None:
        """Give the role the rights the specs allow, and no others (`OPS-R06`, `IDN-R52`)."""
        ...
