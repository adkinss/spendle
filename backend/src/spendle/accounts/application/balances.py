"""The balance of one account, over the ports: `ACC-R14` to `ACC-R16`.

One function, and it is the only place that decides which rows a balance is made of: a manual
account is its opening balance plus the amounts of the rows it still holds (`ACC-R15`, `ACC-R20`),
and a linked account is the latest snapshot by balance date, with the time it was taken and the
time it was last synced (`ACC-R14`, `ACC-R16`). Which of the two applies is a fact about the
account (`ACC-R01`'s connection), so a caller never has to know.
"""

from __future__ import annotations

from datetime import datetime

from spendle.accounts.application.ports import Repositories
from spendle.accounts.domain.accounts import Account
from spendle.accounts.domain.balances import AccountBalance


async def balance_of(
    repositories: Repositories, account: Account, *, now: datetime
) -> AccountBalance | None:
    """`ACC-R16`: this account's balance as a reader is shown it, or nothing when none is known.

    `None` is only a linked account no sync has reported on. A manual account always has a balance —
    its opening balance, computed at `now` — so the two cases are not the same absence, and a caller
    that shows a figure shows the one it got.
    """
    if account.is_linked:
        return AccountBalance.of_snapshots(await repositories.snapshots.for_account(account.id))
    return AccountBalance.computed(
        account.opening_balance,
        await repositories.transactions.amounts_for(account.id),
        now=now,
    )
