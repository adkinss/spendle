/**
 * Transactions → To review: the queue, the two acts in a row, and the three states.
 *
 * `docs/mocks/phase-04-categories/review.html` is the reference. Its two decisions this file holds
 * are decision 2 — the queue lives in the money area, as this destination's third sub-navigation item
 * (`CAT-R26`) — and decision 4, that the row's one action is in the row: setting a category, or making
 * a rule from that transaction, without leaving the queue (`CAT-R25`, `CAT-R18`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { ReviewQueueScreen } from "./ReviewQueueScreen";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
};
const PRIYA = {
  ...SAM,
  id: "m-2",
  login_name: "priya",
  display_name: "Priya Nair",
  role: "VIEWER",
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

function category(id: string, name: string): Record<string, unknown> {
  return {
    id,
    name,
    kind: "EXPENSE",
    color: "chart-5",
    created_at: "2026-10-01T12:00:00+00:00",
  };
}

const HOUSING = category("c-housing", "Housing");
const SHOPPING = category("c-shopping", "Shopping");
const DINING = category("c-dining", "Dining");

function rule(priority: number, state: string): Record<string, unknown> {
  return {
    id: `r-${String(priority)}`,
    category_id: "c-dining",
    priority,
    state,
    created_at: "2026-11-29T12:00:00+00:00",
    description_test: "CONTAINS",
    description_value: "COFFEE",
    payee_test: null,
    payee_value: null,
    amount_min_minor: null,
    amount_max_minor: null,
    account_id: null,
  };
}

const HOMEDEPOT = {
  id: "t-1",
  posted_date: "2026-11-30",
  description: "HOMEDEPOT #4471",
  account_id: "a-1",
  account_name: "Visa ··4412",
  amount_minor: -8612,
  origin: "SYNC",
};

const COFFEE = {
  id: "t-2",
  posted_date: "2026-11-29",
  description: "SQ *COFFEE CO.",
  account_id: "a-2",
  account_name: "Everyday Checking",
  amount_minor: -475,
  origin: "SYNC",
};

const QUEUE = { transactions: [HOMEDEPOT, COFFEE], count: 12 };

/** The queue as the API answers it, with a test's own overrides on top. */
function theQueue(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: viewer(member) },
    "GET /review-queue": { body: QUEUE },
    "GET /categories": { body: { categories: [HOUSING, SHOPPING, DINING] } },
    "GET /category-rules": { body: { rules: [rule(10, "ACTIVE"), rule(20, "PAUSED")] } },
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

/** One row of the queue: the mock draws it as a grid of five cells, named for what it holds. */
function rowOf(description: string): HTMLElement {
  return screen.getByRole("group", { name: new RegExp(description) });
}

