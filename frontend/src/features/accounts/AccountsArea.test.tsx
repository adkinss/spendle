/**
 * The Accounts destination's own area: its two items, the figure the second one carries, the states
 * that figure can be in, the addresses the area answers at, and the two it retires.
 *
 * What a capture cannot prove is what these tests do: that the item the member is on is marked by the
 * address rather than by a choice kept in the browser (`NAV-R05`), that the count is the whole
 * scope's and is never a nought before a read has answered (`NAV-R06`, `NAV-R11`), that the retired
 * addresses answer with the not-found state rather than redirecting (`NAV-R16`), and that every link
 * inside the application points at the address that exists (`NAV-R17`).
 *
 * `docs/mocks/phase-13-accounts-destination/accounts.html` and its `accounts-review-states.html` are
 * the reference for the area's two items and for the count's three states.
 */
import { screen, waitFor, within } from "@testing-library/react";

import { shellRoutes } from "../../app/routes";
import { callsTo, stubApi } from "../../test/apiFake";
import { mount } from "../../test/mount";
import { accountsRoutes, moneyRoutes } from "./routes";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
};
const VIEWER = {
  household: {
    id: "h-1",
    name: "The Smiths",
    currency: "USD",
    time_zone: "UTC",
    created_at: "2026-11-29T12:00:00+00:00",
  },
  member: SAM,
  time_zone: "UTC",
};

const CHECKING = {
  id: "a-1",
  name: "Everyday Checking",
  reported_name: null,
  type: "CHECKING",
  institution_name: null,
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

const NET_WORTH = {
  net_worth: { minor_units: 421560, currency: "USD", account_count: 1, without_a_balance: 0 },
};

const ROW = {
  id: "t-1",
  account_id: "a-1",
  posted_date: "2026-11-29",
  amount_minor: -13248,
  description: "Whole Foods Market",
  payee: null,
  note: null,
  category_id: null,
  origin: "MANUAL",
  source_id: null,
  fingerprint: null,
  excluded_from_reports: false,
  created_at: "2026-11-29T09:04:00+00:00",
  deleted_at: null,
  transfer_link_id: null,
  import_file_name: null,
  imported_by_member_id: null,
};

/** One page of the pairs `ACC-R57` answers with: only the total matters to an item's figure. */
function aPageOf(total: number, rows: unknown[] = []): { body: Record<string, unknown> } {
  return {
    body: {
      suggestions: rows,
      page: { number: 1, per_page: 20, rows: rows.length, pages: total === 0 ? 0 : 1 },
      total_count: total,
    },
  };
}

/** One page of the purchases `ACC-R77` answers with, in the same shape (`NAV-R06` counts both). */
function aPageOfPurchases(total: number): { body: Record<string, unknown> } {
  return aPageOf(total);
}

/** The two areas' reads, with a test's own overrides on top. */
function theArea(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    // The list's own two reads share a path, so they are told apart by the word the second one asks
    // with: the active list holds the account, and the archived one holds none.
    "GET /accounts": (call) =>
      call.query.get("status") === "ARCHIVED"
        ? { body: { accounts: [] } }
        : { body: { accounts: [CHECKING] } },
    "GET /net-worth": { body: NET_WORTH },
    // The pairs, for the figure the To review item carries (`ACC-R57`), and the purchases, which that
    // figure counts with them (`ACC-R76`, `NAV-R06`).
    "GET /transfers/suggestions": aPageOf(0),
    "GET /paid-through/suggestions": aPageOfPurchases(0),
    "GET /transactions": {
      body: {
        transactions: [ROW],
        page: { number: 1, per_page: 20, rows: 1, pages: 1 },
        total_count: 1,
        month: null,
      },
    },
    "GET /categories": { body: { categories: [] } },
    "GET /review-queue": {
      body: {
        transactions: [],
        count: 0,
        page: { number: 1, per_page: 20, rows: 0, pages: 0 },
        total_count: 0,
      },
    },
    ...routes,
  });
}

