"""What a `VIEWER` may do on the insights screen, and what is refused: `INS-S28`'s rest, 7.4f.

Slice 7.4's sixth task's other half. 7.4a proved the first — a `VIEWER` may dismiss and snooze,
because `INS-R25` makes a state a preference about their own view rather than a change to the money
— and this proves the rest of the same scenario: "WHEN they attempt to change a bill or a
transaction through the insights screen, THEN that is refused by role".

**Why that change is driven here rather than added to this area.** The approved `viewer.html`
answers the second half in words: "refused by role: no control for it exists on this screen, for
anyone". This area owns no write of money at all — its two acts are the role-free ones — so the
refusal is the owning area's (`ACC-R13`, `BIL-R13`, `IDN-R50`), and what is proven here is the way
it is reached from a finding: the evidence an insight rests on names the transactions and the
bills, and a `VIEWER` who tries to change *those rows* is refused by role before anything is read.
Each area proves its own guard; what this proves is that the rows behind a finding are behind them
too, so the insights screen is no way around either. The forecast's `FCT-S24` is the precedent, and
it makes the same crossing through the bills route because its own area has one.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date

import pytest

from spendle.accounts.adapters.database import create_database as accounts_database
from spendle.accounts.adapters.exporting import SqlTheAccountFiles
from spendle.accounts.application.transactions import EditTransaction
from spendle.accounts.domain.transactions import TransactionChanges
from spendle.bills.adapters.matching import SqlBillMatching
from spendle.bills.application.bills import BILL_CHANGED_KIND
from spendle.bills.domain.bills import BillChanges
from spendle.categories.adapters.choosing import SqlRuleCategories
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.insights.application.states import ReadOneInsight
from spendle.insights.domain.insight import EvidenceKind
from spendle.insights.domain.states import State
from spendle.shared.domain.errors import Forbidden
from spendle.shared.domain.viewer import Role, Viewer
from spendle.sync.adapters.reported import SqlReportedNames
from spendle.tags.adapters.on_transactions import SqlTransactionTags
from tests.support import accounts as accounts_support
from tests.support import bills as bills_support
from tests.support import identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.insights import (
    NOW,
    TheHousehold,
    a_finding_to_act_on,
    add_member,
    committed,
    our_database,
    the_acts_of_kind,
    the_viewer,
)

#: `BIL-R13`: the bill the Owner adds so that the Viewer has one to try to change.
A_BILL_TO_CHANGE = "RENT - Northfield Property"
#: `ACC-R18`: the description the arrangement wrote on every charge the finding rests on, which each
#: refused change must have left alone.
THE_CHARGE_DESCRIPTION = "MONTHLY ACCOUNT FEE"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`IDN-R01`)."""
    asyncio.run(identity.truncate(database))


async def add_a_viewer(database: TestDatabase, household: TheHousehold) -> Viewer:
    """`INS-R25`, `IDN-R13`: a second member of the household, who may only read."""
    async with committed(database) as connection:
        member_id = await add_member(connection, household.household_id, role="VIEWER", name="Vic")
    return the_viewer(household, member_id, role=Role.VIEWER)


@asynccontextmanager
async def the_accounts_acts(database: TestDatabase) -> AsyncIterator[EditTransaction]:
    """`ACC-R21`: the accounts area's own act over its own database, as the root builds it.

    The trail, the category rules and the bill matching are handed in exactly as the composition
    root hands them (`PLAN.md` section 3), so the act below is the one a route would drive rather
    than a narrower stand-in for it.
    """
    rows = accounts_database(
        database.url,
        trail=SqlAuditTrail,
        rules=SqlRuleCategories,
        matching=SqlBillMatching,
        reported_names=SqlReportedNames,
        exporting=SqlTheAccountFiles,
        transaction_tags=SqlTransactionTags,
    )
    try:
        yield EditTransaction(database=rows, clock=FixedClock(NOW))
    finally:
        await rows.dispose()


@pytest.mark.anyio
async def test_INS_S28_a_viewers_change_of_a_bill_or_a_transaction_is_refused_by_role(
    database: TestDatabase,
) -> None:
    """`INS-S28`, `INS-R25`, `IDN-R50`: the Viewer reads, and every change of money is refused.

    One household with a fees finding, and a second member who may only read. The Viewer sees the
    finding — which is what the scenario's act is on, and 7.4a holds that they may act on it — and
    then tries to change the rows it names: the charges the finding rests on, one at a time, and a
    bill the Owner added beside them. Each attempt is refused with the role's own refusal
    (`IDN-R50`), nothing is written, and no money-changing act reaches the trail — the same three
    facts the bills area's `BIL-S25` and the accounts area's own tests assert about their guards,
    and reached here from the evidence of a finding rather than from a route.
    """
    household, finding = await a_finding_to_act_on(database)
    viewer = await add_a_viewer(database, household)
    owner = the_viewer(household, household.member_id)

    async with our_database(database) as (mine, clock):
        seen = await ReadOneInsight(database=mine, clock=clock)(
            viewer=viewer, insight_id=finding.id
        )
    assert seen.state is State.OPEN

    transactions = [
        one.reference for one in finding.evidence if one.kind is EvidenceKind.TRANSACTION
    ]
    assert transactions, "the finding rests on the charges, so it names the rows to change"

    refusals = []
    async with the_accounts_acts(database) as edit_transaction:
        for transaction_id in transactions:
            with pytest.raises(Forbidden) as refused:
                await edit_transaction(
                    viewer=viewer,
                    transaction_id=transaction_id,
                    changes=TransactionChanges(
                        sent=frozenset({"description"}), description="the Viewer's change"
                    ),
                )
            refusals.append(refused.value)

    async with bills_support.acts_on(database) as bills:
        by_hand = await bills.add(
            viewer=owner,
            description=A_BILL_TO_CHANGE,
            expected_amount_minor=-180000,
            cadence=None,
            next_due_date=date(2027, 1, 15),
            account_id=household.account_id,
        )
        with pytest.raises(Forbidden) as refused:
            await bills.change(
                viewer=viewer,
                bill_id=by_hand.id,
                changes=BillChanges(
                    sent=frozenset({"description"}), description="the Viewer's change"
                ),
            )
        refusals.append(refused.value)

    assert {(one.code, one.role) for one in refusals} == {("forbidden", Role.VIEWER)}
    assert len(refusals) == len(transactions) + 1

    for transaction_id in transactions:
        row = await accounts_support.transaction_row(database, transaction_id)
        assert row is not None, transaction_id
        assert row["description"] == THE_CHARGE_DESCRIPTION
    still = await bills_support.bill_row(database, by_hand.id)
    assert still is not None
    assert still["description"] == A_BILL_TO_CHANGE
    assert await the_acts_of_kind(database, BILL_CHANGED_KIND) == []
