"""The accounts rows a test arranges, and the routes it drives (`PLAN.md` section 4, slice 2.3).

Two kinds of helper, and the difference between them is the difference between the tests that use
them. The row writers below put an account, a snapshot, a transaction, a transfer link, a transfer
dismissal or a grant straight into the schema, through `spendle.accounts.adapters.tables` and the
real PostgreSQL of `docker-compose.yml`, because most of these tests are about one act and the
state they start from should not be made by the route under test. The route helpers drive the real
HTTP layer with the paths of `spendle.accounts.api.accounts` and `spendle.accounts.api.transfers`,
so a test names an act rather than a string.

Nothing of the application is doubled here, and every test reads its result back out of the tables
rather than trusting a status code. `tests/support/identity.py` is the same shape for phase 1.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx
import sqlalchemy as sa

from spendle.accounts.adapters import tables
from spendle.accounts.adapters.database import create_database as create_accounts_database
from spendle.accounts.adapters.exporting import SqlTheAccountFiles
from spendle.accounts.application.ports import Repositories
from spendle.accounts.domain.accounts import (
    Account,
    AccountStatus,
    AccountType,
    Actor,
    LinkedSource,
    Visibility,
    new_account,
)
from spendle.accounts.domain.paid_through import PaidThroughEnd
from spendle.accounts.domain.transactions import Origin, Transaction
from spendle.bills.adapters.matching import SqlBillMatching
from spendle.categories.adapters.choosing import SqlRuleCategories
from spendle.identity.adapters import tables as identity_tables
from spendle.identity.adapters.audit import SqlAuditTrail
from spendle.shared.domain.categorisation import CategorySource
from spendle.shared.domain.money import Money
from spendle.shared.domain.viewer import Role
from spendle.sync.adapters.reported import SqlReportedNames
from spendle.tags.adapters.on_transactions import SqlTransactionTags
from tests.support import api
from tests.support.database import TestDatabase

#: The routes `spendle.accounts.api.accounts` answers, named once so a test names an act.
ACCOUNTS_PATH = "/api/accounts"
NET_WORTH_PATH = "/api/net-worth"
#: The route `spendle.accounts.api.transactions` answers a transaction by its own id (`ACC-R20`).
TRANSACTIONS_PATH = "/api/transactions"
#: The routes `spendle.accounts.api.transfers` answers: the link, the pair a member dismisses, and
#: the suggestions a member reads (`ACC-R27`, `ACC-R29`, `ACC-R30`).
TRANSFERS_PATH = "/api/transfers"
TRANSFER_SUGGESTIONS_PATH = "/api/transfers/suggestions"
TRANSFER_DISMISS_PATH = "/api/transfers/suggestions/dismiss"
#: `ACC-R72`, `ACC-R76`, `ACC-R77`: the paid-through pair's own routes, in the transfers' shape.
PAID_THROUGH_PATH = "/api/paid-through"
PAID_THROUGH_SUGGESTIONS_PATH = "/api/paid-through/suggestions"
PAID_THROUGH_DISMISS_PATH = "/api/paid-through/suggestions/dismiss"
PAID_THROUGH_BULK_PATH = "/api/paid-through/bulk"
#: The split sub-resource of one transaction: read, set and given up (`ACC-R31` to `ACC-R34`).

#: An instant these helpers write rows at, unless a test says otherwise.
NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


def account_path(account_id: str) -> str:
    """One account (`ACC-R12`)."""
    return f"{ACCOUNTS_PATH}/{account_id}"


def account_archive_path(account_id: str) -> str:
    """The archiving of one account (`ACC-R06`)."""
    return f"{account_path(account_id)}/archive"


def account_transactions_path(account_id: str) -> str:
    """One account's transactions (`ACC-R12`)."""
    return f"{account_path(account_id)}/transactions"


def account_visibility_path(account_id: str) -> str:
    """The visibility of one account, which only its owning member changes (`ACC-R04`)."""
    return f"{account_path(account_id)}/visibility"


def account_rename_path(account_id: str) -> str:
    """The renaming of one account, which its owner or a household Owner makes (`ACC-R63`)."""
    return f"{account_path(account_id)}/rename"


def account_grants_path(account_id: str) -> str:
    """The grants on one account (`ACC-R10`)."""
    return f"{account_path(account_id)}/grants"


def account_grant_path(account_id: str, member_id: str) -> str:
    """One member's grant on one account (`ACC-R10`)."""
    return f"{account_grants_path(account_id)}/{member_id}"


def transaction_path(transaction_id: str) -> str:
    """One transaction, addressed by its own id (`ACC-R20`)."""
    return f"{TRANSACTIONS_PATH}/{transaction_id}"


def transaction_restore_path(transaction_id: str) -> str:
    """The undo of one transaction's delete (`ACC-R20`)."""
    return f"{transaction_path(transaction_id)}/restore"


def transfer_path(link_id: str) -> str:
    """One transfer link, addressed by its own id (`ACC-R27`, `ACC-R29`)."""
    return f"{TRANSFERS_PATH}/{link_id}"


def paid_through_path(link_id: str) -> str:
    """One paid-through link, addressed by its own id (`ACC-R72`, `ACC-R75`)."""
    return f"{PAID_THROUGH_PATH}/{link_id}"


def transaction_splits_path(transaction_id: str) -> str:
    """The parts of one transaction, which is a resource of its own (`ACC-R31` to `ACC-R34`).

    A split is the parts *of* a transaction rather than a transaction, so it is addressed under
    the row it belongs to and never by an id of its own.
    """
    return f"{transaction_path(transaction_id)}/splits"


#: The routes `spendle.accounts.api.listings` answers: the list, and the month it adds up to
#: (`ACC-R35` to `ACC-R38`).
TRANSACTION_LIST_PATH = TRANSACTIONS_PATH
MONTHS_PATH = "/api/months"


