/**
 * The accounts screen: the net worth, the two lists, and the one form a member fills in.
 *
 * Named after the requirements it exercises, like the members screen, because `002`'s scenarios are
 * named by the backend's own tests. `docs/mocks/phase-02-accounts/accounts.html` is the reference for
 * what it looks like, and its two decisions about this screen are the net worth's own words —
 * `ACC-R17` asks for the count and `ACC-R11` forbids saying anything about a hidden account — and the
 * archived list's, which `ACC-R06` keeps out of the default one.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { AccountsScreen } from "./AccountsScreen";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
};
const VIV = { ...SAM, id: "m-3", login_name: "viv", display_name: "Viv Okafor", role: "VIEWER" };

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

const CHECKING = {
  id: "a-1",
  name: "Everyday Checking",
  reported_name: null,
  type: "CHECKING",
  institution_name: "Northfield Bank",
  owner_member_id: "m-1",
  visibility: "SHARED",
  status: "ACTIVE",
  linked: false,
  opening_balance_minor: 0,
  created_at: "2026-11-29T12:00:00+00:00",
  balance: {
    minor_units: 421560,
    currency: "USD",
    taken_at: "2026-11-29T09:04:00+00:00",
    as_of: null,
    last_synced_at: null,
  },
};

const REWARDS = {
  ...CHECKING,
  id: "a-3",
  name: "Rewards Card",
  type: "CREDIT_CARD",
  linked: true,
  balance: {
    minor_units: -124255,
    currency: "USD",
    taken_at: "2026-11-21T06:14:00+00:00",
    as_of: "2026-11-20",
    last_synced_at: "2026-11-21T06:14:00+00:00",
  },
};

const ARCHIVED = { ...CHECKING, id: "a-9", name: "Old Joint Checking", status: "ARCHIVED" };

const NET_WORTH = {
  net_worth: {
    minor_units: 1248019,
    currency: "USD",
    account_count: 4,
    without_a_balance: 0,
  },
};

function theScreens(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: viewer(member) },
    // The archived list is the same route asked for the other status (`ACC-R06`), so the answer
    // depends on the query the screen sent rather than on the path alone.
    "GET /accounts": (call) =>
      call.query.get("status") === "ARCHIVED"
        ? { body: { accounts: [ARCHIVED] } }
        : { body: { accounts: [CHECKING, REWARDS] } },
    "GET /net-worth": { body: NET_WORTH },
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the accounts screen", () => {
  it("ACC-R17 names how many accounts the net worth covers", async () => {
    theScreens();
    mountScreen(<AccountsScreen />);

    expect(await screen.findByText("Net worth · 4 accounts")).toBeDefined();
    expect(screen.getByText("+$12,480.19")).toBeDefined();
    // `ACC-R11`: nothing about a hidden account, not even that one exists — the sentence that names
    // the count says the count and stops.
    expect(
      screen.getByText("Net worth · 4 accounts").textContent,
    ).not.toMatch(/hidden/i);
  });

  it("ACC-R16 shows every balance with when it was taken, and a linked account's last sync", async () => {
    theScreens();
    mountScreen(<AccountsScreen />);

    const card = (await screen.findByText("Rewards Card")).closest("tr");
    expect(within(card as HTMLElement).getByText("-$1,242.55")).toBeDefined();
    expect(within(card as HTMLElement).getByText(/as of 20 Nov 2026/)).toBeDefined();
    expect(within(card as HTMLElement).getByText(/last synced 21 Nov 2026/)).toBeDefined();

    const checking = screen.getByText("Everyday Checking").closest("tr");
    expect(within(checking as HTMLElement).getByText(/as of 29 Nov 2026/)).toBeDefined();

    // `ACC-R62`: the Balance heading sits over its right-aligned figures.
    const activePanel = screen.getByText("Active accounts").closest("section") as HTMLElement;
    expect(
      within(activePanel).getByRole("columnheader", { name: "Balance" }).className,
    ).toContain("text-right");
  });

  it("ACC-S62 puts the Balance heading over its figures on the active accounts list", async () => {
    theScreens();
    mountScreen(<AccountsScreen />);

    await screen.findByText("Everyday Checking");
    const activePanel = screen.getByText("Active accounts").closest("section") as HTMLElement;
    // The heading and the figure beneath it share one alignment, so the word sits over the number.
    expect(
      within(activePanel).getByRole("columnheader", { name: "Balance" }).className,
    ).toContain("text-right");
    const checking = within(activePanel).getByText("Everyday Checking").closest("tr") as HTMLElement;
    expect(within(checking).getByText("+$4,215.60").closest("td")?.className).toContain(
      "text-right",
    );
    // Only the money column is right-justified; the others keep the heading row's left alignment.
    expect(
      within(activePanel).getByRole("columnheader", { name: "Account" }).className,
    ).not.toContain("text-right");
  });

  it("ACC-R02 draws a credit card's negative balance as money owed", async () => {
    theScreens();
    mountScreen(<AccountsScreen />);

    expect(await screen.findByText("Credit card · Northfield Bank · linked")).toBeDefined();
    // The minus is what says it is owed, and the figure is the card's own: the sentence that used to
    // spell that out in a note under the table is gone by the member's instruction, so the assertion
    // is on the drawn amount, which is what `ACC-R02` is about.
    const card = screen.getByText("Credit card · Northfield Bank · linked").closest("tr") as HTMLElement;
    expect(within(card).getByText("-$1,242.55")).toBeDefined();
  });

  it("ACC-R06 keeps an archived account in its own list and out of the default one", async () => {
    theScreens();
    mountScreen(<AccountsScreen />);

    expect(await screen.findByText("Archived — 1")).toBeDefined();
    expect(await screen.findByText("Everyday Checking")).toBeDefined();
    expect(screen.getAllByText("Old Joint Checking").length).toBe(1);
    // It is named once, and where it is named is the archived panel.
    const archivedPanel = screen.getByText("Archived — 1").closest("section");
    expect(within(archivedPanel as HTMLElement).getByText("Old Joint Checking")).toBeDefined();
    expect(within(archivedPanel as HTMLElement).queryByText("Everyday Checking")).toBeNull();
  });

  it("ACC-R03 adds the account the form was filled in with", async () => {
    const api = theScreens({
      "POST /accounts": { status: 201, body: { account: { ...CHECKING, id: "a-5" } } },
    });
    mountScreen(<AccountsScreen />);
    await screen.findByText("Everyday Checking");

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Joint Household" } });
    fireEvent.change(screen.getByLabelText("Type"), { target: { value: "SAVINGS" } });
    fireEvent.change(screen.getByLabelText("Institution (optional)"), {
      target: { value: "Northfield Bank" },
    });
    fireEvent.change(screen.getByLabelText("Opening balance"), { target: { value: "1200.00" } });
    fireEvent.change(screen.getByLabelText("Visibility"), { target: { value: "PRIVATE" } });
    fireEvent.click(screen.getByRole("button", { name: "Add account" }));

    await waitFor(() => {
      const [made] = callsTo(api.calls, "/accounts").filter((call) => call.method === "POST");
      expect(made?.body).toEqual({
        name: "Joint Household",
        type: "SAVINGS",
        opening_balance: "1200.00",
        visibility: "PRIVATE",
        institution_name: "Northfield Bank",
      });
    });
  });

  it("ACC-S75 ACC-R02 offers the seven types with Wallet before Other, and says what a wallet is", async () => {
    theScreens();
    mountScreen(<AccountsScreen />);
    await screen.findByText("Everyday Checking");

    // `ACC-R02`: the seventh type is on the form, and the order is the drawn one — Wallet sixth
    // (decision 7 of `docs/mocks/phase-22-paid-through/README.md`).
    const type = screen.getByLabelText("Type") as HTMLSelectElement;
    expect([...type.options].map((one) => one.text)).toEqual([
      "Checking",
      "Savings",
      "Credit card",
      "Cash",
      "Loan",
      "Wallet",
      "Other",
    ]);
    // The hint is the drawing's own sentence: a wallet is the one type whose meaning changes what
    // Spendle offers, so the form says what it is without the box being opened.
    expect(
      screen.getByText(/A wallet is an account at a payment service, such as PayPal or Venmo/),
    ).toBeDefined();
  });

  it("ACC-R03 shows the API's own refusal under the field the API named", async () => {
    theScreens({
      "POST /accounts": {
        status: 409,
        body: {
          error: {
            code: "duplicate_account_name",
            message: "This household already has an active account called Joint Household.",
            field: "name",
          },
        },
      },
    });
    mountScreen(<AccountsScreen />);
    await screen.findByText("Everyday Checking");

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Joint Household" } });
    fireEvent.click(screen.getByRole("button", { name: "Add account" }));

    expect(
      await screen.findByText(
        "This household already has an active account called Joint Household.",
      ),
    ).toBeDefined();
  });

  it("ACC-R13 IDN-S12 offers a Viewer no control that changes an account", async () => {
    theScreens({}, VIV);
    mountScreen(<AccountsScreen />);

    expect(await screen.findByText("Everyday Checking")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Add account" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Archive" })).toBeNull();
    // Reading is what a Viewer has, and it keeps it: the accounts and their balances are drawn.
    expect(screen.getByText("+$4,215.60")).toBeDefined();
  });

  it("ACC-S72 ACC-R71 ACC-R59 asks before the accounts list archives an account", async () => {
    // The list answers without the account once the archive has gone through, so "the account leaves
    // the list" is read off the table rather than off the call the screen made.
    let archived = false;
    const api = theScreens({
      "POST /accounts/a-1/archive": () => {
        archived = true;
        return { status: 204 };
      },
      "GET /accounts": (call) =>
        call.query.get("status") === "ARCHIVED"
          ? { body: { accounts: [ARCHIVED] } }
          : { body: { accounts: archived ? [REWARDS] : [CHECKING, REWARDS] } },
    });
    mountScreen(<AccountsScreen />);
    await screen.findByText("Everyday Checking");

    const row = screen.getByText("Everyday Checking").closest("tr") as HTMLElement;
    fireEvent.click(within(row).getByRole("button", { name: "Archive" }));

    // The row's own press sends nothing (`ACC-R71`), and the account is still in the list.
    expect(callsTo(api.calls, "/accounts/a-1/archive").length).toBe(0);
    expect(screen.getByText("Everyday Checking")).toBeDefined();
    // The account's own confirmation is drawn, with the act's own word to be typed (`ACC-R59`), and
    // the act's own control is unavailable until it is.
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Archive this account?")).toBeDefined();
    expect(
      within(dialog).getByText(/Everyday Checking is kept, with its whole history/),
    ).toBeDefined();
    const confirm = within(dialog).getByRole("button", { name: "Archive this account" });
    expect((confirm as HTMLButtonElement).disabled).toBe(true);

    fireEvent.change(within(dialog).getByLabelText("Type Archive this account to confirm"), {
      target: { value: "Archive this account" },
    });
    fireEvent.click(confirm);

    await waitFor(() => {
      expect(callsTo(api.calls, "/accounts/a-1/archive").length).toBe(1);
    });
    await waitFor(() => {
      expect(screen.queryByText("Everyday Checking")).toBeNull();
    });
  });

  it("ACC-S72 cancelling the archive leaves the account exactly as it was", async () => {
    const api = theScreens({ "POST /accounts/a-1/archive": { status: 204 } });
    mountScreen(<AccountsScreen />);
    await screen.findByText("Everyday Checking");

    const row = screen.getByText("Everyday Checking").closest("tr") as HTMLElement;
    fireEvent.click(within(row).getByRole("button", { name: "Archive" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Cancel" }));

    expect(screen.queryByRole("dialog")).toBeNull();
    expect(callsTo(api.calls, "/accounts/a-1/archive").length).toBe(0);
    expect(screen.getByText("Everyday Checking")).toBeDefined();
  });

  it("says so when the household has no account yet, and offers the two ways to start", async () => {
    theScreens({
      "GET /accounts": { body: { accounts: [] } },
      "GET /net-worth": { body: { net_worth: { ...NET_WORTH.net_worth, account_count: 0 } } },
    });
    mountScreen(<AccountsScreen />);

    expect(await screen.findByText("No accounts yet")).toBeDefined();
    expect(screen.getByRole("link", { name: "Import a file" })).toBeDefined();
  });
});
