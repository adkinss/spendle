/**
 * The Connections screen: the state of every bank link, the facts an Owner acts on, and the acts.
 *
 * Named after the requirements and scenarios it exercises, like the members and accounts screens,
 * because `003`'s scenarios are named by the backend's own tests — except `SYN-S35`, whose second
 * clause is a screen's: a connection in each of the five states, each named in words, with the last
 * successful sync time shown and no state distinguishable only by its colour.
 *
 * `docs/mocks/phase-03-simplefin/connections.html` is the reference for the markup, and what is
 * proved here is what only a screen can be held to: that the state's sentence is the API's rather
 * than one this screen wrote (`SYN-R30`), that a claim sends one field and shows the refusal under
 * it (`SYN-R02`), that a rename sends one field (`SYN-R01`), and that a disconnection is a step to
 * be confirmed rather than a click that already happened (`SYN-R12`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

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

/** One connection, as the list answers with it (`SYN-R07`, `SYN-R30`). */
function connection(
  id: string,
  name: string,
  state: string,
  stateText: string,
  lastSuccessful: string | null,
  lastAttempt: string | null,
  outcome: string | null,
) {
  return {
    id,
    name,
    state,
    state_text: stateText,
    created_by_member_id: "m-1",
    created_at: "2026-11-03T12:00:00+00:00",
    last_successful_sync_at: lastSuccessful,
    last_attempt_at: lastAttempt,
    last_attempt_outcome: outcome,
  };
}

/** The five states, one connection each, as `failure-states.html` draws them (`SYN-R29`). */
const NORTHFIELD = connection(
  "c-1",
  "Northfield Bank",
  "ACTIVE",
  "Everything is working. Spendle checks the bank once a day.",
  "2026-11-29T06:14:00+00:00",
  "2026-11-29T06:14:00+00:00",
  "SUCCEEDED",
);
const COASTAL = connection(
  "c-2",
  "Coastal Credit Union",
  "NEEDS_ATTENTION",
  "The bank didn't answer. Nothing was lost, and Spendle tries again at the next daily sync.",
  "2026-11-27T06:14:00+00:00",
  "2026-11-29T06:14:00+00:00",
  "UNAVAILABLE",
);
const LAPSED = connection(
  "c-3",
  "Old Savings",
  "PAYMENT_DUE",
  "SimpleFIN Bridge says its subscription has lapsed. That's a billing problem at SimpleFIN, not a fault in Spendle.",
  "2026-11-24T06:14:00+00:00",
  "2026-11-29T06:14:00+00:00",
  "PAYMENT_REQUIRED",
);
const REFUSED = connection(
  "c-4",
  "Holiday Account",
  "NEEDS_REATTACH",
  "The bank refuses the sign-in Spendle holds. Only a new setup token fixes it.",
  "2026-11-20T06:14:00+00:00",
  "2026-11-28T06:14:00+00:00",
  "CREDENTIAL_REFUSED",
);
const REMOVED = connection(
  "c-5",
  "Credit Union",
  "DISCONNECTED",
  "The member removed this connection.",
  "2026-11-18T06:14:00+00:00",
  "2026-11-18T06:14:00+00:00",
  "SUCCEEDED",
);
const ALL_FIVE = [NORTHFIELD, COASTAL, LAPSED, REFUSED, REMOVED];

const COUNTS = { reported: 6, mapped: 3, ignored: 1, not_tracked: 2, duplicates: 0 };

function reportedFor(connectionId: string) {
  return {
    connection_id: connectionId,
    reported_by: "Northfield Bank",
    last_reported_at: "2026-11-29T06:14:00+00:00",
    counts: COUNTS,
    accounts: [
      {
        id: "r-1",
        source_account_id: "1291-8823",
        conn_id: "CON-1",
        name: "Everyday Checking",
        currency: "USD",
        state: "MAPPED",
        spendle_account_id: "a-1",
        reported_at: "2026-11-29T06:14:00+00:00",
        no_longer_reported: false,
        duplicate_of_connection_id: null,
      },
      {
        id: "r-2",
        source_account_id: "1291-8877",
        conn_id: "CON-1",
        name: "Visa ••4412",
        currency: "USD",
        state: "MAPPED",
        spendle_account_id: "a-2",
        reported_at: "2026-11-21T06:14:00+00:00",
        no_longer_reported: true,
        duplicate_of_connection_id: null,
      },
    ],
  };
}