def month_path(month: str) -> str:
    """One month, as the list totals it and the dashboard reads it (`ACC-R38`)."""
    return f"{MONTHS_PATH}/{month}"


#: The routes `spendle.accounts.api.imports` answers: a file previewed, and a file stored
#: (`ACC-R39` to `ACC-R48`).
IMPORTS_PATH = "/api/imports"
IMPORT_PREVIEW_PATH = "/api/imports/preview"
#: The same two acts for a file that carries its own account, currency and transactions: there is
#: nothing to map, so the request is the file and the account it goes into (`ACC-R49` to
#: `ACC-R53`).
OFX_IMPORTS_PATH = "/api/imports/ofx"
OFX_IMPORT_PREVIEW_PATH = "/api/imports/ofx/preview"
#: The samples of both versions of the format, which is what a member's own file looks like. The
#: `.qfx` is Quicken's export: OFX 1.x, whose leaves are open tags, with the Intuit tags a QFX
#: adds. The `.ofx` is the same statement as OFX 2.x, whose every leaf is closed.
OFX_SAMPLES = Path(__file__).parent / "ofx"
THE_QFX_SAMPLE = OFX_SAMPLES / "northfield-nov-2026.qfx"
THE_XML_OFX_SAMPLE = OFX_SAMPLES / "northfield-nov-2026-x.ofx"
#: The header a generated OFX 1.x file starts with, which is what announces it as an OFX file.
OFX_HEADER = (
    "OFXHEADER:100\nDATA:OFXSGML\nVERSION:102\nSECURITY:NONE\nENCODING:USASCII\n"
    "CHARSET:1252\nCOMPRESSION:NONE\nOLDFILEUID:NONE\nNEWFILEUID:NONE"
)


# --- the routes
# -----------------------------------------------------------------------------------


async def create_account(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    name: str,
    type: str = AccountType.CHECKING.value,
    opening_balance: str = "0.00",
    visibility: str | None = None,
    institution_name: str | None = None,
    **extra: object,
) -> httpx.Response:
    """`POST /api/accounts`: a manual account, made the way a member makes one (`ACC-R05`)."""
    body: dict[str, object] = {
        "name": name,
        "type": type,
        "opening_balance": opening_balance,
        **({} if visibility is None else {"visibility": visibility}),
        **({} if institution_name is None else {"institution_name": institution_name}),
        **extra,
    }
    return await client.post(ACCOUNTS_PATH, json=body, headers=api.headers(token))


async def read_accounts(client: httpx.AsyncClient, *, status: str | None = None) -> httpx.Response:
    """`GET /api/accounts`: the account list. Without a status, the active ones (`ACC-R06`)."""
    asked = {} if status is None else {"status": status}
    return await client.get(ACCOUNTS_PATH, params=asked)


async def read_account(client: httpx.AsyncClient, account_id: str) -> httpx.Response:
    """`GET /api/accounts/{id}`: one account the viewer may read (`ACC-R12`)."""
    return await client.get(account_path(account_id))


async def read_account_transactions(client: httpx.AsyncClient, account_id: str) -> httpx.Response:
    """`GET /api/accounts/{id}/transactions`: the rows of one account (`ACC-R12`, `ACC-R20`)."""
    return await client.get(account_transactions_path(account_id))


