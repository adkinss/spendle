"""The window one sync asks the bank for: `SYN-R23` with `SPD-R05` and `SPD-R06`.

The protocol takes two instants — `start-date`, inclusive, and `end-date`, exclusive — and this
module is the only place that decides which two. Both are the household's own midnight (`SPD-R06`)
and not UTC's: a late-night transaction belongs to the day the household saw it on, and a boundary
read in UTC would move a week's overlap by a day for part of the year. They cross the provider port
as instants, so which epoch seconds they become is the client's business (`SYN-R23`,
`simplefin.py`).

Two spans, and the rule names both. A connection that has synced before asks from seven days before
the date of its last successful sync, so a transaction that posted late is still caught; one that
has never synced asks for the last ninety days, because there is no date to measure an overlap from.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from spendle.shared.domain.timezone import Zone, start_of_day, to_local

#: `SYN-R23`: a transaction that posted late is still caught, so the window reaches back a week.
OVERLAP_DAYS = 7
#: `SYN-R23`: what a connection that has never synced asks for.
FIRST_SYNC_DAYS = 90


@dataclass(frozen=True)
class Window:
    """`SYN-R23`: the two instants one sync asks for, `since` inclusive and `until` exclusive."""

    since: datetime
    until: datetime


def window_for(*, now: datetime, last_successful_sync_at: datetime | None, zone: Zone) -> Window:
    """`SYN-R23`: the window for `now`, measured from the connection's last successful sync.

    `until` is the start of today where the household is, and `since` is the start of the day the
    rule names: seven days before the household's date of the last success, or ninety days before
    today for a connection that has never had one. A naive instant is refused by `to_local`
    (`SPD-R05`), so a window is never measured from something that is not an instant.
    """
    today = to_local(now, zone).date()
    start: date = today - timedelta(days=FIRST_SYNC_DAYS)
    if last_successful_sync_at is not None:
        last_day = to_local(last_successful_sync_at, zone).date()
        start = last_day - timedelta(days=OVERLAP_DAYS)
    return Window(since=start_of_day(start, zone), until=start_of_day(today, zone))
