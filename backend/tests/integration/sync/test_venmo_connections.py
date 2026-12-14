"""A Venmo connection: by file alone, its one balance, its limit and its refusal (slice 24.2).

`VNM-R01`, `R02` and `R03`, with `SYN-R53` to `SYN-R58`. Every act goes through the real HTTP layer
over a database the real migrations made, and the row is read back from where the request wrote it.

**There is no fake for Venmo, and that is the point** (`specs/015-venmo.md` section 4). A Venmo
connection makes no outbound request (`VNM-R01`), so "no request is made anywhere" is proved here by
the two clients the application *does* have being untouched: the bank fake and the PayPal fake are
both running and both asked nothing, and the row holds no credential a request could be made with
(`SYN-R58`'s check is the schema's own).

Three things this file decides rather than quotes, and all three are in the slice's note:

- **The act is one act and one address** (`/api/connections/venmo`), because Venmo has one way in
  and a body carrying a way would be asking for a second one that does not exist (`VNM-R01`).
- **A Venmo connection reports one account at once** (`VNM-R02`), named *Venmo balance*, keyed by
  the household's currency code, written in the same transaction as the connection — the shape
  `PPL-R04` gave a PayPal connection by file.
- **The account it feeds is a wallet because the Owner chose the type when mapping it** (`SYN-R15`,
  `ACC-R02`): the type is the form's, and what this file proves is that a wallet account mapped this
  way is what phase 22's rules pair with the row that funded it (`ACC-R72` to `ACC-R77`).
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime

import pytest
from starlette.types import ASGIApp

from spendle.shared.domain.money import Currency
from spendle.sync.domain.schedule import NotRun
from tests.support import accounts as accounts_api
from tests.support import api, identity, sync
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock
from tests.support.paypal import paypal_app
from tests.support.paypal_fake import FakePayPal
from tests.support.simplefin_fake import FakeBank
from tests.support.venmo import a_venmo_connection, add_venmo_connection, venmo_app

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: `VNM-R14`: the sentence the approved View page draws for an `ACTIVE` Venmo connection.
THE_ACTIVE_SENTENCE = "This connection has no problems. Import a statement from Venmo each month."
#: `ACC-R72`'s pair: the purchase in the wallet on the fourth, the card's row on the second.
BOUGHT_ON = date(2026, 11, 4)
FUNDED_ON = date(2026, 11, 2)
A_PURCHASE = -2500


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


def the_two_clients(database: TestDatabase, *, clock: FixedClock, paypal: FakePayPal) -> ASGIApp:
    """The application with both of its clients pointed at fakes, and neither of them asked.

    The bank's fake and PayPal's are the two outside systems this application can call, so an act
    that touched either of them would be visible here. `paypal_app` is PayPal's own helper, used
    because it is what points *both* settings at the fakes (`PPL-R03`, `SYN-R03`).
    """
    return paypal_app(database, paypal=paypal, clock=clock)


@pytest.mark.anyio
async def test_VNM_S01_a_name_alone_makes_a_venmo_connection_by_file(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S01`, `VNM-R01`, `R02`: a name, one account, no credential, and no request anywhere.

    The name is optional and the word *Venmo* stands in when the form leaves it empty, as the
    approved page says. What the act answers is the connection, and what it leaves is one row by
    file with no credential and one reported account — the balance it will import into.
    """
    with FakePayPal() as paypal, FakeBank() as bank:
        app = the_two_clients(database, clock=clock, paypal=paypal)
        async with api.signed_in(app) as (sam, sam_token):
            made = await add_venmo_connection(sam, token=sam_token, name="Alex's Venmo")
            assert made.status_code == 201, made.text
            connection = made.json()["connection"]
            assert connection["name"] == "Alex's Venmo"
            assert connection["service"] == "VENMO"
            assert connection["way"] == "FILE"
            assert connection["state"] == "ACTIVE"
            # `VNM-R14`: the state's sentence is Venmo's own, and it promises no check.
            assert connection["state_text"] == THE_ACTIVE_SENTENCE
            assert connection["last_attempt_at"] is None

            # The name may be left empty, and then the connection is called *Venmo*.
            unnamed = await add_venmo_connection(sam, token=sam_token)
            assert unnamed.status_code == 201, unnamed.text
            assert unnamed.json()["connection"]["name"] == "Venmo"

            listed = await sync.read_reported_accounts(sam, str(connection["id"]), token=sam_token)
            assert listed.status_code == 200, listed.text
            accounts = listed.json()["accounts"]
            assert len(accounts) == 1, "a Venmo connection reports exactly one account"
            assert accounts[0]["name"] == "Venmo balance"
            assert accounts[0]["currency"] == Currency.USD.value
            assert accounts[0]["source_account_id"] == Currency.USD.value
            assert accounts[0]["state"] == "UNMAPPED"

        # `VNM-R01`, `SPD-R29`: neither outside system the application can reach was reached.
        assert paypal.requests == (), "a Venmo connection made a PayPal request"
        assert bank.requests == (), "a Venmo connection made a bank request"

        row = await sync.connection_row(database, str(connection["id"]))
        assert row is not None
        assert row["service"] == "VENMO"
        assert row["way"] == "FILE"
        assert row["encrypted_access_url"] is None, "a Venmo connection holds a credential"