async def read_net_worth(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/net-worth`: the total over the accounts the viewer may see (`ACC-R17`)."""
    return await client.get(NET_WORTH_PATH)


async def archive_account(
    client: httpx.AsyncClient, account_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/accounts/{id}/archive`: the account is kept and hidden (`ACC-R06`)."""
    return await client.post(account_archive_path(account_id), headers=api.headers(token))


async def delete_account(
    client: httpx.AsyncClient, account_id: str, *, token: str | None
) -> httpx.Response:
    """`DELETE /api/accounts/{id}`: a manual account with no transactions goes (`ACC-R07`)."""
    return await client.delete(account_path(account_id), headers=api.headers(token))


async def grant_access(
    client: httpx.AsyncClient, account_id: str, *, member_id: str, token: str | None
) -> httpx.Response:
    """`POST /api/accounts/{id}/grants`: one member is given access (`ACC-R10`)."""
    body = {"member_id": member_id}
    return await client.post(account_grants_path(account_id), json=body, headers=api.headers(token))


async def revoke_access(
    client: httpx.AsyncClient, account_id: str, member_id: str, *, token: str | None
) -> httpx.Response:
    """`DELETE /api/accounts/{id}/grants/{member_id}`: the access is taken back (`ACC-R10`)."""
    return await client.delete(
        account_grant_path(account_id, member_id), headers=api.headers(token)
    )


async def read_grants(client: httpx.AsyncClient, account_id: str) -> httpx.Response:
    """`GET /api/accounts/{id}/grants`: the members one account is open to (`ACC-R10`)."""
    return await client.get(account_grants_path(account_id))


async def change_visibility(
    client: httpx.AsyncClient, account_id: str, *, visibility: str, token: str | None
) -> httpx.Response:
    """`POST /api/accounts/{id}/visibility`: the owner changes who may see it (`ACC-R04`)."""
    body = {"visibility": visibility}
    return await client.post(
        account_visibility_path(account_id), json=body, headers=api.headers(token)
    )


async def rename_account(
    client: httpx.AsyncClient, account_id: str, *, name: str, token: str | None
) -> httpx.Response:
    """`POST /api/accounts/{id}/rename`: the owner or an Owner changes the name (`ACC-R63`).

    One field, because `ACC-R63` changes the name and no other fact — the shape `change_visibility`
    has for the one fact it changes.
    """
    return await client.post(
        account_rename_path(account_id), json={"name": name}, headers=api.headers(token)
    )


async def read_transaction(client: httpx.AsyncClient, transaction_id: str) -> httpx.Response:
    """`GET /api/transactions/{id}`: one row the viewer may see (`ACC-R12`, `ACC-R20`)."""
    return await client.get(transaction_path(transaction_id))


async def create_transaction(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    account_id: str,
    posted_date: str = "2026-11-20",
    amount: str = "-12.34",
    description: str = "Coffee",
    payee: str | None = None,
    note: str | None = None,
    category_id: str | None = None,
    excluded_from_reports: bool | None = None,
    **extra: object,
) -> httpx.Response:
    """`POST /api/accounts/{id}/transactions`: a manual transaction (`ACC-R19`, `ACC-R20`).

    Every field but the four `ACC-R19` requires is left out unless a test names it, so a test says
    what it is about and nothing else.
    """
    body: dict[str, object] = {
        "posted_date": posted_date,
        "amount": amount,
        "description": description,
        **({} if payee is None else {"payee": payee}),
        **({} if note is None else {"note": note}),
        **({} if category_id is None else {"category_id": category_id}),
        **(
            {}
            if excluded_from_reports is None
            else {"excluded_from_reports": excluded_from_reports}
        ),
        **extra,
    }
    return await client.post(
        account_transactions_path(account_id), json=body, headers=api.headers(token)
    )


async def edit_transaction(
    client: httpx.AsyncClient, transaction_id: str, *, token: str | None, **fields: object
) -> httpx.Response:
    """`PATCH /api/transactions/{id}`: only what a test names is sent (`ACC-R21`, `ACC-R22`).

    A field that is not among `fields` is not sent at all, which is what a patch is: the test says
    what the member changed and the row's other facts are the row's own.
    """
    return await client.patch(
        transaction_path(transaction_id), json=dict(fields), headers=api.headers(token)
    )


async def delete_transaction(
    client: httpx.AsyncClient, transaction_id: str, *, token: str | None
) -> httpx.Response:
    """`DELETE /api/transactions/{id}`: the row is marked deleted (`ACC-R20`)."""
    return await client.delete(transaction_path(transaction_id), headers=api.headers(token))


async def restore_transaction(
    client: httpx.AsyncClient, transaction_id: str, *, token: str | None
) -> httpx.Response:
    """`POST /api/transactions/{id}/restore`: the undo of a delete (`ACC-R20`)."""
    return await client.post(transaction_restore_path(transaction_id), headers=api.headers(token))


async def link_transactions(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    transaction_a_id: str,
    transaction_b_id: str,
) -> httpx.Response:
    """`POST /api/transfers`: two rows of two accounts are linked (`ACC-R27`).

    The pair is sent as the schema holds it — two ids, with no order implied — and the two names
    of the fields are the row's own (`transfer_links.transaction_a_id` and `transaction_b_id`).
    """
    body = {"transaction_a_id": transaction_a_id, "transaction_b_id": transaction_b_id}
    return await client.post(TRANSFERS_PATH, json=body, headers=api.headers(token))


async def remove_transfer_link(
    client: httpx.AsyncClient, link_id: str, *, token: str | None
) -> httpx.Response:
    """`DELETE /api/transfers/{id}`: the link goes and both rows are ordinary again (`ACC-R29`)."""
    return await client.delete(transfer_path(link_id), headers=api.headers(token))


async def read_transfer_suggestions(
    client: httpx.AsyncClient, *, page: int | None = None, per_page: int | None = None
) -> httpx.Response:
    """`GET /api/transfers/suggestions?page=&per_page=`: one page of the pairs `ACC-R30` finds.

    `ACC-R57` makes the read a page, so both words belong to the request: a size from 10, 20, 50,
    100 or 500 (the twenty since `ACC-S58`), and which page to answer with. A caller that names
    neither sends neither, which is the read a screen's first load makes — the shape
    `read_transaction_list` has for the filters it leaves out.
    """
    asked = {
        **({} if page is None else {"page": page}),
        **({} if per_page is None else {"per_page": per_page}),
    }
    return await client.get(TRANSFER_SUGGESTIONS_PATH, params=asked)


#: The route that answers several suggested pairs in one press (`ACC-R58`).
TRANSFER_BULK_PATH = "/api/transfers/bulk"


def a_pair(transaction_a_id: str, transaction_b_id: str) -> dict[str, str]:
    """One pair as a request carries one, in the schema's own two names (`ACC-R27`, `ACC-R58`)."""
    return {"transaction_a_id": transaction_a_id, "transaction_b_id": transaction_b_id}


async def answer_transfer_suggestions(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    action: str,
    pairs: list[dict[str, str]],
) -> httpx.Response:
    """`POST /api/transfers/bulk`: several chosen pairs answered in one press (`ACC-R58`).

    The action is `LINK` or `DISMISS` and the pairs are the ones a member ticked, so the request
    says what to do and to which pairs rather than leaving the route to guess.
    """
    body = {"action": action, "pairs": pairs}
    return await client.post(TRANSFER_BULK_PATH, json=body, headers=api.headers(token))


async def dismiss_transfer_suggestion(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    transaction_a_id: str,
    transaction_b_id: str,
) -> httpx.Response:
    """`POST /api/transfers/suggestions/dismiss`: a member rejects a suggested pair (`ACC-R30`)."""
    body = {"transaction_a_id": transaction_a_id, "transaction_b_id": transaction_b_id}
    return await client.post(TRANSFER_DISMISS_PATH, json=body, headers=api.headers(token))


async def link_as_paid_through(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    transaction_a_id: str,
    transaction_b_id: str,
) -> httpx.Response:
    """`POST /api/paid-through`: two rows become one purchase and its funding (`ACC-R72`).

    The pair is sent as the transfers' pair is — two ids, with no order implied and no roles named.
    Which of the two rows is the purchase is a fact about the two *accounts* (`ACC-R72`), so a
    request that named the roles would be a request deciding a rule.
    """
    body = {"transaction_a_id": transaction_a_id, "transaction_b_id": transaction_b_id}
    return await client.post(PAID_THROUGH_PATH, json=body, headers=api.headers(token))


async def remove_paid_through_link(
    client: httpx.AsyncClient, link_id: str, *, token: str | None
) -> httpx.Response:
    """`DELETE /api/paid-through/{id}`: the pair goes and the funding counts again (`ACC-R75`)."""
    return await client.delete(paid_through_path(link_id), headers=api.headers(token))


async def read_paid_through_link(client: httpx.AsyncClient, link_id: str) -> httpx.Response:
    """`GET /api/paid-through/{id}`: one link with both of its ends (`ACC-R79`).

    The route a row's *Open pair* reads (`ACC-R75`): the link, the instant it was made, and the two
    rows, each with the facts a transaction's own read gives one.
    """
    return await client.get(paid_through_path(link_id))


async def read_paid_through_suggestions(
    client: httpx.AsyncClient, *, page: int | None = None, per_page: int | None = None
) -> httpx.Response:
    """`GET /api/paid-through/suggestions?page=&per_page=`: one page of the pairs (`ACC-R77`)."""
    asked = {
        **({} if page is None else {"page": page}),
        **({} if per_page is None else {"per_page": per_page}),
    }
    return await client.get(PAID_THROUGH_SUGGESTIONS_PATH, params=asked)


async def answer_paid_through_suggestions(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    action: str,
    pairs: list[dict[str, str]],
) -> httpx.Response:
    """`POST /api/paid-through/bulk`: several chosen pairs answered in one press (`ACC-R77`)."""
    body = {"action": action, "pairs": pairs}
    return await client.post(PAID_THROUGH_BULK_PATH, json=body, headers=api.headers(token))


async def dismiss_paid_through_suggestion(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    transaction_a_id: str,
    transaction_b_id: str,
) -> httpx.Response:
    """`POST /api/paid-through/suggestions/dismiss`: a member rejects a pair (`ACC-R76`)."""
    body = {"transaction_a_id": transaction_a_id, "transaction_b_id": transaction_b_id}
    return await client.post(PAID_THROUGH_DISMISS_PATH, json=body, headers=api.headers(token))


def a_split(*, category_id: str, amount: str) -> dict[str, object]:
    """One part as the request carries one: a category id and an amount as text (`ACC-R31`)."""
    return {"category_id": category_id, "amount": amount}


async def read_splits(client: httpx.AsyncClient, transaction_id: str) -> httpx.Response:
    """`GET /api/transactions/{id}/splits`: the parts of a row the viewer may read (`ACC-R31`)."""
    return await client.get(transaction_splits_path(transaction_id))


async def set_splits(
    client: httpx.AsyncClient,
    transaction_id: str,
    *,
    token: str | None,
    parts: list[dict[str, object]],
) -> httpx.Response:
    """`PUT /api/transactions/{id}/splits`: the parts replace whatever the row held (`ACC-R31`)."""
    return await client.put(
        transaction_splits_path(transaction_id), json={"parts": parts}, headers=api.headers(token)
    )


async def remove_splits(
    client: httpx.AsyncClient, transaction_id: str, *, token: str | None
) -> httpx.Response:
    """`DELETE /api/transactions/{id}/splits`: the row is whole again (`ACC-R33`)."""
    return await client.delete(transaction_splits_path(transaction_id), headers=api.headers(token))


async def read_transaction_list(client: httpx.AsyncClient, **asked: str | int) -> httpx.Response:
    """`GET /api/transactions`: the list, with only the filters a test names (`ACC-R36`).

    A filter that is not among `asked` is not sent at all, so a test says what it is about and the
    list's other filters stay unasked — the shape `edit_transaction` has for a patch.
    """
    return await client.get(TRANSACTION_LIST_PATH, params=dict(asked))


async def read_month(client: httpx.AsyncClient, month: str) -> httpx.Response:
    """`GET /api/months/{month}`: the month the dashboard reads (`ACC-R38`)."""
    return await client.get(month_path(month))


#: The route `spendle.accounts.api.listings` answers the list as a file: the same rows, in the
#: same filters, written as CSV (`ACC-R54`).
EXPORT_PATH = "/api/transactions.csv"


async def export_csv(client: httpx.AsyncClient, **asked: str | int) -> httpx.Response:
    """`GET /api/transactions.csv`: the list's rows as a file, with the filters a test names.

    The same query words the list takes, sent the same way (`ACC-R54`): a filter a test does not
    name is not sent, and the page is not among them, because a file holds every match rather than
    one page of them.
    """
    return await client.get(EXPORT_PATH, params=dict(asked))


def a_csv(*rows: str, header: str = "Date,Description,Amount") -> bytes:
    """A file as a bank writes one: a header row, then the rows a test names (`ACC-R39`)."""
    return ("\n".join([header, *rows]) + "\n").encode("utf-8")


def the_qfx_sample() -> bytes:
    """The SGML sample of `ACC-R49`: a Quicken `.qfx`, CRLF lines and Intuit tags and all."""
    return THE_QFX_SAMPLE.read_bytes()


def the_xml_ofx_sample() -> bytes:
    """The XML sample of `ACC-R49`: the same statement as OFX 2.x, whose every leaf is closed."""
    return THE_XML_OFX_SAMPLE.read_bytes()


def an_ofx_transaction(
    *,
    fit_id: str | None = "202611020001",
    posted_date: str = "20261102120000[-5:EST]",
    amount: str = "-89.00",
    name: str | None = "SQ *HARBOUR CYCLE",
    memo: str | None = "Card purchase 11/02",
) -> str:
    """One `<STMTTRN>` as a file writes it, with a tag a test leaves out not written at all.

    A tag left out is what `ACC-R49` reads a file for: a transaction with no `FITID` is one no
    source gave an id, and one with neither a `NAME` nor a `MEMO` is one with no description.
    """
    tags = ["<TRNTYPE>DEBIT", f"<DTPOSTED>{posted_date}", f"<TRNAMT>{amount}"]
    if fit_id is not None:
        tags.append(f"<FITID>{fit_id}")
    if name is not None:
        tags.append(f"<NAME>{name}")
    if memo is not None:
        tags.append(f"<MEMO>{memo}")
    return "\n".join(["<STMTTRN>", *tags, "</STMTTRN>"])


def an_ofx_file(
    *transactions: str,
    account_id: str = "1234567890",
    currency: str = "USD",
    header: str = OFX_HEADER,
) -> bytes:
    """An OFX 1.x file: its header, one account block, and the transactions a test names."""
    return (
        "\n".join(
            [
                header,
                "",
                "<OFX>",
                "<BANKMSGSRSV1>",
                "<STMTTRNRS>",
                "<STMTRS>",
                f"<CURDEF>{currency}",
                "<BANKACCTFROM>",
                f"<ACCTID>{account_id}",
                "</BANKACCTFROM>",
                "<BANKTRANLIST>",
                *transactions,
                "</BANKTRANLIST>",
                "</STMTRS>",
                "</STMTTRNRS>",
                "</BANKMSGSRSV1>",
                "</OFX>",
            ]
        )
        + "\n"
    ).encode("utf-8")


async def preview_import(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    account_id: str,
    content: bytes,
    file_name: str = "northfield-nov-2026.csv",
    date_column: str = "Date",
    description_column: str = "Description",
    amount_column: str | None = "Amount",
    debit_column: str | None = None,
    credit_column: str | None = None,
    payee_column: str | None = None,
    category_column: str | None = None,
    memo_column: str | None = None,
    date_format: str = "YYYY-MM-DD",
    date_order: str | None = None,
) -> httpx.Response:
    """`POST /api/imports/preview`: the file's first rows as they would be stored (`ACC-R41`).

    Every column but the three `ACC-R39` requires is left out unless a test names it, so a test
    says what it is about and the mapping's other fields stay unasked — the shape
    `create_transaction` has. The file itself is a part of a multipart body, which is how a
    browser sends one.
    """
    return await client.post(
        IMPORT_PREVIEW_PATH,
        files={"file": (file_name, content, "text/csv")},
        data=import_mapping(
            account_id=account_id,
            date_column=date_column,
            description_column=description_column,
            amount_column=amount_column,
            debit_column=debit_column,
            credit_column=credit_column,
            payee_column=payee_column,
            category_column=category_column,
            memo_column=memo_column,
            date_format=date_format,
            date_order=date_order,
        ),
        headers=api.headers(token),
    )


async def import_csv(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    account_id: str,
    content: bytes,
    file_name: str = "northfield-nov-2026.csv",
    date_column: str = "Date",
    description_column: str = "Description",
    amount_column: str | None = "Amount",
    debit_column: str | None = None,
    credit_column: str | None = None,
    payee_column: str | None = None,
    category_column: str | None = None,
    memo_column: str | None = None,
    date_format: str = "YYYY-MM-DD",
    date_order: str | None = None,
) -> httpx.Response:
    """`POST /api/imports`: the file is stored, and the answer is what became of it (`ACC-R47`)."""
    return await client.post(
        IMPORTS_PATH,
        files={"file": (file_name, content, "text/csv")},
        data=import_mapping(
            account_id=account_id,
            date_column=date_column,
            description_column=description_column,
            amount_column=amount_column,
            debit_column=debit_column,
            credit_column=credit_column,
            payee_column=payee_column,
            category_column=category_column,
            memo_column=memo_column,
            date_format=date_format,
            date_order=date_order,
        ),
        headers=api.headers(token),
    )


async def preview_ofx(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    account_id: str,
    content: bytes,
    file_name: str = "northfield-nov-2026.qfx",
) -> httpx.Response:
    """`POST /api/imports/ofx/preview`: the file's own statement, before anything is stored.

    There is nothing to map, so the request is the file and the account it would go into: the
    account, the currency and the transactions are the file's own (`ACC-R49`).
    """
    return await client.post(
        OFX_IMPORT_PREVIEW_PATH,
        files={"file": (file_name, content, "application/x-ofx")},
        data={"account_id": account_id},
        headers=api.headers(token),
    )


async def import_ofx(
    client: httpx.AsyncClient,
    *,
    token: str | None,
    account_id: str,
    content: bytes,
    file_name: str = "northfield-nov-2026.qfx",
) -> httpx.Response:
    """`POST /api/imports/ofx`: the statement is stored, or none of it is (`ACC-R53`)."""
    return await client.post(
        OFX_IMPORTS_PATH,
        files={"file": (file_name, content, "application/x-ofx")},
        data={"account_id": account_id},
        headers=api.headers(token),
    )


def import_mapping(
    *,
    account_id: str,
    date_column: str = "Date",
    description_column: str = "Description",
    amount_column: str | None = "Amount",
    debit_column: str | None = None,
    credit_column: str | None = None,
    payee_column: str | None = None,
    category_column: str | None = None,
    memo_column: str | None = None,
    date_format: str = "YYYY-MM-DD",
    date_order: str | None = None,
) -> dict[str, str]:
    """`ACC-R39`, `ACC-R40`: the form's fields, with the columns a test left out not sent at all."""
    return {
        "account_id": account_id,
        "date_column": date_column,
        "description_column": description_column,
        "date_format": date_format,
        **({} if amount_column is None else {"amount_column": amount_column}),
        **({} if debit_column is None else {"debit_column": debit_column}),
        **({} if credit_column is None else {"credit_column": credit_column}),
        **({} if payee_column is None else {"payee_column": payee_column}),
        **({} if category_column is None else {"category_column": category_column}),
        **({} if memo_column is None else {"memo_column": memo_column}),
        **({} if date_order is None else {"date_order": date_order}),
    }


# --- the rows
# ------------------------------------------------------------------------------------


def new_id() -> str:
    """An id, shaped like the one the application mints: a version 4 UUID (`SPD-R05`)."""
    return str(uuid.uuid4())


@asynccontextmanager
async def database_on(database: TestDatabase) -> AsyncIterator[Repositories]:
    """The accounts area's own database, built as the entrypoint builds it (`PLAN.md` section 3).

    A test reaches for this when what it is proving is a fact about a *query* rather than about a
    route: `ACC-R12` scopes every account read to the viewer's household, and that scoping is the
    repository's own. The trail handed in is the identity area's writer and the matcher is the
    bills area's, exactly as the composition root hands them (slice 2.3's and slice 5.4's notes),
    so both ports are satisfied the way the application satisfies them.
    """
    made = create_accounts_database(
        database.url,
        trail=SqlAuditTrail,
        rules=SqlRuleCategories,
        matching=SqlBillMatching,
        reported_names=SqlReportedNames,
        exporting=SqlTheAccountFiles,
        transaction_tags=SqlTransactionTags,
    )
    try:
        async with made.repositories() as repositories:
            yield repositories
    finally:
        await made.dispose()


async def rows(database: TestDatabase, table: sa.Table) -> list[dict[str, Any]]:
    """Every row of `table` as the database holds it."""
    async with database.connect() as connection:
        result = await connection.execute(sa.select(table))
        return [dict(row) for row in result.mappings()]


async def account_row(database: TestDatabase, account_id: str) -> dict[str, Any] | None:
    """One account as the database holds it, or nothing when it is not there (`ACC-R07`)."""
    held = [row for row in await rows(database, tables.accounts) if str(row["id"]) == account_id]
    assert len(held) <= 1, f"{len(held)} accounts share the id {account_id}"
    return held[0] if held else None


async def transaction_rows(
    database: TestDatabase, *, account_id: str | None = None
) -> list[dict[str, Any]]:
    """The stored transactions, oldest first, or only one account's (`ACC-R18`)."""
    held = [
        row
        for row in await rows(database, tables.transactions)
        if account_id is None or str(row["account_id"]) == account_id
    ]
    return sorted(held, key=lambda row: (row["posted_date"], str(row["id"])))


async def transaction_row(database: TestDatabase, transaction_id: str) -> dict[str, Any] | None:
    """One transaction as the database holds it, or nothing when it is not there (`ACC-R20`)."""
    held = [
        row for row in await rows(database, tables.transactions) if str(row["id"]) == transaction_id
    ]
    assert len(held) <= 1, f"{len(held)} transactions share the id {transaction_id}"
    return held[0] if held else None


async def grant_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored grant, oldest first (`ACC-R10`)."""
    held = await rows(database, tables.account_grants)
    return sorted(held, key=lambda row: (row["created_at"], str(row["account_id"])))


async def transfer_link_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored transfer link, oldest first (`ACC-R27`)."""
    held = await rows(database, tables.transfer_links)
    return sorted(held, key=lambda row: (row["created_at"], str(row["id"])))


async def transfer_dismissal_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored transfer dismissal, oldest first (`ACC-R30`)."""
    held = await rows(database, tables.transfer_dismissals)
    return sorted(held, key=lambda row: (row["dismissed_at"], str(row["id"])))


async def paid_through_link_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored paid-through link, oldest first (`ACC-R72`)."""
    held = await rows(database, tables.paid_through_links)
    return sorted(held, key=lambda row: (row["created_at"], str(row["id"])))


async def paid_through_dismissal_rows(database: TestDatabase) -> list[dict[str, Any]]:
    """Every stored paid-through dismissal, oldest first (`ACC-R76`)."""
    held = await rows(database, tables.paid_through_dismissals)
    return sorted(held, key=lambda row: (row["dismissed_at"], str(row["id"])))


async def split_rows(
    database: TestDatabase, *, transaction_id: str | None = None
) -> list[dict[str, Any]]:
    """The stored parts of a split, or of every split (`ACC-R31`).

    A part's order is the read's own: the schema gives a part no creation time and no position, so
    a test that asks for them gets them by amount and then by id, which is the order the
    repository reads them in.
    """
    held = await rows(database, tables.transaction_splits)
    if transaction_id is not None:
        held = [row for row in held if str(row["transaction_id"]) == transaction_id]
    return sorted(held, key=lambda row: (row["amount_minor"], str(row["id"])))


async def add_split(
    database: TestDatabase,
    *,
    transaction_id: str,
    category_id: str,
    amount_minor: int,
) -> str:
    """One part of a split, written straight to the schema (`ACC-R31`).

    Both halves of a split are written here rather than built by a rule, so a test can arrange the
    rows a member's own request would have made without going through the request that makes them.
    """
    split_id = new_id()
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.transaction_splits).values(
                id=split_id,
                transaction_id=transaction_id,
                category_id=category_id,
                amount_minor=amount_minor,
            )
        )
    return split_id


