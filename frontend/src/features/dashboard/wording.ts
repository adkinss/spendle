/**
 * The dashboard's words: what a panel is called, what kind of figure it holds, and what it says when
 * it is stale, incomplete or has nothing to show yet.
 *
 * Four of these are the parent spec's rules rather than choices. Money is rendered with its symbol,
 * its separators, two decimals and an explicit sign (`SPD-R08`), which is the accounts area's `money`
 * and is imported rather than written twice; a date is a calendar day and an instant is written where
 * the household is (`SPD-R04`, `SPD-R05`); a month is written as a member writes it (`SPD-R06`); and
 * a state is always said in words as well as drawn, because a state is never carried by colour alone
 * (`SPD-R34`) — which is why a shortfall carries the word, why every state a panel can be in is
 * written out here, and why a panel with nothing to show says what to do next rather than `$0.00`
 * (`DSH-R10`, `DSH-R21`).
 *
 * **A past month renames two panels** (`DSH-R02`): with a month already lived selected the second
 * tile is headed **Spend** and the third **Net**, every figure is an actual, and no panel shows a
 * calendar month's net beside the third (`DSH-S03`, `DSH-S26`).
 */
import type {
  CashFlowFacts,
  PartialReason,
  PanelFacts,
  PanelName,
  StaleReason,
} from "../../lib/api/dashboard";
import { ageWords, moment } from "../forecast/wording";

// `SPD-R08`'s `money`, `SPD-R04`'s `postedWords` and the month helpers are the ones the money area and
// the forecast already draw with, imported rather than written a second time.
export { money, monthWords, moment, postedWords, shortMonthWords } from "../forecast/wording";

/** `DSH-R04`, `DSH-R20`: what each of the seven panels is headed. */
const TITLES: Record<PanelName, string> = {
  income: "Monthly Income",
  spend: "Forecasted Spend",
  cashflow: "Cash Flow",
  balance: "Running Balance",
  chart: "Spends & Forecast",
  bills: "Upcoming Bills",
  categories: "Categorized Spending",
};

/** `DSH-R02`, `DSH-S03`: the three tiles' headings once the month shown has already been lived. */
const TITLES_OF_A_MONTH_LIVED: Partial<Record<PanelName, string>> = {
  income: "Income",
  spend: "Spend",
  cashflow: "Net",
};

/** `DSH-R02`: what a panel is headed, for the month on the screen. */
export function titleOf(name: PanelName, monthHasBeenLived: boolean): string {
  return (monthHasBeenLived ? TITLES_OF_A_MONTH_LIVED[name] : undefined) ?? TITLES[name];
}

/** `DSH-R02`, `DSH-S03`, `DSH-S25`: what kind of figure a tile carries, under it. */
const KIND_WORDS: Record<string, string> = {
  ACTUAL: "actual",
  ACTUAL_COMMITTED_PROJECTED: "actual + committed + projected",
  PROJECTION: "projection",
};

/** `DSH-R10`: the kind of figure a tile carries, in words, or nothing where it is no tile. */
export function kindWords(kind: string | null): string | null {
  return kind === null ? null : (KIND_WORDS[kind] ?? kind);
}

/** `DSH-R13`, `SPD-R08`: a change as a share of the month before — one decimal, with its sign. */
export function percentWords(inTenthsOfAPercent: number): string {
  const percent = inTenthsOfAPercent / 10;
  return `${percent > 0 ? "+" : ""}${percent.toFixed(1)}%`;
}

/**
 * `DSH-R17`, `FCT-R34`: a size as a chart draws one — its symbol, its separators, two decimals and no
 * sign.
 *
 * `SPD-R08` makes an amount carry an explicit sign, and that sign belongs to money that moved; a
 * chart draws magnitudes, which have no direction to state. The approved folder draws both that way
 * (`dashboard.html`: the axis reads `$0` to `$4,800` and each bar's figure reads `$3,932.96`), and the
 * scale of a chart is a size rather than an amount anyone was paid or paid out.
 */
export function magnitudeWords(minorUnits: number): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    currencyDisplay: "narrowSymbol",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Math.abs(minorUnits) / 100);
}

/** `DSH-R03`: the last successful sync and its age, or that there has never been one. */
export function freshnessWords(panel: PanelFacts, timeZone: string): string {
  const freshness = panel.freshness;
  if (freshness.has_never_succeeded || freshness.last_successful_sync_at === null) {
    return "No sync has ever succeeded, so nothing here has come from a bank yet.";
  }
  const at = moment(freshness.last_successful_sync_at, timeZone);
  const age =
    freshness.age_seconds === null ? "just now" : `${ageWords(freshness.age_seconds)} ago`;
  return `Last successful sync ${at} — ${age}.`;
}

