/**
 * The Spends & Forecast chart: six months of actual spending beside the forecast's own months.
 *
 * `docs/mocks/phase-08-dashboard/dashboard.html` is the reference. `DSH-R16` makes the history the six
 * months before the month shown, drawn as actual spending, and the forecast's own months beside them,
 * each split into what has been spent, what a bill commits and what the household's history projects
 * — and `DSH-R17` and `DSH-R18` make the chart state its unit and its range, name every series in its
 * legend, draw a projection with a different shape as well as a different colour, and offer every
 * figure it draws as text. The hatch is `components/ui/chart`'s, so the forecast's own chart draws the
 * same projection the same way.
 *
 * **A month the household has already lived is still drawn as an actual, and the chart still shows
 * the forecast's months** (`DSH-R02`): the history window moves with the month shown, which is what
 * lets a past month be looked at without presenting it as a forecast (`SPD-R22`).
 */
import type { JSX } from "react";

import type { ChartFacts } from "../../lib/api/dashboard";
import {
  AxisColumn,
  HATCH,
  Legend,
  LegendItem,
  LegendSwatch,
  niceTop,
  shareOf,
} from "../../components/ui/chart";
import { magnitudeWords, monthWords, nothingYetWords, shortMonthWords } from "./wording";

/** The height of the plot itself, so a bar's height means the figure and nothing else. */
export const PLOT = "16rem";

/**
 * The room kept above the scale for the total each bar carries, and the same room the axis keeps at
 * its top so its highest label stays level with the tallest bar.
 *
 * `niceTop` returns the smallest round number at or above the tallest total, so the tallest bar can
 * fill nearly the whole plot. Each figure is drawn just above its own bar, inside this band, rather
 * than above the plot, where it would land on the panel's heading. It is room for the figure (one
 * line, `1rem`) and the gap under it and over the outline of the month shown (`0.5rem`). `pt-6` is
 * this amount in Tailwind's spacing scale.
 */
const LABEL_ROOM = "1.5rem";
const LABEL_ROOM_CLASS = "pt-6";

/** One bar: the month it is, the three kinds it is made of, and their total. */
type Bar = { month: string; actual: number; committed: number; projected: number; total: number };

function aBar(month: string, actual: number, committed: number, projected: number): Bar {
  return { month, actual, committed, projected, total: actual + committed + projected };
}

/** `CAT-R34`, `FCT-R26`: the two halves of the chart as one row of bars, history first. */
function theBarsOf(figures: ChartFacts): Bar[] {
  const ofHistory = figures.history.map((one) =>
    aBar(one.month, Math.abs(one.spending_minor), 0, 0),
  );
  const ofForecast = figures.forecast.map((one) =>
    aBar(
      one.month,
      Math.abs(one.spending_actual_minor ?? 0),
      Math.abs(one.spending_committed_minor),
      Math.abs(one.spending_projected_minor),
    ),
  );
  return [...ofHistory, ...ofForecast];
}

export function SpendsChart({
  figures,
  hasNoData,
}: {
  figures: ChartFacts | null;
  hasNoData: boolean;
}): JSX.Element {
  if (figures === null || hasNoData) {
    return <p className="m-0 text-sm text-text-muted">{nothingYetWords("chart")}</p>;
  }
  const bars = theBarsOf(figures);
  const top = niceTop(Math.max(...bars.map((one) => one.total), 1));
  const monthsOfHistory = figures.history.length;
  const began = bars[0];
  const ends = bars[bars.length - 1];
  const covered =
    began === undefined || ends === undefined
      ? "no month"
      : `${monthWords(began.month)} to ${monthWords(ends.month)}`;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex gap-3">
        <AxisColumn top={top} height={PLOT} label={magnitudeWords} className={LABEL_ROOM_CLASS} />
        <div className="min-w-0 flex-1">
          <div
            className="flex items-stretch gap-2 border-b border-line-strong"
            style={{ height: PLOT, paddingTop: LABEL_ROOM }}
            role="img"
            aria-label={`Spending by month, ${covered}. The first ${String(monthsOfHistory)} months are what was spent; the rest are estimates, each split into spent, bills due and estimated.`}
          >
            {bars.map((one) => (
              <div key={one.month} className="flex flex-1 flex-col justify-end">
                <div className="relative flex flex-col" style={{ height: shareOf(one.total, top) }}>
                  <span className="money absolute inset-x-0 bottom-full mb-2 text-center text-xs font-semibold">
                    {magnitudeWords(one.total)}
                  </span>
                  {one.month === figures.month ? (
                    <span
                      className="pointer-events-none absolute -inset-x-1 -top-1 bottom-0 rounded border border-dashed border-accent-text"
                      aria-hidden="true"
                    />
                  ) : null}
                  <div className="flex flex-1 flex-col overflow-hidden rounded-t-sm">
                    {one.projected === 0 ? null : (
                      <div
                        style={{ height: shareOf(one.projected, one.total), ...HATCH }}
                        title={`Estimated ${magnitudeWords(one.projected)}`}
                      />
                    )}
                    {one.committed === 0 ? null : (
                      <div
                        className="bg-chart-1"
                        style={{ height: shareOf(one.committed, one.total) }}
                        title={`Bills due ${magnitudeWords(one.committed)}`}
                      />
                    )}
                    {one.actual === 0 ? null : (
                      <div
                        className="bg-chart-2"
                        style={{ height: shareOf(one.actual, one.total) }}
                        title={`Spent ${magnitudeWords(one.actual)}`}
                      />
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
          <div className="flex gap-2 pt-2" aria-hidden="true">
            {bars.map((one) => (
              <span key={one.month} className="flex-1 text-center text-xs">
                {shortMonthWords(one.month)}
              </span>
            ))}
          </div>
        </div>
      </div>

      <Legend note={`US dollars, $0 to ${magnitudeWords(top)}`}>
        {/* `DSH-R18`: each series named in a word, and the estimate hatched in the swatch as on the
            bars, so the legend reads without its colours. */}
        <LegendItem swatch={<LegendSwatch className="border-chart-2 bg-chart-2" />}>Spent</LegendItem>
        <LegendItem swatch={<LegendSwatch className="border-chart-1 bg-chart-1" />}>
          Bills due
        </LegendItem>
        <LegendItem swatch={<LegendSwatch className="border-chart-1" hatched />}>Estimated</LegendItem>
      </Legend>

      {/* `DSH-R18`: the series are named above, and every figure the chart draws is available as
          text, so the chart reads without colour and without the picture at all. */}
      <ul className="sr-only" aria-label="Every month the chart draws, as text">
        {bars.map((one) => (
          <li key={one.month}>{`${monthWords(one.month)}: ${magnitudeWords(one.total)}`}</li>
        ))}
      </ul>
    </div>
  );
}
