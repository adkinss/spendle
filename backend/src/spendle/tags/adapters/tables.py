"""The tags area's two tables, and the constraints that make its rules impossible to break.

`PLAN.md` section 3 puts the SQLAlchemy tables in the area's adapters layer. Slice 16.3 asks for
the two tables of `specs/013-tags.md`: the set of `TAG-R01`, and the join of `TAG-R09` that is
what a transaction carries. Four of that spec's rules belong to the schema rather than to a rule
in Python, and they are held here:

- **`TAG-R02`**, a name unique in the household without regard to case: `name_key` is a
  generated column, `lower(name)`, and the key over it is what makes two spellings one name.
  There is nothing for the key to trim before folding it: the acts store the name the rule returned,
  which is trimmed, and the check below refuses a name that begins or ends with the one space it
  allows.
- **`TAG-R02`**, the name's shape: one to thirty characters, the five kinds of character the rule
  names — the letters `A` to `Z` and `a` to `z`, the digits, the underscore, the dash and the
  space — and one space between two words. One pattern over the whole name, so a tab, a full stop
  or a newline is refused whatever writes it, and two spaces in a row are refused with it.
- **`TAG-R03`**, a colour from the project's chart palette, which two tags may share.
- **`TAG-R09`**, a transaction carrying a tag at most once: the pair is the join's primary key,
  so the same tag cannot be stored on one transaction twice whatever writes it (`SPD-R19`).

**The keys that leave this area are the migration's.** `tags` points at `households` and
`categories`, and `transaction_tags` at `transactions` and `tags`: a `ForeignKey` to another
area's metadata cannot be resolved without importing that area, which the layering rule of
`PLAN.md` section 3 forbids (`tests/unit/test_layering.py`). Every key column is declared here
without a key, and `FOREIGN_KEYS` below is the list the migration creates; the schema test reads
the same keys back from PostgreSQL, so a missing or a stray key fails the suite rather than a
route trusting it.

**Two counts are not among the rules held here.** `TAG-R05`'s two hundred tags and `TAG-R09`'s
twenty to a transaction are refused by the acts — `check_room_for_another` in the domain, and
the read slice 16.5 writes — because the checklist for this slice names two constraints and
neither count is one of them. `CAT-R04`'s count is a deferred constraint trigger, and either of
these could be one; that would be a revision of its own.

The migration is the schema's history and this module is the application's view of it, so the
tables are written twice. `tests/integration/tags/test_schema.py` writes its rows through this
metadata against a database the migration built, and fails loudly the moment the two disagree.
"""

from __future__ import annotations

import sqlalchemy as sa

from spendle.tags.domain.tags import NAME_MAX_LENGTH, NAME_MIN_LENGTH, TagColor

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = sa.MetaData(naming_convention=NAMING_CONVENTION)

COLOR_IN = ", ".join(f"'{color.value}'" for color in TagColor)
#: `TAG-R02`: the five kinds of character a name may hold, which is `NAME_CHARACTERS` written as
#: SQL — the letters, the digits, the underscore, the dash and the space.
NAME_ALPHABET = "A-Za-z0-9_-"
#: `TAG-R02`: one word of those kinds, which is what a name holds one or more of.
NAME_WORD = f"[{NAME_ALPHABET}]+"
# The name is checked as one whole name, so a character the five kinds do not name cannot be
# stored in any position, and one space between two words and no more is what joins them: a second
# space in a row, or one at either end of the name, is refused by the same pattern. The length is
# a second clause rather than part of the pattern, because `char_length` is what counts the
# characters a name holds and the pattern's own repetition does not count the spaces.
NAME_SHAPE = (
    f"name ~ '^{NAME_WORD}( {NAME_WORD})*$'"
    f" AND char_length(name) BETWEEN {NAME_MIN_LENGTH} AND {NAME_MAX_LENGTH}"
)

#: `(table, column, the column it points at, on delete)`: every key the two tables carry.
#:
#: All four leave this area — to `households`, `categories`, `transactions` and this area's own
#: `tags` — so none of them can appear as a `ForeignKey` in this module (see the docstring
#: above): the migration writes them, and this list is what the schema test checks the database
#: against.
#:
#: Every one is `RESTRICT`, which is what makes the two acts that must move something first fail
#: loudly if they forget: `TAG-R18`'s category delete moves the tags that name it, and
#: `TAG-R08`'s tag delete removes the rows that carry it, and each then removes its own row in
#: the same commit (`SPD-R26`).
FOREIGN_KEYS: tuple[tuple[str, str, str, str], ...] = (
    ("tags", "household_id", "households.id", "RESTRICT"),
    ("tags", "category_id", "categories.id", "RESTRICT"),
    ("transaction_tags", "transaction_id", "transactions.id", "RESTRICT"),
    ("transaction_tags", "tag_id", "tags.id", "RESTRICT"),
)

tags = sa.Table(
    "tags",
    metadata,
    sa.Column("id", sa.Uuid(as_uuid=False), primary_key=True),
    # `TAG-R01`: the household, which the migration's key holds to a real one. Nothing here
    # belongs to a member: `TAG-R06` says every member reads the same set, and a column nothing
    # could filter on is that rule written into the schema.
    sa.Column("household_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("name", sa.Text, nullable=False),
    # `TAG-R02`: the name as it is compared, generated so a row cannot disagree with its own
    # name.
    sa.Column("name_key", sa.Text, sa.Computed("lower(name)", persisted=True)),
    # `TAG-R04`: the one category a tag is tied to, or nothing for a global tag. The scope is
    # settled when the tag is made and nothing in the area moves it: `TAG-R18`'s act is what
    # moves a tag, and only when the category it names is being deleted.
    sa.Column("category_id", sa.Uuid(as_uuid=False), nullable=True),
    sa.Column("color", sa.Text, nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint(NAME_SHAPE, name="name_shape"),
    sa.CheckConstraint(f"color IN ({COLOR_IN})", name="color_comes_from_the_palette"),
    # `TAG-R02`: one name per household, compared without regard to case and across every scope,
    # so a global tag holds a name against a category's tag.
    sa.UniqueConstraint("household_id", "name_key", name="the_name_of_a_household"),
)

# `TAG-R09`: which tags a transaction carries, and when each was put there. The pair is the
# record, so the primary key is the pair: a transaction carries a tag at most once, and nothing
# has to check for it. `added_at` is what `TAG-S11` reads — the pills are drawn in the order the
# tags were added, which is a fact about the act rather than about the tag's name.
transaction_tags = sa.Table(
    "transaction_tags",
    metadata,
    sa.Column("transaction_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("tag_id", sa.Uuid(as_uuid=False), nullable=False),
    sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint("transaction_id", "tag_id"),
    # `TAG-R08`: the count a delete is confirmed from, and the delete itself, both read the rows
    # by the tag rather than by the transaction, which the pair's own key does not serve.
    sa.Index("ix_transaction_tags_tag_id", "tag_id"),
)
