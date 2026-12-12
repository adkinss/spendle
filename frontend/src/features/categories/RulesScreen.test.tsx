/**
 * Settings → Categories → Rules: the order the rules are tried in, what each one says, and the acts.
 *
 * `docs/mocks/phase-04-categories/rules.html` is the reference. Two of its decisions are held here:
 * the priority leads each row because the order *is* `CAT-R15`, and a paused rule stays visible with
 * a Resume control rather than being hidden, because what it matched before it was paused keeps its
 * category (`CAT-S21`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { RulesScreen } from "./RulesScreen";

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

function category(id: string, name: string): Record<string, unknown> {
  return {
    id,
    name,
    kind: name === "Salary" ? "INCOME" : "EXPENSE",
    color: "chart-3",
    created_at: "2026-10-01T12:00:00+00:00",
  };
}

const SALARY = category("c-salary", "Salary");
const GROCERIES = category("c-groceries", "Groceries");
const DINING = category("c-dining", "Dining");
const SHOPPING = category("c-shopping", "Shopping");

function rule(over: Record<string, unknown>): Record<string, unknown> {
  return {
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
    ...over,
  };
}

const AT_10 = rule({});
const AT_20 = rule({
  id: "r-2",
  priority: 20,
  description_test: "CONTAINS",
  description_value: "TRADER JOE",
});
const AT_60_PAUSED = rule({
  id: "r-3",
  category_id: "c-shopping",
  priority: 60,
  state: "PAUSED",
  description_test: "CONTAINS",
  description_value: "AMAZON",
  amount_min_minor: -20000,
  amount_max_minor: -1000,
});

/** The rules as the API answers them, with a test's own overrides on top. */
function theRules(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: viewer(member) },
    "GET /categories": { body: { categories: [SALARY, GROCERIES, DINING, SHOPPING] } },
    "GET /category-rules": { body: { rules: [AT_10, AT_20, AT_60_PAUSED] } },
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

/** The row a rule sits in: the leading figure of the order, which is the priority (`CAT-R15`). */
function rowOf(priority: string): HTMLElement {
  const cell = within(screen.getByRole("table")).getByText(priority, { selector: ".money" });
  return cell.closest("tr") as HTMLElement;
}

