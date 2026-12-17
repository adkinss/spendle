"""Reading an OFX or QFX file: the bytes a member uploaded become a file's own elements.

`PLAN.md` section 3 puts file readers in the adapters layer, so the format's syntax lives here and
the application reaches it through the `OfxFiles` port. What the reading answers is the domain's own
shape — `OfxElement`, the tags as the file wrote them — because which tag is an account, a currency
or a transaction is a rule of `spendle.accounts.domain.ofx`.

Both versions of the format are one walk. OFX 1.x — SGML, which is what a bank's `.ofx` and
Quicken's `.qfx` are — writes a leaf as an open tag with its text after it and closes only its
aggregates; OFX 2.x closes every leaf. Either way a tag that holds text is a leaf and a tag that
holds none is an aggregate, so one scanner reads both and no rule ever learns which version it was
handed.

`ACC-R52` is why this module refuses rather than repairs. A file that does not announce itself, a
tag that is never closed, a closing tag that closes nothing and an aggregate that is never closed
are all a file that cannot be read to its end, and half of a statement is worse than none. The
announcement is the file's own header — the `OFXHEADER` line an SGML file opens with, or the
processing instruction (`<?xml`, `<?OFX`) an XML file opens with — which is what `ACC-S50`'s broken
header is.

The line an element is reported at is where its tag starts, and the text a leaf holds is read as the
characters it stands for: the file's own references (`&amp;`, `&#39;`) are unescaped here, because a
name is the text the file wrote and not the way the file wrote it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from spendle.accounts.adapters.text_file import the_text_of
from spendle.accounts.domain.errors import OfxFileCannotBeRead
from spendle.accounts.domain.ofx import OfxElement

#: The one header line that says an SGML file is an OFX file at all (`ACC-R52`).
THE_HEADER_LINE = "OFXHEADER"
#: The references both versions of the format write, and the characters they stand for.
REFERENCES = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'"}
#: A reference as either version writes one: a name, or a code point in decimal or in hex.
_A_REFERENCE = re.compile(r"&(#[0-9]+|#[xX][0-9a-fA-F]+|[a-zA-Z]+);")


class OfxFiles:
    """The OFX and QFX files a member imports, read whole (`ACC-R49`, `ACC-R52`)."""

    def read(self, content: bytes) -> tuple[OfxElement, ...]:
        """`ACC-R49`, `ACC-R52`: the file's own elements, or the refusal of a file that is not one.

        The roots are answered rather than one root, because what a file holds is the file's own
        business: `the_statement_of` finds the account block wherever the file put it, and a file
        whose root is something else is a file whose account block is not there (`ACC-R52`).
        """
        text = the_text_of(content)
        _require_an_ofx_header(text)
        return _the_elements_of(text)


@dataclass
class _Open:
    """An element that is open: the tag that opened it, and what has been read inside it so far."""

    name: str
    line: int
    children: list[OfxElement] = field(default_factory=list)
    #: The name of this element's last child, when that child was a leaf. A file that closes its
    #: leaves (`ACC-R49`'s OFX 2.x) writes a closing tag for a leaf already read, and this is what
    #: tells that tag apart from one that closes nothing at all (`ACC-R52`).
    last_leaf: str | None = None


@dataclass(frozen=True)
class _Tag:
    """One tag of a file: the element it names, the text it holds, and the line it starts at."""

    name: str
    value: str
    line: int
    closing: bool = False
    self_closing: bool = False


def _require_an_ofx_header(text: str) -> None:
    """`ACC-R52`: a file announces itself before its first element, or it is not an OFX file.

    An SGML file's announcement is its header block, whose lines are `NAME:VALUE` and one of which
    is `OFXHEADER`; an XML file's is the processing instruction it opens with. A file that starts
    with an element has announced nothing — which is what `ACC-S50`'s broken header is — and neither
    has a file that holds no elements at all.
    """
    first = text.find("<")
    if first < 0:
        raise OfxFileCannotBeRead("the file holds no elements at all")
    head = text[:first]
    if not head.strip():
        if not text.startswith("<?", first):
            raise OfxFileCannotBeRead("the file does not start with an OFX header")
        return
    lines = [line.strip() for line in head.splitlines() if line.strip()]
    if any(":" not in line for line in lines):
        raise OfxFileCannotBeRead("the header is not a block of NAME:VALUE lines")
    named = {line.split(":", 1)[0].strip().upper() for line in lines}
    if THE_HEADER_LINE not in named:
        raise OfxFileCannotBeRead(f"the header does not name {THE_HEADER_LINE}")


def _the_elements_of(text: str) -> tuple[OfxElement, ...]:
    """`ACC-R49` with `ACC-R52`: the file's elements, in its own order, by its tags."""
    tags = _the_tags_of(text)
    roots: list[OfxElement] = []
    open_elements: list[_Open] = []
    for index, tag in enumerate(tags):
        if tag.closing:
            _close_the_innermost(open_elements, roots=roots, tag=tag)
            continue
        following = tags[index + 1] if index + 1 < len(tags) else None
        if _holds_text(tag, following=following):
            _add(open_elements, roots=roots, element=_a_leaf(tag))
            if open_elements:
                open_elements[-1].last_leaf = tag.name
            continue
        if open_elements:
            open_elements[-1].last_leaf = None
        open_elements.append(_Open(name=tag.name, line=tag.line))
    if open_elements:
        unclosed = open_elements[-1]
        raise OfxFileCannotBeRead(
            f"the element <{unclosed.name}> at line {unclosed.line} is never closed"
        )
    return tuple(roots)


