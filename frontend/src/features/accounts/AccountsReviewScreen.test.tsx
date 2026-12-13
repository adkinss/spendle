/**
 * The review of the suggested pairs, at its own address under Accounts.
 *
 * **The page holds two tables** (`NAV-R08` as restated): the transfers first (`TransferSuggestions.tsx`,
 * the page of `ACC-R57`) and the purchases paid through a wallet under them
 * (`PaidThroughSuggestions.tsx`, the page of `ACC-R76` and `ACC-R77`). Most of the first describe block
 * is the transfers' table's own assertions — the pages, the sizes, the ticks, the two presses, the
 * refusal, the empty queue and the Viewer's view (`ACC-R57`, `ACC-R58`, `ACC-R13`, `ACC-R30`) — moved
 * here from `TransactionsScreen.test.tsx` when the table left that screen (`NAV-R08`). No assertion of
 * theirs changed: the behaviour did not, only the page they are mounted on.
 *
 * What is this file's own is the page around the two tables: the address and the title (`NAV-R07`,
 * `NAV-R15`), one page of pairs with its sizes and its presses (`NAV-S06`), a Viewer's view
 * (`NAV-S07`), what an answer asks to be read again (`NAV-R10`, `NAV-S08`), the second table with its
 * own states (`ACC-R77`, `ACC-S82`, `NAV-R09`, `SPD-R25`), and the item's count of both kinds
 * (`NAV-R06`, `NAV-S14`).
 *
 * `docs/mocks/phase-13-accounts-destination/accounts-review.html` is the reference for the transfers'
 * table and the page's review bar; `docs/mocks/phase-22-paid-through/review.html` is the reference for
 * the second table and the subtitle, and its `review-states.html` for that table's five states.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { shellRoutes } from "../../app/routes";
import { callsTo, stubApi } from "../../test/apiFake";
import { mount, mountScreen } from "../../test/mount";
import { AccountsReviewScreen } from "./AccountsReviewScreen";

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

/** The wallet a purchase is made in (`ACC-R02`), so the second table can draw the drawn wallet. */
const PAYPAL = { ...CHECKING, id: "a-wallet", name: "PayPal", type: "WALLET" };

/**
 * One suggested purchase as `ACC-R76` reads it: the purchase in the wallet and the row that paid.
 *
 * The two ends carry the *same* amount, sign included (`ACC-R72`), which is what tells a paid-through
 * pair from a transfer's; the purchase's date is the later of the two, as the drawing has it.
 */
function aPurchase(funder: string, n: number) {
  return {
    purchase: {
      ...ROW,
      id: `t-buy-${n}`,
      account_id: "a-wallet",
      posted_date: "2026-12-08",
      amount_minor: -2500,
      description: `COFFEE ${n}`,
    },
    funding: {
      ...ROW,
      id: `t-pay-${n}`,
      account_id: funder,
      posted_date: "2026-12-07",
      amount_minor: -2500,
      description: `PAYPAL *INST XFER ${n}`,
    },
  };
}

/** One page of the purchases `ACC-R77` answers with, in `ACC-R57`'s own shape. */
function aPageOfPurchases(
  purchases: ReturnType<typeof aPurchase>[],
  over: { number?: number; per_page?: number; pages?: number; total_count?: number } = {},
): { body: Record<string, unknown> } {
  return {
    body: {
      suggestions: purchases,
      page: {
        number: over.number ?? 1,
        per_page: over.per_page ?? 20,
        rows: purchases.length,
        pages: over.pages ?? 1,
      },
      total_count: over.total_count ?? purchases.length,
    },
  };
}

/**
 * The review page's own reads: who is signed in, the accounts a pair's halves are named from, and one
 * page of each kind of pair.
 *
 * The transaction list's answer stands beside them because `NAV-S08` walks from this page to the list
 * through the shell's own header, and the list has to be answerable when it arrives.
 */