async def add_split_transaction(
    database: TestDatabase,
    *,
    household_id: str,
    account_id: str,
    amount_minor: int,
    parts: list[tuple[str, int]],
) -> str:
    """A transaction and the parts it is split into, written in one commit (`ACC-R31`, `ACC-R32`).

    One commit is what the split rules are about: the count and the sum are checked together, at
    the commit, so a helper that wrote the parts one at a time would be refused on the first of
    them and would never reach the state a test is arranging.
    """
    transaction_id = new_id()
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.transactions).values(
                id=transaction_id,
                household_id=household_id,
                account_id=account_id,
                posted_date=date(2026, 11, 20),
                amount_minor=amount_minor,
                description="A split of its own",
                payee=None,
                note=None,
                category_id=None,
                origin=Origin.MANUAL.value,
                source_id=None,
                fingerprint=None,
                excluded_from_reports=False,
                created_at=NOW,
                deleted_at=None,
            )
        )
        for category_id, part in parts:
            await connection.execute(
                sa.insert(tables.transaction_splits).values(
                    id=new_id(),
                    transaction_id=transaction_id,
                    category_id=category_id,
                    amount_minor=part,
                )
            )
    return transaction_id


async def transfer_link_count(database: TestDatabase, account_id: str) -> int:
    """How many transfer links this account holds, by either end (`ACC-R08`).

    A link holds two transaction ids and the account is a property of the transaction, so which
    links an account holds is a question about the transactions behind them.
    """
    mine = {str(row["id"]) for row in await transaction_rows(database, account_id=account_id)}
    held = await rows(database, tables.transfer_links)
    return sum(
        1 for row in held if {str(row["transaction_a_id"]), str(row["transaction_b_id"])} & mine
    )


