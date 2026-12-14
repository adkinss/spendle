/**
 * Settings → Connections → one connection: **Edit**, the page that holds every act that changes a
 * connection (`SYN-R57`).
 *
 * `docs/mocks/phase-21-connections/edit.html` is the approved drawing, and its decisions are what this
 * page holds: the breadcrumb and the head — the connection's name, its state in words and its service,
 * beside a **View** press — the rename, which changes the name and nothing else (`SYN-R07`), the choice
 * of accounts, which is the phase 3 screen moved here whole (`SYN-R15` to `SYN-R20`), a new setup token
 * (`SYN-R33`), read as **Reconnect** for a `DISCONNECTED` connection, and, apart from the rest, the two
 * acts that remove: **Disconnect** (`SYN-R12`) and, for a connection never checked, **Remove**
 * (`SYN-R52`). Each of the two opens the confirmation it opens today and sends nothing itself
 * (`SPD-R38`).
 *
 * `SYN-S56` is the scenario this page *is*: every act that changes the connection is here, the check and
 * Remove are offered to a connection never checked, and neither act that removes is sent until its own
 * confirmation's press.
 *
 * **This file holds the cases that moved here, and each is named.** The four acts of
 * `ConnectionsScreen.test.tsx` — the rename (`SYN-R01`, `SYN-R07`), the check of a claimed connection
 * (`SYN-R08`, `SYN-R33`, `SYN-R11`), the removal that asks first (`SYN-S50`, `SYN-R52`) and the
 * disconnection that says what is left alone (`SYN-R12`, `SYN-R13`) — are that file's own, which left
 * the table in slice 21.3 and are written again here, as the 21.3 note's table says. The seven cases of
 * `ReportedAccountsScreen.test.tsx` are here too, which is what the amendment's section 6 asks: the
 * choice of accounts moves inside Edit, and its assertions are unchanged because the behaviour is.
 *
 * **Three queries moved with them, and each is a query rather than a claim.** (1) The rename's *Name*
 * field and the mapping form's *Name* field stand on one page, so each case reads its field through the
 * panel it belongs to — the duplicate label is a reading named in the `PLAN.md` note of this slice. (2)
 * The staged connection is read by its heading (`Edit Fresh Claim`) rather than by the bare name, which
 * is now part of a heading rather than a card's own `<h2>`. (3) The disconnection's confirmation is read
 * page-wide rather than inside one card, because Edit draws one connection and the page *is* the card.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mount, mountScreen } from "../../test/mount";
import { ConnectionEditScreen } from "./ConnectionEditScreen";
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
    service: "SIMPLEFIN",
    // `SYN-R58`: every SimpleFIN connection reads by sync, which is the way this page's acts follow.
    way: "SYNC",
    state,
    state_text: stateText,
    created_by_member_id: "m-1",
    created_at: "2026-11-03T12:00:00+00:00",
    last_successful_sync_at: lastSuccessful,
    last_attempt_at: lastAttempt,
    last_attempt_outcome: outcome,
  };
}

/** The connection this page is about, working normally. */
const NORTHFIELD = connection(
  "c-1",
  "Northfield Bank",
  "ACTIVE",
  "Everything is working. Spendle checks the bank once a day.",
  "2026-11-29T06:14:00+00:00",
  "2026-11-29T06:14:00+00:00",
  "SUCCEEDED",
);

/** The two values a PayPal connection's Edit page pastes, which is `PPL-R07`'s act (`PPL-R02`). */
const A_CLIENT_ID = "AYx7kN2qD8vLmP0rT5wZ3bE9hJ6cF1sG4uR8nV2yK0aQ";
const A_SECRET = "EXAMPLE-SECRET-VALUE-0000";

/** The second connection, which is what `SYN-R19`'s duplicate is already synced from. */
const COASTAL = connection(
  "c-2",
  "Coastal Credit Union",
  "ACTIVE",
  "Everything is working. Spendle checks the bank once a day.",
  "2026-11-28T06:14:00+00:00",
  "2026-11-28T06:14:00+00:00",
  "SUCCEEDED",
);

/** `SYN-R33`: the bank refuses the sign-in Spendle holds, so only a new setup token fixes it. */
const REFUSED = connection(
  "c-1",
  "Holiday Account",
  "NEEDS_REATTACH",
  "The bank refuses the sign-in Spendle holds. Only a new setup token fixes it.",
  "2026-11-20T06:14:00+00:00",
  "2026-11-28T06:14:00+00:00",
  "CREDENTIAL_REFUSED",
);

/** `SYN-R12`, `SYN-R13`: a member removed it, and Edit is where it is connected again. */
const REMOVED = connection(
  "c-1",
  "Old Town Bank",
  "DISCONNECTED",
  "The member removed this connection.",
  "2026-10-02T06:14:00+00:00",
  "2026-10-02T06:14:00+00:00",
  "SUCCEEDED",
);

