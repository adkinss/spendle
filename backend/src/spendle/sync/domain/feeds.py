"""One feed for one account: `SYN-R19`, `SYN-R59` to `SYN-R62`. A feed is the mapping of a reported
account to a Spendle account. Nothing here talks to a bank or to a database. Three rules are facts
about records, so they are decided here and read by the acts and by the form alike: what makes one
Plaid account the twin of another, which types of an existing account a service may feed, and which
rows the switch-over date keeps out of a feed.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from spendle.sync.domain.errors import ExistingAccountCannotBeFed
from spendle.sync.domain.mapping import ReportedAccount
from spendle.sync.domain.services import Service, the_type_the_account_of

#: `SYN-R15`, `ACC-R02`: the one type of an account that is a balance kept at a payment service.
THE_BALANCE_TYPE = "WALLET"


@dataclass(frozen=True)
class FeedableAccount:
    """`SYN-R60`: an account of the household as a mapping reads it, in plain values.

    The accounts area owns the row, so what crosses the port is what the rules need and no more:
    the account's name and type, whether it is active, and the newest posted date among its live
    rows, which is the switch-over date a mapping onto it records (`SYN-R62`).
    """

    id: str
    name: str
    type: str
    is_active: bool
    newest_posted_date: date | None
    #: `SYN-R62`: the connection the account is linked to, which is the one that fed it before when
    #: a new feed takes it. Nothing for an account made by hand.
    linked_connection_id: str | None = None


def looks_like_a_twin(account: ReportedAccount, other: ReportedAccount) -> bool:
    """`SYN-R19`, `PLD-R12`: whether `account` looks like `other`, which another connection feeds.

    Two logins at one bank give one account two ids, so Plaid's twin is read from the same
    institution, the same last digits and the same type, which is `kind` and `subtype` together.
    A fact that is not stated matches nothing, not even another fact that is not stated: nothing
    is guessed (`docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md`, item
    6). An account is never the twin of one of its own connection. A service whose ids are the
    same across connections is read by the duplicate rule (`mapping_of`), which is `SYN-R19`'s
    first half.
    """
    if account.connection_id == other.connection_id:
        return False
    pairs = (
        (account.institution, other.institution),
        (account.mask, other.mask),
        (account.kind, other.kind),
        (account.subtype, other.subtype),
    )
    return all(
        mine is not None and theirs is not None and _same(mine, theirs) for mine, theirs in pairs
    )


def _same(one: str, other: str) -> bool:
    """Two words a bank gave, read as the same when they differ in case or edge spaces only."""
    return one.strip().casefold() == other.strip().casefold()


def the_service_may_feed(*, type: str, service: Service) -> bool:
    """`SYN-R60`, `SYN-R15`: whether an account of this type is one the service may feed.

    A service whose one reported account is a balance feeds a `WALLET` and nothing else. A bank
    feeds every type but a `WALLET`.
    """
    wanted = the_type_the_account_of(service)
    if wanted is None:
        return type.strip().upper() != THE_BALANCE_TYPE
    return type.strip().upper() == wanted


def require_a_type_the_service_may_feed(*, type: str, service: Service) -> None:
    """`SYN-R60`: the refusal of an existing account whose type the service may not feed."""
    if the_service_may_feed(type=type, service=service):
        return
    wanted = the_type_the_account_of(service)
    if wanted is None:
        raise ExistingAccountCannotBeFed(
            "A bank cannot feed a wallet. Choose a checking, savings, credit card, cash or loan"
            " account."
        )
    raise ExistingAccountCannotBeFed(
        "This service keeps one balance, so it can feed only an account of the type Wallet."
    )


def require_an_active_account(account: FeedableAccount) -> None:
    """`SYN-R60`: only an active account takes a feed."""
    if not account.is_active:
        raise ExistingAccountCannotBeFed(
            "This account is archived. Choose an active account to take the feed."
        )


def the_feed_of(account_id: str, fed: Sequence[ReportedAccount]) -> ReportedAccount | None:
    """`SYN-R59`: the mapped reported account that feeds this Spendle account, or nothing."""
    return next((one for one in fed if one.spendle_account_id == account_id), None)


def is_before_the_switch(posted: date, switch_over: date | None) -> bool:
    """`SYN-R62`: a row dated on or before the switch-over date is one the new feed does not store.

    A feed with no switch-over date, which is an account that held no rows, keeps every row.
    """
    return switch_over is not None and posted <= switch_over
