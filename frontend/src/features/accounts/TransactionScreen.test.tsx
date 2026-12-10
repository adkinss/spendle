/**
 * Adding a transaction, and editing one: `ACC-R19`, `ACC-R21`, `ACC-R22` and `ACC-R26`.
 *
 * Both are one screen because they are one form — the mock's `add-transaction.html` draws them
 * together — and the difference between them is `ACC-R21`: a row a file gave shows its date, its
 * amount and its description as facts, and a row of any origin offers its category, its payee, its
 * note and its flag as the member's own (`ACC-R22`).
 */
import { fireEvent, screen, waitFor } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { TransactionScreen } from "./TransactionScreen";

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
  balance: null,
};

const MANUAL_ROW = {
  id: "t-1",
  account_id: "a-1",
  posted_date: "2026-11-29",
  amount_minor: -4500,
  description: "Northfield Coffee Roasters",
  payee: "Coffee Co",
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

const IMPORTED_ROW = {
  ...MANUAL_ROW,
  id: "t-4",
  description: "SQ *HARBOUR CYCLE",
  amount_minor: -8900,
  posted_date: "2026-11-26",
  payee: null,
  category_id: null,
  origin: "IMPORT",
  source_id: "202611260041",
  import_file_name: "northfield-nov-2026.csv",
};

/**
 * Two of the household's own categories, as `CAT-R01`'s read answers them (`GET /categories`).
 *
 * The picker offers this list and nothing else, so the ids these tests choose are read from here. The
 * placeholder set the screen used to carry had ids no household ever had — which is exactly how a
 * chosen category and a stored one drifted apart, and why the list drew a uuid where a name belonged.
 */
const GROCERIES = {
  id: "2b41f0e8-5c7a-4d92-8e13-9f0a1b2c3d04",
  name: "Groceries",
  kind: "EXPENSE",
  color: "chart-3",
  created_at: "2026-11-29T12:00:00+00:00",
};
const SHOPPING = {
  id: "2b41f0e8-5c7a-4d92-8e13-9f0a1b2c3d05",
  name: "Shopping",
  kind: "EXPENSE",
  color: "chart-5",
  created_at: "2026-11-29T12:00:00+00:00",
};

function theScreen(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /accounts": { body: { accounts: [CHECKING] } },
    "GET /transactions/t-1": { body: { transaction: MANUAL_ROW } },
    "GET /transactions/t-4": { body: { transaction: IMPORTED_ROW } },
    "GET /categories": { body: { categories: [GROCERIES, SHOPPING] } },
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("adding a transaction", () => {
  it("ACC-R19 enters the transaction the form was filled in with", async () => {
    const api = theScreen({
      "POST /accounts/a-1/transactions": {
        status: 201,
        body: { transaction: MANUAL_ROW },
      },
    });
    mountScreen(<TransactionScreen />, { route: "/transactions/new", at: "/transactions/new" });

    // The account list is a read of its own, so the option has to be there before it can be chosen.
    await screen.findByRole("option", { name: "Everyday Checking" });
    fireEvent.change(screen.getByLabelText("Account"), { target: { value: "a-1" } });
    fireEvent.change(screen.getByLabelText("Posted date"), {
      target: { value: "2026-11-29" },
    });
    fireEvent.change(screen.getByLabelText("Amount"), { target: { value: "-45.00" } });
    fireEvent.change(screen.getByLabelText("Description"), {
      target: { value: "Northfield Coffee Roasters" },
    });
    fireEvent.change(screen.getByLabelText("Payee (optional)"), {
      target: { value: "Coffee Co" },
    });
    fireEvent.change(screen.getByLabelText("Note (optional)"), {
      target: { value: "beans for the office" },
    });
    fireEvent.change(screen.getByLabelText("Category (optional)"), {
      target: { value: GROCERIES.id },
    });
    fireEvent.click(screen.getByLabelText(/Leave out of reports/));
    fireEvent.click(screen.getByRole("button", { name: "Add the transaction" }));

    await waitFor(() => {
      const [made] = callsTo(api.calls, "/accounts/a-1/transactions");
      expect(made?.body).toEqual({
        posted_date: "2026-11-29",
        amount: "-45.00",
        description: "Northfield Coffee Roasters",
        payee: "Coffee Co",
        note: "beans for the office",
        category_id: GROCERIES.id,
        excluded_from_reports: true,
      });
    });
  });

  it("ACC-R26 shows the API's refusal of a zero amount under the amount field", async () => {
    theScreen({
      "POST /accounts/a-1/transactions": {
        status: 422,
        body: {
          error: {
            code: "zero_transaction_amount",
            message: "An amount of zero is not a transaction.",
            field: "amount",
          },
        },
      },
    });
    mountScreen(<TransactionScreen />, { route: "/transactions/new", at: "/transactions/new" });

    await screen.findByRole("option", { name: "Everyday Checking" });
    fireEvent.change(screen.getByLabelText("Account"), { target: { value: "a-1" } });
    fireEvent.change(screen.getByLabelText("Amount"), { target: { value: "0.00" } });
    fireEvent.change(screen.getByLabelText("Description"), { target: { value: "Nothing at all" } });
    fireEvent.click(screen.getByRole("button", { name: "Add the transaction" }));

    expect(await screen.findByText("An amount of zero is not a transaction.")).toBeDefined();
  });
});

describe("editing a transaction", () => {
  it("ACC-R21 shows a file's date, amount and description as facts and not as controls", async () => {
    theScreen();
    mountScreen(<TransactionScreen />, {
      route: "/transactions/:transactionId/edit",
      at: "/transactions/t-4/edit",
    });

    expect(await screen.findByText(/SQ \*HARBOUR CYCLE/)).toBeDefined();
    expect(screen.getByText(/from northfield-nov-2026.csv/)).toBeDefined();
    expect(screen.getByText("-$89.00")).toBeDefined();
    // The three the source gave are drawn, and none of them is a control (`ACC-R21`).
    expect(screen.queryByLabelText("Posted date")).toBeNull();
    expect(screen.queryByLabelText("Amount")).toBeNull();
    expect(screen.queryByLabelText("Description")).toBeNull();
    // The member's own four are controls on a row of any origin (`ACC-R22`).
    expect(screen.getByLabelText("Payee (optional)")).toBeDefined();
    expect(screen.getByLabelText("Note (optional)")).toBeDefined();
    expect(screen.getByLabelText("Category (optional)")).toBeDefined();
    expect(screen.getByLabelText(/Leave out of reports/)).toBeDefined();
  });

  it("ACC-R22 changes the member's own fields on a row a file gave, and none of the file's", async () => {
    const api = theScreen({
      "PATCH /transactions/t-4": {
        body: { transaction: { ...IMPORTED_ROW, payee: "Harbour Cycle", category_id: "shopping" } },
      },
    });
    mountScreen(<TransactionScreen />, {
      route: "/transactions/:transactionId/edit",
      at: "/transactions/t-4/edit",
    });

    fireEvent.change(await screen.findByLabelText("Payee (optional)"), {
      target: { value: "Harbour Cycle" },
    });
    fireEvent.change(screen.getByLabelText("Category (optional)"), {
      target: { value: SHOPPING.id },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => {
      const [changed] = callsTo(api.calls, "/transactions/t-4").filter(
        (call) => call.method === "PATCH",
      );
      expect(changed?.body).toEqual({
        payee: "Harbour Cycle",
        note: null,
        category_id: SHOPPING.id,
        excluded_from_reports: false,
      });
    });
  });
});
