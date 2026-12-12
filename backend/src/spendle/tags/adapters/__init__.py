"""The tags area's database: the two tables of `specs/013-tags.md`, and their SQLAlchemy view.

The migration is the schema's history and this package is the application's view of the same tables,
so `backend/migrations/versions/0025_tags.py` writes them a second time, as a snapshot. Nothing here
holds a rule: the decisions are in `spendle.tags.domain`, and this package is how they are stored
(`PLAN.md` section 3).
"""

from __future__ import annotations
