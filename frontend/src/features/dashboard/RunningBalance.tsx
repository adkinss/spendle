/**
 * The running balance: one account's line, a point a day, with its own axis and its own legend.
 *
 * `DSH-R27` gives the line a panel of its own, because a balance is not a magnitude of spending and
 * the two must not share one axis (`SPD-R22`, `FCT-R34`). Every point drawn is a day the forecast
 * returned, in the forecast's own order — nothing is interpolated, smoothed or recomputed here — and
 * nought is drawn as a dashed line rather than as a floor, because the point of the panel is what
 * falls under it (`FCT-R35`).
 *
 * **With a month already lived the panel draws no line at all** (`DSH-R27`, `FCT-R05`): a projection
 * begins today, and drawing history under it would be the reverse of what the forecast is for. It says
 * so instead, and still names the account whose line it would draw (`DSH-R25`).
 */
import type { JSX } from "react";

import type { BalanceFacts, DayBalanceFacts } from "../../lib/api/dashboard";
import { magnitudeWords, money, nothingYetWords, postedWords } from "./wording";

/** The plot's own coordinates: the viewBox the days are placed in, and the room their labels need. */
const WIDTH = 1000;
const HEIGHT = 240;
const LEFT = 90;

/** The y a balance sits at: the same scale for every day and for the nought line they are read against. */
function theY(balance: number, low: number, high: number): number {
  const span = high - low === 0 ? 1 : high - low;
  return HEIGHT - 20 - ((balance - low) / span) * (HEIGHT - 40);
}

/** Where one day sits on the plot: across by its place in the run, down by its balance. */
function placed(days: readonly DayBalanceFacts[], low: number, high: number): string {
  return days
    .map((one, index) => {
      const at = LEFT + (index / Math.max(days.length - 1, 1)) * (WIDTH - LEFT - 10);
      return `${at.toFixed(1)},${theY(one.balance_minor, low, high).toFixed(1)}`;
    })
    .join(" ");
}

export function RunningBalance({
  figures,
  hasNoData,
  monthHasBeenLived,
}: {
  figures: BalanceFacts | null;
  hasNoData: boolean;
  monthHasBeenLived: boolean;
}): JSX.Element {
  if (figures === null || hasNoData) {
    return <p className="m-0 text-sm text-text-muted">{nothingYetWords("balance")}</p>;
  }
  if (monthHasBeenLived) {
    return (
      <p className="m-0 text-sm text-text-muted">
        {`A projection begins today, so no line is drawn for ${figures.account_name ?? "this account"} here. The balance it starts from is in the account itself.`}
      </p>
    );
  }
  const days = figures.days;
  if (figures.has_no_balance || days.length === 0) {
    return <p className="m-0 text-sm text-text-muted">{nothingYetWords("balance")}</p>;
  }
  const balances = days.map((one) => one.balance_minor);
  const low = Math.min(...balances, 0);
  const high = Math.max(...balances, 0);
  const first = days[0];
  const last = days[days.length - 1];
  const span =
    first === undefined || last === undefined
      ? "no day"
      : `${postedWords(first.on)} to ${postedWords(last.on)}`;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex gap-3">
        <div
          className="money flex w-20 flex-col justify-between text-right text-xs text-text-muted"
          aria-hidden="true"
        >
          {/* The scale above nought is a size, and the figure below it is a signed amount: the two
              readings `DSH-R17` and `DSH-R27` are about. */}
          <span>{magnitudeWords(high)}</span>
          <span>{magnitudeWords(0)}</span>
          <span>{money(low)}</span>
        </div>
        <div className="min-w-0 flex-1">
          <svg
            viewBox={`0 0 ${String(WIDTH)} ${String(HEIGHT)}`}
            role="img"
            aria-label={`Running balance on ${figures.account_name ?? "one account"}, a point a day from ${span}. The lowest day is ${money(Math.min(...balances))}.`}
            className="w-full"
          >
            <line
              x1={LEFT}
              y1={theY(0, low, high)}
              x2={WIDTH - 10}
              y2={theY(0, low, high)}
              stroke="var(--color-line-strong)"
              strokeDasharray="6 6"
            />
            <polyline
              points={placed(days, low, high)}
              fill="none"
              stroke="var(--color-chart-2)"
              strokeWidth="3"
            />
          </svg>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-6 border-t border-line pt-4 text-sm">
        <span className="inline-flex items-center gap-2">
          <span className="h-1 w-4 rounded-sm bg-chart-2" aria-hidden="true" />
          Running balance, projected
        </span>
        <span className="inline-flex items-center gap-2">
          <span className="h-0 w-4 border-t-2 border-dashed border-line-strong" aria-hidden="true" />
          Nought — under it is the shortfall
        </span>
        <span className="text-xs text-text-muted">
          {`One point a day from the forecast (FCT-R34) · US dollars, ${money(low)} to ${magnitudeWords(high)} · ${span}`}
        </span>
      </div>
    </div>
  );
}
