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
 *
 * **The transfer suggestions have left this screen** (`NAV-R08`): the pairs are read and answered at
 * `/accounts/review`, under the Accounts destination, and their assertions live in
 * `AccountsReviewScreen.test.tsx`. What is tested here is the list itself and nothing else, because
 * that is what this screen draws now.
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

/**
 * The household's own categories, as `CAT-R01`'s read answers them — the two ids are the ones two
 * rows in the list were really stored under.
 *
 * This is the one list the money area offers and the one list it names a row from, so the assertions
 * that matter about it are two: a row's category is the *name* and not the id it holds, and the
 * filter's options are these categories rather than a set of the screen's own (`ACC-R36`).
 */
const DINING = "01a24cdf-73d2-7681-8774-2de9d7da3c1b";
const UTILITIES = "01a24cdf-73d2-7eb8-84d1-6a7c230d86fb";

/**
 * The wallet a purchase is in, and the two ends of a paid-through pair (`ACC-R02`, `ACC-R72`).
 *
 * The two rows carry the pair's own two facts — the link's id and which end each is — because that is
 * what a row's read answers with (`ACC-R78`); everything else of the other end comes from the pair's
 * read, which `PAIR` is.
 */
const PAYPAL = { ...CHECKING, id: "a-2", name: "PayPal", type: "WALLET" };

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

/** `GET /paid-through/pt-1`: the link, the instant it was made and its two ends (`ACC-R79`). */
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

/**
 * The household's own tags as `GET /tags` answers them (`TAG-R06`): by name, each with its scope.
 *
 * *Horse* is global, so every category's rows may carry it; *Power* is tied to Utilities and
 * *Takeout* to Dining, so a row of the other category may carry neither (`TAG-R11`). That is what
 * makes the filter's Tag dropdown a question a test can ask: with Dining chosen, one of the three is
 * out of scope.
 */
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
    // The one category list the screen names rows from and offers in the filter.
    "GET /categories": { body: { categories: CATEGORIES } },
    // `TAG-R06`: the tag set every member reads the same, which the filter's Tag dropdown offers.
    "GET /tags": { body: { tags: TAGS } },
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

/**
 * `ACC-R20`: delete a row from the list and answer the *Recently deleted* panel's own table.
 *
 * The panel holds what *this screen* has deleted since it was opened, so a test that reads it has to
 * delete something first: the row's own press opens `ACC-R61`'s confirmation, and the act is the
 * confirmation's own press.
 */
