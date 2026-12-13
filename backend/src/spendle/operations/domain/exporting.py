"""The export's own rules: `OPS-R27` to `OPS-R31`, as rules about files.

Five things are decided here and nothing is read — not a database, not a file, not the clock:

- **What an export holds** (`THE_FILES_EVERY_MEMBER_GETS`, `THE_FILES_AN_OWNER_ADDS`): the
  thirteen files `OPS-R27` names, in the order it names them, and the three `OPS-R29` adds for an
  Owner.
- **That all of them are there** (`the_files_in_the_order_of_the_requirement`): the four areas each
answer the files they own, and this is where their answers are checked against the requirement's
list — a gap or an extra file is a refusal rather than a ZIP nobody counted.
- **What the README says** (`the_readme`): every file, what it holds, and every column with the
sentence that describes it (`OPS-R30`), written from the columns themselves so a file and its
description cannot disagree.
- **What the archive is called** (`the_archive_name`): the household's own day, so two exports of
  one day are two names that say the same day (`SPD-R06`).
- **What is never in one** (`the_refusal_for_a_file_that_holds_a_credential`): a column a person
could sign in with — a password hash, a token hash, a session's key — refuses the export before
anything is written, whoever wrote the file.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

from spendle.operations.domain.errors import (
    TheExportIsIncomplete,
    TheExportWouldHoldACredential,
)
from spendle.shared.domain.exporting import AFile, AnEntry, TheReadme

#: `OPS-R27`: the thirteen files every member's export holds, in the order the requirement names
#: them.
#: The names are the approved `docs/mocks/phase-09-operations/export.html`'s own, so what a member
#: reads on the page is what they find in the archive. The two tag files join the list after
#: `rules.csv`, where `docs/amendments/009-operations-the-tags-in-an-export.md` puts them
#: (`TAG-R21`), and the paid-through links after the transfer links, where
#: `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md` puts them (D67).
THE_FILES_EVERY_MEMBER_GETS: tuple[str, ...] = (
    "accounts.csv",
    "balance-snapshots.csv",
    "transactions.csv",
    "splits.csv",
    "transfer-links.csv",
    "paid-through-links.csv",
    "categories.csv",
    "rules.csv",
    "tags.csv",
    "transaction-tags.csv",
    "bills.csv",
    "bill-occurrences.csv",
    "price-history.csv",
)
#: `OPS-R29`: the three files an `OWNER`'s export holds as well. They come after the README in the
#: archive, which is where the approved mock lists them.
THE_FILES_AN_OWNER_ADDS: tuple[str, ...] = (
    "members.csv",
    "settings.csv",
    "audit-trail.csv",
)
#: `OPS-R30`: the file inside the archive that describes the others.
README_NAME = "README.txt"
#: `OPS-R30`: what each file holds, in the words section 5.3 of the plain-words amendment approves
#: for the page's list. A file named in an export and not here would have no sentence in the README,
#: which the README's own build refuses. The page's list and this one are held together by
#: `backend/tests/unit/test_operations_ui.py`, so a rename in one cannot leave the other behind.
WHAT_EACH_FILE_HOLDS: Mapping[str, str] = {
    "accounts.csv": "your accounts",
    "balance-snapshots.csv": "one balance per day",
    "transactions.csv": "every transaction",
    "splits.csv": "split parts",
    "transfer-links.csv": "both sides of a transfer",
    "paid-through-links.csv": "a purchase and what paid for it",
    "categories.csv": "your categories",
    "rules.csv": "the rules that assign categories",
    "tags.csv": "your tags",
    "transaction-tags.csv": "which transaction carries which tag",
    "bills.csv": "your bills",
    "bill-occurrences.csv": "due dates and payments",
    "price-history.csv": "price changes",
    "members.csv": "your household's members",
    "settings.csv": "the settings",
    "audit-trail.csv": "your activity log",
    README_NAME: "what every column means",
}
#: `OPS-R30`: the column names that are never in an export, whatever else a file holds. Each is a
#: fact a person could sign in with or a key to one: a password's hash, a login's folded form, a
#: session's or an invitation's hashed token, and the sign-in of the bank connection.
NEVER_IN_AN_EXPORT: frozenset[str] = frozenset(
    {"password_hash", "login_key", "token_hash", "csrf_hash", "access_url"}
)
#: What the README says about all of them at once, in the words a member reads: section 5.3's own
#: five, in the order the page lists them, and none of section 6's engineering words.
NEVER_IN_AN_EXPORT_IN_WORDS = (
    "Passwords, sign-in sessions, invite and reset links, your bank login and the encryption key"
    " are never in an export, whatever else it holds."
)


def the_files_in_the_order_of_the_requirement(
    files: Sequence[AFile], *, for_an_owner: bool
) -> tuple[AFile, ...]:
    """`OPS-R27`, `OPS-R29`, `OPS-R30`: the files of an export, checked and put in the list's order.

    Two refusals and one sort. A file that is missing is refused, and so is a file nothing asked for
    — because a member's export and an Owner's are two different sets (`OPS-R29`), so an extra file
    is as wrong as a gap and in the same way. Then the files are answered in the requirement's own
    order rather than in the order the areas happened to answer them, because the archive's order is
    the page's order and the README's order (`OPS-R27`, `OPS-R30`), and three orders that agree by
    hand are three orders that can come to disagree.

    The credential check is made here too and *before* the archive is written (`OPS-R30`): a file
    whose columns name a password's or a token's hash never reaches a ZIP.
    """
    expected = (
        (*THE_FILES_EVERY_MEMBER_GETS, *THE_FILES_AN_OWNER_ADDS)
        if for_an_owner
        else THE_FILES_EVERY_MEMBER_GETS
    )
    held = {one.file_name: one for one in files}
    wanted = (
        "every file an Owner's export holds"
        if for_an_owner
        else "the twelve files a member's export holds"
    )
    missing = [name for name in expected if name not in held]
    if missing:
        raise TheExportIsIncomplete(
            f"The export is missing {', '.join(missing)}, and an export holds {wanted}."
        )
    unexpected = sorted(set(held) - set(expected))
    if unexpected:
        raise TheExportIsIncomplete(
            f"The export holds {', '.join(unexpected)}, which"
            f" {'no member' if not for_an_owner else 'nobody'} asked for."
        )
    refusal = the_refusal_for_a_file_that_holds_a_credential(files)
    if refusal is not None:
        raise TheExportWouldHoldACredential(refusal)
    return tuple(held[name] for name in expected)


def the_refusal_for_a_file_that_holds_a_credential(files: Sequence[AFile]) -> str | None:
    """`OPS-R29`, `OPS-R30`: the sentence when a file's columns include one to sign in with.

    `NEVER_IN_AN_EXPORT` is the list of names, and the sentence names the column and the file that
    holds it: the answer to this is a column list in one area's adapter, so the sentence says where
    to look rather than only that something is wrong.
    """
    for one in files:
        for column in one.column_names:
            if column in NEVER_IN_AN_EXPORT:
                return (
                    f"{one.file_name} holds a {column} column, and no export holds a credential"
                    " or a token hash"
                )
    return None


def the_readme(files: Sequence[AFile]) -> str:
    """`OPS-R30`: the README's text, describing every file and every column of every file.

    Written from the files themselves rather than from a list beside them: a column added to an
    area's export is described here the day it appears, and a column the README does not describe is
    not a thing that can happen quietly. The prose between the tables says the two things a reader
    of an export needs to know and cannot infer: which rows a file holds, and what is never in one.
    Section 5.3 of the plain-words amendment removed the third paragraph — that two archives of one
    data can be compared line by line — as content rather than rewording it (`OPS-R31` still holds
    the archive to the same bytes; what a member is told is one sentence fewer).
    """
    lines = [
        "Spendle export",
        "",
        "One file per table, as CSV. Each file holds the rows you may read and no others: an",
        "account you may not read contributes no row, no balance and no transaction, and",
        "nothing here says such an account exists.",
        "",
        "Ids appear in more than one file, so the files can be joined: account_id is an id in",
        "accounts.csv, category_id one in categories.csv, bill_id one in bills.csv, and tag_id",
        "one in tags.csv.",
        "",
    ]
    for one in files:
        lines.append(f"{one.file_name} — {WHAT_EACH_FILE_HOLDS[one.file_name]}")
        width = max((len(name) for name in one.column_names), default=0)
        lines.extend(f"  {name.ljust(width)}  {meaning}" for name, meaning in one.columns)
        lines.append("")
    lines.extend(
        [
            f"{README_NAME} — {WHAT_EACH_FILE_HOLDS[README_NAME]}",
            "",
            "How the files are written",
            "  A date is YYYY-MM-DD and an instant is ISO-8601 in UTC. An amount is in cents,",
            "  signed: -1234 is twelve pounds and thirty-four pence out. A field a row has not got",
            "  is empty rather than missing, so every row holds the same number of values.",
            "",
            "What is never in an export",
            f"  {NEVER_IN_AN_EXPORT_IN_WORDS}",
            "",
        ]
    )
    return "\n".join(lines)


def the_entries(files: Sequence[AFile], *, readme: str, for_an_owner: bool) -> tuple[AnEntry, ...]:
    """`OPS-R27`, `OPS-R30`: what the archive holds, in the order it holds it.

    The order is the approved mock's own list: the member's twelve files, then the README that
    describes them, then the three an Owner's export adds. The README sitting between the two is
    what makes an Owner's extra files read as extra rather than as a second archive.
    """
    held = the_files_in_the_order_of_the_requirement(files, for_an_owner=for_an_owner)
    member = tuple(one for one in held if one.file_name in THE_FILES_EVERY_MEMBER_GETS)
    owners = tuple(one for one in held if one.file_name in THE_FILES_AN_OWNER_ADDS)
    return (*member, TheReadme(file_name=README_NAME, text=readme), *owners)


def the_archive_name(*, day: date) -> str:
    """`OPS-R27`: what the ZIP is called, which is the household's own day (`SPD-R06`).

    A day rather than an instant, because the name is read by a person sorting their downloads: two
    exports taken on one day are two files with the same name, which is what a browser's own
    `spendle-export-2026-11-15 (1).zip` is for.
    """
    return f"spendle-export-{day.isoformat()}.zip"
