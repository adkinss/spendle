/**
 * One rule: its category, its priority, its conditions, what a comparison is made against, and the
 * three refusals. `docs/mocks/phase-04-categories/rule-editor.html` is the reference.
 *
 * The decision this file holds above all is decision 8 of the mock sheet: `CAT-R14` compares a
 * normalized form of a description and a payee and never rewrites the stored one, so the editor
 * *draws* the normalization (`Whole Foods, Mkt` → `whole foods mkt`) rather than asserting it in a
 * sentence. The second is that a condition is a list of fields rather than a sentence in a box, so a
 * refusal can name the half that is missing (`CAT-R13`, `RuleTestIsIncomplete`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { RuleEditorScreen } from "./RuleEditorScreen";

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

const GROCERIES = {
  id: "c-groceries",
  name: "Groceries",
  kind: "EXPENSE",
  color: "chart-3",
  created_at: "2026-10-01T12:00:00+00:00",
};
const DINING = {
  id: "c-dining",
  name: "Dining",
  kind: "EXPENSE",
  color: "chart-4",
  created_at: "2026-10-01T12:00:00+00:00",
};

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

/** The editor's own reads, with a test's own overrides on top. */
function theEditor(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: viewer(member) },
    "GET /categories": { body: { categories: [GROCERIES, DINING] } },
    "GET /category-rules": { body: { rules: [AT_10, AT_20] } },
    "GET /category-rules/r-1": { body: { rule: AT_10 } },
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

/** The editor of an existing rule, which is the screen every test but the create's drives. */
function theEditorOfARule(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  const api = theEditor(routes, member);
  mountScreen(<RuleEditorScreen />, {
    at: "/settings/categories/rules/r-1",
    route: "/settings/categories/rules/:ruleId",
  });
  return api;
}

