"""The two questions both long-running processes ask before they do anything (`OPS-R06`, `OPS-R38`).

`OPS-R06` has the application refuse to start over a schema revision it does not expect, and
`OPS-R38` has it start at the log level the household's own setting is at. The application is two
processes — `api.main` serves requests, `worker.main` runs passes of the day's work — and neither
may meet a schema it cannot read nor write at a level the household did not choose. One question,
one sentence, one place: what is here is the composition, which is what this directory is for
(`PLAN.md` section 3, and `entrypoints/the_insights_engine.py` is the same arrangement for the two
processes' shared engine).
"""

from __future__ import annotations

import asyncio

from spendle.identity.application.household_settings import ReadTheLogDetail
from spendle.operations.adapters.migrating import expected_revision
from spendle.operations.adapters.schema import read_revision
from spendle.operations.domain.migrations import the_refusal_for
from spendle.shared.domain.log_detail import LogDetail


def refusal_to_start_over_the_schema(database_url: str) -> str | None:
    """`OPS-R06`: what to print when the database is not at the revision this version expects.

    Nothing when it is, which is the ordinary answer and the one that lets the process go on. The
    question is asked over the address the application itself uses, so what a start checks is
    exactly what the process is about to talk to — not the owner's connection, which exists for the
    migration step alone.
    """
    applied = asyncio.run(read_revision(database_url))
    return the_refusal_for(applied, expected_revision())


async def follow_the_households_log_detail(
    *, read_log_detail: ReadTheLogDetail, detail: LogDetail
) -> bool:
    """`OPS-R38`: the level this household's log is at, read once as a process starts.

    The switch is the *household's* rather than the container's — `LOG_LEVEL` is only the baseline a
    process starts at — so it is read in one place, by both processes, and the holder is *moved*
    rather than replaced: the line written next is already at the level the setting says, and an
    instance whose detailed logging is on does not have to be toggled off and on again to take
    effect (`OPS-R37`, `OPS-R38`).
    """
    detailed = await read_log_detail()
    detail.follow(detailed=detailed)
    return detailed
