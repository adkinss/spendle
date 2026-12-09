/**
 * The forecast screens' words: how a month, a kind of figure, a period's days and an age are said.
 *
 * Four of these are the parent spec's rules rather than choices. An amount is rendered with its
 * symbol, its separators, two decimals and a sign (`SPD-R08`), which is `accounts/wording`'s `money`
 * and is imported rather than written twice; a month is written where the household is (`SPD-R06`);
 * a calendar date is a plain day and is never shifted by the reader (`SPD-R04`); and a state is
 * always said in words as well as drawn, because a state is never carried by colour alone
 * (`SPD-R34`) — which is why the three kinds are named in the chart's legend and beside every figure.
 *
 * **The three kinds read as what they are.** `FCT-R26` returns actual, committed and projected
 * figures for every period, and `SPD-R22` forbids the three being added together silently, so no
 * screen draws a bare amount: it draws the figure with this module's word for its kind.
 *
 * **An absent figure is not a nought.** A month that has not begun has no actual figure at all
 * (`FCT-R06`), and `SPD-R25` would rather a screen stated the absence than drew `$0.00`, which no
 * reader can tell from a month that really spent nothing — so `EM_DASH` is what every screen draws
 * there, which is the approved `periods.html`'s own choice.
 */
import { moment, money as amountIn, postedWords } from "../accounts/wording";
import type {
  FigureFacts,
  FigureKind,
  ForecastFacts,
  FreshnessFacts,
  PeriodFacts,
} from "../../lib/api/forecast";

export { moment, postedWords };

/**
 * `SPD-R08`: an amount with its symbol, its separators, two decimals and a sign.
 *
 * The currency is the household's own, which is `SPD-R07`'s single one and which the answer names in
 * its own `currency`. Version 1 has exactly one member of it, so a screen that draws an amount of a
 * horizon the answer said is in USD draws it in USD — and `amountIn`, the accounts area's own
 * renderer, is what does the drawing rather than a second `Intl` call written here.
 */
export function money(minorUnits: number, currency = "USD"): string {
  return amountIn(minorUnits, currency);
}

/** `SPD-R25`: nothing has happened there yet, said rather than drawn as a nought. */
export const EM_DASH = "—";

const MONTHS_IN_WORDS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

const KIND_WORDS: Record<FigureKind, string> = {
  ACTUAL: "Actual",
  COMMITTED: "Committed",
  PROJECTED: "Projected",
};

/** `SPD-R22`, `FCT-R26`: which of the three kinds of figure an amount is, in a reader's words. */
export function kindWords(kind: FigureKind): string {
  return KIND_WORDS[kind];
}

/** The two halves of a `YYYY-MM`, or nothing when the answer did not name a month. */
function partsOfMonth(month: string): { year: number; month: number } | null {
  const parts = /^(\d{4})-(\d{2})$/.exec(month);
  if (parts === null) {
    return null;
  }
  const held = { year: Number(parts[1]), month: Number(parts[2]) };
  return held.month >= 1 && held.month <= 12 ? held : null;
}

/** The name of one month by its number, or nothing when the number is not a month. */
function monthName(month: number): string {
  return MONTHS_IN_WORDS[month - 1] ?? "";
}

/** `SPD-R04`: a month as a member writes it — "November 2026". */
export function monthWords(month: string): string {
  const parts = partsOfMonth(month);
  return parts === null ? month : `${monthName(parts.month)} ${String(parts.year)}`;
}

/** A month as the chart's own axis writes it — "Nov 2026". */
export function shortMonthWords(month: string): string {
  const parts = partsOfMonth(month);
  return parts === null ? month : `${shortNameOf(month)} ${String(parts.year)}`;
}

/** The three-letter name of one month — "Nov" — or the month as it was given. */
function shortNameOf(month: string): string {
  const parts = partsOfMonth(month);
  return parts === null ? month : monthName(parts.month).slice(0, 3);
}