/**
 * `SYN-R08`, `SYN-R52`: claimed and never checked — no attempt has been made.
 *
 * Each of these three keeps the same id as `NORTHFIELD`, as `ConnectionViewScreen.test.tsx`'s own
 * `OLD_TOWN` does: the page is about whichever connection the list answers with, and the reads beside
 * it — what the bank reported, the accounts — then answer with the fixture this file already stubs.
 */
const STAGED = connection("c-1", "Fresh Claim", "ACTIVE", "Everything is working.", null, null, null);

/** One reported account, as the read answers with it (`SYN-R14`, `SYN-R45`). */
function reported(
  id: string,
  sourceAccountId: string,
  name: string,
  currency: string,
  state: string,
  extra: Record<string, unknown> = {},
) {
  return {
    id,
    source_account_id: sourceAccountId,
    conn_id: "CON-NORTHFIELD",
    name,
    currency,
    state,
    spendle_account_id: state === "MAPPED" ? "a-1" : null,
    reported_at: "2026-11-29T06:14:00+00:00",
    no_longer_reported: false,
    duplicate_of_connection_id: null,
    ...extra,
  };
}

/** The Spendle account a mapped reported account feeds, which the row names (`SYN-R15`). */
const LINKED_ACCOUNT = {
  id: "a-1",
  name: "Everyday Checking",
  reported_name: null,
  type: "CHECKING",
  institution_name: "Northfield Bank",
  owner_member_id: "m-1",
  visibility: "SHARED",
  status: "ACTIVE",
  linked: true,
  opening_balance_minor: 0,
  created_at: "2026-11-03T12:00:00+00:00",
  balance: {
    minor_units: 421560,
    currency: "USD",
    taken_at: "2026-11-29T09:04:00+00:00",
    as_of: null,
    last_synced_at: "2026-11-29T06:14:00+00:00",
  },
};

/** What Northfield Bank reported: five accounts, in each of the states a row may be in (`SYN-R16`). */
const REPORTED = {
  connection_id: "c-1",
  reported_by: "Northfield Bank",
  last_reported_at: "2026-11-29T06:14:00+00:00",
  counts: { reported: 5, mapped: 2, ignored: 1, not_tracked: 2, duplicates: 1 },
  accounts: [
    reported("r-1", "1291-8823", "Everyday Checking", "USD", "MAPPED"),
    reported("r-2", "5510-2210", "Euro Travel", "EUR", "UNMAPPED"),
    reported("r-3", "1291-9902", "Holiday Savings", "USD", "IGNORED"),
    reported("r-4", "1291-8877", "Visa ••4412", "USD", "MAPPED", {
      no_longer_reported: true,
      spendle_account_id: "a-2",
    }),
    reported("r-5", "1291-8840", "Rewards Card", "USD", "UNMAPPED", {
      duplicate_of_connection_id: "c-2",
    }),
  ],
};

function theScreen(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: { ...VIEWER, member } },
    "GET /members": { body: { members: [SAM] } },
    "GET /connections": { body: { connections: [NORTHFIELD, COASTAL] } },
    "GET /accounts": { body: { accounts: [LINKED_ACCOUNT] } },
    "GET /connections/c-1/reported-accounts": { body: REPORTED },
    ...routes,
  });
}

/** The page's own address: `/settings/connections/{id}/edit` (the amendment's section 5). */
function atTheEditPage(): ReturnType<typeof mountScreen> {
  return mountScreen(<ConnectionEditScreen />, {
    route: "/settings/connections/:connectionId/edit",
    at: "/settings/connections/c-1/edit",
  });
}

