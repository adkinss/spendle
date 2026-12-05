/**
 * Which of the seven shapes a panel's figures are, told apart by the fields they carry.
 *
 * Every panel answers the one wrapper (`DSH-R04`) and what is *inside* `figures` is the record the
 * owning area answered with, so a screen has to know which shape it was handed before it draws it.
 * The narrowing is by the fields the record really has rather than by the panel's name, because the
 * two are not the same question: the cash-flow panel answers with a month's totals when the month
 * shown has already been lived (`DSH-R02`) and with the pay period in progress when it has not.
 */
import type {
  BalanceFacts,
  CashFlowFacts,
  ChartFacts,
  MonthCategoriesFacts,
  MonthFiguresFacts,
  MonthTotalsFacts,
  PanelFacts,
  UpcomingFacts,
} from "../../lib/api/dashboard";

/** `CAT-R29`: the month's two sides and the net over them, or nothing when that is not the shape. */
export function asTotals(panel: PanelFacts): MonthTotalsFacts | null {
  const figures = panel.figures;
  return "net_minor" in figures ? figures : null;
}

/** `CAT-R29`, `CAT-R33`: the month taken apart, or nothing when that is not the shape. */
export function asCategories(panel: PanelFacts): MonthCategoriesFacts | null {
  const figures = panel.figures;
  return "uncategorized_minor" in figures ? figures : null;
}

/** `FCT-R26`: one month of the horizon with its five figures, or nothing. */
export function asAMonthOfTheForecast(panel: PanelFacts): MonthFiguresFacts | null {
  const figures = panel.figures;
  return "spending_committed_minor" in figures ? figures : null;
}

/** `FCT-R33`: the pay period in progress, or nothing. */
export function asCashFlow(panel: PanelFacts): CashFlowFacts | null {
  const figures = panel.figures;
  return "low_point_minor" in figures ? figures : null;
}

/** `FCT-R34`: one account's running balance, day by day, or nothing. */
export function asBalance(panel: PanelFacts): BalanceFacts | null {
  const figures = panel.figures;
  return "has_no_balance" in figures ? figures : null;
}

/** `DSH-R16`: the two halves of the chart, or nothing. */
export function asChart(panel: PanelFacts): ChartFacts | null {
  const figures = panel.figures;
  return "history" in figures ? figures : null;
}

/** `BIL-R33`: the next thirty days, or nothing. */
export function asUpcoming(panel: PanelFacts): UpcomingFacts | null {
  const figures = panel.figures;
  return "bills" in figures ? figures : null;
}

/** `SPD-R03`: three signed spending figures out of one month of the forecast, as the tile draws them. */
export function theSpendingOf(figures: MonthFiguresFacts): number {
  return (
    (figures.spending_actual_minor ?? 0) +
    figures.spending_committed_minor +
    figures.spending_projected_minor
  );
}
