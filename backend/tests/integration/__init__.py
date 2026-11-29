"""Tests that need the real PostgreSQL: the schema, the migrations and, from here on, the adapters.

`PLAN.md` section 3 groups the tests by area, and a test belongs here when a rule can only be proved
against the real database: a constraint, a transaction, a migration.
"""

from __future__ import annotations
