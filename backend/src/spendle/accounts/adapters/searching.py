"""One text search, for every read that may be narrowed by what a row says: `ACC-R36`, `CAT-R39`.

A member's own words in a search box mean one thing in this product, so there is one statement of
what they match: a text found in a transaction's description, its payee or its note, either case.
The transaction list was the first read to take one (`ACC-R36`) and the review queue is the second
(`CAT-R39`, "the list's text, said of the queue"), and two `ILIKE` clauses that agreed by hand is
how two searches come to disagree about what a member typed.
"""

from __future__ import annotations

import sqlalchemy as sa

from spendle.accounts.adapters import tables

#: : The character `ILIKE` reads as a wildcard, escaped so a search is for the text itself
#: (`ACC-R36`).
_LIKE_ESCAPE = "\\"


def mentions(text: str) -> sa.ColumnElement[bool]:
    """`ACC-R36`, `CAT-R39`: a row whose description, payee or note holds this text, either case.

    The needle is escaped, so a member searching for `100%` or `_` searches for those characters
    rather than for `ILIKE`'s wildcards: what a screen's search box does with what was typed is what
    this is, and nothing else. A row's payee or note being nothing is not a match, which is the `or`
    over the three saying what it should.
    """
    escaped = text.replace(_LIKE_ESCAPE, _LIKE_ESCAPE * 2)
    for wildcard in ("%", "_"):
        escaped = escaped.replace(wildcard, f"{_LIKE_ESCAPE}{wildcard}")
    needle = f"%{escaped}%"
    return sa.or_(
        tables.transactions.c.description.ilike(needle, escape=_LIKE_ESCAPE),
        tables.transactions.c.payee.ilike(needle, escape=_LIKE_ESCAPE),
        tables.transactions.c.note.ilike(needle, escape=_LIKE_ESCAPE),
    )
