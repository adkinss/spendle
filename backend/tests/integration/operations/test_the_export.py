"""`OPS-S21` to `OPS-S24` and `OPS-S32`: the export, over the real database and the real HTTP layer.

Every test here downloads a real ZIP from the real application: the household is set up the way a
member sets one up, the rows are made by the real acts, and the archive is read back out of the
response's bytes. What is asserted is what the four scenarios assert and nothing else:

- **`OPS-S21`** is the twelve files, in one ZIP, for a Member who may read some of the household.
- **`OPS-S22`** is a private account: its id appears in the archive of the member who owns it and
nowhere in anybody else's — in no file, and in no line of the README.
- **`OPS-S23`** is the two exports side by side: an Owner's holds the members, the settings and the
trail, and the member list holds nothing a person could sign in with.
- **`OPS-S24`** is the same export twice: the same rows in the same order, and a README that
describes every column of every file.
- **`OPS-S32`** is the two files slice 16.7 adds (`TAG-S24`): the tags, and which transaction
carries which tag, with every column of both named in the README.

**What is arranged by the real acts and what is not.** The accounts, the transactions, the splits,
the transfer link, the bill, its dates and — in the two tests that read them — the tags are made
through the routes a member uses. The **price
history** is left empty: a price change is recorded when a member ties a payment of a different
amount to a date (`BIL-R34`, `BIL-S20`), which is slice 5.6's own scenario with its own test, and an
export of a household that has had none holds that file with its header and no rows — which is what
this test asserts about it rather than pretending a row exists.
"""

from __future__ import annotations

import asyncio
import csv
import io
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx
import pytest
import sqlalchemy as sa
from starlette.types import ASGIApp

from spendle.categories.adapters import tables as category_tables
from spendle.identity.adapters import tables as identity_tables
from spendle.operations.domain.exporting import (
    README_NAME,
    THE_FILES_AN_OWNER_ADDS,
    THE_FILES_EVERY_MEMBER_GETS,
)
from spendle.shared.domain.viewer import Role
from tests.support import accounts, api, identity, tags
from tests.support.database import TestDatabase
from tests.support.fixed_clock import FixedClock

#: 15 November 2026, 15:02 UTC — the instant the approved `export.html` reads at, which is 10:02
#: where the household is, so the archive's own day is the 15th.
NOW = datetime(2026, 11, 15, 15, 2, tzinfo=UTC)
#: The route slice 9.6 adds: one member's export, as a file a browser saves (`OPS-R27`).
EXPORT_PATH = "/api/export"
#: The two accounts `sam` makes, and the one `alex` makes for himself: a private account belongs to
#: one member (`ACC-R11`), and the export is about who may read what.
SAM_SHARED = "Everyday Checking"
SAM_PRIVATE = "Rainy Day"
ALEX_SHARED = "Alex's Checking"
#: A transaction of `sam`'s and the bill `sam` adds by hand.
A_DESCRIPTION = "Northfield Coffee"
A_BILL = "Northfield Insurance"


@pytest.fixture(autouse=True)
def empty_tables(database: TestDatabase) -> None:
    """Every test starts on an empty schema, because a household is a singleton (`PLAN.md` §4)."""
    asyncio.run(identity.truncate(database))


@pytest.fixture
def clock() -> FixedClock:
    """The instant the export is taken at, which is the archive's own day (`OPS-R27`)."""
    return FixedClock(NOW)


@pytest.fixture
def app(database: TestDatabase, clock: FixedClock) -> ASGIApp:
    """The whole application, as the entrypoint builds it, over this file's database."""
    return api.app_on(database, clock=clock)


@dataclass(frozen=True)
class Arranged:
    """The household these tests export, and the ids a test names in an assertion."""

    shared_account_id: str
    private_account_id: str
    a_transaction_id: str
    another_transaction_id: str
    bill_id: str
    alex_id: str


def the_archive(answer: httpx.Response) -> zipfile.ZipFile:
    """The ZIP the answer is, read from its bytes."""
    return zipfile.ZipFile(io.BytesIO(answer.content))


def the_rows_of(archive: zipfile.ZipFile, file_name: str) -> list[list[str]]:
    """One CSV file's rows, header first, as the `csv` module reads them back."""
    return list(csv.reader(io.StringIO(archive.read(file_name).decode("utf-8"))))


def the_names_in(archive: zipfile.ZipFile) -> list[str]:
    """The files an archive holds, in the order it holds them."""
    return archive.namelist()


