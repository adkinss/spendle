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
 * The transfer suggestions are the second half of this screen (`ACC-R57`, `ACC-R58`): one pair to a
 * row with a tick of its own, a review bar above the table that answers the ticked ones in one press,
 * the page's own select-all, and the four pager buttons with the page size at their left.
 * `docs/mocks/phase-02-accounts/suggestions.html` and its `suggestions-states.html` are the reference
 * for that table, its review bar and its states.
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

/** The second and third accounts a suggested pair may reach between (`ACC-R27`). */
const CARD = { ...CHECKING, id: "a-2", name: "Rewards Card", type: "CREDIT_CARD" };
const SAVINGS = { ...CHECKING, id: "a-3", name: "Holiday Savings", type: "SAVINGS" };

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
const CATEGORIES = [
  {
    id: "01a24cdf-73d2-7eb8-84d1-6a7c230d86fb",
    name: "Utilities",
    kind: "EXPENSE",
    color: "chart-6",
    created_at: "2026-11-29T12:00:00+00:00",
  },
  {
    id: "01a24cdf-73d2-7681-8774-2de9d7da3c1b",
    name: "Dining",
    kind: "EXPENSE",
    color: "chart-4",
    created_at: "2026-11-29T12:00:00+00:00",
  },
];

/**
 * One suggested pair as `ACC-R57` reads it: the money out and the money in, each with its own row.
 *
 * The two accounts are the caller's, because a row's tick names the pair in words (`ACC-R58`) and a
 * test has to be able to tell one row's tick from another's.
 */
function aPair(out: string, back: string, n: number) {
  return {
    transaction_a: {
      ...ROW,
      id: `t-out-${n}`,
      account_id: out,
      amount_minor: -125000,
      description: `MONEY OUT ${n}`,
    },
    transaction_b: {
      ...ROW,
      id: `t-in-${n}`,
      account_id: back,
      amount_minor: 125000,
      description: `MONEY IN ${n}`,
      posted_date: "2026-11-27",
    },
  };
}