/**
 * `FCT-R20`: the months a projection was averaged from, as a reader says them.
 *
 * One month is named, two are joined, and anything longer is a range — the same reading the basis
 * statement's own sentence uses (`FCT-R28`), across a year end included.
 */
export function monthsInWords(months: string[]): string {
  if (months.length === 0) {
    return "no months";
  }
  const first = months[0] ?? "";
  const last = months[months.length - 1] ?? "";
  if (first === last) {
    return monthWords(first);
  }
  const firstParts = partsOfMonth(first);
  if (months.length === 2 && firstParts !== null) {
    return `${MONTHS_IN_WORDS[firstParts.month - 1] ?? ""} and ${monthWords(last)}`;
  }
  return `${monthWords(first)} to ${monthWords(last)}`;
}

/** `FCT-R26`, `SPD-R22`: one figure of a side by its kind, or nothing when the month has none. */
export function figureOf(held: FigureFacts[], kind: FigureKind): FigureFacts | null {
  return held.find((one) => one.kind === kind) ?? null;
}

/** `SPD-R08`: one figure as a screen draws it, and the em dash for a figure the month does not have. */
export function figureWords(figure: FigureFacts | null): string {
  return figure === null ? EM_DASH : money(figure.amount_minor, "USD");
}

/** The size of a figure without its sign: the chart draws spending as magnitude (`FCT-R08`'s chart). */
export function magnitudeOf(figure: FigureFacts | null): number {
  return figure === null ? 0 : Math.abs(figure.amount_minor);
}

/** `FCT-R02`: how far into a month the household is, in the words the approved mock draws. */
export function daysWords(period: PeriodFacts): string {
  return `${String(period.days_elapsed)} days elapsed, ${String(period.days_remaining)} remaining`;
}

/** The same two figures as the period table's own cell writes them. */
export function elapsedWords(period: PeriodFacts): string {
  return `${String(period.days_elapsed)} elapsed, ${String(period.days_remaining)} left`;
}

/** `FCT-R02`: a month is either the one in progress or one that has not begun. */
export function statusWords(period: PeriodFacts): string {
  return period.is_in_progress ? "In progress" : "Whole month";
}

/**
 * `FCT-R20`: the months a projection was averaged from, listed — "Aug, Sep, Oct 2026".
 *
 * The basis statement's own sentence says a range (`FCT-R28`); this is the same fact where a screen
 * wants the months named one by one, as the approved `basis.html` draws them beneath the sentence.
 * The year is written once when the months share it, and on each of them when they do not.
 */
export function monthsShortInWords(months: string[]): string {
  if (months.length === 0) {
    return "no months";
  }
  const first = partsOfMonth(months[0] ?? "");
  const last = partsOfMonth(months[months.length - 1] ?? "");
  if (first === null || last === null || first.year !== last.year) {
    return months.map(shortMonthWords).join(", ");
  }
  const names = months.map((one) => {
    const parts = partsOfMonth(one);
    return parts === null ? one : monthName(parts.month).slice(0, 3);
  });
  return `${names.join(", ")} ${String(last.year)}`;
}

/** `SPD-R04`: the name of one month by its number, for a sentence that names no year. */
export function monthNameWords(month: string): string {
  const parts = partsOfMonth(month);
  return parts === null ? month : monthName(parts.month);
}

/** The same months as the projected pages' note names them — "Aug–Oct 2026". */
export function monthsRangeInWords(months: string[]): string {
  if (months.length === 0) {
    return "no months";
  }
  const first = months[0] ?? "";
  const last = months[months.length - 1] ?? "";
  const firstParts = partsOfMonth(first);
  const lastParts = partsOfMonth(last);
  if (first === last) {
    return shortMonthWords(first);
  }
  // The year is written once when both ends share it, and on each end when they do not: the
  // approved note reads "Averaged over Aug–Oct 2026." across a year end.
  if (firstParts === null || lastParts === null || firstParts.year !== lastParts.year) {
    return `${shortMonthWords(first)}\u2013${shortMonthWords(last)}`;
  }
  return `${shortNameOf(first)}\u2013${shortMonthWords(last)}`;
}

