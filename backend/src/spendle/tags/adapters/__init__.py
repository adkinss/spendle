"""The tags area's database: the two tables of `specs/013-tags.md`, and their SQLAlchemy view.

The migration is the schema's history and this package is the application's view of the same tables,
so `backend/migrations/versions/0025_tags.py` writes them a second time, as a snapshot, and
`0026_tag_names_with_spaces.py` is what replaced the name's check with the one that allows one space
between two words. Nothing here holds a rule: the decisions are in `spendle.tags.domain`, and this
package is how they are stored (`PLAN.md` section 3). Slice 16.4 adds the store and the transaction
the use cases reach the two tables through — `tags.py` for the rows, and `database.py` for the
transaction they commit in.
"""

from __future__ import annotations
