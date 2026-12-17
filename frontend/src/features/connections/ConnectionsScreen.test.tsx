/**
 * The Connections screen: the box that adds a connection, and the table of the household's own.
 *
 * `docs/mocks/phase-21-connections/connections.html` is the approved drawing of this screen and
 * `docs/amendments/003-simplefin-connections-table-and-services.md` holds its words. What is proved
 * here is what only a screen can be held to: that one row stands for each connection, naming it, its
 * service, its owner, its state in words and its last successful sync, in the order the read answered
 * them (`SYN-R54`); that a row's three acts are icons whose accessible names and tooltips are their
 * words, and that a `DISCONNECTED` row's Sync now is drawn, not available, and says why (`SYN-S52`);
 * that Sync now asks for one sync and prints the server's own sentence when it is refused (`SYN-S53`);
 * and that the box holds one tile per service, saying how many of that service's number are in use and
 * opening that service's own page (`SYN-S54`, `SYN-R55`, `SYN-R06`). `SYN-S54`'s second clause — the
 * page that says all five are in use and offers no form — is `SimpleFINPage.test.tsx`'s.
 *
 * **The claims that left this file with the acts they belong to**, named so nothing is discovered
 * later: the rename, the staged connection's check and Remove, and the disconnect follow those acts to
 * Edit (slice 21.6); the claim and the refusal drawn under its field follow the form to the SimpleFIN
 * page (slice 21.4); what a bank reported and the accounts it feeds follow the facts to View (slice
 * 21.5), and with them the link to `/accounts` (`NAV-S12`). Each is written again in the slice that
 * writes its screen.
 *
 * `SYN-S35`'s sentence clause is the backend's: `test_failures.py` proves the five states' five
 * sentences, and the sentence is drawn on View from slice 21.5. What this file holds of the scenario is
 * the five states named in words in the table, each with its last successful sync.
 *
 * **`SYN-S58` (slice 23.7).** A PayPal connection by sync and one by file: the box holds the two tiles
 * (`SYN-R55`), the way each connection reads is a word after its service (`SYN-R58`), the third act
 * follows the way — Sync now for the one by sync, Import file for the one by file, which opens the file
 * page of `PPL-R20` — and a connection by file's *Last synced* names the day of its last import and the
 * word *file* (`SYN-R54`). The scenario's last clause, that a sync asked for a connection by file is
 * refused in the server's own words, is the server's and is proved by
 * `backend/tests/integration/sync/test_paypal_connections.py`; what a screen can be held to is that it
 * never offers that act on such a row.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import type {
  AttemptOutcome,
  ConnectionFacts,
  ConnectionState,
  ConnectionWay,
  ServiceCode,
} from "../../lib/api/connections";
import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { ConnectionsScreen } from "./ConnectionsScreen";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-03T12:00:00+00:00",
};
const ALEX = { ...SAM, id: "m-2", login_name: "alex", display_name: "Alex Chen" };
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
function connection(facts: {
  id: string;
  name: string;
  state: ConnectionState;
  stateText: string;
  lastSuccessful: string | null;
  lastAttempt: string | null;
  outcome: AttemptOutcome | null;
  owner?: string;
  service?: ServiceCode;
  way?: ConnectionWay;
}): ConnectionFacts {
  return {
    id: facts.id,
    name: facts.name,
    service: facts.service ?? "SIMPLEFIN",
    way: facts.way ?? "SYNC",
    state: facts.state,
    state_text: facts.stateText,
    created_by_member_id: facts.owner ?? SAM.id,
    created_at: "2026-11-03T12:00:00+00:00",
    last_successful_sync_at: facts.lastSuccessful,
    last_attempt_at: facts.lastAttempt,
    last_attempt_outcome: facts.outcome,
  };
}

/** The five states, one connection each, made by two members (`SYN-S52`, `SYN-R29`). */
const NORTHFIELD = connection({
  id: "c-1",
  name: "Northfield Bank",
  state: "ACTIVE",
  stateText: "Everything is working. Spendle checks the bank once a day.",
  lastSuccessful: "2026-11-29T06:14:00+00:00",
  lastAttempt: "2026-11-29T06:14:00+00:00",
  outcome: "SUCCEEDED",
});
const LAKESIDE = connection({
  id: "c-2",
  name: "Lakeside Bank",
  state: "PAYMENT_DUE",
  stateText:
    "SimpleFIN Bridge says its subscription has lapsed. That's a billing problem at SimpleFIN, not a fault in Spendle.",
  lastSuccessful: "2026-11-24T06:14:00+00:00",
  lastAttempt: "2026-11-29T06:15:00+00:00",
  outcome: "PAYMENT_REQUIRED",
  owner: ALEX.id,
});
const COASTAL = connection({
  id: "c-3",
  name: "Coastal Credit Union",
  state: "NEEDS_ATTENTION",
  stateText:
    "The bank didn't answer. Nothing was lost, and Spendle tries again at the next daily sync.",
  lastSuccessful: "2026-11-27T06:14:00+00:00",
  lastAttempt: "2026-11-29T06:14:00+00:00",
  outcome: "UNAVAILABLE",
});
const SUMMIT = connection({
  id: "c-4",
  name: "Summit Card Services",
  state: "NEEDS_REATTACH",
  stateText: "The bank refuses the sign-in Spendle holds. Only a new setup token fixes it.",
  lastSuccessful: "2026-11-18T06:14:00+00:00",
  lastAttempt: "2026-11-28T06:14:00+00:00",
  outcome: "CREDENTIAL_REFUSED",
});
const OLD_TOWN = connection({
  id: "c-5",
  name: "Old Town Bank",
  state: "DISCONNECTED",
  stateText: "The member removed this connection.",
  lastSuccessful: "2026-10-02T06:14:00+00:00",
  lastAttempt: "2026-10-02T06:14:00+00:00",
  outcome: "SUCCEEDED",
});
const ALL_FIVE = [NORTHFIELD, LAKESIDE, COASTAL, SUMMIT, OLD_TOWN];

