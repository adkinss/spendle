"""`OPS-R27` to `OPS-R31`: the export's own rules, and the archive it is written as (slice 9.6).


Everything here is a value: a list of files, a day, and the bytes an archive comes to. What is *not*
here is any read — which rows a member may read is `OPS-S22`'s and is
`tests/integration/operations/test_the_export.py`'s, over the real database and the real HTTP layer.
This file holds the three rules that need no database at all:

- **What an export holds** (`OPS-R27`): the thirteen file names of the requirement, an Owner's three
more, and a refusal when one of them is missing or a file nothing asked for appears — because an
export that is quietly missing a file is a file a member would have to notice by hand.
- **What the archive is called, and that it is the same bytes twice** (`OPS-R31`): the day it was
taken on, and a ZIP whose entries carry a fixed instant rather than the moment they were written,
so two exports of one day are one file.
- **What is never in it** (`OPS-R29`, `OPS-R30`): a column a person could sign in with is refused
before anything is written, rather than left to whichever area wrote the file.
"""

from __future__ import annotations

from datetime import date

import pytest

from spendle.operations.adapters.archives import TheArchives
from spendle.operations.domain.errors import (
    TheExportIsIncomplete,
    TheExportWouldHoldACredential,
)
from spendle.operations.domain.exporting import (
    NEVER_IN_AN_EXPORT,
    README_NAME,
    THE_FILES_AN_OWNER_ADDS,
    THE_FILES_EVERY_MEMBER_GETS,
    the_archive_name,
    the_entries,
    the_files_in_the_order_of_the_requirement,
    the_readme,
)
from spendle.shared.domain.exporting import AFile, TheReadme

#: A file of this test's own: two rows, and the two columns that describe them.
A_FILE = AFile(
    file_name="accounts.csv",
    columns=(
        ("id", "the account's own id, stable for its life"),
        ("name", "the name it is known by"),
    ),
    rows=(("a-1", "Everyday Checking"), ("a-2", "Rainy Day")),
)


def the_members_files() -> tuple[AFile, ...]:
    """The thirteen files of `OPS-R27`, one row each, so a complete export can be built here."""
    return tuple(
        AFile(file_name=name, columns=(("id", "the row's own id"),), rows=((f"{name}-1",),))
        for name in THE_FILES_EVERY_MEMBER_GETS
    )


def the_owners_three() -> tuple[AFile, ...]:
    """The three `OPS-R29` adds, each with one row."""
    return tuple(
        AFile(file_name=name, columns=(("id", "an id"),), rows=(("m-1",),))
        for name in THE_FILES_AN_OWNER_ADDS
    )


