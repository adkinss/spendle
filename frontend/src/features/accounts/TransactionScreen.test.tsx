/**
 * Adding a transaction, and editing one: `ACC-R19`, `ACC-R21`, `ACC-R22` and `ACC-R26`.
 *
 * Both are one screen because they are one form — the mock's `add-transaction.html` draws them
 * together — and the difference between them is `ACC-R21`: a row a file gave shows its date, its
 * amount and its description as facts, and a row of any origin offers its category, its payee, its
 * note and its flag as the member's own (`ACC-R22`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mount, mountScreen } from "../../test/mount";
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

/**
 * `TAG-R04`, `TAG-R09`: the pills and the picker of the row the editor opens, as the API answers them.
 *
 * The row is counted in `groceries`, a category the household's own list does not hold, and carries
 * the global tag Horse and the Groceries tag Takeout — which is the state the confirmation of
 * `ACC-R69` is about: changing the category to Shopping takes Takeout off.
 */
const HORSE = { id: "tg-horse", name: "Horse", color: "chart-3" };
const STREAMING = { id: "tg-streaming", name: "Streaming", color: "chart-2" };
const TAKEOUT = { id: "tg-takeout", name: "Takeout", color: "chart-6" };

function theScreen(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /accounts": { body: { accounts: [CHECKING] } },
    "GET /transactions/t-1": { body: { transaction: MANUAL_ROW } },
    "GET /transactions/t-4": { body: { transaction: IMPORTED_ROW } },
    "GET /transactions/t-1/tags": {
      body: {
        transaction_id: "t-1",
        tags: [HORSE, TAKEOUT],
        addable: [STREAMING],
        coming_off: [],
      },
    },
    "GET /transactions/t-4/tags": {
      body: { transaction_id: "t-4", tags: [], addable: [HORSE], coming_off: [] },
    },
    "GET /categories": { body: { categories: [GROCERIES, SHOPPING] } },
    ...routes,
  });
}

/**
 * Whether one thing stands before another in the page, which is the order the editor draws them in.
 *
 * `compareDocumentPosition` is a bitmask and says `undefined` for nothing at all, so the question is
 * asked once here rather than at every call site — and a thing that is not there is not before
 * anything, which is what a layout test wants to hear.
 */
