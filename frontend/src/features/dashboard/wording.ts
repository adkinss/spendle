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
import type { CashFlowFacts, PartialReason, PanelFacts, PanelName } from "../../lib/api/dashboard";
import { ageWords, moment, money, monthWords as monthWordsOf, postedWords } from "../forecast/wording";

/** `DSH-R28`, `DSH-R21`: the third tile with no pay to measure a period by, in the approved words. */
const NO_PAY_FOUND =
  "No regular pay found yet. Connect a bank or import a file, and this will show how low your balance gets before payday.";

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

/**
 * `DSH-R02`, `DSH-S03`, `DSH-S25`: what kind of figure a tile carries, beside its heading.
 *
 * The approved folder says it in two words a household reads without a glossary: a figure is
 * *actual* when it has happened, and an *estimate* when any of it is still to come — the spending
 * tile's bills and projection, and the cash flow's running balance (the amendment of 2026-12-07).
 */
const KIND_WORDS: Record<string, string> = {
  ACTUAL: "actual",
  ACTUAL_COMMITTED_PROJECTED: "estimate",
  PROJECTION: "estimate",
};

/** `DSH-R10`: the kind of figure a tile carries, in words, or nothing where it is no tile. */
export function kindWords(kind: string | null): string | null {
  return kind === null ? null : (KIND_WORDS[kind] ?? kind);
}

/**
 * `SPD-R08`, `DSH-R09`: an amount under a heading that already says it is money going out.
 *
 * The spending tile and its parts, the category rows and the bills are all headed as money going
 * out, so the minus would say twice what the heading says once. Money out is drawn without it and
 * money in keeps its plus, because a refund that outweighs a category's spending is still money
 * coming back (the amendment of 2026-12-07). The stored value keeps its sign (`SPD-R03`).
 */
export function spentWords(minorUnits: number): string {
  return minorUnits > 0 ? money(minorUnits) : magnitudeWords(minorUnits);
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

/**
 * `SPD-R05`: the day an instant falls on where the household is — "20 Oct 2026" — with no time.
 *
 * An account that stopped updating is named with the day, as the approved `stale.html` writes it;
 * the day is the household's own, so an instant late in the evening is not read as the next day.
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

/** `DSH-R01`, `DSH-R03`: the line under the page's title — the month, then the last sync and its age. */
export function headerWords(month: string | null, panel: PanelFacts | null, timeZone: string): string {
  const shown = `${month === null ? "This month" : monthWordsOf(month)} at a glance.`;
  return panel === null ? shown : `${shown} ${freshnessWords(panel, timeZone)}`;
}

/** `DSH-R03`: the last successful sync and its age, or that there has never been one. */
export function freshnessWords(panel: PanelFacts, timeZone: string): string {
  const freshness = panel.freshness;
  if (freshness.has_never_succeeded || freshness.last_successful_sync_at === null) {
    return "Nothing has synced from your bank yet.";
  }
  const at = moment(freshness.last_successful_sync_at, timeZone);
  const age =
    freshness.age_seconds === null ? "just now" : `${ageWords(freshness.age_seconds)} ago`;
  return `Last synced ${at} (${age}).`;
}

/**
 * `DSH-R22`, `DSH-R12`, `SPD-R24`: the one sentence a stale panel says, naming the sync it rests on.
 *
 * The approved `stale.html` table: a sync too old says so with its time, a connection waiting on
 * its owner says it needs attention, and a household that never synced says nothing came yet. The
 * connection's own state word is the Connections screen's, and is not repeated here.
 */
export function staleWords(panel: PanelFacts, timeZone: string): string | null {
  if (panel.stale === null) {
    return null;
  }
  const lastSync = panel.freshness.last_successful_sync_at;
  const at = lastSync === null ? null : moment(lastSync, timeZone);
  if (panel.stale === "NEVER_SYNCED" || at === null) {
    return "Nothing has synced from your bank yet.";
  }
  if (panel.stale === "WAITING_FOR_THE_OWNER") {
    return `Your bank connection needs attention, so this hasn't updated since ${at}.`;
  }
  return `Out of date: last synced ${at}. Anything since then is missing.`;
}

/** `DSH-R12`, `FCT-R18`, `SYN-R45`: the reasons a panel's figures are genuinely incomplete. */
const PARTIAL_WORDS: Record<PartialReason, string> = {
  TOO_LITTLE_HISTORY: "Based on less than 3 months of history.",
  A_SOURCE_STOPPED_REPORTING: "An account stopped updating, so some money may be missing.",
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
    const who = names.get(stopped.account_id) ?? "An account";
    const since = dayWords(stopped.last_reported_at, timeZone);
    return `${who} hasn't updated since ${since}, so some money may be missing.`;
  });
}

