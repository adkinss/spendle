/**
 * The bills screens' words: how a cadence, a kind, a state, a condition and an amount are said.
 *
 * Three of these are the parent spec's rules rather than choices. An amount is rendered with its
 * symbol, its separators, two decimals and a sign (`SPD-R08`), which is `accounts/wording`'s `money`
 * and is imported rather than written twice. A posted date is a calendar date and is formatted in
 * UTC, never shifted by the reader (`SPD-R04`); an instant is shown in the household's zone
 * (`SPD-R05`). And a state is always said in words as well as drawn, because a state is never
 * carried by colour alone (`SPD-R34`) — a date's own text for it arrives from the server
 * (`BIL-R31`), and this module names only the bill's own state, the kind and the cadence.
 *
 * `moment` and `postedWords` are `accounts/wording`'s too, for the reason phase 4's screens import
 * them: one area's format borrowed from a neighbour would move when the neighbour does, and the
 * approved phase 5 mocks draw a date and an instant exactly as phases 1 to 4 do.
 */
import { money } from "../accounts/wording";
import type { BillFacts, BillKind, BillState, Cadence, Condition } from "../../lib/api/bills";

/** `BIL-R10`: the two things a bill can be. */
export const KIND_WORDS: Record<BillKind, string> = {
  BILL: "Bill",
  SUBSCRIPTION: "Subscription",
};

/** `BIL-R10`: a bill's own state, which is not the state of one of its dates. */
export const BILL_STATE_WORDS: Record<BillState, string> = {
  CONFIRMED: "Confirmed",
  PAUSED: "Paused",
  DISMISSED: "Dismissed",
};

/**
 * `BIL-R22`, `BIL-R34`: why a row near a date did not pay it, in the words the approved `link.html`
 * draws. The API sends the condition's own name and never this sentence, so the sentence is written
 * once here and every screen that shows a reason reads it from here.
 *
 * The four the read can return are `WITHIN_TOLERANCE`, `SAME_ACCOUNT`, `MATCH_TEXT` and
 * `COUNTED_IN_REPORTS` — a row inside the date's window that is not yet settled is the only row the
 * read looks at, so `IN_WINDOW` and `NOT_SETTLED` are the window's own facts rather than reasons a
 * screen reports (`spendle.bills.api.facts`).
 */
export const CONDITION_WORDS: Record<Condition, string> = {
  SAME_ACCOUNT: "different account",
  WITHIN_TOLERANCE: "amount is out",
  MATCH_TEXT: "name doesn't match",
  IN_WINDOW: "outside the date's window",
  NOT_SETTLED: "already pays another date",
  COUNTED_IN_REPORTS: "marked leave out of reports",
};

/** The word a fact is said in, or the fact itself when this screen has no word for it (`SPD-R34`). */
function word(words: Record<string, string>, value: string): string {
  return words[value] ?? value;
}

export const kindWords = (kind: BillKind): string => word(KIND_WORDS, kind);
export const billStateWords = (state: BillState): string => word(BILL_STATE_WORDS, state);

/**
 * The reason one payment near a date did not pay it.
 *
 * `MATCH_TEXT` is the only one of the four that is about a fact a member knows: the approved
 * `link.html` draws "name doesn't match NETFLIX", naming the bill's own payment name rather than the
 * word "text", so the bill's match text is passed in and named.
 */
export function conditionWords(condition: Condition, matchText: string): string {
  if (condition === "MATCH_TEXT") {
    return `name doesn't match ${matchText}`;
  }
  return word(CONDITION_WORDS, condition);
}

/** The ordinal a member writes: the 1st, the 2nd, the 3rd, the 22nd, the 31st. */
export function ordinal(day: number): string {
  const lastTwo = day % 100;
  if (lastTwo >= 11 && lastTwo <= 13) {
    return `${String(day)}th`;
  }
  switch (day % 10) {
    case 1:
      return `${String(day)}st`;
    case 2:
      return `${String(day)}nd`;
    case 3:
      return `${String(day)}rd`;
    default:
      return `${String(day)}th`;
  }
}

/** The day of a calendar date, in UTC, so no reader's zone can move it (`SPD-R04`). */
function dayOf(dueDate: string): number | null {
  const parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dueDate);
  return parts === null ? null : Number(parts[3]);
}

