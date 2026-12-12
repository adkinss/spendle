/**
 * One bill: its record, its twelve dates with the state of each, and the acts on a date.
 *
 * `docs/mocks/phase-05-bills/bill.html` and `link.html` are the reference. What is proved here is
 * that the record carries the facts `BIL-R10` names including the match text and the tolerance
 * (`BIL-R23`), that each date carries its own state as words (`BIL-R29`, `BIL-R31`), that a paid date
 * names the transaction behind it and offers Unlink (`BIL-R26`), that a skipped date says who skipped
 * it (`BIL-R30`), and that a Viewer is offered no act at all (`BIL-R15`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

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
    expect(screen.getByText("Due dates")).toBeDefined();
    // `BIL-R29`, `BIL-R31`: the four columns the approved bill.html draws.
    expect(screen.getByRole("columnheader", { name: "Amount" })).toBeDefined();
    expect(screen.getByRole("columnheader", { name: "Status" })).toBeDefined();
    expect(screen.getByRole("columnheader", { name: "Paid by" })).toBeDefined();
    expect(screen.queryByRole("columnheader", { name: "Expected" })).toBeNull();
    // `BIL-R10`, `BIL-R23`: the record names the payment name to match and the allowed difference as
    // two amounts.
    expect(screen.getByText("Matches payments named")).toBeDefined();
    expect(screen.getByText("Allowed difference")).toBeDefined();
    expect(screen.getByText("10% — -$14.39 to -$17.59")).toBeDefined();
    // `BIL-R29`, `BIL-R31`: each date carries its own state in words.
    expect(screen.getByText("Paid")).toBeDefined();
    expect(screen.getByText("Due in 5 days")).toBeDefined();
    expect(screen.getByText("Skipped")).toBeDefined();
    // The payment behind a settled date, read from the transactions area.
    expect(await screen.findByText("NETFLIX -$18.00")).toBeDefined();
    // `BIL-R30`: a skipped date names who skipped it.
    expect(screen.getByText("Skipped by m-2, 28 Nov 2026")).toBeDefined();
    // An open date's payment cell reads as a dash rather than as a sentence about nothing yet.
    expect(screen.queryByText("nothing yet")).toBeNull();
    expect(screen.getAllByText("—").length).toBeGreaterThan(0);
    // The record's own field names, in the words the approved Details list uses.
    expect(screen.getByText("Name")).toBeDefined();
    expect(screen.getByText("How often")).toBeDefined();
    expect(screen.getByText("Next due")).toBeDefined();
    expect(screen.getByText("Came from")).toBeDefined();
    expect(screen.queryByText("Description")).toBeNull();
    expect(screen.queryByText("Expected amount")).toBeNull();
  });

  it("BIL-R22 words each reason a payment near a date did not pay it", async () => {
    theScreen(VIEWER, {
      "GET /bill-occurrences/o-2/link-candidates": {
        body: {
          candidates: [
            {
              transaction_id: "tx-9",
              account_id: "a-2",
              posted_date: "2026-12-04",
              amount_minor: -1609,
              description: "NETFLIX",
              left_out_of_reports: false,
              failed: ["WITHIN_TOLERANCE"],
            },
            {
              transaction_id: "tx-10",
              account_id: "a-2",
              posted_date: "2026-12-05",
              amount_minor: -1599,
              description: "DISNEY PLUS",
              left_out_of_reports: false,
              failed: ["MATCH_TEXT", "SAME_ACCOUNT"],
            },
          ],
        },
      },
    });
    atTheBill();

    // The fixture's first open date is the only one with a candidate read stubbed, so exactly one
    // payment can be linked, and the panel opens on the date's own id.
    const opens = await screen.findAllByRole("button", { name: "Link a payment" });
    expect(opens).toHaveLength(1);
    fireEvent.click(opens[0] as HTMLElement);
    expect(await screen.findByText("Possible payments (2)")).toBeDefined();
    // `BIL-R22`: the reason names what it is about, and the payment name that did not match.
    expect(screen.getByText("amount is out")).toBeDefined();
    expect(screen.getByText("name doesn't match NETFLIX; different account")).toBeDefined();
    expect(
      screen.getByText(
        "Linking a payment is your own act: a payment the allowed difference refuses never pays a date on its own.",
      ),
    ).toBeDefined();
  });

  it("BIL-R21 BIL-R26 offers a member the acts, and unlinks against the date's own id", async () => {
    const api = theScreen(VIEWER, {
      "DELETE /bill-occurrences/o-1/link": {
        body: { occurrence: occurrence({ id: "o-1", paid_transaction_id: null }) },
      },
    });
    atTheBill();

    // `BIL-R21`: a confirmed bill can be paused, edited and its prices read.
    expect(await screen.findByRole("button", { name: "Pause" })).toBeDefined();
    expect(screen.getByText("Edit")).toBeDefined();
    expect(screen.getByText("Price history")).toBeDefined();
    // `BIL-R26`: an open date can be linked or skipped.
    expect(screen.getAllByRole("button", { name: "Link a payment" }).length).toBeGreaterThan(0);
    expect(screen.getAllByRole("button", { name: "Skip" }).length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("button", { name: "Unlink" }));
    // `BIL-R39`: the row's own press asks first, and the link goes on the confirmation's own press.
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Unlink the payment" }),
    );
    await waitFor(() => {
      expect(callsTo(api.calls, "/bill-occurrences/o-1/link").length).toBe(1);
    });
  });

  it("BIL-S38 BIL-R39 asks before a payment is unlinked, and names the act", async () => {
    // The dates answer with the date unpaid once the link has gone, so "the occurrence reads as unpaid"
    // is read off the table rather than off the call the screen made (`BIL-R26`, `BIL-R29`).
    let unlinked = false;
    const api = theScreen(VIEWER, {
      "GET /bills/b-1/occurrences": () => ({
        body: {
          occurrences: [
            unlinked
              ? occurrence({ id: "o-1", state: "OVERDUE", text: "Overdue" })
              : occurrence({ id: "o-1", paid_transaction_id: "tx-1", state: "PAID", text: "Paid" }),
          ],
        },
      }),
      "DELETE /bill-occurrences/o-1/link": () => {
        unlinked = true;
        return { body: { occurrence: occurrence({ id: "o-1" }) } };
      },
    });
    atTheBill();

    expect(await screen.findByText("Paid")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Unlink" }));

    // The link still stands, and the confirmation names the act.
    expect(callsTo(api.calls, "/bill-occurrences/o-1/link").length).toBe(0);
    expect(screen.getByText("Paid")).toBeDefined();
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Unlink this payment?")).toBeDefined();
    expect(within(dialog).getByText(/The transaction stops paying this bill/)).toBeDefined();

    // A cancelled confirmation sends nothing and leaves the date paid.
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(callsTo(api.calls, "/bill-occurrences/o-1/link").length).toBe(0);
    expect(screen.getByText("Paid")).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Unlink" }));
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Unlink the payment" }),
    );

    await waitFor(() => {
      expect(callsTo(api.calls, "/bill-occurrences/o-1/link").length).toBe(1);
    });
    // The date reads as unpaid and the transaction is still in its account: the date offers the two
    // acts an open date offers, which is what "the transaction stays in its account" leaves behind.
    await waitFor(() => {
      expect(screen.queryByText("Paid")).toBeNull();
    });
    expect(await screen.findByText("Overdue")).toBeDefined();
    expect(screen.getAllByRole("button", { name: "Link a payment" }).length).toBe(1);
  });

  it("BIL-R15 offers a Viewer the read and no act", async () => {
    theScreen({ ...VIEWER, member: { ...VIEWER.member, role: "VIEWER" } });
    atTheBill();

    expect(await screen.findByText("Due dates")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Pause" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Unlink" })).toBeNull();
    expect(screen.queryByText("Edit")).toBeNull();
  });
});