/** `DSH-R22`, `SPD-R24`: why a panel's figures are stale, said on the panel itself. */
const STALE_WORDS: Record<StaleReason, string> = {
  NEVER_SYNCED: "No sync has ever succeeded, so these figures rest on nothing from a bank yet.",
  SYNC_IS_OLD:
    "These figures are stale: the last successful sync was more than 48 hours before this read, so anything bought since then is not in them.",
  WAITING_FOR_THE_OWNER:
    "The connection is waiting on its owner, so nothing has refreshed since the last successful sync.",
};

/** `DSH-R22`, `DSH-R12`: the one sentence a stale panel says, naming the sync it rests on. */
export function staleWords(panel: PanelFacts, timeZone: string): string | null {
  if (panel.stale === null) {
    return null;
  }
  const said = STALE_WORDS[panel.stale] ?? panel.stale;
  const lastSync = panel.freshness.last_successful_sync_at;
  const states = panel.freshness.states_that_cannot_refresh.join(", ");
  const named = lastSync === null ? "" : ` The last successful sync was ${moment(lastSync, timeZone)}.`;
  const holding = states === "" ? "" : ` The connection is in state ${states}.`;
  return `${said}${named}${holding}`;
}

/** `DSH-R12`, `FCT-R18`, `SYN-R45`: the reasons a panel's figures are genuinely incomplete. */
const PARTIAL_WORDS: Record<PartialReason, string> = {
  TOO_LITTLE_HISTORY:
    "There is not yet three complete months to project from, so the projected part is not counted.",
  A_SOURCE_STOPPED_REPORTING:
    "An account the household syncs has stopped being reported, so what it holds is missing.",
};

/**
 * `DSH-R12`: why a panel is incomplete, on the panel itself and never about an account the viewer
 * may not read.
 *
 * A stopped account crosses as its id and the instant it was last named (`SYN-R45`), so the panel
 * names it where the screen has read that name from the accounts area, and says the same sentence
 * without a name where it has not. Nothing here can mention an account the viewer may not read,
 * because the fact arrived already scoped to them (`DSH-R11`, `SPD-R12`).
 */
export function partialWords(
  panel: PanelFacts,
  names: ReadonlyMap<string, string>,
  timeZone: string,
): string[] {
  return panel.partial.map((reason) => {
    if (reason !== "A_SOURCE_STOPPED_REPORTING") {
      return PARTIAL_WORDS[reason] ?? reason;
    }
    const stopped = panel.stopped_reporting[0];
    if (stopped === undefined) {
      return PARTIAL_WORDS.A_SOURCE_STOPPED_REPORTING;
    }
    const who = names.get(stopped.account_id) ?? "An account the household syncs";
    const since = moment(stopped.last_reported_at, timeZone);
    return `${who} has not been reported since ${since}, so what it holds is missing.`;
  });
}

/** `DSH-R21`, `SPD-R25`: what a panel says when the household has nothing to show yet. */
const NOTHING_YET_WORDS: Record<PanelName, string> = {
  income: "Add an account or connect a bank and this month's income will be totalled here.",
  spend:
    "Connect a bank or import a file and spending will be shown here, split into what has been spent, what a bill commits and what your history projects.",
  cashflow:
    "Import a file or connect an account. Then this panel will show the low point of the running balance over each pay period — no pay schedule can be read from this history yet, so none is invented for it.",
  balance: "Add an account and the balance it carries will be drawn here, day by day.",
  chart:
    "Import a file or connect a bank and six months of history will be drawn here beside the forecast.",
  bills: "Add a bill on the Bills screen and the ones falling due will be listed here.",
  categories:
    "Add an account or import a file and this month's spending will be shown category by category, largest first.",
};

/** `DSH-R21`: the way out of a panel that has nothing to show, rather than a nought. */
export function nothingYetWords(name: PanelName): string {
  return NOTHING_YET_WORDS[name];
}

/** `DSH-R19`, `DSH-S20`: a panel with nothing due says so rather than drawing an empty box. */
export const NOTHING_DUE = "Nothing is due in the next 30 days.";

/** `DSH-R19`, `BIL-R33`: one entry's state, its date and its account, as the one line it is drawn on. */
export function billWords(
  stateText: string,
  dueDate: string,
  accountId: string | null,
  names: ReadonlyMap<string, string>,
): string {
  const account = accountId === null ? undefined : names.get(accountId);
  return [stateText, dueDate, account].filter((one) => one !== undefined).join(" · ");
}

/** `DSH-R24`, `DSH-R25`: the period a cash-flow figure is over, its pay day and its account. */
export function cashFlowPeriodWords(figures: CashFlowFacts): string {
  if (!figures.has_a_pay_schedule) {
    return "No pay schedule can be read from this household's history yet.";
  }
  const first = figures.period_first_day;
  const last = figures.period_last_day;
  const over = first === null || last === null ? undefined : `pay period ${first} to ${last}`;
  const payDay = figures.next_pay_day === null ? undefined : `next pay ${figures.next_pay_day}`;
  const account = figures.account_name === null ? undefined : figures.account_name;
  return [over, payDay, account].filter((one) => one !== undefined).join(" · ");
}
