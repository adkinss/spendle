"""How a reported transaction becomes a stored one, as rules: `SYN-R34` to `SYN-R37` (slice 3.6).

No route, no socket and no database: what a test holds is the record a reported transaction turns
into, and the rows that cannot be stored at all — an amount of zero (`ACC-R26`) and an amount that
is not a number (`SPD-R02`, `SYN-R36`). `SYN-S36` to `S39` are the same rules as the database holds
them, and they live in `tests/integration/sync/test_syncing.py`, because a stored row has to be
written to exist.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from spendle.shared.domain.errors import InvalidMoney
from spendle.shared.domain.money import Money
from spendle.sync.domain.errors import UnstorableTransaction
from spendle.sync.domain.reported import ReportedTransaction
from spendle.sync.domain.storing import (
    SYNC_ORIGIN,
    a_storable_transaction,
    money_of,
    posted_date_of,
)

NEW_YORK = "America/New_York"
#: `SYN-S37`'s own instant: 03:00 UTC on 1 December is the evening of 30 November in New York.
POSTED = datetime(2026, 12, 1, 3, 0, tzinfo=UTC)
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def reported(**fields: object) -> ReportedTransaction:
    """One transaction as the bank reported it, with the fields a test changes."""
    given: dict[str, object] = {
        "id": "1291-8823-1",
        "posted": POSTED,
        "amount": "100.23",
        "description": "ACME STORE 12",
    }
    return ReportedTransaction(**{**given, **fields})  # type: ignore[arg-type]


def test_SYN_R34_a_stored_row_carries_its_source_id_and_the_sync_origin() -> None:
    """`SYN-R34`: keyed by the connection's account and the source's own id, with origin `SYNC`.

    The id is the source's and is what a second sighting of the row is recognised by (`SYN-R38`);
    the origin is what `ACC-R21` then keeps a member from changing afterwards.
    """
    made = a_storable_transaction(
        id="row-1",
        household_id="household-1",
        account_id="account-1",
        reported=reported(),
        zone=NEW_YORK,
        at=NOW,
    )

    assert (made.id, made.household_id, made.account_id) == ("row-1", "household-1", "account-1")
    assert made.source_id == "1291-8823-1"
    assert made.origin == SYNC_ORIGIN == "SYNC"
    assert made.at == NOW


def test_SYN_R35_a_posted_instant_becomes_the_date_the_household_is_on() -> None:
    """`SYN-R35`, `SYN-S37`: the instant, converted to the household's zone and reduced to a day.

    One instant, three zones, and the date is the household's own in each: this is `SPD-R04`'s
    calendar date, not the UTC one, which is why a sync stores a date rather than carrying the
    protocol's epoch seconds through the application.
    """
    assert posted_date_of(POSTED, zone=NEW_YORK) == date(2026, 11, 30)
    assert posted_date_of(POSTED, zone="UTC") == date(2026, 12, 1)
    assert posted_date_of(POSTED, zone="Pacific/Auckland") == date(2026, 12, 1)


def test_SYN_R36_an_amount_is_parsed_by_the_imports_own_rounding_rule() -> None:
    """`SYN-R36` with `SPD-R02`: the same function a file import parses an amount with.

    `SYN-S38`'s two figures are here — `"100.23"` to 10023 and `"-4.005"` to -401, rounding half
    away from zero — and the third assertion is the point of the rule: what a sync parses is what
    `Money.parse` parses, so the two cannot drift apart.
    """
    assert money_of("100.23") == Money.from_minor(10023)
    assert money_of("-4.005") == Money.from_minor(-401)
    assert money_of("1,234.56") == Money.parse("1,234.56")


@pytest.mark.parametrize("amount", ["0.00", "0", "-0.00", "0.001"])
def test_SYN_R36_a_zero_amount_is_refused_the_way_a_typed_one_is(amount: str) -> None:
    """`ACC-R26` with `SYN-R36`, `SYN-S38`: nothing moved is not a transaction.

    The refusal is the one a member meets typing an amount of zero by hand, because the rule is
    `ACC-R26`'s and not a second one: a row of zero is refused wherever it came from. Including
    `"0.001"`, which is an amount that rounds to no money at all.
    """
    with pytest.raises(UnstorableTransaction) as refused:
        a_storable_transaction(
            id="row-1",
            household_id="household-1",
            account_id="account-1",
            reported=reported(amount=amount),
            zone=NEW_YORK,
            at=NOW,
        )

    assert amount in refused.value.message


@pytest.mark.parametrize("amount", ["", "abc", "1.2.3", "$", "12e5"])
def test_SYN_R36_an_amount_that_is_not_a_number_is_refused(amount: str) -> None:
    """`SYN-R36` with `SPD-R02`: text that is not an amount is refused, and nothing is stored."""
    with pytest.raises(InvalidMoney):
        money_of(amount)


def test_SYN_R37_the_description_is_kept_exactly_as_reported() -> None:
    """`SYN-R37`: the source's own text, neither trimmed nor reshaped.

    `SYN-S39` is the other half — a later answer never rewrites it — and that is a fact about a
    stored row, so it is asserted where the row is.
    """
    made = a_storable_transaction(
        id="row-1",
        household_id="household-1",
        account_id="account-1",
        reported=reported(description="  SQ *COFFEE  CO. "),
        zone=NEW_YORK,
        at=NOW,
    )

    assert made.description == "  SQ *COFFEE  CO. "


@pytest.mark.parametrize("description", ["", "   ", "\t"])
def test_SYN_R37_a_description_of_nothing_is_refused(description: str) -> None:
    """`SYN-R37` with the schema's own rule: a description of whitespace is no description.

    The rule is `ACC-R19`'s, taken from the other side: `description_is_not_blank` refuses such a
    row in PostgreSQL for every origin, so a sync that stored one would be a 500 rather than a
    rejected row. It is counted with the other rejections of the run, which is one of the slice's
    decisions.
    """
    with pytest.raises(UnstorableTransaction):
        a_storable_transaction(
            id="row-1",
            household_id="household-1",
            account_id="account-1",
            reported=reported(description=description),
            zone=NEW_YORK,
            at=NOW,
        )


def test_SYN_R37_a_payee_the_source_gave_is_kept_and_one_it_did_not_is_nothing() -> None:
    """`SYN-R37`: the payee is the source's, and a transaction it reported none for has none.

    Nothing here decides what a payee of whitespace is: that is the accounts area's own rule
    (`ACC-R22`'s `_or_nothing`), applied by the writer that stores the row, and this record carries
    what the source said.
    """
    with_payee = a_storable_transaction(
        id="row-1",
        household_id="household-1",
        account_id="account-1",
        reported=reported(payee="Acme Store"),
        zone=NEW_YORK,
        at=NOW,
    )
    without = a_storable_transaction(
        id="row-2",
        household_id="household-1",
        account_id="account-1",
        reported=reported(),
        zone=NEW_YORK,
        at=NOW,
    )

    assert with_payee.payee == "Acme Store"
    assert without.payee is None
