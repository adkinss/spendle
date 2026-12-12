"""The mock sheet's own style check: what a member can read, held to ASD-STE100's rules.

Phase 16, slice 16.1 second half, rewrote every sentence of `docs/mocks/phase-16-tags/` to
Simplified Technical English, and this module is the check that keeps that promise. It ran for a
while as `scripts/check-ste-text.py`, a pattern over one line, and that reader missed every sentence
that wraps onto lines of its own: the sentence D60 added went unread, and seven real problems sat
hidden in the folder. The reading is therefore done by the standard library's HTML parser, and the
rules below are the ones the sheet was written to. The reading is the only thing that changed.

**What is read.** The text of a page, and the words of the four attributes a screen reader reads: a
`title`, an `aria-label`, a `placeholder` and an `alt`. A sentence may cross an inline element
without ending, and a block element ends the piece of text it holds, so a label and the hint under
it are never read as one sentence. A comment, a stylesheet, a script and a `code` or `pre` block are
not read: the export page's `code` block is a table of a file's columns, which is not a sentence.

**What is a problem.** A sentence over the twenty-five-word limit a description is held to (twenty
is an instruction's, and a page cannot tell the two apart, so the longer limit is used); a
contraction, with a possessive set aside first, because *the tag's name* is not one; an `-ing` word
used as a noun, with the names this application already gives a thing allowed — *Dining*, *Getting
started*, *Streaming*, and a figure's own name, *Spending*; and the passive voice's common shapes.

**Every piece is reported with the line it starts on**: for text, the line its first word stands on,
and for an attribute the line its tag starts on, because the parser gives no finer place than that.
A run prints one line per problem, then a last line naming what it read:
`4 problems in the visible text of docs/mocks/phase-16-tags`.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
#: The one folder whose words were rewritten to these rules. Every other folder is the way its own
#: slice left it, and the check is pointed at them one at a time rather than all at once.
MOCKS = REPO_ROOT / "docs" / "mocks" / "phase-16-tags"

#: The attributes a screen reader reads, and therefore the words a member hears as well as sees.
ATTRIBUTES = ("aria-label", "title", "placeholder", "alt")
#: What holds no prose: a comment is stripped by the parser, and these four are skipped whole.
NOT_READ = ("script", "style", "code", "pre")
#: The elements a sentence crosses without ending. Every other element ends the piece of text it
#: holds, so a `span` inside a `label` is a piece of its own rather than one long run-on line.
INLINE = (
    "a",
    "abbr",
    "b",
    "cite",
    "em",
    "i",
    "kbd",
    "mark",
    "q",
    "small",
    "strong",
    "sub",
    "sup",
    "time",
)

CONTRACTION = re.compile(r"\b\w+'(?:s|t|re|ve|ll|d|m)\b", re.IGNORECASE)
#: A possessive is not a contraction, so it is set aside before the contraction is looked for.
POSSESSIVE = re.compile(r"\b\w+'s\b")
GERUND = re.compile(r"\b(\w+ing)\b", re.IGNORECASE)
#: The shapes a passive takes: "is drawn", "was changed", "are kept", "be refused".
PASSIVE = re.compile(
    r"\b(?:is|are|was|were|be|been|being)\s+"
    r"(?:\w+ed|drawn|kept|shown|made|told|put|given|left|sent)\b",
    re.IGNORECASE,
)
#: An `-ing` word that is not a noun of an act. Two kinds are here: the words that end in `-ing` but
#: are not a verb, and the names this application already gives a thing, which are not the sheet's
#: words to change — a category is Dining, a menu item is Getting started, a tag is Streaming, and a
#: figure is Spending (`TransactionsScreen.tsx` calls its own filter that).
GERUND_OK = {
    "according",
    "during",
    "something",
    "anything",
    "nothing",
    "everything",
    "string",
    "dining",
    "shopping",
    "spending",
    "streaming",
    "getting",
    "loading",
    "housing",
    "groceries",
}


@dataclass(frozen=True)
class Piece:
    """One piece of text a member can read, and the line of the page it starts on."""

    line: int
    text: str


def sentences(text: str) -> list[str]:
    """The sentences of a piece of text, split on the full stop, the question mark and the colon."""
    parts = re.split(r"(?<=[.?!:])\s+", text.strip())
    return [part.strip() for part in parts if part.strip()]


def problems_in(text: str, where: str) -> list[str]:
    """Every problem in one piece of text, each naming the piece it was read in."""
    found: list[str] = []
    for sentence in sentences(text):
        words = len(sentence.split())
        # ASD-STE100: 20 words in an instruction, 25 in a description. The longer limit is used
        # here, because a page cannot tell an instruction from a description on its own.
        if words > 25:
            found.append(f"{where}: {words} words: {sentence}")
        # A possessive is set aside first, so that "the tag's name" is not read as a contraction.
        for match in CONTRACTION.finditer(POSSESSIVE.sub("", sentence)):
            found.append(f"{where}: contraction '{match.group(0)}': {sentence}")
        for match in GERUND.finditer(sentence):
            word = match.group(1).lower()
            if word not in GERUND_OK:
                found.append(f"{where}: -ing word '{match.group(0)}': {sentence}")
        for match in PASSIVE.finditer(sentence):
            found.append(f"{where}: passive '{match.group(0)}': {sentence}")
    return found


class _Reader(HTMLParser):
    """One page's visible text, gathered a piece at a time while the parser walks it."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.pieces: list[Piece] = []
        self._buffer: list[str] = []
        self._line: int | None = None
        self._skipping = 0

    def _flush(self) -> None:
        """End the piece of text being gathered, if it holds anything."""
        text = " ".join("".join(self._buffer).split())
        if text:
            self.pieces.append(Piece(line=self._line or 1, text=text))
        self._buffer = []
        self._line = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in INLINE:
            self._flush()
        if tag in NOT_READ:
            self._skipping += 1
        line = self.getpos()[0]
        for name, value in attrs:
            if name in ATTRIBUTES and value is not None and value.strip():
                self.pieces.append(Piece(line=line, text=" ".join(value.split())))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag in NOT_READ:
            self._skipping -= 1

    def handle_endtag(self, tag: str) -> None:
        if tag in NOT_READ:
            self._skipping -= 1
        if tag not in INLINE:
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._skipping:
            return
        if data.strip() and self._line is None:
            # The parser's own place is where the previous token ended, so a piece of text that
            # begins on a line of its own is counted forward to the line its first word stands on.
            leading = data[: len(data) - len(data.lstrip())]
            self._line = self.getpos()[0] + leading.count("\n")
        self._buffer.append(data)

    def close(self) -> None:
        super().close()
        self._flush()


