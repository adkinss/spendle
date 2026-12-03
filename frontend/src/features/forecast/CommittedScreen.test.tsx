/**
 * Committed, taken apart: the dates a committed figure is the sum of.
 *
 * `docs/mocks/phase-06-forecast/committed.html` is the reference. `FCT-R13` requires the answer to
 * carry the bills and occurrences that produced the figure, so this screen draws them with the total
 * as a row of the same table (decision 8 of the mocks): a total whose bills are out of sight is
 * exactly the figure that requirement exists to prevent. `FCT-R11`'s overdue date is drawn as the
 * exception it is (decision 9), because "overdue" and "not counted" read alike and are opposites.
 */
import { screen } from "@testing-library/react";

import { stubApi } from "../../test/apiFake";
import { aForecast } from "../../test/forecast";
import { mountScreen } from "../../test/mount";
import { CommittedScreen } from "./CommittedScreen";

function theScreen(month = "2026-12", forecast = aForecast()): void {
  stubApi({ "GET /forecast": { body: forecast } });
  mountScreen(<CommittedScreen />, {
    route: "/forecast/committed/:month",
    at: `/forecast/committed/${month}`,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the committed figure, taken apart", () => {
  it("FCT-R13 FCT-R26 draws every occurrence, and the total as a row of the same table", async () => {
    theScreen();

    expect(await screen.findByText("December 2026's committed figure, taken apart")).toBeDefined();
    // The header, the four dates, and the total — one table, so the figure cannot lose its bills.
    expect(screen.getAllByRole("row")).toHaveLength(6);
    for (const drawn of [
      "RENT — Northfield Property",
      "NETFLIX",
      "BROADBAND — Fibre Net",
      "PHONE — Cellu",
      "1 Dec 2026",
      "20 Dec 2026",
      "22 Dec 2026",
      "25 Dec 2026",
    ]) {
      expect(screen.getByText(drawn)).toBeDefined();
    }
    expect(screen.getAllByText("-$1,718.49").length).toBeGreaterThan(0);
    const total = screen.getAllByRole("row")[5];
    expect(total?.textContent).toContain("4 bills — the month's committed figure");
    expect(total?.textContent).toContain("-$1,718.49");
  });

  it("FCT-R11 draws a date past and unpaid as the exception it is, and nothing else that way", async () => {
    theScreen("2026-11");

    expect(await screen.findByText("November 2026's committed figure, taken apart")).toBeDefined();
    // RENT fell due on the 1st and nobody has paid it, so it counts in the month in progress...
    expect(
      screen.getAllByText("Past and still unpaid, so it counts in the month in progress (FCT-R11)"),
    ).toHaveLength(1);
    // ...and the other three fall due later in the month and count for the ordinary reason.
    expect(screen.getAllByText("A confirmed bill falls due in this month (FCT-R08)")).toHaveLength(3);
  });

  it("FCT-R05 refuses a month that is not one of the four, rather than drawing an empty figure", async () => {
    theScreen("2025-01");

    expect(await screen.findByText("That month is not in this forecast")).toBeDefined();
    expect(screen.getByText(/only covers November 2026 to February 2027/)).toBeDefined();
  });
});
