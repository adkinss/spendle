"""The identity area's three files: `OPS-R29`'s members, settings and audit trail.

These three are the Owner's, and `OPS-R29` is the requirement that gives them: an `OWNER`'s export
holds "the member list without password hashes or tokens, the household settings, and the audit
trail". So this adapter answers **nothing at all** to a Member — an empty tuple rather than a
refusal — because the export is not the member list screen: a Member's export simply has twelve
files, and a refusal here would turn a complete export into an error a member cannot act on. The
operations area asks for these three only when the viewer is an Owner, and this is the second place
that decides it, for the reason role checks are given twice everywhere: a bug in the caller must not
become a leak.

**The member list holds no secret, and it is read as columns rather than as records.** `members`
has a `password_hash` and a computed `login_key`; neither is selected here, so the value never
leaves the database for an export to hold — and the operations area refuses any file whose *columns*
name one (`OPS-R30`), which is the same rule stated where it can be checked.

**The trail is the trail's own read** (`SqlAuditTrail.read`, newest first, the order the audit view
pages in), with each record's `details` written as JSON text: a file of key-value pairs is not a CSV
column, and a reader of the export can parse one.
"""

from __future__ import annotations

import json

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.identity.adapters import tables
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.identity.adapters.households import SqlHouseholds
from spendle.identity.application.ports import Database
from spendle.shared.domain.exporting import AFile, the_row_of
from spendle.shared.domain.viewer import Role, Viewer

#: `OPS-R29`, `OPS-R30`: the columns of `members.csv`. No hash, no token, and no folded login key:
#: everything a person could sign in with is left in the database.
MEMBERS_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the member's own id"),
    ("login_name", "what they sign in as"),
    ("display_name", "the name the household sees"),
    ("role", "OWNER, MEMBER or VIEWER"),
    ("status", "ACTIVE, or DEACTIVATED once they were put away"),
    ("time_zone", "their own zone, where they keep one of their own"),
    ("created_at", "when they joined, as an instant with its offset in UTC"),
    ("deactivated_at", "when they were deactivated, where they were"),
)
#: `OPS-R29`: the columns of `settings.csv` — the household's own row, which is the settings.
SETTINGS_COLUMNS: tuple[tuple[str, str], ...] = (
    ("name", "the household's name"),
    ("currency", "the currency every amount in this archive is in"),
    ("time_zone", "the display time zone: the one dates and job times are computed in"),
    ("sync_hour", "the hour of the day the daily sync runs, 0 to 23, in that zone"),
    ("backup_hour", "the hour of the day the backup runs, 0 to 23, in that zone"),
    ("created_at", "when the household was set up, as an instant with its offset in UTC"),
)
#: `OPS-R29`: the columns of `audit-trail.csv`. `details` is JSON text rather than a CSV column: it
#: is a map of whatever the act recorded, and a file that flattened it would lose the act.
AUDIT_TRAIL_COLUMNS: tuple[tuple[str, str], ...] = (
    ("id", "the record's own id"),
    ("acting_member_id", "the member who did it, where a member did (see members.csv)"),
    ("kind", "the act, as `IDN-R51`'s own word for it"),
    ("at", "when it happened, as an instant with its offset in UTC"),
    ("details", "what the act recorded, as JSON: the old and new value of a change, and the like"),
)


class SqlTheHouseholdFiles:
    """`OPS-R29`: this area's three files, over one transaction's own connection."""

    name = "identity"

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def the_files(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`OPS-R29`: the members, the settings and the trail — for an Owner, and nobody else.

        An Owner is answered with these three files and anybody else with none at all, and the check
        is here as well as in the caller: `OPS-R29` gives them to an `OWNER`, and a rule that holds
        in one place stops holding the day somebody calls this from somewhere else.
        """
        if viewer.role is not Role.OWNER:
            return ()
        members = (
            await self._connection.execute(
                sa.select(*[tables.members.c[name] for name, _ in MEMBERS_COLUMNS])
                .where(tables.members.c.household_id == viewer.household_id)
                .order_by(tables.members.c.created_at, tables.members.c.login_key)
            )
        ).mappings()
        household = await SqlHouseholds(self._connection).the_one()
        trail = await SqlAuditTrail(self._connection).read(viewer.household_id)
        return (
            AFile(
                file_name="members.csv",
                columns=MEMBERS_COLUMNS,
                rows=tuple(
                    the_row_of([row[name] for name, _ in MEMBERS_COLUMNS]) for row in members
                ),
            ),
            AFile(
                file_name="settings.csv",
                columns=SETTINGS_COLUMNS,
                rows=()
                if household is None
                else (
                    the_row_of(
                        [
                            household.name,
                            household.currency,
                            household.time_zone,
                            household.sync_hour,
                            household.backup_hour,
                            household.created_at,
                        ]
                    ),
                ),
            ),
            AFile(
                file_name="audit-trail.csv",
                columns=AUDIT_TRAIL_COLUMNS,
                rows=tuple(
                    the_row_of(
                        [
                            record.id,
                            record.acting_member_id,
                            record.kind,
                            record.at,
                            json.dumps(dict(record.details), sort_keys=True),
                        ]
                    )
                    for record in trail
                ),
            ),
        )


class TheHouseholdAnExportHolds:
    """`OPS-R29`: this area's three files, as the operations area's port asks for them."""

    name = "identity"

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def files_for(self, *, viewer: Viewer) -> tuple[AFile, ...]:
        """`OPS-R29`: the three files an Owner's export holds, and nothing for anybody else."""
        async with self._database.repositories() as repositories:
            return await repositories.exporting.the_files(viewer=viewer)
