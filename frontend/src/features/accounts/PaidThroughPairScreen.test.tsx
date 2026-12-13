/**
 * The pair page: one purchase paid through a wallet, read on its own.
 *
 * `ACC-R79` is the read, `ACC-R78` is the press on a row that lands here, and `ACC-R71` is the unlink
 * the page offers. The page's own shape — the two ends named by their role, the sub lines, the four
 * states — is drawn by `docs/mocks/phase-22-paid-through/pair.html`, which is the reference for it.
 *
 * The address is exercised through the area's real routes in the first test, so "a row's *Open pair*
 * lands on the pair's own page" is proved of the route and not only of the screen (`ACC-R78`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mount } from "../../test/mount";
import { PaidThroughPairScreen } from "./PaidThroughPairScreen";
import { moneyRoutes } from "./routes";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
};

function viewer(role: string) {
  return {
    household: {
      id: "h-1",
      name: "The Smiths",
      currency: "USD",
      time_zone: "UTC",
      created_at: "2026-11-29T12:00:00+00:00",
    },
    member: { ...SAM, role },
    time_zone: "UTC",
  };
}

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

/** The wallet the purchase is in (`ACC-R02`), so the page can name both ends' accounts. */
const PAYPAL = { ...CHECKING, id: "a-2", name: "PayPal", type: "WALLET" };

const DINING = "01a24cdf-73d2-7681-8774-2de9d7da3c1b";

const CATEGORIES = [
  {
    id: DINING,
    name: "Dining",
    kind: "EXPENSE",
    color: "chart-4",
    created_at: "2026-11-29T12:00:00+00:00",
  },
];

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

/** The purchase and the funding, as the pair's read answers them (`ACC-R79`, `ACC-S84`). */
const PURCHASE = {
  ...ROW,
  id: "t-8",
  account_id: "a-2",
  posted_date: "2026-12-08",
  description: "Northfield Coffee Roasters",
  category_id: DINING,
  origin: "IMPORT",
  amount_minor: -2500,
  paid_through: { link_id: "pt-1", is_funding: false },
};

const FUNDING = {
  ...ROW,
  id: "t-9",
  account_id: "a-1",
  posted_date: "2026-12-07",
  description: "PAYPAL *INST XFER",
  category_id: null,
  origin: "SYNC",
  amount_minor: -2500,
  paid_through: { link_id: "pt-1", is_funding: true },
};

const PAIR = {
  body: {
    paid_through: {
      id: "pt-1",
      purchase_transaction_id: "t-8",
      funding_transaction_id: "t-9",
      created_at: "2026-12-08T09:04:00+00:00",
    },
    purchase: PURCHASE,
    funding: FUNDING,
  },
};

/** The page's own reads, with a test's overrides on top. */
function thePair(
  routes: Parameters<typeof stubApi>[0] = {},
  role = "OWNER",
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: viewer(role) },
    "GET /accounts": { body: { accounts: [CHECKING, PAYPAL] } },
    "GET /categories": { body: { categories: CATEGORIES } },
    // The money area's own item carries a figure, so the layout reads the queue beside the page.
    "GET /review-queue": {
      body: {
        transactions: [],
        count: 0,
        page: { number: 1, per_page: 20, rows: 0, pages: 0 },
        total_count: 0,
      },
    },
    "GET /paid-through/pt-1": PAIR,
    ...routes,
  });
}

