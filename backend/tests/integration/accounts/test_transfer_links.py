"""Transfers over HTTP: `ACC-S25` to `S28`, and the refusals around them (`ACC-R27` to `ACC-R30`).

The rules are `ACC-R27` to `ACC-R30`, and what these tests hold is all four through the real HTTP
layer over a database the real migrations made. Every act is checked twice over: the response says
what happened, and the tables say what is left behind — the two rows, the link, the dismissal, the
trail, and the month's figures.

The figures half of `ACC-S25` and `S27` is asserted at the storage boundary, as slices 2.4's note
recorded for its own: there is no route that returns a month's income and spending until `ACC-R38`'s
list arrives in slice 2.7, so the rows are read back the way the application reads them — through
`all_for`, which hands each row the link it is an end of — and the figure is the domain's own
`month_figures` over them. Nothing of ours is doubled: the rows are PostgreSQL's, the link is
PostgreSQL's, and what is called is the same function the list of 2.7 will call.

Three things in this file are decisions rather than quotations, and each is in the slice's note: a
linked row is not deleted until the link goes (the shape `ACC-R08` gives an account), removing a
link also dismisses that pair so `ACC-R30` does not re-offer what a member has just undone, and a
dismissal is final.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime

import httpx
import pytest
from starlette.types import ASGIApp

from spendle.accounts.domain.errors import TransactionAlreadyLinked
from spendle.accounts.domain.reporting import counted_in_figures, month_figures
from spendle.accounts.domain.transfers import TransferLink
from spendle.shared.domain.money import Money
from spendle.shared.domain.timezone import YearMonth
from spendle.shared.domain.viewer import Role
from tests.support import accounts as accounts_api
from tests.support import api, identity
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
NOVEMBER = YearMonth(2026, 11)
#: `ACC-S28`'s two days, and the pair's amount, which is the same going out and coming back.
PAID_ON = date(2026, 11, 3)
RETURNED_ON = date(2026, 11, 5)
A_PAYMENT = -12999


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


async def a_place_for_a_transfer(
    database: TestDatabase, client: httpx.AsyncClient, token: str | None
) -> tuple[str, str]:
    """A checking account and a credit card, which is `ACC-S25`'s and `S28`'s stage."""
    return (
        await an_account(client, token=token, name="Everyday Checking"),
        await an_account(client, token=token, name="Rewards Card", type="CREDIT_CARD"),
    )


@pytest.mark.anyio
async def test_ACC_S25_a_linked_pair_stays_in_both_accounts_and_leaves_the_figures(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S25`, `ACC-R27`, `ACC-R28`: both rows stay put, and neither is income or spending.

    The money did move, so both accounts keep it: each row is still in its own account's list, still
    in its own account's balance, and the link is named on the row. What changes is the month:
    before the link the pair is 50 spent, and after it the month counts neither half — which is what
    the figures read over the stored rows say.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking, card = await a_place_for_a_transfer(database, sam, sam_token)
        out = await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=-5000,
            description="NORTHFIELD ONLINE PMT",
            posted_date=PAID_ON,
        )
        back = await accounts_api.add_transaction(
            database,
            account_id=card,
            amount_minor=5000,
            description="Payment — Thank You",
            posted_date=RETURNED_ON,
        )

        async with accounts_api.database_on(database) as repositories:
            just_spending = await repositories.transactions.all_for(checking)
        before = month_figures(just_spending, month=NOVEMBER)
        assert before.spending == Money.from_minor(-5000)

        made = await accounts_api.link_transactions(
            sam, token=sam_token, transaction_a_id=out, transaction_b_id=back
        )

        assert made.status_code == 201, made.text
        transfer = made.json()["transfer"]
        link_id = str(transfer["id"])
        assert {transfer["transaction_a_id"], transfer["transaction_b_id"]} == {out, back}
        assert transfer["created_at"] == NOW.isoformat()

        # Both rows are still in their own account's list, and each names the link it is an end of.
        for account_id, held_id in ((checking, out), (card, back)):
            listed = await accounts_api.read_account_transactions(sam, account_id)
            assert listed.status_code == 200, listed.text
            rows = listed.json()["transactions"]
            assert [row["id"] for row in rows] == [held_id]
            assert rows[0]["transfer_link_id"] == link_id

        # Both balances still hold the money, because it really did move between the two accounts.
        for account_id, balance in ((checking, -5000), (card, 5000)):
            shown = await accounts_api.read_account(sam, account_id)
            assert shown.json()["account"]["balance"]["minor_units"] == balance

        # The month counts neither half. The rows are read back as the application reads them, so
        # the link is PostgreSQL's and the figure is the domain's own (`ACC-R28`).
        async with accounts_api.database_on(database) as repositories:
            out_again = await repositories.transactions.all_for(checking)
            back_again = await repositories.transactions.all_for(card)
        assert counted_in_figures(out_again[0]) is False
        assert counted_in_figures(back_again[0]) is False
        assert [one.transfer_link_id for one in out_again + back_again] == [link_id, link_id]
        figures = month_figures(out_again + back_again, month=NOVEMBER)
        assert figures.counted == 0
        assert figures.income == Money.from_minor(0)
        assert figures.spending == Money.from_minor(0)

        assert len(await accounts_api.transfer_link_rows(database)) == 1


@pytest.mark.anyio
async def test_ACC_S26_a_third_transaction_linked_to_a_linked_one_is_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S26`, `ACC-R27`: the second link is refused and the first is untouched."""
    async with api.signed_in(app) as (sam, sam_token):
        checking, card = await a_place_for_a_transfer(database, sam, sam_token)
        out = await accounts_api.add_transaction(
            database, account_id=checking, amount_minor=A_PAYMENT, posted_date=PAID_ON
        )
        back = await accounts_api.add_transaction(
            database, account_id=card, amount_minor=-A_PAYMENT, posted_date=RETURNED_ON
        )
        third = await accounts_api.add_transaction(
            database, account_id=card, amount_minor=-3000, posted_date=RETURNED_ON
        )
        first = await accounts_api.link_transactions(
            sam, token=sam_token, transaction_a_id=out, transaction_b_id=back
        )
        assert first.status_code == 201, first.text

        refused = await accounts_api.link_transactions(
            sam, token=sam_token, transaction_a_id=third, transaction_b_id=out
        )

        assert refused.status_code == 409, refused.text
        assert refused.json()["error"]["code"] == "transaction_already_linked"

    held = await accounts_api.transfer_link_rows(database)
    assert len(held) == 1, f"{len(held)} links, and only the first was asked for"
    assert {str(held[0]["transaction_a_id"]), str(held[0]["transaction_b_id"])} == {out, back}
    assert str(held[0]["id"]) == str(first.json()["transfer"]["id"])


