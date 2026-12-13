"""The members' rows (`IDN-R06`), written and read as the domain's own record."""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.identity.adapters import tables
from spendle.identity.domain.errors import MemberNotFound
from spendle.identity.domain.members import Member, Status
from spendle.shared.domain.viewer import Role


class TheMemberNames:
    """`PPL-R23`: the name a member is read by, for the run an import records.

    The sync area declares the port (`spendle.sync.application.ports.TheMembers`) and the members
    are this area's rows, so this is where the two are joined — the same arrangement as
    `spendle.identity.adapters.narration`, and for the same reason: no area reaches into another's
    layers (`PLAN.md` section 3), so a crossing is a small adapter in the area that owns the
    reading.

    What crosses is one plain thing — the name a member reads as — so nothing here hands the sync
    area a record of this area's domain, and nothing in this area imports the area that asks. The
    name is read at the moment a run is written, so a member who renames themselves afterwards reads
    by their new name while the run they left is untouched.
    """

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def display_name_of(self, member_id: str) -> str:
        """`IDN-R13`, `PPL-R23`: the name one member is read by, or the refusal that it is nobody.

        A deactivated member is read like any other, because `IDN-R44` deactivates rather than
        deletes: the runs they asked for are still theirs. An id that names nobody at all is refused
        in this area's own words — the state a request signed in as that member cannot be in.
        """
        found = await self._connection.execute(
            sa.select(tables.members.c.display_name).where(tables.members.c.id == member_id)
        )
        row = found.first()
        if row is None:
            raise MemberNotFound()
        return str(row[0])


class SqlMembers:
    """Members, as the schema holds them."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, member: Member) -> None:
        """Write a member.

        `login_key` is not passed: the column is generated from the name, and that is what makes
        `IDN-R14`'s case-insensitive uniqueness impossible to get around. The two columns the
        domain's record does not carry are written null: a member's own display zone, where null
        means the household's (`IDN-R13`), and the instant of a deactivation, which is nothing at
        creation (`IDN-R44`).
        """
        await self._connection.execute(
            sa.insert(tables.members).values(
                id=member.id,
                household_id=member.household_id,
                login_name=member.login_name,
                display_name=member.display_name,
                password_hash=member.password_hash,
                role=member.role.value,
                status=member.status.value,
                time_zone=None,
                created_at=member.created_at,
                deactivated_at=None,
            )
        )

    async def find_by_login_key(self, *, household_id: str, login_key: str) -> Member | None:
        """The member this login name belongs to, compared as `IDN-R14` compares it.

        The lookup is on the generated `login_key`, so `Sam` and `sam` are one member here for the
        same reason they cannot both be stored.
        """
        found = await self._connection.execute(
            sa.select(tables.members).where(
                tables.members.c.household_id == household_id,
                tables.members.c.login_key == login_key,
            )
        )
        row = found.mappings().first()
        return None if row is None else _member(row)

    async def find_by_id(self, member_id: str) -> Member | None:
        """The member this id belongs to, or nothing (`IDN-R09`, `IDN-R48`)."""
        found = await self._connection.execute(
            sa.select(tables.members).where(tables.members.c.id == member_id)
        )
        row = found.mappings().first()
        return None if row is None else _member(row)

    async def all_in(self, household_id: str) -> list[Member]:
        """Every member of the household, oldest first (`IDN-S08`).

        Scoped by the household of the viewer asking (`IDN-R49`), and ordered so a list a member
        reads twice holds the same order both times.
        """
        found = await self._connection.execute(
            sa.select(tables.members)
            .where(tables.members.c.household_id == household_id)
            .order_by(tables.members.c.created_at, tables.members.c.login_key)
        )
        return [_member(row) for row in found.mappings()]

    async def own_time_zone(self, member_id: str) -> str | None:
        """A member's own display zone, or nothing when they follow the household (`IDN-R13`)."""
        found = await self._connection.execute(
            sa.select(tables.members.c.time_zone).where(tables.members.c.id == member_id)
        )
        held = found.scalar_one_or_none()
        return None if held is None else str(held)

    async def set_role(self, member_id: str, role: Role) -> None:
        """`IDN-R09`: one member's role, the household having already been checked to survive it."""
        await self._update(member_id, role=role.value)

    async def set_profile(
        self, member_id: str, *, display_name: str, time_zone: str | None
    ) -> None:
        """`IDN-R13`: the display name and the display zone, and nothing else about the member."""
        await self._update(member_id, display_name=display_name, time_zone=time_zone)

    async def set_password_hash(self, member_id: str, *, password_hash: str) -> None:
        """`IDN-R17`, `IDN-R18`: the new hash replaces the old one, and no plaintext is written."""
        await self._update(member_id, password_hash=password_hash)

    async def deactivate(self, member_id: str, *, at: datetime) -> None:
        """`IDN-R44`: the status and the instant it happened, together, as the schema requires."""
        await self._update(member_id, status=Status.DEACTIVATED.value, deactivated_at=at)

    async def reactivate(self, member_id: str) -> None:
        """`IDN-R46`: the status back to `ACTIVE`, with the instant of the deactivation cleared.

        The schema keeps the two together (`members.deactivation_and_its_time_agree`), so restoring
        one restores the other. The role is not written, because a deactivation never changed it,
        and no session is written, because `IDN-R46` restores none.
        """
        await self._update(member_id, status=Status.ACTIVE.value, deactivated_at=None)

    async def _update(self, member_id: str, **changes: object) -> None:
        """One member's row, with the columns a use case decided have changed."""
        await self._connection.execute(
            sa.update(tables.members).where(tables.members.c.id == member_id).values(**changes)
        )


def _member(row: RowMapping) -> Member:
    """A member as the domain holds one, from the row the database keeps."""
    return Member(
        id=str(row["id"]),
        household_id=str(row["household_id"]),
        login_name=str(row["login_name"]),
        display_name=str(row["display_name"]),
        password_hash=str(row["password_hash"]),
        role=Role(str(row["role"])),
        status=Status(str(row["status"])),
        created_at=row["created_at"],
    )
