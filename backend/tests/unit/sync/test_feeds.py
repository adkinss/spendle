"""One feed for one account, as rules: `SYN-R19`, `SYN-R59` to `SYN-R62` (slice 27.7).

No route, no socket and no database. Three rules are judged over records: what makes a Plaid account
a twin of another (`SYN-R19`, `PLD-R12`), which type of an existing account a service may feed
(`SYN-R60`, `SYN-R15`), and which of a feed's rows the switch-over date keeps out (`SYN-R62`).
`tests/integration/sync/test_one_feed.py` is the same rules as an Owner reaches them.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from spendle.shared.domain.errors import ValidationFailed
from spendle.sync.domain.errors import ExistingAccountCannotBeFed
from spendle.sync.domain.feeds import (
    is_before_the_switch,
    looks_like_a_twin,
    require_a_type_the_service_may_feed,
)
from spendle.sync.domain.mapping import ReportedAccount, ReportedAccountState
from spendle.sync.domain.services import Service

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


def a_plaid_account(
    *,
    id: str = "reported-1",
    connection_id: str = "connection-sam",
    source_account_id: str = "acc-1",
    institution: str | None = "First Platypus Bank",
    mask: str | None = "4821",
    kind: str | None = "depository",
    subtype: str | None = "checking",
) -> ReportedAccount:
    """One reported account as Plaid states it (`PLD-R12`)."""
    return ReportedAccount(
        id=id,
        connection_id=connection_id,
        source_account_id=source_account_id,
        conn_id="item",
        name="Plaid Checking",
        currency="USD",
        state=ReportedAccountState.UNMAPPED,
        reported_at=NOW,
        institution=institution,
        mask=mask,
        kind=kind,
        subtype=subtype,
    )


def test_SYN_S63_the_same_institution_mask_and_type_are_a_twin() -> None:
    """`SYN-R19`, `PLD-R12`: two logins give one account two ids, so the id is not what is read."""
    first = a_plaid_account()
    second = a_plaid_account(
        id="reported-2", connection_id="connection-alex", source_account_id="x"
    )
    assert looks_like_a_twin(second, first)
    assert looks_like_a_twin(first, second)


@pytest.mark.parametrize(
    "change",
    [
        {"institution": "Second Platypus Bank"},
        {"mask": "9999"},
        {"kind": "credit"},
        {"subtype": "savings"},
    ],
)
def test_SYN_S63_one_difference_in_the_three_facts_is_not_a_twin(change: dict[str, str]) -> None:
    """`SYN-R19`: institution, last digits and type are each part of *looks like*."""
    other = a_plaid_account(id="reported-2", connection_id="connection-alex", **change)
    assert not looks_like_a_twin(other, a_plaid_account())


def test_SYN_S63_an_account_that_states_no_last_digits_is_never_a_twin() -> None:
    """`SYN-R19`: nothing is guessed. A missing fact matches nothing, not even a missing one."""
    none_1 = a_plaid_account(mask=None)
    none_2 = a_plaid_account(id="reported-2", connection_id="connection-alex", mask=None)
    assert not looks_like_a_twin(none_1, none_2)
    assert not looks_like_a_twin(
        a_plaid_account(institution=None), a_plaid_account(institution=None)
    )


def test_SYN_S63_an_account_is_not_the_twin_of_a_row_of_its_own_connection() -> None:
    """`SYN-R19`: a twin is *another* connection's account."""
    assert not looks_like_a_twin(a_plaid_account(), a_plaid_account(id="reported-2"))


def test_SYN_R60_a_bank_may_feed_every_type_but_a_wallet() -> None:
    """`SYN-R60`, `SYN-R15`: never a `WALLET` for a bank."""
    for service in (Service.SIMPLEFIN, Service.PLAID):
        for kind in ("CHECKING", "SAVINGS", "CREDIT_CARD", "CASH", "LOAN"):
            require_a_type_the_service_may_feed(type=kind, service=service)
        with pytest.raises(ExistingAccountCannotBeFed) as refused:
            require_a_type_the_service_may_feed(type="WALLET", service=service)
        assert isinstance(refused.value, ValidationFailed)
        assert refused.value.code == "existing_account_cannot_be_fed"


def test_SYN_R60_a_payment_service_may_feed_a_wallet_and_nothing_else() -> None:
    """`SYN-R60`, `SYN-R15`: a service whose account is a balance feeds a `WALLET` only."""
    for service in (Service.PAYPAL, Service.VENMO):
        require_a_type_the_service_may_feed(type="WALLET", service=service)
        with pytest.raises(ExistingAccountCannotBeFed):
            require_a_type_the_service_may_feed(type="CHECKING", service=service)


def test_SYN_S62_a_row_on_or_before_the_switch_over_date_is_before_the_switch() -> None:
    """`SYN-R62`: the day itself is before the switch, and the day after is not."""
    switch = date(2026, 11, 30)
    assert is_before_the_switch(date(2026, 11, 29), switch)
    assert is_before_the_switch(date(2026, 11, 30), switch)
    assert not is_before_the_switch(date(2026, 12, 1), switch)


def test_SYN_R62_a_feed_with_no_switch_over_date_keeps_every_row() -> None:
    """`SYN-R62`: an account that held no rows has none, so nothing is before it."""
    assert not is_before_the_switch(date(1999, 1, 1), None)
