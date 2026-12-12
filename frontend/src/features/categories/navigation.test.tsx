/**
 * The places these screens are reached from: Settings, the money area's sub-navigation, and — since
 * `NAV` — the Accounts destination, which took the Accounts item out of the money area and put it in
 * the header (`specs/011-accounts-destination.md`).
 *
 * The first two are decisions of `docs/mocks/phase-04-categories/README.md` that change a screen
 * already approved, which is why they are drawn and why they are tested. Decision 1 puts the set in
 * Settings as a new item with the rules hanging under it (`CAT-R11`), and decision 2 adds the queue to
 * the money area — **a change to a page phase 2 approved** — because the queue is about transactions
 * (`CAT-R24`). Decision 3 puts the count on that item as a figure rather than a badge dot, because
 * `SPD-R34` forbids carrying anything by colour alone.
 *
 * The third is this change's: the money area's three items became two (`NAV-R04`, `NAV-R18`), and the
 * queue's own words moved with them — outside the money area it is named **Transactions to review**,
 * because "To review" alone does not say which queue it means (`NAV-R13`).
 */
import { screen, waitFor, within } from "@testing-library/react";

import { NAV } from "../../app/routes";
import { accountsRoutes, moneyRoutes } from "../accounts/routes";
import { settingsRoutes } from "../identity/routes";
import { stubApi } from "../../test/apiFake";
import { mount } from "../../test/mount";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
};

