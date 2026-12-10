/**
 * Next 30 days: the dates the household's bills fall due on in the next thirty days.
 *
 * `docs/mocks/phase-05-bills/upcoming.html` is the reference. What is proved here is that the list
 * is of dates and not of bills — the same bill appears once per date (`BIL-R33`) — that each entry
 * names its bill, amount, date, state and account, and that a paused bill's date reads as paused
 * rather than as overdue (`BIL-R32`).
 */
import { screen } from "@testing-library/react";

import { stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { UpcomingScreen } from "./UpcomingScreen";

const VIEWER = {
  household: {
    id: "h-1",
    name: "The Smiths",
    currency: "USD",
    time_zone: "UTC",
    sync_hour: 6,
    created_at: "2026-11-03T12:00:00+00:00",
  },
  member: {
    id: "m-1",
    login_name: "sam",
    display_name: "Sam Rivera",
    role: "OWNER",
    status: "ACTIVE",
    created_at: "2026-11-03T12:00:00+00:00",
  },
  time_zone: "UTC",
};

function aBill(over: Record<string, unknown>): Record<string, unknown> {
  return {
    id: "b-3",
    description: "PAPER — Daily News",
    kind: "BILL",
    expected_amount_minor: -600,
    cadence: "WEEKLY",
    next_due_date: "2026-12-02",
    account_id: "a-1",
    category_id: null,
    match_text: "PAPER",
    amount_tolerance_percent: 10,
    state: "CONFIRMED",
    candidate_id: null,
    created_at: "2026-10-01T00:00:00+00:00",
    ...over,
  };
}

function anEntry(
  id: string,
  dueDate: string,
  state: string,
  text: string,
  over: Record<string, unknown> = {},
  amountMinor = -600,
): Record<string, unknown> {
  return {
    bill: aBill({ ...((over.bill ?? {}) as Record<string, unknown>), expected_amount_minor: amountMinor }),
    occurrence: {
      id,
      bill_id: "b-3",
      due_date: dueDate,
      expected_amount_minor: amountMinor,
      paid_transaction_id: null,
      skipped_at: null,
      skipped_by_member_id: null,
      created_at: "2026-10-01T00:00:00+00:00",
      state,
      text,
    },
  };
}

function theScreen(routes: Parameters<typeof stubApi>[0] = {}): void {
  stubApi({
    "GET /me": { body: VIEWER },
    "GET /accounts": {
      body: {
        accounts: [
          {
            id: "a-1",
            name: "Everyday Checking",
            reported_name: null,
            type: "CHECKING",
            institution_name: null,
            owner_member_id: "m-1",
            visibility: "SHARED",
            status: "ACTIVE",
            linked: true,
            opening_balance_minor: 0,
            created_at: "2026-11-03T12:00:00+00:00",
            balance: null,
          },
        ],
      },
    },
    "GET /categories": { body: { categories: [] } },
    "GET /bills/upcoming": {
      body: {
        entries: [
          anEntry("o-1", "2026-12-02", "DUE_SOON", "Due in 2 days"),
          anEntry("o-2", "2026-12-09", "UPCOMING", "Upcoming"),
          anEntry(
            "o-3",
            "2026-12-18",
            "PAUSED",
            "Paused",
            { bill: { id: "b-9", description: "INSURANCE", state: "PAUSED" } },
            -14200,
          ),
        ],
      },
    },
    ...routes,
  });
  mountScreen(<UpcomingScreen />, { route: "/bills/upcoming", at: "/bills/upcoming" });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the next thirty days", () => {
  it("BIL-R33 BIL-R32 lists each date with its bill, amount, state and account", async () => {
    theScreen();

    expect(await screen.findByText("3 due dates")).toBeDefined();
    expect(
      screen.getByText("Bills due in the next 30 days, in date order."),
    ).toBeDefined();
    expect(screen.getByRole("columnheader", { name: "Status" })).toBeDefined();
    const rows = screen.getAllByRole("row");
    expect(rows).toHaveLength(4); // the header and three dates

    // The same bill appears once per date, which is what makes the list of dates and not of bills.
    expect(screen.getAllByText("PAPER — Daily News").length).toBe(2);
    expect(screen.getByText("2 Dec 2026")).toBeDefined();
    expect(screen.getByText("Due in 2 days")).toBeDefined();
    expect(screen.getByText("Upcoming")).toBeDefined();
    // `BIL-R32`: a paused bill's date reads as paused, not as overdue.
    expect(screen.getByText("Paused")).toBeDefined();
    expect(screen.getAllByText("Everyday Checking").length).toBeGreaterThan(0);
    expect(screen.getAllByText("-$6.00").length).toBe(2);
    expect(
      screen.getByText("Paid and skipped dates aren't shown — they need nothing from you."),
    ).toBeDefined();
  });

  it("says so when nothing falls due in the thirty days", async () => {
    theScreen({ "GET /bills/upcoming": { body: { entries: [] } } });

    expect(await screen.findByText("Nothing due in the next 30 days")).toBeDefined();
  });

  it("draws one short banner and a Try again when the read fails", async () => {
    theScreen({
      "GET /bills/upcoming": {
        status: 500,
        body: { error: { code: "internal_error", message: "The API did not answer this request (500)." } },
      },
    });

    expect(await screen.findByText("Couldn't load the due dates.")).toBeDefined();
    expect(screen.queryByText("The API did not answer this request (500).")).toBeNull();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
  });
});
