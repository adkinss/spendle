/**
 * Settings → Connections → one connection: **View**, which is the connection's own address.
 *
 * `docs/mocks/phase-21-connections/view.html` is the approved drawing and
 * `docs/amendments/003-simplefin-connections-table-and-services.md` holds its words. What is proved
 * here is what only a screen can be held to: that the page names the connection, its service and its
 * state in words, and draws the state's sentence as the server wrote it (`SYN-R30`); the facts a card
 * held — when it was added and by whom, its last sync, its last attempt and what it came to
 * (`SYN-R07`); what the bank reported and the accounts it feeds, each a link to that account
 * (`SYN-R14`, `SYN-R45`, `NAV-R17`); its last 30 runs newest first (`SYN-R47`, `SYN-R48`); that Edit
 * and Sync now are offered and no act that removes anything (`SYN-R56`); and that a `DISCONNECTED`
 * connection is offered *Read the accounts* to `/accounts` in place of Sync now (`NAV-S12`).
 *
 * **This file is `RunHistoryScreen.test.tsx`, moved.** The amendment's section 6 says the sync history
 * moves inside View and that its assertions are unchanged, because the behaviour is: the five cases
 * below are that file's own, re-pointed at the connection's address. Two of its expectations were
 * corrected to the approved drawing's words, and both are named in the handoff and in the `PLAN.md`
 * note of slice 21.5: the panel is titled **Sync history** rather than carrying a **Syncs** heading,
 * so the case that read `Syncs` reads `Sync history`, and the case that asserted no `Syncs` asserts no
 * table — which is a claim about the runs and not about a heading no page draws any more.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mount, mountScreen } from "../../test/mount";
import { ConnectionViewScreen } from "./ConnectionViewScreen";
import { connectionsRoutes } from "./routes";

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

/** One connection, as the list answers with it (`SYN-R07`, `SYN-R30`, `SYN-R53`, `SYN-R58`). */
const NORTHFIELD = {
  id: "c-1",
  name: "Northfield Bank",
  service: "SIMPLEFIN",
  // `SYN-R58`: every SimpleFIN connection reads by sync.
  way: "SYNC",
  state: "NEEDS_ATTENTION",
  state_text:
    "The bank didn't answer. Nothing was lost, and Spendle tries again at the next daily sync.",
  created_by_member_id: "m-1",
  created_at: "2026-11-03T12:00:00+00:00",
  last_successful_sync_at: "2026-11-27T06:14:00+00:00",
  last_attempt_at: "2026-11-29T06:14:00+00:00",
  last_attempt_outcome: "UNAVAILABLE",
};

/** The same connection, removed by a member (`SYN-R12`, `SYN-R13`): the one state View treats apart. */
const OLD_TOWN = {
  ...NORTHFIELD,
  name: "Old Town Bank",
  state: "DISCONNECTED",
  state_text: "The member removed this connection.",
  last_successful_sync_at: "2026-10-02T06:14:00+00:00",
};

/** One reported account, as the read answers with it (`SYN-R14`, `SYN-R45`). */
function reported(
  id: string,
  name: string,
  state: string,
  spendleAccountId: string | null,
  extra: Record<string, unknown> = {},
) {
  return {
    id,
    source_account_id: `1291-88${id}`,
    conn_id: "CON-NORTHFIELD",
    name,
    currency: "USD",
    state,
    spendle_account_id: spendleAccountId,
    reported_at: "2026-11-29T06:14:00+00:00",
    no_longer_reported: false,
    duplicate_of_connection_id: null,
    ...extra,
  };
}

/**
 * What the bank reported for this connection (`SYN-R14`): six accounts, three of them synced, one of
 * which the bank has stopped reporting (`SYN-R45`).
 */
const REPORTED = {
  connection_id: "c-1",
  reported_by: "Northfield Bank",
  last_reported_at: "2026-11-29T06:14:00+00:00",
  counts: { reported: 6, mapped: 3, ignored: 1, not_tracked: 2, duplicates: 0 },
  accounts: [
    reported("r-1", "Everyday Checking", "MAPPED", "a-1"),
    reported("r-2", "Visa ••4412", "MAPPED", "a-2", { no_longer_reported: true }),
    reported("r-3", "Holiday Savings", "IGNORED", null),
  ],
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
    "GET /members": { body: { members: [SAM] } },
    "GET /connections": { body: { connections: [NORTHFIELD] } },
    "GET /connections/c-1/runs": {
      body: {
        connection_id: "c-1",
        next_manual_sync_allowed_at: "2026-11-29T10:00:00+00:00",
        runs: RUNS,
      },
    },
    // `SYN-R14`: what the bank reported, which is this page's own read — the runs read does not carry
    // it, and View draws both.
    "GET /connections/c-1/reported-accounts": { body: REPORTED },
    ...routes,
  });
}

