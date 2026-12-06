"""Reading the trail: `IDN-R49`, `IDN-R51` and `IDN-R53`.

One use case, and it is the only reader of the audit trail in the application. Who may read is
decided before anything is read (`IDN-R50`, `IDN-R53`), and the read is scoped by the household of
the viewer asking (`IDN-R49`).

A record is answered with the member behind it as that member stands *now*: the record holds an id
and not a copy of a name, which is what keeps `IDN-R52`'s promise that no later act rewrites an
earlier record. An act with no member behind it — a failed sign-in for a login name nobody holds —
carries nothing there.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from spendle.identity.application.ports import Database
from spendle.identity.application.who_is_asking import Asking
from spendle.identity.domain.audit import (
    AuditRecord,
    TheDatesAnOwnerAskedFor,
    require_an_owner_who_may_read,
)
from spendle.identity.domain.members import Member
from spendle.shared.domain.pagination import Page, paginate


@dataclass(frozen=True)
class AuditEntry:
    """`IDN-R51`: one record, and the member behind it as that member stands now."""

    record: AuditRecord
    acting_member: Member | None


class ReadAuditTrail:
    """`IDN-R51`, `IDN-R53`, `OPS-R36`: the household's acts, in pages, for an active Owner."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(
        self,
        asking: Asking,
        *,
        kind: str | None = None,
        member_id: str | None = None,
        since: date | None = None,
        until: date | None = None,
        limit: int,
        offset: int,
    ) -> Page[AuditEntry]:
        """One page of the acts of this household, as `OPS-R36`'s four filters narrow them.

        Who may read is decided before anything is read (`IDN-R50`, `IDN-R53`), so a Member is told
        they may not rather than told which days the household has been busy on. The window is the
        household's own (`SPD-R06`) and is refused when it runs backwards, and the page is taken
        over the records the filters matched rather than over the window's own rows — a client that
        is told `total` can draw a pager without counting what it holds.

        The window is the caller's, because no requirement sets a page size: `pagination.py` has no
        default to hide one, and the approved `audit.html` is what decides how many rows a page is.
        """
        require_an_owner_who_may_read(asking.member)
        not_before, before = TheDatesAnOwnerAskedFor(since=since, until=until).the_window(
            asking.household.time_zone
        )

        async with self._database.repositories() as repositories:
            records = await repositories.audit.read(
                asking.household.id,
                kind=kind,
                member_id=member_id,
                not_before=not_before,
                before=before,
            )
            household = await repositories.members.all_in(asking.household.id)

        named = {member.id: member for member in household}
        return paginate(
            [
                AuditEntry(
                    record=record,
                    acting_member=(
                        None
                        if record.acting_member_id is None
                        else named.get(record.acting_member_id)
                    ),
                )
                for record in records
            ],
            limit=limit,
            offset=offset,
        )
