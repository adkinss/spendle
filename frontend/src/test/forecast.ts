/**
 * A forecast, as the API answers one, for the forecast screens' tests to read.
 *
 * One object and five test files draw from it — the page and the four screens that take a figure of
 * it apart — so its shape is built once here rather than five times, which is the same reason
 * `spendle.forecast.api.facts` builds one answer for every caller. The household is the phase's own:
 * a clock of 15 November 2026, the zone `America/New_York`, four periods from November 2026, and
 * August to October 2026 as the three complete months behind them.
 *
 * **The figures are internally consistent**, because the tests read them as an answer rather than as
 * a fixture: a period's committed figure is the sum of the occurrences it carries (`FCT-R13`), its
 * projected figure is the sum of the per-category rows a screen draws (`FCT-R21`), and the basis
 * statement's own numbers are that period's. Housing projects nothing, because its whole average is
 * the committed rent — the category the approved `projected.html` leaves out rather than drawing as
 * a row of noughts (`FCT-R17`).
 */
import type {
  CategoryProjectionFacts,
  CommittedOccurrenceFacts,
  FigureFacts,
  ForecastFacts,
  PeriodFacts,
} from "../lib/api/forecast";

const READ_AT = "2026-11-15T00:00:00+00:00";
const THE_MONTHS = ["2026-11", "2026-12", "2027-01", "2027-02"];
const MONTHS_AVERAGED = ["2026-08", "2026-09", "2026-10"];

const THE_BILLS = [
  { description: "RENT — Northfield Property", amount: -160000 },
  { description: "NETFLIX", amount: -1599 },
  { description: "BROADBAND — Fibre Net", amount: -6450 },
  { description: "PHONE — Cellu", amount: -3800 },
];

function theOccurrencesOf(month: string): CommittedOccurrenceFacts[] {
  const days = ["01", "20", "22", "25"];
  return THE_BILLS.map((bill, at) => ({
    bill_id: `b-${String(at + 1)}`,
    description: bill.description,
    category_id: null,
    occurrence_id: `o-${month}-${String(at + 1)}`,
    due_date: `${month}-${days[at] ?? "01"}`,
    amount_minor: bill.amount,
  }));
}

function aFigure(kind: FigureFacts["kind"], amountMinor: number): FigureFacts {
  return { kind, amount_minor: amountMinor };
}

function aRow(
  categoryId: string,
  name: string,
  averageMinor: number,
  committedMinor: number,
  amountMinor: number,
): CategoryProjectionFacts {
  return {
    category_id: categoryId,
    name,
    average_minor: averageMinor,
    committed_minor: committedMinor,
    amount_minor: amountMinor,
  };
}

/** `CAT-R03`: the household's own set, of which one category projects nothing at all (`FCT-R17`). */
function theSpendingOf(month: string): CategoryProjectionFacts[] {
  const inProgress = month === "2026-11";
  return [
    aRow("c-groceries", "Groceries", -33000, 0, inProgress ? -17600 : -33000),
    aRow("c-subscriptions", "Subscriptions", -9599, -1599, inProgress ? -4276 : -8000),
    aRow("c-housing", "Housing", -160000, -160000, 0),
  ];
}

function theIncomeOf(month: string): CategoryProjectionFacts[] {
  const inProgress = month === "2026-11";
  return [
    aRow("c-salary", "Salary", 525000, 0, inProgress ? 280000 : 525000),
    aRow("c-interest", "Interest", 3000, 0, inProgress ? 1600 : 3000),
  ];
}

/** One period of the horizon: its days, its five figures, and the evidence behind two of them. */
function aPeriod(month: string): PeriodFacts {
  const inProgress = month === "2026-11";
  return {
    month,
    is_in_progress: inProgress,
    days_elapsed: inProgress ? 14 : 0,
    days_remaining: inProgress ? 16 : month === "2027-02" ? 28 : 31,
    income: inProgress
      ? [aFigure("ACTUAL", 0), aFigure("PROJECTED", 281600)]
      : [aFigure("PROJECTED", 528000)],
    spending: inProgress
      ? [
          aFigure("ACTUAL", -81247),
          aFigure("COMMITTED", -171849),
          aFigure("PROJECTED", -21876),
        ]
      : [aFigure("COMMITTED", -171849), aFigure("PROJECTED", -41000)],
    committed_occurrences: theOccurrencesOf(month),
    months_averaged: MONTHS_AVERAGED,
    projected_spending: theSpendingOf(month),
    projected_income: theIncomeOf(month),
  };
}

/** `FCT-R26`: one whole answer, with whatever a test changes about it. */
export function aForecast(over: Partial<ForecastFacts> = {}): ForecastFacts {
  return {
    reference_month: "2026-11",
    months: THE_MONTHS,
    time_zone: "America/New_York",
    currency: "USD",
    periods: THE_MONTHS.map(aPeriod),
    basis: {
      statement:
        "4 bills are due this month (-$1,718.49). Other spending averages -$410.00 a month across 2 categories, over the last 3 months (August to October 2026). Income is estimated from the same months.",
      bills_counted: 4,
      committed_total_minor: -171849,
      months_averaged: MONTHS_AVERAGED,
      categories_counted: 2,
      projected_total_minor: -41000,
    },
    freshness: {
      last_successful_sync_at: "2026-11-14T04:00:00+00:00",
      read_at: READ_AT,
      age_seconds: 72000,
      has_never_succeeded: false,
      next_sync_at: "2026-11-15T11:00:00+00:00",
      seconds_until_next_sync: 39600,
    },
    ...over,
  };
}

/**
 * `FCT-S22`: two complete months of history, and a sync that has never succeeded.
 *
 * Every projected figure is nought, because there is no history behind the household to model one
 * from (`FCT-R18`) — and the answer says so rather than leaving a reader to infer it from a table of
 * noughts, which is what the approved `states.html` draws.
 */
export function withoutHistory(): ForecastFacts {
  const held = aForecast();
  return {
    ...held,
    periods: held.periods.map((period) => ({
      ...period,
      months_averaged: ["2026-09", "2026-10"],
      projected_spending: theSpendingOf(period.month).map((one) => ({
        ...one,
        committed_minor: 0,
        amount_minor: 0,
      })),
      projected_income: theIncomeOf(period.month).map((one) => ({ ...one, amount_minor: 0 })),
      spending: period.spending.map((one) =>
        one.kind === "PROJECTED" ? { ...one, amount_minor: 0 } : one,
      ),
      income: period.income.map((one) =>
        one.kind === "PROJECTED" ? { ...one, amount_minor: 0 } : one,
      ),
    })),
    basis: {
      statement:
        "4 bills are due this month (-$1,718.49). Nothing else was spent over the last 2 months (September and October 2026), so no other spending is estimated. Income is estimated from the same months.",
      bills_counted: 4,
      committed_total_minor: -171849,
      months_averaged: ["2026-09", "2026-10"],
      categories_counted: 0,
      projected_total_minor: 0,
    },
    freshness: {
      last_successful_sync_at: null,
      read_at: READ_AT,
      age_seconds: null,
      has_never_succeeded: true,
      next_sync_at: null,
      seconds_until_next_sync: null,
    },
  };
}
