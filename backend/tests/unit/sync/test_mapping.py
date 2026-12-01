"""The mapping, as rules: `SYN-R15` to `SYN-R20` (slice 3.5). No route, no socket and no database: a
record as `SYN-R14` stores one, and the three refusals a mapping meets — a currency that is not the
household's, a reported account that is already mapped, and a source account another connection
already feeds. `tests/integration/sync/test_mapping.py` is the same rules as a member reaches them,
and `SYN-S15` is deliberately not here: its "WHEN the sync runs" needs the sync, which is slice
3.6's, and a test may not hold a rule whose act does not exist yet.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from spendle.shared.domain.errors import Conflict, ValidationFailed
from spendle.sync.domain.errors import (
    DuplicateReportedAccount,
    ReportedAccountAlreadyMapped,
    ReportedAccountCurrencyIsNotTheHouseholds,
    ReportedAccountIsNotMapped,
)
from spendle.sync.domain.mapping import (
    THE_HOUSEHOLDS_CURRENCY,
    ReportedAccount,
    ReportedAccountState,
    is_no_longer_reported,
    mapping_of,
    require_a_mapping_to_remove,
    require_mappable,
    require_no_duplicate,
    require_the_households_currency,
    summarize,
)

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
EARLIER = datetime(2026, 11, 21, 6, 14, tzinfo=UTC)
NORTHFIELD = "connection-northfield"
COASTAL = "connection-coastal"


def reported(
    *,
    id: str = "row-1",
    connection_id: str = NORTHFIELD,
    source_account_id: str = "1291-8823",
    name: str = "Everyday Checking",
    currency: str = "USD",
    state: ReportedAccountState = ReportedAccountState.UNMAPPED,
    reported_at: datetime = NOW,
    spendle_account_id: str | None = None,
) -> ReportedAccount:
    """One reported account as `SYN-R14` stores one, with the fields a test changes."""
    return ReportedAccount(
        id=id,
        connection_id=connection_id,
        source_account_id=source_account_id,
        conn_id="CON-NORTHFIELD",
        name=name,
        currency=currency,
        state=state,
        reported_at=reported_at,
        spendle_account_id=spendle_account_id,
    )


def test_SYN_R15_only_a_mapped_account_is_synced() -> None:
    """`SYN-R15`: the three decisions, and the one of them a sync reads."""
    assert reported(state=ReportedAccountState.MAPPED, spendle_account_id="a-1").is_synced is True
    for decided in (ReportedAccountState.UNMAPPED, ReportedAccountState.IGNORED):
        assert reported(state=decided).is_synced is False, f"{decided.value} would be synced"


def test_SYN_R18_a_reported_account_maps_to_exactly_one_spendle_account() -> None:
    """`SYN-R18`: mapping the same reported account twice is refused, and nothing is written."""
    with pytest.raises(ReportedAccountAlreadyMapped) as refusal:
        require_mappable(reported(state=ReportedAccountState.MAPPED, spendle_account_id="a-1"))
    assert refusal.value.code == "reported_account_already_mapped"
    assert isinstance(refusal.value, Conflict)
    # The two states a mapping is still open to: nothing decided, and the one `SYN-R16` keeps
    # re-offerable.
    require_mappable(reported())
    require_mappable(reported(state=ReportedAccountState.IGNORED))


def test_SYN_R16_an_ignored_account_may_be_mapped_later() -> None:
    """`SYN-R16`: ignoring is a decision and not a deletion, so the offer comes back."""
    require_mappable(reported(state=ReportedAccountState.IGNORED))


def test_SYN_R17_a_currency_that_is_not_the_households_is_refused_naming_it() -> None:
    """`SYN-R17` with `SPD-R07`: the refusal names the currency, and no account is created."""
    with pytest.raises(ReportedAccountCurrencyIsNotTheHouseholds) as refusal:
        require_the_households_currency(reported(currency="EUR"))
    assert refusal.value.code == "reported_account_currency_is_not_the_households"
    assert isinstance(refusal.value, ValidationFailed)
    assert "EUR" in refusal.value.message
    assert THE_HOUSEHOLDS_CURRENCY.value in refusal.value.message
    assert refusal.value.field == "currency"
    # The household's own currency passes, whatever case the source wrote it in.
    require_the_households_currency(reported(currency="usd"))


def test_SYN_R19_a_source_account_another_connection_already_feeds_is_a_duplicate() -> None:
    """`SYN-R19`: only the first mapping is synced, and the duplicate names the connection holding
    it. The map the rule reads is keyed by the source account id and holds the connection the
    *mapping* belongs to, so the connection that already holds it is not its own duplicate.
    """
    shared = "1291-8840"
    mapped_by_source = {shared: NORTHFIELD}
    mine = reported(connection_id=COASTAL, source_account_id=shared)
    assert mapping_of(mine, mapped_by_source=mapped_by_source) == NORTHFIELD
    with pytest.raises(DuplicateReportedAccount) as refusal:
        require_no_duplicate(mine, mapped_by_source=mapped_by_source)
    assert refusal.value.code == "duplicate_reported_account"
    assert isinstance(refusal.value, Conflict)
    assert refusal.value.mapped_by_connection_id == NORTHFIELD
    assert "already mapped" in refusal.value.message

    # The connection that holds the mapping is not refused by its own mapping, and a source account
    # nobody maps is nobody's duplicate.
    require_no_duplicate(reported(source_account_id=shared), mapped_by_source=mapped_by_source)
    require_no_duplicate(reported(source_account_id="1291-9001"), mapped_by_source=mapped_by_source)


def test_SYN_R20_unmapping_is_an_act_on_a_mapping_that_is_there() -> None:
    """`SYN-R20`: unmapping is an act on a mapping that is there."""
    require_a_mapping_to_remove(
        reported(state=ReportedAccountState.MAPPED, spendle_account_id="a-1")
    )
    for decided in (ReportedAccountState.UNMAPPED, ReportedAccountState.IGNORED):
        with pytest.raises(ReportedAccountIsNotMapped) as refusal:
            require_a_mapping_to_remove(reported(state=decided))
        assert refusal.value.code == "reported_account_is_not_mapped"
        assert isinstance(refusal.value, Conflict)


def test_SYN_R45_an_account_a_successful_answer_left_out_is_marked_and_not_dropped() -> None:
    """`SYN-R45` with `SYN-R14`: the source's last word on it is older than the last successful
    sync. The mark is read from the two times the schema already holds, so nothing has to be written
    when a sync stops seeing an account and the row keeps everything it had.
    """
    left_out = reported(reported_at=EARLIER)
    assert is_no_longer_reported(left_out, last_successful_sync_at=NOW) is True
    assert is_no_longer_reported(reported(reported_at=NOW), last_successful_sync_at=NOW) is False
    # A connection that has never synced has no time to compare with, so nothing is left out.
    assert is_no_longer_reported(left_out, last_successful_sync_at=None) is False


def test_the_counts_are_the_five_the_screen_draws() -> None:
    """`SYN-R14`, `R15`, `R19`: reported, mapped, ignored, not tracked and the duplicates."""
    shared = "1291-8840"
    accounts = (
        reported(id="row-1", state=ReportedAccountState.MAPPED, spendle_account_id="a-1"),
        reported(
            id="row-2",
            source_account_id=shared,
            state=ReportedAccountState.MAPPED,
            spendle_account_id="a-2",
        ),
        reported(id="row-3", source_account_id="1291-9902", state=ReportedAccountState.IGNORED),
        reported(id="row-4", source_account_id="1291-9001"),
        reported(
            id="row-5",
            connection_id=COASTAL,
            source_account_id=shared,
            state=ReportedAccountState.UNMAPPED,
        ),
    )
    counts = summarize(accounts, mapped_by_source={shared: NORTHFIELD, "1291-8823": NORTHFIELD})
    assert (counts.reported, counts.mapped, counts.ignored, counts.not_tracked) == (5, 2, 1, 2)
    assert counts.duplicates == 1
