/**
 * One account: its balance, its recent rows, who may see it, and the two acts that end it.
 *
 * Named after the requirements, as the other accounts tests are. Two decisions of the approved mock
 * shape this file: the grants panel is drawn while an account is private, and the archive refusal is
 * the API's own sentence rather than a copy of it here.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { AccountScreen } from "./AccountScreen";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
};
const ALEX = {
  id: "m-2",
  login_name: "alex",
  display_name: "Alex Chen",
  role: "MEMBER",
  status: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
};
const VIV = { ...SAM, id: "m-3", display_name: "Viv Okafor", role: "VIEWER" };

function viewer(member: typeof SAM) {
  return {
    household: {
      id: "h-1",
      name: "The Smiths",
      currency: "USD",
      time_zone: "UTC",
      created_at: "2026-11-29T12:00:00+00:00",
    },
    member,
    time_zone: "UTC",
  };
}

const REWARDS = {
  id: "a-1",
  name: "Rewards Card",
  type: "CREDIT_CARD",
  institution_name: "Northfield Bank",
  owner_member_id: "m-1",
  visibility: "SHARED",
  status: "ACTIVE",
  linked: true,
  opening_balance_minor: 0,
  created_at: "2026-11-29T12:00:00+00:00",
  balance: {
    minor_units: -124255,
    currency: "USD",
    taken_at: "2026-11-21T06:14:00+00:00",
    as_of: "2026-11-20",
    last_synced_at: "2026-11-21T06:14:00+00:00",
  },
};

const ROW = {
  id: "t-1",
  account_id: "a-1",
  posted_date: "2026-11-20",
  amount_minor: -4120,
  description: "Northfield Coffee Roasters",
  payee: null,
  note: null,
  category_id: "groceries",
  origin: "MANUAL",
  source_id: null,
  fingerprint: null,
  excluded_from_reports: false,
  created_at: "2026-11-20T09:04:00+00:00",
  deleted_at: null,
  transfer_link_id: null,
  import_file_name: null,
  imported_by_member_id: null,
};

function theScreen(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: viewer(member) },
    "GET /accounts/a-1": { body: { account: REWARDS } },
    "GET /accounts/a-1/transactions": { body: { transactions: [ROW] } },
    "GET /accounts/a-1/grants": { body: { grants: [] } },
    "GET /members": { body: { members: [SAM, ALEX] } },
    ...routes,
  });
}

function atTheAccount(): ReturnType<typeof mountScreen> {
  return mountScreen(<AccountScreen />, {
    route: "/transactions/accounts/:accountId",
    at: "/transactions/accounts/a-1",
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("one account", () => {
  it("ACC-R16 shows the balance with when it was taken and when it last synced", async () => {
    theScreen();
    atTheAccount();

    expect(await screen.findByText("-$1,242.55")).toBeDefined();
    expect(screen.getByText(/as of 20 Nov 2026/)).toBeDefined();
    expect(screen.getByText(/last synced 21 Nov 2026/)).toBeDefined();
    // The header says what the account is, in words (`ACC-R01`, `ACC-R02`).
    expect(
      screen.getByText(/Credit card · Northfield Bank · owned by You · Shared · linked/),
    ).toBeDefined();
    // And the rows behind the balance are the account's own (`ACC-R20`).
    expect(screen.getByText("Northfield Coffee Roasters")).toBeDefined();
  });

  it("ACC-R04 changes the visibility the owning member chose", async () => {
    const api = theScreen({
      "POST /accounts/a-1/visibility": {
        body: { account: { ...REWARDS, visibility: "PRIVATE" } },
      },
    });
    atTheAccount();
    await screen.findByText("-$1,242.55");

    fireEvent.change(await screen.findByLabelText("Visibility"), {
      target: { value: "PRIVATE" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save the visibility" }));

    await waitFor(() => {
      const [changed] = callsTo(api.calls, "/accounts/a-1/visibility");
      expect(changed?.body).toEqual({ visibility: "PRIVATE" });
    });
  });

  it("ACC-R10 names the members the account is open to and takes one off it", async () => {
    const api = theScreen({
      "GET /accounts/a-1": { body: { account: { ...REWARDS, visibility: "PRIVATE" } } },
      "GET /accounts/a-1/grants": { body: { grants: [{ account_id: "a-1", member_id: "m-2" }] } },
      "DELETE /accounts/a-1/grants/m-2": { status: 204 },
    });
    atTheAccount();

    const panel = (await screen.findByText("Who may see it")).closest("section");
    expect(await within(panel as HTMLElement).findByText("Alex Chen (alex)")).toBeDefined();
    fireEvent.click(within(panel as HTMLElement).getByRole("button", { name: "Remove" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/accounts/a-1/grants/m-2").length).toBe(1);
    });
  });

  it("ACC-R10 grants access to the member the form named", async () => {
    const api = theScreen({
      "GET /accounts/a-1": { body: { account: { ...REWARDS, visibility: "PRIVATE" } } },
      "POST /accounts/a-1/grants": {
        status: 201,
        body: { grant: { account_id: "a-1", member_id: "m-2" } },
      },
    });
    atTheAccount();

    await screen.findByText("Who may see it");
    fireEvent.change(await screen.findByLabelText("Grant access to a member"), {
      target: { value: "m-2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Grant access" }));

    await waitFor(() => {
      const [granted] = callsTo(api.calls, "/accounts/a-1/grants").filter(
        (call) => call.method === "POST",
      );
      expect(granted?.body).toEqual({ member_id: "m-2" });
    });
  });

  it("ACC-R08 shows the API's own sentence when a link stops the account going", async () => {
    theScreen({
      "POST /accounts/a-1/archive": {
        status: 409,
        body: {
          error: {
            code: "account_has_transfer_links",
            message: "This account holds 1 transfer link, so it cannot be archived or deleted.",
          },
        },
      },
    });
    atTheAccount();
    await screen.findByText("-$1,242.55");

    fireEvent.click(screen.getByRole("button", { name: "Archive this account" }));

    expect(
      await screen.findByText(
        "This account holds 1 transfer link, so it cannot be archived or deleted.",
      ),
    ).toBeDefined();
  });

  it("ACC-R13 offers a Viewer the account and none of its acts", async () => {
    theScreen({}, VIV);
    atTheAccount();

    expect(await screen.findByText("-$1,242.55")).toBeDefined();
    for (const control of ["Archive this account", "Delete this account", "Save the visibility"]) {
      expect(screen.queryByRole("button", { name: control })).toBeNull();
    }
  });
});
