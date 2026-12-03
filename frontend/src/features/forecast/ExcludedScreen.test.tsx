/**
 * What is not counted: the four ways an occurrence is kept out of a committed figure.
 *
 * `docs/mocks/phase-06-forecast/excluded.html` is the reference. A forecast carries the dates it
 * counts and the evidence for them (`FCT-R13`) and says nothing about the ones it left out, so this
 * screen reads the bills area's own answers for them — the household's bills (`BIL-R10`) and their
 * dates with the state each is in (`BIL-R29`, `BIL-R31`) — and names the rule that keeps each one out
 * (`FCT-R09`, `FCT-R10`). The fourth way is a *silence* rather than a row of data (decision 12), and
 * `FCT-R11`'s overdue date is the opposite of an exclusion, so it is drawn apart from them.
 */
import { screen } from "@testing-library/react";

import { stubApi } from "../../test/apiFake";
import { aForecast } from "../../test/forecast";
import { mountScreen } from "../../test/mount";
import { ExcludedScreen } from "./ExcludedScreen";

function aBill(id: string, description: string, state: string): Record<string, unknown> {
  return {
    bill: {
      id,
      description,
      kind: "BILL",
      expected_amount_minor: -160000,
      cadence: "MONTHLY",
      next_due_date: "2026-11-20",
      account_id: "a-1",
      category_id: "c-housing",
      match_text: description,
      amount_tolerance_percent: 10,
      state,
      candidate_id: null,
      created_at: "2026-10-01T00:00:00+00:00",
    },
    next: null,
  };
}

function anOccurrence(id: string, billId: string, dueDate: string, over = {}): Record<string, unknown> {
  return {
    id,
    bill_id: billId,
    due_date: dueDate,
    expected_amount_minor: -160000,
    paid_transaction_id: null,
    skipped_at: null,
    skipped_by_member_id: null,
    created_at: "2026-10-01T00:00:00+00:00",
    state: "UPCOMING",
    text: "Upcoming",
    ...over,
  };
}

function theScreen(): void {
  stubApi({
    "GET /forecast": { body: aForecast() },
    "GET /bills": {
      body: {
        bills: [
          aBill("b-1", "RENT — Northfield Property", "CONFIRMED"),
          aBill("b-2", "PHONE — Cellu", "CONFIRMED"),
          aBill("b-3", "INSURANCE — Northfield Mutual", "PAUSED"),
        ],
      },
    },
    "GET /bills/b-1/occurrences": {
      body: {
        occurrences: [
          anOccurrence("o-1", "b-1", "2026-10-01", { paid_transaction_id: "t-1", state: "PAID" }),
          anOccurrence("o-2", "b-1", "2026-11-01"),
        ],
      },
    },
    "GET /bills/b-2/occurrences": {
      body: {
        occurrences: [
          anOccurrence("o-3", "b-2", "2026-12-22", {
            skipped_at: "2026-12-03T12:00:00+00:00",
            skipped_by_member_id: "m-1",
            state: "SKIPPED",
          }),
        ],
      },
    },
    "GET /bills/b-3/occurrences": {
      body: { occurrences: [anOccurrence("o-4", "b-3", "2026-12-05", { state: "PAUSED" })] },
    },
  });
  mountScreen(<ExcludedScreen />, { route: "/forecast/excluded", at: "/forecast/excluded" });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("what is not counted", () => {
  it("FCT-R09 FCT-R10 draws the three the household's own bills hold, each with its rule", async () => {
    theScreen();

    expect(await screen.findByText("The four ways an occurrence is not counted")).toBeDefined();
    // The paid one, the skipped one, and the paused bill's date — the three this household holds.
    expect(screen.getByText("RENT — Northfield Property, 1 Oct 2026")).toBeDefined();
    expect(screen.getByText("paid by a transaction")).toBeDefined();
    expect(screen.getByText("no — it already happened (FCT-R10)")).toBeDefined();
    expect(screen.getByText("PHONE — Cellu, 22 Dec 2026")).toBeDefined();
    expect(screen.getByText("skipped by a member")).toBeDefined();
    expect(screen.getByText("no — a member said so (FCT-R10)")).toBeDefined();
    expect(screen.getByText("INSURANCE — Northfield Mutual, 5 Dec 2026")).toBeDefined();
    expect(screen.getByText("its bill is paused")).toBeDefined();
    expect(screen.getByText("no — a paused bill commits nothing (FCT-R09)")).toBeDefined();
    // A date that is none of those three is not in this table: the header, the three rows and the
    // silence the fourth way is drawn as.
    expect(screen.getAllByRole("row")).toHaveLength(5);
  });

  it("FCT-R14 SPD-R12 draws an account the member may not read as a silence, not an absence", async () => {
    theScreen();

    await screen.findByText("The four ways an occurrence is not counted");
    expect(screen.getByText("An account you may not read")).toBeDefined();
    expect(
      screen.getByText(
        "never named, and never counted as missing — naming it would reveal it exists (`FCT-R14`, `SPD-R12`)",
      ),
    ).toBeDefined();
    // Nothing here names an account or an amount from one: the rows are bills and their rules.
    expect(screen.queryByText(/Everyday Checking/)).toBeNull();
  });

  it("FCT-R11 draws the overdue date the answer does count, apart from the ones it does not", async () => {
    theScreen();

    expect(await screen.findByText("The one that counts although it looks past")).toBeDefined();
    expect(screen.getByText("RENT — Northfield Property, 1 Nov 2026")).toBeDefined();
    expect(
      screen.getByText("yes — it counts in the month in progress (`FCT-R11`)"),
    ).toBeDefined();
  });
});
