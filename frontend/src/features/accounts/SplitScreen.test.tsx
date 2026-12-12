/**
 * The split editor: one amount divided into parts that add up to it exactly.
 *
 * `ACC-R31` is the shape of a split, `ACC-R32` is the sum, `ACC-R33` is the category and the parts
 * being exclusive, and `ACC-R34` is what makes the editor work on a row of any origin. The mock's
 * tenth decision is why the remainder is a figure on the screen and becomes the refusal: a member
 * cannot check the sum in their head, so the screen does it for them.
 */
import { fireEvent, screen, waitFor } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { SplitScreen } from "./SplitScreen";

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

const ROW = {
  id: "t-3",
  account_id: "a-1",
  posted_date: "2026-11-20",
  amount_minor: -4120,
  description: "Northfield Coffee Roasters",
  payee: null,
  note: null,
  category_id: null,
  origin: "MANUAL",
  source_id: null,
  fingerprint: null,
  excluded_from_reports: false,
  created_at: "2026-11-20T09:04:00+00:00",
  deleted_at: null,
  transfer_link_id: null,
  import_file_name: null,
  imported_by_member_id: null,
};

/**
 * Two of the household's own categories, as `CAT-R01`'s read answers them (`GET /categories`).
 *
 * Each part is set to one of these, and the picker offers this list and nothing else. The placeholder
 * set the editor used to carry had ids no household ever had.
 */
const GROCERIES = {
  id: "2b41f0e8-5c7a-4d92-8e13-9f0a1b2c3d04",
  name: "Groceries",
  kind: "EXPENSE",
  color: "chart-3",
  created_at: "2026-11-29T12:00:00+00:00",
};
const DINING = {
  id: "2b41f0e8-5c7a-4d92-8e13-9f0a1b2c3d06",
  name: "Dining",
  kind: "EXPENSE",
  color: "chart-4",
  created_at: "2026-11-29T12:00:00+00:00",
};

const PARTS = [
  { id: "s-1", transaction_id: "t-3", category_id: GROCERIES.id, amount_minor: -2400 },
  { id: "s-2", transaction_id: "t-3", category_id: DINING.id, amount_minor: -1720 },
];

/** `TAG-R04`: the two tags `split.html` draws on this row, a global one and one of the category's. */
const HORSE = { id: "tg-horse", name: "Horse", color: "chart-3" };
const TAKEOUT = { id: "tg-takeout", name: "Takeout", color: "chart-6" };

function theEditor(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /accounts": { body: { accounts: [] } },
    "GET /transactions/t-3": { body: { transaction: ROW } },
    "GET /transactions/t-3/splits": { body: { transaction_id: "t-3", parts: PARTS } },
    // `TAG-R16`: the split clears the category, so a tag tied to one comes off with it and the read
    // is the state the act leaves behind — the row with no category at all.
    "GET /transactions/t-3/tags": {
      body: {
        transaction_id: "t-3",
        tags: [HORSE, TAKEOUT],
        addable: [],
        coming_off: [TAKEOUT],
      },
    },
    "GET /categories": { body: { categories: [GROCERIES, DINING] } },
    ...routes,
  });
}

