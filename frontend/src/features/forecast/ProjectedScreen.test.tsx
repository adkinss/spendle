/**
 * The projected spending of one period, category by category.
 *
 * `docs/mocks/phase-06-forecast/projected.html` is the reference, and its decision 10 is the shape
 * here: a category whose whole average is a committed bill projects nothing and is **left out**
 * rather than drawn as a row of noughts (`FCT-R17`), and the note names that it was. `FCT-R15`'s
 * subtraction is drawn as its own column, because that is the arithmetic a member is being shown:
 * the months' average, less the committed amount of those same months, is what is left to project.
 * `FCT-R21` is why the total row is a figure of the answer rather than a sum this screen made: a
 * total that a screen added up would be a second computation.
 */
import { screen } from "@testing-library/react";

import { stubApi } from "../../test/apiFake";
import { aForecast } from "../../test/forecast";
import { mountScreen } from "../../test/mount";
import { ProjectedScreen } from "./ProjectedScreen";

function theScreen(month = "2026-12", forecast = aForecast()): void {
  stubApi({ "GET /forecast": { body: forecast } });
  mountScreen(<ProjectedScreen />, {
    route: "/forecast/projected/:month",
    at: `/forecast/projected/${month}`,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the projected spending, category by category", () => {
  it("FCT-R15 FCT-R21 draws each category's average, its committed part and what is left", async () => {
    theScreen();

    expect(await screen.findByText("Estimated spending in December 2026")).toBeDefined();
    const [header, groceries, subscriptions, total] = screen.getAllByRole("row");
    expect(header?.textContent).toContain("3-month average");
    expect(header?.textContent).toContain("Already counted");
    expect(header?.textContent).toContain("Estimated");
    expect(groceries?.textContent).toContain("Groceries");
    expect(groceries?.textContent).toContain("-$330.00");
    expect(subscriptions?.textContent).toContain("Subscriptions");
    expect(subscriptions?.textContent).toContain("-$95.99");
    expect(subscriptions?.textContent).toContain("-$15.99");
    expect(subscriptions?.textContent).toContain("-$80.00");
    // The total is the period's own projected figure, which is the sum of the rows drawn.
    expect(total?.textContent).toContain("Total (2 categories)");
    expect(total?.textContent).toContain("-$410.00");
  });

  it("FCT-R17 FCT-R18 leaves out a category that projects nothing, and says which", async () => {
    theScreen();

    await screen.findByText("Estimated spending in December 2026");
    // Housing's whole average is the committed rent, so it is left out rather than drawn as noughts.
    expect(screen.queryByText("Housing")).toBeNull();
    expect(
      screen.getByText(/Housing isn't listed: its bills already account for all of it\./),
    ).toBeDefined();
    expect(screen.getByText(/A bill already counted isn't counted twice\./)).toBeDefined();
    expect(
      screen.getByText("What each category usually spends, less the bills already counted."),
    ).toBeDefined();
  });

  it("FCT-R16 FCT-R20 scales the month in progress, and names the months it averaged", async () => {
    theScreen("2026-11");

    await screen.findByText("Estimated spending in November 2026");
    const groceries = screen.getAllByRole("row")[1];
    // The average is a whole month's; the projection is the 16 days the month has left of it.
    expect(groceries?.textContent).toContain("-$330.00");
    expect(groceries?.textContent).toContain("-$176.00");
    expect(screen.getByText(/Only the 16 days left in November are estimated\./)).toBeDefined();
    expect(screen.getByText(/Averaged over Aug–Oct 2026\./)).toBeDefined();
  });

  it("FCT-R05 refuses a month that is not one of the four", async () => {
    theScreen("2025-01");

    expect(await screen.findByText("That month is not in this forecast")).toBeDefined();
  });
});