async def paid_through_link_count(database: TestDatabase, account_id: str) -> int:
    """How many paid-through links this account holds, by either end (`ACC-R08`, `ACC-R72`).

    The same question the transfer's count answers, said of the other kind of link: a link holds two
    transaction ids and the account is a property of the transaction.
    """
    mine = {str(row["id"]) for row in await transaction_rows(database, account_id=account_id)}
    held = await rows(database, tables.paid_through_links)
    return sum(
        1
        for row in held
        if {str(row["purchase_transaction_id"]), str(row["funding_transaction_id"])} & mine
    )


async def attempt_a_second_household(
    database: TestDatabase, *, name: str = "The Joneses", created_at: datetime = NOW
) -> str:
    """Try to store a second household, which the schema refuses (`D1`, `IDN-R01`).

    `uq_households_one_household` is the migration's unique index, so a second row cannot exist: a
    test that calls this is asserting that refusal, and with it the reason `ACC-S12` is read as it
    is — there is no other household for a member to belong to, so another household's *account*
    is not a state this database can hold either.
    """
    household_id = new_id()
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(identity_tables.households).values(
                id=household_id,
                name=name,
                currency="USD",
                time_zone="America/New_York",
                created_at=created_at,
            )
        )
    return household_id


async def add_account(
    database: TestDatabase,
    *,
    household_id: str,
    owner_member_id: str,
    name: str = "A Hand-Made Account",
    type: AccountType | str = AccountType.CHECKING,
    visibility: Visibility | str = Visibility.SHARED,
    status: AccountStatus | str = AccountStatus.ACTIVE,
    opening_balance_minor: int = 0,
    institution_name: str | None = None,
    connection_id: str | None = None,
    source_account_id: str | None = None,
    created_at: datetime = NOW,
) -> str:
    """An account written straight to the schema, for the state a test needs to start from.

    The two linked columns move together, as `accounts.a_linked_account_carries_both` requires: a
    caller that passes neither gets a manual account, and one that passes both gets a linked one.
    """
    account_id = new_id()
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.accounts).values(
                id=account_id,
                household_id=household_id,
                name=name,
                type=AccountType(type).value,
                institution_name=institution_name,
                owner_member_id=owner_member_id,
                visibility=Visibility(visibility).value,
                status=AccountStatus(status).value,
                opening_balance_minor=opening_balance_minor,
                created_at=created_at,
                connection_id=connection_id,
                source_account_id=(source_account_id if connection_id is not None else None),
            )
        )
    return account_id