/** The day of the week a calendar date falls on, in UTC (`BIL-R03`'s weekly group). */
function weekdayName(dueDate: string): string {
  const parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dueDate);
  if (parts === null) {
    return "";
  }
  const at = Date.UTC(Number(parts[1]), Number(parts[2]) - 1, Number(parts[3]));
  return new Intl.DateTimeFormat("en-GB", { weekday: "long", timeZone: "UTC" }).format(new Date(at));
}

/**
 * `BIL-R03`: a cadence with the day it keeps, as the mocks write it.
 *
 * A `null` cadence is `BIL-R13`'s one-off, which carries exactly one date and no cadence at all; a
 * weekly or fortnightly cadence keeps no day of the month, so none is named for it.
 */
export function cadenceWords(cadence: Cadence | null, day: number | null): string {
  switch (cadence) {
    case null:
      return "Once";
    case "WEEKLY":
      return "Weekly";
    case "FORTNIGHTLY":
      return "Every 2 weeks";
    case "MONTHLY":
      return day === null ? "Monthly" : `Monthly on the ${ordinal(day)}`;
    case "QUARTERLY":
      return day === null ? "Quarterly" : `Quarterly on the ${ordinal(day)}`;
    case "ANNUAL":
      return day === null ? "Yearly" : `Yearly on the ${ordinal(day)}`;
  }
}

/**
 * `BIL-R03`: the same cadence in the middle of a sentence, as the approved `confirm.html` writes it.
 *
 * The confirm sheet introduces a suggestion rather than filling a column — "3 payments of −$13.99
 * from Rewards Card, every month on the 9th" — so the cadence is said in lower case and in words
 * there, and this is the one place that sentence is composed.
 */
export function cadenceInASentence(cadence: Cadence | null, day: number | null): string {
  const kept = day === null ? "" : ` on the ${ordinal(day)}`;
  switch (cadence) {
    case null:
      return "once";
    case "WEEKLY":
      return "every week";
    case "FORTNIGHTLY":
      return "every 2 weeks";
    case "MONTHLY":
      return `every month${kept}`;
    case "QUARTERLY":
      return `every 3 months${kept}`;
    case "ANNUAL":
      return `every year${kept}`;
  }
}

/** A bill's cadence as its own screen reads it, keeping the day its next date falls on. */
export function billCadenceWords(bill: BillFacts): string {
  if (bill.cadence === "WEEKLY") {
    return `Weekly, ${weekdayName(bill.next_due_date)}s`;
  }
  return cadenceWords(bill.cadence, dayOf(bill.next_due_date));
}

/**
 * `BIL-R23`: the tolerance drawn as the two amounts it means (`docs/mocks/phase-05-bills/README.md`,
 * decision 11), because the amount is what a member weighs. A tolerance of zero per cent is
 * `BIL-R23`'s exact match, which is the same field's other value rather than a second control.
 *
 * The two bounds carry the amount's own sign, so a bill of `-$15.99` at 10% reads
 * `-$14.39 to -$17.59`, which is what the approved `bill.html` draws; the exact one names the single
 * amount it allows rather than repeating the word "only".
 */
export function toleranceWords(expectedMinor: number, percent: number): string {
  if (percent === 0) {
    return `Exact amount only — ${money(expectedMinor, "USD")}`;
  }
  const direction = expectedMinor < 0 ? -1 : 1;
  const magnitude = Math.abs(expectedMinor);
  const room = Math.round((magnitude * percent) / 100);
  const low = money(direction * (magnitude - room), "USD");
  const high = money(direction * (magnitude + room), "USD");
  return `${String(percent)}% — ${low} to ${high}`;
}

/**
 * `SPD-R05`: the calendar day an instant falls on, in the household's zone, as the mocks write a
 * window's own date ("14 Apr 2027"). A dismissal's window is stored as an instant and read as the
 * date it comes off on, which is what a member deciding whether to restore it is deciding about.
 */
export function dayWords(instant: string, timeZone: string): string {
  const when = new Date(instant);
  if (Number.isNaN(when.getTime())) {
    return instant;
  }
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone,
  }).format(when);
}
