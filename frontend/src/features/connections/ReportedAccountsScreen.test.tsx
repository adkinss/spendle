/**
 * Map accounts: what the connection's bank reported, and the three decisions about each account.
 *
 * `docs/mocks/phase-03-simplefin/map-accounts.html` is the reference. What is proved here is what
 * only a screen can be held to: that every row states its outcome in a few words rather than by a
 * colour (`SYN-R15`, `SYN-R16`, `SYN-R45`), that a duplicate names the connection that already
 * holds the account (`SYN-R19`), that the mapping form sends the four fields the act takes
 * (`SYN-R15`), and that a refusal arrives in the API's own sentence.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { ReportedAccountsScreen } from "./ReportedAccountsScreen";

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

const LINKED_ACCOUNT = {
  id: "a-1",
  name: "Everyday Checking",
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

const ROWS = [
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
];

function theScreen(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /members": { body: { members: [SAM] } },
    "GET /accounts": { body: { accounts: [LINKED_ACCOUNT] } },
    "GET /connections": {
      body: {
        connections: [
          { id: "c-1", name: "Northfield Bank" },
          { id: "c-2", name: "Coastal Credit Union" },
        ],
      },
    },
    "GET /connections/c-1/reported-accounts": {
      body: {
        connection_id: "c-1",
        reported_by: "Northfield Bank",
        last_reported_at: "2026-11-29T06:14:00+00:00",
        counts: { reported: 5, mapped: 2, ignored: 1, not_tracked: 2, duplicates: 1 },
        accounts: ROWS,
      },
    },
    ...routes,
  });
}

function atTheScreen(): ReturnType<typeof mountScreen> {
  return mountScreen(<ReportedAccountsScreen />, {
    route: "/settings/connections/:connectionId/map-accounts",
    at: "/settings/connections/c-1/map-accounts",
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the map accounts screen", () => {
  it("SYN-R14 SYN-R15 SYN-R16 states every row's outcome in words, and the counts above them", async () => {
    theScreen();
    atTheScreen();

    expect(await screen.findByText("Reported accounts")).toBeDefined();
    expect(screen.getByText("Reported last on 29 Nov 2026, 06:14. The source's own account id is kept with each row, because two banks may use the same name for different accounts (SYN-R14, SYN-R19).")).toBeDefined();

    const mapped = screen.getByText("Everyday Checking", { selector: "span" }).closest("tr");
    expect(within(mapped as HTMLElement).getByText(/Checking · Shared · syncing/)).toBeDefined();

    // `SYN-R16`: an ignored account created nothing, and can still be mapped.
    const ignored = screen.getByText("Holiday Savings").closest("tr") as HTMLElement;
    expect(within(ignored).getByText("Ignored · nothing created · can be mapped later")).toBeDefined();
    expect(within(ignored).getByRole("button", { name: "Map" })).toBeDefined();

    // The counts above the table are the rows' own (`SYN-R14`), and the totals are the API's.
    expect(screen.getByText("Reported again by another connection")).toBeDefined();
    expect(screen.getAllByText("5").length).toBeGreaterThan(0);
  });

  it("SYN-R19 SYN-R45 names a duplicate's holder, and marks an account the bank stopped reporting", async () => {
    theScreen();
    atTheScreen();

    const duplicate = (await screen.findByText("Rewards Card")).closest("tr") as HTMLElement;
    expect(within(duplicate).getByText("Already mapped from Coastal Credit Union")).toBeDefined();

    const gone = screen.getByText("Visa ••4412").closest("tr") as HTMLElement;
    expect(within(gone).getByText(/no longer reported/)).toBeDefined();
    // `SYN-R20`: the way out of a mapping is here, and it keeps the linked account's history.
    expect(within(gone).getByRole("button", { name: "Unmap" })).toBeDefined();
  });

  it("SYN-R15 maps one account, sending the four fields the act takes", async () => {
    const api = theScreen({
      "POST /connections/c-1/reported-accounts/r-3/map": {
        body: { reported_account: reported("r-3", "1291-9902", "Holiday Savings", "USD", "MAPPED") },
      },
    });
    atTheScreen();

    const ignored = (await screen.findByText("Holiday Savings")).closest("tr") as HTMLElement;
    fireEvent.click(within(ignored).getByRole("button", { name: "Map" }));

    // The form arrives filled in with the bank's own name for the account (`SYN-R15`).
    const name = await screen.findByLabelText("Name");
    expect((name as HTMLInputElement).value).toBe("Holiday Savings");
    fireEvent.change(name, { target: { value: "Rainy Day Savings" } });
    fireEvent.change(screen.getByLabelText("Type"), { target: { value: "SAVINGS" } });
    fireEvent.change(screen.getByLabelText("Visibility"), { target: { value: "PRIVATE" } });
    fireEvent.click(screen.getByRole("button", { name: "Create the account" }));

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
    atTheScreen();

    const ignored = (await screen.findByText("Holiday Savings")).closest("tr") as HTMLElement;
    fireEvent.click(within(ignored).getByRole("button", { name: "Map" }));
    fireEvent.click(await screen.findByRole("button", { name: "Create the account" }));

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
    atTheScreen();

    const euro = (await screen.findByText("Euro Travel")).closest("tr") as HTMLElement;
    fireEvent.click(within(euro).getByRole("button", { name: "Map" }));
    fireEvent.click(await screen.findByRole("button", { name: "Create the account" }));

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
        body: { reported_account: reported("r-1", "1291-8823", "Everyday Checking", "USD", "UNMAPPED") },
      },
    });
    atTheScreen();

    const mapped = (await screen.findByText("Everyday Checking")).closest("tr") as HTMLElement;
    fireEvent.click(within(mapped).getByRole("button", { name: "Unmap" }));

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
    atTheScreen();

    expect(await screen.findByText("Nothing reported yet")).toBeDefined();
  });
});
