/**
 * Dismissed: the groups a member has answered "no" to, and the restore.
 *
 * `docs/mocks/phase-05-bills/dismissed.html` is the reference. What is proved here is that a
 * dismissal is drawn against its three keys — the merchant, the account and the cadence — with who
 * dismissed it, when, and the date it comes back (`BIL-R11`, `BIL-R12`), and that Restore records the
 * end of that dismissal against its own id.
 */
import { fireEvent, screen, waitFor } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { DismissedScreen } from "./DismissedScreen";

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

const THE_DISMISSAL = {
  id: "dis-1",
  merchant: "CINEMA CLUB",
  account_id: "a-2",
  cadence: "MONTHLY",
  dismissed_by_member_id: "m-2",
  dismissed_at: "2026-10-14T09:00:00+00:00",
  keeps_it_away_until: "2027-04-14T09:00:00+00:00",
  in_force: true,
  restored_by_member_id: null,
  restored_at: null,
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
    "GET /bill-dismissals": { body: { dismissals: [THE_DISMISSAL] } },
    ...routes,
  });
}

function atTheDismissals(): ReturnType<typeof mountScreen> {
  return mountScreen(<DismissedScreen />, { route: "/bills/dismissed", at: "/bills/dismissed" });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the dismissed screen", () => {
  it("BIL-R11 BIL-R12 draws each dismissal against its three keys and its window", async () => {
    theScreen();
    atTheDismissals();

    expect(await screen.findByText("1 dismissed")).toBeDefined();
    expect(
      screen.getByText(
        "Suggestions you've said no to. They don't come back for six months, and you can restore one at any time.",
      ),
    ).toBeDefined();
    // The five columns the approved dismissed.html draws, plus the act for a member who may take it.
    expect(screen.getByRole("columnheader", { name: "How often" })).toBeDefined();
    expect(screen.getByRole("columnheader", { name: "Dismissed" })).toBeDefined();
    expect(screen.getByRole("columnheader", { name: "Comes back" })).toBeDefined();
    expect(screen.getByText("CINEMA CLUB")).toBeDefined();
    expect(screen.getByText("Monthly")).toBeDefined();
    expect(screen.getByText("Rewards Card")).toBeDefined();
    // Who dismissed it — a member id, shortened, and the day (`IDN-R38`, `SPD-R05`).
    expect(screen.getByText("m-2, 14 Oct 2026")).toBeDefined();
    // The date the window comes off (`BIL-R12`).
    expect(screen.getByText("14 Apr 2027")).toBeDefined();
    expect(
      screen.getByText(
        "Dismissing is about one merchant, one account and one schedule together, so the same merchant on another account is unaffected. Restore puts it back in To confirm.",
      ),
    ).toBeDefined();
  });

  it("BIL-R12 reads a dismissal whose window has run out as back in the suggestions", async () => {
    theScreen({
      "GET /bill-dismissals": {
        body: { dismissals: [{ ...THE_DISMISSAL, in_force: false, restored_at: null }] },
      },
    });
    atTheDismissals();

    expect(await screen.findByText("1 dismissed")).toBeDefined();
    expect(screen.getByText("back in suggestions")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Restore" })).toBeNull();
  });

  it("BIL-R12 restores a dismissal against its own id", async () => {
    const api = theScreen({
      "POST /bill-dismissals/dis-1/restore": {
        body: {
          dismissal: {
            ...THE_DISMISSAL,
            in_force: false,
            restored_by_member_id: "m-1",
            restored_at: "2026-11-30T09:00:00+00:00",
          },
        },
      },
    });
    atTheDismissals();

    fireEvent.click(await screen.findByRole("button", { name: "Restore" }));
    await waitFor(() => {
      expect(callsTo(api.calls, "/bill-dismissals/dis-1/restore").length).toBe(1);
    });
  });

  it("says so when nothing has been dismissed", async () => {
    theScreen({ "GET /bill-dismissals": { body: { dismissals: [] } } });
    atTheDismissals();

    expect(await screen.findByText("Nothing dismissed")).toBeDefined();
    expect(screen.getByText("Suggestions you say no to are listed here.")).toBeDefined();
    expect(screen.getByText("See suggestions")).toBeDefined();
  });

  it("draws one short banner and a Try again when the read fails", async () => {
    theScreen({
      "GET /bill-dismissals": {
        status: 500,
        body: { error: { code: "internal_error", message: "The API did not answer this request (500)." } },
      },
    });
    atTheDismissals();

    expect(await screen.findByText("Couldn't load your dismissals.")).toBeDefined();
    expect(screen.queryByText("The API did not answer this request (500).")).toBeNull();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
  });
});
