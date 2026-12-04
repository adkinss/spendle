/**
 * The evidence behind one finding: the rows themselves, and the arithmetic the estimate is.
 *
 * `docs/mocks/phase-07-insights/evidence.html` is the reference. What is proved here is that the rows
 * are **the rows** and not a summary of them (`INS-R02`, `INS-S02`) — each one resolvable to the
 * transaction or the month it names, with the id the engine stored — that the tables come to the figures
 * the finding's sentence names, so `INS-R03` holds where a member can check it, and that the estimate is
 * drawn as the subtraction of those two tables (`INS-R04`, `INS-R29`).
 *
 * The second shape is read out in full too: a finding resting on bills has no months behind it, so it
 * gets one table rather than an empty one, and no subtraction is invented to fill the gap.
 */
import { screen, within } from "@testing-library/react";

import { stubApi } from "../../test/apiFake";
import { theApi, theDuplicateFinding, theShoppingFinding } from "../../test/insights";
import { mountScreen } from "../../test/mount";
import { EvidenceScreen } from "./EvidenceScreen";

const THE_ID = theShoppingFinding.insight.id;

function theScreen(insightId = THE_ID): void {
  stubApi(theApi());
  mountScreen(<EvidenceScreen />, {
    route: "/insights/:insight_id/evidence",
    at: `/insights/${insightId}/evidence`,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the evidence behind one finding", () => {
  it("INS-R02 INS-R03 INS-R14 INS-S02 INS-S03 lists the rows, their sum and the months behind them", async () => {
    theScreen();

    // The table is what only the answer brings, so it is what is waited for: the heading is drawn
    // while the rows are on their way.
    const rows = within(
      await screen.findByRole("table", { name: "The rows this finding rests on" }),
    );
    expect(
      screen.getByRole("heading", { level: 1, name: "The evidence behind one finding" }),
    ).toBeDefined();
    expect(screen.getByText(/CATEGORY_ABOVE_USUAL/)).toBeDefined();

    // The month's own rows, their heading and the sum: `INS-R02` asks for rows, not for a count of them.
    expect(rows.getAllByRole("row")).toHaveLength(5);
    expect(rows.getByText("2 Dec 2026")).toBeDefined();
    expect(rows.getByText("TARGET")).toBeDefined();
    // The id the engine stored is printed, which is what makes the row resolvable (`INS-R02`).
    expect(rows.getByText("tx_8f21c9")).toBeDefined();
    expect(rows.getByText("-$184.50")).toBeDefined();
    expect(rows.getByText("-$129.99")).toBeDefined();
    expect(rows.getByText("-$85.51")).toBeDefined();
    expect(rows.getByText("-$400.00")).toBeDefined();

    // The months the baseline is averaged from, and their own average — which is the figure the
    // sentence names, so the two cannot disagree (`INS-R03`).
    const months = within(screen.getByRole("table", { name: "The months it is measured against" }));
    expect(months.getAllByRole("row")).toHaveLength(5);
    expect(months.getByText("September 2026")).toBeDefined();
    expect(months.getByText("-$320.00")).toBeDefined();
    expect(months.getByText("-$280.00")).toBeDefined();
    // November's own spending and the average of the three are the same figure, and are drawn twice.
    expect(months.getAllByText("-$300.00")).toHaveLength(2);

    // And the way back to the finding the rows are behind (decision 7).
    expect(
      screen.getByRole("link", { name: "the finding itself" }).getAttribute("href"),
    ).toBe(`/insights/${THE_ID}`);
  });

  it("INS-R04 INS-R29 draws the arithmetic the estimate is, from the two tables above", async () => {
    theScreen();

    expect(await screen.findByText("What the estimate is")).toBeDefined();
    expect(screen.getByText("$400.00")).toBeDefined();
    expect(screen.getByText("$300.00")).toBeDefined();
    expect(screen.getByText("$100.00 a month, an estimate")).toBeDefined();
    expect(screen.getByText(/Whole minor units, derived from the two tables above/)).toBeDefined();
  });

  it("INS-R02 INS-R15 INS-R16 draws one table and no subtraction for a finding resting on bills", async () => {
    theScreen(theDuplicateFinding.insight.id);

    const rows = within(
      await screen.findByRole("table", { name: "The rows this finding rests on" }),
    );
    expect(rows.getAllByRole("row")).toHaveLength(4);
    expect(rows.getByText("NETFLIX")).toBeDefined();
    expect(rows.getByText("DISNEY PLUS")).toBeDefined();
    expect(rows.getByText("-$31.99")).toBeDefined();
    // No months behind it means no second table and no subtraction invented to fill the gap.
    expect(screen.queryByRole("table", { name: "The months it is measured against" })).toBeNull();
    expect(screen.getByText("$13.99 a month, an estimate")).toBeDefined();
  });
});