def everything_in(archive: zipfile.ZipFile) -> str:
    """Every file's text, so a test can ask whether one value appears anywhere in the export."""
    return "\n".join(archive.read(name).decode("utf-8") for name in archive.namelist())


async def the_first_category_id(database: TestDatabase) -> str:
    """One of the household's categories, which a split needs (`ACC-R31`)."""
    async with database.connect() as connection:
        found = await connection.execute(
            sa.select(category_tables.categories.c.id).order_by(category_tables.categories.c.name)
        )
    return str(found.scalars().first())


def the_headers_of(archive: zipfile.ZipFile, file_name: str) -> list[str]:
    """One CSV file's header row, which is the columns it describes (`OPS-R30`)."""
    return the_rows_of(archive, file_name)[0]


def the_credential_of(held: list[dict[str, object]], column: str) -> str:
    """One stored secret, which a test then looks for in an archive to prove it is not there."""
    found = [str(row[column]) for row in held if row.get(column) is not None]
    assert found, f"the arrangement left no {column} to look for"
    return found[0]


async def the_export_of(client: httpx.AsyncClient) -> httpx.Response:
    """`GET /api/export`: one member's export, as their browser downloads it (`OPS-R27`)."""
    return await client.get(EXPORT_PATH)


async def arrange(app: ASGIApp, database: TestDatabase) -> Arranged:
    """Set the instance up as `sam`, add `alex`, and make the rows the export is about.

    The setup and every row are a member's own acts over the real HTTP layer, in the order a member
    would make them, because a test of what an export holds should hold rows the application wrote.
    """
    async with api.signed_in(app) as (sam, sam_token):
        shared = await accounts.create_account(sam, token=sam_token, name=SAM_SHARED)
        private = await accounts.create_account(
            sam, token=sam_token, name=SAM_PRIVATE, visibility="PRIVATE"
        )
        shared_id = str(shared.json()["account"]["id"])
        private_id = str(private.json()["account"]["id"])
        one = await accounts.create_transaction(
            sam,
            token=sam_token,
            account_id=shared_id,
            posted_date="2026-11-10",
            amount="-12.34",
            description=A_DESCRIPTION,
            payee="Northfield Coffee",
        )
        two = await accounts.create_transaction(
            sam,
            token=sam_token,
            account_id=private_id,
            posted_date="2026-11-11",
            amount="-40.00",
            description="Something of sam's own",
        )
        assert one.status_code == 201, one.text
        assert two.status_code == 201, two.text
        # A transfer between the two: `ACC-R27`'s link, made the way a member makes one, over two
        # accounts `sam` owns so both sides of the pair are his to read.
        linked = await accounts.link_transactions(
            sam,
            token=sam_token,
            transaction_a_id=str(one.json()["transaction"]["id"]),
            transaction_b_id=str(two.json()["transaction"]["id"]),
        )
        assert linked.status_code == 201, linked.text
        # A split of the shared account's row, in the household's own first category.
        category_id = await the_first_category_id(database)
        parts = [
            accounts.a_split(category_id=category_id, amount="-6.00"),
            accounts.a_split(category_id=category_id, amount="-6.34"),
        ]
        split = await accounts.set_splits(
            sam, str(one.json()["transaction"]["id"]), token=sam_token, parts=parts
        )
        assert split.status_code == 201, split.text
        # A bill with a cadence, so its dates are written by `BIL-R16` rather than by this test.
        added = await sam.post(
            "/api/bills",
            json={
                "description": A_BILL,
                "expected_amount": "128.00",
                "cadence": "MONTHLY",
                "next_due_date": "2026-12-05",
                "account_id": shared_id,
                "match_text": A_BILL,
            },
            headers=api.headers(sam_token),
        )
        assert added.status_code == 201, added.text
    alex_id = await identity.add_member(
        database, login_name="alex", created_at=NOW, display_name="Alex", role=Role.MEMBER
    )
    return Arranged(
        shared_account_id=shared_id,
        private_account_id=private_id,
        a_transaction_id=str(one.json()["transaction"]["id"]),
        another_transaction_id=str(two.json()["transaction"]["id"]),
        bill_id=str(added.json()["bill"]["id"]),
        alex_id=alex_id,
    )


@dataclass(frozen=True)
class ArrangedWithTags:
    """The household of `arrange`, with the two tags `TAG-S24` names and the rows that carry one."""

    global_tag_id: str
    tied_tag_id: str
    the_three_carrying: tuple[str, str, str]


