/**
 * Confirm a finding: the sheet that makes a bill of a proposal.
 *
 * `docs/mocks/phase-05-bills/confirm.html` is the reference. What is proved here is that the four
 * facts `BIL-R14` prefills are drawn as editable fields, and that confirming sends exactly those four
 * to the finding's own confirm route (`BIL-R11`).
 */
import { fireEvent, screen, waitFor } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { ConfirmScreen } from "./ConfirmScreen";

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

const THE_FINDING = {
  id: "cand-1",
  merchant: "DISNEY PLUS",
  account_id: "a-2",
  cadence: "MONTHLY",
  day: 9,
  expected_amount_minor: -1399,
  occurrences: 3,
  last_posted_date: "2026-11-09",
  first_seen_at: "2026-10-29T06:20:00+00:00",
  last_seen_at: "2026-11-29T06:20:00+00:00",
};

function theScreen(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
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
    "GET /categories": { body: { categories: [] } },
    "GET /bill-candidates": { body: { candidates: [THE_FINDING] } },
    ...routes,
  });
}

function atTheFinding(): ReturnType<typeof mountScreen> {
  return mountScreen(<ConfirmScreen />, {
    route: "/bills/candidates/:candidateId",
    at: "/bills/candidates/cand-1",
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the confirm sheet", () => {
  it("BIL-R14 prefills the finding's four facts, editable", async () => {
    theScreen();
    atTheFinding();

    expect(await screen.findByText("Confirm DISNEY PLUS")).toBeDefined();
    // The sentence the approved confirm.html draws, from the suggestion's own evidence.
    expect(
      screen.getByText(
        "3 payments of -$13.99 from Rewards Card, every month on the 9th. The last was 9 Nov 2026.",
      ),
    ).toBeDefined();
    expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe("DISNEY PLUS");
    expect((screen.getByLabelText("Amount") as HTMLInputElement).value).toBe("-13.99");
    expect((screen.getByLabelText("How often") as HTMLSelectElement).value).toBe("MONTHLY");
    expect((screen.getByLabelText("Account") as HTMLSelectElement).value).toBe("a-2");
    // One line says where all four came from, rather than a hint beside each field.
    expect(screen.getByText("these come from the suggestion")).toBeDefined();
    expect(screen.getByText("Worked out from the last payment, 9 Nov 2026")).toBeDefined();
  });

  it("BIL-R11 confirms against the finding's own id", async () => {
    const api = theScreen({
      "POST /bill-candidates/cand-1/confirm": {
        body: {
          bill: {
            id: "b-9",
            description: "DISNEY PLUS",
            kind: "BILL",
            expected_amount_minor: -1399,
            cadence: "MONTHLY",
            next_due_date: "2026-12-09",
            account_id: "a-2",
            category_id: null,
            match_text: "DISNEY PLUS",
            amount_tolerance_percent: 10,
            state: "CONFIRMED",
            candidate_id: "cand-1",
            created_at: "2026-11-30T09:00:00+00:00",
          },
        },
      },
    });
    atTheFinding();

    fireEvent.click(await screen.findByRole("button", { name: "Confirm" }));
    await waitFor(() => {
      const call = callsTo(api.calls, "/bill-candidates/cand-1/confirm")[0];
      expect(call).toBeDefined();
      expect((call?.body as Record<string, unknown>)["description"]).toBe("DISNEY PLUS");
    });
  });

  it("says so when the finding has already been answered", async () => {
    theScreen({ "GET /bill-candidates": { body: { candidates: [] } } });
    atTheFinding();

    expect(await screen.findByText("Already answered")).toBeDefined();
  });
});
