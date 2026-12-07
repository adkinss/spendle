/**
 * The dashboard's calls, one function per route of `008-dashboard.md`.
 *
 * Eight reads and no writes: the seven panel routes of decision **D17** — one per panel, each
 * answering the same wrapper (`DSH-R04`) — and the month control's own address (`DSH-R01`,
 * `DSH-R02`), which is a fact about the household's calendar rather than a figure a panel holds. One
 * route each is what lets a panel load, fail and time out on its own (`DSH-S06`, `DSH-S07`): this
 * module never gathers the seven into one request, because a screen that did could not show one
 * panel's error beside another's figure.
 *
 * **A panel that has not answered in ten seconds gives up.** `DSH-R06` bounds the loading state at
 * ten seconds, so `readPanel` races the request against that bound and throws `PanelGaveUp` when it
 * wins — a failure the screen says in its own words rather than drawing a nought (`SPD-R25`). The
 * bound is the requirement's own and nothing else reads it.
 *
 * **`over_usual` is the one fact a panel is told.** The mark the approved screen draws against a
 * category above the household's usual (`DSH-R10`, `DSH-R20`) is `INS-R17`'s rule, decided by the
 * insights area and carried on the panel's own route, so no screen ever computes a baseline itself.
 * And **a month is the only thing a request may name** (`DSH-R01`): the five panels that can be
 * about a month take `?month=2026-11`, and the two that are about now take nothing.
 */
import { apiRequest } from "./client";

/** `D17`, `DSH-R04`: the seven panels, named as their routes are. */
export type PanelName =
  | "income"
  | "spend"
  | "cashflow"
  | "balance"
  | "chart"
  | "bills"
  | "categories";

/** The seven, in the order the approved screen draws them. */
export const THE_SEVEN_PANELS: readonly PanelName[] = [
  "income",
  "spend",
  "cashflow",
  "balance",
  "chart",
  "bills",
  "categories",
];

/** `DSH-R02`, `DSH-S03`: what kind of figure a tile carries, or nothing on the four that are no tile. */
export type FigureKind = "ACTUAL" | "ACTUAL_COMMITTED_PROJECTED" | "PROJECTION";

/** `DSH-R12`: why a panel's figures are incomplete for this viewer. */
export type PartialReason = "TOO_LITTLE_HISTORY" | "A_SOURCE_STOPPED_REPORTING";

/** `DSH-R22`: why a panel's figures are stale, or nothing when they are not. */
export type StaleReason = "NEVER_SYNCED" | "SYNC_IS_OLD" | "WAITING_FOR_THE_OWNER";

/** `DSH-R03`, `SPD-R24`: when the synced data was last written, and how long ago. */
export type FreshnessFacts = {
  last_successful_sync_at: string | null;
  read_at: string;
  age_seconds: number | null;
  has_never_succeeded: boolean;
  states_that_cannot_refresh: string[];
};

/** `CAT-R29`, `CAT-R32`: one month's two sides, the net over them, and the rows they cover. */
export type MonthTotalsFacts = {
  month: string;
  counted: number;
  spending_minor: number;
  income_minor: number;
  net_minor: number;
  /** `CAT-R33`, `DSH-R13`: money in with no category, which is in neither side and not in the net. */
  uncategorized_income_minor: number;
};

/** `CAT-R29`: one category's figure for a month. */
export type CategoryAmountFacts = {
  category_id: string;
  name: string;
  amount_minor: number;
};

/** `CAT-R29`, `CAT-R33`: one month taken apart, largest first, uncategorized its own figure. */
export type MonthCategoriesFacts = {
  month: string;
  counted: number;
  spending: CategoryAmountFacts[];
  income: CategoryAmountFacts[];
  uncategorized_minor: number;
};

/** `FCT-R26`: one month of the horizon, with the five figures it is made of, each absent or whole. */
export type MonthFiguresFacts = {
  month: string;
  income_actual_minor: number | null;
  income_projected_minor: number;
  spending_actual_minor: number | null;
  spending_committed_minor: number;
  spending_projected_minor: number;
  has_enough_history_to_project_from: boolean;
};

/** `FCT-R34`: one day of a running balance. */
export type DayBalanceFacts = { on: string; balance_minor: number };

/** `DSH-R24`, `DSH-R25`: the pay period in progress, its low point and the account it is over. */
export type CashFlowFacts = {
  has_a_pay_schedule: boolean;
  period_first_day: string | null;
  period_last_day: string | null;
  next_pay_day: string | null;
  low_point_on: string | null;
  low_point_minor: number | null;
  is_shortfall: boolean;
  account_id: string | null;
  account_name: string | null;
  balance_it_starts_from_minor: number | null;
  has_enough_history_to_project_from: boolean;
  bills_without_an_account: number;
};

