"""The bills area's side of the insights read: `INS-R07`, `INS-R13`, `INS-R15`, `INS-R21`.

The insights area declares the port (`spendle.insights.application.ports.BillsReader`) and the
rows are this area's, so this is where the two are joined — the same arrangement as
`spendle.bills.adapters.forecast` and `spendle.accounts.adapters.insights`, and for the same
reason: no area reaches into another's layers (`PLAN.md` section 3), so a crossing is a small
adapter in the area that owns the reading, and what passes between them is a record both can
name (`spendle.shared.domain.billing`).


This adds nothing to the read it stands in front of: `ReadTheBillsForTheInsights` is this
area's own use case over this area's own database. It is a named class and not a bare callable
because the composition root hands over one thing with one name, which is what `PLAN.md`
section 3 asks an adapter to be.

"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.bills.adapters.bills import SqlBills
from spendle.bills.application.insights import ReadTheBillsForTheInsights
from spendle.bills.application.ports import ReadableAccounts
from spendle.bills.domain.visibility import is_readable
from spendle.shared.domain.billing import BillsAsRead
from spendle.shared.domain.timezone import Zone


class BillsForTheInsights:
    """`INS-R07`, `INS-R15`, `INS-R19`: this area's rows, as a rule reads them."""

    def __init__(self, *, read: ReadTheBillsForTheInsights) -> None:
        self._read = read

    async def all_for_the_insights(self, *, household_id: str, zone: Zone) -> BillsAsRead:
        """`INS-R07`, `INS-R15`, `INS-R18`, `INS-R19`: the rows a rule may read, and the rest."""
        return await self._read(household_id=household_id, zone=zone)


class ReadableBillsForTheInsights:
    """`INS-R13`, `BIL-R36`: which of the bills a finding cites this member may read.

    The rule is this area's own — a bill is readable by whoever may read the account it sits in, and
    a bill in no account is everybody's (`spendle.bills.domain.visibility`) — and it is read through
    `is_readable` rather than written again as a condition on the query, which is the same reason
    `spendle.accounts.adapters.scope` holds one copy of `ACC-R09` for four readers: two copies of a
    visibility rule are two chances to disagree about who may see what. Which accounts a member may
    read is *not* this area's to decide either: the ids come from the `ReadableAccounts` reader the
    composition root hands in, exactly as they do for this area's own bill list (`BIL-R36`) — an
    adapter here may not reach into the accounts area's adapters, and `tests/unit/test_layering.py`
    fails the build over it, which is how this class came to take that reader rather than build one.

    The household's bills are read once and filtered, rather than selected by the ids in hand: the
    rule takes a bill and a set of accounts, and a query that spelled it out would be the second
    copy this class exists to avoid. A household's bills are a handful of rows, and the read is one
    per list.
    """

    def __init__(self, connection: AsyncConnection, *, readable: ReadableAccounts) -> None:
        self._bills = SqlBills(connection)
        self._readable = readable

    async def among(
        self, references: Sequence[str], *, household_id: str, member_id: str
    ) -> frozenset[str]:
        """`INS-R13`, `BIL-R36`: these references, keeping the bills this member may read."""
        if not references:
            return frozenset()
        readable = await self._readable.ids_of_the_accounts_the_member_may_read(
            household_id=household_id, member_id=member_id
        )
        wanted = set(references)
        return frozenset(
            one.id
            for one in await self._bills.all_of_household(household_id)
            if str(one.id) in wanted and is_readable(one, readable_account_ids=readable)
        )
