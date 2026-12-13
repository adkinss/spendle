"""Two reads the forecast area's projection is made of: `FCT-R32` and `FCT-R34`.

`FCT-R34` carries an account's balance forward a day at a time, and two of the four things it is
made of are this area's own: the rows the household is paid on — a pay schedule is read from them
(`FCT-R32`) — and the balance each account starts from (`ACC-R14`, `ACC-R15`). The forecast declares
the ports (`spendle.forecast.application.ports`) and the rows and the balances are this area's, so
this module is where the two are joined, the same arrangement as
`spendle.accounts.application.insights`.

**Both reads are scoped to the accounts the viewer may read, and made once.** `FCT-R37` makes the
schedule, the periods and every day of a line cover exactly the viewer's own accounts and say
nothing about any other (`SPD-R12`), so the scope is applied here — through `visible_accounts`, the
same rule every other read of this area applies — rather than left to a caller to remember. Two
readers of one household therefore get two sets of rows out of one query, and neither is told what
the other's holds.

**The rows cross as the record a repeating payment crosses as.** A household's income is a repeating
payment read the other way round (`FCT-R32`'s principle is `BIL-R01`'s), so what comes back is
`spendle.shared.domain.recurrence.RecurringRow` — the merchant `ACC-R24` normalizes, the account,
the date, the amount and the two flags `BIL-R08` names — and the mapping is written out here rather
than imported from the bills area's adapter, because no area reads another's layers (`PLAN.md` §3).
"""

from __future__ import annotations

from spendle.accounts.application.balances import balance_of
from spendle.accounts.application.ports import Database
from spendle.accounts.domain.transactions import Transaction, merchant_of
from spendle.accounts.domain.visibility import visible_accounts
from spendle.shared.domain.accounts import StartingBalance
from spendle.shared.domain.clock import Clock
from spendle.shared.domain.recurrence import RecurringRow
from spendle.shared.domain.viewer import Viewer


class ReadDepositRows:
    """`FCT-R32`: the household's live rows of money arriving, in the viewer's own scope."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> list[RecurringRow]:
        """The rows a pay schedule is read from, oldest first, over the viewer's own accounts.

        The household's rows are read once and filtered to the accounts the viewer may read, so a
        salary paid into an account they may not see is not in their answer at all — which is what
        makes a schedule read in one member's scope silent about another member's account
        (`FCT-R37`, `SPD-R12`).
        """
        async with self._database.repositories() as repositories:
            readable = {
                one.id
                for one in visible_accounts(
                    await repositories.accounts.all_in(viewer.household_id),
                    viewer_member_id=viewer.member_id,
                    grants_by_account=await repositories.grants.by_account(viewer.household_id),
                )
            }
            held = await repositories.transactions.live_deposits_of_household(viewer.household_id)
        return [_as_a_repeating_row(one) for one in held if one.account_id in readable]


class ReadStartingBalances:
    """`FCT-R34`: the balance each account the viewer may read starts a line from."""

    def __init__(self, *, database: Database, clock: Clock) -> None:
        self._database = database
        self._clock = clock

    async def __call__(self, *, viewer: Viewer) -> list[StartingBalance]:
        """`ACC-R14` to `ACC-R16`: one record per account the viewer may read, balance and all.

        The balance is `balance_of`, the one function that decides which rows a balance is made of —
        a linked account's latest snapshot (`ACC-R14`) or a manual account's opening balance plus
        the rows it holds (`ACC-R15`) — so a line a forecast draws starts from the very figure the
        accounts screen shows beside the same account. An account no source has reported a balance
        for crosses with nothing rather than with a nought (`ACC-R16`, `FCT-R25`).
        """
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            held = visible_accounts(
                await repositories.accounts.all_in(viewer.household_id),
                viewer_member_id=viewer.member_id,
                grants_by_account=await repositories.grants.by_account(viewer.household_id),
            )
            records: list[StartingBalance] = []
            for one in held:
                balance = await balance_of(repositories, one, now=now)
                records.append(
                    StartingBalance(
                        account_id=one.id,
                        name=one.name,
                        balance=None if balance is None else balance.amount,
                    )
                )
        return records


def _as_a_repeating_row(row: Transaction) -> RecurringRow:
    """One transaction as a repeating payment is read (`BIL-R01`, `FCT-R32`).

    The category crosses as the id it is, and not as a mark: which ids are the income kind's is the
    categories area's answer (`CAT-R01`), so the forecast reads the mark for itself against the ids
    it is given (`spendle.forecast.domain.schedule`) rather than being handed a decision made here.
    The two link flags come with the row the read handed over (`ACC-R28`, `ACC-R74`), and the
    funding of a paid-through pair is the one of the two ends that repeats nothing.
    """
    return RecurringRow(
        transaction_id=row.id,
        account_id=row.account_id,
        merchant=merchant_of(row.description),
        posted_date=row.posted_date,
        amount_minor=row.amount.minor_units,
        category_id=row.category_id,
        part_of_a_transfer=row.is_in_transfer,
        funding_of_a_paid_through_pair=row.is_the_funding,
        left_out_of_reports=row.excluded_from_reports,
    )
