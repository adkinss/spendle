/**
 * The forecast's chart: one bar per period, each split into what has happened, what a bill commits
 * and what the household's history projects.
 *
 * `docs/mocks/phase-06-forecast/forecast.html` is the reference, and its three decisions are here.
 * The chart draws **spending only, as magnitude** (decision 2), because income is a figure of the
 * period table and a page of its own. The three kinds are told apart **by shape as well as by
 * colour** — actual solid cyan, committed solid violet, projected hatched — and named in the legend,
 * because `FCT` section 2 forbids the three being added together silently (decision 3, `SPD-R22`).
 * And the figure above a bar is **the three parts summed, and says so** (decision 4): the spec
 * returns the three kinds and the chart stacks them, so the total is drawn as a total.
 *
 * The scale is worked out from the figures the answer carried, and no requirement governs it: the
 * axis is the chart's own, and every figure in it is one of the answer's — including the month in
 * progress, which is outlined and whose days it has left are said beside it (`FCT-R02`).
 */
import type { JSX } from "react";

import type { PeriodFacts } from "../../lib/api/forecast";
import { figureOf, magnitudeOf, money, monthWords, shortMonthWords } from "./wording";

/** The height of the plot itself: the labels and the month names sit outside it, so the axis is true. */
const PLOT = "16rem";

/** The hatch a projected amount is drawn with, which is what tells it apart from the solid two. */
const HATCH = {
  backgroundColor: "var(--color-surface-high)",
  backgroundImage:
    "repeating-linear-gradient(45deg, var(--color-chart-1) 0, var(--color-chart-1) 3px, transparent 3px, transparent 8px)",
};

/** A round number at or above an amount, so the axis reads in round figures. */
function niceTop(amount: number): number {
  if (amount <= 0) {
    return 1;
  }
  const magnitude = 10 ** Math.floor(Math.log10(amount));
  for (const step of [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) {
    const candidate = step * magnitude;
    if (candidate >= amount) {
      return candidate;
    }
  }
  return 10 * magnitude;
}

/** One part's height as a share of the bar it is stacked in, so the stack always comes to the whole. */
function shareOf(part: number, whole: number): string {
  return `${String((part / whole) * 100)}%`;
}

export function SpendingChart({ periods }: { periods: PeriodFacts[] }): JSX.Element {
  const bars = periods.map((period) => {
    const actual = magnitudeOf(figureOf(period.spending, "ACTUAL"));
    const committed = magnitudeOf(figureOf(period.spending, "COMMITTED"));
    const projected = magnitudeOf(figureOf(period.spending, "PROJECTED"));
    return { period, actual, committed, projected, total: actual + committed + projected };
  });
  const top = niceTop(Math.max(...bars.map((one) => one.total), 1));
  const first = periods[0];
  const last = periods[periods.length - 1];
  const began = first === undefined ? "" : monthWords(first.month);
  const ends = last === undefined ? "" : monthWords(last.month);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex gap-3">
        <div
          className="money flex w-16 flex-col justify-between text-right text-xs text-text-muted"
          style={{ height: PLOT }}
          aria-hidden="true"
        >
          {[top, (top * 3) / 4, top / 2, top / 4, 0].map((line) => (
            <span key={line}>{money(line)}</span>
          ))}
        </div>
        <div className="min-w-0 flex-1">
          <div
            className="flex items-stretch gap-6 border-b border-line-strong"
            style={{ height: PLOT }}
            role="img"
            aria-label={`Spending for ${began} to ${ends}, each period split into actual, committed and projected amounts.`}
          >
            {bars.map((one) => (
              <div key={one.period.month} className="relative flex flex-1 flex-col justify-end">
                <span className="money absolute inset-x-0 -top-6 text-center text-sm font-semibold">
                  {money(one.total)}
                </span>
                {one.period.is_in_progress ? (
                  <span
                    className="pointer-events-none absolute -inset-x-1.5 -top-8 bottom-0 rounded border border-dashed border-accent-text"
                    aria-hidden="true"
                  />
                ) : null}
                <div
                  className="flex flex-col overflow-hidden rounded-t-sm"
                  style={{ height: shareOf(one.total, top) }}
                >
                  {one.projected === 0 ? null : (
                    <div
                      style={{ height: shareOf(one.projected, one.total), ...HATCH }}
                      title={`Projected ${money(one.projected)}`}
                    />
                  )}
                  {one.committed === 0 ? null : (
                    <div
                      className="bg-chart-1"
                      style={{ height: shareOf(one.committed, one.total) }}
                      title={`Committed ${money(one.committed)}`}
                    />
                  )}
                  {one.actual === 0 ? null : (
                    <div
                      className="bg-chart-2"
                      style={{ height: shareOf(one.actual, one.total) }}
                      title={`Actual ${money(one.actual)}`}
                    />
                  )}
                </div>
              </div>
            ))}
          </div>
          <div className="flex gap-6 pt-2" aria-hidden="true">
            {bars.map((one) => (
              <span key={one.period.month} className="flex-1 text-center text-xs">
                {shortMonthWords(one.period.month)}
              </span>
            ))}
          </div>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-6 border-t border-line pt-4 text-sm">
        <span className="inline-flex items-center gap-2">
          <span className="h-3 w-4 rounded-sm border border-chart-2 bg-chart-2" aria-hidden="true" />
          Actual — already spent
        </span>
        <span className="inline-flex items-center gap-2">
          <span className="h-3 w-4 rounded-sm border border-chart-1 bg-chart-1" aria-hidden="true" />
          Committed — a confirmed bill falls due
        </span>
        <span className="inline-flex items-center gap-2">
          <span className="h-3 w-4 rounded-sm border border-chart-1" style={HATCH} aria-hidden="true" />
          Projected — from your own history
        </span>
      </div>
    </div>
  );
}
