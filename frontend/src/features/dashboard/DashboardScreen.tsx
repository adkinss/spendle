/**
 * Dashboard: the month summed up, in the seven panels of `008-dashboard.md`.
 *
 * `docs/mocks/phase-08-dashboard/` is the reference, and its first decision is this page's shape: one
 * screen, seven panels, each on its own route (`D17`). The page names the month it is showing and the
 * day it was read (`DSH-R01`), says when the household's data was last synced and how old it is
 * (`DSH-R03`), and draws the month control the thirteen months of `DSH-R02` are chosen from.
 *
 * **Every panel is read and drawn on its own.** Each of the seven has its own query and its own
 * frame, so one endpoint being down leaves the other six drawing their figures, and a panel that has
 * not answered in ten seconds says the wait it had (`DSH-R05`, `DSH-R06`, `DSH-S06`, `DSH-S07`). The
 * two panels that are about *now* — the balance line and the next thirty days — are read without a
 * month whatever month is shown, because that is what they are about (`DSH-R27`, `BIL-R33`).
 *
 * **A household with nothing in it is told what to do rather than shown noughts** (`DSH-R21`,
 * `SPD-R25`): whether there is anything to show is the accounts area's own fact, read once here, and it
 * is also where the names of the accounts a bill or a stopped source names are found.
 *
 * **The narration's card is drawn between the tiles and the panels** (`LLM-R21`, `D33`): `010`'s one
 * panel, which draws itself only when narration is on and reads its own two routes, so it replaces
 * nothing here and a summary that fails takes nothing with it (`LLM-S07`'s page half).
 */
import { useState, type JSX } from "react";

import type { PanelFacts, PanelName } from "../../lib/api/dashboard";
import { GuideCard } from "../getting-started/GuideCard";
import { hideGuide, useGuideHidden } from "../getting-started/hiding";
import { useGuide } from "../getting-started/useGuide";
import { useViewer, zoneOf } from "../identity/useViewer";
import { SummaryCard } from "../narration/SummaryCard";
import { asBalance, asCategories, asChart, asUpcoming } from "./figures";
import { PanelFrame, type PanelState } from "./PanelFrame";
import { RunningBalance } from "./RunningBalance";
import { Categories, SeeAllBills, UpcomingBills } from "./SidePanels";
import { SpendsChart } from "./SpendsChart";
import { TheThreeTiles } from "./Tiles";
import { useAccounts, useMonthControl, usePanel } from "./usePanels";
import { headerWords, monthWords } from "./wording";

/** `DSH-R03`: the household's own freshness, taken from whichever panel answered it first. */
function theFreshness(panels: readonly PanelState[]): PanelFacts | null {
  for (const one of panels) {
    if (one.data !== undefined) {
      return one.data;
    }
  }
  return null;
}

/** `DSH-R02`: one month of the control, marked where it is the month the household is in. */
function MonthChip({
  month,
  word,
  chosen,
  onChoose,
}: {
  month: string;
  word: string | null;
  chosen: boolean;
  onChoose: () => void;
}): JSX.Element {
  return (
    <button
      type="button"
      onClick={onChoose}
      aria-pressed={chosen}
      className={`rounded-full border px-3 py-1 text-xs ${
        chosen ? "border-accent-text text-accent-text" : "border-line-strong text-text-muted"
      }`}
    >
      {monthWords(month)}
      {word === null ? null : <span className="ml-1 text-[0.65rem]">{word}</span>}
    </button>
  );
}