def _holds_text(tag: _Tag, *, following: _Tag | None) -> bool:
    """`ACC-R49`: whether a tag is a leaf, which both versions of the format say differently.

    A tag with text after it is a leaf, which is how OFX 1.x writes every one of them; a tag that
    closes itself is a leaf with nothing in it; and a tag with nothing after it is an aggregate —
    unless the very next tag closes something else, which is an empty leaf in a file that does not
    close its leaves (an empty `<MEMO>` before its transaction's `</STMTTRN>`).
    """
    if tag.self_closing or tag.value:
        return True
    return following is not None and following.closing and following.name != tag.name


def _a_leaf(tag: _Tag) -> OfxElement:
    """`ACC-R49`: an element that holds text and nothing else."""
    return OfxElement(name=tag.name, value=tag.value, line=tag.line)


def _add(open_elements: list[_Open], *, roots: list[OfxElement], element: OfxElement) -> None:
    """Put an element inside the innermost one that is open, or beside the file's other roots."""
    if open_elements:
        open_elements[-1].children.append(element)
        return
    roots.append(element)


def _close_the_innermost(open_elements: list[_Open], *, roots: list[OfxElement], tag: _Tag) -> None:
    """`ACC-R52`: close the element a closing tag names, or refuse a tag that closes nothing.

    Both versions close their aggregates, so a closing tag that does not match the element it is
    inside is a file whose shape is not one — which is a file no rule can be trusted to read.
    """
    if open_elements and open_elements[-1].last_leaf == tag.name:
        # `ACC-R49`: a leaf a file closed was read when its text was, so its closing tag is the
        # file's own way of saying where the text ended rather than a tag that closes nothing.
        open_elements[-1].last_leaf = None
        return
    if not open_elements or open_elements[-1].name != tag.name:
        raise OfxFileCannotBeRead(
            f"the closing tag </{tag.name}> at line {tag.line} closes nothing"
        )
    closed = open_elements.pop()
    if open_elements:
        open_elements[-1].last_leaf = None
    _add(
        open_elements,
        roots=roots,
        element=OfxElement(
            name=closed.name, value="", line=closed.line, children=tuple(closed.children)
        ),
    )


def _the_tags_of(text: str) -> list[_Tag]:
    """`ACC-R49` with `ACC-R52`: every element's tag, with the text each one holds."""
    spans = _the_tag_spans(text)
    tags: list[_Tag] = []
    # The line of each tag is counted from the one before it. Counting from the top of the file for
    # every tag took time that grew with the square of the file, and a file at `ACC-R44`'s limit
    # of 20,000 transactions took forty seconds to read.
    line = 1
    counted_to = 0
    for index, span in enumerate(spans):
        line += text.count("\n", counted_to, span[0])
        counted_to = span[0]
        tags.append(
            _the_tag_of(
                text,
                span=span,
                line=line,
                following_start=(spans[index + 1][0] if index + 1 < len(spans) else len(text)),
            )
        )
    return tags


