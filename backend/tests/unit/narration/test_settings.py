"""The rules of the narration settings: `LLM-R03`, `R07` and `R10` (slice 10.2).

Three rules, and each is a pure function of what it is handed, so they are held here rather than
through a route: the shape of a base URL and the scheme rule of `LLM-R07`, which is about the
addresses a host resolves to — the resolution is the adapter's, and this file hands the rule the
addresses it would have found — and the daily limit of `LLM-R10`, whose reset is the household's own
midnight (`SPD-R06`). What is *not* here is anything that reads or writes: the settings themselves
are held through the routes in `tests/integration/narration/test_the_settings.py`, against the real
database (`PLAN.md` section 4).
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from spendle.narration.domain.errors import BaseUrlNotAllowed, DailyLimitReached
from spendle.narration.domain.settings import (
    check_base_url,
    check_base_url_is_local,
    check_daily_limit,
    require_room,
    the_limit_resets_at,
)
from spendle.shared.domain.errors import ValidationFailed

#: 16 Nov 2026, 02:30 UTC, which is 21:30 on the 15th in New York: late enough that the household's
#: own day and UTC's are not the same day, which is what the reset of `LLM-R10` is about.
NOW = datetime(2026, 11, 16, 2, 30, tzinfo=UTC)
NEW_YORK = "America/New_York"
#: `SPD-R06`: 16 Nov 2026, 00:00 in New York, which is 05:00 UTC — the moment `LLM-R10` resets at.
THE_NEXT_MIDNIGHT = datetime(2026, 11, 16, 5, 0, tzinfo=UTC)
#: A public address, as the rule sees one: what `api.example.com` resolves to.
PUBLIC = "93.184.216.34"


def test_LLM_S06_an_https_address_is_accepted() -> None:
    """`LLM-R06`, `LLM-R07`: the address of a public service needs no address rule at all."""
    assert check_base_url("https://api.example.com/v1") == "https://api.example.com/v1"
    assert check_base_url("https://api.example.com") == "https://api.example.com"


def test_LLM_S06_a_plain_http_address_is_accepted_when_its_host_is_local() -> None:
    """`LLM-R07`: a local model on the household's own network is the whole reason for the rule."""
    for address in ("127.0.0.1", "192.168.1.50", "10.0.0.4", "172.16.9.9"):
        check_base_url_is_local(f"http://{address}:11434/v1", [address])


def test_LLM_S06_a_plain_http_address_to_a_public_host_is_refused_by_the_scheme_rule() -> None:
    """`LLM-R07`: `http://api.example.com/v1` is refused, and the sentence says why.

    The rule is about the addresses the name resolves to, so the name the scenario uses is handed
    the address it resolves to: a public service may not be reached in the clear.
    """
    with pytest.raises(BaseUrlNotAllowed) as refused:
        check_base_url_is_local("http://api.example.com/v1", [PUBLIC])

    assert "api.example.com" in str(refused.value), "the refusal does not name the host"
    assert PUBLIC in str(refused.value), "the refusal does not name the address"
    assert "https" in str(refused.value), "the refusal does not say what to do instead"
    assert refused.value.field == "base_url"


def test_LLM_S06_a_name_that_resolves_to_two_addresses_is_judged_by_both() -> None:
    """`LLM-R07`: a public address beside a private one is refused for the private one's neighbour.

    A name that answers with a public address and a private one is a name that can be made to reach
    the private one, which is the same reading `SYN-R03` makes of a claim address.
    """
    with pytest.raises(BaseUrlNotAllowed):
        check_base_url_is_local("http://both.example.com/v1", [PUBLIC, "192.168.1.50"])


def test_LLM_R03_a_base_url_is_an_address_and_carries_no_credentials() -> None:
    """`LLM-R03`, `LLM-R08`: the shape a base URL has to have before the scheme rule is asked.

    A key belongs in the `Authorization` header and nowhere else (`LLM-R08`), so an address that
    carries a user name or a password is refused rather than stored: the audit record of a change
    writes the base URL, and a record may not be the place a credential appears.
    """
    for wrong in (
        "",
        "   ",
        "ftp://api.example.com/v1",
        "api.example.com/v1",
        "https://",
        "https://user:secret@api.example.com/v1",
        "https://api.example.com/v1?key=secret",
    ):
        with pytest.raises(ValidationFailed) as refused:
            check_base_url(wrong)

        assert "secret" not in str(refused.value), f"{wrong!r} was refused by quoting it whole"


def test_LLM_R03_the_daily_limit_is_at_least_one() -> None:
    """`LLM-R03`: the limit defaults to 20, and a limit of nothing is not a limit.

    Off is what the switch is for (`LLM-R01`), so a limit of zero is refused rather than read as
    another way to say the same thing.
    """
    assert check_daily_limit(20) == 20
    assert check_daily_limit(1) == 1

    with pytest.raises(ValidationFailed) as refused:
        check_daily_limit(0)

    assert "1" in str(refused.value)


def test_LLM_R10_the_limit_resets_at_the_households_next_midnight() -> None:
    """`LLM-R10` with `SPD-R06`: the day the limit counts is the household's own, not UTC's.

    At 21:30 on the 15th in New York, UTC is already on the 16th, so a reset computed from UTC would
    name a moment in the past and refuse the household for a day that has not begun.
    """
    assert the_limit_resets_at(NOW, NEW_YORK) == THE_NEXT_MIDNIGHT
    assert the_limit_resets_at(NOW, "UTC") == datetime(2026, 11, 17, 0, 0, tzinfo=UTC)


def test_LLM_R10_the_twenty_first_narration_is_refused_with_the_moment_it_resets() -> None:
    """`LLM-S03`: the refusal names when the limit resets, in the household's own clock.

    The moment travels twice, for the reason `SYN-R22`'s refusal does: as the words a member reads,
    and as an instant a screen renders itself (`SPD-R05`).
    """
    require_room(19, limit=20, resets_at=THE_NEXT_MIDNIGHT, zone=NEW_YORK)

    with pytest.raises(DailyLimitReached) as refused:
        require_room(20, limit=20, resets_at=THE_NEXT_MIDNIGHT, zone=NEW_YORK)

    assert "20" in str(refused.value), "the refusal does not name the limit"
    assert "16 Nov 2026, 00:00" in str(refused.value), "the refusal does not name the reset"
    assert refused.value.details() == {"resets_at": THE_NEXT_MIDNIGHT.isoformat()}
