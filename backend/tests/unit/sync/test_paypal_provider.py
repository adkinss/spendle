"""The PayPal client, the local fake and the pieces a window is read in (`PPL-R03`, `R06`, `R08`).

`PPL` section 4 puts the fake on a loopback address and says the client is pointed at it with
`PAYPAL_ALLOW_LOCAL_ADDRESSES` on; with it off, `PPL-R03`'s two addresses are the only ones allowed.
The fake is a real HTTPS server on a real socket, and the client is the one the application builds,
so nothing here is doubled: what a test proves, it proves about the code that will call PayPal.

The pieces are `PPL-R08`'s and the halving is `PPL-R11`'s; the token and its life are `PPL-R06`'s;
the balances are `PPL-R09`'s. Each is proved from what the fake saw, because the request the client
sends is the only evidence of a piece, a page or a parameter.
"""

from __future__ import annotations

import itertools
from datetime import UTC, datetime

import pytest

from spendle.sync.adapters.paypal import PayPalCredential, PayPalProvider
from spendle.sync.domain.errors import (
    PayPalBaseNotAllowed,
    PayPalRefusesTransactionSearch,
    PieceTooLarge,
    ProviderAnswerUnreadable,
    ProviderRefused,
    ProviderUnreachable,
)
from spendle.sync.domain.paypal import LIVE_BASE, SANDBOX_BASE, base_address
from spendle.sync.domain.pieces import MAX_PIECE_DAYS, pieces_of
from spendle.sync.domain.window import Window
from tests.support.fixed_clock import FixedClock
from tests.support.paypal_fake import (
    ACCESS_TOKEN,
    BALANCES_PATH,
    FakePayPal,
    many_transactions,
)

#: A window of twenty days, which is one piece of `PPL-R08`.
NOV_1 = datetime(2026, 11, 1, 0, 0, tzinfo=UTC)
NOV_21 = datetime(2026, 11, 21, 0, 0, tzinfo=UTC)
#: A window of ninety days, which is three pieces of at most 31 days.
NINETY_DAYS_START = datetime(2026, 8, 10, 0, 0, tzinfo=UTC)
NINETY_DAYS_END = datetime(2026, 11, 8, 0, 0, tzinfo=UTC)

#: A credential the fake accepts: the values are not secrets, because the fake has nothing to
#: protect (`PPL-R02`'s check is a later slice's; this slice proves the token it is answered with).
FAKE_SECRET = "not-a-real-secret"
CREDENTIAL = PayPalCredential(client_id="client-id-1", secret=FAKE_SECRET)


def client(*, base: str, allow_local: bool = True, timeout: float = 5.0) -> PayPalProvider:
    """The real client, pointed at an address a test chooses, with a clock that stands still."""
    return PayPalProvider(
        base=base,
        allow_local_addresses=allow_local,
        timeout=timeout,
        clock=FixedClock.at(2026, 11, 8, 12),
    )


def test_PPL_S04_a_base_the_rule_does_not_allow_is_refused_and_names_the_setting() -> None:
    """`PPL-R03`: the setting's allowed values are PayPal's two, and anything else is refused."""
    assert base_address(None) == LIVE_BASE
    assert base_address(LIVE_BASE) == LIVE_BASE
    assert base_address(SANDBOX_BASE) == SANDBOX_BASE
    with pytest.raises(PayPalBaseNotAllowed) as refused:
        base_address("https://api-m.example.com")
    assert "PAYPAL_API_BASE" in str(refused.value), "the refusal does not name the setting"
    assert "https://api-m.example.com" in str(refused.value), "the refusal does not name the value"


@pytest.mark.anyio
async def test_PPL_S04_the_loopback_base_is_not_called_while_the_local_setting_is_off() -> None:
    """`PPL-R03`: with the test-only setting off, the fake's address is not called at all."""
    with FakePayPal() as bank:
        with pytest.raises(PayPalBaseNotAllowed):
            await client(base=bank.base, allow_local=False).read(
                CREDENTIAL, since=NOV_1, until=NOV_21
            )
        assert bank.requests == (), "a request reached the fake while the setting was off"


