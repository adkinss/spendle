"""Reading an OFX or QFX file: `ACC-R49` with `ACC-R52`.

The reader is the syntax half of the import: a file's bytes become the elements a rule reads, and
nothing here decides which element is an account, a currency or a transaction. Both versions of the
format are read by one walk — OFX 1.x writes a leaf as an open tag with its text after it, OFX 2.x
closes every leaf — so a member's own Quicken `.qfx` and a bank's XML are one shape by the time a
rule sees them. `ACC-R52` is why a file that is not one is refused here, whole, before any rule has
seen half of it.

The samples are real files rather than strings built in a test: `tests/support/ofx/` holds the same
statement as a QFX (CRLF lines, the Intuit tags, unclosed leaves) and as OFX 2.x (an XML
declaration, closed leaves), so what is read is what a member would hand over.
"""

from __future__ import annotations

import pytest

from spendle.accounts.adapters.ofx_file import OfxFiles
from spendle.accounts.domain.errors import FileIsNotText, OfxFileCannotBeRead
from spendle.accounts.domain.ofx import OfxElement
from tests.support import accounts as accounts_api


def the_elements_of(content: bytes) -> tuple[OfxElement, ...]:
    """The file read by the reader under test, which is the whole of what it does (`ACC-R49`)."""
    return OfxFiles().read(content)


def the_elements_named(elements: tuple[OfxElement, ...], name: str) -> list[OfxElement]:
    """Every element of that name, in the file's own order, at any depth (`ACC-R49`)."""
    found: list[OfxElement] = []
    for element in elements:
        if element.name == name:
            found.append(element)
        found.extend(the_elements_named(element.children, name))
    return found


def an_element(elements: tuple[OfxElement, ...], name: str) -> OfxElement:
    """The first element of that name anywhere in the file, which every test here starts from."""
    found = the_elements_named(elements, name)
    assert found, f"no {name} was read"
    return found[0]


def a_view_of(element: OfxElement) -> object:
    """One element as its own names and values, without the lines it happens to start at."""
    return (element.name, element.value, [a_view_of(child) for child in element.children])


def test_ACC_R49_the_sgml_sample_reads_into_its_own_elements() -> None:
    """`ACC-R49`: a QFX is OFX 1.x, whose leaves are open tags with their text after them."""
    roots = the_elements_of(accounts_api.the_qfx_sample())
    assert [root.name for root in roots] == ["OFX"]
    statement = an_element(roots, "STMTRS")
    assert an_element((statement,), "CURDEF").value == "USD"
    assert an_element((statement,), "ACCTID").value == "1234567890"
    transactions = the_elements_named((statement,), "STMTTRN")
    assert [an_element((one,), "FITID").value for one in transactions] == [
        "202611020001",
        "202611050001",
    ]
    # The tags only a QFX carries are read like any other, because a QFX is an OFX file (`ACC-R49`).
    assert an_element(roots, "INTU.BID").value == "004501"


def test_ACC_R49_the_xml_sample_reads_into_the_same_elements() -> None:
    """`ACC-R49`: OFX 2.x closes every leaf, and the statement it states is the same statement."""
    sgml = the_elements_of(accounts_api.the_qfx_sample())
    xml = the_elements_of(accounts_api.the_xml_ofx_sample())
    assert [a_view_of(an_element((one,), "STMTRS")) for one in sgml] == [
        a_view_of(an_element((one,), "STMTRS")) for one in xml
    ]


def test_ACC_R49_an_element_carries_the_line_it_starts_at() -> None:
    """`ACC-R47`: the line a transaction starts at is what a report names its refusal by."""
    roots = the_elements_of(accounts_api.the_qfx_sample())
    transactions = the_elements_named(roots, "STMTTRN")
    assert [one.line for one in transactions] == [41, 49]
    assert an_element(transactions[0].children, "TRNAMT").line == 44


def test_ACC_R49_a_character_reference_is_read_as_the_character_it_stands_for() -> None:
    """`ACC-R49`: a name is the text the file wrote, not the way the file wrote it."""
    content = accounts_api.an_ofx_file(
        accounts_api.an_ofx_transaction(name="AT&amp;T &#39;SHOP&#39; &amp; CO")
    )
    assert an_element(the_elements_of(content), "NAME").value == "AT&T 'SHOP' & CO"


def test_ACC_R52_a_file_that_does_not_announce_itself_is_refused() -> None:
    """`ACC-R52`: a file with a broken header, or with none, is refused rather than half-read."""
    for content in (
        b"<OFX>\n<CURDEF>USD\n</OFX>\n",
        accounts_api.an_ofx_file(header="OFXHEAER:100\nDATA:OFXSGML"),
        b"Dear member, please find your statement attached.\n",
        b"",
    ):
        with pytest.raises(OfxFileCannotBeRead):
            the_elements_of(content)


def test_ACC_R52_a_tag_that_is_never_closed_is_refused() -> None:
    """`ACC-R52`: a file that stops inside a tag is not a file of rows, and stores nothing."""
    with pytest.raises(OfxFileCannotBeRead) as refusal:
        the_elements_of(b"OFXHEADER:100\nDATA:OFXSGML\n\n<OFX>\n<CURDEF>USD\n<TRNAMT>-89.00")
    assert "never closed" in refusal.value.message


def test_ACC_R52_a_closing_tag_that_closes_nothing_is_refused() -> None:
    """`ACC-R52`: an element's own tags have to agree, or the file's shape is not one."""
    with pytest.raises(OfxFileCannotBeRead) as refusal:
        the_elements_of(b"OFXHEADER:100\nDATA:OFXSGML\n\n<OFX>\n</BANKMSGSRSV1>\n</OFX>\n")
    assert "closes nothing" in refusal.value.message


def test_ACC_R52_an_element_that_is_never_closed_is_refused() -> None:
    """`ACC-R52`: an aggregate whose closing tag is missing is a file that cannot be read whole."""
    with pytest.raises(OfxFileCannotBeRead) as refusal:
        the_elements_of(b"OFXHEADER:100\nDATA:OFXSGML\n\n<OFX>\n<STMTRS>\n<CURDEF>USD\n")
    assert "never closed" in refusal.value.message


def test_ACC_R45_a_file_that_is_not_text_is_refused() -> None:
    """`ACC-R45`: a file that is not text at all has no element in it to read."""
    with pytest.raises(FileIsNotText):
        the_elements_of(b"\xff\xfe\x00<\x00O\x00F\x00X\x00>\x00")
