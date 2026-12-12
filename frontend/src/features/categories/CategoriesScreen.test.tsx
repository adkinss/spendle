/**
 * Settings → Categories, the set: what it draws, the four acts on a category, and the three states.
 *
 * Named after the requirements it exercises, like the accounts and members screens, because `004`'s
 * scenarios are named by the backend's own tests. `docs/mocks/phase-04-categories/categories.html` is
 * the reference for what it looks like; its decisions this file holds are that a category is a colour
 * *and* a name everywhere (`SPD-R34`), that the kind is a fact rather than a control (`CAT-R07`), and
 * that a delete's refusal is drawn beside the form that caused it (`CAT-R09`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { CategoriesScreen } from "./CategoriesScreen";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
};
const VIV = { ...SAM, id: "m-3", login_name: "viv", display_name: "Viv Okafor", role: "VIEWER" };

function viewer(member: typeof SAM) {
  return {
    household: {
      id: "h-1",
      name: "The Smiths",
      currency: "USD",
      time_zone: "UTC",
      created_at: "2026-11-29T12:00:00+00:00",
    },
    member,
    time_zone: "UTC",
  };
}

const SALARY = {
  id: "c-salary",
  name: "Salary",
  kind: "INCOME",
  color: "chart-1",
  created_at: "2026-10-01T12:00:00+00:00",
};

const GROCERIES = {
  id: "c-groceries",
  name: "Groceries",
  kind: "EXPENSE",
  color: "chart-3",
  created_at: "2026-10-01T12:00:00+00:00",
};

const RULE = {
  id: "r-1",
  category_id: "c-groceries",
  priority: 10,
  state: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
  description_test: "STARTS_WITH",
  description_value: "WHOLE FOODS",
  payee_test: null,
  payee_value: null,
  amount_min_minor: null,
  amount_max_minor: null,
  account_id: null,
};

const TOTALS = {
  month: "2026-11",
  time_zone: "UTC",
  currency: "USD",
  counted: 214,
  income_minor: 503240,
  spending_minor: -495657,
  categories: [
    { category_id: "c-salary", name: "Salary", kind: "INCOME", amount_minor: 482000 },
    { category_id: "c-groceries", name: "Groceries", kind: "EXPENSE", amount_minor: -128431 },
  ],
  uncategorized: { amount_minor: -31844, income_minor: 0, counted: 5 },
  accounts_without_rows: [],
};

/** The list as the API answers it, with a test's own overrides on top. */
function theSet(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: viewer(member) },
    "GET /categories": { body: { categories: [SALARY, GROCERIES] } },
    "GET /categories/totals": { body: TOTALS },
    "GET /category-rules": { body: { rules: [RULE] } },
    "GET /categories/c-groceries": {
      body: {
        category: GROCERIES,
        usage: { transactions: 12, split_parts: 2, rules: 1, bills: 3 },
      },
    },
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

/** The table row a category is drawn in, which is where its figures and its controls are. */
function rowOf(name: string): HTMLElement {
  return screen.getByText(name).closest("tr") as HTMLElement;
}