/** The two areas mounted at once, which is how the shell reaches them. */
function atTheArea(entry: string): ReturnType<typeof mount> {
  return mount([accountsRoutes, moneyRoutes], { at: entry });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the Accounts area", () => {
  it("NAV-S03 draws Accounts and To review in that order, marking the page being read", async () => {
    theArea();
    atTheArea("/accounts");

    const items = await screen.findByRole("navigation", { name: "Accounts" });
    const shown = within(items).getAllByRole("link");
    expect(shown).toHaveLength(2);
    expect(shown[0]?.textContent).toBe("Accounts");
    expect(shown[1]?.textContent).toMatch(/^To review/);
    // The item the member is on is marked by a shape as well as a colour (`NAV-R05`, `SPD-R34`).
    expect(
      within(items).getByRole("link", { name: "Accounts" }).getAttribute("aria-current"),
    ).toBe("page");
    expect(
      within(items).getByRole("link", { name: /To review/ }).getAttribute("aria-current"),
    ).toBeNull();
    // And the list the item leads to is drawn, so the area is not an empty frame.
    expect(await screen.findByText("Everyday Checking")).toBeDefined();
  });

  it("NAV-S03 marks the item by the address, so a reload lands where the member was", async () => {
    // Mounting at the address *is* the reload: nothing about the marking is kept in the browser.
    theArea({ "GET /transfers/suggestions": aPageOf(214) });
    atTheArea("/accounts/review");

    const items = await screen.findByRole("navigation", { name: "Accounts" });
    await waitFor(() => {
      expect(
        within(items).getByRole("link", { name: /To review/ }).getAttribute("aria-current"),
      ).toBe("page");
    });
    expect(
      within(items).getByRole("link", { name: "Accounts" }).getAttribute("aria-current"),
    ).toBeNull();
  });

  it("NAV-S04 carries the figure the read answered with, in text", async () => {
    const api = theArea({ "GET /transfers/suggestions": aPageOf(214) });
    atTheArea("/accounts");

    const items = await screen.findByRole("navigation", { name: "Accounts" });
    const review = within(items).getByRole("link", { name: /To review/ });
    // `NAV-R06`: the figure is the whole scope's, drawn as text rather than as a colour or a dot.
    await waitFor(() => {
      expect(within(review).getByText("214")).toBeDefined();
    });
    // It is the read's own figure, asked for at the list's default size and over no page of its own.
    expect(callsTo(api.calls, "/transfers/suggestions")[0]?.query.get("per_page")).toBe("20");
    expect(callsTo(api.calls, "/transfers/suggestions")[0]?.query.get("page")).toBeNull();
  });

  it("NAV-S04 reaches zero when no pair is left to answer", async () => {
    theArea({ "GET /transfers/suggestions": aPageOf(0) });
    atTheArea("/accounts");

    const items = await screen.findByRole("navigation", { name: "Accounts" });
    const review = within(items).getByRole("link", { name: /To review/ });
    await waitFor(() => {
      expect(within(review).getByText("0")).toBeDefined();
    });
  });

  it("NAV-S09 says the count is on its way rather than drawing a nought", async () => {
    theArea({ "GET /transfers/suggestions": { afterMs: 30_000, then: aPageOf(214) } });
    atTheArea("/accounts");

    const items = await screen.findByRole("navigation", { name: "Accounts" });
    const review = within(items).getByRole("link", { name: /To review/ });
    // `NAV-R11`: the count is a figure only once a read has answered with one, so an unread item says
    // what is happening instead of showing a nought it was never told.
    await waitFor(() => {
      expect(within(review).getByText("Loading…")).toBeDefined();
    });
    expect(within(review).queryByText("0")).toBeNull();
    // And the list beside it is drawn, because the count's read is not the list's.
    expect(await screen.findByText("Everyday Checking")).toBeDefined();
  });

  it("NAV-S09 names a failed read beside the item, and the list is unaffected", async () => {
    theArea({
      "GET /transfers/suggestions": {
        status: 500,
        body: {
          error: {
            code: "internal_error",
            message: "The accounts this household holds were not answered.",
          },
        },
      },
    });
    atTheArea("/accounts");

    const items = await screen.findByRole("navigation", { name: "Accounts" });
    await waitFor(() => {
      expect(within(items).getByText("Unavailable")).toBeDefined();
    });
    // The failure is named where the figure would be read (`SPD-R25`)…
    expect(
      within(items).getByText("The accounts this household holds were not answered."),
    ).toBeDefined();
    // …and the list beside it is drawn: one read failing is not the page failing.
    expect(await screen.findByText("Everyday Checking")).toBeDefined();
  });

  it("NAV-S11 answers the retired list address with the not-found state and no redirect", async () => {
    theArea();
    mount(shellRoutes, { at: "/transactions/accounts" });

    // `NAV-R16`: a retired address answers with the not-found state rather than silently answering
    // another page, which is why no accounts list is drawn here and no redirect happened.
    expect(await screen.findByRole("heading", { level: 1, name: "Page not found" })).toBeDefined();
    expect(screen.queryByText("Everyday Checking")).toBeNull();
  });

  it("NAV-S11 answers a retired account's own address the same way", async () => {
    const api = theArea();
    mount(shellRoutes, { at: "/transactions/accounts/a-1" });

    expect(await screen.findByRole("heading", { level: 1, name: "Page not found" })).toBeDefined();
    // The account's own read was never made, so no account page was answered under the old address.
    expect(callsTo(api.calls, "/accounts/a-1")).toHaveLength(0);
  });

  it("NAV-S12 points the account list's own link at the address that exists", async () => {
    theArea();
    atTheArea("/accounts");

    const row = (await screen.findByText("Everyday Checking")).closest("tr") as HTMLElement;
    expect(within(row).getByRole("link", { name: "Open" }).getAttribute("href")).toBe(
      "/accounts/a-1",
    );
    // And nothing on the page still points at the address that was retired (`NAV-R17`).
    for (const link of screen.getAllByRole("link")) {
      expect(link.getAttribute("href") ?? "").not.toContain("/transactions/accounts");
    }
  });

  it("NAV-S13 answers the transaction list where it has always been", async () => {
    const api = theArea();
    atTheArea("/transactions");

    expect(await screen.findByText("Whole Foods Market")).toBeDefined();
    expect(callsTo(api.calls, "/transactions").length).toBe(1);
    expect(screen.queryByText("Page not found")).toBeNull();
  });

  it("NAV-S13 answers the categories queue at the address it keeps", async () => {
    const api = theArea();
    atTheArea("/transactions/review");

    // `CAT-R38`: the queue is still the categories area's read, at the address it had before this
    // change — no address and no answer moved with the Accounts destination.
    await waitFor(() => {
      expect(callsTo(api.calls, "/review-queue").length).toBeGreaterThan(0);
    });
    expect(await screen.findByRole("heading", { level: 1 })).toBeDefined();
  });
});