/** `DSH-R27`, `FCT-R34`: one account's running balance, day by day, with the span it covers. */
export type BalanceFacts = {
  account_id: string | null;
  account_name: string | null;
  starts_on: string | null;
  ends_on: string | null;
  days: DayBalanceFacts[];
  has_no_balance: boolean;
  has_a_pay_schedule: boolean;
  has_enough_history_to_project_from: boolean;
};

/** `DSH-R16`: the months of actual spending behind the shown one, and the forecast's own. */
export type ChartFacts = {
  month: string;
  history: MonthTotalsFacts[];
  forecast: MonthFiguresFacts[];
};

/** `BIL-R33`, `DSH-R19`: one date in the next thirty days, with its state and the bill's account. */
export type UpcomingBillFacts = {
  bill_id: string;
  description: string;
  occurrence_id: string;
  due_date: string;
  amount_minor: number;
  state: string;
  state_text: string;
  account_id: string | null;
};

/** `DSH-R19`: the next thirty days, in date order. */
export type UpcomingFacts = { bills: UpcomingBillFacts[] };

/** `DSH-R13`, `DSH-S14`: the month before, its income, this month's change and its per-cent. */
export type ComparisonFacts = {
  month: string;
  income_minor: number;
  change_minor: number;
  in_tenths_of_a_percent: number | null;
};

/** `DSH-R12`, `SYN-R45`: an account a stopped source left out, and when it last named it. */
export type StoppedReportingFacts = { account_id: string; last_reported_at: string };

/** `INS-R17`, `DSH-R10`: a category row past the household's own usual, with the baseline. */
export type AboveItsUsualFacts = {
  category_id: string;
  usual_minor: number;
  excess_minor: number;
  in_whole_percent: number;
};

/** `DSH-R04`: the figures a panel answers with, whichever of the seven shapes they are in. */
export type PanelFigureFacts =
  | MonthTotalsFacts
  | MonthCategoriesFacts
  | MonthFiguresFacts
  | CashFlowFacts
  | BalanceFacts
  | ChartFacts
  | UpcomingFacts;

/** `D17`, `DSH-R04`: the one wrapper every panel answers in. */
export type PanelFacts = {
  panel: PanelName;
  month: string | null;
  kind: FigureKind | null;
  sources: string[];
  figures: PanelFigureFacts;
  freshness: FreshnessFacts;
  stale: StaleReason | null;
  partial: PartialReason[];
  comparison: ComparisonFacts | null;
  stopped_reporting: StoppedReportingFacts[];
  over_usual: AboveItsUsualFacts[];
};

/** `DSH-R01`, `DSH-R02`: the month a screen is showing, and the thirteen it may show. */
export type MonthControlFacts = { selected: string; current: string; offered: string[] };

/** `DSH-R06`: the most a panel waits for its answer before it gives up, in milliseconds. */
export const PANEL_TIMEOUT_MS = 10_000;

/**
 * `DSH-R06`, `DSH-S07`: a panel that waited its ten seconds and stopped waiting.
 *
 * A failure of its own rather than the API's, and named as one, because the screen says the wait it
 * had (`DSH-R05` is about a panel that failed; this is about one that never answered at all).
 */
export class PanelGaveUp extends Error {
  constructor(name: PanelName) {
    super(`The ${name} panel waited ten seconds and then stopped waiting.`);
    this.name = "PanelGaveUp";
  }
}

/** `DSH-R01`: the month a screen is showing and the months it may show, or the current month's. */
export const readMonthControl = (month: string | null = null): Promise<MonthControlFacts> =>
  apiRequest(month === null ? "dashboard/months" : `dashboard/months?month=${month}`);

/** `DSH-R01`: one panel's figures, of the month a request named or of the one the household is in. */
export function readPanel(name: PanelName, month: string | null = null): Promise<PanelFacts> {
  const path =
    month === null ? `dashboard/panels/${name}` : `dashboard/panels/${name}?month=${month}`;
  return withTheTenSecondBound(name, apiRequest<PanelFacts>(path));
}

/**
 * `DSH-R06`: the read, or a give-up at the bound.
 *
 * The timer is the browser's own `setTimeout`, so the bound is the one a reader waits, and it is
 * cleared the moment the answer arrives — a panel that answers in two seconds leaves no timer behind.
 */
function withTheTenSecondBound<T>(name: PanelName, read: Promise<T>): Promise<T> {
  return new Promise<T>((answer, refuse) => {
    const tooLate = setTimeout(() => {
      refuse(new PanelGaveUp(name));
    }, PANEL_TIMEOUT_MS);
    read.then(
      (held) => {
        clearTimeout(tooLate);
        answer(held);
      },
      (failed: unknown) => {
        clearTimeout(tooLate);
        refuse(failed);
      },
    );
  });
}