const THE_VIEWER = {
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

function theApp(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: THE_VIEWER },
    "GET /review-queue": {
      body: {
        transactions: [
          {
            id: "t-1",
            posted_date: "2026-11-30",
            description: "HOMEDEPOT #4471",
            account_id: "a-1",
            account_name: "Visa \u00b7\u00b74412",
            amount_minor: -8612,
            origin: "SYNC",
          },
        ],
        count: 12,
        page: { number: 1, per_page: 20, rows: 1, pages: 1 },
        total_count: 12,
      },
    },
    "GET /categories": {
      body: {
        categories: [
          {
            id: "c-groceries",
            name: "Groceries",
            kind: "EXPENSE",
            color: "chart-3",
            created_at: "2026-10-01T12:00:00+00:00",
          },
        ],
      },
    },
    // The tags area's own read (`TAG-R06`): the third item under Categories is drawn from it.
    "GET /tags": {
      body: {
        tags: [
          {
            id: "tg-horse",
            name: "Horse",
            color: "chart-3",
            category_id: null,
            category_name: null,
            created_at: "2026-11-20T12:00:00+00:00",
            transactions: 3,
          },
          {
            id: "tg-takeout",
            name: "Takeout",
            color: "chart-6",
            category_id: "c-groceries",
            category_name: "Groceries",
            created_at: "2026-11-21T12:00:00+00:00",
            transactions: 41,
          },
        ],
      },
    },
    "GET /category-rules": {
      body: {
        rules: [
          {
            id: "r-1",
            category_id: "c-groceries",
            priority: 10,
            state: "ACTIVE",
            created_at: "2026-11-29T12:00:00+00:00",
            description_test: "CONTAINS",
            description_value: "WHOLE FOODS",
            payee_test: null,
            payee_value: null,
            amount_min_minor: null,
            amount_max_minor: null,
            account_id: null,
          },
        ],
      },
    },
    "GET /categories/totals": {
      body: {
        month: "2026-11",
        time_zone: "UTC",
        currency: "USD",
        counted: 214,
        income_minor: 503240,
        spending_minor: -495657,
        categories: [
          { category_id: "c-groceries", name: "Groceries", kind: "EXPENSE", amount_minor: -128431 },
        ],
        uncategorized: { amount_minor: -31844, income_minor: 0, counted: 5 },
        accounts_without_rows: [],
      },
    },
    // The Accounts area's own reads: the figure its To review item carries (`NAV-R06`) and the list
    // its first item holds.
    "GET /transfers/suggestions": {
      body: {
        suggestions: [],
        page: { number: 1, per_page: 20, rows: 0, pages: 0 },
        total_count: 214,
      },
    },
    "GET /net-worth": {
      body: {
        net_worth: { minor_units: 421560, currency: "USD", account_count: 1, without_a_balance: 0 },
      },
    },
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("where the categories screens are reached from", () => {
  it("decision 1 draws Categories in Settings, with the list and the rules under it", async () => {
    theApp();
    mount([settingsRoutes], { at: "/settings/categories" });

    const settings = await screen.findByRole("navigation", { name: "Settings sections" });
    expect(within(settings).getByRole("link", { name: "Categories" })).toBeDefined();
    expect(within(settings).getByRole("link", { name: "Members" })).toBeDefined();

    // The second level the mock draws: the list, and the rules with how many there are.
    const categories = await screen.findByRole("navigation", { name: "Categories" });
    expect(within(categories).getByRole("link", { name: "Categories" })).toBeDefined();
    expect(within(categories).getByRole("link", { name: /Rules/ })).toBeDefined();
    await waitFor(() => {
      expect(within(categories).getByText("1")).toBeDefined();
    });
  });

  it("draws To review in the money area, with the count as a figure", async () => {
    theApp();
    mount([moneyRoutes], { at: "/transactions/review" });

    // `NAV-R18`: the money area keeps the list and the categories queue. The Accounts item left it for
    // the header (`NAV-R01`, `NAV-R04`), so the queue is the second of two rather than the third of
    // three.
    const money = await screen.findByRole("navigation", { name: "Money" });
    const shown = within(money).getAllByRole("link");
    expect(shown).toHaveLength(2);
    expect(shown[0]?.textContent).toBe("Transactions");
    expect(shown[1]?.textContent).toMatch(/^To review/);
    const review = within(money).getByRole("link", { name: /To review/ });
    expect(review.getAttribute("aria-current")).toBe("page");
    // `CAT-R26`, `SPD-R34`: the count is the figure the API answers with, and it is drawn as text.
    await waitFor(() => {
      expect(within(review).getByText("12")).toBeDefined();
    });
    expect(await screen.findByText("HOMEDEPOT #4471")).toBeDefined();
  });

  it("NAV-R04 gives the Accounts destination an area of its own, with two items", async () => {
    theApp();
    mount([accountsRoutes, moneyRoutes], { at: "/accounts" });

    const items = await screen.findByRole("navigation", { name: "Accounts" });
    const shown = within(items).getAllByRole("link");
    expect(shown).toHaveLength(2);
    expect(shown[0]?.textContent).toBe("Accounts");
    expect(shown[1]?.textContent).toMatch(/^To review/);
    // `NAV-R01`: and the destination itself is one of the header's, in its second place.
    expect(NAV.map((one) => one.label)).toEqual([
      "Dashboard",
      "Accounts",
      "Transactions",
      "Bills",
      "Forecast",
      "Insights",
    ]);
  });

  it("NAV-S10 names the queue Transactions to review outside the money area", async () => {
    theApp();
    mount([settingsRoutes], { at: "/settings/categories" });

    // `NAV-R13`: on its own, "To review" does not say which of the two queues it means.
    const link = await screen.findByRole("link", { name: "Transactions to review" });
    expect(link.getAttribute("href")).toBe("/transactions/review");
    expect(screen.queryByRole("link", { name: "To review" })).toBeNull();
  });

  it("TAG-R06 TAG-R07 draws Tags under Categories, with how many there are, and the screen behind it", async () => {
    theApp();
    mount([settingsRoutes], { at: "/settings/categories/tags" });

    // Decision 1 of the phase 4 sheet gave the level two items; `TAG-R07`'s screen is one of them, and
    // it hangs here rather than under a section of its own, which is what the approved
    // `settings-tags.html` draws. The order the request of 2026-12-12 asks for, and the order drawn
    // today, is Settings → Categories → Categories | Tags | Rules.
    const categories = await screen.findByRole("navigation", { name: "Categories" });
    const tags = within(categories).getByRole("link", { name: /Tags/ });
    expect(tags.getAttribute("aria-current")).toBe("page");
    // `SPD-R34`: the count is a figure rather than a badge dot.
    await waitFor(() => {
      expect(within(tags).getByText("2")).toBeDefined();
    });

    // And the route is real: the screen behind the item is drawn rather than a placeholder.
    expect(await screen.findByRole("heading", { name: "Tags" })).toBeDefined();
    expect(screen.getByText("Horse")).toBeDefined();
  });

  it("TAG-R06 draws the three sub-tabs in the order Categories, Tags, Rules", async () => {
    theApp();
    mount([settingsRoutes], { at: "/settings/categories" });

    // Decision 5 of `docs/mocks/phase-17-filters-and-tables/README.md`, the request of 2026-12-12: the
    // tags stand beside the categories and before the rules, because a rule gives a transaction a
    // category rather than a tag. The order is read off the addresses, which is the order a member
    // reads across.
    const categories = await screen.findByRole("navigation", { name: "Categories" });
    expect(within(categories).getAllByRole("link").map((one) => one.getAttribute("href"))).toEqual([
      "/settings/categories",
      "/settings/categories/tags",
      "/settings/categories/rules",
    ]);
  });
});