export function DashboardScreen(): JSX.Element {
  // `DSH-R01`: the screen opens on the month the household is in, which is the month the control's
  // own read answers with while no month has been chosen on the screen.
  const [month, setMonth] = useState<string | null>(null);
  const control = useMonthControl(month);
  const viewer = useViewer();
  const accounts = useAccounts();
  // `GST-R09`: the guide's card, above the month's figures, while a step is not done and while the
  // member has not hidden it on this browser. A Viewer is not shown it at all (`GST-R07`).
  const guide = useGuide();
  const guideHidden = useGuideHidden();
  const panels: Record<PanelName, PanelState> = {
    income: usePanel("income", month),
    spend: usePanel("spend", month),
    cashflow: usePanel("cashflow", month),
    chart: usePanel("chart", month),
    categories: usePanel("categories", month),
    // `DSH-R27`, `BIL-R33`: about *now* whatever month the control is showing, so they are read
    // without a month and a month chosen on the screen does not refetch them.
    balance: usePanel("balance", null),
    bills: usePanel("bills", null),
  };

  const timeZone = zoneOf(viewer.data);
  const selected = control.data?.selected ?? month ?? null;
  const current = control.data?.current;
  const monthHasBeenLived = selected !== null && current !== undefined && selected < current;
  const names = new Map((accounts.data?.accounts ?? []).map((one) => [one.id, one.name]));
  const hasNoData = accounts.data !== undefined && accounts.data.accounts.length === 0;
  const freshest = theFreshness(Object.values(panels));

  return (
    <div className="flex min-w-0 flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="m-0 text-2xl font-semibold">Dashboard</h1>
          <p className="mt-1 text-sm text-text-muted">{headerWords(selected, freshest, timeZone)}</p>
        </div>
        <div className="flex flex-col gap-1">
          <span className="text-xs font-semibold uppercase tracking-wide text-text-muted">Month</span>
          <div className="flex flex-wrap gap-1">
            {(control.data?.offered ?? []).map((one) => (
              <MonthChip
                key={one}
                month={one}
                word={one === current ? "this month" : null}
                chosen={one === selected}
                onChoose={() => {
                  setMonth(one);
                }}
              />
            ))}
            {control.isPending ? (
              <span className="text-xs text-text-muted">Loading the months…</span>
            ) : null}
          </div>
        </div>
      </div>

      {/* `GST-R09`: the guide's card, above the month's figures. It is the one place on this screen
          that knows about the guide, and it draws itself only while a step is not done, while the
          member has not hidden it here, and never for a Viewer (`GST-R07`). */}
      {guideHidden || !guide.maySee || guide.allDone ? null : (
        <GuideCard guide={guide} seeAllSteps onHide={hideGuide} />
      )}

      <TheThreeTiles
        state={{ income: panels.income, spend: panels.spend, cashflow: panels.cashflow }}
        monthHasBeenLived={monthHasBeenLived}
        hasNoData={hasNoData}
        names={names}
        timeZone={timeZone}
      />

      {/* `LLM-R21`, `D33`: the summary card, under the three tiles and above the panels, so a summary
          stands beside the figures it describes — and, when narration is off, nothing is drawn at all
          (`LLM-R01`). It is a panel of its own with its own read, so a call that fails is contained in
          it and every panel below keeps its figures (`LLM-R09`, `LLM-S07`). */}
      <SummaryCard />

      <div className="grid min-w-0 gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div className="flex min-w-0 flex-col gap-4">
          <PanelFrame
            name="chart"
            monthHasBeenLived={monthHasBeenLived}
            state={panels.chart}
            names={names}
            timeZone={timeZone}
            count={theMonthsOfTheChart(panels.chart.data)}
          >
            {(panel) => <SpendsChart figures={asChart(panel)} hasNoData={hasNoData} />}
          </PanelFrame>

          <PanelFrame
            name="balance"
            monthHasBeenLived={monthHasBeenLived}
            state={panels.balance}
            names={names}
            timeZone={timeZone}
          >
            {(panel) => (
              <RunningBalance
                figures={asBalance(panel)}
                hasNoData={hasNoData}
                monthHasBeenLived={monthHasBeenLived}
              />
            )}
          </PanelFrame>
        </div>

        <div className="flex min-w-0 flex-col gap-4">
          <PanelFrame
            name="bills"
            monthHasBeenLived={monthHasBeenLived}
            state={panels.bills}
            names={names}
            timeZone={timeZone}
            count={theCountOfTheBills(panels.bills.data)}
          >
            {(panel) => <UpcomingBills panel={panel} hasNoData={hasNoData} names={names} />}
          </PanelFrame>

          <PanelFrame
            name="categories"
            monthHasBeenLived={monthHasBeenLived}
            state={panels.categories}
            names={names}
            timeZone={timeZone}
            count={theCategoriesHead(panels.categories.data, selected)}
          >
            {(panel) => <Categories panel={panel} hasNoData={hasNoData} />}
          </PanelFrame>
        </div>
      </div>
    </div>
  );
}

/** `DSH-R16`: how many months the chart draws on each side of the divide, as its head says. */
function theMonthsOfTheChart(panel: PanelFacts | undefined): string | null {
  if (panel === undefined) {
    return null;
  }
  const figures = asChart(panel);
  if (figures === null) {
    return null;
  }
  const history = String(figures.history.length);
  const forecast = String(figures.forecast.length);
  return `Last ${history} months, then ${forecast} ahead`;
}

/**
 * `DSH-R19`: how many dates are due and the link to the Bills screen, in the panel's head.
 *
 * With nothing due the head says nothing, and the panel's own body says so and carries the link
 * (`DSH-S20`), as the approved `empty.html` draws it.
 */
function theCountOfTheBills(panel: PanelFacts | undefined): JSX.Element | null {
  if (panel === undefined) {
    return null;
  }
  const figures = asUpcoming(panel);
  if (figures === null || figures.bills.length === 0) {
    return null;
  }
  return <SeeAllBills count={`${String(figures.bills.length)} due in the next 30 days`} />;
}

/** `DSH-R20`, `CAT-R32`: the month the categories are about and how many transactions it holds. */
function theCategoriesHead(panel: PanelFacts | undefined, selected: string | null): string | null {
  const month = selected === null ? null : monthWords(selected);
  const figures = panel === undefined ? null : asCategories(panel);
  if (figures === null || figures.counted === 0) {
    return month;
  }
  const counted = `${String(figures.counted)} ${figures.counted === 1 ? "transaction" : "transactions"}`;
  return month === null ? counted : `${month} · ${counted}`;
}