async def add_snapshot(
    database: TestDatabase,
    *,
    account_id: str,
    balance_minor: int,
    balance_date: date,
    taken_at: datetime = NOW,
    synced_at: datetime = NOW,
) -> str:
    """One dated balance of a linked account, as a sync reports it (`ACC-R14`, `ACC-R16`)."""
    snapshot_id = new_id()
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.balance_snapshots).values(
                id=snapshot_id,
                account_id=account_id,
                balance_minor=balance_minor,
                balance_date=balance_date,
                taken_at=taken_at,
                synced_at=synced_at,
            )
        )
    return snapshot_id


async def add_transaction(
    database: TestDatabase,
    *,
    account_id: str,
    amount_minor: int,
    description: str = "A hand-written row",
    posted_date: date = date(2026, 11, 20),
    origin: Origin | str = Origin.MANUAL,
    payee: str | None = None,
    note: str | None = None,
    category_id: str | None = None,
    category_source: CategorySource | str | None = CategorySource.MEMBER,
    source_id: str | None = None,
    fingerprint: str | None = None,
    excluded_from_reports: bool = False,
    deleted_at: datetime | None = None,
    household_id: str | None = None,
    created_at: datetime = NOW,
) -> str:
    """A transaction written straight to the schema (`ACC-R18`, `ACC-R20`, `CAT-R36`).

    The household is read from the account unless a caller names one, because an account knows the
    household it belongs to and a row that disagreed with its own account would be a state the
    application never writes. The identity columns are a caller's to set, so a test can arrange a
    row a connection fed without going through the route that makes one.

    `category_source` is `CAT-R36`'s fact, and it defaults to a member's own act: a row a test
    labels with a category is the state a member's request leaves (`ACC-R22`), and a test that is
    about what a rule may change says `RULE` for the rows a rule gave a category to. A row with no
    category carries no source, whatever the caller said, because the schema refuses one (`0012`).
    """
    transaction_id = new_id()
    if household_id is None:
        held = await account_row(database, account_id)
        assert held is not None, f"there is no account {account_id} for this row to belong to"
        household_id = str(held["household_id"])
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.transactions).values(
                id=transaction_id,
                household_id=household_id,
                account_id=account_id,
                posted_date=posted_date,
                amount_minor=amount_minor,
                description=description,
                payee=payee,
                note=note,
                category_id=category_id,
                category_source=(
                    None
                    if category_id is None or category_source is None
                    else CategorySource(category_source).value
                ),
                origin=Origin(origin).value,
                source_id=source_id,
                fingerprint=fingerprint,
                excluded_from_reports=excluded_from_reports,
                created_at=created_at,
                deleted_at=deleted_at,
            )
        )
    return transaction_id