describe("the rules screen", () => {
  it("CAT-R15 draws the rules in the order they are tried, the priority leading each row", async () => {
    theRules();
    mountScreen(<RulesScreen />);

    await screen.findByText("Name contains TRADER JOE");
    // The order is read off the table itself, in the order the rows are drawn in: the order is
    // each row's leading figure (`CAT-R15`).
    const priorities = screen
      .getAllByRole("row")
      .slice(1)
      .map((row) => within(row).getByText(/^\d+$/).textContent);
    expect(priorities).toEqual(["10", "20", "60"]);
    expect(screen.getByText(/Lower numbers run first and the first match wins/)).toBeDefined();
  });

  it("CAT-R13 says each rule's conditions in words, and the category it assigns", async () => {
    theRules();
    mountScreen(<RulesScreen />);
    await screen.findByRole("table");

    const atTen = rowOf("10");
    expect(within(atTen).getByText("Name starts with WHOLE FOODS")).toBeDefined();
    expect(within(atTen).getByText("Groceries")).toBeDefined();
    const atSixty = rowOf("60");
    expect(within(atSixty).getByText("Name contains AMAZON")).toBeDefined();
    expect(within(atSixty).getByText("Amount -$200.00 to -$10.00")).toBeDefined();
    expect(within(atSixty).getByText("Shopping")).toBeDefined();
  });

  it("CAT-R19 CAT-S21 keeps a paused rule visible and offers to resume it", async () => {
    theRules();
    mountScreen(<RulesScreen />);

    await screen.findByText("Name contains AMAZON");
    const paused = rowOf("60");
    expect(within(paused).getByText("Paused")).toBeDefined();
    expect(within(paused).getByRole("button", { name: "Resume" })).toBeDefined();
    // `CAT-R15`, `CAT-S21`: a paused rule is skipped, and the screen says so where the order is.
    expect(screen.getByText(/Paused, so it is skipped while it stays paused/)).toBeDefined();
  });

  it("CAT-R19 pauses a rule through the act the API answers with", async () => {
    const api = theRules({
      "POST /category-rules/r-1/state": { body: { rule: { ...AT_10, state: "PAUSED" } } },
    });
    mountScreen(<RulesScreen />);
    await screen.findByText("Name contains TRADER JOE");

    fireEvent.click(within(rowOf("10")).getByRole("button", { name: "Pause" }));

    await waitFor(() => {
      const [changed] = callsTo(api.calls, "/category-rules/r-1/state");
      expect(changed?.body).toEqual({ state: "PAUSED" });
    });
  });

  it("CAT-S41 CAT-R43 asks before a rule is deleted, names it, and sends nothing itself", async () => {
    // The list answers again after the delete, so "the rule is gone" is read off the table rather
    // than off the call the screen made.
    let deleted = false;
    const api = theRules({
      "GET /category-rules": () => ({
        body: { rules: deleted ? [AT_20, AT_60_PAUSED] : [AT_10, AT_20, AT_60_PAUSED] },
      }),
      "DELETE /category-rules/r-1": () => {
        deleted = true;
        return { status: 204 };
      },
    });
    mountScreen(<RulesScreen />);
    await screen.findByText("Name starts with WHOLE FOODS");

    fireEvent.click(within(rowOf("10")).getByRole("button", { name: "Delete" }));

    // The row's own press sends nothing (`CAT-R43`), and the rule is still in the table.
    expect(callsTo(api.calls, "/category-rules/r-1").length).toBe(0);
    expect(within(rowOf("10")).getByText("Name starts with WHOLE FOODS")).toBeDefined();
    // The confirmation names the rule by what it matches and the category it gives, and says what
    // happens to the categories it already gave.
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Delete this rule?")).toBeDefined();
    expect(within(dialog).getByText("Name starts with WHOLE FOODS")).toBeDefined();
    expect(within(dialog).getByText("Gives Groceries · order 10")).toBeDefined();
    expect(
      within(dialog).getByText(/The categories it already gave stay as they are/),
    ).toBeDefined();

    // A cancelled confirmation sends nothing and leaves the rule exactly as it was.
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(callsTo(api.calls, "/category-rules/r-1").length).toBe(0);
    expect(within(rowOf("10")).getByText("Name starts with WHOLE FOODS")).toBeDefined();

    // The confirmation's own press is what deletes the rule.
    fireEvent.click(within(rowOf("10")).getByRole("button", { name: "Delete" }));
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Delete the rule" }),
    );

    await waitFor(() => {
      expect(
        callsTo(api.calls, "/category-rules/r-1").some((call) => call.method === "DELETE"),
      ).toBe(true);
    });
    await waitFor(() => {
      expect(screen.queryByText("Name starts with WHOLE FOODS")).toBeNull();
    });
  });

  it("CAT-R12 CAT-S15 a Viewer reads the list and is offered none of the acts", async () => {
    theRules({}, VIV);
    mountScreen(<RulesScreen />);

    await screen.findByText("Name contains TRADER JOE");
    expect(screen.queryByRole("button", { name: "New rule" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Pause" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Delete" })).toBeNull();
    expect(screen.getByText("View only.")).toBeDefined();
  });

  it("CAT-R13 says how many of the household's categories no rule names", async () => {
    theRules();
    mountScreen(<RulesScreen />);

    expect(await screen.findByText("Categories without a rule")).toBeDefined();
    expect(screen.getByText("2 of 4")).toBeDefined();
  });

  it("answers a refused delete with the API's own words inside the confirmation", async () => {
    theRules({
      "DELETE /category-rules/r-1": {
        status: 403,
        body: { error: { code: "forbidden", message: "Only an active member may delete a rule." } },
      },
    });
    mountScreen(<RulesScreen />);
    await screen.findByText("Name contains TRADER JOE");

    fireEvent.click(within(rowOf("10")).getByRole("button", { name: "Delete" }));
    const dialog = screen.getByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete the rule" }));

    // The refusal is the API's own sentence, drawn where the act was asked: the confirmation stays
    // open with it, so a member reads why without losing the rule they were looking at.
    expect(await within(dialog).findByText("Only an active member may delete a rule.")).toBeDefined();
    expect(screen.getByRole("dialog")).toBeDefined();
  });

  it("answers a refused pause with the API's own words beside the list", async () => {
    // A pause removes nothing, so `SPD-R38` does not reach it and there is no confirmation to hold
    // its refusal (`CAT-R19`): the sentence stands beside the list, where it always has.
    theRules({
      "POST /category-rules/r-1/state": {
        status: 403,
        body: { error: { code: "forbidden", message: "Only an active member may change a rule." } },
      },
    });
    mountScreen(<RulesScreen />);
    await screen.findByText("Name contains TRADER JOE");

    fireEvent.click(within(rowOf("10")).getByRole("button", { name: "Pause" }));

    expect(await screen.findByText("Only an active member may change a rule.")).toBeDefined();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("says so when the household has no rule yet", async () => {
    theRules({ "GET /category-rules": { body: { rules: [] } } });
    mountScreen(<RulesScreen />);

    expect(await screen.findByText("Nothing here yet")).toBeDefined();
    expect(screen.getByRole("button", { name: "Create a rule" })).toBeDefined();
  });

  it("NAV-S10 names the queue Transactions to review when there are no rules yet", async () => {
    theRules({ "GET /category-rules": { body: { rules: [] } } });
    mountScreen(<RulesScreen />);

    // `NAV-R13`: the message names the queue in full, because "To review" alone would no longer say
    // which of the two queues it means.
    expect(
      await screen.findByText(
        /wait in Transactions to review until a rule or a person gives them a category/,
      ),
    ).toBeDefined();
    expect(screen.queryByText(/wait in To review until/)).toBeNull();
    // And the way there is still the queue's own address, which this change did not move. The empty
    // state offers it twice — once with the screen's own acts, once under the panel — so every one of
    // them is read.
    const ways = screen.getAllByRole("link", { name: "Make one from a transaction" });
    expect(ways.length).toBeGreaterThan(0);
    for (const link of ways) {
      expect(link.getAttribute("href")).toBe("/transactions/review");
    }
  });

  it("CAT-R15 gives the Matches column the spare width, so the acts sit at the table's right edge", async () => {
    theRules();
    mountScreen(<RulesScreen />);
    await screen.findByRole("table");

    // The same cause as the categories table's, and decisions 6 and 7 of the same sheet
    // (`docs/mocks/phase-17-filters-and-tables/rules.png` holds the pixels): Matches holds the longest
    // words of a rule, so it takes the width the other columns leave, and the last column is exactly
    // as wide as its own presses and carries no space after the last of them. The order stays the
    // first column, which is the whole of `CAT-R15`.
    expect(screen.getAllByRole("columnheader").map((one) => one.textContent)).toEqual([
      "Order",
      "Matches",
      "Category",
      "Status",
      "Actions",
    ]);
    expect(screen.getByRole("columnheader", { name: "Matches" }).className).toContain("w-full");
    for (const other of ["Order", "Category", "Status"]) {
      expect(screen.getByRole("columnheader", { name: other }).className).not.toContain("w-full");
    }
    const actsHeading = screen.getByRole("columnheader", { name: "Actions" });
    expect(actsHeading.className).toContain("pr-0");
    const cells = within(rowOf("10")).getAllByRole("cell");
    expect((cells[cells.length - 1] as HTMLElement).className).toContain("pr-0");
    const presses = within(rowOf("10")).getByRole("button", { name: "Edit" })
      .parentElement as HTMLElement;
    expect(presses.className).toContain("flex-nowrap");
  });

  it("SPD-R37 draws Edit, Pause and Delete as icons and keeps Apply in words, right-most", async () => {
    theRules();
    mountScreen(<RulesScreen />);
    await screen.findByRole("table");

    // `docs/mocks/phase-20-confirmations-and-icon-acts/rules.html`: the three acts of a rule stand next
    // to each other as icons — the pencil, the pause or the play of its state, and the trashcan — and
    // each carries the words that name it as its accessible name and as its tooltip (`SPD-R37`).
    const row = rowOf("10");
    const acts = ["Edit", "Pause", "Delete"];
    for (const act of acts) {
      const control = within(row).getByRole("button", { name: act });
      expect(control.getAttribute("title")).toBe(act);
      expect(control.querySelector("svg")).not.toBeNull();
      expect(control.textContent).toBe("");
    }
    const together = within(row).getByRole("button", { name: "Edit" })
      .parentElement as HTMLElement;
    expect([...together.children].map((one) => one.getAttribute("aria-label"))).toEqual(acts);
    // *Apply to past transactions* keeps its words, because its own sentence is longer than a glyph can
    // carry, and it stands right-most of the row's acts.
    const wrapper = together.parentElement as HTMLElement;
    const apply = within(wrapper).getByRole("button", { name: "Apply to past transactions" });
    expect(apply.textContent).toBe("Apply to past transactions");
    expect(wrapper.lastElementChild).toBe(apply);
    // A paused rule's one control wears the play glyph and the word Resume, so the act is named by its
    // state rather than by a drawing a reader has to know.
    const paused = within(rowOf("60")).getByRole("button", { name: "Resume" });
    expect(paused.getAttribute("title")).toBe("Resume");
    expect(paused.querySelector("svg")).not.toBeNull();
    expect(paused.textContent).toBe("");
  });
});