/**
 * `SYN-S58`: a PayPal connection by sync, one by file, and a removed one by file — the three rows the
 * two ways are read by (`PPL-R01`, `SYN-R58`).
 *
 * The two live ones count against PayPal's own number of five (`SYN-R06`), and the removed one does not,
 * because a `DISCONNECTED` connection holds no credential and reaches nothing.
 */
const SHOP_PAYPAL = connection({
  id: "c-6",
  name: "Shop PayPal",
  service: "PAYPAL",
  way: "SYNC",
  state: "ACTIVE",
  stateText: "Everything is working. Spendle checks PayPal once a day.",
  lastSuccessful: "2026-11-29T06:16:00+00:00",
  lastAttempt: "2026-11-29T06:16:00+00:00",
  outcome: "SUCCEEDED",
});
const ALEXS_PAYPAL = connection({
  id: "c-7",
  name: "Alex's PayPal",
  service: "PAYPAL",
  way: "FILE",
  state: "ACTIVE",
  // A connection by file makes no request, so nothing outside the household can fail it: it is only
  // ever `ACTIVE` or `DISCONNECTED` (`SYN-R29` as restated), and its state's sentence is the one the
  // service's `ACTIVE` state carries.
  stateText: "Everything is working. Spendle checks PayPal once a day.",
  lastSuccessful: "2026-11-27T09:00:00+00:00",
  lastAttempt: "2026-11-27T09:00:00+00:00",
  outcome: "SUCCEEDED",
  owner: ALEX.id,
});
const OLD_PAYPAL_FILE = connection({
  id: "c-8",
  name: "Old PayPal file",
  service: "PAYPAL",
  way: "FILE",
  state: "DISCONNECTED",
  stateText: "The member removed this connection.",
  lastSuccessful: "2026-10-03T09:00:00+00:00",
  lastAttempt: "2026-10-03T09:00:00+00:00",
  outcome: "SUCCEEDED",
});

/**
 * `SYN-R54` as restated, `VNM-R01`: the two Venmo rows the page draws — one by file with an import
 * behind it, and one a member removed.
 */
