"""The operations screens and the domain they describe: one list of files, in step.

`OPS-R27`'s export page names every file of the archive before a member downloads it, and `OPS-R29`
marks the three an Owner's export adds. The archive itself is written by
`spendle/operations/domain/exporting.py`; the page's list is
`frontend/src/features/operations/wording.ts`. They are two files in two languages, and nothing in
either would notice the other drifting — a renamed column would leave the page describing a file
that is not in the ZIP, which is exactly the confusion `OPS-R30`'s README exists to prevent.

So this test holds them together, the way `test_tokens.py` holds the application's theme to the
approved mock's stylesheet and `test_headers.py` holds `docker/nginx.conf` to the headers the API
sets in code. The TypeScript is read as text rather than executed: the list is literals, and a
parser for the two shapes it may take would be a second copy of the thing being checked.
"""

from __future__ import annotations

import re

from spendle.operations.domain.exporting import (
    README_NAME,
    THE_FILES_AN_OWNER_ADDS,
    THE_FILES_EVERY_MEMBER_GETS,
    WHAT_EACH_FILE_HOLDS,
)
from tests.support.environment import REPO_ROOT

WORDS = REPO_ROOT / "frontend" / "src" / "features" / "operations" / "wording.ts"

#: One entry of `EXPORT_FILES`, as the file writes it.
ENTRY = re.compile(
    r'\{\s*name:\s*"(?P<name>[^"]+)",\s*holds:\s*"(?P<holds>[^"]+)",\s*'
    r"ownerOnly:\s*(?P<ownerOnly>true|false)\s*\}"
)


def the_pages_files() -> list[tuple[str, str, bool]]:
    """The files the page offers, in the order it offers them, as `(name, holds, owner_only)`."""
    found = [
        (match.group("name"), match.group("holds"), match.group("ownerOnly") == "true")
        for match in ENTRY.finditer(WORDS.read_text(encoding="utf-8"))
    ]
    assert found, "no entries of EXPORT_FILES were read: has the list changed shape?"
    return found


def test_OPS_R27_the_page_lists_the_archive_s_files_in_the_archive_s_order() -> None:
    """`OPS-R27`, `OPS-R29`, `OPS-R30`: ten files, the README, then the three an Owner adds."""
    listed = [name for name, _holds, _owner_only in the_pages_files()]
    assert listed == [
        *THE_FILES_EVERY_MEMBER_GETS,
        README_NAME,
        *THE_FILES_AN_OWNER_ADDS,
    ]


def test_OPS_R30_the_page_describes_each_file_the_way_the_readme_does() -> None:
    """`OPS-R30`: the sentence beside a file on the page is the one the README repeats inside."""
    for name, holds, _owner_only in the_pages_files():
        assert holds == WHAT_EACH_FILE_HOLDS[name], name


def test_OPS_R29_the_page_marks_exactly_the_three_files_an_owner_alone_gets() -> None:
    """`OPS-R29`: a Member's list reads as its own, and an Owner's marks what is extra."""
    marked = [name for name, _holds, owner_only in the_pages_files() if owner_only]
    assert marked == list(THE_FILES_AN_OWNER_ADDS)