/** `FCT-R30`: an age in a reader's words — minutes, hours or days, and never a bare number. */
export function ageWords(seconds: number): string {
  if (seconds < 60) {
    return "less than a minute";
  }
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) {
    return minutes === 1 ? "1 minute" : `${String(minutes)} minutes`;
  }
  const hours = Math.floor(minutes / 60);
  if (hours < 24) {
    return hours === 1 ? "1 hour" : `${String(hours)} hours`;
  }
  const days = Math.floor(hours / 24);
  return days === 1 ? "1 day" : `${String(days)} days`;
}

/**
 * `FCT-R30`, `SPD-R24`: the last sync and the next one, as the one line the page draws.
 *
 * The approved words of 2026-12-07. A household nothing has ever synced for has no age at all
 * (`FCT-R25`), which is said rather than drawn as "0 minutes"; and the next sync is the server's
 * answer (`SYN-R46`), said as "no sync is scheduled" when it names none.
 */
export function freshnessWords(freshness: FreshnessFacts, timeZone: string): string {
  return `${lastSyncWords(freshness, timeZone)} ${nextSyncWords(freshness)}`;
}

function lastSyncWords(freshness: FreshnessFacts, timeZone: string): string {
  if (freshness.has_never_succeeded || freshness.last_successful_sync_at === null) {
    return "Nothing has synced from your bank yet.";
  }
  const at = moment(freshness.last_successful_sync_at, timeZone);
  const age = freshness.age_seconds === null ? "just now" : `${ageWords(freshness.age_seconds)} ago`;
  return `Last synced ${at} (${age}).`;
}

function nextSyncWords(freshness: FreshnessFacts): string {
  const seconds = freshness.seconds_until_next_sync;
  if (freshness.next_sync_at === null || seconds === null) {
    return "No sync is scheduled.";
  }
  if (seconds < 3600) {
    return "Next sync in less than an hour.";
  }
  return `Next sync in ${ageWords(seconds)}.`;
}

/** The household's own calendar day, as `YYYY-MM-DD`, which is how a date is compared (`SPD-R06`). */
export function todayInZone(readAt: string, timeZone: string): string {
  return new Intl.DateTimeFormat("en-CA", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    timeZone,
  }).format(new Date(readAt));
}

/**
 * `FCT-R11`: whether a date is behind the household, which makes it overdue rather than upcoming.
 *
 * A date falling due *today* is not past: a payment may still pay it, and `BIL-R16` and `BIL-R29`
 * read it as due soon rather than overdue.
 */
export function isPast(dueDate: string, forecast: ForecastFacts): boolean {
  return dueDate < todayInZone(forecast.freshness.read_at, forecast.time_zone);
}

/**
 * `FCT-R08`, `FCT-R11`: why one date's amount counts, said as the rule it is.
 *
 * There are two ways a date counts, and they are opposites of the two ways it does not: a confirmed
 * bill falls due in the month (`FCT-R08`), or the date is past and nobody has paid it, which is why
 * it is counted in the month in progress rather than dropped (`FCT-R11`).
 */
export function whyCountedWords(dueDate: string, forecast: ForecastFacts): string {
  return isPast(dueDate, forecast) ? "Overdue, still unpaid" : "due this month";
}

/**
 * `FCT-R11`: the line under an overdue date, saying that its month is where it counts.
 *
 * The committed page draws the month it is about, so the line says "this month"; a date that is
 * not past needs no line at all, and `null` is what its row draws.
 */
export function countedInWords(dueDate: string, forecast: ForecastFacts): string | null {
  return isPast(dueDate, forecast) ? "counted in this month" : null;
}