@pytest.mark.anyio
async def test_VNM_S02_the_sixth_venmo_connection_is_refused_and_simplefins_room_is_its_own(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S02`, `VNM-R01`, `SYN-R06`: Venmo's number of five, and SimpleFIN's is SimpleFIN's.

    The number belongs to the *service*, so five Venmo connections fill Venmo's room and nothing
    else's: the sixth is refused before anything is stored, and SimpleFIN's own five still go
    through beside them. SimpleFIN's sixth is then refused in SimpleFIN's words, which is what makes
    "one service's connections cannot fill another's room" a fact rather than a sentence.
    """
    with FakeBank() as bank:
        app = venmo_app(database, clock=clock)
        async with api.signed_in(app) as (sam, sam_token):
            for index in range(5):
                await a_venmo_connection(sam, token=sam_token, name=f"Venmo {index}")

            sixth = await add_venmo_connection(sam, token=sam_token, name="Sixth")
            assert sixth.status_code == 409, sixth.text
            refusal = sixth.json()["error"]
            assert refusal["code"] == "too_many_connections"
            assert "Venmo" in refusal["message"], "the refusal does not name the service"
            assert "5" in refusal["message"], "the refusal does not name the number"
            assert len(await sync.connection_rows(database)) == 5, "a refused connection stored"

            # `SYN-R06`, `SYN-R53`: SimpleFIN's room is its own, and five Venmo connections do not
            # fill it — five SimpleFIN claims go through beside them, and the sixth is refused by
            # SimpleFIN's own number rather than by Venmo's.
            for index in range(5):
                await sync.a_claimed_connection(
                    sam, token=sam_token, bank=bank, name=f"Bank {index}"
                )
            refused_claim = await sync.claim_connection(
                sam, setup_token=sync.setup_token_for(bank.claim_address), token=sam_token
            )
            assert refused_claim.status_code == 409, refused_claim.text
            simplefin_refusal = refused_claim.json()["error"]
            assert "SimpleFIN" in simplefin_refusal["message"], "the refusal is not SimpleFIN's"
            assert "5" in simplefin_refusal["message"], "the refusal does not name the number"

        assert len(await sync.connection_rows(database)) == 10


@pytest.mark.anyio
async def test_VNM_S03_the_venmo_balance_is_added_as_a_wallet_and_its_transfer_is_offered(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S03`, `VNM-R02`: the balance becomes a wallet, and phase 22's rules pair its transfer.

    The account is in the household's currency because `SYN-R17` refuses one that is not, and the
    type is the Owner's own choice on the form (`SYN-R15`) — which is what makes the balance a
    **wallet** (`ACC-R02`) rather than a checking account. The pairing half is phase 22's, read
    through its own route: a purchase in the wallet and the card's row that funded it are offered as
    a pair (`ACC-R72` to `ACC-R77`), with no rule of this service's own.
    """
    with FakePayPal() as paypal:
        app = the_two_clients(database, clock=clock, paypal=paypal)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_venmo_connection(sam, token=sam_token)
            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            assert listed.status_code == 200, listed.text
            reported = listed.json()["accounts"][0]
            assert reported["currency"] == Currency.USD.value

            mapped = await sync.map_reported_account(
                sam,
                connection_id,
                str(reported["id"]),
                token=sam_token,
                name="Alex's Venmo",
                type="WALLET",
            )
            assert mapped.status_code == 200, mapped.text
            wallet = str(mapped.json()["reported_account"]["spendle_account_id"])

            card = await accounts_api.create_account(
                sam, token=sam_token, name="Rewards Card", type="CREDIT_CARD"
            )
            assert card.status_code == 201, card.text
            card_id = str(card.json()["account"]["id"])

            accounts = await accounts_api.read_accounts(sam)
            assert accounts.status_code == 200, accounts.text
            by_id = {str(one["id"]): one for one in accounts.json()["accounts"]}
            assert by_id[wallet]["type"] == "WALLET", "the balance is not a wallet account"
            assert by_id[wallet]["linked"] is True
            # `ACC-R64`: the account names the balance the connection reported.
            assert by_id[wallet]["reported_name"] == "Venmo balance"

            # `ACC-R72`: the wallet's row is the purchase and the card's row is the funding.
            purchase = await accounts_api.add_transaction(
                database,
                account_id=wallet,
                amount_minor=A_PURCHASE,
                description="Coffee Co",
                posted_date=BOUGHT_ON,
            )
            funding = await accounts_api.add_transaction(
                database,
                account_id=card_id,
                amount_minor=A_PURCHASE,
                description="VENMO PAYMENT",
                posted_date=FUNDED_ON,
            )

            offered = await accounts_api.read_paid_through_suggestions(sam)
            assert offered.status_code == 200, offered.text
            pairs = [
                frozenset({one["purchase"]["id"], one["funding"]["id"]})
                for one in offered.json()["suggestions"]
            ]
            assert frozenset({purchase, funding}) in pairs, offered.text


@pytest.mark.anyio
async def test_VNM_S17_a_mapping_of_another_type_is_refused_and_only_a_wallet_is_made(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S17`, `VNM-R02`, `SYN-R15`: the balance is a wallet, and any other type is refused.

    The type of the account a mapping makes is a fact about the service rather than the member's
    answer (amendment 003 of 2026-12-14), so neither a form that leaves the type alone nor a client
    that asks for another can make anything but a wallet of the balance: the refusal names the rule,
    is about the field `type`, creates nothing, and leaves the reported account unmapped. The same
    mapping naming `WALLET` is then the account `VNM-S03` is about, and phase 22's rules offer its
    pair — which is the whole finding this scenario was added for.

    `VNM-S03` maps `WALLET` by hand and proves the rules *given* a wallet; this test is the act's
    own answer, which is why the two are separate scenarios rather than one.
    """
    with FakePayPal() as paypal:
        app = the_two_clients(database, clock=clock, paypal=paypal)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_venmo_connection(sam, token=sam_token)
            listed = await sync.read_reported_accounts(sam, connection_id, token=sam_token)
            assert listed.status_code == 200, listed.text
            reported = sync.reported_account_id_for(listed, Currency.USD.value)
            # `SYN-R17`: the balance is reported in the household's currency, and one in another is
            # refused before an account is made — so the account this mapping creates is the
            # household's own money. A new account holds no balance yet, so the currency is read
            # where the source stated it and not off the account's own balance (`ACC-R16`).
            assert listed.json()["accounts"][0]["currency"] == Currency.USD.value

            refused = await sync.map_reported_account(
                sam,
                connection_id,
                reported,
                token=sam_token,
                name="Alex's Venmo",
                type="CHECKING",
            )
            assert refused.status_code == 422, refused.text
            refusal = refused.json()["error"]
            assert refusal["code"] == "reported_account_type_is_not_the_services"
            assert refusal["field"] == "type"
            assert "Venmo" in refusal["message"], "the refusal does not name the service"

            # `VNM-S17`: nothing was created, and the decision was not made either.
            assert await identity.count(database, "accounts") == 0, "a refused mapping made one"
            row = await sync.reported_account_row(database, reported)
            assert row is not None
            assert row["state"] == "UNMAPPED", "a refused mapping decided the row"
            assert row["spendle_account_id"] is None

            # The same mapping, naming the one type the service's own balance has.
            mapped = await sync.map_reported_account(
                sam,
                connection_id,
                reported,
                token=sam_token,
                name="Alex's Venmo",
                type="WALLET",
            )
            assert mapped.status_code == 200, mapped.text
            wallet = str(mapped.json()["reported_account"]["spendle_account_id"])
            accounts = await accounts_api.read_accounts(sam)
            assert accounts.status_code == 200, accounts.text
            by_id = {str(one["id"]): one for one in accounts.json()["accounts"]}
            assert by_id[wallet]["type"] == "WALLET", "the balance is not a wallet account"

            # `VNM-S03`, `ACC-R72`: the wallet's row is the purchase, the card's the funding.
            card = await accounts_api.create_account(
                sam, token=sam_token, name="Rewards Card", type="CREDIT_CARD"
            )
            assert card.status_code == 201, card.text
            card_id = str(card.json()["account"]["id"])
            purchase = await accounts_api.add_transaction(
                database,
                account_id=wallet,
                amount_minor=A_PURCHASE,
                description="Coffee Co",
                posted_date=BOUGHT_ON,
            )
            funding = await accounts_api.add_transaction(
                database,
                account_id=card_id,
                amount_minor=A_PURCHASE,
                description="VENMO PAYMENT",
                posted_date=FUNDED_ON,
            )

            offered = await accounts_api.read_paid_through_suggestions(sam)
            assert offered.status_code == 200, offered.text
            pairs = [
                frozenset({one["purchase"]["id"], one["funding"]["id"]})
                for one in offered.json()["suggestions"]
            ]
            assert frozenset({purchase, funding}) in pairs, offered.text


@pytest.mark.anyio
async def test_VNM_S04_a_sync_of_a_venmo_connection_is_refused_and_no_run_is_written(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-S04`, `VNM-R03`, `SYN-R54`: a sync is refused in the words its own act has.

    The refusal is the server's rather than the button's, and it names the act that *is* on this
    connection's row — **Import statement**, which is `SYN-R54`'s word for Venmo's file. Nothing is
    called and no run is recorded, and the connection's own times are untouched.
    """
    with FakePayPal() as paypal, FakeBank() as bank:
        app = the_two_clients(database, clock=clock, paypal=paypal)
        async with api.signed_in(app) as (sam, sam_token):
            connection_id = await a_venmo_connection(sam, token=sam_token)
            refused = await sync.sync_connection(sam, connection_id, token=sam_token)
            assert refused.status_code == 409, refused.text
            refusal = refused.json()["error"]
            assert refusal["code"] == "file_connection_cannot_sync"
            assert "Import statement" in refusal["message"], refusal["message"]
            assert "Import file" not in refusal["message"], "another service's word is used"

        assert paypal.requests == (), "a Venmo connection was called at PayPal"
        assert bank.requests == (), "a Venmo connection was called at the bank"
        assert await sync.run_rows(database) == [], "a refused sync wrote a run"
        row = await sync.connection_row(database, connection_id)
        assert row is not None
        assert row["last_attempt_at"] is None, "a refused sync recorded an attempt"


@pytest.mark.anyio
async def test_VNM_R03_a_venmo_connection_is_passed_over_by_the_days_syncs(
    database: TestDatabase, clock: FixedClock
) -> None:
    """`VNM-R03`, `SYN-R21`, `SYN-R28`: a connection by file is never scheduled.

    The day's pass reaches every live connection, and the one it cannot sync it passes over with a
    reason rather than failing on (`SYN-R28`) — and for a connection by file that reason is its own
    word, `READS_FILES`. No run is written for it, because nothing was called: a Venmo connection
    has no schedule at all, which is what `VNM-R03` means by never being the subject of a run.
    """
    app = venmo_app(database, clock=clock)
    async with api.signed_in(app) as (sam, sam_token):
        await a_venmo_connection(sam, token=sam_token)

    passed = await sync.run_the_days_syncs(database, clock=clock)
    assert passed.runs == (), "the day's work ran a sync for a connection by file"
    assert [one.reason for one in passed.passed_over] == [NotRun.READS_FILES]
    assert await sync.run_rows(database) == []
