/**
 * The dashboard: the eight scenarios slice 8.6 owns, driven through the real screen.
 *
 * `docs/mocks/phase-08-dashboard/` is the reference for every pixel here, and what these tests prove
 * is what no capture can: that **one panel's failure is that panel's alone** and the other six keep
 * their figures (`DSH-S06`); that a panel which has not answered in ten seconds *says so* rather than
 * drawing a nought (`DSH-S07`); that the screen stacks rather than shrinking and every panel is a
 * named region a screener can read (`DSH-S09`); that a figure is drawn with its symbol, its two
 * decimals, its sign and tabular digits, and that a delta carries its plus (`DSH-S10`); that a
 * shortfall, a due-soon bill and a category past the household's usual each carry words as well as
 * colour (`DSH-S11`); that the chart states its unit and its range, names its series, hatches its
 * projection and offers every figure as text (`DSH-S18`); that a household with nothing in it is told
 * what to do rather than shown a nought (`DSH-S22`); and that the third panel is the only place a
 * surplus or a shortfall appears, with no panel showing a calendar month's net beside it (`DSH-S26`).
 *
 * The answers are the API's own shapes, arranged in `test/dashboard`; `stubApi` refuses any route a
 * test did not name, so a screen calling the wrong address fails here rather than passing by accident.
 */
