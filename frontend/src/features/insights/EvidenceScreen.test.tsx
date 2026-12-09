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
    const rows = within(await screen.findByRole("table", { name: "3 transactions" }));
    expect(screen.getByRole("heading", { level: 1, name: "What this is based on" })).toBeDefined();
    expect(screen.getByText("The transactions and months behind an insight.")).toBeDefined();

    // The month's own rows, their heading and the sum: `INS-R02` asks for rows, not for a count of them.
    expect(rows.getAllByRole("row")).toHaveLength(5);
    expect(rows.getByText("2 Dec 2026")).toBeDefined();
    expect(rows.getByText("TARGET")).toBeDefined();
    // The stored id goes: the sheet of 2026-12-09 leaves the description a member reads, and a row is
    // still resolvable to the transaction it names (`INS-R02`).
    expect(rows.queryByText("tx_8f21c9")).toBeNull();
    expect(rows.getByText("-$184.50")).toBeDefined();
    expect(rows.getByText("-$129.99")).toBeDefined();
    expect(rows.getByText("-$85.51")).toBeDefined();
    expect(rows.getByText("-$400.00")).toBeDefined();

    // The months the baseline is averaged from, and their own average — which is the figure the
    // sentence names, so the two cannot disagree (`INS-R03`).
    const months = within(
      screen.getByRole("table", { name: "The same days in each of the last three months" }),
    );
    expect(months.getAllByRole("row")).toHaveLength(5);
    expect(months.getByText("September 2026")).toBeDefined();
    expect(months.getByText("-$320.00")).toBeDefined();
    expect(months.getByText("-$280.00")).toBeDefined();
    // November's own spending and the average of the three are the same figure, and are drawn twice.
    expect(months.getAllByText("-$300.00")).toHaveLength(2);
  });

  it("INS-R04 INS-R29 draws the arithmetic the estimate is, from the two tables above", async () => {
    theScreen();

    expect(await screen.findByText("Could save")).toBeDefined();
    expect(screen.getByText("$400.00")).toBeDefined();
    expect(screen.getByText("$300.00")).toBeDefined();
    expect(screen.getByText("about $100.00 a month")).toBeDefined();
    expect(screen.getByText("a month — an estimate, not money already saved")).toBeDefined();
  });

  it("INS-R02 INS-R15 INS-R16 draws one table and no subtraction for a finding resting on bills", async () => {
    theScreen(theDuplicateFinding.insight.id);

    const rows = within(await screen.findByRole("table", { name: "2 bills" }));
    expect(rows.getAllByRole("row")).toHaveLength(4);
    expect(rows.getByText("NETFLIX")).toBeDefined();
    expect(rows.getByText("DISNEY PLUS")).toBeDefined();
    expect(rows.getByText("-$31.99")).toBeDefined();
    // No months behind it means no second table and no subtraction invented to fill the gap.
    expect(
      screen.queryByRole("table", { name: "The same days in each of the last three months" }),
    ).toBeNull();
    expect(screen.getByText("about $13.99 a month")).toBeDefined();
  });
});