function theScreen(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: { ...VIEWER, member } },
    "GET /members": { body: { members: [SAM] } },
    "GET /connections": { body: { connections: ALL_FIVE } },
    "* /connections/c-1/reported-accounts": { body: reportedFor("c-1") },
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});


describe("the connections screen", () => {
  it("SYN-S35 names each of the five states in words, with the last successful sync time", async () => {
    theScreen();
    mountScreen(<ConnectionsScreen />);

    // `SYN-R29`, `SYN-R31`: five states, each its own word — never a colour alone (`SPD-R34`).
    const fiveStates: [string, string][] = [
      ["Active", "Everything is working. Spendle checks the bank once a day."],
      [
        "Needs attention",
        "The bank didn't answer. Nothing was lost, and Spendle tries again at the next daily sync.",
      ],
      [
        "Payment due",
        "SimpleFIN Bridge says its subscription has lapsed. That's a billing problem at SimpleFIN, not a fault in Spendle.",
      ],
      [
        "Needs re-attach",
        "The bank refuses the sign-in Spendle holds. Only a new setup token fixes it.",
      ],
      ["Disconnected", "The member removed this connection."],
    ];
    for (const [words, sentence] of fiveStates) {
      expect(await screen.findByText(words)).toBeDefined();
      // `SYN-R30`: the sentence is the server's, printed where it arrived rather than written here.
      expect(screen.getByText(sentence)).toBeDefined();
    }
    expect(screen.getAllByText(/Last sync 29 Nov 2026, 06:14/).length).toBeGreaterThan(0);
  });

  it("counts the connections that are not active as inactive", async () => {
    theScreen();
    mountScreen(<ConnectionsScreen />);

    // The member asked for this word on 2026-12-09
    // (`docs/amendments/000-vision-plain-words-second-pass.md` section 5.7): the count covers every
    // state that is not active — needs attention, payment due, needs re-attach and disconnected — so
    // one summary word covers all four, where the mock's *needs attention* named only one of them.
    expect(await screen.findByText("1 active · 4 inactive")).toBeDefined();
  });

  it("SYN-R07 SYN-R14 shows what each bank reported and the accounts it feeds", async () => {
    theScreen();
    mountScreen(<ConnectionsScreen />);

    await screen.findByText("Northfield Bank");
    expect(await screen.findByText("6 found · 3 synced · 1 ignored · 2 not set up")).toBeDefined();
    // The mapped names are the reported accounts' own, with `SYN-R45`'s mark beside one of them.
    expect(screen.getByText("Everyday Checking, Visa ••4412 (no longer at the bank)")).toBeDefined();
    expect(screen.getByText("Accounts synced")).toBeDefined();
    // `SYN-R07`: the card names the member who made the connection, when, and how many accounts it
    // now synced.
    expect(screen.getAllByText(/^Added 3 Nov 2026, 12:00 by Sam Rivera/).length).toBe(5);
    expect(screen.getAllByText(/· 3 accounts/).length).toBe(1);
  });

  it("SYN-R21 SYN-R22 shows the sync hour and says the limit in one sentence", async () => {
    theScreen();
    mountScreen(<ConnectionsScreen />);

    expect(await screen.findByText("Syncs daily at")).toBeDefined();
    expect(screen.getByText("06:00")).toBeDefined();
    expect(screen.getAllByText("You can sync once an hour.").length).toBeGreaterThan(0);
  });

  it("SYN-R01 SYN-R07 renames a connection, and sends the name and nothing else", async () => {
    const api = theScreen({
      "PATCH /connections/c-1": { body: { connection: { ...NORTHFIELD, name: "Holiday" } } },
    });
    mountScreen(<ConnectionsScreen />);
    await screen.findByText("Northfield Bank");

    const card = screen.getByText("Northfield Bank").closest("section") as HTMLElement;
    fireEvent.click(within(card).getByRole("button", { name: "Rename" }));
    fireEvent.change(within(card).getByLabelText("Name"), { target: { value: "Holiday" } });
    fireEvent.click(within(card).getByRole("button", { name: "Save the name" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1").some((call) => call.method === "PATCH")).toBe(
        true,
      );
    });
    const sent = callsTo(api.calls, "/connections/c-1").find((call) => call.method === "PATCH");
    expect(sent?.body).toEqual({ name: "Holiday" });
  });

  it("SYN-R22 SYN-R26 starts a sync and shows the API's refusal when the state may not run", async () => {
    const api = theScreen({
      "POST /connections/c-3/sync": {
        status: 409,
        body: {
          error: {
            code: "connection_waits_for_the_owner",
            message:
              "SimpleFIN Bridge says its subscription has lapsed. That's a billing problem at SimpleFIN, not a fault in Spendle.",
          },
        },
      },
    });
    mountScreen(<ConnectionsScreen />);
    await screen.findByText("Old Savings");

    const card = screen.getByText("Old Savings").closest("section") as HTMLElement;
    fireEvent.click(within(card).getByRole("button", { name: "Check again now" }));

    // `SYN-R26`: the attempt is allowed and the refusal says why — in the server's own sentence.
    expect(
      await screen.findByText(
        "SimpleFIN Bridge says its subscription has lapsed. That's a billing problem at SimpleFIN, not a fault in Spendle.",
      ),
    ).toBeDefined();
    expect(callsTo(api.calls, "/connections/c-3/sync").length).toBe(1);
  });

  it("SYN-R02 SYN-R04 claims a pasted token and shows the refusal under the field", async () => {
    const api = theScreen({
      "POST /connections/claim": {
        status: 422,
        body: {
          error: {
            code: "invalid_claim_address",
            message: "A setup token names an address, and 'bridge.example' isn't https.",
            field: "setup_token",
          },
        },
      },
    });
    mountScreen(<ConnectionsScreen />);
    await screen.findByText("Northfield Bank");

    fireEvent.change(screen.getByLabelText("Setup token"), { target: { value: "not-a-token" } });
    fireEvent.click(screen.getByRole("button", { name: "Connect" }));

    expect(
      await screen.findByText("A setup token names an address, and 'bridge.example' isn't https."),
    ).toBeDefined();
    expect(callsTo(api.calls, "/connections/claim")[0]?.body).toEqual({
      setup_token: "not-a-token",
    });
  });

  it("SYN-R08 SYN-R33 SYN-R11 shows a claimed connection waiting to be checked", async () => {
    const staged = connection(
      "c-9",
      "Fresh Claim",
      "ACTIVE",
      "Everything is working.",
      null,
      null,
      null,
    );
    const api = theScreen({
      "GET /connections": { body: { connections: [staged] } },
      "POST /connections/c-9/validate": { body: { connection: staged } },
    });
    mountScreen(<ConnectionsScreen />);

    await screen.findByText("Fresh Claim");
    fireEvent.click(screen.getByRole("button", { name: "Check connection" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-9/validate").length).toBe(1);
    });
    // `SYN-R11`: the credential is drawn in no form at all — not even masked.
    expect(screen.queryByText(/https:\/\//)).toBeNull();
    expect(screen.getByRole("button", { name: "Remove" })).toBeDefined();
  });

  it("SYN-S50 SYN-R52 asks before a staged connection is removed, and names it", async () => {
    // The list answers without the connection once it has gone, so "the staged credential is gone and
    // the connection with it" is read off the list rather than off the call the screen made.
    const staged = connection(
      "c-9",
      "Fresh Claim",
      "ACTIVE",
      "Everything is working.",
      null,
      null,
      null,
    );
    let removed = false;
    const api = theScreen({
      "GET /connections": () => ({ body: { connections: removed ? [] : [staged] } }),
      "POST /connections/c-9/abandon": () => {
        removed = true;
        return { status: 204 };
      },
    });
    mountScreen(<ConnectionsScreen />);
    await screen.findByText("Fresh Claim");

    fireEvent.click(screen.getByRole("button", { name: "Remove" }));

    // The connection is still staged, and the confirmation names it.
    expect(callsTo(api.calls, "/connections/c-9/abandon").length).toBe(0);
    expect(screen.getByText("Fresh Claim")).toBeDefined();
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Remove this connection?")).toBeDefined();
    expect(within(dialog).getByText(/Fresh Claim/)).toBeDefined();
    expect(within(dialog).getByText(/never checked/)).toBeDefined();

    // A cancelled confirmation sends nothing and leaves the connection staged.
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(callsTo(api.calls, "/connections/c-9/abandon").length).toBe(0);
    expect(screen.getByText("Fresh Claim")).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Remove the connection" }),
    );

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-9/abandon").length).toBe(1);
    });
    await waitFor(() => {
      expect(screen.queryByText("Fresh Claim")).toBeNull();
    });
  });

  it("SYN-R12 SYN-R13 disconnects only after saying what is left alone", async () => {
    const api = theScreen({
      "DELETE /connections/c-1": { body: { connection: { ...NORTHFIELD, state: "DISCONNECTED" } } },
    });
    mountScreen(<ConnectionsScreen />);
    await screen.findByText("Northfield Bank");

    const card = screen.getByText("Northfield Bank").closest("section") as HTMLElement;
    fireEvent.click(within(card).getByRole("button", { name: "Disconnect" }));

    // `SYN-R12`, `SYN-R13`: the panel says what happens before anything happens.
    expect(
      await screen.findByText(
        /The accounts and everything in them stay exactly as they are/,
      ),
    ).toBeDefined();
    expect(callsTo(api.calls, "/connections/c-1").some((call) => call.method === "DELETE")).toBe(
      false,
    );

    fireEvent.click(screen.getByRole("button", { name: "Disconnect Northfield Bank" }));
    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1").some((call) => call.method === "DELETE")).toBe(
        true,
      );
    });
  });

  it("SYN-R01 SYN-S01 shows a Member the refused read rather than the connections", async () => {
    theScreen(
      {
        "GET /connections": {
          status: 403,
          body: { error: { code: "forbidden", message: "Only an Owner can manage connections." } },
        },
      },
      { ...SAM, role: "MEMBER" },
    );
    mountScreen(<ConnectionsScreen />);

    // Section 2's one shape for a failed read: the server's sentence says nothing a member can act
    // on, so the screen says the one thing it can — the read failed.
    expect(await screen.findByText("Couldn't load connections.")).toBeDefined();
    expect(screen.queryByText("Northfield Bank")).toBeNull();
  });

  it("says so when the household has linked no bank yet", async () => {
    theScreen({ "GET /connections": { body: { connections: [] } } });
    mountScreen(<ConnectionsScreen />);

    expect(await screen.findByText("No banks connected")).toBeDefined();
    expect(screen.getByRole("button", { name: "Connect" })).toBeDefined();
  });

  it("NAV-S12 points the connections screen's link at the accounts list's own address", async () => {
    theScreen();
    mountScreen(<ConnectionsScreen />);

    // `NAV-R17`: the link that reads the accounts goes to `/accounts`, which is where the list is now
    // — a disconnected connection still offers it, because the accounts it fed are still there.
    const link = await screen.findByRole("link", { name: "Read the accounts" });
    expect(link.getAttribute("href")).toBe("/accounts");
    for (const each of screen.getAllByRole("link")) {
      expect(each.getAttribute("href") ?? "").not.toContain("/transactions/accounts");
    }
  });
});