async def count_of_transactions(database: TestDatabase) -> int:
    """`DSH-R07`: how many rows the transactions table holds, counted by the database.

    Counted rather than taken from what a seed returned, because what a performance test asks
    of its own arrangement is whether the rows are there: a seed that wrote nothing would make
    a budget measured over it a budget over an empty household.
    """
    async with database.connect() as connection:
        counted = sa.select(sa.func.count()).select_from(tables.transactions)
        found = await connection.execute(counted)
        return int(found.scalar_one())


async def link_transfer(
    database: TestDatabase,
    *,
    transaction_a_id: str,
    transaction_b_id: str,
    created_at: datetime = NOW,
) -> str:
    """Link two transactions as one transfer (`ACC-R27`)."""
    link_id = new_id()
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.transfer_links).values(
                id=link_id,
                transaction_a_id=transaction_a_id,
                transaction_b_id=transaction_b_id,
                created_at=created_at,
            )
        )
    return link_id


async def link_paid_through(
    database: TestDatabase,
    *,
    purchase_transaction_id: str,
    funding_transaction_id: str,
    created_at: datetime = NOW,
) -> str:
    """Link a purchase to its funding as one paid-through pair (`ACC-R72`)."""
    link_id = new_id()
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.paid_through_links).values(
                id=link_id,
                purchase_transaction_id=purchase_transaction_id,
                funding_transaction_id=funding_transaction_id,
                created_at=created_at,
            )
        )
    return link_id


