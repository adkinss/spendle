"""The asks for a reset, and the requests an Owner acts on: `IDN-R31`.

The ask is a rate limit and nothing else: `IDN-R31` allows three an hour from one client address,
and this is where that count and its window are decided, the way `IDN-R35`'s failures are decided in
`domain/sign_in.py`. The window *is* the limit — an ask an hour old has left it — so nothing is
deleted and nothing has to be written to refuse a fourth ask.

The link's own rules are `domain/links.py`'s and are tested in `test_links.py`; this file holds the
half of `IDN-R31` that a link does not have.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from spendle.identity.domain.links import (
    ASK_WINDOW,
    MAX_ASKS,
    ResetAsk,
    ResetRequest,
    fulfil_reset_request,
    new_ask,
    new_reset_request,
    over_the_ask_limit,
)
from spendle.shared.domain.errors import Conflict

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
ADDRESS = "203.0.113.7"
OTHER_ADDRESS = "198.51.100.4"
HOUSEHOLD = "household-1"
ALEX = "member-alex"


def an_ask(*, at: datetime, address: str = ADDRESS, id: str = "ask-1") -> ResetAsk:
    """One ask, as the route that answers it writes one."""
    return new_ask(id=id, client_address=address, now=at)


def a_request(*, at: datetime = NOW, id: str = "request-1") -> ResetRequest:
    """One pending request, as an ask that named a member makes one."""
    return new_reset_request(id=id, household_id=HOUSEHOLD, member_id=ALEX, now=at)


def test_IDN_R31_three_asks_inside_the_hour_are_allowed_and_a_fourth_is_not() -> None:
    """`IDN-R31`: the limit counts asks from the address, and it is three."""
    held = [
        an_ask(at=NOW - timedelta(minutes=offset), id=f"ask-{index}")
        for index, offset in enumerate((30, 20, 10))
    ]

    assert MAX_ASKS == 3
    # Two asks recorded, so a third is allowed; three recorded, so a fourth is refused.
    assert not over_the_ask_limit(held[:2], client_address=ADDRESS, now=NOW)
    assert over_the_ask_limit(held, client_address=ADDRESS, now=NOW)


def test_IDN_R31_an_ask_the_window_old_has_left_it() -> None:
    """`IDN-R31`: the hour is the window, and an ask an hour old no longer counts."""
    old = [an_ask(at=NOW - ASK_WINDOW, id=f"ask-{index}") for index in range(MAX_ASKS)]
    assert not over_the_ask_limit(old, client_address=ADDRESS, now=NOW)

    inside = [
        an_ask(at=NOW - ASK_WINDOW + timedelta(seconds=1), id=f"ask-{index}")
        for index in range(MAX_ASKS)
    ]
    assert over_the_ask_limit(inside, client_address=ADDRESS, now=NOW)


def test_IDN_R31_asks_from_another_address_do_not_count() -> None:
    """`IDN-R31`: the limit is one client address's, so a neighbour's asks are not its own."""
    theirs = [
        an_ask(at=NOW, address=OTHER_ADDRESS, id=f"ask-{index}") for index in range(MAX_ASKS + 2)
    ]
    assert not over_the_ask_limit(theirs, client_address=ADDRESS, now=NOW)


def test_IDN_R31_a_request_that_has_been_answered_cannot_be_answered_again() -> None:
    """`IDN-R31`: an Owner answers a *pending* request, and the second attempt is refused."""
    request = a_request()
    assert request.fulfilled_at is None

    answered = fulfil_reset_request(request, now=NOW + timedelta(minutes=5))
    assert answered.fulfilled_at == NOW + timedelta(minutes=5)
    with pytest.raises(Conflict):
        fulfil_reset_request(answered, now=NOW + timedelta(minutes=6))
