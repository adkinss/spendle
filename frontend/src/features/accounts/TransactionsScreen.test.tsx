/**
 * The transaction list, over the stubbed API: what it shows, what a filter does, and the acts a row
 * offers.
 *
 * The scenarios of `002` section 4.6 are named by the backend's own tests, so these tests are named
 * after the *requirements* they exercise — the same convention the members screen uses. What this
 * file cannot prove is what the page looks like: `docs/mocks/phase-02-accounts/transactions.html` is
 * the reference, and its phone capture is the evidence for the layout rule.
 *
 * The row states are all here in one list because that is the mock's decision 4: a hand-entered row,
 * a row from a file whose date, amount and description are the file's, a row left out of reports and
 * a row linked as a transfer are one table with four shapes of row in it.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { TransactionsScreen } from "./TransactionsScreen";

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

const ROW = {
  id: "t-1",
  account_id: "a-1",
  posted_date: "2026-11-29",
  amount_minor: -13248,
  description: "Whole Foods Market",
  payee: null,
  note: null,
  category_id: "groceries",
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

const MONTH = {
  month: "2026-11",
  time_zone: "UTC",
  currency: "USD",
  counted: 8,
  income_minor: 62000,
  spending_minor: -46267,
  net_minor: 15733,
};

/** The list as the API answers it, with a test's own overrides on top. */
function theList(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /accounts": { body: { accounts: [CHECKING] } },
    "GET /transactions": {
      body: {
        transactions: [ROW],
        page: { number: 1, per_page: 20, rows: 1, pages: 1 },
        total_count: 1,
        month: MONTH,
      },
    },
    "GET /transfers/suggestions": { body: { suggestions: [] } },
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the transaction list", () => {
  it("ACC-R35 draws the page it was given and walks to the next one", async () => {
    const api = theList({
      "GET /transactions": {
        body: {
          transactions: [ROW],
          page: { number: 1, per_page: 20, rows: 20, pages: 2 },
          total_count: 21,
          month: MONTH,
        },
      },
    });
    mountScreen(<TransactionsScreen />);

    expect(await screen.findByText("Whole Foods Market")).toBeDefined();
    expect(screen.getByText(/Page 1 of 2/)).toBeDefined();
    // The count is over every page, which is `ACC-R36`'s second half.
    expect(screen.getByText(/20 rows of 21/)).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => {
      const asked = callsTo(api.calls, "/transactions").at(-1);
      expect(asked?.query.get("page")).toBe("2");
    });
  });

  it("ACC-R36 sends every filter a member chose, and clears them all again", async () => {
    const api = theList();
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Whole Foods Market");

    fireEvent.change(screen.getByLabelText("Find in the description, payee or note"), {
      target: { value: "coffee" },
    });
    fireEvent.change(screen.getByLabelText("Account"), { target: { value: "a-1" } });
    fireEvent.change(screen.getByLabelText("Source"), { target: { value: "IMPORT" } });
    fireEvent.change(screen.getByLabelText("Category"), { target: { value: "none" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply filters" }));

    await waitFor(() => {
      const asked = callsTo(api.calls, "/transactions").at(-1);
      expect(asked?.query.get("text")).toBe("coffee");
      expect(asked?.query.get("account_id")).toBe("a-1");
      expect(asked?.query.get("origin")).toBe("IMPORT");
      // `ACC-R36`'s "No category" rows are asked for by the word the list's own parser reads
      // (`category_id=none`), which is slice 2.7's decision.
      expect(asked?.query.get("category_id")).toBe("none");
    });

    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    await waitFor(() => {
      const asked = callsTo(api.calls, "/transactions").at(-1);
      expect([...(asked?.query.keys() ?? [])]).toEqual([]);
    });
  });

  it("ACC-R38 shows the month's income, spending and net, and says what is not in them", async () => {
    theList();
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Whole Foods Market");

    expect(screen.getByText("+$620.00")).toBeDefined();
    expect(screen.getByText("-$462.67")).toBeDefined();
    expect(screen.getByText("+$157.33")).toBeDefined();
    expect(screen.getByText(/Not counted/)).toBeDefined();
    expect(screen.getByText(/both halves of a transfer|Two halves of a transfer/)).toBeDefined();
  });

  it("ACC-R23 draws a row left out of reports in the list, and says which it is", async () => {
    theList({
      "GET /transactions": {
        body: {
          transactions: [
            {
              ...ROW,
              id: "t-5",
              description: "CASH WITHDRAWAL 4471",
              amount_minor: -20000,
              category_id: null,
              excluded_from_reports: true,
            },
          ],
          page: { number: 1, per_page: 20, rows: 1, pages: 1 },
          total_count: 1,
          month: MONTH,
        },
      },
      "GET /transactions/t-5/splits": { body: { transaction_id: "t-5", parts: [] } },
    });
    mountScreen(<TransactionsScreen />);

    const drawn = (await screen.findByText("CASH WITHDRAWAL 4471")).closest("tr");
    // It is in the list, which `ACC-R23` requires, and it says so in words rather than by a colour.
    expect(within(drawn as HTMLElement).getByText("Out of reports")).toBeDefined();
    expect(within(drawn as HTMLElement).getByText("-$200.00")).toBeDefined();
  });

  it("ACC-R31 reads the parts of a row with no category of its own and counts them", async () => {
    const api = theList({
      "GET /transactions": {
        body: {
          transactions: [{ ...ROW, id: "t-3", category_id: null }],
          page: { number: 1, per_page: 20, rows: 1, pages: 1 },
          total_count: 1,
          month: MONTH,
        },
      },
      "GET /transactions/t-3/splits": {
        body: {
          transaction_id: "t-3",
          parts: [
            { id: "s-1", transaction_id: "t-3", category_id: "groceries", amount_minor: -2400 },
            { id: "s-2", transaction_id: "t-3", category_id: "household", amount_minor: -1720 },
          ],
        },
      },
    });
    mountScreen(<TransactionsScreen />);

    // A row's own facts do not say it is split (`ACC-R18`), so the parts are read for the rows on
    // this page that carry no category of their own — which is every split row (`ACC-R33`).
    expect(await screen.findByText("Split · 2")).toBeDefined();
    expect(callsTo(api.calls, "/transactions/t-3/splits").length).toBe(1);
  });

  it("ACC-R20 deletes the row whose control was pressed and offers the undo beside it", async () => {
    const api = theList({
      "DELETE /transactions/t-1": { status: 204 },
      "POST /transactions/t-1/restore": { body: { transaction: ROW } },
    });
    mountScreen(<TransactionsScreen />);

    const drawn = (await screen.findByText("Whole Foods Market")).closest("tr");
    fireEvent.click(within(drawn as HTMLElement).getByRole("button", { name: "Delete" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/transactions/t-1").length).toBe(1);
    });

    // The way back is on the screen rather than behind a second question (`ACC-R20`'s undo).
    const undo = await screen.findByRole("button", { name: "Undo the delete" });
    fireEvent.click(undo);
    await waitFor(() => {
      expect(callsTo(api.calls, "/transactions/t-1/restore").length).toBe(1);
    });
  });

  it("ACC-R29 unlinks a transfer from the row a member is reading", async () => {
    const api = theList({
      "GET /transactions": {
        body: {
          transactions: [{ ...ROW, id: "t-7", transfer_link_id: "l-1", description: "Payment" }],
          page: { number: 1, per_page: 20, rows: 1, pages: 1 },
          total_count: 1,
          month: MONTH,
        },
      },
      "DELETE /transfers/l-1": { status: 204 },
    });
    mountScreen(<TransactionsScreen />);

    const drawn = (await screen.findByText("Payment")).closest("tr");
    expect(within(drawn as HTMLElement).getByText("Transfer")).toBeDefined();
    fireEvent.click(within(drawn as HTMLElement).getByRole("button", { name: "Unlink" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/transfers/l-1").length).toBe(1);
    });
  });

  it("ACC-R30 offers a suggested pair, links it when accepted and dismisses it when not", async () => {
    const second = { ...CHECKING, id: "a-2", name: "Holiday Savings", type: "SAVINGS" };
    const out = { ...ROW, id: "t-8", amount_minor: -12999, description: "NORTHFIELD ONLINE PMT" };
    const back = {
      ...ROW,
      id: "t-9",
      account_id: "a-2",
      amount_minor: 12999,
      description: "Payment — Thank You",
      posted_date: "2026-11-26",
    };
    const api = theList({
      "GET /accounts": { body: { accounts: [CHECKING, second] } },
      "GET /transfers/suggestions": {
        body: { suggestions: [{ transaction_a: out, transaction_b: back }] },
      },
      "POST /transfers": { status: 201, body: { transfer: { id: "l-9" } } },
      "POST /transfers/suggestions/dismiss": { status: 201, body: { dismissal: { id: "d-9" } } },
    });
    mountScreen(<TransactionsScreen />);

    expect(await screen.findByText("A transfer we found")).toBeDefined();
    expect(screen.getByText("Everyday Checking · 29 Nov 2026")).toBeDefined();
    expect(screen.getByText("Holiday Savings · 26 Nov 2026")).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Link as a transfer" }));
    await waitFor(() => {
      const [linked] = callsTo(api.calls, "/transfers");
      expect(linked?.body).toEqual({ transaction_a_id: "t-8", transaction_b_id: "t-9" });
    });

    fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    await waitFor(() => {
      const [dismissed] = callsTo(api.calls, "/transfers/suggestions/dismiss");
      expect(dismissed?.body).toEqual({ transaction_a_id: "t-8", transaction_b_id: "t-9" });
    });
  });

  it("ACC-R54 exports exactly the filters the list is showing", async () => {
    theList();
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Whole Foods Market");

    fireEvent.change(screen.getByLabelText("Month"), { target: { value: "2026-11" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply filters" }));

    await waitFor(() => {
      const link = screen.getByRole("link", { name: "Export as CSV" });
      expect(link.getAttribute("href")).toContain("month=2026-11");
    });
    // The control carries the list's own filters and no page: a file holds every match (`ACC-R54`).
    const href = screen.getByRole("link", { name: "Export as CSV" }).getAttribute("href") ?? "";
    expect(href.startsWith("/api/transactions.csv")).toBe(true);
    expect(href).not.toContain("page=");
  });

  it("says so when the filters match nothing, and offers the way out of them", async () => {
    theList({
      "GET /transactions": {
        body: {
          transactions: [],
          page: { number: 1, per_page: 20, rows: 0, pages: 0 },
          total_count: 0,
          month: MONTH,
        },
      },
    });
    mountScreen(<TransactionsScreen />);

    expect(await screen.findByText("No transactions match these filters")).toBeDefined();
    expect(screen.getByRole("button", { name: "Clear the filters" })).toBeDefined();
  });

  it("SPD-R27 says which failure it was when the list could not be read", async () => {
    theList({
      "GET /transactions": {
        status: 500,
        body: { error: { code: "internal_error", message: "The list could not be read." } },
      },
    });
    mountScreen(<TransactionsScreen />);

    expect(await screen.findByText("The list could not be read.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
  });
});
