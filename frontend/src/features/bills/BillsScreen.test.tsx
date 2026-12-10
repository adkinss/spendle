/**
 * The bills list: the household's bills, soonest due first, each with the state of its next date.
 *
 * `docs/mocks/phase-05-bills/bills.html` is the reference. What is proved here is that a bill's row
 * carries its cadence, its amount, its next date with that date's own state in words (`BIL-R29`,
 * `BIL-R31`) and the bill's own state (`BIL-R21`), that the account and category names are drawn
 * under the bill (`BIL-R10`), that a Viewer is offered no control at all (`BIL-R15`), and the empty
 * and error states a read can be in.
 */
import { screen } from "@testing-library/react";

import { stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { BillsScreen } from "./BillsScreen";

const OWNER = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-03T12:00:00+00:00",
};
const VIEWER = {
  household: {
    id: "h-1",
    name: "The Smiths",
    currency: "USD",
    time_zone: "UTC",
    sync_hour: 6,
    created_at: "2026-11-03T12:00:00+00:00",
  },
  member: OWNER,
  time_zone: "UTC",
};

function aBill(over: Record<string, unknown>): Record<string, unknown> {
  return {
    id: "b-1",
    description: "NETFLIX",
    kind: "SUBSCRIPTION",
    expected_amount_minor: -1599,
    cadence: "MONTHLY",
    next_due_date: "2026-12-05",
    account_id: "a-2",
    category_id: "cat-sub",
    match_text: "NETFLIX",
    amount_tolerance_percent: 10,
    state: "CONFIRMED",
    candidate_id: null,
    created_at: "2026-10-08T00:00:00+00:00",
    ...over,
  };
}

function aNext(over: Record<string, unknown>): Record<string, unknown> {
  return {
    id: "o-1",
    bill_id: "b-1",
    due_date: "2026-12-05",
    expected_amount_minor: -1599,
    paid_transaction_id: null,
    skipped_at: null,
    skipped_by_member_id: null,
    created_at: "2026-10-08T00:00:00+00:00",
    state: "DUE_SOON",
    text: "Due in 5 days",
    ...over,
  };
}

const ACCOUNTS = {
  accounts: [
    {
      id: "a-2",
      name: "Rewards Card",
      reported_name: null,
      type: "CREDIT_CARD",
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
};
const CATEGORIES = {
  categories: [
    {
      id: "cat-sub",
      name: "Subscriptions",
      kind: "EXPENSE",
      color: "chart-1",
      created_at: "2026-11-03T12:00:00+00:00",
    },
  ],
};

function theScreen(viewer = VIEWER, routes: Parameters<typeof stubApi>[0] = {}): void {
  stubApi({
    "GET /me": { body: viewer },
    "GET /accounts": { body: ACCOUNTS },
    "GET /categories": { body: CATEGORIES },
    "GET /bills": {
      body: {
        bills: [
          { bill: aBill({}), next: aNext({}) },
          {
            bill: aBill({ id: "b-2", description: "INSURANCE", state: "PAUSED", cadence: "ANNUAL" }),
            next: aNext({ bill_id: "b-2", state: "PAUSED", text: "Paused" }),
          },
        ],
      },
    },
    ...routes,
  });
  mountScreen(<BillsScreen />, { route: "/bills", at: "/bills" });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the bills list", () => {
  it("BIL-R10 BIL-R21 BIL-R29 BIL-R31 draws each bill with its cadence, amount, next date and state", async () => {
    theScreen();

    expect(await screen.findByText("2 bills")).toBeDefined();
    // `BIL-R10`: the five columns the approved list draws, and the way in beside them.
    expect(screen.getByRole("columnheader", { name: "How often" })).toBeDefined();
    expect(screen.getByRole("columnheader", { name: "Amount" })).toBeDefined();
    expect(screen.getByRole("columnheader", { name: "Next due" })).toBeDefined();
    expect(screen.getByRole("columnheader", { name: "Status" })).toBeDefined();
    expect(screen.getByText("Add a bill")).toBeDefined();
    // `BIL-R10`: the name, and the account and category under it.
    expect(screen.getByText("NETFLIX")).toBeDefined();
    expect(screen.getAllByText("Rewards Card · Subscriptions").length).toBe(2);
    // `BIL-R10`, `BIL-R03`: the cadence keeps the day the next date falls on.
    expect(screen.getByText("Monthly on the 5th")).toBeDefined();
    // `BIL-R10`: the amount is the bill's expectation, drawn with its sign (`SPD-R08`).
    expect(screen.getAllByText("-$15.99").length).toBeGreaterThan(0);
    // `BIL-R29`, `BIL-R31`: the next date carries the state of that date in words.
    expect(screen.getAllByText("5 Dec 2026").length).toBeGreaterThan(0);
    expect(screen.getByText("Due in 5 days")).toBeDefined();
    // `BIL-R21`: a paused bill stays in the list with its own state.
    expect(screen.getAllByText("Paused").length).toBeGreaterThan(0);
    expect(screen.getByText("Yearly on the 5th")).toBeDefined();
  });

  it("BIL-R15 BIL-R36 BIL-R37 offers a Viewer the read and no control at all", async () => {
    const viewer = { ...VIEWER, member: { ...OWNER, role: "VIEWER" } };
    theScreen(viewer);

    // The data is read and drawn.
    expect(await screen.findByText("2 bills")).toBeDefined();
    expect(screen.getByText("NETFLIX")).toBeDefined();
    // Decision 13: no Add, and no link to open — the bill's name is the link for a member who may
    // act, and a Viewer is offered plain text. The control is absent, not disabled.
    expect(screen.queryByText("Add a bill")).toBeNull();
    expect(screen.queryByRole("link", { name: "NETFLIX" })).toBeNull();
    expect(screen.queryByRole("columnheader", { name: "Actions" })).toBeNull();
  });

  it("offers the two ways into an empty list to a member who may act", async () => {
    theScreen(VIEWER, { "GET /bills": { body: { bills: [] } } });

    expect(await screen.findByText("No bills yet")).toBeDefined();
    expect(screen.getByText("Confirm one Spendle found, or add one yourself.")).toBeDefined();
    expect(screen.getByText("See suggestions")).toBeDefined();
    // The header's control and the empty state's both offer the way in.
    expect(screen.getAllByText("Add a bill").length).toBe(2);
  });

  it("draws one short banner and a Try again when the read fails, never the server's sentence", async () => {
    theScreen(VIEWER, {
      "GET /bills": {
        status: 500,
        body: { error: { code: "internal_error", message: "The API did not answer this request (500)." } },
      },
    });

    expect(await screen.findByText("Couldn't load your bills.")).toBeDefined();
    // Section 2 of the plain-words sheet: a failed read is one short banner rather than the
    // server's own sentence, which says nothing a member can act on.
    expect(screen.queryByText("The API did not answer this request (500).")).toBeNull();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
    expect(screen.queryByText("2 bills")).toBeNull();
  });
});
