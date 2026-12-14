"""The Venmo service's own vocabulary: `VNM-R01` to `R03` and `R14`, slice 24.2.

Nothing here reaches a socket or a row. What a Venmo connection is called, how many of them a
household may hold, the word its third act carries, the one account it reports and the sentence its
state is shown with are all facts of `sync.domain`, and this file reads them without the application
around them. The acts themselves — the route, the limit as a household meets it, the one reported
account and the refusal of a sync — are `tests/integration/sync/test_venmo_connections.py`'s.
"""

from __future__ import annotations

from datetime import UTC, datetime

from spendle.sync.domain.errors import FileConnectionCannotSync, ReportedAccountTypeIsNotTheServices
from spendle.sync.domain.services import (
    Service,
    limit_for,
    the_file_act_of,
    the_type_the_account_of,
    words_for,
)
from spendle.sync.domain.states import (
    MEANING,
    AttemptOutcome,
    ConnectionState,
    the_meaning_of,
)
from spendle.sync.domain.venmo import (
    DEFAULT_VENMO_NAME,
    THE_BALANCE_NAME,
    the_account_a_file_connection_reports,
)

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
#: `VNM-R14`: the sentence the approved drawing gives an `ACTIVE` Venmo connection
#: (`docs/mocks/phase-24-venmo/view-venmo.html`), written out here so a change to it is a failure
#: rather than a quiet move.
THE_ACTIVE_SENTENCE = "This connection has no problems. Import a statement from Venmo each month."


def test_VNM_R01_venmo_is_a_service_with_its_own_number_and_word() -> None:
    """`VNM-R01`, `SYN-R53`, `SYN-R06`, `SYN-R54`: the code, the number, the word and the file act.

    The number is Venmo's own, counted over its connections, which are all of one way (`SYN-R06` as
    the amendment of 2026-12-13 restated it), and the word is what a refusal and a tile say
    (`SYN-R06`, `SYN-R55`). `SYN-R54` gives a connection by file the word *its own service's file*
    has, so the act is **Import statement** here where PayPal's is **Import file** — the first
    service whose file act is not PayPal's word.
    """
    assert Service.VENMO == "VENMO"
    assert limit_for(Service.VENMO) == 5
    assert words_for(Service.VENMO) == "Venmo"
    assert DEFAULT_VENMO_NAME == "Venmo"
    assert the_file_act_of(Service.VENMO) == "Import statement"
    assert the_file_act_of(Service.PAYPAL) == "Import file"


def test_VNM_R02_a_venmo_connection_reports_one_balance_in_the_households_currency() -> None:
    """`VNM-R02`: one account at once, the Venmo balance, in the household's currency (`SYN-R17`).

    The source account id is the currency code, which is the key `PPL-R09` gives a PayPal balance:
    a by-file connection of either service names its one account the same way, so a mapping survives
    either and the rows an import stores reach the account a sync's rows would. The name is the
    approved drawing's, and `conn_id` is nothing because a file has no institution.
    """
    account = the_account_a_file_connection_reports(id="reported-1", connection_id="c-1", at=NOW)
    assert account.id == "reported-1"
    assert account.connection_id == "c-1"
    assert account.source_account_id == "USD"
    assert account.currency == "USD"
    assert account.name == THE_BALANCE_NAME == "Venmo balance"
    assert account.conn_id == ""
    assert account.reported_at == NOW


def test_VNM_R03_a_file_connections_refusal_names_the_act_its_own_service_has() -> None:
    """`VNM-R03`, `SYN-R54`: what the member can do instead, in their own service's word.

    `SYN-R54` gives the third act its word per service, so the refusal a Venmo connection's sync
    gets says **Import statement** and PayPal's says **Import file** — one sentence, and each
    connection is told the act that is really on its row rather than another service's.
    """
    venmo = FileConnectionCannotSync(Service.VENMO)
    assert venmo.code == "file_connection_cannot_sync"
    assert "Import statement" in str(venmo)
    assert "Import file" not in str(venmo)
    paypal = FileConnectionCannotSync(Service.PAYPAL)
    assert "Import file" in str(paypal)


def test_VNM_R14_no_sentence_of_a_venmo_connection_says_spendle_checks_anything() -> None:
    """`VNM-R14`, `SYN-R30`: the words of the states a Venmo connection can be in.

    Nothing is scheduled and nothing is called for a connection by file (`VNM-R03`), so **no
    sentence of one may say that Spendle checks anything**: `ACTIVE` says what the member does
    instead, and `DISCONNECTED` keeps `SYN-R30`'s own words, as the rule says. The states a Venmo
    connection never reaches — a refused credential, a failed attempt — keep `SYN-R30`'s sentences
    rather than an invention of this service's, and every one of them is read here so a later
    sentence that promised a check would fail this test.
    """
    assert the_meaning_of(service=Service.VENMO, state=ConnectionState.ACTIVE) == (
        THE_ACTIVE_SENTENCE
    )
    assert (
        the_meaning_of(service=Service.VENMO, state=ConnectionState.DISCONNECTED)
        == MEANING[ConnectionState.DISCONNECTED]
    )
    for state in ConnectionState:
        for outcome in (None, *AttemptOutcome):
            sentence = the_meaning_of(service=Service.VENMO, state=state, outcome=outcome)
            assert "checks" not in sentence, f"{state} says Spendle checks something: {sentence}"


def test_VNM_R02_the_type_of_the_account_a_mapping_makes_is_the_services_own() -> None:
    """`VNM-R02`, `PPL-R04`, `SYN-R15`, `ACC-R02`: the type is a fact about the service.

    The account a mapping makes of a payment service's reported account is the household's
    **balance** at that service, and a balance at a payment service is a `WALLET` by `ACC-R02`'s own
    words — so the type is not the member's answer. The form offers no other and the act refuses one
    that arrives anyway, on the field `type`, in the sentence the approved drawing gives for that
    service's own page. A bank reports accounts of many kinds and only its holder knows which is
    which, so `SIMPLEFIN` has no such fact and a member types each of its accounts themselves. The
    two routes that hold this are `VNM-S17` and `PPL-S26`; this reads the vocabulary without them.
    """
    assert the_type_the_account_of(Service.VENMO) == "WALLET"
    assert the_type_the_account_of(Service.PAYPAL) == "WALLET"
    assert the_type_the_account_of(Service.SIMPLEFIN) is None

    refusal = ReportedAccountTypeIsNotTheServices(service=Service.VENMO)
    assert refusal.code == "reported_account_type_is_not_the_services"
    assert refusal.field == "type"
    assert refusal.message == (
        "This is the balance you keep at Venmo, and a balance at a payment service is always a"
        " wallet. Spendle adds it as a wallet account."
    )
    assert "PayPal" in str(ReportedAccountTypeIsNotTheServices(service=Service.PAYPAL))
