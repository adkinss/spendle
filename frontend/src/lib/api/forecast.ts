/**
 * The forecast area's calls, one function per route of `006-forecast.md`.
 *
 * One route and one function: `GET /api/forecast` is the whole answer (`FCT-R26`), and every screen
 * of this phase — the Forecast page and the four screens that take a figure of it apart — reads it
 * through here and never through `fetch`. The route takes no parameter, because a forecast is about
 * now and the three months after it (`FCT-R05`) and the month is the clock's (`FCT-R03`).
 *
 * Three of the answer's facts matter to a screen. A figure crosses with **the kind of figure it is**
 * (`SPD-R22`), and a month that has not begun has no `ACTUAL` figure at all rather than a nought —
 * which is why `figureOf` answers nothing, and why a screen draws the approved `periods.html`'s em
 * dash (`SPD-R25`). The **evidence** for a committed figure and the per-category figures behind a
 * projected total cross *inside* the period they belong to (`FCT-R13`, `FCT-R21`), so a screen takes
 * a figure apart without a second request and cannot show a total whose rows are elsewhere. And the
 * **freshness** is the answer's own (`FCT-R30`): when it was taken, when the last successful sync
 * was, and the age between them.
 */
import { apiRequest } from "./client";

export type FigureKind = "ACTUAL" | "COMMITTED" | "PROJECTED";

/** `SPD-R22`, `FCT-R26`: one figure, with the kind of figure it is. */
export type FigureFacts = { kind: FigureKind; amount_minor: number };

/** `FCT-R13`: one date a committed figure is the sum of, and the bill that holds it. */
export type CommittedOccurrenceFacts = {
  bill_id: string;
  description: string;
  category_id: string | null;
  occurrence_id: string;
  due_date: string;
  amount_minor: number;
};

/** `FCT-R15`, `FCT-R21`: one category's modelled amount, and the two figures behind it. */
export type CategoryProjectionFacts = {
  category_id: string;
  name: string;
  average_minor: number;
  committed_minor: number;
  amount_minor: number;
};

/** `FCT-R01`, `FCT-R26`: one month of the horizon, and everything it is made of. */
export type PeriodFacts = {
  month: string;
  is_in_progress: boolean;
  days_elapsed: number;
  days_remaining: number;
  income: FigureFacts[];
  spending: FigureFacts[];
  committed_occurrences: CommittedOccurrenceFacts[];
  months_averaged: string[];
  projected_spending: CategoryProjectionFacts[];
  projected_income: CategoryProjectionFacts[];
};

/** `FCT-R28`, `FCT-R29`: what the forecast says about itself, and the figures it names. */
export type BasisFacts = {
  statement: string;
  bills_counted: number;
  committed_total_minor: number;
  months_averaged: string[];
  categories_counted: number;
  projected_total_minor: number;
};

/**
 * `FCT-R30`: when the synced data was last written, how long ago this answer was taken, and when
 * the daily sync is next scheduled — both of the last two nothing when no connection can sync.
 */
export type FreshnessFacts = {
  last_successful_sync_at: string | null;
  read_at: string;
  age_seconds: number | null;
  has_never_succeeded: boolean;
  next_sync_at: string | null;
  seconds_until_next_sync: number | null;
};

/** `FCT-R01`, `FCT-R26`: the whole answer, as the one shape every caller is told in. */
export type ForecastFacts = {
  reference_month: string;
  months: string[];
  time_zone: string;
  currency: string;
  periods: PeriodFacts[];
  basis: BasisFacts;
  freshness: FreshnessFacts;
};

/** `FCT-R31`: the one computation, read by the Forecast page and by the dashboard's panels alike. */
export const readForecast = (): Promise<ForecastFacts> => apiRequest("forecast");
