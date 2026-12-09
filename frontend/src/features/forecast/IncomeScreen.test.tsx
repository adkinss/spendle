/**
 * The projected income of one period, computed the same way as its spending.
 *
 * `docs/mocks/phase-06-forecast/income.html` is the reference. `FCT-R19` is the whole point of this
 * screen: income is projected by exactly the arithmetic spending is — the same months, the same
 * subtraction, the same scaling for the month still running (`FCT-R16`) — so the two screens are one
 * table over two lists, and neither can drift from the other. `FCT-R20` is why the months it averaged
 * are named here, and `FCT-R21` why every category is a row: a total can be taken apart.
 */
import { screen } from "@testing-library/react";

import { stubApi } from "../../test/apiFake";
import { aForecast } from "../../test/forecast";
import { mountScreen } from "../../test/mount";
import { IncomeScreen } from "./IncomeScreen";

function theScreen(month = "2026-12", forecast = aForecast()): void {
  stubApi({ "GET /forecast": { body: forecast } });
  mountScreen(<IncomeScreen />, {
    route: "/forecast/income/:month",
    at: `/forecast/income/${month}`,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the projected income", () => {
  it("FCT-R19 FCT-R21 draws the income categories by the same arithmetic as the spending", async () => {
    theScreen();

    expect(await screen.findByText("Estimated income in December 2026")).toBeDefined();
    const [header, salary, interest, total] = screen.getAllByRole("row");
    expect(header?.textContent).toContain("Already counted");
    expect(header?.textContent).toContain("Estimated");
    expect(salary?.textContent).toContain("Salary");
    expect(salary?.textContent).toContain("+$5,250.00");
    expect(interest?.textContent).toContain("Interest");
    expect(interest?.textContent).toContain("+$30.00");
    expect(total?.textContent).toContain("Total (2 income categories)");
    expect(total?.textContent).toContain("+$5,280.00");
  });

  it("FCT-R16 FCT-R20 scales the month in progress and names the months averaged", async () => {
    theScreen("2026-11");

    await screen.findByText("Estimated income in November 2026");
    const salary = screen.getAllByRole("row")[1];
    expect(salary?.textContent).toContain("+$2,800.00");
    expect(screen.getByText(/Averaged over Aug–Oct 2026\./)).toBeDefined();
    expect(screen.getByText(/Only the 16 days left in November are estimated\./)).toBeDefined();
  });
});