/** One page of suggestions as the API answers it (`ACC-R57`): the pairs, the page and the total. */
function aPageOf(
  pairs: ReturnType<typeof aPair>[],
  over: { number?: number; per_page?: number; pages?: number; total_count?: number } = {},
): { body: Record<string, unknown> } {
  return {
    body: {
      suggestions: pairs,
      page: {
        number: over.number ?? 1,
        per_page: over.per_page ?? 20,
        rows: pairs.length,
        pages: over.pages ?? 1,
      },
      total_count: over.total_count ?? pairs.length,
    },
  };
}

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
    // A household with nothing left to answer: the page's shape and the total are `ACC-R57`'s, and
    // they are part of every read of the suggestions.
    "GET /transfers/suggestions": aPageOf([], { pages: 0, total_count: 0 }),
    // The one category list the screen names rows from and offers in the filter.
    "GET /categories": { body: { categories: CATEGORIES } },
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

  it("ACC-R30 offers a suggested pair on one row, and each of its presses answers that pair alone", async () => {
    const api = theList({
      "GET /accounts": { body: { accounts: [CHECKING, CARD] } },
      "GET /transfers/suggestions": aPageOf([aPair("a-1", "a-2", 1)]),
      // The pair's own act, whichever press asked for it (`ACC-R58`, `ACC-R27`, `ACC-R30`).
      "POST /transfers/bulk": (call) => {
        const pressed = call.body as { action: string; pairs: unknown[] };
        return { body: { action: pressed.action, answered: pressed.pairs, refused: [] } };
      },
    });
    mountScreen(<TransactionsScreen />);

    // A suggestion is a pair, so both halves are on the one row: the money out, then the money in.
    expect(await screen.findByText("A transfer we found — 1 suggested pair")).toBeDefined();
    const row = screen.getByText("MONEY OUT 1").closest("tr");
    expect(within(row as HTMLElement).getByText("MONEY IN 1")).toBeDefined();
    expect(within(row as HTMLElement).getByText("29 Nov 2026 · Everyday Checking")).toBeDefined();
    expect(within(row as HTMLElement).getByText("27 Nov 2026 · Rewards Card")).toBeDefined();

    fireEvent.click(within(row as HTMLElement).getByRole("button", { name: "Link as a transfer" }));
    await waitFor(() => {
      const [pressed] = callsTo(api.calls, "/transfers/bulk");
      expect(pressed?.body).toEqual({
        action: "LINK",
        pairs: [{ transaction_a_id: "t-out-1", transaction_b_id: "t-in-1" }],
      });
    });

    const again = (await screen.findByText("MONEY OUT 1")).closest("tr");
    fireEvent.click(within(again as HTMLElement).getByRole("button", { name: "Dismiss" }));
    await waitFor(() => {
      const [, pressed] = callsTo(api.calls, "/transfers/bulk");
      expect(pressed?.body).toEqual({
        action: "DISMISS",
        pairs: [{ transaction_a_id: "t-out-1", transaction_b_id: "t-in-1" }],
      });
    });
    // And the press says what it did, so a member is never left guessing (`ACC-R58`).
    expect(await screen.findByText("Dismissed 1")).toBeDefined();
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

  it("ACC-R57 draws one page of pairs and walks to the first, the previous, the next and the last", async () => {
    const api = theList({
      "GET /accounts": { body: { accounts: [CHECKING, CARD, SAVINGS] } },
      // The read answers the page it was asked for, so the walk can be read off the screen itself.
      "GET /transfers/suggestions": (call) =>
        aPageOf([aPair("a-1", "a-2", 1), aPair("a-1", "a-3", 2)], {
          number: Number(call.query.get("page") ?? 1),
          per_page: Number(call.query.get("per_page") ?? 20),
          pages: 3,
          total_count: 120,
        }),
    });
    mountScreen(<TransactionsScreen />);

    // The count in the heading is every pair rather than the two on this page (`ACC-R57`), and a fresh
    // read asks for the default twenty and no page at all (D40: every paged table opens at twenty).
    expect(await screen.findByText("A transfer we found — 120 suggested pairs")).toBeDefined();
    expect(screen.getByText("Page 1 of 3 · 2 rows of 120")).toBeDefined();
    expect(callsTo(api.calls, "/transfers/suggestions")[0]?.query.get("per_page")).toBe("20");
    expect(callsTo(api.calls, "/transfers/suggestions")[0]?.query.get("page")).toBeNull();

    // All four ways through the list are on the page, and each moves where it says (`ACC-R57`).
    const pager = (): HTMLElement =>
      screen.getByRole("group", { name: "The suggestions, page by page" });
    fireEvent.click(within(pager()).getByRole("button", { name: "Next" }));
    expect(await screen.findByText("Page 2 of 3 · 2 rows of 120")).toBeDefined();
    fireEvent.click(within(pager()).getByRole("button", { name: "Last" }));
    expect(await screen.findByText("Page 3 of 3 · 2 rows of 120")).toBeDefined();
    fireEvent.click(within(pager()).getByRole("button", { name: "First" }));
    expect(await screen.findByText("Page 1 of 3 · 2 rows of 120")).toBeDefined();
    fireEvent.click(within(pager()).getByRole("button", { name: "Next" }));
    expect(await screen.findByText("Page 2 of 3 · 2 rows of 120")).toBeDefined();
    fireEvent.click(within(pager()).getByRole("button", { name: "Previous" }));
    expect(await screen.findByText("Page 1 of 3 · 2 rows of 120")).toBeDefined();
  });

  it("ACC-R57 reads the page size the member chose, and starts that size at its first page", async () => {
    const api = theList({
      "GET /transfers/suggestions": (call) =>
        aPageOf([aPair("a-1", "a-2", 1)], {
          number: Number(call.query.get("page") ?? 1),
          per_page: Number(call.query.get("per_page") ?? 20),
          pages: 3,
          total_count: 120,
        }),
    });
    mountScreen(<TransactionsScreen />);
    await screen.findByText("MONEY OUT 1");

    // Walk off the first page, so that the size change has a page to leave behind.
    fireEvent.click(
      within(screen.getByRole("group", { name: "The suggestions, page by page" })).getByRole("button", {
        name: "Next",
      }),
    );
    expect(await screen.findByText(/Page 2 of 3/)).toBeDefined();

    // The page size is offered where a member would look for it, and the one picked is what travels.
    // The list above has a picker of its own now, so this one is asked for by its pager's name.
    const sizePicker = (): HTMLElement =>
      within(screen.getByRole("group", { name: "The suggestions, page by page" })).getByLabelText(
        "Rows per page",
      );
    expect((sizePicker() as HTMLSelectElement).value).toBe("20");
    fireEvent.change(sizePicker(), { target: { value: "100" } });
    await waitFor(() => {
      const asked = callsTo(api.calls, "/transfers/suggestions").at(-1);
      expect(asked?.query.get("per_page")).toBe("100");
      // A page size of its own puts a member back at the start of the list rather than at page 2 of 2.
      expect(asked?.query.get("page")).toBeNull();
    });
  });

  it("ACC-S58 offers twenty rows a page on the suggestions table, and reads the list at it", async () => {
    const api = theList({
      "GET /transfers/suggestions": (call) =>
        aPageOf([aPair("a-1", "a-2", 1)], {
          number: Number(call.query.get("page") ?? 1),
          per_page: Number(call.query.get("per_page") ?? 20),
          pages: 2,
          total_count: 40,
        }),
    });
    mountScreen(<TransactionsScreen />);
    await screen.findByText("MONEY OUT 1");

    // The sizes the read takes are the sizes the picker offers (`ACC-R57`, `ACC-S58`): twenty joined
    // the four the suggestions had — the transaction list above offers the same five — and twenty is
    // what a read that names no size gets since D40, with fifty still a size a member may choose.
    const sizePicker = (): HTMLSelectElement =>
      within(screen.getByRole("group", { name: "The suggestions, page by page" })).getByLabelText(
        "Rows per page",
      ) as HTMLSelectElement;
    expect(Array.from(sizePicker().options).map((option) => option.value)).toEqual([
      "10",
      "20",
      "50",
      "100",
      "500",
    ]);
    expect(callsTo(api.calls, "/transfers/suggestions")[0]?.query.get("per_page")).toBe("20");

    fireEvent.change(sizePicker(), { target: { value: "20" } });
    await waitFor(() => {
      const asked = callsTo(api.calls, "/transfers/suggestions").at(-1);
      expect(asked?.query.get("per_page")).toBe("20");
      // A size of its own starts the list again at its first page, as the list above does.
      expect(asked?.query.get("page")).toBeNull();
    });
  });

  it("ACC-R58 links the pairs that were ticked, each pair by its own act, in one press", async () => {
    const api = theList({
      "GET /accounts": { body: { accounts: [CHECKING, CARD, SAVINGS] } },
      "GET /transfers/suggestions": aPageOf([
        aPair("a-1", "a-2", 1),
        aPair("a-2", "a-3", 2),
        aPair("a-1", "a-3", 3),
      ]),
      "POST /transfers/bulk": (call) => {
        const pressed = call.body as { action: string; pairs: unknown[] };
        return { body: { action: pressed.action, answered: pressed.pairs, refused: [] } };
      },
    });
    mountScreen(<TransactionsScreen />);
    await screen.findByText("MONEY OUT 1");

    // Nothing is ticked yet, and a press over nothing is not offered.
    expect(screen.getByText("0 of 3 on this page ticked")).toBeDefined();
    expect(
      (screen.getByRole("button", { name: "Link 0 as transfers" }) as HTMLButtonElement).disabled,
    ).toBe(true);

    // A tick belongs to a row, and the pair it names is the pair the press answers.
    fireEvent.click(
      screen.getByRole("checkbox", { name: "Tick the pair across Everyday Checking and Rewards Card" }),
    );
    fireEvent.click(
      screen.getByRole("checkbox", { name: "Tick the pair across Everyday Checking and Holiday Savings" }),
    );
    expect(screen.getByText("2 of 3 on this page ticked")).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Link 2 as transfers" }));
    await waitFor(() => {
      const [pressed] = callsTo(api.calls, "/transfers/bulk");
      expect(pressed?.body).toEqual({
        action: "LINK",
        pairs: [
          { transaction_a_id: "t-out-1", transaction_b_id: "t-in-1" },
          { transaction_a_id: "t-out-3", transaction_b_id: "t-in-3" },
        ],
      });
    });
    expect(await screen.findByText("Linked 2 as transfers")).toBeDefined();
  });

  it("ACC-R58 ticks every pair on the page from its heading, and that is all it ticks", async () => {
    const api = theList({
      "GET /accounts": { body: { accounts: [CHECKING, CARD, SAVINGS] } },
      "GET /transfers/suggestions": aPageOf([
        aPair("a-1", "a-2", 1),
        aPair("a-2", "a-3", 2),
        aPair("a-1", "a-3", 3),
      ]),
      "POST /transfers/bulk": (call) => {
        const pressed = call.body as { action: string; pairs: unknown[] };
        return { body: { action: pressed.action, answered: pressed.pairs, refused: [] } };
      },
    });
    mountScreen(<TransactionsScreen />);
    await screen.findByText("MONEY OUT 1");

    fireEvent.click(screen.getByRole("checkbox", { name: "Tick every pair on this page" }));
    expect(screen.getByText("3 of 3 on this page ticked")).toBeDefined();

    // A dismissal of the whole page is one press carrying the three pairs the member ticked.
    fireEvent.click(screen.getByRole("button", { name: "Dismiss 3" }));
    await waitFor(() => {
      const [pressed] = callsTo(api.calls, "/transfers/bulk");
      expect((pressed?.body as { action: string }).action).toBe("DISMISS");
      expect((pressed?.body as { pairs: unknown[] }).pairs).toHaveLength(3);
    });
  });

  it("ACC-R58 does not carry a tick onto a page the member has not seen", async () => {
    theList({
      "GET /accounts": { body: { accounts: [CHECKING, CARD, SAVINGS] } },
      "GET /transfers/suggestions": (call) => {
        const number = Number(call.query.get("page") ?? 1);
        return aPageOf(
          number === 1
            ? [aPair("a-1", "a-2", 1), aPair("a-2", "a-3", 2), aPair("a-1", "a-3", 3)]
            : [aPair("a-1", "a-2", 9)],
          { number, pages: 2, total_count: 4 },
        );
      },
    });
    mountScreen(<TransactionsScreen />);
    await screen.findByText("MONEY OUT 1");

    fireEvent.click(screen.getByRole("checkbox", { name: "Tick every pair on this page" }));
    expect(screen.getByText("3 of 3 on this page ticked")).toBeDefined();

    fireEvent.click(
      within(screen.getByRole("group", { name: "The suggestions, page by page" })).getByRole("button", {
        name: "Next",
      }),
    );
    expect(await screen.findByText("MONEY OUT 9")).toBeDefined();
    // The tick went no further: a tick a member cannot see is not a tick they made (`ACC-R58`).
    expect(screen.getByText("0 of 1 on this page ticked")).toBeDefined();
    expect(
      (screen.getByRole("button", { name: "Link 0 as transfers" }) as HTMLButtonElement).disabled,
    ).toBe(true);
  });

  it("ACC-R58 names the refused pair in its own row and leaves the answered ones standing", async () => {
    theList({
      "GET /accounts": { body: { accounts: [CHECKING, CARD, SAVINGS] } },
      "GET /transfers/suggestions": aPageOf([
        aPair("a-1", "a-2", 1),
        aPair("a-2", "a-3", 2),
        aPair("a-1", "a-3", 3),
      ]),
      "POST /transfers/bulk": {
        body: {
          action: "LINK",
          answered: [
            { transaction_a_id: "t-out-1", transaction_b_id: "t-in-1" },
            { transaction_a_id: "t-out-3", transaction_b_id: "t-in-3" },
          ],
          refused: [
            {
              transaction_a_id: "t-out-2",
              transaction_b_id: "t-in-2",
              code: "transaction_already_linked",
              message: "One of these transactions is already part of a transfer.",
            },
          ],
        },
      },
    });
    mountScreen(<TransactionsScreen />);
    await screen.findByText("MONEY OUT 1");

    fireEvent.click(screen.getByRole("checkbox", { name: "Tick every pair on this page" }));
    fireEvent.click(screen.getByRole("button", { name: "Link 3 as transfers" }));

    // The press says what it did and what it could not, and the refused row says why (`ACC-R58`).
    expect(await screen.findByText("Linked 2 as transfers · 1 refused")).toBeDefined();
    const refused = screen.getByText("MONEY OUT 2").closest("tr");
    expect(
      within(refused as HTMLElement).getByText(
        "Refused: One of these transactions is already part of a transfer.",
      ),
    ).toBeDefined();
    const linked = screen.getByText("MONEY OUT 1").closest("tr");
    expect(within(linked as HTMLElement).queryByText(/Refused:/)).toBeNull();
  });

  it("ACC-R13 shows a Viewer the pairs, with nothing to tick and nothing to press", async () => {
    theList({
      "GET /me": { body: { ...VIEWER, member: { ...SAM, role: "VIEWER" } } },
      "GET /accounts": { body: { accounts: [CHECKING, CARD] } },
      "GET /transfers/suggestions": aPageOf([aPair("a-1", "a-2", 1)]),
    });
    mountScreen(<TransactionsScreen />);

    expect(await screen.findByText("MONEY OUT 1")).toBeDefined();
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.queryByRole("button", { name: "Link as a transfer" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Dismiss" })).toBeNull();
  });

  it("says so when there is nothing left to answer", async () => {
    theList();
    mountScreen(<TransactionsScreen />);

    // An empty queue is not an empty table: it says so rather than drawing nothing (`ACC-R30`).
    expect(await screen.findByText("No transfer is waiting")).toBeDefined();
    expect(screen.queryByRole("checkbox")).toBeNull();
  });

  it("SPD-R27 says which failure it was when the suggestions could not be read", async () => {
    theList({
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
    mountScreen(<TransactionsScreen />);

    // The failure is the suggestions' own: the list above it is still drawn, and nothing pretends the
    // queue is empty.
    expect(await screen.findByText("The suggestions could not be read")).toBeDefined();
    expect(screen.getByText("The accounts this household holds were not answered.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
    expect(screen.getByText("Whole Foods Market")).toBeDefined();
    expect(screen.queryByText("No transfer is waiting")).toBeNull();
  });

  it("draws the figures and both tables without the paragraphs that used to explain them", async () => {
    theList({
      "GET /accounts": { body: { accounts: [CHECKING, CARD] } },
      "GET /transfers/suggestions": aPageOf([aPair("a-1", "a-2", 1)]),
    });
    mountScreen(<TransactionsScreen />);

    // The figures and the pair are drawn…
    await screen.findByText("MONEY OUT 1");
    expect(screen.getByText("+$620.00")).toBeDefined();
    expect(screen.getByText("8 rows")).toBeDefined();
    // …and the prose that used to stand around them is not on the screen at all.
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
    const api = theList({
      "GET /accounts": { body: { accounts: [CHECKING, CARD] } },
      "GET /transfers/suggestions": aPageOf([aPair("a-1", "a-2", 1)]),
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
          ],
          page: { number: 1, per_page: 20, rows: 3, pages: 1 },
          total_count: 3,
          month: MONTH,
        },
      },
    });
    mountScreen(<TransactionsScreen />);

    const everyAct = [
      { row: "Whole Foods Market", acts: ["Edit", "Split", "Delete"] },
      { row: "CASH WITHDRAWAL 4471", acts: ["Edit", "Include"] },
      { row: "Payment — Thank You", acts: ["Unlink"] },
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

    // The suggestion row's two presses are icons too, and the bulk press over them keeps its count.
    expect(callsTo(api.calls, "/transfers/suggestions").length).toBeGreaterThan(0);
    const pair = (await screen.findByText("MONEY OUT 1")).closest("tr") as HTMLElement;
    for (const act of ["Link as a transfer", "Dismiss"]) {
      expect(within(pair).getByLabelText(act).getAttribute("title")).toBe(act);
    }
    // The count is part of what the bulk press does rather than part of its name, so the press that
    // answers a whole page is still words (`SPD-R37`).
    expect(screen.getByRole("button", { name: /^Dismiss \d+$/ })).toBeDefined();
  });
});
