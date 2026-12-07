/**
 * The two places these screens are reached from: Settings, and the money area's sub-navigation.
 *
 * Both are decisions of `docs/mocks/phase-04-categories/README.md` that change a screen already
 * approved, which is why they are drawn and why they are tested. Decision 1 puts the set in Settings
 * as a new item with the rules hanging under it (`CAT-R11`), and decision 2 adds a third item to the
 * money area — **a change to a page phase 2 approved** — because the queue is about transactions
 * (`CAT-R24`). Decision 3 puts the count on that item as a figure rather than a badge dot, because
 * `SPD-R34` forbids carrying anything by colour alone.
 */
import { screen, waitFor, within } from "@testing-library/react";

import { moneyRoutes } from "../accounts/routes";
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
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("where the categories screens are reached from", () => {
  it("decision 1 draws Categories in Settings, with the set and the rules under it", async () => {
    theApp();
    mount([settingsRoutes], { at: "/settings/categories" });

    const settings = await screen.findByRole("navigation", { name: "Settings sections" });
    expect(within(settings).getByRole("link", { name: "Categories" })).toBeDefined();
    expect(within(settings).getByRole("link", { name: "Members" })).toBeDefined();

    // The second level the mock draws: the set, and the rules with how many there are.
    const categories = await screen.findByRole("navigation", { name: "Categories" });
    expect(within(categories).getByRole("link", { name: "The set" })).toBeDefined();
    expect(within(categories).getByRole("link", { name: /Rules/ })).toBeDefined();
    await waitFor(() => {
      expect(within(categories).getByText("1")).toBeDefined();
    });
  });

  it("decision 2 and 3 draw To review in the money area, with the count as a figure", async () => {
    theApp();
    mount([moneyRoutes], { at: "/transactions/review" });

    const money = await screen.findByRole("navigation", { name: "Money" });
    expect(within(money).getByRole("link", { name: "Transactions" })).toBeDefined();
    expect(within(money).getByRole("link", { name: "Accounts" })).toBeDefined();
    const review = within(money).getByRole("link", { name: /To review/ });
    expect(review.getAttribute("aria-current")).toBe("page");
    // `CAT-R26`, `SPD-R34`: the count is the figure the API answers with, and it is drawn as text.
    await waitFor(() => {
      expect(within(review).getByText("12")).toBeDefined();
    });
    expect(await screen.findByText("HOMEDEPOT #4471")).toBeDefined();
  });
});