def test_PPL_R08_a_window_is_cut_into_consecutive_pieces_of_at_most_31_days() -> None:
    """`PPL-R08`: the pieces cover the window exactly, with no gap and no overlap."""
    window = Window(since=NINETY_DAYS_START, until=NINETY_DAYS_END)
    pieces = pieces_of(window)
    assert len(pieces) == 3
    assert all(piece.days() <= MAX_PIECE_DAYS for piece in pieces)
    assert pieces[0].since == window.since
    assert pieces[-1].until == window.until
    for earlier, later in itertools.pairwise(pieces):
        assert earlier.until == later.since, "the pieces leave a gap or overlap"


@pytest.mark.anyio
async def test_PPL_S09_the_window_is_read_as_three_pieces_of_at_most_31_days() -> None:
    """`PPL-R08`: the requests the fake saw are the three pieces the window comes to."""
    with FakePayPal() as bank:
        await client(base=bank.base).read(
            CREDENTIAL, since=NINETY_DAYS_START, until=NINETY_DAYS_END
        )
    asked = bank.transaction_requests
    assert len(asked) == 3, f"the window was read in {len(asked)} pieces, not 3"
    starts = [datetime.fromisoformat(one.query["start_date"][0]) for one in asked]
    ends = [datetime.fromisoformat(one.query["end_date"][0]) for one in asked]
    assert starts[0] == NINETY_DAYS_START
    assert ends[-1] == NINETY_DAYS_END
    assert ends[:-1] == starts[1:], "the pieces leave a gap or overlap"


@pytest.mark.anyio
async def test_PPL_R08_each_piece_carries_the_parameters_the_rule_names() -> None:
    """`PPL-R08`: the fields, the balance-affecting filter and the page size are the rule's own."""
    with FakePayPal() as bank:
        await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    asked = bank.transaction_requests[0]
    assert asked.query["page_size"] == ["500"]
    assert asked.query["fields"] == ["transaction_info,payer_info"]
    assert asked.query["balance_affecting_records_only"] == ["Y"]
    assert asked.query["page"] == ["1"]


@pytest.mark.anyio
async def test_PPL_S09_every_page_of_a_piece_is_read() -> None:
    """`PPL-R08`: a piece is read page by page until the last page the answer names."""
    with FakePayPal(transactions=many_transactions(1001)) as bank:
        await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert [one.query["page"][0] for one in bank.transaction_requests] == ["1", "2", "3"]


@pytest.mark.anyio
async def test_PPL_S12_a_piece_too_large_is_halved_until_it_is_read() -> None:
    """`PPL-R11`: a piece refused as `RESULTSET_TOO_LARGE` is halved, and every row is read once."""
    with FakePayPal() as bank:
        bank.refuse_over_days = 10
        reported = await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    ids = [row.id for account in reported.accounts for row in account.transactions]
    assert len(ids) == len(set(ids)), "a row was read twice while a piece was being halved"
    assert sorted(ids) == ["TX-1", "TX-2", "TX-3", "TX-4", "TX-5", "TX-6"]


@pytest.mark.anyio
async def test_PPL_S12_a_piece_of_one_day_still_too_large_fails_naming_the_day() -> None:
    """`PPL-R11`: a piece of one day that is still refused fails the run, naming the day."""
    with FakePayPal() as bank:
        bank.refuse_over_days = 0
        with pytest.raises(PieceTooLarge) as refused:
            await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert "2026-11-01" in str(refused.value), "the failure does not name the day"


@pytest.mark.anyio
async def test_PPL_S07_two_reads_inside_the_tokens_life_send_one_token_request() -> None:
    """`PPL-R06`: the token is held in memory for its life, so a second read asks for none."""
    with FakePayPal() as bank:
        one = client(base=bank.base)
        await one.read(CREDENTIAL, since=NOV_1, until=NOV_21)
        await one.read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert len(bank.token_requests) == 1, "a token still good was asked for again"