async def arrange_with_tags(app: ASGIApp, database: TestDatabase) -> ArrangedWithTags:
    """`TAG-S24`: the household of `arrange`, and the two tags it holds.

    One tag is global and three transactions carry it; the other is tied to a category and no
    transaction carries it. Both are made through the routes a member uses, and the tag is put on
    each row through the act that does that (`TAG-R10`), so the join these tests read was written by
    the application rather than by the test.

    The three transactions are on the shared account, because the export these tests read is
    `alex`'s and a row of `sam`'s private account is not in it (`OPS-R28`).
    """
    arranged = await arrange(app, database)
    async with api.joined(app, login_name="sam") as (sam, sam_token):
        third = await accounts.create_transaction(
            sam,
            token=sam_token,
            account_id=arranged.shared_account_id,
            posted_date="2026-11-12",
            amount="-7.50",
            description="Northfield Bakery",
        )
        assert third.status_code == 201, third.text
        carried = (
            arranged.a_transaction_id,
            str(third.json()["transaction"]["id"]),
            arranged.another_transaction_id,
        )
        global_tag = await tags.create_tag(sam, name="Horse", token=sam_token)
        assert global_tag.status_code == 201, global_tag.text
        global_id = str(global_tag.json()["tag"]["id"])
        tied = await tags.create_tag(
            sam,
            name="Takeout",
            category_id=await the_first_category_id(database),
            token=sam_token,
        )
        assert tied.status_code == 201, tied.text
        for transaction_id in carried:
            added = await tags.add_tag_to_transaction(
                sam, transaction_id, tag_id=global_id, token=sam_token
            )
            assert added.status_code == 201, added.text
    return ArrangedWithTags(
        global_tag_id=global_id,
        tied_tag_id=str(tied.json()["tag"]["id"]),
        the_three_carrying=carried,
    )


