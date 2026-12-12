/**
 * Applying a rule to past transactions: the report, the second confirmation, the result and the
 * undo. `docs/mocks/phase-04-categories/apply-to-existing.html` is the reference, and
 * `docs/mocks/phase-16-tags/apply-with-tags.html` is the same screen with the third reason to skip.
 *
 * Three decisions of the mock sheet are held here. The first request changes nothing and says what
 * would (`CAT-R20`), the second confirmation names the count in the button so the act and its size
 * are read together, and the report says what it skipped *reason by reason* (`CAT-R22`) — a row a
 * member set, a row carrying a split and a row carrying a tag tied to another category are three
 * facts, not one figure (`TAG-R19`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { ApplyScreen } from "./ApplyScreen";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
};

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

const THE_RULE = {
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

/** `CAT-R22`'s three reasons, with three rows of each of the first two and five of the third. */
const SKIPPED = [
  { transaction_id: "t-1", reason: "A_MEMBER_SET_IT", category_id: "c-dining" },
  { transaction_id: "t-2", reason: "IT_CARRIES_A_SPLIT", category_id: null },
  { transaction_id: "t-3", reason: "A_MEMBER_SET_IT", category_id: "c-dining" },
  { transaction_id: "t-4", reason: "IT_CARRIES_A_SPLIT", category_id: null },
  { transaction_id: "t-5", reason: "A_MEMBER_SET_IT", category_id: "c-dining" },
  { transaction_id: "t-6", reason: "IT_CARRIES_A_TAG_OF_ANOTHER_CATEGORY", category_id: "c-dining" },
  { transaction_id: "t-7", reason: "IT_CARRIES_A_TAG_OF_ANOTHER_CATEGORY", category_id: "c-dining" },
  { transaction_id: "t-8", reason: "IT_CARRIES_A_TAG_OF_ANOTHER_CATEGORY", category_id: "c-dining" },
  { transaction_id: "t-9", reason: "IT_CARRIES_A_TAG_OF_ANOTHER_CATEGORY", category_id: "c-dining" },
  { transaction_id: "t-10", reason: "IT_CARRIES_A_TAG_OF_ANOTHER_CATEGORY", category_id: "c-dining" },
];

const REPORT = {
  rule_id: "r-1",
  category_id: "c-groceries",
  accounts_looked_at: 2,
  changed: 35,
  skipped: SKIPPED,
  skipped_a_member_set: 3,
  skipped_a_split: 2,
  skipped_a_tag_of_another_category: 5,
  already_carried: ["t-11"],
  application_id: null,
};

/** The screen's own reads, with a test's own overrides on top. */
function theApply(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: viewer(member) },
    "GET /categories": { body: { categories: [GROCERIES, DINING] } },
    "GET /category-rules/r-1": { body: { rule: THE_RULE } },
    "POST /category-rules/r-1/applications": { body: { application: REPORT } },
    ...routes,
  });
}