@pytest.mark.anyio
async def test_PPL_S07_a_read_after_the_tokens_life_asks_for_a_new_token() -> None:
    """`PPL-R06`: a run asks for a token when it holds none that is still good."""
    with FakePayPal(expires_in=0) as bank:
        one = client(base=bank.base)
        await one.read(CREDENTIAL, since=NOV_1, until=NOV_21)
        await one.read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert len(bank.token_requests) == 2, "an expired token was used again"


@pytest.mark.anyio
async def test_the_read_carries_the_bearer_token_the_fake_gave() -> None:
    """`PPL-R06`, `PPL-R08`: every read is made with the access token, as a bearer credential."""
    with FakePayPal() as bank:
        await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert bank.transaction_requests[0].headers["authorization"] == f"Bearer {ACCESS_TOKEN}"
    assert bank.requests[0].path == "/v1/oauth2/token"
    assert "grant_type=client_credentials" in bank.requests[0].body


@pytest.mark.anyio
async def test_PPL_R09_the_balances_are_read_once_and_the_rows_go_to_their_currency() -> None:
    """`PPL-R09`: one balances read, and a transaction belongs to the account of its currency."""
    with FakePayPal() as bank:
        reported = await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert len([one for one in bank.requests if one.path == BALANCES_PATH]) == 1
    usd = next(account for account in reported.accounts if account.currency == "USD")
    assert [row.id for row in usd.transactions] == [
        "TX-1",
        "TX-2",
        "TX-3",
        "TX-4",
        "TX-5",
        "TX-6",
    ]
    eur = next(account for account in reported.accounts if account.currency == "EUR")
    assert eur.transactions == (), "a row was put on the wrong currency's account"


@pytest.mark.anyio
async def test_PPL_S10_the_balances_become_one_reported_account_per_currency() -> None:
    """`PPL-R09`, `PPL-R16`: one reported account per balance currency, keyed by its currency."""
    with FakePayPal() as bank:
        reported = await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert [account.id for account in reported.accounts] == ["USD", "EUR"]
    assert [account.currency for account in reported.accounts] == ["USD", "EUR"]
    usd, eur = reported.accounts
    assert (usd.balance, eur.balance) == ("1234.56", "88.00")
    assert usd.balance_date == datetime(2026, 11, 8, tzinfo=UTC)


@pytest.mark.anyio
async def test_a_read_refused_by_paypal_is_reported_as_a_refusal() -> None:
    """`PPL-R18`, `PPL-R19`: a `403 NOT_AUTHORIZED` is a refusal with the words the Owner acts on.

    It is a `ProviderRefused` — a status this client does not accept, and one whose status crosses
    with it — and it is a class of its own, because `PPL-R19` gives this one refusal a sentence:
    what to do about it is in the PayPal developer dashboard. `PPL-R02`'s check reads every
    `ProviderRefused` as a refused credential, so a `403` on the token request still lands on that
    form's own refusal rather than on a `502`.
    """
    with FakePayPal() as bank:
        bank.not_authorized = True
        with pytest.raises(PayPalRefusesTransactionSearch) as refused:
            await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert refused.value.status == 403
    assert isinstance(refused.value, ProviderRefused), (
        "the check of `PPL-R02` would no longer see it"
    )
    assert "Transaction search" in str(refused.value), "the sentence does not say what to turn on"
    assert "PayPal" in str(refused.value), "the sentence does not name the service"


@pytest.mark.anyio
async def test_PPL_R18_a_403_that_is_not_not_authorized_is_one_refusal_among_the_others() -> None:
    """`PPL-R18`: only the `403` that names `NOT_AUTHORIZED` is the app's own permission refused.

    PayPal's error body carries its own name for the refusal, and the name is what the sentence
    hangs on: a `403` Spendle cannot name is a status it cannot use, said in the same words as any
    other, rather than a permission the Owner is sent to the dashboard about.
    """
    with FakePayPal() as bank:
        bank.transactions_status = 403
        with pytest.raises(ProviderRefused) as refused:
            await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert refused.value.status == 403
    assert not isinstance(refused.value, PayPalRefusesTransactionSearch)