@pytest.mark.anyio
async def test_ACC_R27_the_write_refuses_a_second_link_at_the_database_boundary(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R27`: the schema is the backstop, so a race is a refusal rather than a 500.

    The rule's own check is a read, and a read can be overtaken; the two rows of an existing link
    are therefore written again through the repository, straight past that check, and what answers
    is the deferred constraint trigger of the migration — the same shape `ACC-R25`'s write has here.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking, card = await a_place_for_a_transfer(database, sam, sam_token)
        out = await accounts_api.add_transaction(
            database, account_id=checking, amount_minor=A_PAYMENT, posted_date=PAID_ON
        )
        back = await accounts_api.add_transaction(
            database, account_id=card, amount_minor=-A_PAYMENT, posted_date=RETURNED_ON
        )
        assert (
            await accounts_api.link_transactions(
                sam, token=sam_token, transaction_a_id=out, transaction_b_id=back
            )
        ).status_code == 201

    async with accounts_api.database_on(database) as repositories:
        for first, second in ((out, back), (back, out)):
            with pytest.raises(TransactionAlreadyLinked) as refused:
                await repositories.transfers.add(
                    TransferLink(
                        id=accounts_api.new_id(),
                        transaction_a_id=first,
                        transaction_b_id=second,
                        created_at=NOW,
                    )
                )
            assert refused.value.code == "transaction_already_linked"

    held = await accounts_api.transfer_link_rows(database)
    assert len(held) == 1, f"{len(held)} links: the refusals wrote one of their own"


@pytest.mark.anyio
async def test_ACC_S27_removing_a_link_returns_the_pair_to_the_figures_and_records_it(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S27`, `ACC-R29`: both rows are ordinary again, and the trail holds the removal."""
    async with api.signed_in(app) as (sam, sam_token):
        sam_id = str((await identity.member_row(database, "sam"))["id"])
        checking, card = await a_place_for_a_transfer(database, sam, sam_token)
        out = await accounts_api.add_transaction(
            database, account_id=checking, amount_minor=-5000, posted_date=PAID_ON
        )
        back = await accounts_api.add_transaction(
            database, account_id=card, amount_minor=5000, posted_date=RETURNED_ON
        )
        linked = await accounts_api.link_transactions(
            sam, token=sam_token, transaction_a_id=out, transaction_b_id=back
        )
        link_id = str(linked.json()["transfer"]["id"])

        removed = await accounts_api.remove_transfer_link(sam, link_id, token=sam_token)

        assert removed.status_code == 204, removed.text
        assert await accounts_api.transfer_link_rows(database) == []

        # Both rows are ordinary spending and income again, each in its own account's figures.
        async with accounts_api.database_on(database) as repositories:
            out_again = await repositories.transactions.all_for(checking)
            back_again = await repositories.transactions.all_for(card)
        assert counted_in_figures(out_again[0]) is True
        assert counted_in_figures(back_again[0]) is True
        assert out_again[0].transfer_link_id is None
        figures = month_figures(out_again, month=NOVEMBER)
        assert figures.counted == 1
        assert figures.spending == Money.from_minor(-5000)
        # `ACC-R30` does not re-offer what a member has just undone (the slice's decision).
        assert (await accounts_api.read_transfer_suggestions(sam)).json()["suggestions"] == []

    records = await identity.audit_rows(database, "transfer_unlinked")
    assert len(records) == 1, f"{len(records)} records of one removal"
    assert str(records[0]["acting_member_id"]) == sam_id
    details = records[0]["details"]
    assert {details["transaction_a_id"], details["transaction_b_id"]} == {out, back}
    assert details["link_id"] == link_id


@pytest.mark.anyio
async def test_ACC_S28_a_pair_is_suggested_and_nothing_is_linked_until_it_is_accepted(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S28`, `ACC-R30`: one suggestion names the pair, and the link waits for a member."""
    async with api.signed_in(app) as (sam, sam_token):
        checking, card = await a_place_for_a_transfer(database, sam, sam_token)
        out = await accounts_api.add_transaction(
            database,
            account_id=checking,
            amount_minor=A_PAYMENT,
            description="NORTHFIELD ONLINE PMT",
            posted_date=PAID_ON,
        )
        back = await accounts_api.add_transaction(
            database,
            account_id=card,
            amount_minor=-A_PAYMENT,
            description="Payment — Thank You",
            posted_date=RETURNED_ON,
        )

        suggested = await accounts_api.read_transfer_suggestions(sam)

        assert suggested.status_code == 200, suggested.text
        found = suggested.json()["suggestions"]
        assert len(found) == 1, f"{len(found)} suggestions of one pair"
        assert {found[0]["transaction_a"]["id"], found[0]["transaction_b"]["id"]} == {out, back}
        assert found[0]["transaction_a"]["account_id"] in (checking, card)
        assert found[0]["transaction_b"]["account_id"] in (checking, card)
        both = found[0]["transaction_a"]["amount_minor"] + found[0]["transaction_b"]["amount_minor"]
        assert both == 0, "a suggestion is two exact opposites"
        assert found[0]["transaction_a"]["transfer_link_id"] is None

        # `ACC-R30` says a suggestion is never linked on its own: reading one wrote nothing at all.
        assert await accounts_api.transfer_link_rows(database) == []
        async with accounts_api.database_on(database) as repositories:
            assert (await repositories.transactions.all_for(checking))[0].transfer_link_id is None

        accepted = await accounts_api.link_transactions(
            sam, token=sam_token, transaction_a_id=out, transaction_b_id=back
        )

        assert accepted.status_code == 201, accepted.text
        assert (await accounts_api.read_transfer_suggestions(sam)).json()["suggestions"] == []


@pytest.mark.anyio
async def test_ACC_R30_a_dismissed_pair_is_not_offered_again_and_the_act_is_recorded(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R30`: a member dismisses the suggestion, and it is not made a second time."""
    async with api.signed_in(app) as (sam, sam_token):
        sam_id = str((await identity.member_row(database, "sam"))["id"])
        checking, card = await a_place_for_a_transfer(database, sam, sam_token)
        out = await accounts_api.add_transaction(
            database, account_id=checking, amount_minor=A_PAYMENT, posted_date=PAID_ON
        )
        back = await accounts_api.add_transaction(
            database, account_id=card, amount_minor=-A_PAYMENT, posted_date=RETURNED_ON
        )
        assert (await accounts_api.read_transfer_suggestions(sam)).json()["suggestions"] != []

        dismissed = await accounts_api.dismiss_transfer_suggestion(
            sam, token=sam_token, transaction_a_id=out, transaction_b_id=back
        )

        assert dismissed.status_code == 201, dismissed.text
        body = dismissed.json()["dismissal"]
        assert {body["transaction_a_id"], body["transaction_b_id"]} == {out, back}
        assert body["dismissed_by_member_id"] == sam_id
        assert body["dismissed_at"] == NOW.isoformat()
        assert (await accounts_api.read_transfer_suggestions(sam)).json()["suggestions"] == []
        # A dismissal is not a link: neither row is in a transfer, and both stay ordinary rows.
        assert await accounts_api.transfer_link_rows(database) == []

    held = await accounts_api.transfer_dismissal_rows(database)
    assert len(held) == 1, f"{len(held)} dismissals of one pair"
    records = await identity.audit_rows(database, "transfer_suggestion_dismissed")
    assert len(records) == 1, f"{len(records)} records of one dismissal"
    assert str(records[0]["acting_member_id"]) == sam_id


@pytest.mark.anyio
async def test_ACC_R27_a_pair_of_one_account_and_an_id_nobody_holds_are_refused(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R27`, `ACC-R12`: a pair inside one account is refused, and an unknown row is absent."""
    async with api.signed_in(app) as (sam, sam_token):
        checking, _card = await a_place_for_a_transfer(database, sam, sam_token)
        mine = await accounts_api.add_transaction(
            database, account_id=checking, amount_minor=-5000, posted_date=PAID_ON
        )
        also_mine = await accounts_api.add_transaction(
            database, account_id=checking, amount_minor=5000, posted_date=RETURNED_ON
        )

        refused = await accounts_api.link_transactions(
            sam, token=sam_token, transaction_a_id=mine, transaction_b_id=also_mine
        )
        absent = await accounts_api.link_transactions(
            sam,
            token=sam_token,
            transaction_a_id=accounts_api.new_id(),
            transaction_b_id=also_mine,
        )

        assert refused.status_code == 422, refused.text
        assert refused.json()["error"]["code"] == "transfer_needs_two_accounts"
        assert refused.json()["error"]["field"] == "transaction_b_id"
        assert absent.status_code == 404, absent.text
        assert absent.json()["error"]["code"] == "transaction_not_found"

    assert await accounts_api.transfer_link_rows(database) == []


@pytest.mark.anyio
async def test_ACC_R29_removing_a_link_nobody_holds_is_refused_as_absent(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R29`: a link id nobody holds answers as if it did not exist (`ACC-R11`)."""
    async with api.signed_in(app) as (sam, sam_token):
        await a_place_for_a_transfer(database, sam, sam_token)

        refused = await accounts_api.remove_transfer_link(
            sam, accounts_api.new_id(), token=sam_token
        )

        assert refused.status_code == 404, refused.text
        assert refused.json()["error"]["code"] == "transfer_link_not_found"

    assert await identity.audit_rows(database, "transfer_unlinked") == []


@pytest.mark.anyio
async def test_ACC_R29_a_linked_row_is_not_deleted_until_the_link_goes(
    database: TestDatabase, app: ASGIApp
) -> None:
    """The slice's decision, in `ACC-R08`'s shape: the link stands until a member removes it."""
    async with api.signed_in(app) as (sam, sam_token):
        checking, card = await a_place_for_a_transfer(database, sam, sam_token)
        out = await accounts_api.add_transaction(
            database, account_id=checking, amount_minor=-5000, posted_date=PAID_ON
        )
        back = await accounts_api.add_transaction(
            database, account_id=card, amount_minor=5000, posted_date=RETURNED_ON
        )
        linked = await accounts_api.link_transactions(
            sam, token=sam_token, transaction_a_id=out, transaction_b_id=back
        )
        link_id = str(linked.json()["transfer"]["id"])

        refused = await accounts_api.delete_transaction(sam, out, token=sam_token)

        assert refused.status_code == 409, refused.text
        assert refused.json()["error"]["code"] == "transaction_in_transfer"
        held = await accounts_api.transaction_row(database, out)
        assert held is not None
        assert held["deleted_at"] is None

        assert (
            await accounts_api.remove_transfer_link(sam, link_id, token=sam_token)
        ).status_code == 204
        assert (await accounts_api.delete_transaction(sam, out, token=sam_token)).status_code == 204
        gone = await accounts_api.transaction_row(database, out)
        assert gone is not None
        assert gone["deleted_at"] is not None


@pytest.mark.anyio
async def test_ACC_R13_a_viewer_reads_the_suggestions_and_changes_no_transfer(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-R13`: a Viewer reads the suggestions and is refused every act of `ACC-R27` to `R30`."""
    async with api.signed_in(app) as (sam, sam_token):
        checking, card = await a_place_for_a_transfer(database, sam, sam_token)
        out = await accounts_api.add_transaction(
            database, account_id=checking, amount_minor=A_PAYMENT, posted_date=PAID_ON
        )
        back = await accounts_api.add_transaction(
            database, account_id=card, amount_minor=-A_PAYMENT, posted_date=RETURNED_ON
        )
        linked = await accounts_api.link_transactions(
            sam, token=sam_token, transaction_a_id=out, transaction_b_id=back
        )
        link_id = str(linked.json()["transfer"]["id"])
        await identity.add_member(database, login_name="vera", created_at=NOW, role=Role.VIEWER)

        async with api.joined(app, login_name="vera") as (vera, vera_token):
            read = await accounts_api.read_transfer_suggestions(vera)
            assert read.status_code == 200, read.text

            refused = (
                await accounts_api.link_transactions(
                    vera, token=vera_token, transaction_a_id=out, transaction_b_id=back
                ),
                await accounts_api.remove_transfer_link(vera, link_id, token=vera_token),
                await accounts_api.dismiss_transfer_suggestion(
                    vera, token=vera_token, transaction_a_id=out, transaction_b_id=back
                ),
            )
            for response in refused:
                assert response.status_code == 403, response.text
                assert response.json()["error"]["code"] == "forbidden"
                assert Role.VIEWER.value in response.json()["error"]["message"]

    assert len(await accounts_api.transfer_link_rows(database)) == 1
    assert await accounts_api.transfer_dismissal_rows(database) == []
    assert await identity.audit_rows(database, "transfer_unlinked") == []


async def a_suggested_pair(
    database: TestDatabase, *, first: str, second: str, amount_minor: int, day: date = PAID_ON
) -> tuple[str, str]:
    """One pair `ACC-R30` finds: two rows of two accounts, opposite amounts, on one day."""
    out = await accounts_api.add_transaction(
        database, account_id=first, amount_minor=amount_minor, posted_date=day
    )
    back = await accounts_api.add_transaction(
        database, account_id=second, amount_minor=-amount_minor, posted_date=day
    )
    return out, back


def the_pairs_of(named: list[dict[str, str]]) -> list[frozenset[str]]:
    """The pairs one heading of a bulk answer names, each taken either way round (`ACC-R58`)."""
    return [frozenset({one["transaction_a_id"], one["transaction_b_id"]}) for one in named]


def the_offered_pairs(answer: httpx.Response) -> list[frozenset[str]]:
    """The pairs a suggestions read offers, in the order that read is in (`ACC-R57`).

    A read names each side as a whole row rather than by id, because a screen shows each side's
    account, its amount and its date (`ACC-R30`'s facts), so the two ids are taken out of the rows.
    """
    return [
        frozenset({one["transaction_a"]["id"], one["transaction_b"]["id"]})
        for one in answer.json()["suggestions"]
    ]


@pytest.mark.anyio
async def test_ACC_S55_several_pairs_are_linked_at_once_and_a_stale_one_is_named(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S55`, `ACC-R58`, `ACC-R27`: the press links what it can and names the pair it could not.

    The stale pair is the one whose row a member linked a moment ago: `ACC-S26` refuses that pair
    and only that pair, so the other two become transfers, the third is named with its refusal,
    every link is still one-to-one, and no row outside the two new links changed.
    """
    async with api.signed_in(app) as (sam, sam_token):
        checking, card = await a_place_for_a_transfer(database, sam, sam_token)
        pairs = [
            await a_suggested_pair(
                database, first=checking, second=card, amount_minor=-(1000 + offset)
            )
            for offset in range(3)
        ]
        elsewhere = await accounts_api.add_transaction(
            database, account_id=card, amount_minor=5000, posted_date=RETURNED_ON
        )
        already = await accounts_api.link_transactions(
            sam, token=sam_token, transaction_a_id=pairs[0][0], transaction_b_id=elsewhere
        )
        assert already.status_code == 201, already.text

        answered = await accounts_api.answer_transfer_suggestions(
            sam,
            token=sam_token,
            action="LINK",
            pairs=[accounts_api.a_pair(*one) for one in pairs],
        )

        assert answered.status_code == 200, answered.text
        body = answered.json()
        assert body["action"] == "LINK"
        assert the_pairs_of(body["answered"]) == [frozenset(pairs[1]), frozenset(pairs[2])]
        assert the_pairs_of(body["refused"]) == [frozenset(pairs[0])]
        assert body["refused"][0]["code"] == "transaction_already_linked"
        # `ACC-R58`: a member who pressed once is told which pair the answer is about.
        assert body["refused"][0]["message"]

    held = await accounts_api.transfer_link_rows(database)
    assert len(held) == 3, f"{len(held)} links: the stale pair's, and the two the press made"
    assert {
        frozenset({str(one["transaction_a_id"]), str(one["transaction_b_id"])}) for one in held
    } == {frozenset({pairs[0][0], elsewhere}), frozenset(pairs[1]), frozenset(pairs[2])}
    # A refusal is a fact about that pair and nothing else: its rows are as they were.
    for row_id in pairs[0]:
        untouched = await accounts_api.transaction_row(database, row_id)
        assert untouched is not None
        assert untouched["deleted_at"] is None


@pytest.mark.anyio
async def test_ACC_S56_several_pairs_are_dismissed_at_once_and_a_viewer_answers_none(
    database: TestDatabase, app: ASGIApp
) -> None:
    """`ACC-S56`, `ACC-R58`, `ACC-R30`: each dismissal its own act, and a Viewer refused.

    Four pairs are offered. Three are dismissed in one press: those three leave the read and the
    fourth is still offered, and each dismissal is its own stored row and its own trail record,
    because each is a fact about one pair. A Viewer presses the same route and is refused, with
    nothing stored (`ACC-R13`).
    """
    async with api.signed_in(app) as (sam, sam_token):
        sam_id = str((await identity.member_row(database, "sam"))["id"])
        checking, card = await a_place_for_a_transfer(database, sam, sam_token)
        pairs = [
            await a_suggested_pair(
                database, first=checking, second=card, amount_minor=-(2000 + offset)
            )
            for offset in range(4)
        ]
        offered = await accounts_api.read_transfer_suggestions(sam)
        assert len(the_offered_pairs(offered)) == 4

        answered = await accounts_api.answer_transfer_suggestions(
            sam,
            token=sam_token,
            action="DISMISS",
            pairs=[accounts_api.a_pair(*one) for one in pairs[:3]],
        )

        assert answered.status_code == 200, answered.text
        assert answered.json()["action"] == "DISMISS"
        assert the_pairs_of(answered.json()["answered"]) == [frozenset(one) for one in pairs[:3]]
        assert the_pairs_of(answered.json()["refused"]) == []

        left = await accounts_api.read_transfer_suggestions(sam)
        assert the_offered_pairs(left) == [frozenset(pairs[3])]

        await identity.add_member(database, login_name="vera", created_at=NOW, role=Role.VIEWER)

        async with api.joined(app, login_name="vera") as (vera, vera_token):
            refused = await accounts_api.answer_transfer_suggestions(
                vera,
                token=vera_token,
                action="DISMISS",
                pairs=[accounts_api.a_pair(*pairs[3])],
            )

        assert refused.status_code == 403, refused.text
        assert refused.json()["error"]["code"] == "forbidden"

    records = await identity.audit_rows(database, "transfer_suggestion_dismissed")
    assert len(records) == 3, f"{len(records)} records of three dismissals"
    assert {str(one["acting_member_id"]) for one in records} == {sam_id}
    # The Viewer's press stored nothing, so the three dismissals are all that is held.
    assert len(await accounts_api.transfer_dismissal_rows(database)) == 3