const ALEXS_VENMO = connection({
  id: "c-9",
  name: "Alex's Venmo",
  service: "VENMO",
  way: "FILE",
  state: "ACTIVE",
  // `VNM-R14`: a connection by file's own sentence, which never says Spendle checks anything.
  stateText: "This connection has no problems. Import a statement from Venmo each month.",
  lastSuccessful: "2026-11-02T19:12:00+00:00",
  lastAttempt: "2026-11-02T19:12:00+00:00",
  outcome: "SUCCEEDED",
  owner: ALEX.id,
});
const OLD_VENMO = connection({
  id: "c-10",
  name: "The old Venmo",
  service: "VENMO",
  way: "FILE",
  state: "DISCONNECTED",
  stateText: "The member removed this connection.",
  lastSuccessful: null,
  lastAttempt: null,
  outcome: null,
});

/** The five states' own words, which is what the table's State column prints (`SYN-R29`, `SYN-R31`). */
const FIVE_STATES: [string, string][] = [
  ["Northfield Bank", "Active"],
  ["Lakeside Bank", "Payment due"],
  ["Coastal Credit Union", "Needs attention"],
  ["Summit Card Services", "Needs re-attach"],
  ["Old Town Bank", "Disconnected"],
];

/** One finished run, which is what a sync answers with (`SYN-R22`, `SYN-R48`). */
const RUN = {
  id: "run-1",
  connection_id: "c-1",
  started_at: "2026-11-29T06:14:00+00:00",
  ended_at: "2026-11-29T06:14:02+00:00",
  outcome: "SUCCEEDED",
  added: 3,
  updated: 0,
  duplicates: 0,
  rejected: 0,
  snapshots: 3,
  error_text: null,
};

function theScreen(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: { ...VIEWER, member: SAM } },
    "GET /members": { body: { members: [SAM, ALEX] } },
    "GET /connections": { body: { connections: ALL_FIVE } },
    // `SYN-R14`: what the bank reported for one connection, which is where the *Accounts synced* total
    // above the table comes from.
    "* /connections/c-1/reported-accounts": {
      body: {
        connection_id: "c-1",
        reported_by: "Northfield Bank",
        last_reported_at: "2026-11-29T06:14:00+00:00",
        counts: { reported: 6, mapped: 3, ignored: 1, not_tracked: 2, duplicates: 0 },
        accounts: [],
      },
    },
    ...routes,
  });
}

/** The table's own rows, the head left out, in the order they stand (`SYN-R54`). */
function rows(): HTMLElement[] {
  return within(screen.getByRole("table")).getAllByRole("row").slice(1);
}

/** The first cell of a row, which is the connection's own name. */
function nameOf(row: HTMLElement): string {
  return within(row).getAllByRole("cell")[0]?.textContent ?? "";
}

