/**
 * One bill: its record, its twelve dates with the state of each, and the acts on a date.
 *
 * `docs/mocks/phase-05-bills/bill.html` and `link.html` are the reference. What is proved here is
 * that the record carries the facts `BIL-R10` names including the match text and the tolerance
 * (`BIL-R23`), that each date carries its own state as words (`BIL-R29`, `BIL-R31`), that a paid date
 * names the transaction behind it and offers Unlink (`BIL-R26`), that a skipped date says who skipped
 * it (`BIL-R30`), and that a Viewer is offered no act at all (`BIL-R15`).
 */
import { fireEvent, screen, waitFor } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { BillScreen } from "./BillScreen";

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

const NETFLIX = {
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
};

function occurrence(over: Record<string, unknown>): Record<string, unknown> {
  return {
    id: "o-1",
    bill_id: "b-1",
    due_date: "2026-11-05",
    expected_amount_minor: -1599,
    paid_transaction_id: null,
    skipped_at: null,
    skipped_by_member_id: null,
    created_at: "2026-10-08T00:00:00+00:00",
    state: "PAID",
    text: "Paid",
    ...over,
  };
}

const PAID_TX = {
  id: "tx-1",
  account_id: "a-2",
  posted_date: "2026-11-05",
  amount_minor: -1800,
  description: "NETFLIX",
  payee: null,
  note: null,
  category_id: null,
  origin: "MANUAL",
  source_id: null,
  fingerprint: null,
  excluded_from_reports: false,
  created_at: "2026-11-05T00:00:00+00:00",
  deleted_at: null,
  transfer_link_id: null,
  import_file_name: null,
  imported_by_member_id: null,
};

function theScreen(
  viewer = VIEWER,
  routes: Parameters<typeof stubApi>[0] = {},
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: viewer },
    "GET /accounts": {
      body: {
        accounts: [
          {
            id: "a-2",
            name: "Rewards Card",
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
      },
    },
    "GET /categories": {
      body: {
        categories: [
          {
            id: "cat-sub",
            name: "Subscriptions",
            kind: "EXPENSE",
            color: "chart-1",
            created_at: "2026-11-03T12:00:00+00:00",
          },
        ],
      },
    },
    "GET /bills/b-1": { body: { bill: NETFLIX } },
    "GET /bills/b-1/occurrences": {
      body: {
        occurrences: [
          occurrence({ id: "o-1", paid_transaction_id: "tx-1", state: "PAID", text: "Paid" }),
          occurrence({ id: "o-2", due_date: "2026-12-05", state: "DUE_SOON", text: "Due in 5 days" }),
          occurrence({
            id: "o-3",
            due_date: "2027-01-05",
            skipped_at: "2026-11-28T00:00:00+00:00",
            skipped_by_member_id: "m-2",
            state: "SKIPPED",
            text: "Skipped",
          }),
        ],
      },
    },
    "GET /transactions/tx-1": { body: { transaction: PAID_TX } },
    ...routes,
  });
}

function atTheBill(): ReturnType<typeof mountScreen> {
  return mountScreen(<BillScreen />, { route: "/bills/:billId", at: "/bills/b-1" });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("one bill", () => {
  it("BIL-R10 BIL-R23 BIL-R29 BIL-R31 draws the record and each date with its own state", async () => {
    theScreen();
    atTheBill();

    expect((await screen.findAllByText("NETFLIX")).length).toBeGreaterThan(0);
    expect(screen.getAllByText("Subscription").length).toBeGreaterThan(0);
    expect(screen.getByText("Its dates (3)")).toBeDefined();
    // `BIL-R10`, `BIL-R23`: the record names the match text and the tolerance as two amounts.
    expect(screen.getByText("10 per cent — -$14.39 to -$17.59")).toBeDefined();
    // `BIL-R29`, `BIL-R31`: each date carries its own state in words.
    expect(screen.getByText("Paid")).toBeDefined();
    expect(screen.getByText("Due in 5 days")).toBeDefined();
    expect(screen.getByText("Skipped")).toBeDefined();
    // The payment behind a settled date, read from the transactions area.
    expect(await screen.findByText("NETFLIX -$18.00")).toBeDefined();
    // `BIL-R30`: a skipped date names who skipped it.
    expect(screen.getByText("Skipped by m-2, 28 Nov 2026")).toBeDefined();
  });

  it("BIL-R21 BIL-R26 offers a member the acts, and unlinks against the date's own id", async () => {
    const api = theScreen(VIEWER, {
      "DELETE /bill-occurrences/o-1/link": {
        body: { occurrence: occurrence({ id: "o-1", paid_transaction_id: null }) },
      },
    });
    atTheBill();

    // `BIL-R21`: a confirmed bill can be paused.
    expect(await screen.findByRole("button", { name: "Pause it" })).toBeDefined();
    // `BIL-R26`: an open date can be linked or skipped.
    expect(screen.getAllByRole("button", { name: "Link a payment" }).length).toBeGreaterThan(0);
    expect(screen.getAllByRole("button", { name: "Skip" }).length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("button", { name: "Unlink" }));
    await waitFor(() => {
      expect(callsTo(api.calls, "/bill-occurrences/o-1/link").length).toBe(1);
    });
  });

  it("BIL-R15 offers a Viewer the read and no act", async () => {
    theScreen({ ...VIEWER, member: { ...VIEWER.member, role: "VIEWER" } });
    atTheBill();

    expect(await screen.findByText("Its dates (3)")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Pause it" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Unlink" })).toBeNull();
    expect(screen.queryByText("Change this bill")).toBeNull();
  });
});