def pieces_of(source: str) -> list[Piece]:
    """Every piece of text a reader sees in one page's HTML, with the line it starts on."""
    reader = _Reader()
    reader.feed(source)
    reader.close()
    return reader.pieces


def pieces_of_page(path: Path) -> list[Piece]:
    """Every piece of text a reader sees in one page of a mock folder."""
    return pieces_of(path.read_text(encoding="utf-8"))


def problems_in_folder(folder: Path) -> list[str]:
    """Every problem in a folder's pages, each naming its page and the line the sentence is on."""
    found: list[str] = []
    for page in sorted(folder.glob("*.html")):
        for piece in pieces_of_page(page):
            found += problems_in(piece.text, f"{page.name}:{piece.line}")
    return found


def _relative(path: Path) -> str:
    """A folder as the repository's own path, so the summary line reads the same everywhere."""
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def main(argv: list[str], *, mocks_dir: Path = MOCKS) -> int:
    """Run the check over one folder, and answer with what it found.

    The folder is the one argument, and it defaults to the folder these rules were written for, so a
    writer runs the common case with no argument and a folder of their own by name. The folder is a
    parameter rather than a constant so that a test can point the check at a fixture.
    """
    folders = [argument for argument in argv if not argument.startswith("-")]
    if len(folders) > 1:
        print("usage: check-ste-text.sh [folder]", file=sys.stderr)
        return 2
    folder = Path(folders[0]) if folders else mocks_dir
    if not folder.is_dir():
        print(f"check-ste-text: {folder} is not a folder", file=sys.stderr)
        return 2

    found = problems_in_folder(folder)
    for problem in found:
        print(problem)
    count = len(found)
    print(f"{count} problem{'' if count == 1 else 's'} in the visible text of {_relative(folder)}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