function theReview(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /accounts": { body: { accounts: [CHECKING] } },
    // A household with nothing left to answer: the page's shape and the total are `ACC-R57`'s, and
    // they are part of every read of the suggestions.
    "GET /transfers/suggestions": aPageOf([], { pages: 0, total_count: 0 }),
    // The same for the second table (`ACC-R77`): its own read, its own words, its own total.
    "GET /paid-through/suggestions": aPageOfPurchases([], { pages: 0, total_count: 0 }),
    "GET /transactions": {
      body: {
        transactions: [ROW],
        page: { number: 1, per_page: 20, rows: 1, pages: 1 },
        total_count: 1,
        month: MONTH,
      },
    },
    ...routes,
  });
}

/** The review page mounted at its own address, which is where its address-words live. */
function atTheReview(): ReturnType<typeof mountScreen> {
  return mountScreen(<AccountsReviewScreen />, {
    route: "/accounts/review",
    at: "/accounts/review",
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});


describe("the transfer table, on the review page", () => {
  it("ACC-R30 offers a suggested pair on one row, and each of its presses answers that pair alone", async () => {
    const api = theReview({
      "GET /accounts": { body: { accounts: [CHECKING, CARD] } },
      "GET /transfers/suggestions": aPageOf([aPair("a-1", "a-2", 1)]),
      // The pair's own act, whichever press asked for it (`ACC-R58`, `ACC-R27`, `ACC-R30`).
      "POST /transfers/bulk": (call) => {
        const pressed = call.body as { action: string; pairs: unknown[] };
        return { body: { action: pressed.action, answered: pressed.pairs, refused: [] } };
      },
    });
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });

    // A suggestion is a pair, so both halves are on the one row: the money out, then the money in.
    expect(await screen.findByText("1 possible transfer")).toBeDefined();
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
    expect(await screen.findByText("Dismissed 1.")).toBeDefined();
  });
  it("ACC-R57 draws one page of pairs and walks to the first, the previous, the next and the last", async () => {
    const api = theReview({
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
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });

    // The count in the heading is every pair rather than the two on this page (`ACC-R57`), and a fresh
    // read asks for the default twenty and no page at all (D40: every paged table opens at twenty).
    expect(await screen.findByText("120 possible transfers")).toBeDefined();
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
    const api = theReview({
      "GET /transfers/suggestions": (call) =>
        aPageOf([aPair("a-1", "a-2", 1)], {
          number: Number(call.query.get("page") ?? 1),
          per_page: Number(call.query.get("per_page") ?? 20),
          pages: 3,
          total_count: 120,
        }),
    });
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });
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
    const api = theReview({
      "GET /transfers/suggestions": (call) =>
        aPageOf([aPair("a-1", "a-2", 1)], {
          number: Number(call.query.get("page") ?? 1),
          per_page: Number(call.query.get("per_page") ?? 20),
          pages: 2,
          total_count: 40,
        }),
    });
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });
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
    const api = theReview({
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
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });
    await screen.findByText("MONEY OUT 1");

    // Nothing is ticked yet, and a press over nothing is not offered.
    expect(screen.getByText("0 selected")).toBeDefined();
    expect(
      (screen.getByRole("button", { name: "Link 0" }) as HTMLButtonElement).disabled,
    ).toBe(true);

    // A tick belongs to a row, and the pair it names is the pair the press answers.
    fireEvent.click(
      screen.getByRole("checkbox", { name: "Tick the pair across Everyday Checking and Rewards Card" }),
    );
    fireEvent.click(
      screen.getByRole("checkbox", { name: "Tick the pair across Everyday Checking and Holiday Savings" }),
    );
    expect(screen.getByText("2 selected")).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Link 2" }));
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
    expect(await screen.findByText("Linked 2.")).toBeDefined();
  });

  it("ACC-R58 ticks every pair on the page from its heading, and that is all it ticks", async () => {
    const api = theReview({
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
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });
    await screen.findByText("MONEY OUT 1");

    fireEvent.click(screen.getByRole("checkbox", { name: "Tick every pair on this page" }));
    expect(screen.getByText("3 selected")).toBeDefined();

    // A dismissal of the whole page is one press carrying the three pairs the member ticked.
    fireEvent.click(screen.getByRole("button", { name: "Dismiss 3" }));
    await waitFor(() => {
      const [pressed] = callsTo(api.calls, "/transfers/bulk");
      expect((pressed?.body as { action: string }).action).toBe("DISMISS");
      expect((pressed?.body as { pairs: unknown[] }).pairs).toHaveLength(3);
    });
  });

  it("GST-S10 says a page can be ticked whole and answered in one press, and offers that press", async () => {
    const api = theReview({
      "GET /accounts": { body: { accounts: [CHECKING, CARD, SAVINGS] } },
      "GET /transfers/suggestions": aPageOf([
        aPair("a-1", "a-2", 1),
        aPair("a-1", "a-3", 2),
        aPair("a-2", "a-3", 3),
      ]),
      "POST /transfers/bulk": (call) => {
        const pressed = call.body as { action: string; pairs: unknown[] };
        return { body: { action: pressed.action, answered: pressed.pairs, refused: [] } };
      },
    });
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });
    await screen.findByText("MONEY OUT 1");

    // `GST-R14`: one line, above the screen's own controls, saying a page can be ticked whole.
    expect(screen.getByText("Tip: select the whole page, then press Link.")).toBeDefined();

    // The press it describes is the one already there: the whole page ticked, then the page answered.
    fireEvent.click(screen.getByRole("button", { name: "Select all" }));
    expect(screen.getByText("3 selected")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Link 3" }));
    await waitFor(() => {
      const [pressed] = callsTo(api.calls, "/transfers/bulk");
      expect((pressed?.body as { action: string }).action).toBe("LINK");
      expect((pressed?.body as { pairs: unknown[] }).pairs).toHaveLength(3);
    });
  });

  it("GST-R15 draws no hint once there is nothing left to link, and none for a Viewer", async () => {
    theReview();
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });
    await screen.findByText("No transfers to review");

    expect(screen.queryByText("Tip: select the whole page, then press Link.")).toBeNull();
  });

  it("GST-S11 draws no hint for a Viewer", async () => {
    theReview({
      "GET /me": { body: { ...VIEWER, member: { ...SAM, role: "VIEWER" } } },
      "GET /accounts": { body: { accounts: [CHECKING, CARD, SAVINGS] } },
      "GET /transfers/suggestions": aPageOf([aPair("a-1", "a-2", 1)]),
    });
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });
    await screen.findByText("MONEY OUT 1");

    expect(screen.queryByText("Tip: select the whole page, then press Link.")).toBeNull();
  });

  it("ACC-R58 does not carry a tick onto a page the member has not seen", async () => {
    theReview({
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
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });
    await screen.findByText("MONEY OUT 1");

    fireEvent.click(screen.getByRole("checkbox", { name: "Tick every pair on this page" }));
    expect(screen.getByText("3 selected")).toBeDefined();

    fireEvent.click(
      within(screen.getByRole("group", { name: "The suggestions, page by page" })).getByRole("button", {
        name: "Next",
      }),
    );
    expect(await screen.findByText("MONEY OUT 9")).toBeDefined();
    // The tick went no further: a tick a member cannot see is not a tick they made (`ACC-R58`).
    expect(screen.getByText("0 selected")).toBeDefined();
    expect(
      (screen.getByRole("button", { name: "Link 0" }) as HTMLButtonElement).disabled,
    ).toBe(true);
  });

  it("ACC-R58 names the refused pair in its own row and leaves the answered ones standing", async () => {
    theReview({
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
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });
    await screen.findByText("MONEY OUT 1");

    fireEvent.click(screen.getByRole("checkbox", { name: "Tick every pair on this page" }));
    fireEvent.click(screen.getByRole("button", { name: "Link 3" }));

    // The press says what it did and what it could not, and the refused row says why (`ACC-R58`).
    expect(await screen.findByText("Linked 2. 1 could not be linked.")).toBeDefined();
    const refused = screen.getByText("MONEY OUT 2").closest("tr");
    expect(
      within(refused as HTMLElement).getByText(
        "One of these transactions is already part of a transfer.",
      ),
    ).toBeDefined();
    const linked = screen.getByText("MONEY OUT 1").closest("tr");
    expect(within(linked as HTMLElement).queryByText(/already part of a transfer/)).toBeNull();
  });

  it("ACC-R13 shows a Viewer the pairs, with nothing to tick and nothing to press", async () => {
    theReview({
      "GET /me": { body: { ...VIEWER, member: { ...SAM, role: "VIEWER" } } },
      "GET /accounts": { body: { accounts: [CHECKING, CARD] } },
      "GET /transfers/suggestions": aPageOf([aPair("a-1", "a-2", 1)]),
    });
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });

    expect(await screen.findByText("MONEY OUT 1")).toBeDefined();
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.queryByRole("button", { name: "Link as a transfer" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Dismiss" })).toBeNull();
  });

  it("says so when there is nothing left to answer", async () => {
    theReview();
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });

    // An empty queue is not an empty table: it says so rather than drawing nothing (`ACC-R30`).
    expect(await screen.findByText("No transfers to review")).toBeDefined();
    expect(screen.queryByRole("checkbox")).toBeNull();
  });

  it("SPD-R27 says which failure it was when the suggestions could not be read", async () => {
    theReview({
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
    mountScreen(<AccountsReviewScreen />, { route: "/accounts/review", at: "/accounts/review" });

    // The failure is the suggestions' own: the list above it is still drawn, and nothing pretends the
    // queue is empty.
    // The failure is the suggestions' own: this page's own title is still drawn, and nothing pretends
    // the queue is empty. (This assertion read "the list above it is still drawn" while the table was
    // on the transaction list; the page around the table is what stands beside it now.)
    expect(await screen.findByText("The suggestions could not be read")).toBeDefined();
    expect(screen.getByText("The accounts this household holds were not answered.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
    expect(
      screen.getByRole("heading", { level: 1, name: "Transfers to review" }),
    ).toBeDefined();
    expect(screen.queryByText("No transfers to review")).toBeNull();
  });
});
describe("the review page, under the Accounts destination", () => {
  it("NAV-S05 titles the page Transfers to review, in its refusal state as well as its own", async () => {
    const api = theReview({
      "GET /transfers/suggestions": {
        status: 500,
        body: { error: { code: "internal_error", message: "The pairs could not be read." } },
      },
    });
    atTheReview();

    // `NAV-R07`, `NAV-R12`: the title says which queue this is, and it is still there when the read
    // behind it fails — a member who is refused still knows which queue they are reading.
    expect(
      await screen.findByRole("heading", { level: 1, name: "Transfers to review" }),
    ).toBeDefined();
    expect(await screen.findByText("The pairs could not be read.")).toBeDefined();
    expect(callsTo(api.calls, "/transfers/suggestions").length).toBeGreaterThan(0);
  });

  it("NAV-S06 draws one page of pairs with its sizes, its ticks and its two presses", async () => {
    const api = theReview({
      "GET /accounts": { body: { accounts: [CHECKING, CARD, SAVINGS] } },
      "GET /transfers/suggestions": aPageOf([aPair("a-1", "a-2", 1)], {
        pages: 2,
        total_count: 45,
      }),
    });
    atTheReview();

    // One page of pairs, at the sizes the read takes and with the count over every page (`ACC-R57`).
    expect(await screen.findByText("MONEY OUT 1")).toBeDefined();
    expect(screen.getByText("Page 1 of 2 · 1 rows of 45")).toBeDefined();
    expect(callsTo(api.calls, "/transfers/suggestions")[0]?.query.get("per_page")).toBe("20");

    // A tick a row, the heading's own select-all, and the two presses over what is ticked (`ACC-R58`).
    const row = screen.getByText("MONEY OUT 1").closest("tr") as HTMLElement;
    expect(within(row).getByRole("checkbox", { name: /^Tick the pair across/ })).toBeDefined();
    expect(screen.getByRole("checkbox", { name: "Tick every pair on this page" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Link 0" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Dismiss 0" })).toBeDefined();

    // The row's own two presses are icons carrying their words (`SPD-R37`), and every page size the
    // table may be read at is offered (`ACC-S58`).
    for (const act of ["Link as a transfer", "Dismiss"]) {
      expect(within(row).getByLabelText(act).getAttribute("title")).toBe(act);
    }
    const sizePicker = within(
      screen.getByRole("group", { name: "The suggestions, page by page" }),
    ).getByLabelText("Rows per page") as HTMLSelectElement;
    expect(Array.from(sizePicker.options).map((one) => one.value)).toEqual([
      "10",
      "20",
      "50",
      "100",
      "500",
    ]);
  });

  it("NAV-S07 shows a Viewer the pairs and the count, and gives them nothing to answer", async () => {
    const api = theReview({
      "GET /me": { body: { ...VIEWER, member: { ...SAM, role: "VIEWER" } } },
      "GET /accounts": { body: { accounts: [CHECKING, CARD] } },
      "GET /transfers/suggestions": aPageOf([aPair("a-1", "a-2", 1)], { total_count: 7 }),
    });
    atTheReview();

    // The pairs and the count are drawn (`ACC-R13`)…
    expect(await screen.findByText("MONEY OUT 1")).toBeDefined();
    expect(screen.getByText("7 possible transfers")).toBeDefined();
    // …and there is no tick column and no press for a Viewer to make.
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.queryByRole("button", { name: /^Link \d/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Dismiss \d/ })).toBeNull();
    expect(callsTo(api.calls, "/transfers/bulk")).toHaveLength(0);
  });

  it("NAV-S08 leaves the item's count one smaller without a reload, and the list is read again", async () => {
    // The whole tree, because the claim is about two areas at once: the figure the Accounts item
    // carries (`NAV-R06`) and the list a member returns to (`NAV-R10`). The stubs answer one fewer
    // pair and a linked row once the press has been made, which is what a link does.
    let answered = 0;
    const api = stubApi({
      "GET /me": { body: VIEWER },
      "GET /accounts": { body: { accounts: [CHECKING, CARD] } },
      "GET /categories": { body: { categories: [] } },
      "GET /transfers/suggestions": () =>
        aPageOf([aPair("a-1", "a-2", 1)], { total_count: answered === 0 ? 214 : 213 }),
      // The second kind of pair is answered in full, so the figure the item carries is the transfers'
      // count plus nought and the claim stays about the transfers (`NAV-R06` counts both).
      "GET /paid-through/suggestions": aPageOfPurchases([], { pages: 0, total_count: 0 }),
      "POST /transfers/bulk": (call) => {
        answered += 1;
        const pressed = call.body as { action: string; pairs: unknown[] };
        return { body: { action: pressed.action, answered: pressed.pairs, refused: [] } };
      },
      "GET /transactions": () => ({
        body: {
          transactions: [{ ...ROW, transfer_link_id: answered === 0 ? null : "l-1" }],
          page: { number: 1, per_page: 20, rows: 1, pages: 1 },
          total_count: 1,
          month: MONTH,
        },
      }),
    });
    mount(shellRoutes, { at: "/accounts/review" });

    const items = await screen.findByRole("navigation", { name: "Accounts" });
    const review = within(items).getByRole("link", { name: /To review/ });
    await waitFor(() => {
      expect(within(review).getByText("214")).toBeDefined();
    });

    fireEvent.click(screen.getByRole("checkbox", { name: "Tick every pair on this page" }));
    fireEvent.click(screen.getByRole("button", { name: "Link 1" }));

    // The item's figure is one smaller, and nothing was reloaded to make it so.
    await waitFor(() => {
      expect(within(review).getByText("213")).toBeDefined();
    });

    // And the list is asked again when the member returns to it: the row that was drawn unlinked is
    // drawn as a transfer, because the read behind it was made after the link.
    fireEvent.click(
      within(screen.getByRole("navigation", { name: "Sections" })).getByRole("link", {
        name: "Transactions",
      }),
    );
    const row = (await screen.findByText("Whole Foods Market")).closest("tr") as HTMLElement;
    expect(within(row).getByText("Transfer")).toBeDefined();
    expect(callsTo(api.calls, "/transactions").length).toBeGreaterThan(0);
  });
});
describe("the purchases paid through a wallet, on the review page", () => {
  it("ACC-R76 offers a suggested purchase on one row, with the wallet marked, and each of its presses answers that pair alone", async () => {
    const api = theReview({
      "GET /accounts": { body: { accounts: [PAYPAL, CHECKING] } },
      "GET /paid-through/suggestions": aPageOfPurchases([aPurchase("a-1", 1)]),
      // The pair's own act, whichever press asked for it (`ACC-R77`, `ACC-R72`).
      "POST /paid-through/bulk": (call) => {
        const pressed = call.body as { action: string; pairs: unknown[] };
        return { body: { action: pressed.action, answered: pressed.pairs, refused: [] } };
      },
    });
    atTheReview();

    // A suggestion is a pair, so both ends are on the one row: the purchase, then the row that paid.
    expect(await screen.findByText("1 possible purchase paid through a wallet")).toBeDefined();
    const row = screen.getByText("COFFEE 1").closest("tr") as HTMLElement;
    expect(within(row).getByText("PAYPAL *INST XFER 1")).toBeDefined();

    // The purchase is in the wallet, and the wallet is marked by the drawn wallet with the word beside
    // it (`ACC-R02`, decision 2 of the mock sheet); the row that paid is named too, with its own date.
    expect(within(row).getByText("Wallet")).toBeDefined();
    expect(within(row).getByText("PayPal")).toBeDefined();
    expect(within(row).getByText("Everyday Checking")).toBeDefined();
    expect(row.textContent).toContain("8 Dec 2026");
    expect(row.textContent).toContain("7 Dec 2026");
    // Both ends carry the same amount, sign included: a paid-through pair is the same money twice
    // (`ACC-R72`), which is what tells it from a transfer's two opposite amounts.
    expect(within(row).getAllByText("-$25.00")).toHaveLength(2);

    fireEvent.click(within(row).getByRole("button", { name: "Link as paid through" }));
    await waitFor(() => {
      const [pressed] = callsTo(api.calls, "/paid-through/bulk");
      expect(pressed?.body).toEqual({
        action: "LINK",
        pairs: [{ transaction_a_id: "t-buy-1", transaction_b_id: "t-pay-1" }],
      });
    });

    const again = (await screen.findByText("COFFEE 1")).closest("tr") as HTMLElement;
    fireEvent.click(within(again).getByRole("button", { name: "Dismiss" }));
    await waitFor(() => {
      const [, pressed] = callsTo(api.calls, "/paid-through/bulk");
      expect(pressed?.body).toEqual({
        action: "DISMISS",
        pairs: [{ transaction_a_id: "t-buy-1", transaction_b_id: "t-pay-1" }],
      });
    });
    expect(await screen.findByText("Dismissed 1.")).toBeDefined();
  });

  it("ACC-R77 draws one page of purchases with its sizes, its ticks and its two presses", async () => {
    const api = theReview({
      "GET /accounts": { body: { accounts: [PAYPAL, CHECKING] } },
      "GET /paid-through/suggestions": aPageOfPurchases([aPurchase("a-1", 1)], {
        pages: 2,
        total_count: 45,
      }),
    });
    atTheReview();

    // One page of purchases, at the sizes the read takes and with the count over every page, and the
    // figure a read that names no size gets is the transfers' own twenty (`ACC-R57`, D40).
    expect(await screen.findByText("COFFEE 1")).toBeDefined();
    expect(screen.getByText("45 possible purchases paid through a wallet")).toBeDefined();
    expect(callsTo(api.calls, "/paid-through/suggestions")[0]?.query.get("per_page")).toBe("20");
    expect(callsTo(api.calls, "/paid-through/suggestions")[0]?.query.get("page")).toBeNull();

    const pager = (): HTMLElement =>
      screen.getByRole("group", { name: "The purchases, page by page" });
    expect(within(pager()).getByText("Page 1 of 2 · 1 rows of 45")).toBeDefined();

    // A tick a row, the heading's own select-all, and the two presses over what is ticked.
    const row = screen.getByText("COFFEE 1").closest("tr") as HTMLElement;
    expect(
      within(row).getByRole("checkbox", { name: "Tick the pair across PayPal and Everyday Checking" }),
    ).toBeDefined();
    expect(within(pager()).getByLabelText("Rows per page")).toBeDefined();
    const theTable = pager().closest("section") as HTMLElement;
    expect(
      within(theTable).getByRole("checkbox", { name: "Tick every pair on this page" }),
    ).toBeDefined();
    expect(within(theTable).getByRole("button", { name: "Link 0" })).toBeDefined();
    expect(within(theTable).getByRole("button", { name: "Dismiss 0" })).toBeDefined();

    // The row's own two presses are icons carrying their words (`SPD-R37`), and the link is this
    // kind's own act rather than the transfers'.
    for (const act of ["Link as paid through", "Dismiss"]) {
      expect(within(row).getByLabelText(act).getAttribute("title")).toBe(act);
    }
  });

  it("ACC-R77 links the purchases that were ticked, in one press, and walks the pages", async () => {
    const api = theReview({
      "GET /accounts": { body: { accounts: [PAYPAL, CHECKING, CARD] } },
      "GET /paid-through/suggestions": (call) =>
        aPageOfPurchases([aPurchase("a-1", 1), aPurchase("a-2", 2)], {
          number: Number(call.query.get("page") ?? 1),
          pages: 3,
          total_count: 120,
        }),
      "POST /paid-through/bulk": (call) => {
        const pressed = call.body as { action: string; pairs: unknown[] };
        return { body: { action: pressed.action, answered: pressed.pairs, refused: [] } };
      },
    });
    atTheReview();
    await screen.findByText("COFFEE 1");

    const pager = (): HTMLElement =>
      screen.getByRole("group", { name: "The purchases, page by page" });
    fireEvent.click(within(pager()).getByRole("button", { name: "Next" }));
    expect(await screen.findByText("Page 2 of 3 · 2 rows of 120")).toBeDefined();
    fireEvent.click(within(pager()).getByRole("button", { name: "First" }));
    expect(await screen.findByText("Page 1 of 3 · 2 rows of 120")).toBeDefined();

    const theTable = pager().closest("section") as HTMLElement;
    expect(within(theTable).getByText("0 selected")).toBeDefined();
    fireEvent.click(within(theTable).getByRole("checkbox", { name: "Tick every pair on this page" }));
    expect(within(theTable).getByText("2 selected")).toBeDefined();

    fireEvent.click(within(theTable).getByRole("button", { name: "Link 2" }));
    await waitFor(() => {
      const [pressed] = callsTo(api.calls, "/paid-through/bulk");
      expect(pressed?.body).toEqual({
        action: "LINK",
        pairs: [
          { transaction_a_id: "t-buy-1", transaction_b_id: "t-pay-1" },
          { transaction_a_id: "t-buy-2", transaction_b_id: "t-pay-2" },
        ],
      });
    });
    expect(await screen.findByText("Linked 2.")).toBeDefined();
  });

  it("ACC-S82 names the refused purchase in its own row and leaves the answered ones standing", async () => {
    theReview({
      "GET /accounts": { body: { accounts: [PAYPAL, CHECKING, CARD] } },
      "GET /paid-through/suggestions": aPageOfPurchases([aPurchase("a-1", 1), aPurchase("a-2", 2)]),
      "POST /paid-through/bulk": {
        body: {
          action: "LINK",
          answered: [{ transaction_a_id: "t-buy-1", transaction_b_id: "t-pay-1" }],
          refused: [
            {
              transaction_a_id: "t-buy-2",
              transaction_b_id: "t-pay-2",
              code: "transaction_already_linked",
              message: "The row that paid is already linked to another transaction.",
            },
          ],
        },
      },
    });
    atTheReview();
    await screen.findByText("COFFEE 1");

    const theTable = screen
      .getByRole("group", { name: "The purchases, page by page" })
      .closest("section") as HTMLElement;
    fireEvent.click(within(theTable).getByRole("checkbox", { name: "Tick every pair on this page" }));
    fireEvent.click(within(theTable).getByRole("button", { name: "Link 2" }));

    // The press says what it did and what it could not, and the refused row says why — `ACC-R58`'s
    // words, which `ACC-R77` gives this table too.
    expect(await screen.findByText("Linked 1. 1 could not be linked.")).toBeDefined();
    const refused = screen.getByText("COFFEE 2").closest("tr") as HTMLElement;
    expect(
      within(refused).getByText("The row that paid is already linked to another transaction."),
    ).toBeDefined();
    const linked = screen.getByText("COFFEE 1").closest("tr") as HTMLElement;
    expect(within(linked).queryByText(/already linked to another/)).toBeNull();
    // And the refused pair keeps its tick, because its answer is still the member's to make.
    expect(
      (
        within(refused).getByRole("checkbox", {
          name: /^Tick the pair across/,
        }) as HTMLInputElement
      ).checked,
    ).toBe(true);
  });

  it("NAV-R09 shows a Viewer both tables, and gives them nothing to answer", async () => {
    const api = theReview({
      "GET /me": { body: { ...VIEWER, member: { ...SAM, role: "VIEWER" } } },
      "GET /accounts": { body: { accounts: [PAYPAL, CHECKING] } },
      "GET /paid-through/suggestions": aPageOfPurchases([aPurchase("a-1", 1)], { total_count: 7 }),
    });
    atTheReview();

    // The purchases and their count are drawn (`ACC-R13`, `NAV-R09`)…
    expect(await screen.findByText("COFFEE 1")).toBeDefined();
    expect(screen.getByText("7 possible purchases paid through a wallet")).toBeDefined();
    // …and there is no tick column and no press for a Viewer to make.
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.queryByRole("button", { name: "Link as paid through" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Link \d/ })).toBeNull();
    expect(callsTo(api.calls, "/paid-through/bulk")).toHaveLength(0);
  });

  it("says so when there is nothing left to answer in the second table", async () => {
    theReview();
    atTheReview();

    // An empty queue is not an empty table: it says which it is, in this table's own words.
    expect(await screen.findByText("No purchases to review")).toBeDefined();
  });

  it("SPD-R27 says which failure it was when the purchases could not be read, and the transfers still work", async () => {
    theReview({
      "GET /accounts": { body: { accounts: [CHECKING, CARD] } },
      "GET /transfers/suggestions": aPageOf([aPair("a-1", "a-2", 1)]),
      "GET /paid-through/suggestions": {
        status: 500,
        body: {
          error: {
            code: "internal_error",
            message: "The purchases paid through a wallet were not answered.",
          },
        },
      },
    });
    atTheReview();

    // The failure is the second table's own: it is named, in the answer's own words, and the
    // transfers' table above it is still drawn (`SPD-R25`, `SPD-R27`).
    expect(
      await screen.findByText("The purchases paid through a wallet could not be read"),
    ).toBeDefined();
    expect(screen.getByText("The purchases paid through a wallet were not answered.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
    expect(screen.getByText("MONEY OUT 1")).toBeDefined();
  });

  it("NAV-S14 carries the count of both kinds on the item, and titles each table with its own", async () => {
    // The whole tree, because the claim is about the area and the page at once: the figure the To
    // review item carries (`NAV-R06`) and the two tables' own titles (`NAV-R08`).
    const api = stubApi({
      "GET /me": { body: VIEWER },
      "GET /accounts": { body: { accounts: [PAYPAL, CHECKING, CARD] } },
      "GET /categories": { body: { categories: [] } },
      "GET /transfers/suggestions": aPageOf([aPair("a-1", "a-2", 1)], { total_count: 214 }),
      "GET /paid-through/suggestions": aPageOfPurchases(
        [aPurchase("a-1", 1), aPurchase("a-2", 2), aPurchase("a-1", 3)],
        { total_count: 3 },
      ),
      "GET /transactions": {
        body: {
          transactions: [ROW],
          page: { number: 1, per_page: 20, rows: 1, pages: 1 },
          total_count: 1,
          month: MONTH,
        },
      },
    });
    mount(shellRoutes, { at: "/accounts/review" });

    // The item's figure is every pair of either kind, which is the two totals added (`NAV-R06`).
    const items = await screen.findByRole("navigation", { name: "Accounts" });
    await waitFor(() => {
      expect(within(items).getByText("217")).toBeDefined();
    });

    // And each table is titled with its own count, the transfers first (`NAV-R08`).
    expect(await screen.findByText("214 possible transfers")).toBeDefined();
    expect(screen.getByText("3 possible purchases paid through a wallet")).toBeDefined();
    expect(callsTo(api.calls, "/paid-through/suggestions").length).toBeGreaterThan(0);
  });
});

