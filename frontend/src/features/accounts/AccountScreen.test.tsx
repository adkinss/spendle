/**
 * One account: its balance, its recent rows, who may see it, its name, and the two acts that end it.
 *
 * Named after the requirements, as the other accounts tests are. Two decisions of the approved mock
 * shape this file: the grants panel is drawn while an account is private, and the archive refusal is
 * the API's own sentence rather than a copy of it here.
 *
 * `ACC-R63` and `ACC-R64` (2026-12-09) add three tests: the rename control and the refusal a taken
 * name gets, the name a connection reported on a linked account's page, and the absence of that line
 * on a manual account's.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mount, mountScreen } from "../../test/mount";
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
  reported_name: null,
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

const DINING = "01a24cdf-73d2-7681-8774-2de9d7da3c1b";
const UTILITIES = "01a24cdf-73d2-7eb8-84d1-6a7c230d86fb";

/** The household's own categories and tags, as the panel's filter reads them (`CAT-R01`, `TAG-R06`). */
const CATEGORIES = [
  {
    id: UTILITIES,
    name: "Utilities",
    kind: "EXPENSE",
    color: "chart-6",
    created_at: "2026-11-29T12:00:00+00:00",
  },
  {
    id: DINING,
    name: "Dining",
    kind: "EXPENSE",
    color: "chart-4",
    created_at: "2026-11-29T12:00:00+00:00",
  },
];

const TAGS = [
  {
    id: "tg-horse",
    name: "Horse",
    color: "chart-3",
    category_id: null,
    category_name: null,
    created_at: "2026-11-29T12:00:00+00:00",
    transactions: 3,
  },
  {
    id: "tg-power",
    name: "Power",
    color: "chart-7",
    category_id: UTILITIES,
    category_name: "Utilities",
    created_at: "2026-11-29T12:00:00+00:00",
    transactions: 1,
  },
  {
    id: "tg-takeout",
    name: "Takeout",
    color: "chart-6",
    category_id: DINING,
    category_name: "Dining",
    created_at: "2026-11-29T12:00:00+00:00",
    transactions: 5,
  },
];

function theScreen(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: viewer(member) },
    "GET /accounts/a-1": { body: { account: REWARDS } },
    // The panel's own filter offers the household's categories and its tag set, and both are one
    // read each: the set is the one every member reads the same (`TAG-R06`).
    "GET /categories": { body: { categories: CATEGORIES } },
    "GET /tags": { body: { tags: TAGS } },
    // `ACC-R60`: the panel is the list's own read, scoped to this one account rather than the whole
    // household's rows. A read with no page and no size named gets twenty a page, which is why the
    // screen asks for neither on a fresh panel.
    "GET /transactions": {
      body: {
        transactions: [ROW],
        page: { number: 1, per_page: 20, rows: 1, pages: 1 },
        total_count: 1,
        month: null,
      },
    },
    "GET /accounts/a-1/grants": { body: { grants: [] } },
    "GET /members": { body: { members: [SAM, ALEX] } },
    ...routes,
  });
}

