"""The household's time zone: instants in UTC, calendar dates and months where the household is.

`SPD-R04` to `SPD-R07`. A transaction's date is a plain calendar date; every period boundary is
midnight in the household's zone, so a late-night transaction stays in the month the household saw.
"""

from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.errors import InvalidDate, InvalidInstant, InvalidTimeZone

Zone = str | ZoneInfo


def parse_zone(name: Zone) -> ZoneInfo:
    """The zone a name refers to, or `InvalidTimeZone` naming what was not known (`SPD-R07`)."""
    if isinstance(name, ZoneInfo):
        return name
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise InvalidTimeZone(f"There is no time zone called {name!r}.") from exc


def to_local(instant: datetime, zone: Zone) -> datetime:
    """`SPD-R05`: the instant as the household's clock shows it, DST included."""
    if instant.tzinfo is None:
        raise InvalidInstant("Send the time with its time zone.")
    return instant.astimezone(parse_zone(zone))


def as_local_iso(instant: datetime, zone: Zone) -> str:
    """The instant rendered for the household, with the offset that household sees."""
    return to_local(instant, zone).isoformat()


#: `SPD-R05`: the months as a sentence writes them. The screens render their own instants — the
#: frontend's `wording.ts` does that — so this is not a second rendering of a stored value, but the
#: wording of the prose a refusal is read as.
MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


def as_moment(instant: datetime, zone: Zone) -> str:
    """`SPD-R05`: an instant as a sentence names it — the day, the month and a 24-hour time.

    The shape the approved mocks draw ("30 Nov 2026, 06:00"), so a refusal that names a moment reads
    like the screen showing it, and it is here rather than in one area because two areas' refusals
    name one: two renderings of one instant is how two screens come to disagree about a time.
    """
    local = to_local(instant, zone)
    day = f"{local.day} {MONTHS[local.month - 1]} {local.year}"
    return f"{day}, {local.hour:02d}:{local.minute:02d}"


@dataclass(frozen=True, order=True)
class YearMonth:
    """A calendar month: the unit every report and the dashboard are built from."""

    year: int
    month: int

    def __post_init__(self) -> None:
        if not 1 <= self.month <= 12:
            raise InvalidDate("The month must be 1 to 12.")
        if self.year < 1:
            raise InvalidDate("The year must be 1 or later.")

    def __str__(self) -> str:
        return f"{self.year:04d}-{self.month:02d}"

    @classmethod
    def from_date(cls, value: date) -> YearMonth:
        return cls(value.year, value.month)

    def next(self) -> YearMonth:
        if self.month == 12:
            return YearMonth(self.year + 1, 1)
        return YearMonth(self.year, self.month + 1)

    def previous(self) -> YearMonth:
        if self.month == 1:
            return YearMonth(self.year - 1, 12)
        return YearMonth(self.year, self.month - 1)

    @property
    def days_in_month(self) -> int:
        """`FCT-R02`: the month's length, leap years included."""
        return monthrange(self.year, self.month)[1]

    def first_day(self) -> date:
        return date(self.year, self.month, 1)

    def last_day(self) -> date:
        return date(self.year, self.month, self.days_in_month)

    def contains(self, value: date) -> bool:
        return self.first_day() <= value <= self.last_day()


def parse_calendar_date(typed: str) -> date:
    """`SPD-R04`: a calendar date as a request carries one, or a refusal naming what was not one.

    One implementation of the rule, so that the two reads narrowed by a range of dates — the
    transaction list's (`ACC-R36`) and the review queue's (`CAT-R39`) — read the text the same way
    and refuse it with the same sentence. The sentence quotes what was sent, which section 6 allows
    of a value a member typed.
    """
    try:
        return date.fromisoformat(typed)
    except ValueError as exc:
        raise InvalidDate(f"That is not a date: {typed!r}.") from exc


def current_year_month(clock: Clock, zone: Zone) -> YearMonth:
    """`SPD-R06`: "this month" means the month where the household is."""
    return YearMonth.from_date(to_local(clock.now(), zone).date())


def start_of_day(day: date, zone: Zone) -> datetime:
    """`SPD-R06`, `SYN-R23`: midnight where the household is on `day`, as an instant in UTC.

    Every period boundary in this application is the household's own midnight rather than UTC's — a
    month's (`month_bounds`) and a sync window's (`spendle.sync.domain.window`) — so the conversion
    has one home instead of one per caller.
    """
    local = parse_zone(zone)
    return datetime(day.year, day.month, day.day, tzinfo=local).astimezone(UTC)


def today_at(instant: datetime, *, hour: int, zone: Zone) -> datetime:
    """`SPD-R06`, `SYN-R21`, `INS-R09`: the instant today's `hour` happens at, where the
    household is.

    Both halves matter: the *date* is the household's own — in Auckland the 28th has begun while
    UTC is still on the 27th — and the hour is resolved with the offset the zone has on that
    day, so the same 06:00 is 10:00 UTC in July and 11:00 UTC in November.

    It is here, beside `start_of_day`, rather than in either of the two areas whose days are
    decided by it — the sync's (`SYN-R21`) and the insights run's (`INS-R09`) — because two
    statements of one boundary is how two schedules come to disagree about a morning.
    """
    local = to_local(instant, zone)
    return datetime(local.year, local.month, local.day, hour, tzinfo=parse_zone(zone)).astimezone(
        UTC
    )


def next_at(instant: datetime, *, hour: int, zone: Zone) -> datetime:
    """`FCT-R30`, `SYN-R21`: the next time `hour` comes round where the household is.

    That is today's hour when it has not passed yet, `instant` itself included, and tomorrow's
    otherwise. Tomorrow is the next *local date* at that hour, not today's instant plus 24 hours, so
    the morning the clocks change still lands on its own 06:00.
    """
    today = today_at(instant, hour=hour, zone=zone)
    if today >= instant:
        return today
    tomorrow = to_local(instant, zone).date() + timedelta(days=1)
    return datetime(
        tomorrow.year, tomorrow.month, tomorrow.day, hour, tzinfo=parse_zone(zone)
    ).astimezone(UTC)


def month_bounds(month: YearMonth, zone: Zone) -> tuple[datetime, datetime]:
    """`SPD-R06`: the month's first and last instant, as the household's midnights, in UTC."""
    local = parse_zone(zone)
    following = month.next()
    start = datetime(month.year, month.month, 1, tzinfo=local)
    end = datetime(following.year, following.month, 1, tzinfo=local)
    return start.astimezone(UTC), end.astimezone(UTC)


def days_elapsed(month: YearMonth, clock: Clock, zone: Zone) -> int:
    """`FCT-R02`: how many days of the month the household has had, clamped to the month."""
    today = to_local(clock.now(), zone).date()
    if today > month.last_day():
        return month.days_in_month
    if today < month.first_day():
        return 0
    return today.day


def days_remaining(month: YearMonth, clock: Clock, zone: Zone) -> int:
    """`FCT-R02`: how many days of the month are still to come."""
    return month.days_in_month - days_elapsed(month, clock, zone)