/** The panel a press belongs to, which is how a field of two like-named ones is read (see the header). */
function panelOf(button: HTMLElement): HTMLElement {
  return button.closest("section") as HTMLElement;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the connection edit page", () => {
  it("SYN-S56 SYN-R57 offers the rename, the choice of accounts, a new setup token and Disconnect", async () => {
    theScreen();
    atTheEditPage();

    // The head: the connection's own name (`SYN-R57`), its state in words (`SYN-R31`) and its service
    // (`SYN-R53`), with the way back to the table and the way to what the page shows (View).
    expect(await screen.findByRole("heading", { name: "Edit Northfield Bank" })).toBeDefined();
    expect(screen.getByText("Active")).toBeDefined();
    expect(screen.getByText("SimpleFIN")).toBeDefined();
    expect(screen.getByRole("link", { name: "Connections" }).getAttribute("href")).toBe(
      "/settings/connections",
    );
    expect(screen.getByRole("link", { name: "View" }).getAttribute("href")).toBe(
      "/settings/connections/c-1",
    );

    // The rename (`SYN-R07`): one field and one press, in a panel of its own.
    expect(screen.getByRole("heading", { name: "Name" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Save the name" })).toBeDefined();

    // The choice of accounts (`SYN-R15` to `SYN-R20`): the panel whole — the counts, the rows and the
    // form that adds one.
    expect(screen.getByRole("heading", { name: "Choose accounts" })).toBeDefined();
    expect(screen.getByText("Reported accounts")).toBeDefined();
    expect(screen.getByText("Last checked 29 Nov 2026, 06:14.")).toBeDefined();

    // A new setup token (`SYN-R33`), which is the act that ends `NEEDS_REATTACH`.
    expect(screen.getByRole("heading", { name: "Setup token" })).toBeDefined();
    expect(screen.getByLabelText("New setup token")).toBeDefined();
    expect(screen.getByRole("button", { name: "Replace setup token" })).toBeDefined();

    // Disconnect (`SYN-R12`), apart from the rest. A connection that has been checked offers neither
    // the check nor Remove: those are for one that never attached anything (`SYN-R52`).
    expect(screen.getByRole("heading", { name: "Disconnect" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Disconnect" })).toBeDefined();
    expect(screen.queryByRole("button", { name: "Check connection" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Remove" })).toBeNull();
  });

  it("draws the rename's button on the line of its box rather than its title or its hint", async () => {
    theScreen();
    atTheEditPage();
    await screen.findByRole("heading", { name: "Edit Northfield Bank" });

    // No requirement covers where a control sits, and jsdom lays nothing out, so this holds the
    // *cause* of the row standing level — `docs/mocks/phase-21-connections/edit.png` holds the pixels,
    // and the member asked for it on 2026-12-13. The field carries a hint under its box, so a row laid
    // out from the bottom stood the button level with the hint; laid out from the top, the button
    // stands in a band as tall as the box, offset by the title's own line, which is where the box is.
    const save = screen.getByRole("button", { name: "Save the name" });
    const form = save.closest("form") as HTMLElement;
    expect(form.className).toContain("items-start");
    expect(form.className).not.toContain("items-end");
    const title = within(form).getByText("Name");
    const field = title.parentElement as HTMLElement;
    expect(field.firstElementChild).toBe(title);
    const band = save.parentElement as HTMLElement;
    expect(band).not.toBe(form);
    expect(band.className).toContain("min-h-[2.625rem]");
    expect(band.className).toContain("pt-6");
  });

  it("SYN-S56 SYN-R57 SYN-R08 SYN-R52 offers the check and Remove to a connection never checked", async () => {
    theScreen({ "GET /connections": { body: { connections: [STAGED] } } });
    atTheEditPage();

    // `SYN-R08`: the check is the one call that proves the token works, and `SYN-R52`'s Remove stands
    // beside the other act that removes rather than in the middle of the page.
    expect(
      await screen.findByText(
        "Not checked yet. Check connection makes one call to the bridge to prove that the token works.",
      ),
    ).toBeDefined();
    expect(screen.getByRole("button", { name: "Check connection" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Remove" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Disconnect" })).toBeDefined();
  });

  it("SYN-R33 SYN-R57 replaces the setup token of a connection the bank refuses", async () => {
    const api = theScreen({
      "GET /connections": { body: { connections: [REFUSED] } },
      "POST /connections/claim": {
        body: { claim: { claim_address: "bridge.example", connection: REFUSED } },
      },
    });
    atTheEditPage();

    // `SYN-R33`: only a new setup token returns the connection to `ACTIVE`, so the form that takes one
    // is offered — and it is the re-attach, which names the connection it is for.
    expect(await screen.findByText("Needs re-attach")).toBeDefined();
    expect(screen.getByRole("button", { name: "Replace setup token" })).toBeDefined();

    fireEvent.change(screen.getByLabelText("New setup token"), { target: { value: "a-new-token" } });
    fireEvent.click(screen.getByRole("button", { name: "Replace setup token" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/claim").length).toBe(1);
    });
    expect(callsTo(api.calls, "/connections/claim")[0]?.body).toEqual({
      setup_token: "a-new-token",
      connection_id: "c-1",
    });
  });

  it("SYN-R13 SYN-R57 reads the token form as Reconnect for a disconnected connection", async () => {
    const api = theScreen({
      "GET /connections": { body: { connections: [REMOVED] } },
      "POST /connections/claim": {
        body: {
          claim: { claim_address: "bridge.example", connection: { ...REMOVED, state: "ACTIVE" } },
        },
      },
    });
    atTheEditPage();

    // `SYN-R12`, `SYN-R13`: a connection that holds no credential is connected again from here, and the
    // same form says so in its own word.
    expect(await screen.findByText("Disconnected")).toBeDefined();
    expect(
      screen.getByText(
        "Paste a new token to connect the bank again. The accounts and their history stay.",
      ),
    ).toBeDefined();
    expect(screen.getByRole("button", { name: "Reconnect" })).toBeDefined();
    expect(screen.queryByRole("button", { name: "Replace setup token" })).toBeNull();

    fireEvent.change(screen.getByLabelText("New setup token"), { target: { value: "a-new-token" } });
    fireEvent.click(screen.getByRole("button", { name: "Reconnect" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/claim").length).toBe(1);
    });
    expect(callsTo(api.calls, "/connections/claim")[0]?.body).toEqual({
      setup_token: "a-new-token",
      connection_id: "c-1",
    });
  });


  /* The four acts that moved here from `ConnectionsScreen.test.tsx` (the 21.3 note's table). Their
     claims are unchanged; each reads through the panel it belongs to, because Edit draws one page. */

  it("SYN-R01 SYN-R07 renames a connection, and sends the name and nothing else", async () => {
    const api = theScreen({
      "PATCH /connections/c-1": { body: { connection: { ...NORTHFIELD, name: "Holiday" } } },
    });
    atTheEditPage();
    await screen.findByRole("heading", { name: "Edit Northfield Bank" });

    const panel = panelOf(screen.getByRole("button", { name: "Save the name" }));
    fireEvent.change(within(panel).getByLabelText("Name"), { target: { value: "Holiday" } });
    fireEvent.click(within(panel).getByRole("button", { name: "Save the name" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1").some((call) => call.method === "PATCH")).toBe(
        true,
      );
    });
    const sent = callsTo(api.calls, "/connections/c-1").find((call) => call.method === "PATCH");
    expect(sent?.body).toEqual({ name: "Holiday" });
  });

  it("SYN-R08 SYN-R33 SYN-R11 shows a claimed connection waiting to be checked", async () => {
    const api = theScreen({
      "GET /connections": { body: { connections: [STAGED] } },
      "POST /connections/c-1/validate": { body: { connection: STAGED } },
    });
    atTheEditPage();

    await screen.findByRole("heading", { name: "Edit Fresh Claim" });
    fireEvent.click(screen.getByRole("button", { name: "Check connection" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1/validate").length).toBe(1);
    });
    // `SYN-R11`: the credential is drawn in no form at all — not even masked.
    expect(screen.queryByText(/https:\/\//)).toBeNull();
    expect(screen.getByRole("button", { name: "Remove" })).toBeDefined();
  });

  it("SYN-S50 SYN-R52 asks before a staged connection is removed, and names it", async () => {
    // The list answers without the connection once it has gone, so "the staged credential is gone and
    // the connection with it" is read off the list rather than off the call the page made.
    let removed = false;
    const api = theScreen({
      "GET /connections": () => ({ body: { connections: removed ? [] : [STAGED] } }),
      "POST /connections/c-1/abandon": () => {
        removed = true;
        return { status: 204 };
      },
    });
    atTheEditPage();
    await screen.findByRole("heading", { name: "Edit Fresh Claim" });

    fireEvent.click(screen.getByRole("button", { name: "Remove" }));

    // The connection is still staged, and the confirmation names it.
    expect(callsTo(api.calls, "/connections/c-1/abandon").length).toBe(0);
    expect(screen.getByRole("heading", { name: "Edit Fresh Claim" })).toBeDefined();
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Remove this connection?")).toBeDefined();
    expect(within(dialog).getByText(/Fresh Claim/)).toBeDefined();
    expect(within(dialog).getByText(/never checked/)).toBeDefined();

    // A cancelled confirmation sends nothing and leaves the connection staged.
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(callsTo(api.calls, "/connections/c-1/abandon").length).toBe(0);
    expect(screen.getByRole("heading", { name: "Edit Fresh Claim" })).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Remove the connection" }),
    );

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1/abandon").length).toBe(1);
    });
    await waitFor(() => {
      expect(screen.queryByRole("heading", { name: "Edit Fresh Claim" })).toBeNull();
    });
  });

  it("SYN-R12 SYN-R13 disconnects only after saying what is left alone", async () => {
    const api = theScreen({
      "DELETE /connections/c-1": { body: { connection: { ...NORTHFIELD, state: "DISCONNECTED" } } },
    });
    atTheEditPage();
    await screen.findByRole("heading", { name: "Edit Northfield Bank" });

    fireEvent.click(screen.getByRole("button", { name: "Disconnect" }));

    // `SYN-R12`, `SYN-R13`: the confirmation says what happens before anything happens, and the press
    // that opened it sent nothing.
    expect(
      await screen.findByText(/The accounts and everything in them stay exactly as they are/),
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


  it("SYN-R01 SYN-R57 shows a Member the refused read rather than the acts", async () => {
    theScreen(
      {
        "GET /connections": {
          status: 403,
          body: { error: { code: "forbidden", message: "Only an Owner can manage connections." } },
        },
      },
      { ...SAM, role: "MEMBER" },
    );
    atTheEditPage();

    // Section 2's one shape for a failed read: a page that could not read the connection has no acts to
    // offer, so it says the read failed rather than drawing a form that could not be sent.
    expect(await screen.findByText("Couldn't load connections.")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Save the name" })).toBeNull();
  });

  it("SYN-R57 says so when the connection is not there, with the way back to the table", async () => {
    theScreen({ "GET /connections": { body: { connections: [] } } });
    atTheEditPage();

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

  it("SYN-R57 the address that holds the acts is a route that draws this page", async () => {
    theScreen();
    // The route table the application mounts, at the address a row's Edit icon opens: the two are one
    // address or this fails.
    mount([{ path: "/settings", children: [connectionsRoutes] }], {
      at: "/settings/connections/c-1/edit",
    });

    expect(await screen.findByRole("heading", { name: "Edit Northfield Bank" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Save the name" })).toBeDefined();
  });

  it("SYN-R57 the address that held the choice of accounts leads to this page", async () => {
    theScreen();
    // `SYN-R57`: the choice of accounts is one panel of this page now, so the address that held it on its
    // own leads here rather than to a page of its own (the amendment's section 5) — which is what makes
    // `GST-R01`'s step 2 and a bookmark written before the change arrive at the choice of accounts.
    mount([{ path: "/settings", children: [connectionsRoutes] }], {
      at: "/settings/connections/c-1/map-accounts",
    });

    expect(await screen.findByRole("heading", { name: "Edit Northfield Bank" })).toBeDefined();
    expect(await screen.findByText("Reported accounts")).toBeDefined();
  });

  /* The seven cases that moved here from `ReportedAccountsScreen.test.tsx`: the choice of accounts is
     one panel of Edit now (the amendment's section 6), and the assertions are unchanged because the
     behaviour is. Two of them read a field through its own form, because the rename panel's field is
     labelled *Name* too — a query, not a claim. */

  it("SYN-R14 SYN-R15 SYN-R16 states every row's outcome in words, and the counts above them", async () => {
    theScreen();
    atTheEditPage();

    expect(await screen.findByText("Reported accounts")).toBeDefined();
    expect(screen.getByText("Last checked 29 Nov 2026, 06:14.")).toBeDefined();

    const mapped = screen.getByText("Everyday Checking", { selector: "span" }).closest("tr");
    expect(within(mapped as HTMLElement).getByText(/synced · shared · Sam Rivera/)).toBeDefined();

    // `SYN-R16`: an ignored account created nothing, and can still be added.
    const ignored = screen.getByText("Holiday Savings").closest("tr") as HTMLElement;
    expect(within(ignored).getByText("Ignored — you can add it later")).toBeDefined();
    expect(within(ignored).getByRole("button", { name: "Add" })).toBeDefined();

    // The counts above the table are the rows' own (`SYN-R14`), and the totals are the API's.
    expect(screen.getByText("Also at Coastal Credit Union")).toBeDefined();
    expect(screen.getAllByText("5").length).toBeGreaterThan(0);
  });

  it("SYN-R19 SYN-R45 names a duplicate's holder, and marks an account the bank stopped reporting", async () => {
    theScreen();
    atTheEditPage();

    const duplicate = (await screen.findByText("Rewards Card")).closest("tr") as HTMLElement;
    expect(within(duplicate).getByText("Already synced from Coastal Credit Union")).toBeDefined();

    const gone = screen.getByText("Visa ••4412").closest("tr") as HTMLElement;
    expect(within(gone).getByText(/no longer at the bank/)).toBeDefined();
    // `SYN-R20`: the way out of a mapping is here, and it keeps the linked account's history.
    expect(within(gone).getByRole("button", { name: "Stop syncing" })).toBeDefined();
  });


  it("SYN-R15 maps one account, sending the four fields the act takes", async () => {
    const api = theScreen({
      "POST /connections/c-1/reported-accounts/r-3/map": {
        body: {
          reported_account: reported("r-3", "1291-9902", "Holiday Savings", "USD", "MAPPED"),
        },
      },
    });
    atTheEditPage();

    const ignored = (await screen.findByText("Holiday Savings")).closest("tr") as HTMLElement;
    fireEvent.click(within(ignored).getByRole("button", { name: "Add" }));

    // The form arrives filled in with the bank's own name for the account (`SYN-R15`), and its fields
    // are read through its own form: the rename panel has a field labelled *Name* too.
    const form = (await screen.findByRole("button", { name: "Add account" })).closest(
      "form",
    ) as HTMLElement;
    const name = within(form).getByLabelText("Name");
    expect((name as HTMLInputElement).value).toBe("Holiday Savings");
    fireEvent.change(name, { target: { value: "Rainy Day Savings" } });
    fireEvent.change(within(form).getByLabelText("Type"), { target: { value: "SAVINGS" } });
    fireEvent.change(within(form).getByLabelText("Visibility"), { target: { value: "PRIVATE" } });
    fireEvent.click(within(form).getByRole("button", { name: "Add account" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1/reported-accounts/r-3/map").length).toBe(1);
    });
    expect(callsTo(api.calls, "/connections/c-1/reported-accounts/r-3/map")[0]?.body).toEqual({
      name: "Rainy Day Savings",
      type: "SAVINGS",
      visibility: "PRIVATE",
    });
  });

  it("SYN-R18 SYN-R16 shows the API's own refusal when a mapping is not allowed", async () => {
    const api = theScreen({
      "POST /connections/c-1/reported-accounts/r-3/map": {
        status: 409,
        body: {
          error: {
            code: "reported_account_already_mapped",
            message: "this reported account is already mapped, to the account named above",
          },
        },
      },
    });
    atTheEditPage();

    const ignored = (await screen.findByText("Holiday Savings")).closest("tr") as HTMLElement;
    fireEvent.click(within(ignored).getByRole("button", { name: "Add" }));
    fireEvent.click(await screen.findByRole("button", { name: "Add account" }));

    expect(
      await screen.findByText("this reported account is already mapped, to the account named above"),
    ).toBeDefined();
    expect(callsTo(api.calls, "/connections/c-1/reported-accounts/r-3/map").length).toBe(1);
  });

  it("SYN-R17 SYN-R15 draws a refusal in the row of the account it refuses", async () => {
    const api = theScreen({
      "POST /connections/c-1/reported-accounts/r-2/map": {
        status: 422,
        body: {
          error: {
            code: "reported_account_currency_is_not_the_households",
            message: "this household keeps its money in USD, and this account is in EUR",
          },
        },
      },
    });
    atTheEditPage();

    const euro = (await screen.findByText("Euro Travel")).closest("tr") as HTMLElement;
    fireEvent.click(within(euro).getByRole("button", { name: "Add" }));
    fireEvent.click(await screen.findByRole("button", { name: "Add account" }));

    // The sentence is the API's, and it is drawn where the account is listed (`SYN-R17`).
    const sentence = await screen.findByText(
      "this household keeps its money in USD, and this account is in EUR",
    );
    expect(euro.contains(sentence)).toBe(true);
    expect(callsTo(api.calls, "/connections/c-1/reported-accounts/r-2/map").length).toBe(1);
  });

  it("SYN-R20 unmaps an account, which stops the syncing and keeps its history", async () => {
    const api = theScreen({
      "POST /connections/c-1/reported-accounts/r-1/unmap": {
        body: {
          reported_account: reported("r-1", "1291-8823", "Everyday Checking", "USD", "UNMAPPED"),
        },
      },
    });
    atTheEditPage();

    const mapped = (await screen.findByText("Everyday Checking")).closest("tr") as HTMLElement;
    fireEvent.click(within(mapped).getByRole("button", { name: "Stop syncing" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1/reported-accounts/r-1/unmap").length).toBe(1);
    });
    expect(callsTo(api.calls, "/connections/c-1/reported-accounts/r-1/unmap")[0]?.body).toBe(
      undefined,
    );
  });

  it("says so when the bank has reported nothing yet", async () => {
    theScreen({
      "GET /connections/c-1/reported-accounts": {
        body: {
          connection_id: "c-1",
          reported_by: "Northfield Bank",
          last_reported_at: null,
          counts: { reported: 0, mapped: 0, ignored: 0, not_tracked: 0, duplicates: 0 },
          accounts: [],
        },
      },
    });
    atTheEditPage();

    expect(await screen.findByText("Nothing yet")).toBeDefined();
  });

  it("SYN-R14 says so when what the bank reported could not be read", async () => {
    theScreen({
      "GET /connections/c-1/reported-accounts": {
        status: 403,
        body: { error: { code: "forbidden", message: "Only an Owner can manage connections." } },
      },
    });
    atTheEditPage();

    // The reported accounts are one panel's own read, and a failure there is named where the accounts
    // would be read (`SPD-R25`) rather than blanking the page whose other panels were read.
    expect(await screen.findByText("Couldn't load these accounts.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Save the name" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Disconnect" })).toBeDefined();
  });

  it("SYN-R57 PPL-R07 takes a new client ID and secret in place of the setup token", async () => {
    const api = theScreen({
      "GET /connections": {
        body: { connections: [{ ...NORTHFIELD, service: "PAYPAL" }] },
      },
      "POST /connections/c-1/paypal-credential": {
        body: { connection: { ...NORTHFIELD, service: "PAYPAL" } },
      },
    });
    atTheEditPage();

    // `SYN-R53`, `SYN-R58`: the head names the service it was made with and the way it reads.
    expect(await screen.findByRole("heading", { name: "Edit Northfield Bank" })).toBeDefined();
    expect(screen.getByText("PayPal")).toBeDefined();
    expect(screen.getByText("by sync")).toBeDefined();

    // `SYN-R57`, `PPL-R07`: this connection's credential is a client ID and a secret, so the panel is
    // that act — and the setup token of a SimpleFIN connection is not offered beside it.
    expect(screen.getByRole("heading", { name: "New client ID and secret" })).toBeDefined();
    expect(screen.queryByRole("heading", { name: "Setup token" })).toBeNull();
    expect(screen.queryByLabelText("New setup token")).toBeNull();
    expect(
      screen.getByText(
        "Paste a new client ID and secret when PayPal refuses the pair that Spendle has. The accounts and their history stay.",
      ),
    ).toBeDefined();

    fireEvent.change(screen.getByLabelText("Client ID"), { target: { value: A_CLIENT_ID } });
    fireEvent.change(screen.getByLabelText("Secret"), { target: { value: A_SECRET } });
    fireEvent.click(screen.getByRole("button", { name: "Replace the client ID and secret" }));

    // `PPL-R07`: one call carrying the two values and nothing else, to this connection's own address.
    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1/paypal-credential").length).toBe(1);
    });
    expect(callsTo(api.calls, "/connections/c-1/paypal-credential")[0]?.body).toEqual({
      client_id: A_CLIENT_ID,
      secret: A_SECRET,
    });
  });

  it("PPL-R07 IDN-S05 draws PayPal's refusal under the box it names", async () => {
    theScreen({
      "GET /connections": { body: { connections: [{ ...NORTHFIELD, service: "PAYPAL" }] } },
      "POST /connections/c-1/paypal-credential": {
        status: 422,
        body: {
          error: {
            code: "paypal_credential_refused",
            message:
              "PayPal did not accept this client ID and secret. Copy both again from the live app.",
            field: "secret",
          },
        },
      },
    });
    atTheEditPage();
    await screen.findByRole("heading", { name: "Edit Northfield Bank" });

    fireEvent.change(screen.getByLabelText("Client ID"), { target: { value: A_CLIENT_ID } });
    fireEvent.change(screen.getByLabelText("Secret"), { target: { value: A_SECRET } });
    fireEvent.click(screen.getByRole("button", { name: "Replace the client ID and secret" }));

    // The API's own sentence, under the field it names (`IDN-S05`), with the form still standing so the
    // paste can be corrected.
    expect(
      await screen.findByText(
        "PayPal did not accept this client ID and secret. Copy both again from the live app.",
      ),
    ).toBeDefined();
    expect(screen.getByLabelText("Client ID")).toBeDefined();
  });

  it("SYN-R57 PPL-R07 offers a connection by file neither credential, and says what Disconnect does", async () => {
    theScreen({
      "GET /connections": {
        body: { connections: [{ ...NORTHFIELD, service: "PAYPAL", way: "FILE" }] },
      },
    });
    atTheEditPage();

    expect(await screen.findByRole("heading", { name: "Edit Northfield Bank" })).toBeDefined();
    expect(screen.getByText("by file")).toBeDefined();

    // `PPL-R07`: a connection by file holds no credential and makes no call to PayPal, so its Edit page
    // offers neither the setup token nor the client ID and secret — and no line about a sign-in either,
    // because the approved Edit drawing goes from the accounts straight to Disconnect
    // (`docs/mocks/phase-24-venmo/edit-venmo.html`, which the user's decision of 2026-12-14 holds to for
    // both services).
    expect(screen.queryByRole("heading", { name: "Setup token" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "New client ID and secret" })).toBeNull();
    expect(screen.queryByLabelText("New setup token")).toBeNull();
    expect(screen.queryByLabelText("Client ID")).toBeNull();
    expect(screen.queryByText(/sign-in/i)).toBeNull();

    // And what Disconnect does is this connection's own, in the drawing's words.
    expect(
      screen.getByText(
        "Spendle stops the imports for this connection. The account and all its transactions stay.",
      ),
    ).toBeDefined();
  });

  it("VNM-S01 VNM-R01 offers a Venmo connection no credential and no sign-in line", async () => {
    theScreen({
      "GET /connections": {
        body: { connections: [{ ...NORTHFIELD, service: "VENMO", way: "FILE" }] },
      },
    });
    atTheEditPage();

    expect(await screen.findByRole("heading", { name: "Edit Northfield Bank" })).toBeDefined();
    expect(screen.getByText("by file")).toBeDefined();
    expect(screen.getByText("Venmo")).toBeDefined();
    // `VNM-R01`, `SYN-R57` as restated: a Venmo connection holds no credential, so no field asks for
    // one, and nothing says Spendle reaches Venmo.
    expect(screen.queryByRole("heading", { name: "Setup token" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "New client ID and secret" })).toBeNull();
    expect(screen.queryByText(/sign-in/i)).toBeNull();
    expect(screen.queryByText(/makes no call/i)).toBeNull();
    expect(
      screen.getByText(
        "Spendle stops the imports for this connection. The account and all its transactions stay.",
      ),
    ).toBeDefined();
  });

  it("VNM-S03 SYN-R20 VNM-R02 stops the one balance's imports rather than a sync", async () => {
    theScreen({
      "GET /connections": {
        body: { connections: [{ ...NORTHFIELD, service: "VENMO", way: "FILE" }] },
      },
    });
    atTheEditPage();

    const mapped = (
      await screen.findByText("Everyday Checking", { selector: "span" })
    ).closest("tr") as HTMLElement;
    // `SYN-R20` as restated, `SYN-R54`: a connection by file's account is not synced, so the way out of
    // its mapping is the word its own imports have.
    expect(within(mapped).getByRole("button", { name: "Stop the imports" })).toBeDefined();
  });
  it("SYN-R15 VNM-R02 VNM-S03 draws the balance's Type as Wallet, and sends it", async () => {
    const api = theScreen({
      "GET /connections": {
        body: { connections: [{ ...NORTHFIELD, service: "VENMO", way: "FILE" }] },
      },
      "POST /connections/c-1/reported-accounts/r-3/map": {
        body: {
          reported_account: reported("r-3", "1291-9902", "Holiday Savings", "USD", "MAPPED"),
        },
      },
    });
    atTheEditPage();

    const ignored = (await screen.findByText("Holiday Savings")).closest("tr") as HTMLElement;
    fireEvent.click(within(ignored).getByRole("button", { name: "Add" }));

    const form = (await screen.findByRole("button", { name: "Add account" })).closest(
      "form",
    ) as HTMLElement;
    // `SYN-R15` as restated, `VNM-R02`: the type of this account is the service's own fact, so the
    // field states the word and offers no other (`docs/mocks/phase-25-wallet-mapping`, decision 1).
    // The form's only two choices left are the visibility and the owning member.
    expect(within(form).getByText("Type")).toBeDefined();
    expect(within(form).getByText("Wallet")).toBeDefined();
    expect(within(form).getAllByRole("combobox").map((one) => one.id)).toEqual([
      "mapping-visibility",
      "mapping-owner",
    ]);
    // The reason stands under the field, as any hint does, in Venmo's own word (`VNM-R14`): the
    // drawing's decision 2.
    expect(
      within(form).getByText(
        "This is the balance you keep at Venmo, and a balance at a payment service is always a wallet in Spendle. It is what a transfer to your bank is linked against, so there is nothing to choose here.",
      ),
    ).toBeDefined();

    fireEvent.click(within(form).getByRole("button", { name: "Add account" }));
    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1/reported-accounts/r-3/map").length).toBe(1);
    });
    // `VNM-R02`: the mapping the page sends carries the wallet the act creates, so the API has nothing
    // to refuse (`VNM-S17`'s refusal is the API's own answer to any other client).
    expect(callsTo(api.calls, "/connections/c-1/reported-accounts/r-3/map")[0]?.body).toEqual({
      name: "Holiday Savings",
      type: "WALLET",
      visibility: "SHARED",
    });
  });

  it("SYN-R15 PPL-R04 PPL-S26 draws a PayPal balance's Type as Wallet, and sends it", async () => {
    const api = theScreen({
      "GET /connections": {
        body: { connections: [{ ...NORTHFIELD, service: "PAYPAL", way: "FILE" }] },
      },
      "POST /connections/c-1/reported-accounts/r-3/map": {
        body: {
          reported_account: reported("r-3", "1291-9902", "Holiday Savings", "USD", "MAPPED"),
        },
      },
    });
    atTheEditPage();

    const ignored = (await screen.findByText("Holiday Savings")).closest("tr") as HTMLElement;
    fireEvent.click(within(ignored).getByRole("button", { name: "Add" }));

    const form = (await screen.findByRole("button", { name: "Add account" })).closest(
      "form",
    ) as HTMLElement;
    // `PPL-R04`, and the same rule for the second service that keeps a balance: the word, no other
    // type, and PayPal's own word in the reason (`PPL-R19`).
    expect(within(form).getByText("Wallet")).toBeDefined();
    expect(within(form).getAllByRole("combobox").map((one) => one.id)).toEqual([
      "mapping-visibility",
      "mapping-owner",
    ]);
    expect(
      within(form).getByText(
        "This is the balance you keep at PayPal, and a balance at a payment service is always a wallet in Spendle. It is what a transfer to your bank is linked against, so there is nothing to choose here.",
      ),
    ).toBeDefined();

    fireEvent.click(within(form).getByRole("button", { name: "Add account" }));
    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/c-1/reported-accounts/r-3/map").length).toBe(1);
    });
    expect(callsTo(api.calls, "/connections/c-1/reported-accounts/r-3/map")[0]?.body).toEqual({
      name: "Holiday Savings",
      type: "WALLET",
      visibility: "SHARED",
    });
  });
});