/** `DSH-R21`, `SPD-R25`: what a panel says when the household has nothing to show yet. */
const NOTHING_YET_WORDS: Record<PanelName, string> = {
  income: "Add an account or connect a bank to see this month's income.",
  spend: "Connect a bank or import a file to see this month's spending.",
  cashflow: NO_PAY_FOUND,
  balance: "Add an account to see its balance day by day.",
  chart: "Import a file or connect a bank to see your spending month by month.",
  bills: "Add a bill on the Bills page to see what's coming up.",
  categories: "Add an account or import a file to see where this month's money went.",
};

/** `DSH-R21`: the way out of a panel that has nothing to show, rather than a nought. */
export function nothingYetWords(name: PanelName): string {
  return NOTHING_YET_WORDS[name];
}

/** `DSH-R19`, `DSH-S20`: a panel with nothing due says so rather than drawing an empty box. */
export const NOTHING_DUE = "Nothing is due in the next 30 days.";

/** `DSH-R13`, `CAT-R33`: the money that came in with no category, named on the income tile. */
export function uncategorizedIncomeWords(minorUnits: number): string {
  return `${money(minorUnits)} more came in without a category.`;
}

/** `DSH-R20`, `INS-R17`: how much more a category has spent than usual, on one line. */
export function moreThanUsualWords(excessMinor: number): string {
  return `${magnitudeWords(excessMinor)} more than usual`;
}

/** `DSH-R27`, `FCT-R05`: the running balance for a month already lived, which has no line. */
export const NO_LINE_FOR_A_PAST_MONTH =
  "The estimate starts today, so there's nothing to show for a past month.";

/** `DSH-R19`, `BIL-R33`: one entry's state, its date and its account, as the one line it is drawn on. */
export function billWords(
  stateText: string,
  dueDate: string,
  accountId: string | null,
  names: ReadonlyMap<string, string>,
): string {
  const account = accountId === null ? undefined : names.get(accountId);
  return [stateText, postedWords(dueDate), account]
    .filter((one) => one !== undefined && one !== "")
    .join(" · ");
}

/**
 * `DSH-R24`, `DSH-R25`, `DSH-R28`: the line under the cash-flow figure, in the approved words.
 *
 * "Lowest on 24 Nov 2026, before your pay on 25 Nov 2026. Everyday Checking, $402.30 today." The
 * low point's day, the pay it comes before and the account the line is drawn on, with the balance
 * it starts from; the period's own first and last day are what those two dates already say.
 */
export function cashFlowWords(figures: CashFlowFacts): string {
  if (!figures.has_a_pay_schedule) {
    return NO_PAY_FOUND;
  }
  const on = figures.low_point_on === null ? null : `Lowest on ${postedWords(figures.low_point_on)}`;
  const pay =
    figures.next_pay_day === null ? null : `before your pay on ${postedWords(figures.next_pay_day)}`;
  const low = [on, pay].filter((one) => one !== null).join(", ");
  const account =
    figures.account_name === null
      ? null
      : figures.balance_it_starts_from_minor === null
        ? `${figures.account_name}.`
        : `${figures.account_name}, ${money(figures.balance_it_starts_from_minor)} today.`;
  return [low === "" ? null : `${low}.`, account].filter((one) => one !== null).join(" ");
}
