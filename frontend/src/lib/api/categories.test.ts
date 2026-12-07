/**
 * The categories area's calls: the path and the method of each, and the six shapes a screen must not
 * be free to invent.
 *
 * What is proved here is our own behaviour rather than the API's, as `identity.test.ts` proves the
 * identity area's. Five of these are decisions slice 4.7's backend half took, and a screen reaching
 * one of them wrongly would still talk to *something*: the month is a query word a request must state
 * (`CAT-R34`), a delete's target is a query word or absent (`CAT-R08`, `CAT-R09`), the report and the
 * application are one route with two answers (`CAT-R20`), the undo is addressed by the rule and the
 * application together (`CAT-R21`), and setting a category from the queue is the *transactions*
 * area's own edit with one field in it (`CAT-R25`, `ACC-R22`). `fetch` is stubbed with a real
 * `Response`, so the code under test reads an answer exactly as it does in a browser.
 */
import { setTransactionCategory } from "./accounts";
import {
  applyRule,
  createRuleFromTransaction,
  deleteCategory,
  leaveUncategorized,
  readMonthlyTotals,
  readReviewQueue,
  undoApplication,
} from "./categories";

function respond(body: unknown, status = 200): Response {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>();

beforeEach(() => {
  fetchMock.mockReset();
  fetchMock.mockImplementation(() => Promise.resolve(respond({})));
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

/** The call `index` was made with, which is one call per test unless a test says otherwise. */
function call(index = 0): [string, RequestInit] {
  const made = fetchMock.mock.calls[index];
  if (made === undefined) {
    throw new Error(`no call was made at ${String(index)}`);
  }
  return [String(made[0]), made[1] ?? {}];
}

function bodyOf(init: RequestInit): unknown {
  return init.body === undefined ? undefined : (JSON.parse(String(init.body)) as unknown);
}

describe("the categories client", () => {
  it("CAT-R11 reads the set, the queue and the rules from plain paths", async () => {
    await readReviewQueue({});
    expect(call()[0]).toBe("/api/review-queue");

    await readMonthlyTotals("2026-11");
    expect(call(1)[0]).toBe("/api/categories/totals?month=2026-11");
  });

  it("CAT-R34 asks for the month the screen states rather than one the server works out", async () => {
    await readMonthlyTotals("2026-12");
    expect(call()[0]).toBe("/api/categories/totals?month=2026-12");
  });

  it("CAT-R08 sends a delete's target as the query word it is", async () => {
    await deleteCategory("c-dining", "c-groceries");
    const [url, init] = call();
    expect(url).toBe("/api/categories/c-dining?target=c-groceries");
    expect(init.method).toBe("DELETE");
    expect(init.body).toBeUndefined();
  });

  it("CAT-R09 states no target at all where the member chose none", async () => {
    await deleteCategory("c-dining", null);
    expect(call()[0]).toBe("/api/categories/c-dining");
    expect(call()[1].method).toBe("DELETE");
  });

  it("CAT-R08 names nowhere-at-all as the word the API reads for it", async () => {
    await deleteCategory("c-dining", "uncategorized");
    expect(call()[0]).toBe("/api/categories/c-dining?target=uncategorized");
  });

  it("CAT-R20 sends the report and the application to one route, told apart by confirm", async () => {
    await applyRule("r-1", false);
    const [url, init] = call();
    expect(url).toBe("/api/category-rules/r-1/applications");
    expect(init.method).toBe("POST");
    expect(bodyOf(init)).toEqual({ confirm: false });

    await applyRule("r-1", true);
    expect(call(1)[0]).toBe("/api/category-rules/r-1/applications");
    expect(bodyOf(call(1)[1])).toEqual({ confirm: true });
  });

  it("CAT-R21 addresses the undo by the rule and the application, and answers with what came back", async () => {
    fetchMock.mockImplementation(() =>
      Promise.resolve(respond({ application_id: "app-9", restored: 35, transactions: ["t-1"] })),
    );
    const undone = await undoApplication("r-1", "app-9");
    const [url, init] = call();
    expect(url).toBe("/api/category-rules/r-1/applications/app-9");
    expect(init.method).toBe("DELETE");
    expect(undone.restored).toBe(35);
  });

  it("CAT-R18 sends the transaction a rule starts from, its category and its priority", async () => {
    await createRuleFromTransaction("t-1", "c-groceries", 10);
    const [url, init] = call();
    expect(url).toBe("/api/category-rules/from-transaction");
    expect(init.method).toBe("POST");
    expect(bodyOf(init)).toEqual({ transaction_id: "t-1", category_id: "c-groceries", priority: 10 });
  });

  it("CAT-R27 posts the one act that takes a row out of the queue, and sends no body", async () => {
    await leaveUncategorized("t-1");
    const [url, init] = call();
    expect(url).toBe("/api/review-queue/t-1/leave-uncategorized");
    expect(init.method).toBe("POST");
    expect(init.body).toBeUndefined();
  });

  it("CAT-R25 sets a category through the transaction's own edit, with the one field and no other", async () => {
    await setTransactionCategory("t-1", "c-dining");
    const [url, init] = call();
    expect(url).toBe("/api/transactions/t-1");
    expect(init.method).toBe("PATCH");
    // `ACC-R22`: what a request omits is what the row keeps, so the queue's act names its one field
    // and never the payee, the note or the report flag it was never shown.
    expect(bodyOf(init)).toEqual({ category_id: "c-dining" });
  });
});
