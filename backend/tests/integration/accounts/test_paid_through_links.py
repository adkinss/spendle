"""Paid-through pairs over HTTP: `ACC-S77` to `S82`, and the refusals around them.

`ACC-R72` to `ACC-R77` are the rules, and what these tests hold is all of them through the real HTTP
layer over a database the real migrations made. Every act is checked twice over: the response says
what happened, and the tables say what is left behind — the two rows, the link, the dismissal and
the trail. `ACC-R74`'s figures are not here: which reading leaves the funding out is
`tests/integration/accounts/test_paid_through_readings.py`'s and the readings' own scenarios'
(slice 22.4).

The shape of this file is the transfers' own (`test_transfer_links.py`), because `ACC-R77` makes the
read and the answer the same as `ACC-R57`'s and `ACC-R58`'s said of these pairs. Two things differ,
and both are `ACC-R72`'s: a pair's two ends have *roles* — the wallet's row is the purchase and the
other is the funding — so the read names them, and a request sends two ids with no roles at all,
because which is which is a fact about the two accounts.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: `ACC-S81`'s two days: the purchase in the wallet on the fourth, the funding on the second.
BOUGHT_ON = date(2026, 11, 4)
FUNDED_ON = date(2026, 11, 2)
#: `ACC-S81`'s amount, which both rows carry with the same sign (`ACC-R72`).
A_PURCHASE = -4299


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant these tests call now, and the one a test may move."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The whole application, as the entrypoint builds it, on this file's database."""
    return api.app_on(database, clock=clock)


async def an_account(
    client: httpx.AsyncClient, *, token: str | None, name: str, type: str = "CHECKING"
) -> str:
    """A manual account made through the route, by its id (`ACC-S01`)."""
    made = await accounts_api.create_account(client, token=token, name=name, type=type)
    assert made.status_code == 201, made.text
    return str(made.json()["account"]["id"])


async def a_place_for_a_pair(
    database: TestDatabase, client: httpx.AsyncClient, token: str | None
) -> tuple[str, str, str]:
    """`ACC-S81`'s stage: the wallet, the account that funds it, and a card to spend from."""
    return (
        await an_account(client, token=token, name="PayPal", type="WALLET"),
        await an_account(client, token=token, name="Everyday Checking"),
        await an_account(client, token=token, name="Rewards Card", type="CREDIT_CARD"),
    )


async def a_purchase_and_its_funding(
    database: TestDatabase,
    *,
    wallet: str,
    card: str,
    amount_minor: int = A_PURCHASE,
    bought_on: date = BOUGHT_ON,
    funded_on: date = FUNDED_ON,
) -> tuple[str, str]:
    """`ACC-S81`'s pair: a purchase in the wallet and the card row that paid for it."""
    purchase = await accounts_api.add_transaction(
        database,
        account_id=wallet,
        amount_minor=amount_minor,
        description="Coffee Co",
        posted_date=bought_on,
    )
    funding = await accounts_api.add_transaction(
        database,
        account_id=card,
        amount_minor=amount_minor,
        description="PAYPAL *INST XFER",
        posted_date=funded_on,
    )
    return purchase, funding


def the_offered_pairs(answer: httpx.Response) -> list[frozenset[str]]:
    """The pairs a suggestions read offers, either way round (`ACC-R77`).

    A read names each end as a whole row — a screen shows each side's account, amount and date — so
    the two ids are taken out of the rows.
    """
    return [
        frozenset({one["purchase"]["id"], one["funding"]["id"]})
        for one in answer.json()["suggestions"]
    ]


def the_pairs_of(named: list[dict[str, str]]) -> list[frozenset[str]]:
    """The pairs one heading of a bulk answer names, each taken either way round (`ACC-R77`)."""
    return [frozenset({one["transaction_a_id"], one["transaction_b_id"]}) for one in named]