def _the_tag_spans(text: str) -> list[tuple[int, int]]:
    """`ACC-R52`: where each element's own tag starts and ends, comments and instructions aside.

    A comment is skipped rather than read, because a `>` inside one ends nothing, and a
    processing instruction is skipped because it is not an element: what a file announces
    itself with is read by `_require_an_ofx_header`, and the elements begin after it.
    """
    spans: list[tuple[int, int]] = []
    cursor = 0
    while True:
        start = text.find("<", cursor)
        if start < 0:
            return spans
        if text.startswith("<!--", start):
            cursor = _the_end_of_a_comment(text, start)
            continue
        end = _the_end_of_a_tag(text, start)
        raw = text[start + 1 : end]
        cursor = end + 1
        if raw.startswith("?") or raw.startswith("!"):
            continue
        spans.append((start, end))


def _the_end_of_a_comment(text: str, start: int) -> int:
    """`ACC-R52`: where a comment ends, or the refusal of one that never does."""
    end = text.find("-->", start)
    if end < 0:
        raise OfxFileCannotBeRead(f"a comment at line {_the_line_at(text, start)} is never closed")
    return end + len("-->")


def _the_end_of_a_tag(text: str, start: int) -> int:
    """`ACC-R52`: where a tag ends, or the refusal of one that is never closed."""
    end = text.find(">", start)
    if end < 0:
        raise OfxFileCannotBeRead(f"a tag at line {_the_line_at(text, start)} is never closed")
    return end


def _the_tag_of(text: str, *, span: tuple[int, int], line: int, following_start: int) -> _Tag:
    """`ACC-R49`: one tag as the file wrote it — its name, its text, and whether it closes.

    The text an element holds is everything between its tag and the next one, trimmed: for OFX 1.x
    that is the leaf's own text, and for OFX 2.x it is the same text with the leaf's closing tag
    after it. An aggregate holds nothing but whitespace between its tags, which is what makes it
    one.
    """
    start, end = span
    raw = text[start + 1 : end].strip()
    closing = raw.startswith("/")
    body = raw[1:].strip() if closing else raw
    self_closing = body.endswith("/")
    if self_closing:
        body = body[:-1].strip()
    name = body.split(maxsplit=1)[0] if body else ""
    if not name:
        raise OfxFileCannotBeRead(f"the tag at line {line} names no element")
    return _Tag(
        name=name,
        value="" if closing else _the_unescaped(text[end + 1 : following_start].strip()),
        line=line,
        closing=closing,
        self_closing=self_closing,
    )


def _the_line_at(text: str, index: int) -> int:
    """`ACC-R47`: which line of the file a character is on, counted from the first."""
    return text.count("\n", 0, index) + 1


def _the_unescaped(text: str) -> str:
    """`ACC-R49`: the characters a file's own references stand for, and nothing else.

    Both versions write the five XML references and a numeric one, so `&amp;` is an `&` and `&#39;`
    is a quote. Anything else is left exactly as the file wrote it: a bare `&` in an OFX 1.x name is
    that name's own character, and inventing an escape for it would change what the bank said.
    """
    return _A_REFERENCE.sub(_the_character, text)


def _the_character(reference: re.Match[str]) -> str:
    """One reference as the character it stands for, or as the file wrote it if it is not one.

    A code point that is no character is left as the reference the file wrote: one beyond the last
    code point is not one, and a lone surrogate is not text any row could hold.
    """
    body = reference.group(1)
    if not body.startswith("#"):
        return REFERENCES.get(body, reference.group(0))
    try:
        code = int(body[2:], 16) if body[1] in "xX" else int(body[1:])
    except ValueError:
        return reference.group(0)
    if 0xD800 <= code <= 0xDFFF:  # pragma: no cover - a lone surrogate, which no text holds
        return reference.group(0)
    try:
        return chr(code)
    except (ValueError, OverflowError):  # pragma: no cover - beyond the last code point
        return reference.group(0)
