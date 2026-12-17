/**
 * Edit on a Plaid connection: Reconnect with Plaid, what Disconnect says and what it reports back, the
 * existing-account choice, the twin warning, and Move feed (slice 27.8).
 *
 * `docs/mocks/phase-27-plaid/edit-plaid.html`, `edit-plaid-map.html`, `move-feed.html`,
 * `move-feed-confirm.html` and `states.html` are the approved drawings. What a page can be held to is what
 * it sends and what it says: Link is the stand-in of `test/plaidLink.ts`, so these tests prove the
 * calls and the words and not Plaid's own window (checked by hand in slice 27.9).
 *
 * The rules: `PLD-R08` (Reconnect), `PLD-R20`, `PLD-S24` (Disconnect), `SYN-R19` and `SYN-S63` (the
 * twin), `SYN-R60` and `SYN-S60` (an existing account), `SYN-R61` and `SYN-S61` (Move feed, and Cancel
 * sends nothing), `SYN-R62` (the switch-over date, said before the Owner chooses), and `PLD-R12` (an
 * account Spendle cannot read is drawn, and not offered).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { removeTheLink, standInForLink } from "../../test/plaidLink";
import { ConnectionEditScreen } from "./ConnectionEditScreen";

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

function connection(
  id: string,
  name: string,
  service: string,
  owner: string,
  state = "ACTIVE",
): Record<string, unknown> {
  return {
    id,
    name,
    service,
    way: "SYNC",
    state,
    state_text: "This connection has no problems.",
    created_by_member_id: owner,
    created_at: "2026-11-12T14:03:00+00:00",
    last_successful_sync_at: "2026-11-29T06:17:00+00:00",
    last_attempt_at: "2026-11-29T06:17:00+00:00",
    last_attempt_outcome: "SUCCEEDED",
  };
}

const PLATYPUS = connection("p-1", "First Platypus Bank", "PLAID", SAM.id);
const HARBOR = connection("p-2", "Harbor Credit Union", "PLAID", ALEX.id);
const NORTHFIELD = connection("c-1", "Northfield Bank", "SIMPLEFIN", SAM.id);
const LAKESIDE = connection("c-2", "Lakeside Bank", "SIMPLEFIN", ALEX.id);

function reported(
  id: string,
  connectionId: string,
  name: string,
  state: string,
  extra: Record<string, unknown> = {},
): Record<string, unknown> {
  return {
    id,
    source_account_id: `source-${id}`,
    conn_id: connectionId,
    name,
    currency: "USD",
    state,
    spendle_account_id: state === "MAPPED" ? "a-1" : null,
    reported_at: "2026-11-29T06:17:00+00:00",
    no_longer_reported: false,
    duplicate_of_connection_id: null,
    institution: "First Platypus Bank",
    mask: null,
    kind: "depository",
    subtype: "checking",
    not_mappable_because: null,
    twin: null,
    switch_over_date: null,
    switched_from_connection_id: null,
    ...extra,
  };
}

const JOINT = {
  id: "a-1",
  name: "Joint Checking",
  reported_name: "Plaid Checking",
  type: "CHECKING",
  institution_name: "First Platypus Bank",
  owner_member_id: SAM.id,
  visibility: "SHARED",
  status: "ACTIVE",
  linked: true,
  opening_balance_minor: 0,
  created_at: "2026-11-03T12:00:00+00:00",
  balance: {
    minor_units: 241807,
    currency: "USD",
    taken_at: "2026-11-29T06:17:00+00:00",
    as_of: null,
    last_synced_at: "2026-11-29T06:17:00+00:00",
  },
};

const THE_TWIN = {
  connection_id: "p-2",
  connection_name: "Harbor Credit Union",
  owner_member_id: ALEX.id,
  owner_name: "Alex Chen",
  reported_account_id: "h-r-1",
};

function reportedFor(connectionId: string, accounts: Record<string, unknown>[], existing = []) {
  return {
    connection_id: connectionId,
    reported_by: "Plaid",
    last_reported_at: "2026-11-29T06:17:00+00:00",
    counts: { reported: accounts.length, mapped: 1, ignored: 0, not_tracked: 2, duplicates: 0 },
    accounts,
    existing_accounts: existing,
  };
}

const PLATYPUS_ACCOUNTS = [
  reported("r-1", "p-1", "Plaid Checking", "MAPPED", { mask: "4821" }),
  reported("r-2", "p-1", "Plaid Money Market", "UNMAPPED", { mask: "7712", subtype: "savings" }),
  reported("r-3", "p-1", "Plaid Credit Card", "UNMAPPED", {
    mask: "0093",
    kind: "credit",
    subtype: "credit card",
    twin: THE_TWIN,
  }),
  reported("r-4", "p-1", "Plaid Brokerage", "UNMAPPED", {
    mask: "5530",
    kind: "investment",
    subtype: "brokerage",
    not_mappable_because:
      "Spendle reads bank and card accounts. It does not read investment accounts.",
  }),
];

const EXISTING = [
  { id: "a-7", name: "Old Checking", type: "CHECKING", newest_posted_date: "2026-11-30" },
  { id: "a-8", name: "Cash Jar", type: "CASH", newest_posted_date: "2026-11-02" },
];

function theScreen(
  routes: Parameters<typeof stubApi>[0] = {},
  connectionRow: Record<string, unknown> = PLATYPUS,
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /members": { body: { members: [SAM, ALEX] } },
    "GET /connections": {
      body: { connections: [connectionRow, HARBOR, NORTHFIELD, LAKESIDE] },
    },
    "GET /accounts": { body: { accounts: [JOINT] } },
    "GET /connections/p-1/reported-accounts": {
      body: reportedFor("p-1", PLATYPUS_ACCOUNTS, EXISTING as never),
    },
    "GET /connections/p-2/reported-accounts": {
      body: reportedFor("p-2", [
        reported("h-r-1", "p-2", "Plaid Checking", "MAPPED", { mask: "4821" }),
        reported("h-r-2", "p-2", "Harbor Savings", "UNMAPPED", { mask: "1100", subtype: "savings" }),
      ]),
    },
    "GET /connections/c-1/reported-accounts": {
      body: reportedFor("c-1", [
        reported("n-r-1", "c-1", "Northfield Joint", "UNMAPPED", {
          institution: null,
          kind: null,
          subtype: null,
        }),
      ]),
    },
    "GET /connections/c-2/reported-accounts": { body: reportedFor("c-2", []) },
    ...routes,
  });
}

function atTheEditPage(): ReturnType<typeof mountScreen> {
  return mountScreen(<ConnectionEditScreen />, {
    route: "/settings/connections/:connectionId/edit",
    at: "/settings/connections/p-1/edit",
  });
}

function rowOf(name: string): HTMLElement {
  return screen.getByText(name).closest("tr") as HTMLElement;
}

afterEach(() => {
  removeTheLink();
  vi.unstubAllGlobals();
});

describe("Edit on a Plaid connection: Reconnect and Disconnect", () => {
  it("PLD-R08 offers Reconnect with Plaid in place of the setup token", async () => {
    theScreen({}, { ...PLATYPUS, state: "NEEDS_REATTACH" });
    atTheEditPage();

    await screen.findByRole("heading", { name: "Edit First Platypus Bank" });
    expect(screen.getByRole("button", { name: "Reconnect with Plaid" })).toBeDefined();
    expect(
      screen.getByText(
        "Your bank can ask you to sign in again. Then Spendle cannot read this connection until you do. Spendle keeps its accounts and its history.",
      ),
    ).toBeDefined();
    expect(screen.queryByText("Setup token")).toBeNull();
    expect(screen.queryByLabelText("New setup token")).toBeNull();
    // The state's pill names the task (`PLD-R19`).
    expect(screen.getByText("Sign in again")).toBeDefined();
  });

  it("PLD-S10 PLD-R08 asks for an update link token, opens Link, and sends only the reconnect", async () => {
    const link = standInForLink();
    const api = theScreen({
      "POST /plaid/connections/p-1/link-token": { body: { link_token: "link-update-1" } },
      "POST /plaid/connections/p-1/reconnect": { body: { connection: PLATYPUS } },
    });
    atTheEditPage();

    fireEvent.click(await screen.findByRole("button", { name: "Reconnect with Plaid" }));
    await waitFor(() => expect(link.created).toEqual([{ token: "link-update-1" }]));
    link.succeed("public-ignored");

    await waitFor(() => expect(callsTo(api.calls, "/plaid/connections/p-1/reconnect")).toHaveLength(1));
    // Update mode sends no public token: the connection keeps its token, its cursor and its rows.
    expect(callsTo(api.calls, "/plaid/connections/p-1/reconnect")[0]?.body).toBeUndefined();
    expect(callsTo(api.calls, "/plaid/connections")).toHaveLength(0);
  });

  it("PLD-S09 sends nothing after the link token when Link is closed, and says so", async () => {
    const link = standInForLink();
    const api = theScreen({
      "POST /plaid/connections/p-1/link-token": { body: { link_token: "link-update-1" } },
    });
    atTheEditPage();

    fireEvent.click(await screen.findByRole("button", { name: "Reconnect with Plaid" }));
    await waitFor(() => expect(link.created).toHaveLength(1));
    link.close();

    expect(await screen.findByText("Spendle changed nothing")).toBeDefined();
    expect(callsTo(api.calls, "/plaid/connections/p-1/reconnect")).toHaveLength(0);
  });

  it("PLD-R20 says Spendle tells Plaid first, and sends nothing until the confirmation is pressed", async () => {
    const api = theScreen({
      "DELETE /connections/p-1": {
        body: { connection: { ...PLATYPUS, state: "DISCONNECTED" }, item_removal: "REMOVED" },
      },
    });
    atTheEditPage();

    await screen.findByRole("heading", { name: "Edit First Platypus Bank" });
    expect(
      screen.getByText(
        "Spendle tells Plaid to remove this connection. Spendle deletes its access to your bank. The accounts and all their transactions stay.",
      ),
    ).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Disconnect" }));
    expect(
      await screen.findByText(
        "Spendle tells Plaid to remove this connection, and deletes its access to your bank. The accounts and all their transactions stay. You can connect the bank again later.",
      ),
    ).toBeDefined();
    expect(callsTo(api.calls, "/connections/p-1").some((call) => call.method === "DELETE")).toBe(false);

    fireEvent.click(screen.getByRole("button", { name: "Disconnect First Platypus Bank" }));
    await waitFor(() =>
      expect(callsTo(api.calls, "/connections/p-1").some((call) => call.method === "DELETE")).toBe(true),
    );
    // A removed Item needs no notice.
    expect(screen.queryByText("Plaid did not answer")).toBeNull();
  });

  it("PLD-S24 PLD-R20 says the Item can still show in Plaid's dashboard when the removal failed", async () => {
    theScreen({
      "DELETE /connections/p-1": {
        body: { connection: { ...PLATYPUS, state: "DISCONNECTED" }, item_removal: "NOT_REMOVED" },
      },
    });
    atTheEditPage();

    fireEvent.click(await screen.findByRole("button", { name: "Disconnect" }));
    fireEvent.click(await screen.findByRole("button", { name: "Disconnect First Platypus Bank" }));

    expect(await screen.findByText("Plaid did not answer")).toBeDefined();
    expect(
      screen.getByText(
        "Spendle disconnected the connection and deleted its access. The connection can still show in your Plaid dashboard. Remove it there if you want.",
      ),
    ).toBeDefined();
  });
});

describe("Edit on a Plaid connection: the accounts", () => {
  it("PLD-R12 names each account by its kind and last digits, offers Move feed on a fed one, and refuses an investment account", async () => {
    theScreen();
    atTheEditPage();

    await screen.findByText("Plaid Checking");
    expect(within(rowOf("Plaid Checking")).getByText("Checking · ends in 4821")).toBeDefined();
    expect(within(rowOf("Plaid Checking")).getByRole("button", { name: "Move feed" })).toBeDefined();
    expect(within(rowOf("Plaid Checking")).getByRole("button", { name: "Stop syncing" })).toBeDefined();
    expect(within(rowOf("Plaid Money Market")).getByText("Savings · ends in 7712")).toBeDefined();

    const brokerage = rowOf("Plaid Brokerage");
    expect(within(brokerage).getByText("Cannot be added")).toBeDefined();
    expect(
      within(brokerage).getByText(
        "Spendle reads bank and card accounts. It does not read investment accounts.",
      ),
    ).toBeDefined();
    expect(within(brokerage).queryByRole("button", { name: "Add" })).toBeNull();
  });

  it("SYN-R60 SYN-S60 maps onto an account that exists, says the switch-over before it is chosen, and sends only its id", async () => {
    const api = theScreen({
      "POST /connections/p-1/reported-accounts/r-2/map": {
        body: { reported_account: reported("r-2", "p-1", "Plaid Money Market", "MAPPED") },
      },
    });
    atTheEditPage();

    await screen.findByText("Plaid Money Market");
    fireEvent.click(within(rowOf("Plaid Money Market")).getByRole("button", { name: "Add" }));
    await screen.findByRole("heading", { name: "Add Plaid Money Market" });
    // The two choices of the approved drawing, the first selected.
    const fresh = screen.getByRole("radio", { name: "Make a new account" }) as HTMLInputElement;
    expect(fresh.checked).toBe(true);
    fireEvent.click(screen.getByRole("radio", { name: "Use an account that Spendle already has" }));

    // A new account's own fields are gone: the existing one keeps its name, its type and its owner.
    // (The page's own rename field is also labelled Name, so the form's field is found by its id.)
    expect(document.getElementById("mapping-name")).toBeNull();
    const choice = screen.getByLabelText("Account") as HTMLSelectElement;
    fireEvent.change(choice, { target: { value: "a-7" } });
    expect(
      screen.getByText("Old Checking · Checking · last transaction 30 Nov 2026"),
    ).toBeDefined();
    expect(screen.getByText("Spendle stores no transaction dated on or before 30 Nov 2026.")).toBeDefined();
    expect(
      screen.getByText(
        "The account holds those already. Spendle stores the transactions after that day. You can add a missing one by hand.",
      ),
    ).toBeDefined();
    expect(callsTo(api.calls, "/connections/p-1/reported-accounts/r-2/map")).toHaveLength(0);

    fireEvent.click(screen.getByRole("button", { name: "Use this account" }));
    await waitFor(() =>
      expect(callsTo(api.calls, "/connections/p-1/reported-accounts/r-2/map")).toHaveLength(1),
    );
    expect(callsTo(api.calls, "/connections/p-1/reported-accounts/r-2/map")[0]?.body).toEqual({
      existing_account_id: "a-7",
    });
  });

  it("SYN-R62 says there is no date to name for an account that holds no transaction yet", async () => {
    theScreen({
      "GET /connections/p-1/reported-accounts": {
        body: reportedFor(
          "p-1",
          PLATYPUS_ACCOUNTS,
          [{ id: "a-9", name: "Empty One", type: "CHECKING", newest_posted_date: null }] as never,
        ),
      },
    });
    atTheEditPage();

    await screen.findByText("Plaid Money Market");
    fireEvent.click(within(rowOf("Plaid Money Market")).getByRole("button", { name: "Add" }));
    fireEvent.click(await screen.findByRole("radio", { name: "Use an account that Spendle already has" }));
    fireEvent.change(screen.getByLabelText("Account"), { target: { value: "a-9" } });

    expect(screen.getByText("Spendle stores every transaction that Plaid sends for it.")).toBeDefined();
    expect(screen.queryByText(/stores no transaction dated/)).toBeNull();
  });

  it("SYN-R60 disables the choice and says why when no account is free to take a feed", async () => {
    theScreen({
      "GET /connections/p-1/reported-accounts": { body: reportedFor("p-1", PLATYPUS_ACCOUNTS, []) },
    });
    atTheEditPage();

    await screen.findByText("Plaid Money Market");
    fireEvent.click(within(rowOf("Plaid Money Market")).getByRole("button", { name: "Add" }));
    const existing = (await screen.findByRole("radio", {
      name: "Use an account that Spendle already has",
    })) as HTMLInputElement;
    expect(existing.disabled).toBe(true);
    expect(screen.getByText("No account is free. Every account already has a feed, or it is not active.")).toBeDefined();
  });

  it("SYN-S63 SYN-R19 names the twin and its Owner, and offers the three ways out without refusing", async () => {
    const api = theScreen({
      "POST /connections/p-1/reported-accounts/r-3/ignore": {
        body: { reported_account: reported("r-3", "p-1", "Plaid Credit Card", "IGNORED") },
      },
    });
    atTheEditPage();

    await screen.findByText("Plaid Credit Card");
    fireEvent.click(within(rowOf("Plaid Credit Card")).getByRole("button", { name: "Add" }));

    const warning = await screen.findByRole("region", {
      name: "The same account at another connection",
    });
    expect(within(warning).getByText("Alex Chen's Plaid connection reads an account like this one")).toBeDefined();
    expect(
      within(warning).getByText(
        "Alex Chen's Harbor Credit Union connection reads a credit card account that ends in 0093, at the same bank. It can be the same account. Spendle does not refuse a second connection. Choose what to do.",
      ),
    ).toBeDefined();
    expect(within(warning).getByRole("button", { name: "Add it as its own account" })).toBeDefined();
    expect(within(warning).getByRole("button", { name: "Move the feed to it" })).toBeDefined();

    fireEvent.click(within(warning).getByRole("button", { name: "Ignore it" }));
    await waitFor(() =>
      expect(callsTo(api.calls, "/connections/p-1/reported-accounts/r-3/ignore")).toHaveLength(1),
    );
  });

  it("SYN-S63 shows no warning for an account with no twin", async () => {
    theScreen();
    atTheEditPage();

    await screen.findByText("Plaid Money Market");
    fireEvent.click(within(rowOf("Plaid Money Market")).getByRole("button", { name: "Add" }));
    await screen.findByRole("heading", { name: "Add Plaid Money Market" });
    expect(screen.queryByRole("region", { name: "The same account at another connection" })).toBeNull();
  });
});

describe("Edit on a Plaid connection: Move feed", () => {
  async function openMove(): Promise<void> {
    await screen.findByText("Plaid Checking");
    fireEvent.click(within(rowOf("Plaid Checking")).getByRole("button", { name: "Move feed" }));
    await screen.findByRole("heading", { name: "Move the feed of Joint Checking?" });
  }

  it("SYN-R61 lists the unmapped accounts of the other live connections, and no mapped or own account", async () => {
    theScreen();
    atTheEditPage();
    await openMove();

    const list = (await screen.findByLabelText("Read it from")) as HTMLSelectElement;
    await waitFor(() => expect(list.options.length).toBeGreaterThan(1));
    const words = [...list.options].map((one) => one.textContent);
    expect(words).toContain("Harbor Credit Union (Plaid, Alex Chen) · Harbor Savings, ends in 1100");
    expect(words).toContain("Northfield Bank (SimpleFIN, Sam Rivera) · Northfield Joint");
    // The mapped account of Harbor, and anything of this connection, are not offered (`SYN-R61`).
    expect(words.join("|")).not.toContain("Plaid Checking");
    expect(words.join("|")).not.toContain("Plaid Money Market");
  });

  it("SYN-S61 names both connections and the price, sends nothing on Cancel, and moves on the second press", async () => {
    const api = theScreen({
      "POST /connections/p-1/reported-accounts/r-1/move": {
        body: { reported_account: reported("r-1", "p-1", "Plaid Checking", "UNMAPPED") },
      },
    });
    atTheEditPage();
    await openMove();

    const list = (await screen.findByLabelText("Read it from")) as HTMLSelectElement;
    await waitFor(() => expect(list.options.length).toBeGreaterThan(1));
    fireEvent.change(list, { target: { value: "c-1:n-r-1" } });
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));

    expect(
      await screen.findByText(
        "Spendle reads Joint Checking from First Platypus Bank (Plaid). Spendle will read it from Northfield Bank (SimpleFIN) instead. The account keeps every transaction, split, link, category and tag.",
      ),
    ).toBeDefined();
    expect(screen.getByText("First Platypus Bank (Plaid, Sam Rivera)")).toBeDefined();
    expect(screen.getByText("Northfield Bank (SimpleFIN, Sam Rivera), Northfield Joint")).toBeDefined();
    expect(
      screen.getByText(
        "The two services give one purchase two ids, so Spendle cannot tell a repeat from a new transaction. If the old connection missed a transaction in that time, you can add it by hand.",
      ),
    ).toBeDefined();
    expect(callsTo(api.calls, "/connections/p-1/reported-accounts/r-1/move")).toHaveLength(0);

    // Cancel sends nothing (`SYN-S61`).
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(callsTo(api.calls, "/connections/p-1/reported-accounts/r-1/move")).toHaveLength(0);
    expect(screen.queryByRole("heading", { name: "Move the feed of Joint Checking?" })).toBeNull();

    await openMove();
    const again = (await screen.findByLabelText("Read it from")) as HTMLSelectElement;
    await waitFor(() => expect(again.options.length).toBeGreaterThan(1));
    fireEvent.change(again, { target: { value: "c-1:n-r-1" } });
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    fireEvent.click(await screen.findByRole("button", { name: "Move the feed" }));

    await waitFor(() =>
      expect(callsTo(api.calls, "/connections/p-1/reported-accounts/r-1/move")).toHaveLength(1),
    );
    expect(callsTo(api.calls, "/connections/p-1/reported-accounts/r-1/move")[0]?.body).toEqual({
      to_connection_id: "c-1",
      to_reported_account_id: "n-r-1",
    });
  });

  it("SYN-R61 prints the server's refusal of a move in the confirmation", async () => {
    theScreen({
      "POST /connections/p-1/reported-accounts/r-1/move": {
        status: 409,
        body: { error: { code: "account_already_has_a_feed", message: "That account already has a feed." } },
      },
    });
    atTheEditPage();
    await openMove();
    const list = (await screen.findByLabelText("Read it from")) as HTMLSelectElement;
    await waitFor(() => expect(list.options.length).toBeGreaterThan(1));
    fireEvent.change(list, { target: { value: "c-1:n-r-1" } });
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    fireEvent.click(await screen.findByRole("button", { name: "Move the feed" }));

    expect(await screen.findByText("That account already has a feed.")).toBeDefined();
  });

  it("SYN-S63 moves the twin's feed to this account from the warning, after the same confirmation", async () => {
    const api = theScreen({
      "POST /connections/p-2/reported-accounts/h-r-1/move": {
        body: { reported_account: reported("h-r-1", "p-2", "Plaid Checking", "UNMAPPED") },
      },
    });
    atTheEditPage();

    await screen.findByText("Plaid Credit Card");
    fireEvent.click(within(rowOf("Plaid Credit Card")).getByRole("button", { name: "Add" }));
    const warning = await screen.findByRole("region", {
      name: "The same account at another connection",
    });
    fireEvent.click(within(warning).getByRole("button", { name: "Move the feed to it" }));
    expect(
      await screen.findByText(/Spendle will read it from First Platypus Bank \(Plaid\) instead/),
    ).toBeDefined();
    expect(callsTo(api.calls, "/connections/p-2/reported-accounts/h-r-1/move")).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Move the feed" }));

    await waitFor(() =>
      expect(callsTo(api.calls, "/connections/p-2/reported-accounts/h-r-1/move")).toHaveLength(1),
    );
    expect(callsTo(api.calls, "/connections/p-2/reported-accounts/h-r-1/move")[0]?.body).toEqual({
      to_connection_id: "p-1",
      to_reported_account_id: "r-3",
    });
  });
});
