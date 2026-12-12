/**
 * To confirm: the groups detection found, as their evidence, with the two answers a member has.
 *
 * `docs/mocks/phase-05-bills/candidates.html` is the reference. What is proved here is that a
 * finding is drawn as its evidence — the merchant, the account, the cadence and the day it keeps,
 * the number of rows and the amount of the most recent one (`BIL-R07`) — and that Dismiss records the
 * household's no against that finding (`BIL-R11`, `BIL-R12`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { CandidatesScreen } from "./CandidatesScreen";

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

function atTheFindings(): ReturnType<typeof mountScreen> {
  return mountScreen(<CandidatesScreen />, {
    route: "/bills/candidates",
    at: "/bills/candidates",
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the findings screen", () => {
  it("GST-R14 says what confirming a bill does for the Forecast, and stops once the step is done", async () => {
    theScreen({ "GET /bills": { body: { bills: [] } } });
    atTheFindings();
    await screen.findByText("DISNEY PLUS");

    // One line, and it says what a confirmed bill is for — with no press of its own, because the list
    // it is about is right below it (`GST-R14`).
    expect(
      screen.getByText("Tip: confirm your real bills so the Forecast can plan for them."),
    ).toBeDefined();
  });

  it("GST-R15 draws no hint once a bill is confirmed and nothing is waiting", async () => {
    // The step is done — a bill exists and no candidate waits — so there is nothing left to say.
    theScreen({
      "GET /bill-candidates": { body: { candidates: [] } },
      "GET /bills": {
        body: {
          bills: [
            {
              bill: {
                id: "b-1",
                description: "Netflix",
                kind: "SUBSCRIPTION",
                expected_amount_minor: -1549,
                cadence: "MONTHLY",
                next_due_date: "2026-12-22",
                account_id: "a-2",
                category_id: null,
                match_text: "NETFLIX",
                amount_tolerance_percent: 5,
                state: "CONFIRMED",
                candidate_id: null,
                created_at: "2026-11-01T00:00:00+00:00",
              },
              next: null,
            },
          ],
        },
      },
    });
    atTheFindings();
    await screen.findByText("Nothing to confirm");

    await waitFor(() => {
      expect(
        screen.queryByText("Tip: confirm your real bills so the Forecast can plan for them."),
      ).toBeNull();
    });
  });

  it("GST-S11 draws no hint for a Viewer", async () => {
    theScreen({
      "GET /me": { body: { ...VIEWER, member: { ...VIEWER.member, role: "VIEWER" } } },
      "GET /bills": { body: { bills: [] } },
    });
    atTheFindings();
    await screen.findByText("DISNEY PLUS");

    expect(
      screen.queryByText("Tip: confirm your real bills so the Forecast can plan for them."),
    ).toBeNull();
  });

  it("BIL-R07 BIL-R14 draws a finding as its evidence", async () => {
    theScreen();
    atTheFindings();

    expect(await screen.findByText("1 suggestion")).toBeDefined();
    expect(screen.getByText("DISNEY PLUS")).toBeDefined();
    expect(screen.getByText("Rewards Card · Spendle reads this as DISNEY PLUS")).toBeDefined();
    expect(screen.getByText("Monthly on the 9th")).toBeDefined();
    expect(screen.getByText("3 payments")).toBeDefined();
    expect(screen.getByText("latest -$13.99")).toBeDefined();
    expect(screen.getByText("last paid 9 Nov 2026")).toBeDefined();
    // The run's own instant of the last run goes: a member weighs the last payment, not the run.
    expect(screen.queryByText("seen 29 Nov 2026, 06:20")).toBeNull();
    expect(screen.getByText("Confirm")).toBeDefined();
    expect(
      screen.getByText("Confirm opens it with these details filled in, and every one of them can be changed."),
    ).toBeDefined();
  });

  it("BIL-R11 BIL-R12 dismisses a finding against its own id", async () => {
    const api = theScreen({
      "POST /bill-candidates/cand-1/dismiss": {
        body: {
          dismissal: {
            id: "dis-1",
            merchant: "DISNEY PLUS",
            account_id: "a-2",
            cadence: "MONTHLY",
            dismissed_by_member_id: "m-1",
            dismissed_at: "2026-11-30T09:00:00+00:00",
            keeps_it_away_until: "2027-05-30T09:00:00+00:00",
            in_force: true,
            restored_by_member_id: null,
            restored_at: null,
          },
        },
      },
    });
    atTheFindings();

    fireEvent.click(await screen.findByRole("button", { name: "Dismiss" }));
    // `BIL-R39`: the finding's own press asks first, and the no goes on the confirmation's own press.
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Dismiss it" }),
    );
    await waitFor(() => {
      expect(callsTo(api.calls, "/bill-candidates/cand-1/dismiss").length).toBe(1);
    });
  });

  it("BIL-S39 BIL-R39 asks before a candidate is dismissed, and says it can be restored", async () => {
    // The list answers without the candidate once the dismissal has gone through, so "it leaves the
    // list" is read off the list rather than off the call the screen made. That it is *in Dismissed* is
    // the API's own act (`BIL-R12`, `test_BIL_S11_a_dismissal_keeps_a_candidate_away_and_a_restore_
    // brings_it_back`) and the Dismissed screen's own read.
    let dismissed = false;
    const api = theScreen({
      "GET /bill-candidates": () => ({ body: { candidates: dismissed ? [] : [THE_FINDING] } }),
      "POST /bill-candidates/cand-1/dismiss": () => {
        dismissed = true;
        return {
          body: {
            dismissal: {
              id: "dis-1",
              merchant: "DISNEY PLUS",
              account_id: "a-2",
              cadence: "MONTHLY",
              dismissed_by_member_id: "m-1",
              dismissed_at: "2026-11-30T09:00:00+00:00",
              keeps_it_away_until: "2027-05-30T09:00:00+00:00",
              in_force: true,
              restored_by_member_id: null,
              restored_at: null,
            },
          },
        };
      },
    });
    atTheFindings();

    expect(await screen.findByText("DISNEY PLUS")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));

    // The candidate is still proposed, and the confirmation names it and says it can be restored.
    expect(callsTo(api.calls, "/bill-candidates/cand-1/dismiss").length).toBe(0);
    expect(screen.getByText("DISNEY PLUS")).toBeDefined();
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Dismiss this candidate?")).toBeDefined();
    expect(within(dialog).getByText(/It stays in Dismissed/)).toBeDefined();
    expect(
      within(dialog).getByText("DISNEY PLUS · Monthly on the 9th · -$13.99 · seen 3 times"),
    ).toBeDefined();

    // A cancelled confirmation sends nothing and leaves the candidate proposed.
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(callsTo(api.calls, "/bill-candidates/cand-1/dismiss").length).toBe(0);
    expect(screen.getByText("DISNEY PLUS")).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Dismiss it" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/bill-candidates/cand-1/dismiss").length).toBe(1);
    });
    await waitFor(() => {
      expect(screen.queryByText("DISNEY PLUS")).toBeNull();
    });
    expect(await screen.findByText("Nothing to confirm")).toBeDefined();
  });

  it("says so when nothing is waiting on a decision", async () => {
    theScreen({ "GET /bill-candidates": { body: { candidates: [] } } });
    atTheFindings();

    expect(await screen.findByText("Nothing to confirm")).toBeDefined();
    expect(screen.getByText("Suggestions appear here after each sync.")).toBeDefined();
  });

  it("draws one short banner and a Try again when the read fails, never the server's sentence", async () => {
    theScreen({
      "GET /bill-candidates": {
        status: 500,
        body: { error: { code: "internal_error", message: "The API did not answer this request (500)." } },
      },
    });
    atTheFindings();

    expect(await screen.findByText("Couldn't load suggestions.")).toBeDefined();
    expect(screen.queryByText("The API did not answer this request (500).")).toBeNull();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
  });
});
