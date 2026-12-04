"""When the day's run is owed: `INS-R09`'s "once a day", as this area's own rule.

`INS-R09` has the engine run after each successful sync and each import, once a day, and on
demand. "Once a day" is a fact about a household's *own* day, and what a day is for a household
is `SYN-R21`'s subject: it turns at the hour the household set, in its own zone (`SPD-R06`,
`OPS-R16`). So this is that arithmetic asked of the engine's own runs — the hour resolved with
the offset the household's zone has on that day, and the run that settles the day being one the
hour has reached.

Nothing here reads a clock of its own, and nothing here reads a row: every function is handed
the instants it is about, which is what makes `FCT-R03`'s seam the only source of "now" in the
application and what makes this rule a function of two instants rather than a query.

`NotRun` is why the day's run did not happen, and the day's job answers with it rather than throwing
it away: a pass that ran nothing is a fact worth reading, and both reasons here are how "once a day"
survives a worker that restarts in the middle of the morning.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from spendle.shared.domain.timezone import Zone, today_at


class NotRun(StrEnum):
    """Why the day's run did not happen (`INS-R09`)."""

    BEFORE_THE_HOUR = "BEFORE_THE_HOUR"
    ALREADY_RUN_TODAY = "ALREADY_RUN_TODAY"


def why_not_owed(
    now: datetime, *, zone: Zone, hour: int, last_run_at: datetime | None
) -> NotRun | None:
    """`INS-R09`: why today's run is not owed, or nothing at all when it is.

    Two reasons and the hour between them. Before the hour the day's run has not come. At or
    after it, a run the hour has reached *is* the day's run, whichever of the other three
    moments made it — a sync's own trigger, an import, or a member's ask — and there is no
    second.

    What the record settles is the *hour's* run rather than a count of runs, and that is
    deliberate: a day whose engine ran at 05:00, because an import arrived or a member began a
    sync by hand, still has its own run when the hour comes. The two runs read the same rows and
    the same day and the second answers what the first did, so nothing is done twice that
    matters — while a day whose engine never ran at all is a day `INS-R09` was not kept on.
    """
    the_hour = today_at(now, hour=hour, zone=zone)
    if now < the_hour:
        return NotRun.BEFORE_THE_HOUR
    if last_run_at is not None and last_run_at >= the_hour:
        return NotRun.ALREADY_RUN_TODAY
    return None
