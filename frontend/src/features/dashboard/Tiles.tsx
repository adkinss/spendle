/**
 * The three tiles: the month's income, its spending and — in the third — the pay period in progress.
 *
 * The three are the approved screen's own three (`docs/mocks/phase-08-dashboard/dashboard.html`), and
 * each carries the kind of figure it holds beside its heading, because no figure here is drawn
 * without saying what it is (`DSH-R02`, `DSH-S03`, `DSH-S25`). The income tile carries its comparison
 * with the month before, written out with its sign and its per-cent rather than left to a colour
 * (`DSH-R13`, `SPD-R21`). The spending tile carries the three kinds it is made of, never summed
 * silently (`DSH-R14`, `SPD-R22`). And the third carries the low point of the running balance over
 * the period in progress, with the word **shortfall** when it falls under nought, the day it falls
 * on, the period it is over and the account it is drawn on (`DSH-R24`, `DSH-R25`, `DSH-R10`).
 *
 * **A month already lived turns all three into that month's own actuals** (`DSH-R02`): the second is
 * headed **Spend** and shows that month's spending, the third is headed **Net** and shows its income
 * less its spending — and it is the only place on the screen a surplus or a shortfall appears,
 * because no other panel shows a calendar month's net at all (`DSH-S26`).
 */
import type { JSX } from "react";

import type { PanelFacts } from "../../lib/api/dashboard";
import { asAMonthOfTheForecast, asCashFlow, asTotals, theSpendingOf } from "./figures";
import { PanelFrame, type PanelState } from "./PanelFrame";
import {
  cashFlowPeriodWords,
  kindWords,
  money,
  monthWords,
  nothingYetWords,
  percentWords,
  postedWords,
} from "./wording";

/** The figure itself, with its tone: a shortfall is said in words and not only in colour. */
function Figure({ value, shortfall }: { value: string; shortfall: boolean }): JSX.Element {
  return (
    <p className={`money m-0 text-2xl font-semibold ${shortfall ? "text-alert" : ""}`}>{value}</p>
  );
}

/** `DSH-R21`: a household with nothing to show is told what to do next, not shown a nought. */
export function NothingYet({ name: which }: { name: "income" | "spend" | "cashflow" }): JSX.Element {
  return <p className="m-0 text-sm text-text-muted">{nothingYetWords(which)}</p>;
}

/** `DSH-R13`: the month's income, and its change from the month before where there is one. */
function IncomeTile({ panel, hasNoData }: { panel: PanelFacts; hasNoData: boolean }): JSX.Element {
  const totals = asTotals(panel);
  if (hasNoData || totals === null) {
    return <NothingYet name="income" />;
  }
  const comparison = panel.comparison;
  const change =
    comparison === null
      ? "No month before this one to compare it with."
      : `Comparison: ${monthWords(comparison.month)} ${money(comparison.income_minor)} — change ${money(comparison.change_minor)}${
          comparison.in_tenths_of_a_percent === null
            ? ""
            : ` (${percentWords(comparison.in_tenths_of_a_percent)})`
        }`;
  return (
    <>
      <Figure value={money(totals.income_minor)} shortfall={false} />
      <p className="m-0 mt-2 text-sm text-text-muted">{change}</p>
    </>
  );
}

/** `DSH-R14`, `DSH-R02`: the month's spending — three kinds of a forecast, or a lived month's own. */
function SpendingTile({ panel, hasNoData }: { panel: PanelFacts; hasNoData: boolean }): JSX.Element {
  const lived = asTotals(panel);
  if (lived !== null) {
    if (hasNoData) {
      return <NothingYet name="spend" />;
    }
    return <Figure value={money(lived.spending_minor)} shortfall={false} />;
  }
  const month = asAMonthOfTheForecast(panel);
  if (month === null || hasNoData) {
    return <NothingYet name="spend" />;
  }
  return (
    <>
      <Figure value={money(theSpendingOf(month))} shortfall={false} />
      <p className="m-0 mt-2 text-sm text-text-muted">
        {`${money(month.spending_actual_minor ?? 0)} spent · ${money(month.spending_committed_minor)} committed · ${money(month.spending_projected_minor)} projected`}
      </p>
    </>
  );
}

/** `DSH-R24`, `DSH-R25`, `DSH-R02`: the pay period in progress, or a lived month's own net. */
function CashFlowTile({ panel, hasNoData }: { panel: PanelFacts; hasNoData: boolean }): JSX.Element {
  const lived = asTotals(panel);
  if (lived !== null) {
    if (hasNoData) {
      return <NothingYet name="cashflow" />;
    }
    return <Figure value={money(lived.net_minor)} shortfall={false} />;
  }
  const figures = asCashFlow(panel);
  if (
    figures === null ||
    hasNoData ||
    !figures.has_a_pay_schedule ||
    figures.low_point_minor === null
  ) {
    return <NothingYet name="cashflow" />;
  }
  const from =
    figures.balance_it_starts_from_minor === null
      ? ""
      : ` · from ${money(figures.balance_it_starts_from_minor)} the period starts from`;
  const on = figures.low_point_on === null ? "no day" : postedWords(figures.low_point_on);
  return (
    <>
      <Figure
        value={`${money(figures.low_point_minor)}${figures.is_shortfall ? " shortfall" : ""}`}
        shortfall={figures.is_shortfall}
      />
      <p className="m-0 mt-2 text-sm text-text-muted">
        {`Low point on ${on} · ${cashFlowPeriodWords(figures)}${from}`}
      </p>
    </>
  );
}

/** The three tiles, each in its own frame so each loads and fails on its own (`DSH-R05`). */
export function TheThreeTiles({
  state,
  monthHasBeenLived,
  hasNoData,
  names,
  timeZone,
}: {
  state: Record<"income" | "spend" | "cashflow", PanelState>;
  monthHasBeenLived: boolean;
  hasNoData: boolean;
  names: ReadonlyMap<string, string>;
  timeZone: string;
}): JSX.Element {
  const shared = { monthHasBeenLived, names, timeZone };
  const kindOf = (one: PanelState): string | null => kindWords(one.data?.kind ?? null);
  return (
    <section aria-label="The month in three figures" className="grid gap-3 md:grid-cols-3">
      <PanelFrame name="income" state={state.income} count={kindOf(state.income)} {...shared}>
        {(panel) => <IncomeTile panel={panel} hasNoData={hasNoData} />}
      </PanelFrame>
      <PanelFrame name="spend" state={state.spend} count={kindOf(state.spend)} {...shared}>
        {(panel) => <SpendingTile panel={panel} hasNoData={hasNoData} />}
      </PanelFrame>
      <PanelFrame name="cashflow" state={state.cashflow} count={kindOf(state.cashflow)} {...shared}>
        {(panel) => <CashFlowTile panel={panel} hasNoData={hasNoData} />}
      </PanelFrame>
    </section>
  );
}
