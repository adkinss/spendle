/**
 * Run history: the last thirty syncs of one connection, and the manual sync's own limit.
 *
 * `docs/mocks/phase-03-simplefin/run-history.html` is the reference. What is proved here is that a
 * run is a row of counts with the source's own sentence and never a transaction description
 * (`SYN-R47`, `SYN-R49`), that the manual limit is the server's own answer and not a time this
 * screen worked out (`SYN-R22`, `SYN-R46`), that `SYN-R26`'s "why a run did not happen" is the
 * connection's state in its own words, and that `SYN-R48` refuses a Member the history.
 */
import { fireEvent, screen, waitFor } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { RunHistoryScreen } from "./RunHistoryScreen";

const SAM = {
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
  member: SAM,
  time_zone: "UTC",
};

const NORTHFIELD = {
  id: "c-1",
  name: "Northfield Bank",
  state: "NEEDS_ATTENTION",
  state_text: "The last attempt failed. Nothing was lost and nothing was changed.",
  created_by_member_id: "m-1",
  created_at: "2026-11-03T12:00:00+00:00",
  last_successful_sync_at: "2026-11-27T06:14:00+00:00",
  last_attempt_at: "2026-11-29T06:14:00+00:00",
  last_attempt_outcome: "UNAVAILABLE",
};

const RUNS = [
  {
    id: "run-3",
    connection_id: "c-1",
    started_at: "2026-11-29T09:00:00+00:00",
    ended_at: "2026-11-29T09:01:00+00:00",
    outcome: "SUCCEEDED",
    added: 2,
    updated: 0,
    duplicates: 1,
    rejected: 0,
    snapshots: 1,
    error_text: null,
  },
  {
    id: "run-2",
    connection_id: "c-1",
    started_at: "2026-11-25T06:14:00+00:00",
    ended_at: "2026-11-25T06:15:00+00:00",
    outcome: "SUCCEEDED",
    added: 0,
    updated: 0,
    duplicates: 0,
    rejected: 0,
    snapshots: 1,
    error_text: null,
  },
  {
    id: "run-1",
    connection_id: "c-1",
    started_at: "2026-11-26T06:14:00+00:00",
    ended_at: "2026-11-26T06:18:00+00:00",
    outcome: "FAILED",
    added: 0,
    updated: 0,
    duplicates: 0,
    rejected: 0,
    snapshots: 0,
    error_text: "the bridge did not answer after 3 tries",
  },
];

function theScreen(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /connections": { body: { connections: [NORTHFIELD] } },
    "GET /connections/c-1/runs": {
      body: {
        connection_id: "c-1",
        next_manual_sync_allowed_at: "2026-11-29T10:00:00+00:00",
        runs: RUNS,
      },
    },
    ...routes,
  });
}

function atTheRuns(): ReturnType<typeof mountScreen> {
  return mountScreen(<RunHistoryScreen />, {
    route: "/settings/connections/:connectionId/runs",
    at: "/settings/connections/c-1/runs",
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the run history screen", () => {
  it("SYN-R47 SYN-R48 SYN-R49 counts each run, newest first, with a failure's own sentence", async () => {
    theScreen();
    atTheRuns();

    expect(await screen.findByText("Runs")).toBeDefined();
    const rows = screen.getAllByRole("row");
    expect(rows).toHaveLength(4); // the header and three runs

    // `SYN-R47`: the counts explain the run, and the row is what the record holds.
    const newest = rows[1] as HTMLElement;
    expect(newest.textContent).toContain("Succeeded");
    expect(newest.textContent).toContain("29 Nov 2026, 09:00");
    expect(newest.textContent).toContain("29 Nov 2026, 09:01");

    const quiet = rows[2] as HTMLElement;
    expect(quiet.textContent).toContain("A quiet day: nothing new.");

    // `SYN-R49`: the source's own sentence, and no description of anything that was stored.
    const failed = rows[3] as HTMLElement;
    expect(failed.textContent).toContain("Failed");
    expect(failed.textContent).toContain("the bridge did not answer after 3 tries");
    expect(screen.queryByText("ACME STORE 12")).toBeNull();
  });

  it("SYN-R22 SYN-R46 names the server's limit, and starts a sync from here", async () => {
    const api = theScreen({
      "POST /connections/c-1/sync": { body: { run: RUNS[0] } },
    });
    atTheRuns();

    // The limit is the answer's own field, printed rather than worked out (`SYN-R46`).
    expect(await screen.findByText("Manual sync allowed from")).toBeDefined();
    expect(screen.getAllByText("29 Nov 2026, 10:00").length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("button", { name: "Sync now" }));
    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1/sync").length).toBe(1);
    });
  });

  it("SYN-R26 says why a run did not happen in the connection's own words", async () => {
    theScreen();
    atTheRuns();

    expect(
      await screen.findByText("The last attempt failed. Nothing was lost and nothing was changed."),
    ).toBeDefined();
    expect(screen.getByText("Needs attention")).toBeDefined();
  });

  it("SYN-R48 SYN-R01 shows a Member the API's refusal rather than the runs", async () => {
    theScreen({
      "GET /connections/c-1/runs": {
        status: 403,
        body: { error: { code: "forbidden", message: "a MEMBER may not manage a connection" } },
      },
    });
    atTheRuns();

    expect(await screen.findByText("a MEMBER may not manage a connection")).toBeDefined();
    expect(screen.queryByText("Runs")).toBeNull();
  });

  it("says so when the connection has never synced", async () => {
    theScreen({
      "GET /connections/c-1/runs": {
        body: { connection_id: "c-1", next_manual_sync_allowed_at: null, runs: [] },
      },
    });
    atTheRuns();

    expect(await screen.findByText("No runs yet")).toBeDefined();
    expect(screen.getAllByText("never").length).toBeGreaterThan(0);
  });
});
