"""The text of a file an import reads: one encoding and one refusal, wherever the file came from.

`ACC-R45`: an import reads text, and a file that is not text is refused rather than decoded as
though it were. The CSV reader and the OFX one meet the same rule here, so a member's file is read
the same way whichever format it turns out to be, and there is one place to change if that rule ever
does."""

from __future__ import annotations

from spendle.accounts.domain.errors import FileIsNotText

#: The encoding a file is read as. A byte-order mark is the first thing a spreadsheet writes.
ENCODING = "utf-8-sig"


def the_text_of(content: bytes) -> str:
    """`ACC-R45`: the file as text, or the refusal of a file that is not text at all."""
    try:
        return content.decode(ENCODING)
    except UnicodeDecodeError as refusal:
        raise FileIsNotText() from refusal
