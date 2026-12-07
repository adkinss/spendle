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
 *
 * Each bar carries its total above it, as the mock draws it. The plot keeps a band of room above its
 * scale for those figures (`LABEL_ROOM`), because a bar can come close to the top of the scale and a
 * figure drawn above the plot would land on the heading over it.
 */
import type { JSX } from "react";

import type { PeriodFacts } from "../../lib/api/forecast";
import {
  AxisColumn,
  HATCH,
  Legend,
  LegendItem,
  LegendSwatch,
  niceTop,
} from "../../components/ui/chart";
import { figureOf, magnitudeOf, money, monthWords, shortMonthWords } from "./wording";

/** The height of the plot itself: the labels and the month names sit outside it, so the axis is true. */
const PLOT = "16rem";

/**
 * The room kept above the scale for the total each bar carries, and the same room the axis keeps at
 * its top so its highest label stays level with the tallest bar.
 *
 * A bar can reach almost the whole plot: `niceTop` returns the smallest round number at or above the
 * tallest total, so a month of `$493.01` against a top of `$500.00` is a bar of nearly the whole
 * height. The figure is drawn above its own bar, inside this band, rather than above the plot where it
 * would land on the heading over the chart. It is room for the figure (one line, `1.25rem`) and the gap
 * under it and over the in-progress outline beside it (`0.5rem`), so nothing is drawn over anything
 * else. `pt-8` is this amount in Tailwind's spacing scale.
 */
const LABEL_ROOM = "2rem";
const LABEL_ROOM_CLASS = "pt-8";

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
        <AxisColumn top={top} height={PLOT} label={money} className={LABEL_ROOM_CLASS} />
        <div className="min-w-0 flex-1">
          <div
            className="flex items-stretch gap-6 border-b border-line-strong"
            style={{ height: PLOT, paddingTop: LABEL_ROOM }}
            role="img"
            aria-label={`Spending for ${began} to ${ends}, each period split into actual, committed and projected amounts.`}
          >
            {bars.map((one) => (
              <div key={one.period.month} className="flex flex-1 flex-col justify-end">
                <div className="relative flex flex-col" style={{ height: shareOf(one.total, top) }}>
                  <span className="money absolute inset-x-0 bottom-full mb-2 text-center text-sm font-semibold">
                    {money(one.total)}
                  </span>
                  {one.period.is_in_progress ? (
                    <span
                      className="pointer-events-none absolute -inset-x-1.5 -top-1 bottom-0 rounded border border-dashed border-accent-text"
                      aria-hidden="true"
                    />
                  ) : null}
                  <div className="flex flex-1 flex-col overflow-hidden rounded-t-sm">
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
      <Legend>
        <LegendItem swatch={<LegendSwatch className="border-chart-2 bg-chart-2" />}>
          Actual — already spent
        </LegendItem>
        <LegendItem swatch={<LegendSwatch className="border-chart-1 bg-chart-1" />}>
          Committed — a confirmed bill falls due
        </LegendItem>
        <LegendItem swatch={<LegendSwatch className="border-chart-1" hatched />}>
          Projected — from your own history
        </LegendItem>
      </Legend>
    </div>
  );
}
