/**
 * The Forecast page: the chart, the four periods and what the forecast says about itself.
 *
 * `docs/mocks/phase-06-forecast/forecast.html`, `periods.html` and `basis.html` are the reference,
 * and decision 1 of that folder is the page's shape: one page, three sections, no sub-navigation.
 * Three things are proved here. The three kinds are named rather than added together silently
 * (`SPD-R22`, `FCT-R26`). A month that has not begun has no actual figure at all rather than a
 * nought, so the page draws the approved em dash (`FCT-R06`, `SPD-R25`). And the statement the page
 * shows is the answer's own sentence with the figures it names beneath it, so the sentence and the
 * totals cannot drift (`FCT-R28`, `FCT-R29`).
 *
 * The figures of two periods are read out in full, because a page that drew the right *number* of
 * rows and the wrong amounts would pass a test about rows alone.
 */
import { screen, within } from "@testing-library/react";

import { stubApi } from "../../test/apiFake";
import { aForecast, withoutHistory } from "../../test/forecast";
import { mountScreen } from "../../test/mount";
import { ForecastScreen } from "./ForecastScreen";

function theScreen(forecast = aForecast()): void {
  stubApi({ "GET /forecast": { body: forecast } });
  mountScreen(<ForecastScreen />, { route: "/forecast", at: "/forecast" });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the forecast page", () => {
  it("FCT-R01 FCT-R02 FCT-R26 draws the horizon, the four periods and their days", async () => {
    theScreen();

    expect(await screen.findByText("Spending across the horizon")).toBeDefined();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Forecast");
    // The chart names the horizon it covers, and covers no other month (`FCT-R05`).
    expect(
      screen.getByRole("img", { name: /Spending for November 2026 to February 2027/ }),
    ).toBeDefined();
    for (const month of ["November 2026", "December 2026", "January 2027", "February 2027"]) {
      expect(screen.getAllByText(month).length).toBeGreaterThan(0);
    }
    // The month in progress carries its days, in the chart's pill and in the period's own cell.
    expect(screen.getAllByText("In progress")).toHaveLength(2);
    expect(screen.getByText(/in progress · 16 days left/)).toBeDefined();
    expect(screen.getByText("14 days elapsed, 16 remaining")).toBeDefined();
    expect(screen.getAllByText("14 elapsed, 16 left")).toHaveLength(1);
  });

  it("FCT-R26 SPD-R22 SPD-R25 names every figure as what it is, and no nought for nothing", async () => {
    theScreen();

    expect(await screen.findByText("Every figure, by period")).toBeDefined();
    const figures = within(screen.getByRole("table", { name: "Every figure, by period" }));
    // The four periods and their header, so no period is drawn twice and none is missing.
    expect(figures.getAllByRole("row")).toHaveLength(5);

    for (const word of [
      "Actual — already spent",
      "Committed — a confirmed bill falls due",
      "Projected — from your own history",
    ]) {
      expect(screen.getByText(word)).toBeDefined();
    }

    const [header, november, december] = figures.getAllByRole("row");
    expect(header?.textContent).toContain("Income — actual");
    expect(header?.textContent).toContain("Spend — committed");
    // This month: what happened, what its bills commit, and 16 days of its history's projection.
    expect(november?.textContent).toContain("$0.00");
    expect(november?.textContent).toContain("+$2,816.00");
    expect(november?.textContent).toContain("-$812.47");
    expect(november?.textContent).toContain("-$1,718.49");
    expect(november?.textContent).toContain("-$218.76");
    // A month that has not begun has no actual figure at all — an em dash, not a nought.
    expect(december?.textContent).toContain("+$5,280.00");
    expect(december?.textContent).toContain("-$1,718.49");
    expect(december?.textContent).toContain("-$410.00");
    // The strip draws three — one per month that has not begun — and the table draws six, because
    // each of those months has no income actual and no spending actual either.
    expect(screen.getAllByText("—")).toHaveLength(9);
  });

  it("FCT-R13 FCT-R21 opens the figure each figure is made of, on a screen of its own", async () => {
    theScreen();

    await screen.findByText("Every figure, by period");
    const committed = screen.getAllByRole("link", { name: "-$1,718.49" });
    expect(committed.map((one) => one.getAttribute("href"))).toEqual([
      "/forecast/committed/2026-11",
      "/forecast/committed/2026-12",
      "/forecast/committed/2027-01",
      "/forecast/committed/2027-02",
    ]);
    const projected = screen.getAllByRole("link", { name: "-$410.00" });
    expect(projected.map((one) => one.getAttribute("href"))).toEqual([
      "/forecast/projected/2026-12",
      "/forecast/projected/2027-01",
      "/forecast/projected/2027-02",
    ]);
    const income = screen.getAllByRole("link", { name: "+$5,280.00" });
    expect(income.map((one) => one.getAttribute("href"))).toEqual([
      "/forecast/income/2026-12",
      "/forecast/income/2027-01",
      "/forecast/income/2027-02",
    ]);
    expect(screen.getByRole("link", { name: "See what's left out" }).getAttribute("href")).toBe(
      "/forecast/excluded",
    );
  });

  it("FCT-R28 FCT-R29 FCT-R30 shows the answer's own statement and how fresh its input is", async () => {
    theScreen();

    // The page draws the answer's own sentence as it is (`FCT-R29`), so the fixture's is the one.
    const statement = await screen.findByText(
      "4 bills are due this month (-$1,718.49). Other spending averages -$410.00 a month across 2 categories, over the last 3 months (August to October 2026). Income is estimated from the same months.",
    );
    expect(statement).toBeDefined();
    const parts = statement.closest("blockquote") as HTMLElement;
    for (const [label, value] of [
      ["Bills due", "4"],
      ["Bills total", "-$1,718.49"],
      ["Months used", "3 — Aug, Sep, Oct 2026"],
      ["Spending categories", "2"],
      ["Other spending a month", "-$410.00"],
    ]) {
      expect(within(parts).getByText(label ?? "").nextElementSibling?.textContent).toBe(value);
    }
    expect(screen.getByText(/\(20 hours ago\)/)).toBeDefined();
  });

  it("FCT-S35 says when the last sync was and how long until the next one", async () => {
    theScreen();

    // The sync was at 04:00 UTC on the 14th, which is 23:00 on the 13th where the household is.
    expect(
      await screen.findByText(
        "Last synced 13 Nov 2026, 23:00 (20 hours ago). Next sync in 11 hours.",
      ),
    ).toBeDefined();
    // The box that explained what may be named as missing is gone, table and all.
    expect(screen.queryByText(/what may be named as missing/)).toBeNull();
    expect(screen.queryByRole("table", { name: "An absence the answer may name" })).toBeNull();
  });

  it("FCT-S35 says less than an hour when the next sync is under an hour away", async () => {
    const held = aForecast();
    theScreen({ ...held, freshness: { ...held.freshness, seconds_until_next_sync: 1800 } });

    expect(await screen.findByText(/Next sync in less than an hour\.$/)).toBeDefined();
  });

  it("FCT-S36 says no sync is scheduled when the answer names none", async () => {
    const held = aForecast();
    theScreen({
      ...held,
      freshness: { ...held.freshness, next_sync_at: null, seconds_until_next_sync: null },
    });

    expect(
      await screen.findByText(
        "Last synced 13 Nov 2026, 23:00 (20 hours ago). No sync is scheduled.",
      ),
    ).toBeDefined();
  });

  it("FCT-S38 puts the five Income and Spend headings over their figures", async () => {
    theScreen();

    await screen.findByText("Every figure, by period");
    const figures = within(screen.getByRole("table", { name: "Every figure, by period" }));
    for (const heading of [
      "Income — actual",
      "Income — projected",
      "Spend — actual",
      "Spend — committed",
      "Spend — projected",
    ]) {
      expect(figures.getByRole("columnheader", { name: heading }).className).toContain(
        "text-right",
      );
    }
    for (const heading of ["Period", "Status"]) {
      expect(figures.getByRole("columnheader", { name: heading }).className).not.toContain(
        "text-right",
      );
    }
  });

  it("FCT-R28 draws the plain words the member approved on 2026-12-07", async () => {
    theScreen();

    expect(
      await screen.findByText(
        "Money coming in and going out, this month and the next three (November 2026 to February 2027).",
      ),
    ).toBeDefined();
    expect(
      screen.getByText(
        "Months that haven't started show a dash, because nothing has been spent yet. For November, only the 16 days left are estimated.",
      ),
    ).toBeDefined();
    expect(
      screen.getByText(/^Select an amount to see what's in it\. Paid, skipped and paused bills/),
    ).toBeDefined();
    expect(screen.getByRole("link", { name: "See what's left out" }).getAttribute("href")).toBe(
      "/forecast/excluded",
    );
    expect(screen.getByText("These are the same numbers the chart and the table use.")).toBeDefined();
    for (const label of [
      "Bills due",
      "Bills total",
      "Months used",
      "Spending categories",
      "Other spending a month",
    ]) {
      expect(screen.getByText(label)).toBeDefined();
    }
  });

  it("FCT-S22 FCT-R18 FCT-R25 names two months of history and a sync that never succeeded", async () => {
    theScreen(withoutHistory());

    expect(await screen.findByText(/over the last 2 months \(September and October 2026\)/)).toBeDefined();
    expect(screen.getByText("2 — Sep, Oct 2026")).toBeDefined();
    expect(
      screen.getByText("Nothing has synced from your bank yet. No sync is scheduled."),
    ).toBeDefined();
  });
});
