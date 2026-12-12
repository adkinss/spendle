#!/usr/bin/env python3
"""Read the visible text of the phase 16 mocks and report ASD-STE100 problems.

This is a check of the mock sheet only, run by hand while the sheet is written: it reads the text a
member can see (not the HTML comments, which are the engineer's own notes) and reports sentences that
are too long, -ing words used as nouns, contractions, and the passive voice's common shapes.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

MOCKS = Path(__file__).resolve().parents[1] / "docs" / "mocks" / "phase-16-tags"

# What a member reads: the text between tags, and the words of an accessible name or a tooltip.
TEXT = re.compile(r">([^<>]+)<")
ATTRIBUTE = re.compile(r'(?:aria-label|title|placeholder|alt)="([^"]+)"')
# The engineer's own notes are not the screen, so they are not read here.
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)

CONTRACTION = re.compile(r"\b\w+'(?:s|t|re|ve|ll|d|m)\b", re.IGNORECASE)
# A possessive is not a contraction, so it is set aside before the contraction is looked for.
POSSESSIVE = re.compile(r"\b\w+'s\b")
GERUND = re.compile(r"\b(\w+ing)\b", re.IGNORECASE)
# The shapes a passive takes: "is drawn", "was changed", "are kept", "be refused".
PASSIVE = re.compile(
    r"\b(?:is|are|was|were|be|been|being)\s+(?:\w+ed|drawn|kept|shown|made|told|put|given|left|sent)\b",
    re.IGNORECASE,
)
# A gerund that is not a noun of an act. Two kinds are here: the words that end in -ing but are not a
# verb, and the names this application already gives a thing, which are not the mock's words to change
# -- a category is Dining, a menu item is Getting started, a tag is Streaming.
GERUND_OK = {
    "according", "during", "something", "anything", "nothing", "everything", "string",
    "dining", "shopping", "streaming", "getting", "loading", "housing", "groceries",
}


def sentences(text: str) -> list[str]:
    """The sentences of a piece of text, split on the full stop, the question mark and the colon."""
    parts = re.split(r"(?<=[.?!:])\s+", text.strip())
    return [part.strip() for part in parts if part.strip()]


def problems_in(text: str, where: str) -> list[str]:
    """Every problem in one piece of visible text."""
    found: list[str] = []
    for sentence in sentences(text):
        words = len(sentence.split())
        # ASD-STE100: 20 words in an instruction, 25 in a description. The longer limit is used here,
        # because a mock cannot tell an instruction from a description on its own.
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


def main() -> int:
    """Read every page of the mock folder and print what it finds."""
    problems: list[str] = []
    for page in sorted(MOCKS.glob("*.html")):
        source = COMMENT.sub("", page.read_text(encoding="utf-8"))
        for line_number, line in enumerate(source.splitlines(), start=1):
            where = f"{page.name}:{line_number}"
            for match in TEXT.finditer(line):
                problems.extend(problems_in(match.group(1), where))
            for match in ATTRIBUTE.finditer(line):
                problems.extend(problems_in(match.group(1), where))
    for problem in problems:
        print(problem)
    print(f"{len(problems)} problems in the visible text of the phase 16 mocks")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