async def add_grant(
    database: TestDatabase, *, account_id: str, member_id: str, created_at: datetime = NOW
) -> None:
    """One member's access to one private account (`ACC-R10`)."""
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.account_grants).values(
                account_id=account_id,
                member_id=member_id,
                created_at=created_at,
            )
        )


async def add_transfer_dismissal(
    database: TestDatabase,
    *,
    transaction_a_id: str,
    transaction_b_id: str,
    dismissed_by_member_id: str,
    dismissed_at: datetime = NOW,
) -> str:
    """A dismissal of a suggested pair, written straight to the schema (`ACC-R30`)."""
    dismissal_id = new_id()
    async with database.connect() as connection, connection.begin():
        await connection.execute(
            sa.insert(tables.transfer_dismissals).values(
                id=dismissal_id,
                transaction_a_id=transaction_a_id,
                transaction_b_id=transaction_b_id,
                dismissed_by_member_id=dismissed_by_member_id,
                dismissed_at=dismissed_at,
            )
        )
    return dismissal_id


# --- the records
# ---------------------------------------------------------------------------------
#
# The rules of slices 2.3 read records and the counts a repository hands them, so a unit test
# needs an account without a database. These builders make one the way a member's create makes one
# (`ACC-R01` to `ACC-R05`), and nothing here reaches for a connection.

#: The household an account made by hand belongs to, and the member who owns it.
HOUSEHOLD_ID = "household-1"
OWNER_MEMBER_ID = "member-sam"
#: The instant these records are made at.
CREATED_AT = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
ZERO = Money.from_minor(0)


def actor(
    member_id: str = OWNER_MEMBER_ID, *, role: Role = Role.OWNER, is_active: bool = True
) -> Actor:
    """The acting member as this area needs them: an id, a role and whether they are active."""
    return Actor(member_id=member_id, role=role, is_active=is_active)


def account(
    *,
    id: str = "account-1",
    household_id: str = HOUSEHOLD_ID,
    name: str = "Everyday Checking",
    type: AccountType | str = AccountType.CHECKING,
    owner_member_id: str = OWNER_MEMBER_ID,
    visibility: Visibility = Visibility.SHARED,
    opening_balance: Money = ZERO,
    institution_name: str | None = None,
    linked_to: LinkedSource | None = None,
) -> Account:
    """An account as a rule reads one: made as `ACC-S01` makes one, then as a test needs it."""
    return new_account(
        id=id,
        household_id=household_id,
        name=name,
        type=type,
        owner_member_id=owner_member_id,
        actor=actor(owner_member_id),
        opening_balance=opening_balance,
        now=CREATED_AT,
        visibility=visibility,
        institution_name=institution_name,
        linked_to=linked_to,
    )


def archived(held: Account) -> Account:
    """The same account with the status `ACC-R06` gives it, and nothing else changed."""
    return replace(held, status=AccountStatus.ARCHIVED)


#: The amount a row these helpers build carries unless a test says otherwise (`ACC-R18`).
A_ROW = Money.from_minor(-1234)


def transaction(
    *,
    id: str = "transaction-1",
    account_id: str = "account-1",
    household_id: str = HOUSEHOLD_ID,
    posted_date: date = date(2026, 11, 20),
    amount: Money = A_ROW,
    description: str = "A hand-written row",
    origin: Origin = Origin.MANUAL,
    created_at: datetime = CREATED_AT,
    payee: str | None = None,
    note: str | None = None,
    category_id: str | None = None,
    source_id: str | None = None,
    fingerprint: str | None = None,
    excluded_from_reports: bool = False,
    deleted_at: datetime | None = None,
    transfer_link_id: str | None = None,
    paid_through: PaidThroughEnd | None = None,
) -> Transaction:
    """A transaction as a rule reads one, built as a test needs it rather than through a rule.

    `transfer_link_id` is the link the row is an end of, as a read hands a row over (`ACC-R27`): a
    rule about figures reads it (`ACC-R28`) and so does the refusal of a delete on a linked row.
    `paid_through` is the same fact for the other kind of link (`ACC-R72`), which says as well which
    of the two ends the row is.
    """
    return Transaction(
        id=id,
        household_id=household_id,
        account_id=account_id,
        posted_date=posted_date,
        amount=amount,
        description=description,
        origin=origin,
        created_at=created_at,
        payee=payee,
        note=note,
        category_id=category_id,
        source_id=source_id,
        fingerprint=fingerprint,
        excluded_from_reports=excluded_from_reports,
        deleted_at=deleted_at,
        transfer_link_id=transfer_link_id,
        paid_through=paid_through,
    )