/** One account at its own address, under the Accounts destination (`NAV-R14`). */
function atTheAccount(): ReturnType<typeof mountScreen> {
  return mountScreen(<AccountScreen />, {
    route: "/accounts/:accountId",
    at: "/accounts/a-1",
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

  it("ACC-S62 puts the Amount heading over its figures on the account's recent transactions", async () => {
    theScreen();
    atTheAccount();

    const panel = (await screen.findByText("Recent transactions")).closest("section") as HTMLElement;
    await within(panel).findByText("Northfield Coffee Roasters");
    // The heading and the figure beneath it share one alignment, so the word sits over the number.
    expect(within(panel).getByRole("columnheader", { name: "Amount" }).className).toContain(
      "text-right",
    );
    expect(within(panel).getByText("-$41.20").closest("td")?.className).toContain("text-right");
    // Only the money column is right-justified; the others keep the heading row's left alignment.
    expect(within(panel).getByRole("columnheader", { name: "Description" }).className).not.toContain(
      "text-right",
    );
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
    // `ACC-R71`: the row's own press asks first, and the access goes on the confirmation's own press.
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Remove the access" }),
    );

    await waitFor(() => {
      expect(callsTo(api.calls, "/accounts/a-1/grants/m-2").length).toBe(1);
    });
  });

  it("ACC-S73 ACC-R71 asks before a member's access is removed, and names the member", async () => {
    // The grants answer with one grant fewer once the removal has gone through, so "the account holds
    // one grant fewer" is read off the table rather than off the call the screen made.
    let removed = false;
    const api = theScreen({
      "GET /accounts/a-1": { body: { account: { ...REWARDS, visibility: "PRIVATE" } } },
      "GET /accounts/a-1/grants": () => ({
        body: { grants: removed ? [] : [{ account_id: "a-1", member_id: "m-2" }] },
      }),
      "DELETE /accounts/a-1/grants/m-2": () => {
        removed = true;
        return { status: 204 };
      },
    });
    atTheAccount();

    const panel = (await screen.findByText("Who may see it")).closest("section");
    expect(await within(panel as HTMLElement).findByText("Alex Chen (alex)")).toBeDefined();
    fireEvent.click(within(panel as HTMLElement).getByRole("button", { name: "Remove" }));

    // The access is still granted, and the confirmation names the member.
    expect(callsTo(api.calls, "/accounts/a-1/grants/m-2").length).toBe(0);
    expect(within(panel as HTMLElement).getByText("Alex Chen (alex)")).toBeDefined();
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Remove Alex Chen's access?")).toBeDefined();
    expect(
      within(dialog).getByText(/Alex Chen can no longer read this account or its transactions/),
    ).toBeDefined();

    // A cancelled confirmation sends nothing and leaves the grant as it was.
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(callsTo(api.calls, "/accounts/a-1/grants/m-2").length).toBe(0);
    expect(within(panel as HTMLElement).getByText("Alex Chen (alex)")).toBeDefined();

    // The confirmation's own press is the act.
    fireEvent.click(within(panel as HTMLElement).getByRole("button", { name: "Remove" }));
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Remove the access" }),
    );

    await waitFor(() => {
      expect(callsTo(api.calls, "/accounts/a-1/grants/m-2").length).toBe(1);
    });
    await waitFor(() => {
      expect(within(panel as HTMLElement).queryByText("Alex Chen (alex)")).toBeNull();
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
    // `ACC-R59`: the press opens the confirmation, and the act is the confirmation's own press once
    // the act's own words are in the box.
    const dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Type Archive this account to confirm"), {
      target: { value: "Archive this account" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Archive this account" }));

    expect(
      await within(dialog).findByText(
        "This account holds 1 transfer link, so it cannot be archived or deleted.",
      ),
    ).toBeDefined();
  });

  it("ACC-R13 offers a Viewer the account and none of its acts", async () => {
    theScreen({}, VIV);
    atTheAccount();

    expect(await screen.findByText("-$1,242.55")).toBeDefined();
    for (const control of [
      "Archive this account",
      "Delete this account",
      "Save the visibility",
      "Save the name",
    ]) {
      expect(screen.queryByRole("button", { name: control })).toBeNull();
    }
  });

  it("ACC-S59 sends nothing until the act's own words are typed, and then archives", async () => {
    const api = theScreen({
      "POST /accounts/a-1/archive": { body: { account: { ...REWARDS, status: "ARCHIVED" } } },
    });
    atTheAccount();
    await screen.findByText("-$1,242.55");

    fireEvent.click(screen.getByRole("button", { name: "Archive this account" }));

    // The press opened a confirmation and sent nothing at all (`ACC-R59`).
    expect(callsTo(api.calls, "/accounts/a-1/archive").length).toBe(0);

    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Archive this account?")).toBeDefined();
    expect(within(dialog).getByText(/Rewards Card is kept/)).toBeDefined();

    const archive = within(dialog).getByRole("button", { name: "Archive this account" });
    expect((archive as HTMLButtonElement).disabled).toBe(true);

    // Anything but the act's own words leaves the button unavailable.
    const box = within(dialog).getByLabelText("Type Archive this account to confirm");
    fireEvent.change(box, { target: { value: "Archive this" } });
    expect((archive as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(box, { target: { value: "archive this account" } });
    expect((archive as HTMLButtonElement).disabled).toBe(true);

    // The words are compared with the spaces around them ignored, and otherwise exactly.
    fireEvent.change(box, { target: { value: "  Archive this account  " } });
    expect((archive as HTMLButtonElement).disabled).toBe(false);

    fireEvent.click(archive);
    await waitFor(() => {
      expect(callsTo(api.calls, "/accounts/a-1/archive").length).toBe(1);
    });
  });

  it("ACC-S59 leaves the account exactly as it was when a confirmation is cancelled", async () => {
    const api = theScreen();
    atTheAccount();
    await screen.findByText("-$1,242.55");

    fireEvent.click(screen.getByRole("button", { name: "Delete this account" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Delete this account?")).toBeDefined();

    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    // Nothing was deleted, and the account is still the one on screen.
    expect(
      callsTo(api.calls, "/accounts/a-1").filter((call) => call.method === "DELETE").length,
    ).toBe(0);
    expect(screen.getByRole("button", { name: "Delete this account" })).toBeDefined();
    expect(screen.getByText("-$1,242.55")).toBeDefined();
  });

  it("ACC-S60 reads one page of the account's own rows at the list's size and narrows them", async () => {
    const twenty = Array.from({ length: 20 }, (_, n) => ({ ...ROW, id: `t-${n + 1}` }));
    const api = theScreen({
      "GET /transactions": (call) => {
        const narrowed = call.query.get("text") === "coffee";
        const rows = narrowed ? [ROW] : twenty;
        return {
          body: {
            transactions: rows,
            page: { number: 1, per_page: 20, rows: rows.length, pages: narrowed ? 1 : 3 },
            total_count: narrowed ? 1 : 53,
            month: null,
          },
        };
      },
    });
    atTheAccount();

    const panel = (await screen.findByText("Recent transactions")).closest("section") as HTMLElement;
    // The read is the list's own, scoped to this account, and it names neither a page nor a size:
    // the API answers twenty a page when none is named (`ACC-R60`).
    const [first] = callsTo(api.calls, "/transactions");
    expect(first?.query.get("account_id")).toBe("a-1");
    expect(first?.query.get("page")).toBeNull();
    expect(first?.query.get("per_page")).toBeNull();
    expect(await within(panel).findByText("Page 1 of 3 · 20 rows of 53")).toBeDefined();

    // Read-only: no tick column, no act on a row and no bulk press — for a member as much as a Viewer.
    expect(within(panel).queryByRole("columnheader", { name: "Actions" })).toBeNull();
    expect(within(panel).queryAllByRole("checkbox").length).toBe(0);

    // `ACC-R62`: the Amount heading sits over its right-aligned figures.
    expect(within(panel).getByRole("columnheader", { name: "Amount" }).className).toContain(
      "text-right",
    );

    // The narrowings are the list's own, and the total that comes back is the narrowing's own.
    fireEvent.change(within(panel).getByLabelText("Find in the description, payee or note"), {
      target: { value: "coffee" },
    });
    fireEvent.click(within(panel).getByRole("button", { name: "Apply filters" }));

    await waitFor(() => {
      const last = callsTo(api.calls, "/transactions").at(-1);
      expect(last?.query.get("text")).toBe("coffee");
      expect(last?.query.get("account_id")).toBe("a-1");
    });
    expect(await within(panel).findByText("Page 1 of 1 · 1 rows of 1")).toBeDefined();
  });

  it("ACC-R60 offers the panel's own Tag dropdown, and sends the tag with its other narrowings", async () => {
    const api = theScreen();
    atTheAccount();

    const panel = (await screen.findByText("Recent transactions")).closest("section") as HTMLElement;
    await within(panel).findByText("Northfield Coffee Roasters");

    // The options follow the chosen category (`TAG-R22`): with Dining chosen, "Power" — tied to
    // Utilities, whose rows alone may carry it (`TAG-R11`) — is not offered.
    fireEvent.change(within(panel).getByLabelText("Category"), { target: { value: DINING } });
    await waitFor(() => {
      expect(within(panel).queryByRole("option", { name: "Power (Teal)" })).toBeNull();
    });
    fireEvent.change(within(panel).getByLabelText("Tag"), { target: { value: "tg-takeout" } });
    fireEvent.click(within(panel).getByRole("button", { name: "Apply filters" }));

    await waitFor(() => {
      const asked = callsTo(api.calls, "/transactions").at(-1);
      // The tag is the panel's own narrowing like the rest, and the account it is scoped to is
      // unchanged (`ACC-R60`).
      expect(asked?.query.get("account_id")).toBe("a-1");
      expect(asked?.query.get("category_id")).toBe(DINING);
      expect(asked?.query.get("tag_id")).toBe("tg-takeout");
    });
  });

  it("ACC-R60 draws the panel's filter in the three rows the request names", async () => {
    theScreen();
    atTheAccount();

    const panel = (await screen.findByText("Recent transactions")).closest("section") as HTMLElement;
    await within(panel).findByText("Northfield Coffee Roasters");

    // The panel's bar is the list's own three-column grid with the same controls and no month
    // (`ACC-R60`): the description search, Category and Tag; Source, From and To; the amount range
    // and the two presses (`docs/mocks/phase-17-filters-and-tables/account-filters.html`).
    const bar = within(panel)
      .getByLabelText("Find in the description, payee or note")
      .closest("form") as HTMLElement;
    expect(bar.className).toContain("md:grid-cols-3");
    expect([...bar.querySelectorAll("label")].map((one) => one.textContent)).toEqual([
      "Find in the description, payee or note",
      "Category",
      "Tag",
      "Source",
      "From",
      "To",
      "Amount from",
      "Amount to",
    ]);
  });

  it("NAV-S12 lands on the accounts list when an account is archived", async () => {
    const api = theScreen({
      "POST /accounts/a-1/archive": { body: { account: { ...REWARDS, status: "ARCHIVED" } } },
    });
    // The act ends on the accounts list, which is at `/accounts` now (`NAV-R17`): the retired address
    // is not somewhere this screen sends anybody.
    mount(
      [
        { path: "/accounts/:accountId", element: <AccountScreen /> },
        { path: "/accounts", element: <span>The accounts list</span> },
      ],
      { at: "/accounts/a-1" },
    );
    await screen.findByText("-$1,242.55");

    fireEvent.click(screen.getByRole("button", { name: "Archive this account" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Type Archive this account to confirm"), {
      target: { value: "Archive this account" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Archive this account" }));

    expect(await screen.findByText("The accounts list")).toBeDefined();
    expect(callsTo(api.calls, "/accounts/a-1/archive").length).toBe(1);
  });

  it("ACC-S66 shows the name the bank calls a linked account, beside the member's own", async () => {
    theScreen({
      "GET /accounts/a-1": {
        body: { account: { ...REWARDS, reported_name: "NORTHFIELD CHECKING 3365" } },
      },
    });
    atTheAccount();

    expect(await screen.findByText("Your bank calls it: NORTHFIELD CHECKING 3365")).toBeDefined();
    // `ACC-R63` with `ACC-R64`: the member's own name is the page's title, and the bank's is a fact
    // beside it — no field of its own and nothing to press.
    expect(screen.getByRole("heading", { name: "Rewards Card" })).toBeDefined();
  });

  it("SYN-S65 names the connection that feeds a moved account, the one before it, the date and the count", async () => {
    theScreen({
      "GET /accounts/a-1/feed": {
        body: {
          feed: {
            connection_id: "p-1",
            connection_name: "First Platypus Bank",
            service: "PLAID",
            switch_over_date: "2026-11-30",
            switched_from: {
              connection_id: "s-1",
              connection_name: "Northfield Bank",
              service: "SIMPLEFIN",
            },
            skipped_before_the_switch: 31,
          },
        },
      },
    });
    atTheAccount();

    const region = await screen.findByRole("region", { name: "Where this account reads from" });
    expect(within(region).getByText("First Platypus Bank (Plaid)")).toBeDefined();
    expect(within(region).getByText(/Northfield Bank \(SimpleFIN\) read it before\./)).toBeDefined();
    expect(
      within(region).getByText(
        /Spendle stores no transaction dated on or before 30 Nov 2026 from Plaid, because the account held those when it moved\./,
      ),
    ).toBeDefined();
    expect(within(region).getByText("31 transactions skipped by this connection")).toBeDefined();
    // `SYN-R62`: the drawing's *since 12 Nov* is not drawn, because no date of the mapping is stored.
    expect(within(region).queryByText(/since/)).toBeNull();
  });

  it("SYN-R63 names an account's feed with no move behind it, and says no more than it knows", async () => {
    theScreen({
      "GET /accounts/a-1/feed": {
        body: {
          feed: {
            connection_id: "s-1",
            connection_name: "Northfield Bank",
            service: "SIMPLEFIN",
            switch_over_date: null,
            switched_from: null,
            skipped_before_the_switch: 0,
          },
        },
      },
    });
    atTheAccount();

    const region = await screen.findByRole("region", { name: "Where this account reads from" });
    expect(within(region).getByText("Northfield Bank (SimpleFIN)")).toBeDefined();
    expect(within(region).queryByText(/read it before/)).toBeNull();
    expect(within(region).queryByText(/Spendle stores no transaction dated/)).toBeNull();
    expect(within(region).queryByText(/skipped by this connection/)).toBeNull();
  });

  it("SYN-R63 draws no feed line for an account nothing feeds, or when the read fails", async () => {
    theScreen({ "GET /accounts/a-1/feed": { body: { feed: null } } });
    const { unmount } = atTheAccount();
    await screen.findByText("-$1,242.55");
    expect(screen.queryByRole("region", { name: "Where this account reads from" })).toBeNull();
    unmount();

    theScreen({ "GET /accounts/a-1/feed": { status: 500, body: { error: { code: "x", message: "x" } } } });
    atTheAccount();
    await screen.findByText("-$1,242.55");
    expect(screen.queryByRole("region", { name: "Where this account reads from" })).toBeNull();
  });

  it("SYN-R63 does not ask for the feed of a manual account", async () => {
    const api = theScreen({ "GET /accounts/a-1": { body: { account: { ...REWARDS, linked: false } } } });
    atTheAccount();

    await screen.findByText("-$1,242.55");
    expect(callsTo(api.calls, "/accounts/a-1/feed").length).toBe(0);
  });

  it("ACC-S66 draws no reported name for a manual account", async () => {
    theScreen({ "GET /accounts/a-1": { body: { account: { ...REWARDS, linked: false } } } });
    atTheAccount();

    await screen.findByText("-$1,242.55");
    expect(screen.queryByText(/Your bank calls it/)).toBeNull();
  });

  it("ACC-S63 renames an account from its own page, and draws the refusal a taken name gets", async () => {
    const api = theScreen({
      "POST /accounts/a-1/rename": {
        status: 409,
        body: {
          error: {
            code: "duplicate_account_name",
            message: "You already have an account named 'Savings'.",
          },
        },
      },
    });
    atTheAccount();
    await screen.findByText("-$1,242.55");

    // The act is one field and one Save, and it is the account's own name until the member types.
    const field = (await screen.findByLabelText("Name")) as HTMLInputElement;
    expect(field.value).toBe("Rewards Card");
    fireEvent.change(field, { target: { value: "Savings" } });
    fireEvent.click(screen.getByRole("button", { name: "Save the name" }));

    await waitFor(() => {
      const [renamed] = callsTo(api.calls, "/accounts/a-1/rename");
      expect(renamed?.body).toEqual({ name: "Savings" });
    });
    // The API's own sentence is what the member reads, and the words they typed are still there.
    expect(await screen.findByText("You already have an account named 'Savings'.")).toBeDefined();
    expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe("Savings");
  });
});