/** A day-only read's `at`, and the route its page is mounted at. */
function atTheViewOf(address: string): ReturnType<typeof mountScreen> {
  return mountScreen(<ConnectionViewScreen />, {
    route: "/settings/connections/:connectionId",
    at: address,
  });
}

/** The three reads a Venmo connection's page makes, and the connection itself. */
function theVenmoScreen(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /members": { body: { members: [SAM] } },
    "GET /connections": { body: { connections: [ALEXS_VENMO] } },
    "GET /connections/v-1/runs": {
      body: { connection_id: "v-1", next_manual_sync_allowed_at: null, runs: VENMO_RUNS },
    },
    "GET /connections/v-1/reported-accounts": { body: VENMO_REPORTED },
    "GET /accounts/a-9": { body: { account: VENMO_ACCOUNT } },
    ...routes,
  });
}

/** The connection's own address, which is View (`SYN-R56`). */
function atTheView(): ReturnType<typeof mountScreen> {
  return atTheViewOf("/settings/connections/c-1");
}

/**
 * `VNM-S15`, `VNM-S16`: a Venmo connection by file whose one account is mapped — the state the
 * approved `docs/mocks/phase-24-venmo/view-venmo.html` draws.
 */
const ALEXS_VENMO = {
  id: "v-1",
  name: "Alex's Venmo",
  service: "VENMO",
  way: "FILE",
  state: "ACTIVE",
  // `VNM-R14`: the server's own `ACTIVE` words for this service, which never say Spendle checks
  // anything — nothing is scheduled and nothing is called (`VNM-R03`).
  state_text: "This connection has no problems. Import a statement from Venmo each month.",
  created_by_member_id: "m-1",
  created_at: "2026-10-06T08:30:00+00:00",
  last_successful_sync_at: "2026-11-02T19:12:00+00:00",
  last_attempt_at: "2026-11-02T19:12:00+00:00",
  last_attempt_outcome: "SUCCEEDED",
};

/** `VNM-R02`: the Venmo balance, in the household's currency, mapped to one account. */
const VENMO_REPORTED = {
  connection_id: "v-1",
  reported_by: "Venmo",
  last_reported_at: "2026-11-02T19:12:00+00:00",
  counts: { reported: 1, mapped: 1, ignored: 0, not_tracked: 0, duplicates: 0 },
  accounts: [reported("r-9", "Venmo balance", "MAPPED", "a-9", { conn_id: "VENMO-ALEX" })],
};

/** `VNM-R10`: the account the statement feeds, whose last balance is the month's own closing one. */
const VENMO_ACCOUNT = {
  id: "a-9",
  name: "Alex's Venmo",
  reported_name: "Venmo balance",
  type: "WALLET",
  institution_name: null,
  owner_member_id: "m-1",
  visibility: "SHARED",
  status: "ACTIVE",
  linked: true,
  opening_balance_minor: 0,
  created_at: "2026-10-06T08:30:00+00:00",
  balance: {
    minor_units: 8615,
    currency: "USD",
    taken_at: "2026-11-02T19:12:00+00:00",
    as_of: "2026-10-31",
    last_synced_at: "2026-11-02T19:12:00+00:00",
  },
};