@pytest.mark.anyio
async def test_OPS_S21_a_members_export_is_one_zip_of_thirteen_csv_files(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`OPS-R27`: thirteen CSV files and the README, as a file the browser saves.

    The thirteen are the requirement's own list in its own order, and the two facts a download needs
    are on the answer: the media type, and a name a browser writes to disk rather than shows. The
    paid-through links are the sixth file since 2026-12-12
    (`docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, D67), and this
    household holds no wallet: the file is here with its header and no rows, exactly as
    `price-history.csv` is, and the rows are `the next test`'s.
    """
    await arrange(app, database)
    async with api.joined(app, login_name="alex") as (alex, _):
        answer = await the_export_of(alex)
    assert answer.status_code == 200, answer.text
    assert answer.headers["content-type"] == "application/zip"
    assert answer.headers["content-disposition"] == (
        'attachment; filename="spendle-export-2026-11-15.zip"'
    )
    archive = the_archive(answer)
    assert the_names_in(archive) == [*THE_FILES_EVERY_MEMBER_GETS, README_NAME]
    # Every one of the ten is a CSV file with a header row, and the README is not one.
    for file_name in THE_FILES_EVERY_MEMBER_GETS:
        rows = the_rows_of(archive, file_name)
        assert rows, f"{file_name} holds no header row"
        assert rows[0], f"{file_name} holds no columns"
    assert the_headers_of(archive, "transactions.csv")[0] == "id"
    # The rows the household holds: the shared account and its own rows, the split, the bill.
    assert [row[1] for row in the_rows_of(archive, "accounts.csv")[1:]] == [SAM_SHARED]
    assert the_rows_of(archive, "transactions.csv")[1][4] == A_DESCRIPTION
    # The parts come out in the read's own order, by amount (`ACC-R31`): -634 before -600.
    assert [row[3] for row in the_rows_of(archive, "splits.csv")[1:]] == ["-634", "-600"]
    # The one link in the household is between a shared row and a private one, so alex's export
    # holds no link: `OPS-R28` is read strictly, and a pair is only a member's when both of its
    # sides are (`ACC-R27`). Sam's export is where that row appears.
    assert len(the_rows_of(archive, "transfer-links.csv")) == 1
    # The paid-through links are the sixth file, and no wallet is arranged here (`ACC-R72`).
    assert the_headers_of(archive, "paid-through-links.csv") == [
        "id",
        "purchase_transaction_id",
        "funding_transaction_id",
        "created_at",
    ]
    assert len(the_rows_of(archive, "paid-through-links.csv")) == 1
    assert the_rows_of(archive, "bills.csv")[1][1] == A_BILL
    assert len(the_rows_of(archive, "bill-occurrences.csv")) > 1
    # The price history is present and empty, because no price has changed (`BIL-R34`).
    assert len(the_rows_of(archive, "price-history.csv")) == 1


@pytest.mark.anyio
async def test_OPS_R27_the_paid_through_links_a_member_may_read_are_in_the_export(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`OPS-R27`, `OPS-R28`: the sixth file holds a pair only when both of its rows are readable.

    This household is arranged here rather than through `arrange`, because the file needs a wallet
    and `arrange` holds none (`ACC-R72`). Two pairs are linked: one between the wallet and a shared
    account, and one whose funding sits in `sam`'s private account. `sam`'s export holds both;
    `alex`'s holds the first and not the second, which is `OPS-R28` read strictly — a pair is only a
    member's when both of its sides are, as `ACC-R27`'s link already is.
    """
    async with api.signed_in(app) as (sam, sam_token):
        wallet = await accounts.create_account(sam, token=sam_token, name="PayPal", type="WALLET")
        shared = await accounts.create_account(sam, token=sam_token, name=SAM_SHARED)
        private = await accounts.create_account(
            sam, token=sam_token, name=SAM_PRIVATE, visibility="PRIVATE"
        )
        wallet_id = str(wallet.json()["account"]["id"])
        shared_id = str(shared.json()["account"]["id"])
        private_id = str(private.json()["account"]["id"])
        purchase = await accounts.create_transaction(
            sam,
            token=sam_token,
            account_id=wallet_id,
            posted_date="2026-11-04",
            amount="-42.99",
            description="Coffee Co",
        )
        funding = await accounts.create_transaction(
            sam,
            token=sam_token,
            account_id=shared_id,
            posted_date="2026-11-02",
            amount="-42.99",
            description="PAYPAL *INST XFER",
        )
        private_purchase = await accounts.create_transaction(
            sam,
            token=sam_token,
            account_id=wallet_id,
            posted_date="2026-11-06",
            amount="-10.00",
            description="Something else",
        )
        private_funding = await accounts.create_transaction(
            sam,
            token=sam_token,
            account_id=private_id,
            posted_date="2026-11-06",
            amount="-10.00",
            description="PAYPAL *INST XFER 2",
        )
        for first, second in ((purchase, funding), (private_purchase, private_funding)):
            linked = await accounts.link_as_paid_through(
                sam,
                token=sam_token,
                transaction_a_id=str(first.json()["transaction"]["id"]),
                transaction_b_id=str(second.json()["transaction"]["id"]),
            )
            assert linked.status_code == 201, linked.text

        sams = await the_export_of(sam)

    shared_purchase = str(purchase.json()["transaction"]["id"])
    sams_own_purchase = str(private_purchase.json()["transaction"]["id"])
    rows = the_rows_of(the_archive(sams), "paid-through-links.csv")
    assert len(rows) == 3, "the header and sam's two pairs"
    assert {row[1] for row in rows[1:]} == {shared_purchase, sams_own_purchase}

    await identity.add_member(
        database, login_name="alex", created_at=NOW, display_name="Alex", role=Role.MEMBER
    )
    async with api.joined(app, login_name="alex") as (alex, _):
        alexs = await the_export_of(alex)
    held = the_archive(alexs)
    assert {row[1] for row in the_rows_of(held, "paid-through-links.csv")[1:]} == {shared_purchase}
    # The wallet is a shared account, so alex reads the row that paid through it; what he does not
    # read is the funding in `sam`'s private account, and no line of his export names it.
    assert str(private_funding.json()["transaction"]["id"]) not in everything_in(held)


@pytest.mark.anyio
async def test_OPS_S22_no_row_of_an_account_a_member_may_not_read(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`OPS-R28`: `sam`'s private account is in his export, and nowhere in alex's.

    Not merely absent from a table: the account's id appears in no file of alex's archive and in no
    line of its README, because an export that named it would say the account exists.
    """
    arranged = await arrange(app, database)
    async with api.joined(app, login_name="sam") as (sam, _):
        sams = await the_export_of(sam)
    async with api.joined(app, login_name="alex") as (alex, _):
        alexs = await the_export_of(alex)
    assert arranged.private_account_id in everything_in(the_archive(sams))
    assert arranged.private_account_id not in everything_in(the_archive(alexs))
    # And the rows themselves: alex sees the shared account, and one row of it rather than two.
    held = the_archive(alexs)
    assert [row[1] for row in the_rows_of(held, "accounts.csv")[1:]] == [SAM_SHARED]
    assert len(the_rows_of(held, "transactions.csv")) == 2
    # The one link in the household joins a shareholder's row to a private one, so alex's export
    # holds no link at all: the pair is not one both sides of which alex may read (`ACC-R27`).
    assert len(the_rows_of(held, "transfer-links.csv")) == 1
    assert arranged.another_transaction_id not in everything_in(held)


@pytest.mark.anyio
async def test_OPS_S23_an_owners_export_adds_the_members_the_settings_and_the_trail(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`OPS-R29`, `OPS-R30`: the three extra files, and nothing in them to sign in with.

    The hash the database holds for `sam` is looked for in both archives and is in neither, which is
    what `OPS-R29` claims about the member list and `OPS-R30` about every file at once.
    """
    await arrange(app, database)
    async with api.joined(app, login_name="sam") as (sam, _):
        sams = await the_export_of(sam)
    async with api.joined(app, login_name="alex") as (alex, _):
        alexs = await the_export_of(alex)
    owners = the_archive(sams)
    members = the_archive(alexs)
    assert the_names_in(owners) == [
        *THE_FILES_EVERY_MEMBER_GETS,
        README_NAME,
        *THE_FILES_AN_OWNER_ADDS,
    ]
    assert the_names_in(members) == [*THE_FILES_EVERY_MEMBER_GETS, README_NAME]
    # The member list: both members, their logins, their roles and their statuses. The read orders
    # by creation and then by login name, and setup's member and `alex` are made at one instant, so
    # the order here is by login name.
    listed = the_rows_of(owners, "members.csv")
    assert [row[listed[0].index("login_name")] for row in listed[1:]] == ["alex", "sam"]
    assert {row[listed[0].index("role")] for row in listed[1:]} == {"OWNER", "MEMBER"}
    assert {row[listed[0].index("status")] for row in listed[1:]} == {"ACTIVE"}
    # The settings: one row, and it is the household's own.
    settings = the_rows_of(owners, "settings.csv")
    assert len(settings) == 2
    assert settings[1][settings[0].index("name")] == "The Smiths"
    assert settings[1][settings[0].index("time_zone")] == "America/New_York"
    # The trail: the acts the setup wrote, newest first, and no act of this export in it.
    trail = the_rows_of(owners, "audit-trail.csv")
    assert len(trail) > 1
    # Nothing a person could sign in with, in either archive and in any column of either.
    stored_members = await identity.rows(database, identity_tables.members)
    stored_sessions = await identity.session_rows(database)
    hash_of_sam = the_credential_of(stored_members, "password_hash")
    token_hash = the_credential_of(stored_sessions, "token_hash")
    for archive in (owners, members):
        assert hash_of_sam not in everything_in(archive)
        assert token_hash not in everything_in(archive)
    for file_name in (*THE_FILES_EVERY_MEMBER_GETS, *THE_FILES_AN_OWNER_ADDS):
        for column in the_headers_of(owners, file_name):
            assert column not in {"password_hash", "login_key", "token_hash", "csrf_hash"}


@pytest.mark.anyio
async def test_OPS_S24_two_exports_hold_the_same_rows_and_the_readme_describes_every_column(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`OPS-R30`, `OPS-R31`: the same rows in the same order twice, and a README describing them.

    The rows are compared file by file, header and order included, because that is what makes a copy
    taken today comparable with last month's; and every column of every file is looked for in the
    README, which is what `OPS-R30` asks it to describe.
    """
    await arrange(app, database)
    async with api.joined(app, login_name="alex") as (alex, _):
        first = the_archive(await the_export_of(alex))
        second = the_archive(await the_export_of(alex))
    assert the_names_in(first) == the_names_in(second)
    for file_name in THE_FILES_EVERY_MEMBER_GETS:
        assert the_rows_of(first, file_name) == the_rows_of(second, file_name), file_name
    assert first.read(README_NAME) == second.read(README_NAME)
    readme = first.read(README_NAME).decode("utf-8")
    for file_name in [*THE_FILES_EVERY_MEMBER_GETS, README_NAME]:
        assert file_name in readme, f"the README does not name {file_name}"
    for file_name in THE_FILES_EVERY_MEMBER_GETS:
        for column in the_headers_of(first, file_name):
            assert column in readme, f"the README does not describe {file_name}'s {column}"
    # And it says what is never in an export, which a reader of it is entitled to know.
    assert "never in an export" in readme


def the_readmes_part_for(readme: str, file_name: str) -> list[str]:
    """One file's own part of the README: its heading and the lines describing its columns.

    The README is a heading per file and then an indented line per column (`OPS-R30`), so a part
    ends at the next line that is neither indented nor empty. Read this way, "the README names the
    column" is a claim about the file's own part rather than about the whole document, where a name
    as common as `id` appears in every table's description.
    """
    lines = readme.splitlines()
    start = next(number for number, line in enumerate(lines) if line.startswith(f"{file_name} —"))
    part = [lines[start]]
    for line in lines[start + 1 :]:
        if line.strip() and not line.startswith("  "):
            break
        part.append(line)
    return [line.strip() for line in part if line.strip()]


@pytest.mark.anyio
async def test_TAG_S24_a_members_export_holds_the_tags_and_which_transaction_carries_which(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`TAG-R21`, `OPS-R27`, `OPS-R30`: the two files, their columns, and the README's own account.

    Two tags, one of them carried by three transactions. The tags' file holds one row for each tag,
    with an empty category for the global one; the join's file holds one row for each tag a
    transaction carries; and the README describes every column of both, which is what `TAG-R21` asks
    the export's own description to do.
    """
    arranged = await arrange_with_tags(app, database)
    async with api.joined(app, login_name="alex") as (alex, _):
        answer = await the_export_of(alex)
    assert answer.status_code == 200, answer.text
    archive = the_archive(answer)
    assert the_names_in(archive) == [*THE_FILES_EVERY_MEMBER_GETS, README_NAME]
    for file_name in ("tags.csv", "transaction-tags.csv"):
        assert file_name in the_names_in(archive), f"the export holds no {file_name}"
    assert the_headers_of(archive, "tags.csv") == [
        "id",
        "name",
        "color",
        "category_id",
        "created_at",
    ]
    # The set, by name (`TAG-R02`'s own order), with the scope written rather than left out: a
    # global tag's category column is empty, which is `TAG-R04`'s fact itself.
    held = the_rows_of(archive, "tags.csv")[1:]
    assert [row[1] for row in held] == ["Horse", "Takeout"]
    by_name = {row[1]: row for row in held}
    assert by_name["Horse"][0] == arranged.global_tag_id
    assert by_name["Horse"][3] == ""
    assert by_name["Takeout"][0] == arranged.tied_tag_id
    assert by_name["Takeout"][3] != ""
    assert all(row[4] for row in held), "a tag's creation time is empty"
    # The join: one row for each tag a transaction carries, and none for the tag nothing carries.
    assert the_headers_of(archive, "transaction-tags.csv") == [
        "transaction_id",
        "tag_id",
        "added_at",
    ]
    carried = the_rows_of(archive, "transaction-tags.csv")[1:]
    assert len(carried) == 3
    assert [row[0] for row in carried] == sorted(arranged.the_three_carrying)
    assert {row[1] for row in carried} == {arranged.global_tag_id}
    assert all(row[2] for row in carried), "an added_at is empty"
    # The README's own part about each of the two, column by column (`OPS-R30`, `TAG-R21`).
    readme = archive.read(README_NAME).decode("utf-8")
    for file_name in ("tags.csv", "transaction-tags.csv"):
        part = the_readmes_part_for(readme, file_name)
        assert len(part) > 1, f"the README says nothing about {file_name}'s columns"
        for column in the_headers_of(archive, file_name):
            assert any(line.startswith(f"{column} ") for line in part[1:]), column


@pytest.mark.anyio
async def test_OPS_S32_the_same_export_twice_holds_the_same_tags_in_the_same_order(
    app: ASGIApp, database: TestDatabase
) -> None:
    """`OPS-R31`, `TAG-R21`: two exports of one household, file by file.

    The tags and the join are in both, and every file's bytes are the same twice — the order of the
    rows included, because a copy taken today has to be comparable with last month's.
    """
    await arrange_with_tags(app, database)
    async with api.joined(app, login_name="alex") as (alex, _):
        first = the_archive(await the_export_of(alex))
        second = the_archive(await the_export_of(alex))
    assert the_names_in(first) == the_names_in(second)
    for file_name in (*THE_FILES_EVERY_MEMBER_GETS, README_NAME):
        assert first.read(file_name) == second.read(file_name), file_name
    assert len(the_rows_of(first, "tags.csv")) == 3
    assert len(the_rows_of(first, "transaction-tags.csv")) == 4