def test_OPS_R27_the_thirteen_files_are_the_ones_the_requirement_names() -> None:
    """The requirement names thirteen files, in an order, and this is that list.

    `OPS-R27` was amended on 2026-12-10 to add the two tag files after `rules.csv`
    (`docs/amendments/009-operations-the-tags-in-an-export.md`, `TAG-R21`) and on 2026-12-12 to add
    the paid-through links sixth
    (`docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, D67), so this is the
    requirement's own order rather than the order the files happen to be built in.
    """
    assert THE_FILES_EVERY_MEMBER_GETS == (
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
    assert THE_FILES_AN_OWNER_ADDS == ("members.csv", "settings.csv", "audit-trail.csv")


def test_OPS_R27_a_file_that_is_missing_is_refused() -> None:
    """Twelve of thirteen files is not an export, and the refusal names the one missing."""
    files = the_members_files()[:-1]
    with pytest.raises(TheExportIsIncomplete) as refused:
        the_files_in_the_order_of_the_requirement(files, for_an_owner=False)
    assert "price-history.csv" in str(refused.value)


def test_OPS_R27_a_file_nothing_asked_for_is_refused() -> None:
    """A file that is not one of the requirement's thirteen is refused too: a gap is not the only
    an export can hold the wrong thing."""
    files = (*the_members_files(), AFile(file_name="secrets.csv", columns=(), rows=()))
    with pytest.raises(TheExportIsIncomplete) as refused:
        the_files_in_the_order_of_the_requirement(files, for_an_owner=False)
    assert "secrets.csv" in str(refused.value)


def test_OPS_R29_a_members_export_holds_no_owner_file() -> None:
    """An Owner's three in a Member's export is refused, and its thirteen are in the
    requirement's order.


    `OPS-R29` gives those three to an Owner: a Member's export that held them would be a leak, and
    one that quietly dropped them would be a file nobody could account for.
    """
    files = the_members_files()
    assert len(the_files_in_the_order_of_the_requirement(files, for_an_owner=False)) == 13

    with_more = (*files, AFile(file_name="members.csv", columns=(), rows=()))
    with pytest.raises(TheExportIsIncomplete) as refused:
        the_files_in_the_order_of_the_requirement(with_more, for_an_owner=False)
    assert "members.csv" in str(refused.value)


def test_OPS_R29_an_owners_export_holds_every_file() -> None:
    """Sixteen files for an Owner: the thirteen, and the three `OPS-R29` adds."""
    files = (*the_members_files(), *the_owners_three())
    held = the_files_in_the_order_of_the_requirement(files, for_an_owner=True)
    assert [one.file_name for one in held] == [
        *THE_FILES_EVERY_MEMBER_GETS,
        *THE_FILES_AN_OWNER_ADDS,
    ]


def test_OPS_S24_the_readme_describes_every_column_of_every_file() -> None:
    """`OPS-R30`: each column is described, and the file the README is written as is named."""
    readme = the_readme((A_FILE,))
    assert README_NAME == "README.txt"
    for name, meaning in A_FILE.columns:
        assert name in readme, f"{name} is a column of {A_FILE.file_name} and the README omits it"
        assert meaning in readme
    # The file itself is named with what it holds, which is what makes it readable as a list.
    assert "accounts.csv" in readme
    assert "your accounts" in readme


def test_OPS_R30_a_column_a_person_could_sign_in_with_is_refused() -> None:
    """The refusal names the column and the file, for each column name the rule knows.

    The arrangement is a whole Owner's export with the one bad column in it, because a set of
    files that is short of one is refused as incomplete before a column is ever looked at.
    """
    for column in NEVER_IN_AN_EXPORT:
        members = AFile(
            file_name="members.csv",
            columns=(("login_name", "what they sign in as"), (column, "a credential")),
            rows=(("sam", "…"),),
        )
        settings = AFile(file_name="settings.csv", columns=(), rows=())
        trail = AFile(file_name="audit-trail.csv", columns=(), rows=())
        with pytest.raises(TheExportWouldHoldACredential) as refused:
            the_files_in_the_order_of_the_requirement(
                (*the_members_files(), members, settings, trail), for_an_owner=True
            )
        assert column in str(refused.value)
        assert "members.csv" in str(refused.value)


def test_OPS_R27_the_archive_is_named_for_the_day_it_was_taken() -> None:
    """`OPS-R27`, `SPD-R06`: the household's own day, so two exports of one day share a name."""
    assert the_archive_name(day=date(2026, 11, 15)) == "spendle-export-2026-11-15.zip"


def test_OPS_R31_two_archives_of_one_data_are_the_same_bytes() -> None:
    """A ZIP carries the moment each entry was written unless it is told not to, and it is told.


    Without an instant of its own, two exports a second apart are two different files, which is
    exactly what `OPS-R31` forbids: a copy taken today could not be compared with last month's.
    """
    files = the_members_files()
    entries = the_entries(files, readme=the_readme(files), for_an_owner=False)
    assert TheArchives().write(entries=entries) == TheArchives().write(entries=entries)


def test_OPS_R27_the_readme_comes_before_the_owners_files() -> None:
    """The order the approved `docs/mocks/phase-09-operations/export.html` lists them in."""
    files = (*the_members_files(), *the_owners_three())
    names = [entry.file_name for entry in the_entries(files, readme="…", for_an_owner=True)]
    assert names == [*THE_FILES_EVERY_MEMBER_GETS, README_NAME, *THE_FILES_AN_OWNER_ADDS]


def test_the_readme_entry_carries_its_text_and_no_rows() -> None:
    """The README is a file of text rather than a file of columns, and the archive writes both."""
    entries = the_entries(the_members_files(), readme="Spendle export", for_an_owner=False)
    readme = entries[len(THE_FILES_EVERY_MEMBER_GETS)]
    assert isinstance(readme, TheReadme)
    assert readme.file_name == README_NAME
    assert readme.text == "Spendle export"


def test_a_files_header_row_is_its_columns() -> None:
    """The header of a file is the columns it describes, because a README that names columns is
    only useful if the file's first row names the same ones."""
    assert A_FILE.the_csv_rows() == (
        ("id", "name"),
        ("a-1", "Everyday Checking"),
        ("a-2", "Rainy Day"),
    )