/** `VNM-R13`, `SYN-R47`: the two imports the approved history draws, in the runs read's own shape. */
const VENMO_RUNS = [
  {
    id: "run-v2",
    connection_id: "v-1",
    started_at: "2026-11-02T19:12:00+00:00",
    ended_at: "2026-11-02T19:12:02+00:00",
    outcome: "SUCCEEDED",
    added: 20,
    updated: 0,
    duplicates: 3,
    rejected: 1,
    snapshots: 1,
    // `SYN-R49`: the run's own sentence, which is what the history's last column draws.
    error_text:
      "Alex imported VenmoStatement_October_2026.csv. Spendle rejected 1 row, because the"
      + " Datetime value 10/14/2026 is not in the form 2026-10-14T18:30:00.",
  },
  {
    id: "run-v1",
    connection_id: "v-1",
    started_at: "2026-11-02T19:05:00+00:00",
    ended_at: "2026-11-02T19:05:00+00:00",
    outcome: "FAILED",
    added: 0,
    updated: 0,
    duplicates: 0,
    rejected: 0,
    snapshots: 0,
    error_text:
      "This file has no Status column and no Amount (total) column. Download the statement again"
      + " from Venmo with Download CSV. Spendle stored nothing.",
  },
];


/** The runs table's rows, the head left out, in the order they stand (`SYN-R47`). */
function runRows(): HTMLElement[] {
  return screen.getAllByRole("row").slice(1);
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the connection view page", () => {
  it("SYN-S55 SYN-R56 shows the state's sentence, the facts of the connection and the accounts it feeds", async () => {
    theScreen();
    atTheView();

    // `SYN-R56`: the page names the connection, its service and its state in words (`SYN-R29`,
    // `SYN-R31`), and the state's sentence is the server's (`SYN-R30`) rather than one written here.
    expect(await screen.findByRole("heading", { name: "Northfield Bank" })).toBeDefined();
    expect(screen.getByText("SimpleFIN")).toBeDefined();
    expect(screen.getByText("Needs attention")).toBeDefined();
    expect(
      screen.getByText(
        "The bank didn't answer. Nothing was lost, and Spendle tries again at the next daily sync.",
      ),
    ).toBeDefined();

    // `SYN-R07`: when it was added and by whom, its last successful sync, and its last attempt with
    // what that attempt came to — each under its own label, so a figure is never read alone.
    expect(screen.getByText("Added")).toBeDefined();
    expect(screen.getByText("3 Nov 2026, 12:00 by Sam Rivera")).toBeDefined();
    expect(screen.getByText("Last sync")).toBeDefined();
    expect(screen.getByText("27 Nov 2026, 06:14")).toBeDefined();
    expect(screen.getByText("Last try")).toBeDefined();
    expect(screen.getByText("29 Nov 2026, 06:14 — the bank didn't answer")).toBeDefined();

    // `SYN-R14`: what the source reported, in the drawing's own line, and the accounts it feeds.
    expect(screen.getByText("Reported by the bank")).toBeDefined();
    expect(screen.getByText("6 found · 3 synced · 1 ignored · 2 not set up")).toBeDefined();
    expect(screen.getByText("Accounts")).toBeDefined();
    expect(screen.getByRole("link", { name: "Everyday Checking" })).toBeDefined();
    expect(screen.getByRole("link", { name: /Visa ••4412/ })).toBeDefined();

    // `SYN-R47`: its runs, newest first.
    expect(await screen.findByText("29 Nov 2026, 09:00")).toBeDefined();
    expect(runRows()[0]?.textContent).toContain("29 Nov 2026, 09:00");
    expect(runRows()[2]?.textContent).toContain("26 Nov 2026, 06:14");

    // `SYN-R56`: View offers no act that removes anything. The two acts that remove are Edit's
    // (`SYN-R57`), and neither word names a control on this page.
    expect(screen.queryByRole("button", { name: /remove|disconnect/i })).toBeNull();
    expect(screen.queryByRole("link", { name: /remove|disconnect/i })).toBeNull();
  });

  it("SYN-R56 names the connection, its state and its service, and offers Edit", async () => {
    theScreen();
    atTheView();

    // The head of the page: its name, the state's own word (`SYN-R31`) and the service it was made
    // with (`SYN-R53`), which is the fact 21.2 put on the wire and 21.3 read in the table.
    expect(await screen.findByRole("heading", { name: "Northfield Bank" })).toBeDefined();
    expect(screen.getByText("Needs attention")).toBeDefined();
    expect(screen.getByText("SimpleFIN")).toBeDefined();
    // `SYN-R58`: the way it reads, which is *by sync* for every SimpleFIN connection.
    expect(screen.getByText("by sync")).toBeDefined();
    // `SYN-R56`: Import file is for a PayPal connection, so a SimpleFIN one is offered no such act.
    expect(screen.queryByRole("link", { name: "Import file" })).toBeNull();

    // The way back to the table, and the page that changes the connection.
    expect(screen.getByRole("link", { name: "Connections" }).getAttribute("href")).toBe(
      "/settings/connections",
    );
    expect(screen.getByRole("link", { name: "Edit" }).getAttribute("href")).toBe(
      "/settings/connections/c-1/edit",
    );
  });

  it("SYN-R56 SYN-R14 SYN-R45 links each account the connection feeds to that account", async () => {
    theScreen();
    atTheView();

    await screen.findByRole("heading", { name: "Northfield Bank" });

    // `NAV-R17`, `NAV-R14`: the accounts it feeds are links to the accounts area's own addresses, and
    // `SYN-R45`'s mark stands beside the one the bank has stopped reporting.
    expect(screen.getByRole("link", { name: "Everyday Checking" }).getAttribute("href")).toBe(
      "/accounts/a-1",
    );
    expect(
      screen.getByRole("link", { name: "Visa ••4412 (no longer at the bank)" }).getAttribute("href"),
    ).toBe("/accounts/a-2");

    // The accounts it feeds are the ones it syncs: an ignored one is not among them (`SYN-R16`).
    expect(screen.queryByText("Holiday Savings")).toBeNull();

    // `NAV-S12`: no link here reaches the retired addresses of the accounts area.
    for (const each of screen.getAllByRole("link")) {
      expect(each.getAttribute("href") ?? "").not.toContain("/transactions/accounts");
    }
  });

  it("SYN-R56 NAV-S12 offers a disconnected connection Read the accounts in place of Sync now", async () => {
    theScreen({ "GET /connections": { body: { connections: [OLD_TOWN] } } });
    atTheView();

    // `SYN-R56`: a connection that holds no credential and reaches no bank is offered the accounts it
    // fed, in place of the act that would ask the bank for more.
    expect(await screen.findByText("Disconnected")).toBeDefined();
    expect(screen.getByText("The member removed this connection.")).toBeDefined();
    expect(screen.getByRole("link", { name: "Read the accounts" }).getAttribute("href")).toBe(
      "/accounts",
    );
    expect(screen.queryByRole("button", { name: "Sync now" })).toBeNull();
    // Edit is still offered: that is where a connection is reconnected from (`SYN-R13`).
    expect(screen.getByRole("link", { name: "Edit" }).getAttribute("href")).toBe(
      "/settings/connections/c-1/edit",
    );
  });

  it("SYN-R47 SYN-R48 SYN-R49 counts each sync, newest first, with a failure's own sentence", async () => {
    theScreen();
    atTheView();

    expect(await screen.findByText("Sync history")).toBeDefined();
    const rows = screen.getAllByRole("row");
    expect(rows).toHaveLength(4); // the header and three syncs

    // `SYN-R47`: the counts explain the sync, and the row is what the record holds.
    const newest = rows[1] as HTMLElement;
    expect(newest.textContent).toContain("Succeeded");
    expect(newest.textContent).toContain("29 Nov 2026, 09:00");

    const quiet = rows[2] as HTMLElement;
    expect(quiet.textContent).toContain("Nothing new.");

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
    atTheView();

    // The limit is the answer's own field, printed rather than worked out (`SYN-R46`).
    expect(await screen.findByText("Sync by hand from")).toBeDefined();
    expect(screen.getAllByText("29 Nov 2026, 10:00").length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("button", { name: "Sync now" }));
    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1/sync").length).toBe(1);
    });
  });

  it("SYN-R56 SYN-R22 SYN-R26 shows the server's own sentence when a sync is refused", async () => {
    theScreen({
      "POST /connections/c-1/sync": {
        status: 409,
        body: {
          error: {
            code: "sync_too_soon",
            message: "This connection was synced 12 minutes ago. You can sync it once an hour.",
          },
        },
      },
    });
    atTheView();

    await screen.findByRole("heading", { name: "Northfield Bank" });
    fireEvent.click(screen.getByRole("button", { name: "Sync now" }));

    // `SYN-R26`, `SYN-R22`: why a sync may not run is the server's sentence, printed where the act was
    // pressed rather than replaced by one this page wrote.
    expect(
      await screen.findByText(
        "This connection was synced 12 minutes ago. You can sync it once an hour.",
      ),
    ).toBeDefined();
  });

  it("SYN-R26 says why a sync did not happen in the connection's own words", async () => {
    theScreen();
    atTheView();

    expect(
      await screen.findByText(
        "The bank didn't answer. Nothing was lost, and Spendle tries again at the next daily sync.",
      ),
    ).toBeDefined();
    expect(screen.getByText("Needs attention")).toBeDefined();
  });

  it("SYN-R48 SYN-R01 shows a Member the refused read rather than the syncs", async () => {
    theScreen({
      "GET /connections/c-1/runs": {
        status: 403,
        body: { error: { code: "forbidden", message: "Only an Owner can manage connections." } },
      },
    });
    atTheView();

    // The runs are refused by role (`SYN-R48`), and the panel says the read failed rather than drawing
    // an empty table: no runs are drawn, because none were read.
    expect(await screen.findByText("Couldn't load sync history.")).toBeDefined();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("SYN-R56 SYN-R01 shows a refused read rather than the connection", async () => {
    theScreen({
      "GET /connections": {
        status: 403,
        body: { error: { code: "forbidden", message: "Only an Owner can manage connections." } },
      },
    });
    atTheView();

    // Section 2's one shape for a failed read: a page that could not read the connection has no facts
    // to draw, so it says so and offers the read again.
    expect(await screen.findByText("Couldn't load connections.")).toBeDefined();
    expect(screen.queryByRole("heading", { name: "Northfield Bank" })).toBeNull();
  });

  it("SYN-R56 says so when the connection is not there, with the way back to the table", async () => {
    theScreen({ "GET /connections": { body: { connections: [] } } });
    atTheView();

    // `docs/mocks/phase-21-connections/states.html`: a page of one connection that is not there says
    // so, and offers the way back rather than a heading with nothing under it.
    expect(await screen.findByText("No such connection")).toBeDefined();
    expect(
      screen.getByText(
        "This household has no connection at that address. Spendle deletes a connection when you remove it.",
      ),
    ).toBeDefined();
    expect(screen.getByRole("link", { name: "Connections" }).getAttribute("href")).toBe(
      "/settings/connections",
    );
  });

  it("SYN-R56 SYN-R14 says so when what the bank reported could not be read", async () => {
    theScreen({
      "GET /connections/c-1/reported-accounts": {
        status: 403,
        body: { error: { code: "forbidden", message: "Only an Owner can manage connections." } },
      },
    });
    atTheView();

    // The reported accounts are a panel's own read, and a failure there is named where the accounts
    // would be read (`SPD-R25`) rather than blanking a page whose facts and runs were read.
    expect(await screen.findByText("Couldn't load what the bank reported.")).toBeDefined();
    expect(screen.getByText("Last sync")).toBeDefined();
    expect(await screen.findByText("Sync history")).toBeDefined();
    expect(screen.getByText("29 Nov 2026, 09:00")).toBeDefined();
  });

  it("says so when the connection has never synced", async () => {
    theScreen({
      "GET /connections/c-1/runs": {
        body: { connection_id: "c-1", next_manual_sync_allowed_at: null, runs: [] },
      },
    });
    atTheView();

    expect(await screen.findByText("No syncs yet")).toBeDefined();
    expect(screen.getAllByText("never").length).toBeGreaterThan(0);
  });

  it("SYN-R56 the connection's own address is a route that draws this page", async () => {
    theScreen();
    // The route table the application mounts, at the address a row's View icon opens: the two are one
    // address or this fails.
    mount([{ path: "/settings", children: [connectionsRoutes] }], {
      at: "/settings/connections/c-1",
    });

    expect(await screen.findByRole("heading", { name: "Northfield Bank" })).toBeDefined();
    expect(screen.getByText("Reported by the bank")).toBeDefined();
  });

  it("SYN-R56 the address that held the runs leads to this page", async () => {
    theScreen();
    // `SYN-R56`: the runs are this page's own lower panel now, so the address that held them leads here
    // rather than to a page of its own (the amendment's section 5).
    mount([{ path: "/settings", children: [connectionsRoutes] }], {
      at: "/settings/connections/c-1/runs",
    });

    expect(await screen.findByRole("heading", { name: "Northfield Bank" })).toBeDefined();
    expect(await screen.findByText("Sync history")).toBeDefined();
  });

  it("SYN-R56 PPL-R20 offers a PayPal connection by sync Import file beside Sync now", async () => {
    theScreen({
      "GET /connections": {
        body: {
          connections: [
            {
              ...NORTHFIELD,
              service: "PAYPAL",
              state_text: "Everything is working. Spendle checks PayPal once a day.",
            },
          ],
        },
      },
      // `SYN-R56`, `PPL-R23`: a run of an import is a run of this connection, and its own sentence names
      // the file and the member who imported it.
      "GET /connections/c-1/runs": {
        body: {
          connection_id: "c-1",
          next_manual_sync_allowed_at: "2026-11-29T10:00:00+00:00",
          runs: [{ ...RUNS[0], error_text: "Imported Download.CSV by Sam Rivera." }, ...RUNS.slice(1)],
        },
      },
    });
    atTheView();

    // `SYN-R53`, `SYN-R58`: the head names the service it was made with and the way it reads.
    expect(await screen.findByRole("heading", { name: "Northfield Bank" })).toBeDefined();
    expect(screen.getByText("PayPal")).toBeDefined();
    expect(screen.getByText("by sync")).toBeDefined();

    // `SYN-R56`, `PPL-R20`: a connection by sync also takes a file — that is how its account gets
    // history older than the API can reach — and the act opens this connection's own file page.
    expect(screen.getByRole("link", { name: "Import file" }).getAttribute("href")).toBe(
      "/settings/connections/c-1/import",
    );
    // And Sync now is offered too, because it reads by sync (`SYN-R22`).
    expect(screen.getByRole("button", { name: "Sync now" })).toBeDefined();

    // `SYN-R14`, `PPL-R19`: the facts name the source this connection reads, which is PayPal.
    expect(screen.getByText("Reported by PayPal")).toBeDefined();

    // `SYN-R56`: the history names each import with its file's name, and the panel's own words name the
    // two acts a connection that can import has.
    expect(await screen.findByText("Imported Download.CSV by Sam Rivera.")).toBeDefined();
    expect(screen.getByText(/syncs and imports, newest first/)).toBeDefined();
  });

  it("SYN-R56 SYN-R58 offers a PayPal connection by file Import file and no Sync now", async () => {
    theScreen({
      "GET /connections": {
        body: {
          connections: [
            {
              ...NORTHFIELD,
              service: "PAYPAL",
              way: "FILE",
              state_text: "Everything is working. Spendle checks PayPal once a day.",
              last_successful_sync_at: null,
            },
          ],
        },
      },
    });
    atTheView();

    expect(await screen.findByRole("heading", { name: "Northfield Bank" })).toBeDefined();
    expect(screen.getByText("by file")).toBeDefined();
    expect(screen.getByRole("link", { name: "Import file" }).getAttribute("href")).toBe(
      "/settings/connections/c-1/import",
    );
    // `SYN-R56`: Sync now is for a connection by sync. A connection by file reaches no PayPal, so the
    // page offers no act that would ask it for anything.
    expect(screen.queryByRole("button", { name: "Sync now" })).toBeNull();
  });

  // --- a Venmo connection by file (`VNM-R03`, `VNM-R10`, `VNM-R13`, `VNM-R14`) ---------------------

  it("VNM-S16 VNM-R14 prints the state's own sentence, and nothing says Spendle checks", async () => {
    theVenmoScreen();
    atTheViewOf("/settings/connections/v-1");

    // `VNM-R14`, `VNM-S16`: `ACTIVE` with its account chosen is the service's own sentence, printed
    // where it arrived, and no sentence of a connection by file says Spendle checks anything.
    expect(
      await screen.findByText(
        "This connection has no problems. Import a statement from Venmo each month.",
      ),
    ).toBeDefined();
    expect(screen.queryByText(/Spendle checks/)).toBeNull();
    // The head: its name, its state and its service, in words (`SYN-R56`).
    expect(screen.getByRole("heading", { name: "Alex's Venmo" })).toBeDefined();
    expect(screen.getByText("Active")).toBeDefined();
    expect(screen.getByText("Venmo")).toBeDefined();
    expect(screen.getByText("by file")).toBeDefined();
  });

  it("VNM-S16 VNM-R14 tells a connection with no account to choose it on Edit", async () => {
    theVenmoScreen({
      // `VNM-R14`'s second sentence is the page's: the server answers with the `ACTIVE` words for the
      // state, and only the page can read whether an account is chosen (`VNM-R02`).
      "GET /connections/v-1/reported-accounts": {
        body: { ...VENMO_REPORTED, counts: { ...VENMO_REPORTED.counts, mapped: 0 }, accounts: [] },
      },
    });
    atTheViewOf("/settings/connections/v-1");

    expect(
      await screen.findByText(
        "Select the account of this connection on Edit. Then import a statement from Venmo.",
      ),
    ).toBeDefined();
    // The sentence it replaces is not drawn beside it: a connection has one state and one sentence.
    expect(
      screen.queryByText(
        "This connection has no problems. Import a statement from Venmo each month.",
      ),
    ).toBeNull();
  });

  it("VNM-S16 VNM-R14 keeps the server's own words for a disconnected Venmo connection", async () => {
    theVenmoScreen({
      "GET /connections": {
        body: {
          connections: [
            {
              ...ALEXS_VENMO,
              state: "DISCONNECTED",
              state_text: "The member removed this connection.",
            },
          ],
        },
      },
    });
    atTheViewOf("/settings/connections/v-1");

    // `VNM-R14`: `DISCONNECTED` is the words `SYN-R30` gives it, which the server writes.
    expect(await screen.findByText("The member removed this connection.")).toBeDefined();
    expect(screen.getByText("Disconnected")).toBeDefined();
  });
});