describe("the rule editor", () => {
  it("CAT-R15 says where the rule sits in the order it is tried in", async () => {
    theEditorOfARule();

    expect(
      await screen.findByText(/Transactions that match every condition below get Groceries/),
    ).toBeDefined();
    expect(screen.getByLabelText("Set category to")).toBeDefined();
    expect((screen.getByLabelText("Order") as HTMLInputElement).value).toBe("10");
  });

  it("CAT-R14 draws what a description is compared as, and says the stored one is untouched", async () => {
    theEditorOfARule();
    await screen.findByLabelText("Value of condition 1");

    fireEvent.change(screen.getByLabelText("Value of condition 1"), {
      target: { value: "Whole Foods, Mkt" },
    });

    // Decision 8: the comparison is shown rather than asserted, and it is the rule's own.
    expect(screen.getByText("whole foods mkt")).toBeDefined();
    expect(screen.getByText(/never rewritten/)).toBeDefined();
  });

  it("CAT-R12 CAT-R13 saves the rule as the member wrote it, without changing its priority", async () => {
    const api = theEditor({
      "PATCH /category-rules/r-1": { body: { rule: { ...AT_10, category_id: "c-dining" } } },
    });
    mountScreen(<RuleEditorScreen />, {
      at: "/settings/categories/rules/r-1",
      route: "/settings/categories/rules/:ruleId",
    });
    await screen.findByLabelText("Value of condition 1");

    fireEvent.change(screen.getByLabelText("Set category to"), {
      target: { value: "c-dining" },
    });
    fireEvent.change(screen.getByLabelText("Value of condition 1"), {
      target: { value: "WHOLE FOODS" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => {
      const [saved] = callsTo(api.calls, "/category-rules/r-1").filter(
        (call) => call.method === "PATCH",
      );
      expect(saved?.body).toEqual({
        category_id: "c-dining",
        priority: 10,
        description_test: "STARTS_WITH",
        description_value: "WHOLE FOODS",
        payee_test: null,
        payee_value: null,
        amount_min_minor: null,
        amount_max_minor: null,
        account_id: null,
      });
    });
  });

  it("CAT-R12 refuses an order another rule holds, at the order field", async () => {
    theEditorOfARule({
      "PATCH /category-rules/r-1": {
        status: 409,
        body: {
          error: {
            code: "rule_priority_taken",
            message: "Order 20 is taken.",
            field: "priority",
          },
        },
      },
    });
    await screen.findByLabelText("Order");

    fireEvent.change(screen.getByLabelText("Order"), { target: { value: "20" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Order 20 is taken.")).toBeDefined();
  });

  it("CAT-R13 adds an amount range whose halves may be left out", async () => {
    const api = theEditor({ "PATCH /category-rules/r-1": { body: { rule: AT_10 } } });
    mountScreen(<RuleEditorScreen />, {
      at: "/settings/categories/rules/r-1",
      route: "/settings/categories/rules/:ruleId",
    });
    await screen.findByLabelText("Value of condition 1");

    fireEvent.click(screen.getByRole("button", { name: "+ Amount" }));
    fireEvent.change(screen.getByLabelText("Minimum of condition 2"), {
      target: { value: "-200.00" },
    });
    fireEvent.change(screen.getByLabelText("Maximum of condition 2"), {
      target: { value: "-10.00" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => {
      const [saved] = callsTo(api.calls, "/category-rules/r-1").filter(
        (call) => call.method === "PATCH",
      );
      // `SPD-R01`: money crosses the wire in minor units, and the screen is where the typing stops.
      expect((saved?.body as Record<string, unknown>).amount_min_minor).toBe(-20000);
      expect((saved?.body as Record<string, unknown>).amount_max_minor).toBe(-1000);
    });
  });

  it("CAT-R13 refuses a range that is the wrong way round, at the field the API named", async () => {
    theEditorOfARule({
      "PATCH /category-rules/r-1": {
        status: 400,
        body: {
          error: {
            code: "rule_range_is_backwards",
            message: "The minimum is above the maximum. Swap them.",
            field: "amount_min_minor",
          },
        },
      },
    });
    await screen.findByLabelText("Value of condition 1");

    fireEvent.click(screen.getByRole("button", { name: "+ Amount" }));
    fireEvent.change(screen.getByLabelText("Minimum of condition 2"), {
      target: { value: "1000.00" },
    });
    fireEvent.change(screen.getByLabelText("Maximum of condition 2"), { target: { value: "5.00" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("The minimum is above the maximum. Swap them.")).toBeDefined();
  });

  it("CAT-R13 refuses a rule with no condition at all, in the API's own words", async () => {
    theEditorOfARule({
      "PATCH /category-rules/r-1": {
        status: 400,
        body: {
          error: { code: "rule_needs_a_condition", message: "A rule needs a condition." },
        },
      },
    });
    await screen.findByLabelText("Value of condition 1");

    fireEvent.click(screen.getByRole("button", { name: "Remove condition 1" }));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("A rule needs a condition.")).toBeDefined();
  });

  it("CAT-R19 CAT-S15 a Viewer reads one rule and is offered no act on it", async () => {
    theEditorOfARule({}, VIV);
    await screen.findByLabelText("Order");

    expect(screen.queryByRole("button", { name: "Save" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Delete this rule" })).toBeNull();
    expect(screen.getByText("View only.")).toBeDefined();
  });

  it("CAT-R12 creates a rule where no rule is yet", async () => {
    const api = theEditor({
      "POST /category-rules": { status: 201, body: { rule: { ...AT_10, id: "r-9" } } },
    });
    mountScreen(<RuleEditorScreen />, {
      at: "/settings/categories/rules/new",
      route: "/settings/categories/rules/new",
    });
    await screen.findByLabelText("Set category to");

    fireEvent.change(screen.getByLabelText("Order"), { target: { value: "30" } });
    fireEvent.click(screen.getByRole("button", { name: "+ Description" }));
    fireEvent.change(screen.getByLabelText("Value of condition 1"), { target: { value: "COFFEE" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => {
      const [made] = callsTo(api.calls, "/category-rules").filter((call) => call.method === "POST");
      expect(made?.body).toEqual({
        category_id: "c-groceries",
        priority: 30,
        description_test: "CONTAINS",
        description_value: "COFFEE",
        payee_test: null,
        payee_value: null,
        amount_min_minor: null,
        amount_max_minor: null,
        account_id: null,
      });
    });
  });

  it("CAT-R43 asks before the rule is deleted from the rule's own page, and cancelling sends nothing", async () => {
    const api = theEditorOfARule({ "DELETE /category-rules/r-1": { status: 204 } });
    await screen.findByLabelText("Order");

    fireEvent.click(screen.getByRole("button", { name: "Delete this rule" }));

    // The page's own press sends nothing (`CAT-R43`): one act, one dialog, one set of words, whether
    // the act is asked for from the table or from here. Only the DELETEs are counted, because this
    // path is also the editor's own read of the rule.
    const sends = (): number =>
      callsTo(api.calls, "/category-rules/r-1").filter((call) => call.method === "DELETE").length;
    expect(sends()).toBe(0);
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Delete this rule?")).toBeDefined();
    expect(
      within(dialog).getByText(/The categories it already gave stay as they are/),
    ).toBeDefined();

    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));

    // A cancelled confirmation changes nothing: no call, and the rule is still the one on the page.
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(sends()).toBe(0);
    expect(screen.getByLabelText("Order")).toBeDefined();
  });

  it("CAT-R19 deletes the rule the editor was opened on, on the confirmation's own press", async () => {
    const api = theEditorOfARule({ "DELETE /category-rules/r-1": { status: 204 } });
    await screen.findByLabelText("Order");

    fireEvent.click(screen.getByRole("button", { name: "Delete this rule" }));
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Delete the rule" }),
    );

    await waitFor(() => {
      expect(
        callsTo(api.calls, "/category-rules/r-1").some((call) => call.method === "DELETE"),
      ).toBe(true);
    });
  });

  it("CAT-R19 pauses the rule from its own editor", async () => {
    const api = theEditor({
      "POST /category-rules/r-1/state": { body: { rule: { ...AT_10, state: "PAUSED" } } },
    });
    mountScreen(<RuleEditorScreen />, {
      at: "/settings/categories/rules/r-1",
      route: "/settings/categories/rules/:ruleId",
    });
    await screen.findByLabelText("Order");

    fireEvent.click(screen.getByRole("button", { name: "Pause rule" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/category-rules/r-1/state").length).toBe(1);
    });
  });
});