import { act, cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";

import { stubApi, type Reply } from "../../test/apiFake";
import {
  THE_ACCOUNTS,
  THE_CONTROL,
  THE_VIEWER,
  theEmptyHousehold,
  theSevenPanels,
} from "../../test/dashboard";
import { A_VIEWER, THE_OWNER, theFinishedHousehold, theGuideApi } from "../../test/guide";
import { mountScreen } from "../../test/mount";
import { GUIDE_HIDDEN_KEY, showGuide } from "../getting-started/hiding";
import { DashboardScreen } from "./DashboardScreen";
import { asCashFlow } from "./figures";

const NO_ACCOUNTS = { accounts: [] };

/** Every route the screen reads, with whatever a test wants to change about one of them. */
function theApi(
  panels = theSevenPanels(),
  accounts: { accounts: typeof THE_ACCOUNTS.accounts } = THE_ACCOUNTS,
  overrides: Record<string, Reply> = {},
): Record<string, Reply> {
  const routes: Record<string, Reply> = {
    "GET /dashboard/months": { body: THE_CONTROL },
    "GET /accounts": { body: accounts },
    "GET /me": { body: THE_VIEWER },
  };
  for (const [name, panel] of Object.entries(panels)) {
    routes[`GET /dashboard/panels/${name}`] = { body: panel };
  }
  return { ...routes, ...overrides };
}

function openTheScreen(
  panels = theSevenPanels(),
  accounts: { accounts: typeof THE_ACCOUNTS.accounts } = THE_ACCOUNTS,
  overrides: Record<string, Reply> = {},
): ReturnType<typeof mountScreen> {
  stubApi(theApi(panels, accounts, overrides));
  return mountScreen(<DashboardScreen />, { route: "/", at: "/" });
}

/** The one panel a heading names, found as a region rather than by its text. */
function thePanel(heading: string): HTMLElement {
  return screen.getByRole("region", { name: heading });
}

afterEach(() => {
  // The hiding lives in the browser and in the guide's own store, so each test starts shown.
  showGuide();
  window.localStorage.clear();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("the dashboard", () => {
  it("DSH-S06 one panel's failure shows in that panel and the other six keep their figures", async () => {
    openTheScreen(theSevenPanels(), THE_ACCOUNTS, {
      "GET /dashboard/panels/spend": {
        status: 500,
        body: { error: { code: "forecast_failed", message: "the forecast route answered 500" } },
      },
    });

    // The failed panel says so in the approved words, says the rest of the page is fine, and offers
    // to try again — a button whose accessible name says which panel it retries.
    const spend = thePanel("Forecasted Spend");
    expect(await within(spend).findByText("Couldn't load this.")).toBeDefined();
    expect(within(spend).getByText("The rest of the page is fine.")).toBeDefined();
    expect(within(spend).getByRole("button", { name: "Try the spend panel again" })).toBeDefined();
    // The server's own message is for the logs, not the household, and is not drawn.
    expect(within(spend).queryByText(/the forecast route answered 500/)).toBeNull();

    // And the other six are drawing their figures: the tiles, the chart, the line, the bills, the rows.
    expect(within(thePanel("Monthly Income")).getByText("$0.00")).toBeDefined();
    expect(within(thePanel("Cash Flow")).getByText("-$64.20 shortfall")).toBeDefined();
    // The chart draws sizes rather than signed amounts (`DSH-R17`), and November's three kinds of
    // spending come to $3,932.96.
    expect(within(thePanel("Spends & Forecast")).getByText("$3,932.96")).toBeDefined();
    expect(within(thePanel("Running Balance")).getByRole("img")).toBeDefined();
    expect(within(thePanel("Upcoming Bills")).getByText("Broadband")).toBeDefined();
    expect(within(thePanel("Categorized Spending")).getByText("Groceries")).toBeDefined();
  });

  it("DSH-S07 a panel that answers after eleven seconds gives up and says so", async () => {
    vi.useFakeTimers();
    openTheScreen(theSevenPanels(), THE_ACCOUNTS, {
      "GET /dashboard/panels/chart": {
        afterMs: 11_000,
        then: { body: theSevenPanels().chart },
      },
    });

    // `DSH-R06`: the loading state holds the size the figures will take, so the screen cannot jump.
    const chart = thePanel("Spends & Forecast");
    expect(within(chart).getByText("Loading the chart panel")).toBeDefined();
    const skeleton = chart.querySelector(".skeleton");
    expect(skeleton?.parentElement?.className).toContain("h-64");

    // Eleven seconds later the bound has passed, and the panel says the wait it had rather than a
    // nought: the give-up is a state of its own, not the endpoint's refusal (`DSH-R05`, `DSH-R06`).
    await act(async () => {
      await vi.advanceTimersByTimeAsync(11_000);
    });
    // The give-up is a state of its own, said in its own words rather than as the endpoint's
    // refusal (`DSH-R05`'s failure is a different sentence).
    expect(within(chart).getByText("No answer after 10 seconds.")).toBeDefined();
    expect(within(chart).queryByText("Couldn't load this.")).toBeNull();
    expect(within(chart).getByRole("button", { name: "Try the chart panel again" })).toBeDefined();
    // And nothing was drawn as a nought in its place (`SPD-R25`).
    expect(within(chart).queryByText("$0.00")).toBeNull();
  });

  it("DSH-S09 every panel is a named region, and the screen stacks rather than shrinking", async () => {
    const { container } = openTheScreen();
    await screen.findByText("Groceries");

    // Every one of the seven is a labelled region, which is what a screener reads a panel by — and
    // what the narrow captures of the approved folder draw at 390 pixels wide.
    for (const heading of [
      "Monthly Income",
      "Forecasted Spend",
      "Cash Flow",
      "Spends & Forecast",
      "Running Balance",
      "Upcoming Bills",
      "Categorized Spending",
    ]) {
      expect(thePanel(heading)).toBeDefined();
    }

    // Nothing is pinned to a width: the tiles stack to one column below `md`, the two columns of the
    // page become one below `xl`, and the column that holds a table is `min-w-0`, so a wide table
    // cannot set the width of the page (the same reading `AppShell.test.tsx` holds the shell by).
    const tiles = screen.getByRole("region", { name: "The month in three figures" });
    expect(tiles.className).toContain("md:grid-cols-3");
    expect(container.innerHTML).toContain("xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]");
    expect(container.querySelectorAll(".min-w-0").length).toBeGreaterThan(3);
  });

  it("DSH-S10 a figure carries its symbol, two decimals, its sign, and tabular digits", async () => {
    const panels = theSevenPanels();
    const cashFlow = asCashFlow(panels.cashflow);
    expect(cashFlow).not.toBeNull();
    openTheScreen(
      {
        ...panels,
        income: {
          ...panels.income,
          comparison: {
            month: "2026-10",
            income_minor: 100_000,
            change_minor: 10_000,
            in_tenths_of_a_percent: 111,
          },
        },
        cashflow: {
          ...panels.cashflow,
          figures: { ...(cashFlow ?? {}), low_point_minor: -3_450, is_shortfall: true } as never,
        },
      },
      THE_ACCOUNTS,
    );
    await screen.findByText("Groceries");

    // `DSH-R09`, `SPD-R08`: a figure of -3450 minor units reads "-$34.50", in a tabular figure.
    const figure = within(thePanel("Cash Flow")).getByText("-$34.50 shortfall");
    expect(figure.className).toContain("money");
    // Two decimals and the separators on a row as well as on a tile, in a tabular figure. A row of
    // money going out draws no minus, because its heading says so (`DSH-R09` as amended, `DSH-S29`).
    expect(within(thePanel("Categorized Spending")).getByText("$286.14").className).toContain(
      "money",
    );
    // And a positive delta carries its plus, with its per-cent written out beside it (`DSH-R13`).
    expect(within(thePanel("Monthly Income")).getByText(/^\+\$100\.00/)).toBeDefined();
    expect(within(thePanel("Monthly Income")).getByText(/\(\+11\.1%\)/)).toBeDefined();
  });

  it("DSH-S11 a shortfall, a due-soon bill and a category past its usual each carry words", async () => {
    openTheScreen();
    await screen.findByText("Groceries");

    // Each of the three states the approved `shortfall.html` draws is readable without its colour.
    expect(within(thePanel("Cash Flow")).getByText(/-\$64\.20 shortfall/)).toBeDefined();
    expect(within(thePanel("Upcoming Bills")).getByText(/Due soon/)).toBeDefined();
    expect(
      within(thePanel("Categorized Spending")).getByText(/\$100\.00 more than usual/),
    ).toBeDefined();

    // And the mark is on the row it belongs to, not on every row: another category carries none.
    const groceries = within(thePanel("Categorized Spending"))
      .getByText("Groceries")
      .closest("li");
    expect(groceries?.textContent).not.toContain("more than usual");
  });

  it("DSH-S18 the chart states its unit and range, names its series, and offers its figures as text", async () => {
    const { container } = openTheScreen();
    await screen.findByText("Groceries");

    const chart = thePanel("Spends & Forecast");
    // `DSH-R17`: the unit and the range, in the panel's head and again under the chart.
    expect(within(chart).getByText("Last 6 months, then 4 ahead")).toBeDefined();
    expect(within(chart).getByText(/US dollars, \$0 to \$/)).toBeDefined();

    // `DSH-R18`: every series named, and the projection hatched as well as coloured.
    for (const named of ["Spent", "Bills due", "Estimated"]) {
      expect(within(chart).getByText(named)).toBeDefined();
    }
    const hatched = container.querySelectorAll('[style*="repeating-linear-gradient"]');
    expect(hatched.length).toBeGreaterThan(1);

    // And every figure the chart draws is available as text, so it reads without the picture at all.
    expect(within(chart).getByText("May 2026: $2,840.00")).toBeDefined();
    expect(within(chart).getByText(/November 2026: \$3,932\.96/)).toBeDefined();
  });

  it("DSH-S22 a household with nothing in it is told what to do rather than shown a nought", async () => {
    const { container } = openTheScreen(theEmptyHousehold(), NO_ACCOUNTS);
    await screen.findByText(/Import a file or connect a bank to see your spending/);

    // Every one of the seven says what to do next, and none of them draws a nought (`SPD-R25`).
    for (const heading of [
      "Monthly Income",
      "Forecasted Spend",
      "Cash Flow",
      "Spends & Forecast",
      "Running Balance",
      "Upcoming Bills",
      "Categorized Spending",
    ]) {
      expect(within(thePanel(heading)).getByText(/Add |Import |Connect |Nothing is due/)).toBeDefined();
    }
    expect(container.textContent).not.toContain("$0.00");
    // The three tiles are tagged as having no figure yet, rather than as an actual or an estimate.
    for (const heading of ["Monthly Income", "Forecasted Spend", "Cash Flow"]) {
      expect(within(thePanel(heading)).getByText("no figure yet")).toBeDefined();
    }
    // And the bills panel says nothing is due and still offers the Bills page (`DSH-S20`).
    const bills = thePanel("Upcoming Bills");
    expect(within(bills).getByText("Nothing is due in the next 30 days.")).toBeDefined();
    expect(within(bills).getByRole("link", { name: "See all bills" }).getAttribute("href")).toBe(
      "/bills",
    );

    // `DSH-R28`: and the third panel says no pay schedule could be read, rather than inventing one.
    expect(within(thePanel("Cash Flow")).getByText(/No regular pay found yet/)).toBeDefined();
  });

  it("DSH-S26 the third panel is the only place a surplus or a shortfall appears", async () => {
    const panels = theSevenPanels();
    // `DSH-R02`: a month already lived answers the third panel with that month's own net, so this
    // test answers October the way the API does rather than with November's figures again.
    const { container } = openTheScreen(panels, THE_ACCOUNTS, {
      // The control answers the month it was asked for, as the API does (`DSH-R01`).
      "GET /dashboard/months": (call) => ({
        body: { ...THE_CONTROL, selected: call.query.get("month") ?? THE_CONTROL.selected },
      }),
      "GET /dashboard/panels/cashflow": (call) =>
        call.query.get("month") === "2026-10"
          ? {
              body: {
                ...panels.cashflow,
                month: "2026-10",
                kind: "ACTUAL",
                figures: {
                  month: "2026-10",
                  counted: 31,
                  spending_minor: -318_000,
                  income_minor: 420_000,
                  net_minor: 102_000,
                  uncategorized_income_minor: 0,
                },
              },
            }
          : { body: panels.cashflow },
    });
    await screen.findByText("Groceries");

    // One shortfall *figure* on the screen, and it is in the third tile: the amount, its sign and the
    // word together, drawn once. (The balance panel's legend says what falling under nought means —
    // it draws no figure of a surplus or a shortfall, which is what `DSH-R26` is about.)
    const shortfalls = screen.getAllByText(/-\$64\.20 shortfall/);
    expect(shortfalls).toHaveLength(1);
    expect(within(thePanel("Cash Flow")).getAllByText(/-\$64\.20 shortfall/)).toHaveLength(1);

    // And no other panel shows a calendar month's net beside it (`DSH-R02`, `DSH-R26`).
    for (const heading of [
      "Monthly Income",
      "Forecasted Spend",
      "Spends & Forecast",
      "Running Balance",
      "Upcoming Bills",
      "Categorized Spending",
    ]) {
      expect(within(thePanel(heading)).queryByText("Net")).toBeNull();
    }
    expect(container.textContent).not.toContain("surplus");

    // With a month already lived the third tile is that month's Net — and still the only place a
    // surplus or a shortfall is drawn (`DSH-R02`, `DSH-S03`).
    fireEvent.click(screen.getByRole("button", { name: /October 2026/ }));
    const october = await screen.findByRole("region", { name: "Net" });
    expect(screen.queryByRole("region", { name: "Cash Flow" })).toBeNull();
    expect(within(october).getByText("+$1,020.00")).toBeDefined();
    expect(screen.queryAllByText(/-\$64\.20 shortfall/)).toHaveLength(0);
  });

  it("DSH-S29 money going out drops its minus where the heading says so, and nowhere else", async () => {
    const panels = theSevenPanels();
    const categories = panels.categories.figures;
    openTheScreen({
      ...panels,
      spend: {
        ...panels.spend,
        // `DSH-S15`'s month: -80.00 spent, -15.99 in bills and -21.40 estimated, -117.39 in all.
        figures: {
          month: "2026-11",
          income_actual_minor: null,
          income_projected_minor: 280_000,
          spending_actual_minor: -8_000,
          spending_committed_minor: -1_599,
          spending_projected_minor: -2_140,
          has_enough_history_to_project_from: true,
        },
      },
      categories: {
        ...panels.categories,
        figures: {
          ...categories,
          // A refund outweighed what Gifts spent this month, so the row is money coming back in.
          spending: [
            ...("spending" in categories ? categories.spending : []),
            { category_id: "gifts", name: "Gifts", amount_minor: 2_000 },
          ],
        } as never,
      },
    });
    await screen.findByText("Groceries");

    // The spending tile and its three parts: the heading says it is money going out.
    const spend = thePanel("Forecasted Spend");
    expect(within(spend).getByText("$117.39")).toBeDefined();
    expect(within(spend).getByText("$80.00 spent · $15.99 in bills · $21.40 estimated")).toBeDefined();
    expect(spend.textContent).not.toContain("-$");
    // A bill and a category row: the same, and a refund among them keeps its plus.
    expect(within(thePanel("Upcoming Bills")).getByText("$64.50")).toBeDefined();
    const rows = thePanel("Categorized Spending");
    expect(within(rows).getByText("$286.14")).toBeDefined();
    expect(within(rows).getByText("+$20.00")).toBeDefined();
    expect(rows.textContent).not.toContain("-$");

    // Where direction matters the sign stays: income, its change, the cash flow and the balance.
    expect(within(thePanel("Monthly Income")).getByText("$0.00")).toBeDefined();
    expect(within(thePanel("Monthly Income")).getByText(/-\$4,200\.00/)).toBeDefined();
    expect(within(thePanel("Cash Flow")).getByText("-$64.20 shortfall")).toBeDefined();
    expect(thePanel("Running Balance").textContent).toContain("-$64.20");
  });

  it("DSH-S30 a category past its usual says how much more, one with no usual says nothing, and an empty one is not listed", async () => {
    const panels = theSevenPanels();
    const categories = panels.categories.figures;
    openTheScreen({
      ...panels,
      categories: {
        ...panels.categories,
        figures: {
          ...categories,
          spending: [
            ...("spending" in categories ? categories.spending : []),
            { category_id: "housing", name: "Housing", amount_minor: 0 },
          ],
        } as never,
      },
    });
    await screen.findByText("Groceries");

    const rows = thePanel("Categorized Spending");
    // Shopping is $100.00 past a usual of $300.00, said on one line and without a percentage.
    const shopping = within(rows).getByText("Shopping").closest("li");
    expect(shopping?.textContent).toContain("$100.00 more than usual");
    expect(rows.textContent).not.toContain("%");
    expect(rows.textContent).not.toContain("a month");
    // Dining has no mark: the server sends none for a category with no usual to be over.
    expect(within(rows).getByText("Dining").closest("li")?.textContent).not.toContain("usual");
    // Housing spent nothing this month, so it is not listed at all.
    expect(within(rows).queryByText("Housing")).toBeNull();
  });

  it("DSH-S31 money that came in with no category is named on Monthly Income, with a way to review it", async () => {
    openTheScreen();
    await screen.findByText("Groceries");

    const income = thePanel("Monthly Income");
    // The income figure is unchanged: the money with no category is in no income figure.
    expect(within(income).getByText("$0.00")).toBeDefined();
    expect(within(income).getByText(/more came in without a category/).textContent).toContain(
      "+$310.00",
    );
    const review = within(income).getByRole("link", { name: "Review" });
    expect(review.getAttribute("href")).toBe("/transactions/review");

    // And a month with nothing in without a category says nothing about it: the line is there
    // because of the money, not always.
    cleanup();
    const panels = theSevenPanels();
    openTheScreen({
      ...panels,
      income: {
        ...panels.income,
        figures: { ...panels.income.figures, uncategorized_income_minor: 0 } as never,
      },
    });
    await screen.findByText("Groceries");
    expect(thePanel("Monthly Income").textContent).not.toContain("without a category");
  });

  it("GST-S06 draws the guide's card above the month's figures, with the step that is next", async () => {
    openTheScreen(theSevenPanels(), THE_ACCOUNTS, theGuideApi(THE_OWNER));
    await screen.findByText("3 of 8 done");

    const card = screen.getByRole("region", { name: "Getting started" });
    // `GST-R09`: above the month's figures, so the card stands before the first tile in the document.
    const tiles = screen.getByText("Monthly Income");
    expect(card.compareDocumentPosition(tiles) & Node.DOCUMENT_POSITION_FOLLOWING).not.toBe(0);
    // The first step that is not done, with its own sentence and the way to it.
    expect(within(card).getByText(/Next: Paying a card or moving money to savings/)).toBeDefined();
    expect(
      within(card).getByRole("link", { name: "Review transfers" }).getAttribute("href"),
    ).toBe("/accounts/review");
    // And the page the whole guide is on (`GST-R10`).
    expect(within(card).getByRole("link", { name: "See all steps" }).getAttribute("href")).toBe(
      "/getting-started",
    );
  });

  it("GST-S07 draws no card once every step that can be done is done", async () => {
    openTheScreen(theSevenPanels(), THE_ACCOUNTS, theGuideApi(THE_OWNER, theFinishedHousehold()));
    await screen.findByText("Monthly Income");

    await waitFor(() => {
      expect(screen.queryByRole("region", { name: "Getting started" })).toBeNull();
    });
  });

  it("GST-S05 draws no card for a Viewer", async () => {
    openTheScreen(theSevenPanels(), THE_ACCOUNTS, theGuideApi(A_VIEWER));
    await screen.findByText("Monthly Income");

    expect(screen.queryByRole("region", { name: "Getting started" })).toBeNull();
  });

  it("GST-S08 hides the guide from the card, and remembers it in the browser", async () => {
    openTheScreen(theSevenPanels(), THE_ACCOUNTS, theGuideApi(THE_OWNER));
    await screen.findByText("3 of 8 done");

    const card = screen.getByRole("region", { name: "Getting started" });
    fireEvent.click(within(card).getByRole("button", { name: "Hide guide" }));

    // `GST-R12`, `GST-R13`: the card goes, the hiding is this browser's, and the month's figures stay.
    expect(window.localStorage.getItem(GUIDE_HIDDEN_KEY)).toBe("yes");
    expect(screen.queryByRole("region", { name: "Getting started" })).toBeNull();
    expect(screen.getByText("Monthly Income")).toBeDefined();
  });
});