describe("a Venmo connection's acts and facts", () => {
  it("VNM-R03 SYN-R56 offers Import statement and never Sync now", async () => {
    theVenmoScreen();
    atTheViewOf("/settings/connections/v-1");

    await screen.findByRole("heading", { name: "Alex's Venmo" });
    // `SYN-R56` as restated, `SYN-R54` as restated: the act is the word Venmo's own file has.
    expect(screen.getByRole("link", { name: "Import statement" }).getAttribute("href")).toBe(
      "/settings/connections/v-1/import",
    );
    expect(screen.queryByRole("link", { name: "Import file" })).toBeNull();
    // `VNM-R03`: a Venmo connection never syncs, so the page offers no Sync now for it.
    expect(screen.queryByRole("button", { name: "Sync now" })).toBeNull();
    // The page that changes the connection is still Edit's (`SYN-R56`).
    expect(screen.getByRole("link", { name: "Edit" }).getAttribute("href")).toBe(
      "/settings/connections/v-1/edit",
    );
  });

  it("VNM-R10 SYN-R56 names the last import, its month and the balance it left", async () => {
    theVenmoScreen();
    atTheViewOf("/settings/connections/v-1");

    // `SYN-R56`, `VNM-R13`: the last successful import, as an instant — what the connection's row names
    // by its day, this page names in full. It is read inside its own fact, because the history's first
    // row's *Started* cell names the same instant (`SYN-R47`).
    expect(await screen.findByText("Last import")).toBeDefined();
    const lastImport = screen.getByText("Last import").parentElement as HTMLElement;
    expect(within(lastImport).getByText("2 Nov 2026, 19:12")).toBeDefined();
    // `VNM-R10`: the month the newest statement covered, and the balance it closed with — the account's
    // snapshot, whose own day is the month's last day. The account is read once the connection's own
    // report has answered, so both are waited for rather than read at once.
    expect(await screen.findByText("October 2026")).toBeDefined();
    expect(screen.getByText("Newest month")).toBeDefined();
    expect(screen.getByText("Balance on 31 Oct 2026")).toBeDefined();
    // The figure is a balance, so it carries no sign: `money`'s own third argument is what the accounts
    // area leaves out for a movement and this page leaves out for a figure (`VNM-R10`).
    expect(screen.getByText("$86.15")).toBeDefined();
    // `VNM-R14`: a connection by file has no last try to draw — nothing but an import records one — and
    // no daily sync, so neither word stands on its page.
    expect(screen.queryByText("Last try")).toBeNull();
    expect(screen.queryByText("Last sync")).toBeNull();
  });

  it("VNM-R13 SYN-R47 SYN-R48 draws the imports, each in the run's own sentence", async () => {
    theVenmoScreen();
    atTheViewOf("/settings/connections/v-1");

    // `VNM-R13`, `SYN-R48`: the history is the connection's imports, and its panel says what it holds.
    expect(await screen.findByRole("heading", { name: "Import history" })).toBeDefined();
    expect(
      screen.getByText("This table shows the last 30 imports. The newest import is first."),
    ).toBeDefined();
    // `SYN-R49`: each row's last column is the run's own sentence — the member, the file and the row the
    // import refused, for a successful one, and the refusal's words for a failed one.
    expect(
      screen.getByText(
        "Alex imported VenmoStatement_October_2026.csv. Spendle rejected 1 row, because the"
          + " Datetime value 10/14/2026 is not in the form 2026-10-14T18:30:00.",
      ),
    ).toBeDefined();
    expect(
      screen.getByText(
        "This file has no Status column and no Amount (total) column. Download the statement again"
          + " from Venmo with Download CSV. Spendle stored nothing.",
      ),
    ).toBeDefined();
    // `SYN-R47`: the second column is the run's outcome, in its own word.
    expect(screen.getByText("Succeeded")).toBeDefined();
    expect(screen.getByText("Failed")).toBeDefined();
  });

  it("SYN-R62 PLD-R16 draws the count kept out by the switch-over and says what Plaid changed or withdrew", async () => {
    const platypus = {
      ...NORTHFIELD,
      id: "p-1",
      name: "First Platypus Bank",
      service: "PLAID",
      state: "ACTIVE",
      state_text: "This connection has no problems. Plaid sent the last update on 29 Nov 2026.",
      last_attempt_outcome: "SUCCEEDED",
    };
    const run = (id: string, started: string, extra: Record<string, unknown>) => ({
      id,
      connection_id: "p-1",
      started_at: started,
      ended_at: started,
      outcome: "SUCCEEDED",
      added: 0,
      updated: 0,
      duplicates: 0,
      rejected: 0,
      snapshots: 2,
      changed_at_bank: 0,
      withdrawn_at_bank: 0,
      before_the_switch: 0,
      error_text: null,
      ...extra,
    });
    theScreen({
      "GET /connections": { body: { connections: [platypus] } },
      "GET /connections/p-1/runs": {
        body: {
          connection_id: "p-1",
          next_manual_sync_allowed_at: null,
          runs: [
            run("r-3", "2026-11-29T06:17:00+00:00", { added: 7, changed_at_bank: 1 }),
            run("r-2", "2026-11-28T06:17:00+00:00", { added: 4, withdrawn_at_bank: 2 }),
            run("r-1", "2026-11-12T14:03:00+00:00", { added: 27, before_the_switch: 31 }),
          ],
        },
      },
      "GET /connections/p-1/reported-accounts": {
        body: { ...REPORTED, connection_id: "p-1", existing_accounts: [] },
      },
    });
    atTheViewOf("/settings/connections/p-1");

    await screen.findByRole("heading", { name: "Sync history" });
    const table = screen.getByRole("table");
    const headings = within(table)
      .getAllByRole("columnheader")
      .map((one) => one.textContent);
    expect(headings).toEqual([
      "Started",
      "Result",
      "New",
      "Skipped",
      "Before the switch",
      "Rejected",
      "Balances",
      "What happened",
    ]);
    const rows = within(table).getAllByRole("row").slice(1);
    // `SYN-R62`: the first sync left 31 rows out because the account held them already.
    expect(within(rows[2] as HTMLElement).getAllByRole("cell")[4]?.textContent).toBe("31");
    expect(within(rows[0] as HTMLElement).getAllByRole("cell")[4]?.textContent).toBe("0");
    // `PLD-R16`: the sentences of the approved page (`docs/mocks/phase-27-plaid/view-plaid.html`).
    expect(
      within(rows[0] as HTMLElement).getByText(
        "Plaid changed 1 transaction after Spendle stored it. Spendle kept the transaction as it was.",
      ),
    ).toBeDefined();
    expect(
      within(rows[1] as HTMLElement).getByText(
        "Plaid withdrew 2 transactions after Spendle stored them. Spendle kept them.",
      ),
    ).toBeDefined();
    expect(
      within(rows[2] as HTMLElement).getByText(
        "Spendle did not store 31 transactions, because the account held them before its feed moved to this connection.",
      ),
    ).toBeDefined();
  });
});