describe("the review queue", () => {
  it("CAT-R24 CAT-R26 draws the waiting rows newest first with the count of them", async () => {
    theQueue();
    mountScreen(<ReviewQueueScreen />);

    expect(await screen.findByText("HOMEDEPOT #4471")).toBeDefined();
    const rows = screen.getAllByRole("group", { name: /·/ });
    expect(rows.map((row) => within(row).getByText(/HOMEDEPOT|COFFEE/).textContent)).toEqual([
      "HOMEDEPOT #4471",
      "SQ *COFFEE CO.",
    ]);
    // `CAT-R26`: the count is the API's, and it is over the viewer's whole scope.
    const waiting = screen.getByText("Waiting for a category").closest("div") as HTMLElement;
    expect(within(waiting).getByText("12")).toBeDefined();
  });

  it("CAT-R25 CAT-S23 sets a category from the row, and the row leaves the queue", async () => {
    let reads = 0;
    const api = theQueue({
      // The queue is read again after the act, and what it answers is a smaller one.
      "GET /review-queue": () => {
        reads += 1;
        return reads === 1 ? { body: QUEUE } : { body: { transactions: [COFFEE], count: 11 } };
      },
      "PATCH /transactions/t-1": { body: { transaction: { id: "t-1", category_id: "c-housing" } } },
    });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    const row = rowOf("HOMEDEPOT");
    fireEvent.change(within(row).getByLabelText("Category for HOMEDEPOT #4471"), {
      target: { value: "c-housing" },
    });
    fireEvent.click(within(row).getByRole("button", { name: "Save" }));

    await waitFor(() => {
      const [changed] = callsTo(api.calls, "/transactions/t-1");
      // `CAT-R25` with `ACC-R22`: one field, so a payee or a note is never erased by this act.
      expect(changed?.body).toEqual({ category_id: "c-housing" });
    });
    expect(await screen.findByText("11")).toBeDefined();
    expect(screen.queryByText("HOMEDEPOT #4471")).toBeNull();
  });

  it("CAT-R18 CAT-S16 makes a rule from the row, from the facts the row holds", async () => {
    const api = theQueue({
      "POST /category-rules/from-transaction": {
        status: 201,
        body: { rule: { ...rule(30, "ACTIVE"), id: "r-30" } },
      },
    });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    fireEvent.click(within(rowOf("HOMEDEPOT")).getByRole("button", { name: "Make a rule" }));

    // The conditions are the transaction's own facts, and the member states the other two.
    const panel = screen.getByRole("group", { name: /rule from HOMEDEPOT/ });
    expect(within(panel).getByText(/HOMEDEPOT #4471/)).toBeDefined();
    expect(within(panel).getByText(/Visa ··4412/)).toBeDefined();
    fireEvent.change(within(panel).getByLabelText("Category the rule assigns"), {
      target: { value: "c-shopping" },
    });
    fireEvent.change(within(panel).getByLabelText("Priority"), { target: { value: "30" } });
    fireEvent.click(within(panel).getByRole("button", { name: "Create the rule" }));

    await waitFor(() => {
      const [made] = callsTo(api.calls, "/category-rules/from-transaction");
      expect(made?.body).toEqual({
        transaction_id: "t-1",
        category_id: "c-shopping",
        priority: 30,
      });
    });
  });

  it("CAT-R27 CAT-S24 leaves a row uncategorized on purpose, and it leaves the queue", async () => {
    let reads = 0;
    const api = theQueue({
      "GET /review-queue": () => {
        reads += 1;
        return reads === 1 ? { body: QUEUE } : { body: { transactions: [COFFEE], count: 11 } };
      },
      "POST /review-queue/t-1/leave-uncategorized": { status: 204 },
    });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    fireEvent.click(within(rowOf("HOMEDEPOT")).getByRole("button", { name: "Leave uncategorized" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/review-queue/t-1/leave-uncategorized").length).toBe(1);
    });
    expect(await screen.findByText(/Left uncategorized on purpose/)).toBeDefined();
    expect(screen.queryByText("HOMEDEPOT #4471")).toBeNull();
  });

  it("CAT-R28 a Viewer reads the queue and is offered no act in it", async () => {
    theQueue({}, PRIYA);
    mountScreen(<ReviewQueueScreen />);

    expect(await screen.findByText("HOMEDEPOT #4471")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Save" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Make a rule" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Leave uncategorized" })).toBeNull();
    expect(screen.getByText("Read the queue, change nothing in it")).toBeDefined();
    // Reading is what a Viewer has, and it keeps it: the rows and their amounts are drawn.
    expect(screen.getByText("-$86.12")).toBeDefined();
  });

  it("says so when every transaction in your scope carries a category", async () => {
    theQueue({ "GET /review-queue": { body: { transactions: [], count: 0 } } });
    mountScreen(<ReviewQueueScreen />);

    expect(await screen.findByText("Nothing to review")).toBeDefined();
  });

  it("shows a failed read as a banner and offers to try it again", async () => {
    theQueue({
      "GET /review-queue": {
        status: 500,
        body: { error: { code: "boom", message: "The queue could not be read." } },
      },
    });
    mountScreen(<ReviewQueueScreen />);

    expect(await screen.findByText("The queue could not be read")).toBeDefined();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
  });
});