@pytest.mark.anyio
async def test_PPL_R18_a_401_on_a_read_is_a_refusal_the_caller_reads() -> None:
    """`PPL-R18`: the status crosses with the refusal, which is what a state is read from."""
    with FakePayPal() as bank:
        bank.transactions_status = 401
        with pytest.raises(ProviderRefused) as refused:
            await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert refused.value.status == 401


@pytest.mark.anyio
async def test_PPL_R18_a_401_on_the_token_request_is_the_same_refusal() -> None:
    """`PPL-R18`: a `401` on the token request is the same refusal, and not a read's own failure.

    The rule names the two places a `401` can arrive in one breath, because both mean one thing:
    PayPal will not have the client ID and secret Spendle holds. A read asks for its token inside
    itself, so a refusal there reaches the caller as the same refusal a refused read does.
    """
    with FakePayPal() as bank:
        bank.token_status = 401
        with pytest.raises(ProviderRefused) as refused:
            await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert refused.value.status == 401


@pytest.mark.anyio
async def test_PPL_R18_a_429_is_a_failure_the_source_did_not_answer() -> None:
    """`PPL-R18`, `SYN-R42`: a `429` joins a `5xx` and a transport failure as one thing retried.

    PayPal asks Spendle to slow down rather than refusing it, so the answer is one `SYN-R42` waits
    on and tries again — which is why it is the retried failure rather than a refusal. The sentence
    names the kind (`SYN-R51`), so a member reading the run's record can tell a rate limit from a
    credential that was refused.
    """
    with FakePayPal() as bank:
        bank.transactions_statuses = [429]
        with pytest.raises(ProviderUnreachable) as failed:
            await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert "429" in str(failed.value), "the sentence does not name the kind of failure"


@pytest.mark.anyio
async def test_PPL_R18_a_5xx_is_the_same_failure_and_a_402_is_not_a_billing_state() -> None:
    """`PPL-R18`: a `5xx` is retried, and PayPal's `402` — were there one — is no billing state.

    `PAYMENT_DUE` is SimpleFIN's alone, so PayPal's reading of a status has no `402` arm at all:
    the number that means a lapsed subscription to the Bridge is one refusal among others here.
    """
    with FakePayPal() as bank:
        bank.transactions_status = 500
        with pytest.raises(ProviderUnreachable):
            await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    with FakePayPal() as bank:
        bank.transactions_status = 402
        with pytest.raises(ProviderRefused) as refused:
            await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert refused.value.status == 402


@pytest.mark.anyio
async def test_SYN_R51_a_transport_failure_names_the_kind_of_failure() -> None:
    """`SYN-R51`, `PPL-R18`: a call that never arrived says what went wrong rather than nothing.

    Port 9 is the project's own address for nothing listening (`SYN-S48` uses it as a redirect's
    target), so this is a real refused connection rather than a doubled one. The sentence is the
    shared one `SYN-R51` names — the source word in it is the bank's, because a sentence whose
    subject varied by service would begin with an interpolation, and `PPL-R19` gives PayPal its own
    words for a *state* rather than for a run's record.
    """
    with pytest.raises(ProviderUnreachable) as failed:
        await client(base="https://127.0.0.1:9").read(CREDENTIAL, since=NOV_1, until=NOV_21)
    assert "connection" in str(failed.value), "the sentence does not name the kind of failure"
    assert str(failed.value).endswith("."), "the sentence is not a sentence"


@pytest.mark.anyio
async def test_an_answer_that_cannot_be_read_is_a_failure_to_read_it() -> None:
    """`SYN-R43`, `PPL-R18`: a body that is not JSON is an unreadable answer, not an empty one."""
    with FakePayPal() as bank:
        bank.malformed = True
        with pytest.raises(ProviderAnswerUnreadable):
            await client(base=bank.base).read(CREDENTIAL, since=NOV_1, until=NOV_21)