describe("the categories screen", () => {
  it("CAT-R11 draws the household's set, every category a name and a palette colour", async () => {
    theSet();
    mountScreen(<CategoriesScreen />);

    expect(await screen.findByText("Salary")).toBeDefined();
    const groceries = rowOf("Groceries");
    expect(within(groceries).getByText("Expense")).toBeDefined();
    expect(within(groceries).getByText("-$1,284.31")).toBeDefined();
    // `CAT-R05`, `SPD-R34`: the colour is the palette token the API named, and the name is beside it.
    expect(groceries.querySelector("[style*='--color-chart-3']")).not.toBeNull();
    expect(within(rowOf("Salary")).getByText("Income")).toBeDefined();
    expect(within(rowOf("Salary")).getByText("+$4,820.00")).toBeDefined();
    // The count a rule names is derived from the rules themselves, and the row says how many.
    expect(within(groceries).getByText("1")).toBeDefined();
    // The note under the table says what may be done to the set, in the member's own spelling
    // (their amendment of 2026-12-09).
    expect(
      screen.getByText(
        "Setup starts you with fourteen. You can rename, recolor or delete any of them, up to 100 in all.",
      ),
    ).toBeDefined();
  });

  it("CAT-R11 CAT-R06 offers a Viewer the same set and none of the acts on it", async () => {
    theSet({}, VIV);
    mountScreen(<CategoriesScreen />);

    expect(await screen.findByText("Groceries")).toBeDefined();
    expect(screen.getByText("+$4,820.00")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Add category" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Rename" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Delete" })).toBeNull();
    expect(screen.getByText("View only.")).toBeDefined();
  });

  it("CAT-R03 CAT-R33 reports the month's figures with the basis they were computed on", async () => {
    theSet();
    mountScreen(<CategoriesScreen />);

    expect(await screen.findByText("Uncategorized this month")).toBeDefined();
    // The figure is drawn twice, and both are the same fact: on the panel's own line (`CAT-R33`) and
    // on the uncategorized row of the table, which the mock draws as a state with the month's total.
    expect(screen.getAllByText("-$318.44").length).toBe(2);
    // `CAT-R32`: the answer names the month and the count it covers, and the screen says the figure is
    // this month's over that count — a panel that showed a number without its basis would be an
    // incomplete figure read as a complete one.
    expect(screen.getAllByText("Transactions this month").length).toBe(1);
    expect(screen.getAllByText(/214 transactions/).length).toBeGreaterThan(0);
    expect(screen.getByText(/of 100/)).toBeDefined();
  });

  it("CAT-R02 refuses a name already taken, at the field the API named", async () => {
    theSet({
      "POST /categories": {
        status: 409,
        body: {
          error: {
            code: "duplicate_category_name",
            message: "This household already has a category called Groceries.",
            field: "name",
          },
        },
      },
    });
    mountScreen(<CategoriesScreen />);
    await screen.findByText("Groceries");

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "groceries" } });
    fireEvent.click(screen.getByRole("button", { name: "Add category" }));

    expect(
      await screen.findByText("This household already has a category called Groceries."),
    ).toBeDefined();
  });

  it("CAT-R04 carries the limit as a refusal of the whole form rather than of a field", async () => {
    theSet({
      "POST /categories": {
        status: 400,
        body: {
          error: {
            code: "category_limit_reached",
            message: "A household may hold 100 categories, and this one holds 100.",
          },
        },
      },
    });
    mountScreen(<CategoriesScreen />);
    await screen.findByText("Groceries");

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Garden" } });
    fireEvent.click(screen.getByRole("button", { name: "Add category" }));

    expect(
      await screen.findByText("A household may hold 100 categories, and this one holds 100."),
    ).toBeDefined();
  });

  it("CAT-R03 creates the category the form was filled in with, colour and all", async () => {
    const api = theSet({
      "POST /categories": {
        status: 201,
        body: { category: { ...GROCERIES, id: "c-garden", name: "Garden" } },
      },
    });
    mountScreen(<CategoriesScreen />);
    await screen.findByText("Groceries");

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Garden" } });
    expect(screen.getByText("Two categories can share a color.")).toBeDefined();
    const picker = screen.getByRole("group", { name: "Color of the new category" });
    fireEvent.click(within(picker).getByRole("button", { name: "Color Blue" }));
    fireEvent.click(screen.getByRole("button", { name: "Add category" }));

    await waitFor(() => {
      const [made] = callsTo(api.calls, "/categories").filter((call) => call.method === "POST");
      expect(made?.body).toEqual({ name: "Garden", kind: "EXPENSE", color: "chart-4" });
    });
  });

  it("CAT-R08 reads what a delete would move before the member presses it", async () => {
    const api = theSet();
    mountScreen(<CategoriesScreen />);
    await screen.findByText("Groceries");

    fireEvent.click(within(rowOf("Groceries")).getByRole("button", { name: "Delete" }));

    expect(
      await screen.findByText(
        "Used by 12 transactions, 2 split parts, 1 rule and 3 bills. Everything that names it moves to the category you pick.",
      ),
    ).toBeDefined();
    expect(callsTo(api.calls, "/categories/c-groceries").length).toBe(1);
  });

  it("CAT-R09 sends no target where the member chose none, and says what the API refused", async () => {
    const api = theSet({
      "DELETE /categories/c-groceries": {
        status: 400,
        body: {
          error: {
            code: "no_delete_target",
            message: "Deleting a category moves everything that names it, so a target is required.",
          },
        },
      },
    });
    mountScreen(<CategoriesScreen />);
    await screen.findByText("Groceries");

    fireEvent.click(within(rowOf("Groceries")).getByRole("button", { name: "Delete" }));
    await screen.findByText(
      "Used by 12 transactions, 2 split parts, 1 rule and 3 bills. Everything that names it moves to the category you pick.",
    );
    fireEvent.click(screen.getByRole("button", { name: "Delete Groceries" }));

    expect(
      await screen.findByText(
        "Deleting a category moves everything that names it, so a target is required.",
      ),
    ).toBeDefined();
    const [refused] = callsTo(api.calls, "/categories/c-groceries").filter(
      (call) => call.method === "DELETE",
    );
    expect(refused?.query.toString()).toBe("");
  });

  it("CAT-R08 sends the target the member chose, so the rows move somewhere named", async () => {
    const api = theSet({ "DELETE /categories/c-groceries": { status: 204 } });
    mountScreen(<CategoriesScreen />);
    await screen.findByText("Groceries");

    fireEvent.click(within(rowOf("Groceries")).getByRole("button", { name: "Delete" }));
    await screen.findByText(/Used by 12 transactions/);
    fireEvent.change(screen.getByLabelText("Move them to"), { target: { value: "uncategorized" } });
    fireEvent.click(screen.getByRole("button", { name: "Delete Groceries" }));

    await waitFor(() => {
      const [moved] = callsTo(api.calls, "/categories/c-groceries").filter(
        (call) => call.method === "DELETE",
      );
      expect(moved?.query.get("target")).toBe("uncategorized");
    });
  });

  it("CAT-R05 recolours with a colour from the palette, named as the token it is", async () => {
    const api = theSet({
      "POST /categories/c-groceries/recolor": { body: { category: GROCERIES } },
    });
    mountScreen(<CategoriesScreen />);
    await screen.findByText("Groceries");

    fireEvent.click(within(rowOf("Groceries")).getByRole("button", { name: "Recolor" }));
    // Two pickers are on the page at once — the row's and the new-category form's — so the row's is
    // the one named "Color" and the form's is "Color of the new category".
    const picker = screen.getByRole("group", { name: "Color" });
    fireEvent.click(within(picker).getByRole("button", { name: "Color Teal" }));
    fireEvent.click(screen.getByRole("button", { name: "Save color" }));

    await waitFor(() => {
      const [changed] = callsTo(api.calls, "/categories/c-groceries/recolor");
      expect(changed?.body).toEqual({ color: "chart-7" });
    });
  });

  it("CAT-R02 renames a category without touching anything that names it", async () => {
    const api = theSet({
      "POST /categories/c-groceries/rename": { body: { category: { ...GROCERIES, name: "Food" } } },
    });
    mountScreen(<CategoriesScreen />);
    await screen.findByText("Groceries");

    fireEvent.click(within(rowOf("Groceries")).getByRole("button", { name: "Rename" }));
    fireEvent.change(screen.getByLabelText("Rename Groceries"), { target: { value: "Food" } });
    fireEvent.click(screen.getByRole("button", { name: "Save name" }));

    await waitFor(() => {
      const [changed] = callsTo(api.calls, "/categories/c-groceries/rename");
      expect(changed?.body).toEqual({ name: "Food" });
    });
  });

  it("says so when the household holds no category yet, and offers the one act that starts it", async () => {
    theSet({
      "GET /categories": { body: { categories: [] } },
      "GET /categories/totals": { body: { ...TOTALS, categories: [], counted: 0 } },
    });
    mountScreen(<CategoriesScreen />);

    expect(await screen.findByText("No categories yet")).toBeDefined();
    expect(screen.getByRole("button", { name: "Add category" })).toBeDefined();
  });

  it("shows a failed read as a banner and offers to try it again", async () => {
    theSet({
      "GET /categories": {
        status: 500,
        body: { error: { code: "boom", message: "The categories could not be read." } },
      },
    });
    mountScreen(<CategoriesScreen />);

    expect(await screen.findByText("Couldn't load categories.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
  });

  it("draws the new-category row with every title on one line and every control in one band", async () => {
    theSet();
    mountScreen(<CategoriesScreen />);
    await screen.findByText("Groceries");

    // No requirement covers where a control sits, and jsdom lays nothing out, so this holds the
    // *cause* of the row standing level — `docs/mocks/phase-04-categories/categories.png` holds the
    // pixels. Laid out from the top rather than from the bottom, the three titles stand on one line
    // whatever stands under a control; and the boxes, the swatches and the two buttons all stand in a
    // band as tall as an input, so the four controls share one line under those titles.
    const add = screen.getByRole("button", { name: "Add category" });
    const form = add.closest("form") as HTMLElement;
    expect(form.className).toContain("items-start");
    expect(form.className).not.toContain("items-end");
    // Every title is the first thing in its field, so the three of them start on the same line.
    for (const name of ["Name", "Kind", "Color"]) {
      const title = within(form).getByText(name);
      const field = title.parentElement as HTMLElement;
      expect(field.firstElementChild).toBe(title);
      expect(field.className).toContain("flex-col");
    }
    // The swatches and the buttons carry the band the boxes are: 42px, an input's own height.
    const swatches = screen.getByRole("group", { name: "Color of the new category" })
      .parentElement as HTMLElement;
    const actions = add.parentElement as HTMLElement;
    expect(swatches.className).toContain("min-h-[2.625rem]");
    expect(actions.className).toContain("min-h-[2.625rem]");
    // And the buttons stand where the controls do rather than under the titles: the offset is a
    // title's own line and the gap beneath it (`text-sm`'s 1.25rem and `gap-1`).
    expect(actions.className).toContain("pt-6");
  });

  it("CAT-R11 gives the Category column the spare width, so the acts sit at the table's right edge", async () => {
    theSet();
    mountScreen(<CategoriesScreen />);
    await screen.findByText("Groceries");

    // No requirement covers where a column's edge falls and jsdom lays nothing out, so this holds the
    // *cause* of the acts standing flush right — `docs/mocks/phase-17-filters-and-tables/categories.png`
    // holds the pixels. Decisions 6 and 7 of its sheet are what is held here: the Category column
    // holds the longest words of a row, so it takes the width the other columns leave; every other
    // column is then exactly as wide as what it holds; and the last column is exactly as wide as its
    // own three presses and carries no space after the last of them.
    expect(screen.getAllByRole("columnheader").map((one) => one.textContent)).toEqual([
      "Category",
      "Kind",
      "Spent",
      "Received",
      "Rules",
      "Actions",
    ]);
    expect(screen.getByRole("columnheader", { name: "Category" }).className).toContain("w-full");
    for (const other of ["Kind", "Spent", "Received", "Rules"]) {
      expect(screen.getByRole("columnheader", { name: other }).className).not.toContain("w-full");
    }
    // The heading stands over the presses it names, and it holds no space after it either.
    const actsHeading = screen.getByRole("columnheader", { name: "Actions" });
    expect(actsHeading.className).toContain("pr-0");
    expect(actsHeading.className).toContain("whitespace-nowrap");
    const cells = within(rowOf("Groceries")).getAllByRole("cell");
    expect((cells[cells.length - 1] as HTMLElement).className).toContain("pr-0");
    // The presses stay on one line, so the column is as wide as the row of them rather than as wide as
    // its longest press — without this the growing column would leave the acts only that one button.
    const presses = within(rowOf("Groceries")).getByRole("button", { name: "Rename" })
      .parentElement as HTMLElement;
    expect(presses.className).toContain("flex-nowrap");
    expect(presses.className).not.toContain("flex-wrap");
  });

  it("SPD-R37 draws the row's three acts as icons that carry their words", async () => {
    theSet();
    mountScreen(<CategoriesScreen />);
    await screen.findByText("Groceries");

    // The acts column of `docs/mocks/phase-20-confirmations-and-icon-acts/categories.html`: Rename is
    // the pencil, Recolor the paint drop and Delete the trashcan, and each is drawn alone. The words
    // that name it are its accessible name and its tooltip, never text inside the control (`SPD-R37`),
    // so the same three words are read out by a screen reader and shown on hover.
    const acts = ["Rename", "Recolor", "Delete"];
    for (const act of acts) {
      const control = within(rowOf("Groceries")).getByRole("button", { name: act });
      expect(control.getAttribute("title")).toBe(act);
      expect(control.querySelector("svg")).not.toBeNull();
      expect(control.textContent).toBe("");
    }
    // The three stand next to each other on one line, in the order the drawing gives them.
    const presses = within(rowOf("Groceries")).getByRole("button", { name: "Rename" })
      .parentElement as HTMLElement;
    expect([...presses.children].map((one) => one.getAttribute("aria-label"))).toEqual(acts);
  });
});