@pytest.mark.anyio
async def test_ACC_R72_a_purchase_is_linked_to_its_funding_and_the_roles_are_the_accounts_own(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R72`: two rows of two accounts become one purchase and its funding.

    The request sends two ids and no roles, and the answer names them: the wallet's row is the
    purchase and the card's is the funding, whichever order the request wrote them in.
    """
    async with api.signed_in(app) as (sam, sam_token):
        wallet, _checking, card = await a_place_for_a_pair(database, sam, sam_token)
        purchase, funding = await a_purchase_and_its_funding(database, wallet=wallet, card=card)

        linked = await accounts_api.link_as_paid_through(
            sam, token=sam_token, transaction_a_id=funding, transaction_b_id=purchase
        )

        assert linked.status_code == 201, linked.text
        made = linked.json()["paid_through"]
        assert made["purchase_transaction_id"] == purchase
        assert made["funding_transaction_id"] == funding
        assert made["created_at"] == NOW.isoformat()

        held = await accounts_api.paid_through_link_rows(database)
        assert len(held) == 1
        assert str(held[0]["id"]) == made["id"]
        assert str(held[0]["purchase_transaction_id"]) == purchase

        # The same pair again is the same link, and `ACC-R73` refuses it rather than writing one.
        again = await accounts_api.link_as_paid_through(
            sam, token=sam_token, transaction_a_id=purchase, transaction_b_id=funding
        )
        assert again.status_code == 409
        assert again.json()["error"]["code"] == "transaction_already_linked"
        assert len(await accounts_api.paid_through_link_rows(database)) == 1


@pytest.mark.anyio
async def test_ACC_S77_a_pair_that_breaks_a_condition_is_refused_naming_the_condition(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S77`, `ACC-R72`: each of the three conditions, refused with the one it broke.

    The wallet condition is tried both ways round — neither account a wallet, and both of them — and
    the accounts condition is one account's two rows. Nothing is stored by any of the four.
    """
    async with api.signed_in(app) as (sam, sam_token):
        wallet, checking, card = await a_place_for_a_pair(database, sam, sam_token)
        venmo = await an_account(sam, token=sam_token, name="Venmo", type="WALLET")
        here = await accounts_api.add_transaction(
            database, account_id=checking, amount_minor=A_PURCHASE, posted_date=BOUGHT_ON
        )
        there = await accounts_api.add_transaction(
            database, account_id=card, amount_minor=A_PURCHASE, posted_date=FUNDED_ON
        )
        a_wallet_row = await accounts_api.add_transaction(
            database, account_id=wallet, amount_minor=A_PURCHASE, posted_date=BOUGHT_ON
        )
        another_wallet_row = await accounts_api.add_transaction(
            database, account_id=venmo, amount_minor=A_PURCHASE, posted_date=FUNDED_ON
        )
        opposite = await accounts_api.add_transaction(
            database, account_id=card, amount_minor=-A_PURCHASE, posted_date=FUNDED_ON
        )
        beside_it = await accounts_api.add_transaction(
            database, account_id=wallet, amount_minor=A_PURCHASE - 1, posted_date=BOUGHT_ON
        )

        for first, second, code in (
            (here, there, "paid_through_needs_a_wallet"),
            (a_wallet_row, another_wallet_row, "paid_through_needs_a_wallet"),
            (a_wallet_row, opposite, "paid_through_amounts_differ"),
            (a_wallet_row, beside_it, "paid_through_needs_two_accounts"),
        ):
            refused = await accounts_api.link_as_paid_through(
                sam, token=sam_token, transaction_a_id=first, transaction_b_id=second
            )

            assert refused.status_code == 422, refused.text
            assert refused.json()["error"]["code"] == code

        assert await accounts_api.paid_through_link_rows(database) == []


@pytest.mark.anyio
async def test_ACC_R72_a_refund_pair_links_the_same_way_as_a_purchase(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R72`: the amounts are equal with the same sign, so two credits are a pair too."""
    async with api.signed_in(app) as (sam, sam_token):
        wallet, _checking, card = await a_place_for_a_pair(database, sam, sam_token)
        refunded, returned = await a_purchase_and_its_funding(
            database, wallet=wallet, card=card, amount_minor=4299
        )

        linked = await accounts_api.link_as_paid_through(
            sam, token=sam_token, transaction_a_id=refunded, transaction_b_id=returned
        )

        assert linked.status_code == 201, linked.text
        assert linked.json()["paid_through"]["purchase_transaction_id"] == refunded


@pytest.mark.anyio
async def test_ACC_S78_a_row_in_a_link_of_either_kind_takes_no_second_one(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S78`, `ACC-R73`: one rule, and both directions through the two routes that write.

    A row already in a transfer is refused as the funding of a pair, and a row that is the funding
    of a pair is refused as an end of a transfer. Each refusal leaves the link that exists
    unchanged. The amounts are arranged to be equal in every pair tried, so the condition `ACC-R72`
    refuses on cannot be the one that answers: the refusal that comes back is `ACC-R73`'s.
    """
    async with api.signed_in(app) as (sam, sam_token):
        wallet, checking, card = await a_place_for_a_pair(database, sam, sam_token)
        purchase = await accounts_api.add_transaction(
            database, account_id=wallet, amount_minor=-5000, posted_date=BOUGHT_ON
        )
        funding = await accounts_api.add_transaction(
            database, account_id=card, amount_minor=-5000, posted_date=FUNDED_ON
        )
        out = await accounts_api.add_transaction(
            database, account_id=checking, amount_minor=-5000, posted_date=BOUGHT_ON
        )
        back = await accounts_api.add_transaction(
            database, account_id=card, amount_minor=5000, posted_date=FUNDED_ON
        )
        another = await accounts_api.add_transaction(
            database, account_id=checking, amount_minor=5000, posted_date=FUNDED_ON
        )
        assert (
            await accounts_api.link_transactions(
                sam, token=sam_token, transaction_a_id=out, transaction_b_id=back
            )
        ).status_code == 201

        as_a_funding = await accounts_api.link_as_paid_through(
            sam, token=sam_token, transaction_a_id=purchase, transaction_b_id=out
        )

        assert as_a_funding.status_code == 409, as_a_funding.text
        assert as_a_funding.json()["error"]["code"] == "transaction_already_linked"
        assert await accounts_api.paid_through_link_rows(database) == []
        assert len(await accounts_api.transfer_link_rows(database)) == 1

        assert (
            await accounts_api.link_as_paid_through(
                sam, token=sam_token, transaction_a_id=purchase, transaction_b_id=funding
            )
        ).status_code == 201

        for first, second in ((funding, another), (another, funding)):
            as_a_transfer = await accounts_api.link_transactions(
                sam, token=sam_token, transaction_a_id=first, transaction_b_id=second
            )
            assert as_a_transfer.status_code == 409, as_a_transfer.text
            assert as_a_transfer.json()["error"]["code"] == "transaction_already_linked"

        assert len(await accounts_api.transfer_link_rows(database)) == 1
        assert len(await accounts_api.paid_through_link_rows(database)) == 1


@pytest.mark.anyio
async def test_ACC_S81_a_suggested_pair_names_the_purchase_and_the_funding_and_links_nothing(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S81`, `ACC-R76`: one pair offered, each end named for what it is, and nothing linked."""
    async with api.signed_in(app) as (sam, sam_token):
        wallet, _checking, card = await a_place_for_a_pair(database, sam, sam_token)
        purchase, funding = await a_purchase_and_its_funding(database, wallet=wallet, card=card)
        # Five days apart, which is outside the window of `ACC-R76` and no suggestion. Its own
        # amount keeps it from pairing with either row of the first pair.
        _too_early_purchase, too_early = await a_purchase_and_its_funding(
            database, wallet=wallet, card=card, amount_minor=-1234, funded_on=date(2026, 10, 30)
        )

        answer = await accounts_api.read_paid_through_suggestions(sam)

        assert answer.status_code == 200, answer.text
        offered = answer.json()["suggestions"]
        assert len(offered) == 1
        assert offered[0]["purchase"]["id"] == purchase
        assert offered[0]["purchase"]["account_id"] == wallet
        assert offered[0]["funding"]["id"] == funding
        assert offered[0]["funding"]["account_id"] == card
        assert offered[0]["purchase"]["amount_minor"] == A_PURCHASE
        assert too_early not in {one["funding"]["id"] for one in offered}
        assert answer.json()["total_count"] == 1

        assert await accounts_api.paid_through_link_rows(database) == [], "a read linked something"


@pytest.mark.anyio
async def test_ACC_R77_the_suggestions_are_paged_and_a_size_that_is_not_offered_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R77`: page by page at a size the read offers, and two requests refused.

    Eleven pairs are arranged, so `per_page=10` answers ten of them and then the eleventh — which is
    what "page by page" means and what a single pair could not show. The two requests `ACC-R57`
    refuses are refused here the same way: a size this read does not offer, and a page below the
    first. The order is the most recent pair first, so the first page holds the eleven newest.
    """
    async with api.signed_in(app) as (sam, sam_token):
        wallet, _checking, card = await a_place_for_a_pair(database, sam, sam_token)
        pairs = [
            await a_purchase_and_its_funding(
                database,
                wallet=wallet,
                card=card,
                amount_minor=-(100 + day),
                bought_on=date(2026, 11, day),
                funded_on=date(2026, 11, day) - timedelta(days=2),
            )
            for day in range(1, 12)
        ]

        page_one = await accounts_api.read_paid_through_suggestions(sam, page=1, per_page=10)
        page_two = await accounts_api.read_paid_through_suggestions(sam, page=2, per_page=10)

        assert page_one.status_code == 200, page_one.text
        assert page_one.json()["total_count"] == 11
        assert page_one.json()["page"] == {"number": 1, "per_page": 10, "rows": 10, "pages": 2}
        assert page_two.json()["page"] == {"number": 2, "per_page": 10, "rows": 1, "pages": 2}
        assert the_offered_pairs(page_one) == [frozenset(one) for one in reversed(pairs[1:])]
        assert the_offered_pairs(page_two) == [frozenset(pairs[0])]

        too_big = await accounts_api.read_paid_through_suggestions(sam, per_page=25)
        below_the_first = await accounts_api.read_paid_through_suggestions(sam, page=0)

        assert too_big.status_code == 422
        assert too_big.json()["error"]["code"] == "unknown_page_size"
        assert below_the_first.status_code == 422
        assert below_the_first.json()["error"]["code"] == "invalid_page_number"


@pytest.mark.anyio
async def test_ACC_S82_several_pairs_are_linked_at_once_and_a_stale_one_is_named(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S82`, `ACC-R77`: three pairs chosen at once, one of them no longer linkable.

    The refused pair is named with its refusal and the other two are linked, which is what makes a
    press over several pairs a report rather than one act: nothing about the pair that could not be
    linked stops the pairs that could.
    """
    async with api.signed_in(app) as (sam, sam_token):
        wallet, checking, card = await a_place_for_a_pair(database, sam, sam_token)
        first = await a_purchase_and_its_funding(
            database, wallet=wallet, card=card, amount_minor=-1000, funded_on=date(2026, 11, 2)
        )
        second = await a_purchase_and_its_funding(
            database, wallet=wallet, card=card, amount_minor=-2000, funded_on=date(2026, 11, 3)
        )
        third = await a_purchase_and_its_funding(
            database, wallet=wallet, card=card, amount_minor=-3000, funded_on=date(2026, 11, 4)
        )
        # The third pair's purchase is linked as a transfer before the press, so it is stale.
        out = await accounts_api.add_transaction(
            database, account_id=checking, amount_minor=3000, posted_date=date(2026, 11, 4)
        )
        assert (
            await accounts_api.link_transactions(
                sam, token=sam_token, transaction_a_id=third[0], transaction_b_id=out
            )
        ).status_code == 201

        answered = await accounts_api.answer_paid_through_suggestions(
            sam,
            token=sam_token,
            action="LINK",
            pairs=[
                accounts_api.a_pair(*first),
                accounts_api.a_pair(*second),
                accounts_api.a_pair(*third),
            ],
        )

        assert answered.status_code == 200, answered.text
        body = answered.json()
        assert body["action"] == "LINK"
        assert the_pairs_of(body["answered"]) == [frozenset(first), frozenset(second)]
        assert len(body["refused"]) == 1
        refused = body["refused"][0]
        assert {refused["transaction_a_id"], refused["transaction_b_id"]} == set(third)
        assert refused["code"] == "transaction_already_linked"

        held = await accounts_api.paid_through_link_rows(database)
        assert {
            frozenset({str(row["purchase_transaction_id"]), str(row["funding_transaction_id"])})
            for row in held
        } == {frozenset(first), frozenset(second)}
        assert len(await accounts_api.transfer_link_rows(database)) == 1, "another row changed"


@pytest.mark.anyio
async def test_ACC_S82_a_dismissed_pair_is_not_offered_again_and_the_act_is_recorded(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S82`, `ACC-R76`: a dismissal is stored, recorded, and final."""
    async with api.signed_in(app) as (sam, sam_token):
        sam_id = str((await identity.member_row(database, "sam"))["id"])
        wallet, _checking, card = await a_place_for_a_pair(database, sam, sam_token)
        purchase, funding = await a_purchase_and_its_funding(database, wallet=wallet, card=card)

        dismissed = await accounts_api.dismiss_paid_through_suggestion(
            sam, token=sam_token, transaction_a_id=funding, transaction_b_id=purchase
        )

        assert dismissed.status_code == 201, dismissed.text
        made = dismissed.json()["dismissal"]
        assert {made["transaction_a_id"], made["transaction_b_id"]} == {purchase, funding}
        assert made["dismissed_by_member_id"] == sam_id
        assert len(await accounts_api.paid_through_dismissal_rows(database)) == 1

        offered = await accounts_api.read_paid_through_suggestions(sam)
        assert offered.json()["suggestions"] == []
        assert await accounts_api.paid_through_link_rows(database) == []

    records = await identity.audit_rows(database, "paid_through_suggestion_dismissed")
    assert len(records) == 1, f"{len(records)} records of one dismissal"
    assert str(records[0]["acting_member_id"]) == sam_id
    details = records[0]["details"]
    assert {details["transaction_a_id"], details["transaction_b_id"]} == {purchase, funding}
    assert details["dismissal_id"] == made["id"]


@pytest.mark.anyio
async def test_ACC_S79_unlinking_returns_the_pair_and_records_the_act_once(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S79`, `ACC-R75`: the link goes, one record is written, and the pair is not offered.

    `ACC-S79` asks for one record of the removal, so the dismissal the removal also writes is not a
    second act in the trail — the transfers' own decision, taken here for the same reason: equal
    amounts within three days stay equal within three days, and `ACC-R76` would offer the pair a
    member has just undone.
    """
    async with api.signed_in(app) as (sam, sam_token):
        sam_id = str((await identity.member_row(database, "sam"))["id"])
        wallet, _checking, card = await a_place_for_a_pair(database, sam, sam_token)
        purchase, funding = await a_purchase_and_its_funding(database, wallet=wallet, card=card)
        linked = await accounts_api.link_as_paid_through(
            sam, token=sam_token, transaction_a_id=purchase, transaction_b_id=funding
        )
        link_id = str(linked.json()["paid_through"]["id"])

        removed = await accounts_api.remove_paid_through_link(sam, link_id, token=sam_token)

        assert removed.status_code == 204, removed.text
        assert await accounts_api.paid_through_link_rows(database) == []
        offered = await accounts_api.read_paid_through_suggestions(sam)
        assert offered.json()["suggestions"] == []

    records = await identity.audit_rows(database, "paid_through_unlinked")
    assert len(records) == 1, f"{len(records)} records of one removal"
    assert str(records[0]["acting_member_id"]) == sam_id
    details = records[0]["details"]
    assert details["link_id"] == link_id
    assert {details["purchase_transaction_id"], details["funding_transaction_id"]} == {
        purchase,
        funding,
    }


@pytest.mark.anyio
async def test_ACC_R75_a_linked_row_is_not_deleted_until_the_link_goes(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R75`, `ACC-R08`'s shape: the link stands until a member unlinks the pair.

    A row whose delete went through while it was an end of a link would leave a link in no list and
    no balance while `ACC-R08` still counted it against the archive — a link a member could
    neither see nor remove. So the order is the link's removal and then the delete.
    """
    async with api.signed_in(app) as (sam, sam_token):
        wallet, _checking, card = await a_place_for_a_pair(database, sam, sam_token)
        purchase, funding = await a_purchase_and_its_funding(database, wallet=wallet, card=card)
        linked = await accounts_api.link_as_paid_through(
            sam, token=sam_token, transaction_a_id=purchase, transaction_b_id=funding
        )
        link_id = str(linked.json()["paid_through"]["id"])

        refused = await accounts_api.delete_transaction(sam, funding, token=sam_token)

        assert refused.status_code == 409, refused.text
        assert refused.json()["error"]["code"] == "transaction_in_transfer"
        held = await accounts_api.transaction_row(database, funding)
        assert held is not None
        assert held["deleted_at"] is None

        assert (
            await accounts_api.remove_paid_through_link(sam, link_id, token=sam_token)
        ).status_code == 204
        assert (
            await accounts_api.delete_transaction(sam, funding, token=sam_token)
        ).status_code == 204


@pytest.mark.anyio
async def test_ACC_R75_unlinking_a_link_nobody_holds_is_refused_as_absent(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R75` with `ACC-R11`: a link id nobody holds is answered as a link that is not there."""
    async with api.signed_in(app) as (sam, sam_token):
        await a_place_for_a_pair(database, sam, sam_token)

        refused = await accounts_api.remove_paid_through_link(
            sam, accounts_api.new_id(), token=sam_token
        )

        assert refused.status_code == 404, refused.text
        assert refused.json()["error"]["code"] == "paid_through_link_not_found"

    assert await identity.audit_rows(database, "paid_through_unlinked") == []


@pytest.mark.anyio
async def test_ACC_R13_a_viewer_reads_the_suggestions_and_changes_no_paid_through_link(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R13`, `ACC-R77`: a Viewer reads the suggestions and answers none of them."""
    async with api.signed_in(app) as (sam, sam_token):
        wallet, _checking, card = await a_place_for_a_pair(database, sam, sam_token)
        purchase, funding = await a_purchase_and_its_funding(database, wallet=wallet, card=card)
        linked = await accounts_api.link_as_paid_through(
            sam, token=sam_token, transaction_a_id=purchase, transaction_b_id=funding
        )
        link_id = str(linked.json()["paid_through"]["id"])
        await identity.add_member(database, login_name="vera", created_at=NOW, role=Role.VIEWER)

        async with api.joined(app, login_name="vera") as (vera, vera_token):
            assert (await accounts_api.read_paid_through_suggestions(vera)).status_code == 200

            refused = (
                await accounts_api.link_as_paid_through(
                    vera, token=vera_token, transaction_a_id=purchase, transaction_b_id=funding
                ),
                await accounts_api.remove_paid_through_link(vera, link_id, token=vera_token),
                await accounts_api.dismiss_paid_through_suggestion(
                    vera, token=vera_token, transaction_a_id=purchase, transaction_b_id=funding
                ),
                await accounts_api.answer_paid_through_suggestions(
                    vera,
                    token=vera_token,
                    action="LINK",
                    pairs=[accounts_api.a_pair(purchase, funding)],
                ),
            )

            for one in refused:
                assert one.status_code == 403, one.text
                assert one.json()["error"]["code"] == "forbidden"
                assert Role.VIEWER.value in one.json()["error"]["message"]

    assert len(await accounts_api.paid_through_link_rows(database)) == 1, "a link changed"
    assert await accounts_api.paid_through_dismissal_rows(database) == []
