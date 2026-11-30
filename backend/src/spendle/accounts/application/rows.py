"""The row every act on a transaction reaches, and the account of a row the trail keeps.

`ACC-R20` gives the acts on a transaction to a member who may see the account it sits in, and
`ACC-R31` gives the acts on its *splits* to that same member, so every one of them begins the same
way: the row scoped to the viewer's household and then the account behind it, with `ACC-R11`'s
"as if it did not exist" as the whole of the refusal. What the trail then keeps of the row is
`ACC-R20` with `SPD-R28`: which row, in which account, for what amount, on what day — the act's own
account of it rather than a copy of the row.

They are here, rather than in the module of one of the acts that use them, because the split acts
and the transaction acts need the same two and neither act is the other's:
`spendle.accounts.application.transactions` and `spendle.accounts.application.splits` both import
this one, and this one imports neither, so nothing here can depend on an act.
"""

from __future__ import annotations

from spendle.accounts.application.accounts import readable_account
from spendle.accounts.application.ports import Repositories
from spendle.accounts.domain.errors import TransactionNotFound
from spendle.accounts.domain.transactions import Transaction
from spendle.shared.domain.viewer import Viewer


async def readable_transaction(
    repositories: Repositories,
    *,
    viewer: Viewer,
    transaction_id: str,
    deleted: bool = False,
) -> Transaction:
    """`ACC-R11`, `ACC-R12`: the row the viewer may reach, or the refusal absence gets.

    The row is scoped to the viewer's household, and then the account behind it is what decides: the
    visibility rules are a statement about accounts, and a transaction is as visible as the account
    it sits in — including the refusal, which is the one an id nobody holds gets.
    """
    held = await repositories.transactions.find_by_id(
        transaction_id, household_id=viewer.household_id, deleted=deleted
    )
    if held is None:
        raise TransactionNotFound()
    await readable_account(repositories, viewer=viewer, account_id=held.account_id)
    return held


def transaction_details(row: Transaction) -> dict[str, object]:
    """`ACC-R20` with `SPD-R28`: what the trail keeps of a transaction an act moved.

    The row itself survives a delete — the mark is what took it out — so the record is the act's own
    account of what happened: which row, in which account, for what amount, and where it sat.
    """
    return {
        "transaction_id": row.id,
        "account_id": row.account_id,
        "posted_date": row.posted_date.isoformat(),
        "amount_minor": row.amount.minor_units,
        "description": row.description,
        "origin": row.origin.value,
    }