/** One row, found by the connection it is about. */
function rowFor(name: string): HTMLElement {
  return rows().find((one) => nameOf(one) === name) as HTMLElement;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the connections screen", () => {
  it("SYN-S52 draws one row per connection, naming it, its service, its owner, its state and its last sync", async () => {
    theScreen();
    mountScreen(<ConnectionsScreen />);

    await screen.findByText("Northfield Bank");

    // `SYN-R54`: one row each, in the order the read answers them, and never a second row for one.
    expect(rows().map(nameOf)).toEqual([
      "Northfield Bank",
      "Lakeside Bank",
      "Coastal Credit Union",
      "Summit Card Services",
      "Old Town Bank",
    ]);

    // The row says the service in words (`SYN-R53`), the member who added it as its Owner, its state
    // in words (`SYN-R29`, `SYN-R31`) and the time of its last successful sync (`SPD-R24`).
    const northfield = rowFor("Northfield Bank");
    expect(within(northfield).getByText("SimpleFIN")).toBeDefined();
    expect(within(northfield).getByText("Sam Rivera")).toBeDefined();
    expect(within(northfield).getByText("Active")).toBeDefined();
    expect(within(northfield).getByText("29 Nov 2026, 06:14")).toBeDefined();
    expect(within(rowFor("Lakeside Bank")).getByText("Alex Chen")).toBeDefined();

    // Each of the five states is named in its own words, and the last sync stands beside it
    // (`SYN-S35`, `SYN-R31`): no state is told apart by colour alone.
    for (const [name, words] of FIVE_STATES) {
      expect(within(rowFor(name)).getByText(words)).toBeDefined();
    }
    expect(within(rowFor("Old Town Bank")).getByText("2 Oct 2026, 06:14")).toBeDefined();
  });

  it("SYN-S52 draws each row's three acts as icons that carry their words, and refuses a disconnected sync", async () => {
    theScreen();
    mountScreen(<ConnectionsScreen />);

    await screen.findByText("Northfield Bank");

    // `SPD-R37`: no act is named by its drawing alone — the words are its accessible name and its
    // tooltip, handed in once.
    for (const row of rows().slice(0, 4)) {
      for (const act of ["View", "Edit", "Sync now"]) {
        const control = within(row).getByLabelText(act);
        expect(control.getAttribute("title")).toBe(act);
      }
    }

    // A disconnected connection is reconnected from Edit first (`SYN-R13`), so its Sync now is drawn —
    // the columns line up — and not available, and its words say why.
    const disconnected = rowFor("Old Town Bank");
    expect(within(disconnected).getByLabelText("View").getAttribute("title")).toBe("View");
    expect(within(disconnected).getByLabelText("Edit").getAttribute("title")).toBe("Edit");
    const refused = within(disconnected).getByLabelText("Sync now. Reconnect it from Edit first.");
    expect(refused.getAttribute("title")).toBe("Sync now. Reconnect it from Edit first.");
    expect(refused.getAttribute("aria-disabled")).toBe("true");
  });

  it("SYN-R54 sends View and Edit to the connection's own pages", async () => {
    theScreen();
    mountScreen(<ConnectionsScreen />);

    await screen.findByText("Coastal Credit Union");

    // The two acts are addresses rather than presses (the amendment's section 5): View is the
    // connection's own page and Edit is the page that changes it.
    const row = rowFor("Coastal Credit Union");
    expect(within(row).getByLabelText("View").getAttribute("href")).toBe(
      "/settings/connections/c-3",
    );
    expect(within(row).getByLabelText("Edit").getAttribute("href")).toBe(
      "/settings/connections/c-3/edit",
    );
  });

  it("SYN-S53 SYN-R22 asks for one sync from the row, and shows the server's own refusal", async () => {
    let refused = false;
    const api = theScreen({
      "POST /connections/c-1/sync": () =>
        refused
          ? {
              status: 409,
              body: {
                error: {
                  code: "sync_too_soon",
                  message:
                    "This connection was synced 12 minutes ago. You can sync it once an hour.",
                },
              },
            }
          : { body: { run: RUN } },
    });
    mountScreen(<ConnectionsScreen />);

    await screen.findByText("Northfield Bank");
    fireEvent.click(within(rowFor("Northfield Bank")).getByLabelText("Sync now"));

    // One press, one sync, of that connection and no other.
    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1/sync").length).toBe(1);
    });
    expect(callsTo(api.calls, "/connections/c-2/sync").length).toBe(0);

    // `SYN-R26`: the server refuses in its own words, and the screen prints that sentence rather than
    // one of its own.
    refused = true;
    fireEvent.click(within(rowFor("Northfield Bank")).getByLabelText("Sync now"));
    expect(
      await screen.findByText(
        "This connection was synced 12 minutes ago. You can sync it once an hour.",
      ),
    ).toBeDefined();
  });

  it("SYN-S54 SYN-R55 SYN-R06 draws one tile for each service, saying how many of its number are in use", async () => {
    theScreen();
    mountScreen(<ConnectionsScreen />);

    expect(await screen.findByRole("heading", { name: "Add connection" })).toBeDefined();
    const tile = await screen.findByRole("link", { name: /SimpleFIN Bridge/ });
    expect(within(tile).getByText("Reads your bank and card accounts.")).toBeDefined();
    // `SYN-R06`: the number is the service's own, and a disconnected connection does not count — five
    // rows stand on this screen and one of them is disconnected.
    expect(within(tile).getByText("4 of 5 in use")).toBeDefined();
    // The tile opens that service's own page, which is where the claim is made (`SYN-R55`).
    expect(tile.getAttribute("href")).toBe("/settings/connections/new/simplefin");
  });

  it("SYN-R21 SYN-R22 SYN-R54 keeps the four totals above the table and says the limit in one sentence", async () => {
    theScreen();
    mountScreen(<ConnectionsScreen />);

    await screen.findByText("Northfield Bank");
    // The four totals the card page drew stay above the table (`SYN-R54`), with the count that is not
    // active said as *inactive*: it covers four states, so no one state's word can carry it.
    expect(screen.getByText("1 active · 4 inactive")).toBeDefined();
    expect(screen.getByText("Syncs daily at")).toBeDefined();
    expect(screen.getByText("06:00")).toBeDefined();
    // The accounts synced are the connections' own mapped accounts added up, and the last sync is the
    // latest of their last successful ones — each read as the total it stands in, because a row of the
    // table prints the same figures for its own connection.
    const accountsSynced = screen.getByText("Accounts synced").parentElement as HTMLElement;
    expect(within(accountsSynced).getByText("3")).toBeDefined();
    const lastSync = screen.getByText("Last sync").parentElement as HTMLElement;
    expect(within(lastSync).getByText("29 Nov 2026, 06:14")).toBeDefined();
    expect(
      screen.getByText(
        "You can sync a connection once an hour. Spendle also syncs each connection once a day.",
      ),
    ).toBeDefined();
  });

  it("SYN-R01 SYN-S01 shows a Member the refused read rather than the connections", async () => {
    theScreen({
      "GET /connections": {
        status: 403,
        body: { error: { code: "forbidden", message: "Only an Owner can manage connections." } },
      },
    });
    mountScreen(<ConnectionsScreen />);

    // Section 2's one shape for a failed read: the server's sentence says nothing a member can act
    // on, so the screen says the one thing it can — the read failed.
    expect(await screen.findByText("Couldn't load connections.")).toBeDefined();
    expect(screen.queryByText("Northfield Bank")).toBeNull();
  });

  it("draws the box and says so when the household holds no connection yet", async () => {
    theScreen({ "GET /connections": { body: { connections: [] } } });
    mountScreen(<ConnectionsScreen />);

    // The box that adds a connection stands as it always does (`SYN-R55`), with one tile for each
    // service and its count at nothing. Both tiles read the same figure, so each one's own count is read
    // inside it — the screen holds two of them since slice 23.7.
    const simplefin = await screen.findByRole("link", { name: /SimpleFIN Bridge/ });
    const paypal = screen.getByRole("link", { name: /PayPal/ });
    for (const tile of [simplefin, paypal]) {
      expect(within(tile).getByText("0 of 5 in use")).toBeDefined();
    }
    expect(screen.getByText("No connections yet")).toBeDefined();
  });

  it("SYN-S58 SYN-R54 SYN-R55 SYN-R58 draws both tiles and gives each row the act its way asks for", async () => {
    theScreen({
      "GET /connections": {
        body: { connections: [...ALL_FIVE, SHOP_PAYPAL, ALEXS_PAYPAL, OLD_PAYPAL_FILE] },
      },
    });
    mountScreen(<ConnectionsScreen />);

    await screen.findByText("Shop PayPal");

    // `SYN-R55`, `SYN-R53`: the box holds one tile for each service, and PayPal's says what it reads and
    // how many of PayPal's own five are in use — both ways counted together (`PPL-R01`).
    const paypal = screen.getByRole("link", { name: /PayPal/ });
    expect(
      within(paypal).getByText(
        "Syncs a business account, or reads the activity file of any account.",
      ),
    ).toBeDefined();
    expect(within(paypal).getByText("2 of 5 in use")).toBeDefined();
    expect(paypal.getAttribute("href")).toBe("/settings/connections/new/paypal");
    // The SimpleFIN tile stands beside it, as the phase 21 drawing had it.
    expect(screen.getByRole("link", { name: /SimpleFIN Bridge/ })).toBeDefined();

    // `SYN-R58`, `SYN-R54`: the way a connection reads is a word after its service, so a reader knows
    // why one row offers Sync now and another Import file.
    expect(within(rowFor("Shop PayPal")).getByText("by sync")).toBeDefined();
    expect(within(rowFor("Alex's PayPal")).getByText("by file")).toBeDefined();

    // `SYN-R54`: the third act follows the way. A connection by sync offers the Sync now a SimpleFIN row
    // offers (`SYN-R22`), and a connection by file offers Import file, which opens the file page of
    // `PPL-R20`; neither offers the other's act.
    const bySync = rowFor("Shop PayPal");
    expect(within(bySync).getByLabelText("Sync now").getAttribute("title")).toBe("Sync now");
    expect(within(bySync).queryByLabelText("Import file")).toBeNull();
    const byFile = rowFor("Alex's PayPal");
    const importFile = within(byFile).getByLabelText("Import file");
    expect(importFile.getAttribute("title")).toBe("Import file");
    expect(importFile.getAttribute("href")).toBe("/settings/connections/c-7/import");
    expect(within(byFile).queryByLabelText("Sync now")).toBeNull();

    // `SYN-R54`: the *Last synced* cell of a connection by file names the date of its last import and
    // the word *file*.
    expect(within(byFile).getByText("27 Nov 2026 (file)")).toBeDefined();
    expect(within(bySync).getByText("29 Nov 2026, 06:16")).toBeDefined();

    // `SYN-R13`: a removed connection's third act is drawn and not available, whichever act it is, and
    // its words say that the connection is reconnected from Edit first.
    const removed = rowFor("Old PayPal file");
    const refused = within(removed).getByLabelText("Import file. Reconnect it from Edit first.");
    expect(refused.getAttribute("title")).toBe("Import file. Reconnect it from Edit first.");
    expect(refused.getAttribute("aria-disabled")).toBe("true");
    expect(within(removed).getByText("3 Oct 2026 (file)")).toBeDefined();
  });

  it("SYN-S58 VNM-R01 draws Venmo's tile and the act Venmo's own file has", async () => {
    theScreen({
      "GET /connections": { body: { connections: [...ALL_FIVE, ALEXS_VENMO, OLD_VENMO] } },
    });
    mountScreen(<ConnectionsScreen />);

    await screen.findByText("Alex's Venmo");

    // `SYN-R55` as restated, `SYN-R53`: the box's third tile names the statement rather than the service
    // alone, says what it reads, counts Venmo's own live connections, and opens Venmo's own page.
    const venmo = screen.getByRole("link", { name: /Venmo statement/ });
    expect(
      within(venmo).getByText("Imports the statement file that you download from Venmo."),
    ).toBeDefined();
    expect(within(venmo).getByText("1 of 5 in use")).toBeDefined();
    expect(venmo.getAttribute("href")).toBe("/settings/connections/new/venmo");

    // `SYN-R54` as restated, `VNM-R01`: a Venmo connection reads by file and by nothing else, so its row
    // says so and its third act is the word its own service's file has — Import statement.
    const venmoRow = rowFor("Alex's Venmo");
    expect(within(venmoRow).getByText("Venmo")).toBeDefined();
    expect(within(venmoRow).getByText("by file")).toBeDefined();
    const statement = within(venmoRow).getByLabelText("Import statement");
    expect(statement.getAttribute("title")).toBe("Import statement");
    expect(statement.getAttribute("href")).toBe("/settings/connections/c-9/import");
    expect(within(venmoRow).queryByLabelText("Import file")).toBeNull();
    expect(within(venmoRow).queryByLabelText("Sync now")).toBeNull();
    // `SYN-R54`: its *Last synced* cell names the day of its last import and the word *file*.
    expect(within(venmoRow).getByText("2 Nov 2026 (file)")).toBeDefined();

    // `SYN-R13`: a removed Venmo connection's act is drawn and not available, and its words say that the
    // connection is reconnected from Edit first.
    const removed = rowFor("The old Venmo");
    const refused = within(removed).getByLabelText("Import statement. Reconnect it from Edit first.");
    expect(refused.getAttribute("aria-disabled")).toBe("true");
    expect(within(removed).getByText("never (file)")).toBeDefined();
  });

  it("SYN-R55 SYN-R06 PLD-R04 draws Plaid's tile with its own number of 10 and opens Plaid's page", async () => {
    const held = [
      connection({
        id: "c-20",
        name: "First Platypus Bank",
        service: "PLAID",
        state: "ACTIVE",
        stateText: "This connection has no problems.",
        lastSuccessful: "2026-11-29T06:17:00+00:00",
        lastAttempt: "2026-11-29T06:17:00+00:00",
        outcome: "SUCCEEDED",
      }),
      connection({
        id: "c-21",
        name: "Harbor Credit Union",
        service: "PLAID",
        owner: ALEX.id,
        state: "NEEDS_REATTACH",
        stateText: "Your bank needs you to sign in again. Press Reconnect with Plaid on Edit.",
        lastSuccessful: "2026-11-26T06:17:00+00:00",
        lastAttempt: "2026-11-29T06:17:00+00:00",
        outcome: "CREDENTIAL_REFUSED",
      }),
      connection({
        id: "c-22",
        name: "Old Metro Bank",
        service: "PLAID",
        state: "DISCONNECTED",
        stateText: "Disconnected.",
        lastSuccessful: "2026-10-03T06:17:00+00:00",
        lastAttempt: "2026-10-03T06:17:00+00:00",
        outcome: "SUCCEEDED",
      }),
    ];
    theScreen({ "GET /connections": { body: { connections: [...ALL_FIVE, ...held] } } });
    mountScreen(<ConnectionsScreen />);

    await screen.findByText("First Platypus Bank");

    // `SYN-R06` as restated: Plaid's number is 10, and the two live Plaid connections count, the
    // disconnected one does not. The tile stands second, as the approved drawing has it.
    const tile = screen.getByRole("link", { name: /Plaid/ });
    expect(within(tile).getByText("Reads your bank and card accounts.")).toBeDefined();
    expect(within(tile).getByText("2 of 10 in use")).toBeDefined();
    expect(tile.getAttribute("href")).toBe("/settings/connections/new/plaid");
    const tiles = screen.getAllByRole("link", { name: /in use|Reads|Syncs|Imports/ });
    expect(tiles.map((one) => one.getAttribute("href"))).toEqual([
      "/settings/connections/new/simplefin",
      "/settings/connections/new/plaid",
      "/settings/connections/new/paypal",
      "/settings/connections/new/venmo",
    ]);

    // `SYN-R54`, `SYN-R58`: a Plaid row says Plaid and *by sync*, and offers Sync now.
    const row = rowFor("First Platypus Bank");
    expect(within(row).getByText("Plaid")).toBeDefined();
    expect(within(row).getByText("by sync")).toBeDefined();
    expect(within(row).getByLabelText("Sync now")).toBeDefined();

    // `PLD-R19`: a Plaid connection that must sign in again says so in the words of the task, and
    // SimpleFIN's row of the same state keeps its own words.
    expect(within(rowFor("Harbor Credit Union")).getByText("Sign in again")).toBeDefined();
    expect(within(rowFor("Summit Card Services")).getByText("Needs re-attach")).toBeDefined();

    // `SYN-R13`: a removed Plaid connection's Sync now is drawn and not available.
    const removed = rowFor("Old Metro Bank");
    expect(within(removed).getByText("Disconnected")).toBeDefined();
    expect(
      within(removed).getByLabelText("Sync now. Reconnect it from Edit first.").getAttribute("aria-disabled"),
    ).toBe("true");
  });
});
