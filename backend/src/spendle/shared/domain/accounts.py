"""One account and the balance a projection starts from, crossed from the accounts area: `FCT-R34`.

`FCT-R34` makes a running balance begin at *the account's current balance at the reference date*,
and `ACC-R14` and `ACC-R15` are the two rules that say what that is: a linked account's latest
snapshot by balance date, and a manual account's opening balance plus the amounts of the rows it
still holds. Neither is a forecast's to compute and neither is a forecast's to read directly — the
balances are the accounts area's own answer — so what crosses the boundary is this record, here
rather than in either area because both name it, for the reason
`spendle.shared.domain.commitments` and `spendle.shared.domain.totals` are here (`PLAN.md` §3).

**The balance may be absent, and absent is not nought.** A linked account no sync has ever reported
a snapshot for has no balance at all (`ACC-R14`, `ACC-R16`), which is a different fact from an
account that holds nothing — and a projection that called it nought would draw a line through money
nobody ever reported. The accounts area's own net-worth read makes the same distinction
(`spendle.accounts.domain.net_worth`), and `FCT-R25` is what a forecast does with it: an absence it
can be told about is named, and an account it cannot carry is one no line is drawn for.

**The name is here because a panel names the account it draws.** `DSH-R25` asks the dashboard's
cash-flow panel to say which account its running balance covers, and the account a figure is about
is a fact of the figure rather than a second read (`SPD-R36`); a record of this shape will grow if
a screen needs another fact of the same account, exactly as `CommittedOccurrence` grew its category.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.shared.domain.money import Money


@dataclass(frozen=True)
class StartingBalance:
    """`FCT-R34`: one account the viewer may read, and the balance a line starts from."""

    account_id: str
    name: str
    #: `ACC-R14`, `ACC-R16`: the balance, or nothing when no source has ever reported one.
    balance: Money | None

    @property
    def has_no_balance(self) -> bool:
        """`FCT-R25`: whether there is no balance to carry, which is not a balance of nought."""
        return self.balance is None