function atTheEditor(): ReturnType<typeof mountScreen> {
  return mountScreen(<SplitScreen />, {
    route: "/transactions/:transactionId/split",
    at: "/transactions/t-3/split",
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the split editor", () => {
  it("ACC-R32 sends the parts a member set, and nothing until they add up", async () => {
    const api = theEditor({
      "PUT /transactions/t-3/splits": {
        status: 201,
        body: {
          transaction: { ...ROW, category_id: null },
          splits: { transaction_id: "t-3", parts: PARTS },
        },
      },
    });
    atTheEditor();

    // The parts the row already carries are the editor's starting point, and they add up.
    expect(await screen.findByLabelText("Amount of part 1")).toBeDefined();
    expect((screen.getByLabelText("Amount of part 1") as HTMLInputElement).value).toBe("-24.00");
    expect(screen.getByText("$0.00")).toBeDefined();

    // A part one minor unit out is refused, and the remainder is what says so (`ACC-R32`).
    fireEvent.change(screen.getByLabelText("Amount of part 2"), { target: { value: "-17.19" } });
    expect(screen.getByText("-$0.01")).toBeDefined();
    expect(screen.getByText("The parts do not add up to the transaction")).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Save the split" }));
    expect(callsTo(api.calls, "/transactions/t-3/splits").filter((c) => c.method === "PUT").length).toBe(0);

    fireEvent.change(screen.getByLabelText("Amount of part 2"), { target: { value: "-17.20" } });
    fireEvent.click(screen.getByRole("button", { name: "Save the split" }));

    await waitFor(() => {
      const [saved] = callsTo(api.calls, "/transactions/t-3/splits").filter(
        (call) => call.method === "PUT",
      );
      expect(saved?.method).toBe("PUT");
      expect(saved?.body).toEqual({
        parts: [
          { category_id: GROCERIES.id, amount: "-24.00" },
          { category_id: DINING.id, amount: "-17.20" },
        ],
      });
    });
  });

  it("ACC-R31 refuses a part of zero where it was entered, and a 21st part", async () => {
    theEditor();
    atTheEditor();
    await screen.findByLabelText("Amount of part 1");

    fireEvent.change(screen.getByLabelText("Amount of part 1"), { target: { value: "0.00" } });
    expect(screen.getByText("Each part needs an amount that is not zero.")).toBeDefined();

    for (let clicked = 0; clicked < 19; clicked += 1) {
      fireEvent.click(screen.getByRole("button", { name: "Add a part" }));
    }
    expect(screen.getByText("A split holds at most 20 parts")).toBeDefined();
    expect(screen.queryByLabelText("Amount of part 21")).toBeNull();
  });

  it("ACC-R32 says how the parts must agree, and who refuses a split that is out", async () => {
    theEditor();
    atTheEditor();
    await screen.findByLabelText("Amount of part 1");

    // `D61` of `PLAN.md`: the sentence the drawing carries, in the app's own words — the passive *a
    // part that is a minor unit out is refused* became *Spendle refuses a split that is out by even
    // the smallest amount*, and the full stop the note was missing is back.
    expect(
      screen.getByText(
        /The parts must add up to the transaction exactly\. Spendle refuses a split that is out by even the smallest amount\./,
      ),
    ).toBeDefined();
  });

  it("ACC-R34 ACC-R33 divides a row a file gave, and offers every part as the member's own", async () => {
    const imported = { ...ROW, origin: "IMPORT", source_id: "202611200009" };
    const api = theEditor({
      "GET /transactions/t-3": { body: { transaction: imported } },
      "GET /transactions/t-3/splits": { body: { transaction_id: "t-3", parts: [] } },
      "PUT /transactions/t-3/splits": {
        status: 201,
        body: {
          transaction: { ...imported, category_id: null },
          splits: { transaction_id: "t-3", parts: PARTS },
        },
      },
    });
    atTheEditor();

    // Two parts at least (`ACC-R31`), and both are editable on a row a file gave (`ACC-R34`).
    expect(await screen.findByLabelText("Category of part 1")).toBeDefined();
    expect(screen.getByLabelText("Category of part 2")).toBeDefined();

    fireEvent.change(screen.getByLabelText("Category of part 1"), {
      target: { value: GROCERIES.id },
    });
    fireEvent.change(screen.getByLabelText("Amount of part 1"), { target: { value: "-24.00" } });
    fireEvent.change(screen.getByLabelText("Category of part 2"), {
      target: { value: DINING.id },
    });
    fireEvent.change(screen.getByLabelText("Amount of part 2"), { target: { value: "-17.20" } });
    fireEvent.click(screen.getByRole("button", { name: "Save the split" }));

    await waitFor(() => {
      const [saved] = callsTo(api.calls, "/transactions/t-3/splits").filter(
        (call) => call.method === "PUT",
      );
      expect(saved?.body).toEqual({
        parts: [
          { category_id: GROCERIES.id, amount: "-24.00" },
          { category_id: DINING.id, amount: "-17.20" },
        ],
      });
    });
  });

  it("TAG-R16 ACC-R70 names the tags that stay, and says what the split does with the others", async () => {
    const api = theEditor();
    atTheEditor();

    // `TAG-R16`: a split clears the category, so a tag of that category comes off in the same act and
    // the list is the tags that stay. `TAG-R04`: each is its name and its colour together.
    expect(await screen.findByText("Horse")).toBeDefined();
    expect(screen.queryByText("Takeout")).toBeNull();
    expect(screen.getByText(/A split clears the category of the transaction\./)).toBeDefined();
    expect(screen.getByText(/The other tags stay\. Spendle keeps the tag itself\./)).toBeDefined();
    // A tag that stays is removable here too (`TAG-R10`), and the removal asks first (`TAG-R14`).
    expect(screen.getByRole("button", { name: "Remove the tag Horse" })).toBeDefined();
    // The read is the state the act leaves behind: the row with no category at all (`TAG-R13`).
    const [read] = callsTo(api.calls, "/transactions/t-3/tags");
    expect(read?.query.get("category_id")).toBe("none");
  });
});