/** The page at its own address, through the transaction list's own routes (`ACC-R78`). */
function atThePair(): ReturnType<typeof mount> {
  return mount([moneyRoutes], { at: "/transactions/pair/pt-1" });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the pair page", () => {
  it("ACC-S84 ACC-R79 reads the link by its id and draws both ends with their own facts", async () => {
    const api = thePair();
    atThePair();

    // The read is the link's own, and it is made once for the page.
    await waitFor(() => {
      expect(callsTo(api.calls, "/paid-through/pt-1")).toHaveLength(1);
    });
    expect(
      await screen.findByRole("heading", { level: 1, name: "One purchase paid through a wallet" }),
    ).toBeDefined();
    // The instant the link was made, in the member's own zone (`SPD-R05`).
    expect(screen.getByText("Spendle linked these two rows on 8 Dec 2026, 09:04.")).toBeDefined();

    // The two ends are named by their role rather than by a direction (decision 1 of the mock sheet).
    const purchase = screen.getByRole("heading", { level: 3, name: "The purchase" })
      .parentElement as HTMLElement;
    const funding = screen.getByRole("heading", { level: 3, name: "The funding" })
      .parentElement as HTMLElement;

    // Each names the other in its sub line, and the funding says what it does to the figures.
    expect(within(purchase).getByText("Paid with Everyday Checking")).toBeDefined();
    expect(within(funding).getByText("Paid through PayPal · not counted as spending")).toBeDefined();

    // And each carries its own row's facts: date, description, account, category, source, amount.
    expect(within(purchase).getByText("8 Dec 2026")).toBeDefined();
    expect(within(purchase).getByText("Northfield Coffee Roasters")).toBeDefined();
    expect(within(purchase).getByText("PayPal")).toBeDefined();
    expect(within(purchase).getByText("Dining")).toBeDefined();
    expect(within(purchase).getByText("Imported")).toBeDefined();
    expect(within(purchase).getByText("-$25.00")).toBeDefined();

    expect(within(funding).getByText("7 Dec 2026")).toBeDefined();
    expect(within(funding).getByText("PAYPAL *INST XFER")).toBeDefined();
    expect(within(funding).getByText("Everyday Checking")).toBeDefined();
    // `ACC-R33`: a row with no category of its own is a dash.
    expect(within(funding).getByText("—")).toBeDefined();
    expect(within(funding).getByText("Synced")).toBeDefined();
    expect(within(funding).getByText("-$25.00")).toBeDefined();

    // The page is a read and one press, and the press is the unlink (`ACC-R75`).
    expect(screen.getByRole("button", { name: "Unlink the purchase" })).toBeDefined();
    // It is not a second way to a row's acts: no editor of either row is offered here.
    expect(screen.queryByRole("link", { name: "Edit" })).toBeNull();
  });

  it("ACC-R79 says which failure it was when the pair could not be read, and offers the way on", async () => {
    thePair({
      "GET /paid-through/pt-1": {
        status: 404,
        body: {
          error: {
            code: "paid_through_link_not_found",
            message: "There is no such paid-through link.",
          },
        },
      },
    });
    atThePair();

    // The answer's own refusal, named where the pair would have been read (`SPD-R27`).
    expect(await screen.findByText("There is no such paid-through link.")).toBeDefined();
    // Nothing of the pair is drawn, because nothing of it was answered.
    expect(screen.queryByText("Northfield Coffee Roasters")).toBeNull();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
    expect(
      screen.getByRole("link", { name: "Back to the transactions" }).getAttribute("href"),
    ).toBe("/transactions");
  });

  it("ACC-R13 ACC-R79 reads the pair for a Viewer, and offers no press", async () => {
    thePair({}, "VIEWER");
    atThePair();

    // A Viewer reads money data, so the pair and both rows are drawn (`ACC-R13`).
    expect(await screen.findByText("Northfield Coffee Roasters")).toBeDefined();
    expect(screen.getByText("PAYPAL *INST XFER")).toBeDefined();
    // And every control that would change either row is absent.
    expect(screen.queryByRole("button", { name: "Unlink the purchase" })).toBeNull();
  });

  it("ACC-R79 draws the shape of the answer while the pair is on its way", async () => {
    thePair({ "GET /paid-through/pt-1": { afterMs: 30_000, then: PAIR } });
    atThePair();

    expect(await screen.findByText("Loading the pair")).toBeDefined();
    expect(screen.queryByText("There is no such paid-through link.")).toBeNull();
    expect(screen.queryByText("Northfield Coffee Roasters")).toBeNull();
  });

  it("ACC-S79 ACC-R71 ACC-R75 asks before the unlink, sends nothing, and returns to the list", async () => {
    const api = thePair({ "DELETE /paid-through/pt-1": { status: 204 } });
    // The list the page returns to after the unlink, so the return is read rather than assumed
    // (decision 4 of `docs/amendments/002-accounts-transactions-the-pair-view.md`).
    mount(
      [
        { path: "/transactions/pair/:linkId", element: <PaidThroughPairScreen /> },
        { path: "/transactions", element: <span>The transactions</span> },
      ],
      { at: "/transactions/pair/pt-1" },
    );

    fireEvent.click(await screen.findByRole("button", { name: "Unlink the purchase" }));

    // The press sent nothing: it opened the confirmation, which names the act (`ACC-R71`).
    const deletes = (): number =>
      callsTo(api.calls, "/paid-through/pt-1").filter((call) => call.method === "DELETE").length;
    expect(deletes()).toBe(0);
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Unlink the purchase?")).toBeDefined();
    expect(within(dialog).getByText(/The two transactions are no longer one purchase/)).toBeDefined();

    // Cancelling sends nothing and leaves the pair where it was (`ACC-S79`).
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(deletes()).toBe(0);
    expect(screen.getByText("Northfield Coffee Roasters")).toBeDefined();

    // And the confirmation's own press is the unlink, after which the page has no pair to show.
    fireEvent.click(screen.getByRole("button", { name: "Unlink the purchase" }));
    fireEvent.click(
      within(await screen.findByRole("dialog")).getByRole("button", {
        name: "Unlink the purchase",
      }),
    );

    await waitFor(() => {
      expect(deletes()).toBe(1);
    });
    expect(await screen.findByText("The transactions")).toBeDefined();
  });
});


