"""The one question both long-running processes ask before they do anything (`OPS-R06`).

`OPS-R06` has the application refuse to start over a schema revision it does not expect, and the
application is two processes: `api.main` serves requests, `worker.main` runs passes of the day's
work, and neither may meet a schema it cannot read. One question, one sentence, one place — the
reader and the rule are the operations area's and what is here is the composition, which is what
this directory is for (`PLAN.md` section 3, and `entrypoints/the_insights_engine.py` is the same
arrangement for the two processes' shared engine).
"""

from __future__ import annotations

import asyncio

from spendle.operations.adapters.migrating import expected_revision
from spendle.operations.adapters.schema import read_revision
from spendle.operations.domain.migrations import the_refusal_for


def refusal_to_start_over_the_schema(database_url: str) -> str | None:
    """`OPS-R06`: what to print when the database is not at the revision this version expects.

    Nothing when it is, which is the ordinary answer and the one that lets the process go on. The
    question is asked over the address the application itself uses, so what a start checks is
    exactly what the process is about to talk to — not the owner's connection, which exists for the
    migration step alone.
    """
    applied = asyncio.run(read_revision(database_url))
    return the_refusal_for(applied, expected_revision())