function comesBefore(earlier: HTMLElement | null, later: HTMLElement): boolean {
  const position = earlier?.compareDocumentPosition(later) ?? 0;
  return (position & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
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

  it("ACC-R21 ACC-R22 draws the bank's sentence under the three facts and above the member's fields", async () => {
    theScreen();
    mountScreen(<TransactionScreen />, {
      route: "/transactions/:transactionId/edit",
      at: "/transactions/t-4/edit",
    });

    // The words are D60's, spelled here rather than read out of the screen's own constant, so a change
    // to them fails this test instead of following it (`PLAN.md`, `docs/mocks/phase-16-tags/`).
    const sentence = await screen.findByText(
      "Your bank gives the posted date, the amount and the description, and you cannot change them. " +
        "You give the information below, and a later import or sync will not overwrite it. " +
        "A transaction can carry several tags.",
    );
    // It stands under the three facts a file gave and above the member's own fields, and it is the
    // form's own row rather than a piece of either column.
    expect(comesBefore(screen.getByText("Posted date").closest("dl"), sentence)).toBe(true);
    const payeeField = screen.getByLabelText("Payee (optional)");
    const left = payeeField.parentElement?.parentElement;
    expect(comesBefore(sentence, payeeField)).toBe(true);
    expect(left?.contains(sentence)).toBe(false);
    expect(sentence.parentElement?.parentElement).toBe(left?.parentElement);
    expect(left?.parentElement?.tagName).toBe("FORM");
    // The sentence that stood below the Save button is gone with them.
    expect(screen.queryByText(/come from the bank and cannot be changed/)).toBeNull();
  });

  it("ACC-R22 draws no bank sentence on a manual row, whose three facts are the member's own", async () => {
    theScreen();
    mountScreen(<TransactionScreen />, {
      route: "/transactions/:transactionId/edit",
      at: "/transactions/t-1/edit",
    });

    expect(await screen.findByText("Takeout")).toBeDefined();
    // Nothing claims a bank gave facts the member typed themselves, so the sentence is not drawn —
    // and the calendar's own sentence keeps its place under the Save button.
    expect(screen.queryByText(/Your bank gives/)).toBeNull();
    expect(screen.getByText(/the household's own calendar day/)).toBeDefined();
  });

  it("ACC-R22 draws no bank sentence on the add form, which has no bank's facts", async () => {
    theScreen();
    mountScreen(<TransactionScreen />, { route: "/transactions/new", at: "/transactions/new" });

    await screen.findByRole("option", { name: "Everyday Checking" });
    expect(screen.queryByText(/Your bank gives/)).toBeNull();
  });

  it("ACC-R23 says what leaving a row out of reports does, in Spendle's own voice", async () => {
    theScreen();
    mountScreen(<TransactionScreen />, { route: "/transactions/new", at: "/transactions/new" });

    await screen.findByRole("option", { name: "Everyday Checking" });
    // `D61` of `PLAN.md`: the row stays in the list and Spendle does the leaving out, so the sentence
    // carries no passive — and it is drawn on the add form and on the editor alike.
    expect(
      screen.getByText(
        "It stays in the account's list and balance, and Spendle leaves it out of every income, spending and forecast figure.",
      ),
    ).toBeDefined();
  });

  it("ACC-R67 TAG-R09 draws no explanation of what a tag is under the Save button", async () => {
    theScreen();
    mountScreen(<TransactionScreen />, {
      route: "/transactions/:transactionId/edit",
      at: "/transactions/t-1/edit",
    });

    // The editor is drawn, so the absences below are the screen's own and not a screen that failed.
    expect(await screen.findByText("Takeout")).toBeDefined();
    expect(screen.getByRole("button", { name: "Save" })).toBeDefined();

    // What a tag is, that a transaction carries many of them, and that no figure is made from one are
    // the Tags screen's words, where a tag is made; the picker's own hint and the pills say what this
    // page needs (`PLAN.md` D60.3, `docs/mocks/phase-16-tags/transaction-edit.html`).
    expect(screen.queryByText(/A tag is a word/)).toBeNull();
    expect(screen.queryByText(/No figure is made from a tag/)).toBeNull();
    // And what this page does need is still drawn: the picker, its own hint, and its control.
    expect(screen.getByLabelText("Tags (optional)")).toBeDefined();
    expect(screen.getByText(/Add Tag is not available until you choose a tag/)).toBeDefined();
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

  it("ACC-R67 TAG-R13 draws the editor as two columns, with the note and the tags on the right", async () => {
    theScreen();
    mountScreen(<TransactionScreen />, {
      route: "/transactions/:transactionId/edit",
      at: "/transactions/t-1/edit",
    });

    // `TAG-R04`: the pills are the row's own tags, each its name and its colour together.
    expect(await screen.findByText("Takeout")).toBeDefined();

    // The editor is two stacks (`013-tags-a-name-may-hold-spaces.md` §4), and they are the form's own
    // children: the left one first, the right one beside it.
    const payeeField = screen.getByLabelText("Payee (optional)").parentElement;
    const left = payeeField?.parentElement;
    const noteField = screen.getByLabelText("Note (optional)").parentElement;
    const right = noteField?.parentElement;
    expect(left?.parentElement).toBe(right?.parentElement);
    expect(left?.parentElement?.tagName).toBe("FORM");
    expect(left?.nextElementSibling).toBe(right);

    // The left column is the payee, the category and the flag — so *Leave out of reports* is directly
    // below the category, whatever stands beside it.
    expect(left?.contains(screen.getByLabelText("Category (optional)"))).toBe(true);
    expect(left?.contains(screen.getByLabelText(/Leave out of reports/))).toBe(true);
    expect(left?.contains(screen.getByLabelText("Note (optional)"))).toBe(false);
    expect(left?.contains(screen.getByText("Assigned Tags"))).toBe(false);

    // The right column is the note, then the picker, then the pills, in that order.
    const picker = screen.getByLabelText("Tags (optional)");
    expect(right?.contains(picker)).toBe(true);
    expect(right?.contains(screen.getByText("Assigned Tags"))).toBe(true);
    expect(comesBefore(noteField, picker)).toBe(true);
    expect(comesBefore(picker, screen.getByRole("list", { name: "Assigned Tags" }))).toBe(true);
    expect(screen.getByRole("button", { name: "Add Tag" })).toBeDefined();
  });

  it("ACC-R69 TAG-R15 asks first when the new category takes a tag off, and names the tag", async () => {
    const api = theScreen({
      "GET /transactions/t-1/tags": (call) => ({
        body: {
          transaction_id: "t-1",
          tags: [HORSE, TAKEOUT],
          addable: [STREAMING],
          coming_off: call.query.get("category_id") === SHOPPING.id ? [TAKEOUT] : [],
        },
      }),
      "PATCH /transactions/t-1": {
        body: { transaction: { ...MANUAL_ROW, category_id: SHOPPING.id } },
      },
    });
    mountScreen(<TransactionScreen />, {
      route: "/transactions/:transactionId/edit",
      at: "/transactions/t-1/edit",
    });

    await screen.findByText("Takeout");
    fireEvent.change(screen.getByLabelText("Category (optional)"), {
      target: { value: SHOPPING.id },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Change the category to Shopping?")).toBeDefined();
    expect(within(dialog).getByText("Tags that will come off")).toBeDefined();
    expect(within(dialog).getByText("Takeout")).toBeDefined();
    // `TAG-S19`: nothing has changed yet, so the act is not sent until the member confirms it.
    expect(
      callsTo(api.calls, "/transactions/t-1").filter((one) => one.method === "PATCH"),
    ).toHaveLength(0);

    fireEvent.click(
      within(dialog).getByRole("button", { name: "Change the category and remove 1 tag" }),
    );
    await waitFor(() => {
      const [changed] = callsTo(api.calls, "/transactions/t-1").filter(
        (one) => one.method === "PATCH",
      );
      expect(changed?.body).toEqual({
        payee: "Coffee Co",
        note: null,
        category_id: SHOPPING.id,
        excluded_from_reports: false,
      });
    });
  });

  it("ACC-R67 TAG-R10 shows a Viewer the pills and no control that changes them", async () => {
    theScreen({ "GET /me": { body: { ...VIEWER, member: { ...SAM, role: "VIEWER" } } } });
    mountScreen(<TransactionScreen />, {
      route: "/transactions/:transactionId/edit",
      at: "/transactions/t-1/edit",
    });

    expect(await screen.findByText("Takeout")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Add Tag" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Remove the tag Takeout" })).toBeNull();
  });

  it("returns to the queue the editor was opened from, on the page it was reading", async () => {
    theScreen({ "PATCH /transactions/t-1": { body: { transaction: MANUAL_ROW } } });
    // `transactions-review.html`: *Save returns you to this queue, on this page.*
    mount(
      [
        { path: "/transactions/:transactionId/edit", element: <TransactionScreen /> },
        { path: "/transactions/review", element: <span>The queue</span> },
        { path: "/transactions", element: <span>The list</span> },
      ],
      { at: "/transactions/t-1/edit?from=%2Ftransactions%2Freview%3Fpage%3D2" },
    );

    await screen.findByText("Takeout");
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByText("The queue")).toBeDefined();
  });

  it("returns to the transactions list when it was not opened from the queue", async () => {
    theScreen({ "PATCH /transactions/t-1": { body: { transaction: MANUAL_ROW } } });
    mount(
      [
        { path: "/transactions/:transactionId/edit", element: <TransactionScreen /> },
        { path: "/transactions/review", element: <span>The queue</span> },
        { path: "/transactions", element: <span>The list</span> },
      ],
      { at: "/transactions/t-1/edit" },
    );

    await screen.findByText("Takeout");
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByText("The list")).toBeDefined();
  });
});