/** The screen at its own address, which is where a rule's apply act lives. */
function theApplyScreen(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  const api = theApply(routes, member);
  mountScreen(<ApplyScreen />, {
    at: "/settings/categories/rules/r-1/apply",
    route: "/settings/categories/rules/:ruleId/apply",
  });
  return api;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("applying a rule to past transactions", () => {
  it("CAT-R20 reports what it would change before anything changes", async () => {
    const api = theApplyScreen();

    expect(await screen.findByText("What will change")).toBeDefined();
    expect(screen.getByText("Will change")).toBeDefined();
    expect(screen.getByText("35")).toBeDefined();
    // The report is the same request without the confirmation, and it is what the screen opens on.
    const [asked] = callsTo(api.calls, "/category-rules/r-1/applications");
    expect(asked?.body).toEqual({ confirm: false });
    expect(screen.getByText(/Nothing has changed yet/)).toBeDefined();
  });

  it("CAT-R22 says how many it skipped for each reason, in one sentence", async () => {
    theApplyScreen();
    await screen.findByText("What will change");

    const memberSet = screen.getByText("Skipped — set by hand").closest("div") as HTMLElement;
    expect(within(memberSet).getByText("3")).toBeDefined();
    const split = screen.getByText("Skipped — split").closest("div") as HTMLElement;
    expect(within(split).getByText("2")).toBeDefined();

    // The reasons are separate facts and the report says how many rows carry each — named in one
    // sentence rather than in a table of transaction ids, which told a member nothing (section 5.13).
    // The words are D61's of 2026-12-12, which took the passive *are skipped* out of the sentence;
    // this expectation follows the approved wording, and it is the only test that pins it.
    expect(
      screen.getByText(
        "The rule skips 10: 3 have a category you set yourself, 2 are split transactions, and 5 carry a tag of another category.",
      ),
    ).toBeDefined();
  });

  it("TAG-R19 draws a row carrying another category's tag as a reason of its own", async () => {
    theApplyScreen();
    await screen.findByText("What will change");

    // `TAG-R19`: a tag is the member's own word, so a row carrying a tag of another category is left
    // alone and counted beside the other two reasons.
    const tagged = screen.getByText("Skipped — another category's tag").closest("div") as HTMLElement;
    expect(within(tagged).getByText("5")).toBeDefined();
    expect(screen.getByText(/5 carry a tag of another category/)).toBeDefined();
  });

  it("CAT-R23 says how many accounts it looked at, and nothing about one it may not see", async () => {
    theApplyScreen();
    await screen.findByText("What will change");

    const scope = screen.getByText("Accounts checked").closest("div") as HTMLElement;
    expect(within(scope).getByText("2")).toBeDefined();
    expect(screen.queryByText(/hidden/i)).toBeNull();
  });

  it("CAT-R20 CAT-S17 applies only on the second request, whose button names the count", async () => {
    const api = theApplyScreen({
      "POST /category-rules/r-1/applications": (call) =>
        (call.body as { confirm: boolean }).confirm
          ? { body: { application: { ...REPORT, application_id: "app-9" } } }
          : { body: { application: REPORT } },
    });
    await screen.findByText("What will change");

    fireEvent.click(screen.getByRole("button", { name: "Apply to 35 transactions" }));

    await waitFor(() => {
      const [applied] = callsTo(api.calls, "/category-rules/r-1/applications").filter(
        (call) => (call.body as { confirm: boolean }).confirm,
      );
      expect(applied).toBeDefined();
    });
    expect(await screen.findByText("Done")).toBeDefined();
    expect(screen.getByText(/35 transactions now have Groceries/)).toBeDefined();
    expect(screen.getByText(/10 were skipped/)).toBeDefined();
  });

  it("CAT-R21 CAT-S19 undoes the whole application as one act and says what came back", async () => {
    const api = theApplyScreen({
      "POST /category-rules/r-1/applications": (call) =>
        (call.body as { confirm: boolean }).confirm
          ? { body: { application: { ...REPORT, application_id: "app-9" } } }
          : { body: { application: REPORT } },
      "DELETE /category-rules/r-1/applications/app-9": {
        body: { application_id: "app-9", restored: 35, transactions: ["t-1", "t-2"] },
      },
    });
    await screen.findByText("What will change");
    fireEvent.click(screen.getByRole("button", { name: "Apply to 35 transactions" }));
    await screen.findByText("Done");

    fireEvent.click(screen.getByRole("button", { name: "Undo" }));

    expect(await screen.findByText(/35 transactions restored/)).toBeDefined();
    const [undone] = callsTo(api.calls, "/category-rules/r-1/applications/app-9");
    expect(undone?.method).toBe("DELETE");
    // The 10 the report skipped were never part of the application, and the banner says so.
    expect(screen.getByText(/never part of the application/)).toBeDefined();
    expect(screen.getByText(/Undo puts every category back the way it was/)).toBeDefined();
  });

  it("says so when the rule would change nothing that already exists", async () => {
    theApplyScreen({
      "POST /category-rules/r-1/applications": {
        body: { application: { ...REPORT, changed: 0, skipped: [] } },
      },
    });

    expect(await screen.findByText("Nothing to apply")).toBeDefined();
    expect(screen.queryByRole("button", { name: /Apply to/ })).toBeNull();
  });

  it("CAT-R19 CAT-S20 refuses a Viewer before anything is counted or changed", async () => {
    // `CAT-R19`: the role is what is missing, so the refusal is the API's and says so.
    theApplyScreen(
      {
        "POST /category-rules/r-1/applications": {
          status: 403,
          body: {
            error: { code: "forbidden", message: "Viewers can't change categories." },
          },
        },
      },
      { ...SAM, id: "m-3", role: "VIEWER" },
    );

    expect(await screen.findByText("Only Members and Owners can do this")).toBeDefined();
    expect(screen.getByText("Viewers can't change categories.")).toBeDefined();
  });
});