async function deleteTheRow(
  api: ReturnType<typeof stubApi>,
  description = "Whole Foods Market",
  id = "t-1",
): Promise<HTMLElement> {
  const drawn = (await screen.findByText(description)).closest("tr") as HTMLElement;
  fireEvent.click(within(drawn).getByRole("button", { name: "Delete" }));
  fireEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Delete" }));
  await waitFor(() => {
    expect(callsTo(api.calls, `/transactions/${id}`).length).toBe(1);
  });
  return (await screen.findByRole("button", { name: "Undo the delete" })).closest(
    "table",
  ) as HTMLElement;
}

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

  it("ACC-S62 puts the Amount heading over its figures on the transactions list", async () => {
    theList();
    mountScreen(<TransactionsScreen />);

    await screen.findByText("Whole Foods Market");
    const listTable = screen
      .getByText("Transactions, newest posted first")
      .closest("table") as HTMLElement;
    // The heading and the figure beneath it share one alignment, so the word sits over the number.
    expect(within(listTable).getByRole("columnheader", { name: "Amount" }).className).toContain(
      "text-right",
    );
    expect(within(listTable).getByText("-$132.48").closest("td")?.className).toContain(
      "text-right",
    );
    // Only the money column is right-justified; the others keep the heading row's left alignment.
    expect(
      within(listTable).getByRole("columnheader", { name: "Description" }).className,
    ).not.toContain("text-right");
  });

  it("ACC-R35 gives each table's Description column the spare width, so Actions sits at its edge", async () => {
    const api = theList({ "DELETE /transactions/t-1": { status: 204 } });
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Whole Foods Market");

    /**
     * What each of the list's two tables answers to. The Description column asks for all the width the
     * other columns leave, and every other column holds its words on one line, so the spare width comes
     * from the table rather than from a neighbour left below its own words — which is what the first
     * drawing of this change read as a date stacked down three lines.
     */
    const theColumnsOf = (table: HTMLElement): void => {
      expect(table.className).toContain("whitespace-nowrap");
      expect(
        within(table).getByRole("columnheader", { name: "Description" }).className,
      ).toContain("w-full");
      // The last column holds no space after its last press: its heading carries no right padding, so
      // the table's right edge is the last control's own.
      const headings = within(table).getAllByRole("columnheader");
      expect(headings.at(-1)?.className).toContain("pr-0");
      expect((headings.at(-1) as HTMLElement).textContent).toBe("Actions");
    };

    const listTable = screen
      .getByText("Transactions, newest posted first")
      .closest("table") as HTMLElement;
    theColumnsOf(listTable);
    // The row's own Description cell is the one that wraps instead, so a long description is what
    // makes a row taller rather than what makes its column wider.
    expect(
      (within(listTable).getByText("Whole Foods Market").closest("td") as HTMLElement).className,
    ).toContain("whitespace-normal");
    // The acts on a row are one line at the column's right edge, and their cell is that column's own.
    const acts = within(listTable).getByLabelText("Edit").parentElement as HTMLElement;
    expect(acts.className).toContain("flex-nowrap");
    expect((acts.closest("td") as HTMLElement).className).toContain("pr-0");

    // The second table on the tab is drawn the same way, which the review settled: delete the one row
    // and its own table appears beneath the list.
    const drawn = (await screen.findByText("Whole Foods Market")).closest("tr") as HTMLElement;
    fireEvent.click(within(drawn).getByRole("button", { name: "Delete" }));
    fireEvent.click(
      within(await screen.findByRole("dialog")).getByRole("button", { name: "Delete" }),
    );
    await waitFor(() => {
      expect(callsTo(api.calls, "/transactions/t-1").length).toBe(1);
    });

    const deletedTable = (
      await screen.findByRole("button", { name: "Undo the delete" })
    ).closest("table") as HTMLElement;
    theColumnsOf(deletedTable);
    expect(
      (within(deletedTable).getByText("Whole Foods Market").closest("td") as HTMLElement).className,
    ).toContain("whitespace-normal");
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

  it("ACC-R36 names a row's category from the household's own list, not the id it is stored under", async () => {
    theList({
      "GET /transactions": {
        body: {
          transactions: [
            {
              ...ROW,
              id: "t-9",
              description: "Payment to NOVEC",
              category_id: "01a24cdf-73d2-7eb8-84d1-6a7c230d86fb",
            },
          ],
          page: { number: 1, per_page: 20, rows: 1, pages: 1 },
          total_count: 1,
          month: MONTH,
        },
      },
    });
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Payment to NOVEC");

    // The category column says the name the household gave it. A uuid is what the column said when
    // the screen named a row from a set of its own that held none of the household's ids.
    const row = screen.getByText("Payment to NOVEC").closest("tr") as HTMLElement;
    expect(within(row).getByText("Utilities")).toBeDefined();
    expect(within(row).queryByText("01a24cdf-73d2-7eb8-84d1-6a7c230d86fb")).toBeNull();
  });

  it("ACC-R36 offers the household's own categories in the filter, and no set of the screen's", async () => {
    theList();
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Whole Foods Market");

    // Every category the household has is offered, and the placeholder set the filter used to carry
    // is gone with it: "Eating out" was never a category this household had.
    expect(await screen.findByRole("option", { name: "Utilities" })).toBeDefined();
    expect(screen.getByRole("option", { name: "Dining" })).toBeDefined();
    expect(screen.queryByRole("option", { name: "Eating out" })).toBeNull();
  });

  it("TAG-S25 offers the tags in scope for the chosen category, and no tag of another", async () => {
    theList();
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Whole Foods Market");

    // While no category is chosen every tag of the household is offered (`TAG-R22`), each drawn as
    // its name and its colour together because a `<select>` cannot draw a dot (`TAG-R04`).
    expect(await screen.findByRole("option", { name: "Horse (Pink)" })).toBeDefined();
    expect(screen.getByRole("option", { name: "Power (Teal)" })).toBeDefined();
    expect(screen.getByRole("option", { name: "Takeout (Amber)" })).toBeDefined();

    // And with Dining chosen the filter's tags are the global one and Dining's own, and no tag of
    // another category: "Power" is tied to Utilities, whose rows alone may carry it (`TAG-R11`).
    fireEvent.change(screen.getByLabelText("Category"), { target: { value: DINING } });
    await waitFor(() => {
      expect(screen.queryByRole("option", { name: "Power (Teal)" })).toBeNull();
    });
    expect(screen.getByRole("option", { name: "Horse (Pink)" })).toBeDefined();
    expect(screen.getByRole("option", { name: "Takeout (Amber)" })).toBeDefined();
  });

  it("TAG-R22 follows the chosen category, so a tag it cannot carry is dropped and a global one stays", async () => {
    const api = theList();
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Whole Foods Market");

    // A tag of the category chosen first.
    fireEvent.change(screen.getByLabelText("Category"), { target: { value: DINING } });
    fireEvent.change(screen.getByLabelText("Tag"), { target: { value: "tg-takeout" } });
    // Moving to a category that does not tie it leaves the tag out of scope, so the bar stops
    // holding it rather than sending a tag no row of that category can carry.
    fireEvent.change(screen.getByLabelText("Category"), { target: { value: UTILITIES } });
    fireEvent.click(screen.getByRole("button", { name: "Apply filters" }));
    await waitFor(() => {
      const asked = callsTo(api.calls, "/transactions").at(-1);
      expect(asked?.query.get("category_id")).toBe(UTILITIES);
      expect(asked?.query.get("tag_id")).toBeNull();
    });

    // A global tag is in scope for every category (`TAG-R11`), so it is still there to send.
    fireEvent.change(screen.getByLabelText("Tag"), { target: { value: "tg-horse" } });
    fireEvent.change(screen.getByLabelText("Category"), { target: { value: DINING } });
    fireEvent.click(screen.getByRole("button", { name: "Apply filters" }));
    await waitFor(() => {
      expect(callsTo(api.calls, "/transactions").at(-1)?.query.get("tag_id")).toBe("tg-horse");
    });
  });

  it("ACC-R36 sends the tag a member chose, and clears it with the rest", async () => {
    const api = theList();
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Whole Foods Market");

    fireEvent.change(screen.getByLabelText("Category"), { target: { value: DINING } });
    fireEvent.change(screen.getByLabelText("Tag"), { target: { value: "tg-takeout" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply filters" }));

    await waitFor(() => {
      const asked = callsTo(api.calls, "/transactions").at(-1);
      // One tag narrows the list as the other filters do, and the address carries it as a filter
      // rather than as a figure of its own (`TAG-R22`).
      expect(asked?.query.get("tag_id")).toBe("tg-takeout");
    });

    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    await waitFor(() => {
      const asked = callsTo(api.calls, "/transactions").at(-1);
      expect(asked?.query.get("tag_id")).toBeNull();
      expect([...(asked?.query.keys() ?? [])]).toEqual([]);
    });
  });

  it("ACC-R36 draws the filter in the three rows the request names", async () => {
    theList();
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Whole Foods Market");

    // The bar is a three-column grid, so the order of its fields is the order of its rows: Month,
    // Account and the description search; Source, Category and Tag; the amount range and the two
    // presses (`docs/mocks/phase-17-filters-and-tables/transactions-filters.html`).
    const bar = screen.getByLabelText("Month").closest("form") as HTMLElement;
    expect(bar.className).toContain("md:grid-cols-3");
    expect([...bar.querySelectorAll("label")].map((one) => one.textContent)).toEqual([
      "Month",
      "Account",
      "Find in the description, payee or note",
      "Source",
      "Category",
      "Tag",
      "Amount from",
      "Amount to",
    ]);
  });

  it("ACC-R38 shows the month's income, spending and net", async () => {
    theList();
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Whole Foods Market");

    expect(screen.getByText("+$620.00")).toBeDefined();
    expect(screen.getByText("-$462.67")).toBeDefined();
    expect(screen.getByText("+$157.33")).toBeDefined();
    expect(screen.getByText("8 rows")).toBeDefined();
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
    // `ACC-R61`: the row's press opens the confirmation, and the act is the confirmation's own press.
    fireEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Delete" }));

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

  it("ACC-R62 puts the deleted panel's Amount heading over its figures", async () => {
    const api = theList({ "DELETE /transactions/t-1": { status: 204 } });
    mountScreen(<TransactionsScreen />);
    const deletedTable = await deleteTheRow(api);

    // `ACC-R62`: a column that holds money is right-justified in its heading row as its figures are in
    // its rows. The panel's table is one of the transaction tables on this page, and its heading stood
    // at the column's left edge while the figures beneath it stood at the right.
    expect(
      within(deletedTable).getByRole("columnheader", { name: "Amount" }).className,
    ).toContain("text-right");
    expect(
      (within(deletedTable).getByText("-$132.48").closest("td") as HTMLElement).className,
    ).toContain("text-right");
  });

  it("ACC-R20 draws a deleted row's own facts under its description, as the list draws them", async () => {
    const NIGHT = {
      ...ROW,
      id: "t-9",
      description: "Northfield Coffee Roasters",
      payee: "Northfield Coffee",
      note: "entered twice by mistake",
      excluded_from_reports: true,
    };
    const api = theList({
      "GET /transactions": {
        body: {
          transactions: [NIGHT],
          page: { number: 1, per_page: 20, rows: 1, pages: 1 },
          total_count: 1,
          month: MONTH,
        },
      },
      "DELETE /transactions/t-9": { status: 204 },
    });
    mountScreen(<TransactionsScreen />);
    const deletedTable = await deleteTheRow(api, NIGHT.description, NIGHT.id);

    // The panel is drawn as the list is, so a deleted row carries what the row carried: it is the same
    // row, and what it was is what the undo brings back.
    const cell = within(deletedTable)
      .getByText(NIGHT.description)
      .closest("td") as HTMLElement;
    expect(within(cell).getByText("payee: Northfield Coffee")).toBeDefined();
    expect(within(cell).getByText("note: entered twice by mistake")).toBeDefined();
    expect(within(cell).getByText("left out of reports")).toBeDefined();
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
    // `ACC-R71`: the alert icon asks first, and the link goes on the confirmation's own press.
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Unlink the transfer" }),
    );

    await waitFor(() => {
      expect(callsTo(api.calls, "/transfers/l-1").length).toBe(1);
    });
  });

  it("ACC-S74 ACC-R71 ACC-R27 asks before a transfer is unlinked, and names the act", async () => {
    // The two rows answer without their link once it has gone, so "the link is gone and both
    // transactions stay" is read off the table rather than off the call the screen made.
    let unlinked = false;
    const linked = (id: string, description: string, amount: number): Record<string, unknown> => ({
      ...ROW,
      id,
      description,
      amount_minor: amount,
      transfer_link_id: unlinked ? null : "l-1",
    });
    const api = theList({
      "GET /transactions": () => ({
        body: {
          transactions: [linked("t-7", "Payment", -25000), linked("t-8", "Deposit", 25000)],
          page: { number: 1, per_page: 20, rows: 2, pages: 1 },
          total_count: 2,
          month: MONTH,
        },
      }),
      "DELETE /transfers/l-1": () => {
        unlinked = true;
        return { status: 204 };
      },
    });
    mountScreen(<TransactionsScreen />);

    const payment = (await screen.findByText("Payment")).closest("tr") as HTMLElement;
    fireEvent.click(within(payment).getByRole("button", { name: "Unlink" }));

    // The link still stands, both rows are drawn, and the confirmation names the act.
    expect(callsTo(api.calls, "/transfers/l-1").length).toBe(0);
    expect(within(payment).getByText("Transfer")).toBeDefined();
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Unlink the transfer?")).toBeDefined();
    expect(
      within(dialog).getByText(/The two transactions stop being one transfer/),
    ).toBeDefined();

    fireEvent.click(within(dialog).getByRole("button", { name: "Unlink the transfer" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/transfers/l-1").length).toBe(1);
    });
    // Both transactions stay, and neither is drawn as a transfer any more.
    await waitFor(() => {
      expect(screen.queryByText("Transfer")).toBeNull();
    });
    expect(screen.getByText("Payment")).toBeDefined();
    expect(screen.getByText("Deposit")).toBeDefined();
  });

  it("ACC-S83 ACC-R78 ACC-R75 marks both ends of a paid-through pair, each with its two acts", async () => {
    const api = theList({
      "GET /accounts": { body: { accounts: [CHECKING, PAYPAL] } },
      "GET /transactions": {
        body: {
          transactions: [PURCHASE, FUNDING],
          page: { number: 1, per_page: 20, rows: 2, pages: 1 },
          total_count: 2,
          month: MONTH,
        },
      },
      // The pair's own read, which is where the account at the other end comes from (`ACC-R78`).
      "GET /paid-through/pt-1": PAIR,
    });
    mountScreen(<TransactionsScreen />);

    const purchase = (await screen.findByText("Northfield Coffee Roasters")).closest(
      "tr",
    ) as HTMLElement;
    const funding = screen.getByText("PAYPAL *INST XFER").closest("tr") as HTMLElement;

    // Each end wears the mark, and each names the account at the other end: the purchase *Paid with*
    // the funding's account, the funding *Paid through* the wallet (`ACC-R78`).
    expect(within(purchase).getByText("Paid through")).toBeDefined();
    expect(
      await within(purchase).findByText("Paid with Everyday Checking · -$25.00 on 7 Dec 2026"),
    ).toBeDefined();
    expect(within(funding).getByText("Paid through")).toBeDefined();
    expect(
      await within(funding).findByText("Paid through PayPal · not counted as spending"),
    ).toBeDefined();

    // The wallet's account carries the drawn wallet in front of its name, and the word beside it
    // (`ACC-R02`, decision 2 of the mock sheet).
    expect(within(purchase).getByText("Wallet")).toBeDefined();

    for (const end of [purchase, funding]) {
      // Each offers to open the pair and to unlink it, and neither offers its delete while the link
      // stands (`ACC-R78`, `ACC-R75`).
      expect(within(end).getByLabelText("Open pair").getAttribute("href")).toBe(
        "/transactions/pair/pt-1",
      );
      expect(within(end).getByLabelText("Unlink")).toBeDefined();
      expect(within(end).queryByLabelText("Delete")).toBeNull();
    }

    // One read of the pair answers both rows, so a page of marked rows costs one request per pair
    // rather than one per end.
    expect(callsTo(api.calls, "/paid-through/pt-1")).toHaveLength(1);
  });

  it("ACC-S79 ACC-R71 ACC-R75 asks before a purchase is unlinked, and names the act", async () => {
    // Both rows answer without their link once it has gone, so "the pair is gone and both rows stay"
    // is read off the table rather than off the call the screen made.
    let unlinked = false;
    const theEnds = (): Record<string, unknown>[] => [
      { ...PURCHASE, paid_through: unlinked ? null : PURCHASE.paid_through },
      { ...FUNDING, paid_through: unlinked ? null : FUNDING.paid_through },
    ];
    const api = theList({
      "GET /accounts": { body: { accounts: [CHECKING, PAYPAL] } },
      "GET /transactions": () => ({
        body: {
          transactions: theEnds(),
          page: { number: 1, per_page: 20, rows: 2, pages: 1 },
          total_count: 2,
          month: MONTH,
        },
      }),
      "GET /paid-through/pt-1": PAIR,
      "DELETE /paid-through/pt-1": () => {
        unlinked = true;
        return { status: 204 };
      },
    });
    mountScreen(<TransactionsScreen />);

    const funding = (await screen.findByText("PAYPAL *INST XFER")).closest("tr") as HTMLElement;
    fireEvent.click(within(funding).getByRole("button", { name: "Unlink" }));

    // The press sent nothing: it opened the confirmation, which names the act (`ACC-R71`).
    const deletes = (): number =>
      callsTo(api.calls, "/paid-through/pt-1").filter((call) => call.method === "DELETE").length;
    expect(deletes()).toBe(0);
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Unlink the purchase?")).toBeDefined();
    expect(
      within(dialog).getByText(/Spendle counts the purchase two times/),
    ).toBeDefined();

    // Cancelling sends nothing and leaves the pair as it was (`ACC-S79`).
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(deletes()).toBe(0);
    expect(within(funding).getByText("Paid through")).toBeDefined();

    // And the confirmation's own press is the unlink the row asked for.
    fireEvent.click(within(funding).getByRole("button", { name: "Unlink" }));
    fireEvent.click(
      within(await screen.findByRole("dialog")).getByRole("button", {
        name: "Unlink the purchase",
      }),
    );

    await waitFor(() => {
      expect(deletes()).toBe(1);
    });
    // Both rows stay, and neither is drawn as an end of a pair any more (`ACC-R75`).
    await waitFor(() => {
      expect(screen.queryByText("Paid through")).toBeNull();
    });
    expect(screen.getByText("Northfield Coffee Roasters")).toBeDefined();
    expect(screen.getByText("PAYPAL *INST XFER")).toBeDefined();
  });


  it("ACC-R36 asks the API for a date range under the words the API reads", async () => {
    const api = theList();
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Whole Foods Market");

    fireEvent.change(screen.getByLabelText("Month"), { target: { value: "range" } });
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-09-01" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-12-08" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply filters" }));

    await waitFor(() => {
      const asked = callsTo(api.calls, "/transactions").at(-1);
      // `ACC-R36`'s date range crosses under the words the API reads
      // (`spendle.accounts.api.listings`: `Query(None, alias="from")` and `alias="to"`). A request
      // that named them `date_from` and `date_to` would be answered with the *unnarrowed* list, so
      // the filter a member chose would silently do nothing at all.
      expect(asked?.query.get("from")).toBe("2026-09-01");
      expect(asked?.query.get("to")).toBe("2026-12-08");
      expect(asked?.query.get("date_from")).toBeNull();
      expect(asked?.query.get("date_to")).toBeNull();
    });

    // The export is the list's own narrowing (`ACC-R54`), so it carries the same two words.
    const href = screen.getByRole("link", { name: "Export as CSV" }).getAttribute("href") ?? "";
    expect(href).toContain("from=2026-09-01");
    expect(href).toContain("to=2026-12-08");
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


  it("draws the figures and the list without the paragraphs that used to explain them", async () => {
    theList();
    mountScreen(<TransactionsScreen />);

    // The figures and the rows are drawn…
    expect(await screen.findByText("Whole Foods Market")).toBeDefined();
    expect(screen.getByText("+$620.00")).toBeDefined();
    expect(screen.getByText("8 rows")).toBeDefined();
    // …and the prose that used to stand around them is not on the screen at all. The last two lines
    // are the suggestions' own prose, which left this screen with the table (`NAV-R08`): they are
    // asserted here as well as on the review page, because "not on this screen" is still a fact about
    // this screen.
    expect(screen.queryByText(/Filters combine/)).toBeNull();
    expect(screen.queryByText(/Income and spending are summed/)).toBeNull();
    expect(screen.queryByText(/Not counted/)).toBeNull();
    expect(screen.queryByText(/Every pair Spendle found/)).toBeNull();
    expect(screen.queryByText(/The tick in the heading ticks/)).toBeNull();
  });

  it("draws a row a file gave without naming the file on the row", async () => {
    theList({
      "GET /transactions": {
        body: {
          transactions: [
            {
              ...ROW,
              id: "t-4",
              description: "NORTHFIELD ONLINE PMT",
              origin: "IMPORT",
              import_file_name: "northfield-nov-2026.csv",
              imported_by_member_id: "m-1",
            },
          ],
          page: { number: 1, per_page: 20, rows: 1, pages: 1 },
          total_count: 1,
          month: MONTH,
        },
      },
    });
    mountScreen(<TransactionsScreen />);

    const drawn = (await screen.findByText("NORTHFIELD ONLINE PMT")).closest("tr");
    // Where the row came from is still said, in the column that says it…
    expect(within(drawn as HTMLElement).getByText("Imported")).toBeDefined();
    // …and the file it came from is not on the row.
    expect(screen.queryByText(/northfield-nov-2026\.csv/)).toBeNull();
    expect(screen.queryByText(/the date, amount and description are the file's/)).toBeNull();
  });

  it("ACC-R57 reads the list at the size the member chose, and starts that size at its first page", async () => {
    const api = theList({
      // The read answers the page and the size it was asked for, so both can be read off the screen.
      "GET /transactions": (call) => ({
        body: {
          transactions: [ROW],
          page: {
            number: Number(call.query.get("page") ?? 1),
            per_page: Number(call.query.get("per_page") ?? 20),
            rows: 1,
            pages: 3,
          },
          total_count: 120,
          month: MONTH,
        },
      }),
    });
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Whole Foods Market");

    // `ACC-R62`: the Amount heading sits over its right-aligned figures.
    const listTable = screen
      .getByText("Transactions, newest posted first")
      .closest("table") as HTMLElement;
    expect(within(listTable).getByRole("columnheader", { name: "Amount" }).className).toContain(
      "text-right",
    );

    const listPager = (): HTMLElement =>
      screen.getByRole("group", { name: "The transactions, page by page" });
    // The list is read twenty at a time unless the member says otherwise (`ACC-R35`), so the first
    // read asks for no size at all and the picker shows the default.
    expect(callsTo(api.calls, "/transactions")[0]?.query.get("per_page")).toBeNull();
    expect((within(listPager()).getByLabelText("Rows per page") as HTMLSelectElement).value).toBe(
      "20",
    );

    // Walk off the first page, so the size change has a page to leave behind.
    fireEvent.click(within(listPager()).getByRole("button", { name: "Next" }));
    await waitFor(() => {
      expect(callsTo(api.calls, "/transactions").at(-1)?.query.get("page")).toBe("2");
    });

    fireEvent.change(within(listPager()).getByLabelText("Rows per page"), {
      target: { value: "100" },
    });
    await waitFor(() => {
      const asked = callsTo(api.calls, "/transactions").at(-1);
      expect(asked?.query.get("per_page")).toBe("100");
      // A size of its own starts at the first page, as the suggestions' own picker does.
      expect(asked?.query.get("page")).toBeNull();
    });
    // And the file is still of every match rather than of the page in hand (`ACC-R54`).
    expect(screen.getByRole("link", { name: "Export as CSV" }).getAttribute("href") ?? "").not.toContain(
      "per_page=",
    );
  });

  it("ACC-S61 names the row a delete would remove, and sends nothing until it is confirmed", async () => {
    const api = theList({ "DELETE /transactions/t-1": { status: 204 } });
    mountScreen(<TransactionsScreen />);

    const drawn = (await screen.findByText("Whole Foods Market")).closest("tr") as HTMLElement;
    fireEvent.click(within(drawn).getByRole("button", { name: "Delete" }));

    // The press sent nothing: it opened the confirmation (`ACC-R61`).
    expect(callsTo(api.calls, "/transactions/t-1").length).toBe(0);

    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Delete this transaction?")).toBeDefined();
    // The row's own summary, named field by field rather than described.
    expect(within(dialog).getByText("29 Nov 2026")).toBeDefined();
    expect(within(dialog).getByText("Whole Foods Market")).toBeDefined();
    expect(within(dialog).getByText("Everyday Checking")).toBeDefined();
    expect(within(dialog).getByText("-$132.48")).toBeDefined();

    // Cancel sends nothing and leaves the row where it was.
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(callsTo(api.calls, "/transactions/t-1").length).toBe(0);
    expect(screen.getByText("Whole Foods Market")).toBeDefined();

    // And the press that does confirm it is the delete the row asked for.
    fireEvent.click(within(drawn).getByRole("button", { name: "Delete" }));
    fireEvent.click(
      within(await screen.findByRole("dialog")).getByRole("button", { name: "Delete" }),
    );
    await waitFor(() => {
      expect(callsTo(api.calls, "/transactions/t-1").length).toBe(1);
    });
  });

  it("SPD-R37 names every icon-only control in its words, for a reader and on hover", async () => {
    theList({
      "GET /transactions": {
        body: {
          transactions: [
            ROW,
            // A row left out of reports, whose own act is *Include* (`ACC-R23`).
            { ...ROW, id: "t-4", description: "CASH WITHDRAWAL 4471", excluded_from_reports: true },
            // A linked row, whose acts are the pair's (`ACC-R28`, `ACC-R29`).
            {
              ...ROW,
              id: "t-7",
              description: "Payment — Thank You",
              transfer_link_id: "l-1",
            },
            // An end of a paid-through pair, whose acts are that pair's (`ACC-R78`): the same
            // *Unlink* and, beside it, the press that opens the pair.
            {
              ...ROW,
              id: "t-9",
              description: "PAYPAL *INST XFER",
              paid_through: { link_id: "pt-1", is_funding: true },
            },
          ],
          page: { number: 1, per_page: 20, rows: 4, pages: 1 },
          total_count: 4,
          month: MONTH,
        },
      },
    });
    mountScreen(<TransactionsScreen />);

    const everyAct = [
      { row: "Whole Foods Market", acts: ["Edit", "Split", "Delete"] },
      { row: "CASH WITHDRAWAL 4471", acts: ["Edit", "Include"] },
      { row: "Payment — Thank You", acts: ["Unlink"] },
      { row: "PAYPAL *INST XFER", acts: ["Open pair", "Unlink"] },
    ];
    for (const { row, acts } of everyAct) {
      const drawn = (await screen.findByText(row)).closest("tr") as HTMLElement;
      for (const act of acts) {
        // No control is named by its drawing alone: the accessible name is the words, and the
        // tooltip a mouse reads is the same string (`SPD-R37`).
        const control = within(drawn).getByLabelText(act);
        expect(control.getAttribute("title")).toBe(act);
      }
    }
  });

  it("NAV-S06 draws no table of suggested pairs on the transaction list", async () => {
    const api = theList();
    mountScreen(<TransactionsScreen />);
    await screen.findByText("Whole Foods Market");

    // `NAV-R08`: the pairs are read and answered under Accounts now, so this screen reaches for none
    // of them — no read of them, no heading of theirs, no tick and no page of pairs.
    expect(callsTo(api.calls, "/transfers/suggestions")).toHaveLength(0);
    expect(screen.queryByText(/suggested pair/)).toBeNull();
    expect(screen.queryByRole("group", { name: "The suggestions, page by page" })).toBeNull();
    expect(screen.queryByRole("checkbox")).toBeNull();
  });
});
