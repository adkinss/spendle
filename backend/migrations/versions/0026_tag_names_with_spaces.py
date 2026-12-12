"""A tag's name may hold one space between two words: `TAG-R02` as it reads after 2026-12-12.

Revision ID: 0026_tag_names_with_spaces
Revises: 0025_tags
Create Date: 2026-12-12

This is the schema's history, so it is a snapshot: it is never edited once it has been applied, and
the few strings it needs are written out here rather than imported from the application.

**Why this exists.** `TAG-R02` named the letters, the digits, the underscore and the dash, so
`0025`'s `ck_tags_name_shape` refused a name holding a space at all. The user asked on 2026-12-12
for spaces to be allowed (`docs/amendments/013-tags-a-name-may-hold-spaces.md`, D59) and chose one
space between two words, with two in a row refused. The check is replaced by a check of the same
name: it holds the same rule with the space in it, so a name is still one thing about one field, and
a screen that marks the name field marks it for either reading of the rule.

**Every row the old check allowed the new one allows.** The pattern is one word or more, joined by
one space, and 1 to 30 characters: a word is the four kinds of character the old check named, so a
name of those alone still passes, a name with one space now passes, and a name with two spaces in a
row, a tab, a newline, or a space at either end is still refused. Nothing in `tags` therefore has to
change, and a database of existing tags upgrades without a rewrite.

**`0025` is not edited.** `OPS-R08` refuses a downgrade, so a change of behaviour is an upgrade that
drops the check and creates it again, which is what this revision does. Nothing else about the table
moves: no column, no index, no key and no row.

A downgrade is refused (`OPS-R08`).
"""

from __future__ import annotations

from alembic import op

revision: str = "0026_tag_names_with_spaces"
down_revision: str | None = "0025_tags"
branch_labels: str | None = None
depends_on: str | None = None

TAGS = "tags"
#: `TAG-R02`: the four kinds of character a word is made of, written out as a snapshot must be.
ALPHABET = "A-Za-z0-9_-"
#: `TAG-R02`: one or more of them, which is one word of a name.
WORD = f"[{ALPHABET}]+"
#: `TAG-R02`: one word or more, one space between two of them, and 1 to 30 characters. The pattern's
#: own repetition counts the words and the spaces it joins them with, so the length is
#: `char_length`'s: it is the name's own count, whatever spelling of the rule reads it.
NAME_SHAPE = f"name ~ '^{WORD}( {WORD})*$' AND char_length(name) BETWEEN 1 AND 30"


def upgrade() -> None:
    """`TAG-R02`: the name's shape, with the one space a name may hold between two words."""
    op.drop_constraint("ck_tags_name_shape", TAGS, type_="check")
    op.create_check_constraint("ck_tags_name_shape", TAGS, NAME_SHAPE)


def downgrade() -> None:
    """`OPS-R08`: an upgrade is supported and a downgrade is not, so this refuses."""
    raise RuntimeError(
        "a downgrade is not supported: take a backup, then upgrade the pinned images and run the"
        " migration step (`docs/operations.md`, `OPS-R08`)"
    )
