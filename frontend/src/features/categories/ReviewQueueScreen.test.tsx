/**
 * Transactions → To review: a paged, narrowable table whose rows are ticked and answered in bulk.
 *
 * `docs/mocks/phase-04-categories/review.html` and its `review-states.html` are the reference, and the
 * decisions this file holds are D39's (`docs/amendments/004-categories-the-review-queue-at-scale.md`,
 * `CAT-R25` re-worded): the queue is a table read a page at a time, it opens at twenty (D40), it is
 * narrowed by the list's own five controls (`CAT-R39`), and the presses above it answer the rows a
 * member ticked (`CAT-R40`). Since 2026-12-12 a row offers no picker of its own (`CAT-R25` amended by
 * `docs/amendments/004-categories-the-row-edits-and-the-bar-answers.md`): the bar over the ticked rows
 * is where a choice is made and recorded, and a row's own path to a category and its tags is its Edit
 * (`CAT-R42`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { NO_CATEGORY } from "../../lib/api/accounts";
import { callsTo, stubApi } from "../../test/apiFake";
import { READ_AT, THE_WINDOW_START } from "../../test/guide";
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

/** `TAG-R04`: one tag as the bar's picker is offered it — its name, its colour and its scope. */
function tag(
  id: string,
  name: string,
  color: string,
  categoryId: string | null,
  categoryName: string | null,
): Record<string, unknown> {
  return {
    id,
    name,
    color,
    category_id: categoryId,
    category_name: categoryName,
    created_at: "2026-11-29T12:00:00+00:00",
  };
}

const HORSE = tag("g-horse", "Horse", "chart-8", null, null);
const TAKEOUT = tag("g-takeout", "Takeout", "chart-5", "c-dining", "Dining");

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

/**
 * `CAT-R26`, `CAT-R38`: the queue's own count and the narrowing's total are two figures.
 *
 * The scope holds 412 waiting, this page holds two of them and the narrowing takes twenty-one pages —
 * which is what makes the difference visible in every test below.
 */
const QUEUE = {
  transactions: [HOMEDEPOT, COFFEE],
  page: { number: 1, per_page: 20, rows: 2, pages: 21 },
  total_count: 412,
  count: 412,
};

/** The queue as the API answers it, with a test's own overrides on top. */
function theQueue(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: viewer(member) },
    "GET /review-queue": { body: QUEUE },
    "GET /categories": { body: { categories: [HOUSING, SHOPPING, DINING] } },
    "GET /accounts": { body: { accounts: [] } },
    "GET /category-rules": { body: { rules: [rule(10, "ACTIVE"), rule(20, "PAUSED")] } },
    // `TAG-R23`: the bar's tag picker reads the household's own tags, so every test answers that
    // read; a test that needs tags to offer overrides it.
    "GET /tags": { body: { tags: [] } },
    ...routes,
  });
}

/**
 * The read a screen made, which is where the page, the size and the narrowings are visible.
 *
 * Since `GST-R14` the queue's own hint reads the same route once, narrowed to the household window, so
 * the helper answers with the read the **address** asked for: the one whose window is the address's
 * own — none at all, unless a test says the address carries one.
 */
function theRead(
  api: { calls: Parameters<typeof callsTo>[0] },
  from: string | null = null,
): URLSearchParams {
  const reads = callsTo(api.calls, "/review-queue").filter((one) => one.query.get("from") === from);
  const last = reads.at(-1);
  if (last === undefined) {
    throw new Error(`the queue was never read with from=${String(from)}`);
  }
  return last.query;
}

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

/** One waiting row: a table row now, named for what it holds (`CAT-R38`). */
function rowOf(description: string): HTMLElement {
  return screen.getByRole("row", { name: new RegExp(description) });
}

/** The words the bar's tag picker offers, in the order it offers them (`TAG-R13`). */
function tagWords(): string[] {
  const picker = screen.getByLabelText("The tag the press adds") as HTMLSelectElement;
  return [...picker.options].map((option) => option.textContent ?? "");
}

describe("the review queue", () => {
  it("CAT-R24 CAT-R38 draws a page of the waiting rows, newest first, and both figures", async () => {
    theQueue();
    mountScreen(<ReviewQueueScreen />);

    expect(await screen.findByText("HOMEDEPOT #4471")).toBeDefined();
    // The head is the first row; the page's rows follow it, in the order the API sent them.
    const rows = screen.getAllByRole("row").slice(1);
    expect(rows.map((row) => within(row).getByText(/HOMEDEPOT|COFFEE/).textContent)).toEqual([
      "HOMEDEPOT #4471",
      "SQ *COFFEE CO.",
    ]);
    // `CAT-R26` is the scope's figure and `CAT-R38` the narrowing's: two figures, two questions.
    const waiting = screen.getByText("Need a category").closest("div") as HTMLElement;
    expect(within(waiting).getByText("412")).toBeDefined();
    const matching = screen.getByText("Match your filters").closest("div") as HTMLElement;
    expect(within(matching).getByText("412")).toBeDefined();
  });

  it("CAT-R38 D40 opens at twenty and asks the read for no size of its own", async () => {
    const api = theQueue();
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    // The default is the API's own (`PER_PAGE = 20`, D40), so a queue nobody has sized states none.
    expect(theRead(api).get("per_page")).toBeNull();
    // And the pager reads the answer's own page rather than a number of the screen's making.
    expect(screen.getByText("Page 1 of 21 · 2 rows of 412")).toBeDefined();
    expect((screen.getByLabelText("Rows per page") as HTMLSelectElement).value).toBe("20");
    expect(screen.getByLabelText("Tick all 2 on this page")).toBeDefined();
  });

  it("CAT-R38 walks to another page in the address, and a page change forgets the ticks", async () => {
    let reads = 0;
    const api = theQueue({
      "GET /review-queue": () => {
        reads += 1;
        return reads === 1
          ? { body: QUEUE }
          : {
              body: {
                ...QUEUE,
                transactions: [COFFEE],
                page: { number: 2, per_page: 20, rows: 1, pages: 21 },
              },
            };
      },
    });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    fireEvent.click(screen.getByLabelText("Tick HOMEDEPOT #4471"));
    expect(screen.getByText("1 selected")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    await waitFor(() => {
      expect(theRead(api).get("page")).toBe("2");
    });
    // `CAT-R40`: a tick on a row nobody can see is a tick nobody can unmake.
    expect(await screen.findByText("0 selected")).toBeDefined();
    expect(screen.queryByText("HOMEDEPOT #4471")).toBeNull();
  });

  it("CAT-S35 draws every column at the same width on two pages of different descriptions", async () => {
    const LONG = {
      ...COFFEE,
      id: "t-3",
      description:
        "AMAZON MKTPLACE PMTS AMZN.COM/BILL WA ORDER 114-2290431-5501862 HOUSEHOLD SUPPLIES",
    };
    let reads = 0;
    theQueue({
      "GET /review-queue": () => {
        reads += 1;
        return reads === 1
          ? { body: QUEUE }
          : {
              body: {
                ...QUEUE,
                transactions: [LONG],
                page: { number: 2, per_page: 20, rows: 1, pages: 21 },
              },
            };
      },
    });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    // A column's width is read from the heading row when the layout is fixed, so the widths a page
    // draws are the heading cells' own: the description column names none and takes what is left.
    const widthsOf = (): string[] =>
      screen
        .getAllByRole("columnheader")
        .map((one) => one.className.split(" ").find((word) => word.startsWith("w-")) ?? "");
    const fixedWidths = ["w-10", "w-28", "", "w-60", "w-28", "w-48"];
    expect(screen.getByRole("table").className).toContain("table-fixed");
    expect(widthsOf()).toEqual(fixedWidths);
    // The last column is right-justified, heading and acts alike, so it sits over the pager.
    const lastHeading = screen.getByRole("columnheader", { name: "What you can do" });
    expect(lastHeading.className).toContain("text-right");
    // `CAT-R25` amended: the column's acts are the row's own two — its Edit and its *Make a rule* —
    // read from the span that holds them, because the picker and its Save are gone.
    const firstActs = within(rowOf("HOMEDEPOT")).getByLabelText("Edit").parentElement as HTMLElement;
    expect(firstActs.className).toContain("justify-end");
    expect([...firstActs.children].map((one) => one.getAttribute("aria-label"))).toEqual([
      "Edit",
      "Make a rule",
    ]);

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText(LONG.description)).toBeDefined();

    // The second page's far longer description moves no column: the table and its widths are the
    // first page's.
    expect(screen.getByRole("table").className).toContain("table-fixed");
    expect(widthsOf()).toEqual(fixedWidths);
    const secondActs = within(rowOf("AMAZON MKTPLACE")).getByLabelText("Edit")
      .parentElement as HTMLElement;
    expect(secondActs.className).toContain("justify-end");
  });

  it("ACC-R62 puts the queue's Amount heading over its figures, a table the rule does not name", async () => {
    theQueue();
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    // `ACC-R62`: a column that holds money is right-justified in its heading row as its figures are in
    // its rows. The requirement's own words then name three tables, and this is not one of them — its
    // first clause is about any column that holds money, which is the reading the transfer suggestions'
    // two *Amount* headings and this one are drawn under. The case is here to keep that reading
    // load-bearing rather than a matter of prose: a heading moved to the column's left edge, over the
    // width to the left of its figures, fails it.
    const heading = screen.getByRole("columnheader", { name: "Amount" });
    expect(heading.className).toContain("text-right");
    const figure = within(rowOf("HOMEDEPOT")).getByText("-$86.12").closest("td") as HTMLElement;
    expect(figure.className).toContain("text-right");
  });

  it("CAT-R39 narrows the queue and keeps the scope's count whole", async () => {
    let reads = 0;
    const api = theQueue({
      "GET /review-queue": () => {
        reads += 1;
        return reads === 1
          ? { body: QUEUE }
          : {
              body: {
                transactions: [],
                page: { number: 1, per_page: 20, rows: 0, pages: 1 },
                total_count: 0,
                count: 412,
              },
            };
      },
    });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    fireEvent.change(screen.getByLabelText("Find in the description, payee or note"), {
      target: { value: "Madrones" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Apply filters" }));

    await waitFor(() => {
      expect(theRead(api).get("text")).toBe("Madrones");
    });
    // `SPD-R25` with `CAT-R39`: the queue is not empty, this search is, so it is not called empty.
    expect(await screen.findByText("No rows match what you asked for")).toBeDefined();
    expect(screen.queryByText("Nothing to review")).toBeNull();
    const waiting = screen.getByText("Need a category").closest("div") as HTMLElement;
    expect(within(waiting).getByText("412")).toBeDefined();
  });

  it("CAT-R39 asks the API for the window under the words the API reads", async () => {
    const api = theQueue();
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    fireEvent.change(screen.getByLabelText("Posted from"), { target: { value: "2026-09-01" } });
    fireEvent.change(screen.getByLabelText("Posted to"), { target: { value: "2026-12-08" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply filters" }));

    await waitFor(() => {
      // `CAT-R39`'s window crosses under the words the API reads (`spendle.categories.api.queue`:
      // `Query(None, alias="from")` and `alias="to"`). Sent as `date_from`/`date_to` the narrowing
      // would be ignored, and the queue would answer with every waiting row as if nobody had asked.
      expect(theRead(api, "2026-09-01").get("from")).toBe("2026-09-01");
      expect(theRead(api, "2026-09-01").get("to")).toBe("2026-12-08");
      expect(theRead(api, "2026-09-01").get("date_from")).toBeNull();
      expect(theRead(api, "2026-09-01").get("date_to")).toBeNull();
    });
  });

  it("GST-S09 offers the household window as one press, says what waits outside it, and opens the queue narrowed to it", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.setSystemTime(new Date(READ_AT));
    const api = theQueue({
      "GET /review-queue": (call) =>
        call.query.get("from") === null
          ? {
              body: {
                transactions: [HOMEDEPOT, COFFEE],
                page: { number: 1, per_page: 20, rows: 2, pages: 301 },
                total_count: 6_012,
                count: 6_012,
              },
            }
          : {
              body: {
                transactions: [HOMEDEPOT],
                page: { number: 1, per_page: 10, rows: 1, pages: 124 },
                total_count: 1_240,
                count: 6_012,
              },
            },
    });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    // `GST-R14`: one line, naming what waits inside the window and what waits outside it.
    expect(screen.getByText(/Tip: start with the last 3 months \(1,240\)/)).toBeDefined();
    expect(screen.getByText(/4,772 more are older/)).toBeDefined();

    // The press is the queue's own narrowing, set in the address (`GST-R14`, `CAT-R39`).
    fireEvent.click(screen.getByRole("button", { name: "Show last 3 months" }));
    await waitFor(() => {
      expect(theRead(api, THE_WINDOW_START).get("from")).toBe(THE_WINDOW_START);
    });
    expect(await screen.findByText("HOMEDEPOT #4471")).toBeDefined();
  });

  it("GST-R15 draws no window hint once nothing waits inside the window", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.setSystemTime(new Date(READ_AT));
    theQueue({
      "GET /review-queue": (call) =>
        call.query.get("from") === null
          ? { body: QUEUE }
          : {
              body: {
                transactions: [],
                page: { number: 1, per_page: 10, rows: 0, pages: 0 },
                total_count: 0,
                count: 412,
              },
            },
    });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    await waitFor(() => {
      expect(screen.queryByText(/Tip: start with the last 3 months/)).toBeNull();
    });
  });

  it("GST-S11 draws no hint for a Viewer", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.setSystemTime(new Date(READ_AT));
    theQueue({}, PRIYA);
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    expect(screen.queryByText(/Tip: start with the last 3 months/)).toBeNull();
  });

  it("CAT-R40 one press sets a category for the rows a member ticked", async () => {
    const api = theQueue({
      "POST /review-queue/bulk": {
        body: { action: "SET_CATEGORY", answered: ["t-1", "t-2"], refused: [] },
      },
    });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    const bar = screen.getByText("0 selected").closest("div") as HTMLElement;
    // `CAT-R40`: *Uncategorized* is the picker's first entry, above the placeholder and above every
    // category, so the leaving is chosen there and the press beside it records it. Nothing is ticked,
    // so the press would do nothing and is not offered.
    const picker = within(bar).getByLabelText("The category the press sets") as HTMLSelectElement;
    expect([...picker.options].map((option) => option.textContent)).toEqual([
      "Uncategorized",
      "Choose a category…",
      "Housing",
      "Shopping",
      "Dining",
    ]);
    expect(
      (within(bar).getByRole("button", { name: "Set for 0 rows" }) as HTMLButtonElement).disabled,
    ).toBe(true);

    fireEvent.click(screen.getByLabelText("Tick all 2 on this page"));
    expect(screen.getByText("2 selected")).toBeDefined();
    fireEvent.change(screen.getByLabelText("The category the press sets"), {
      target: { value: "c-dining" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Set for 2 rows" }));

    await waitFor(() => {
      const [pressed] = callsTo(api.calls, "/review-queue/bulk");
      // One request, one act per row, and the rows are the ones ticked on the page shown.
      expect(pressed?.body).toEqual({
        action: "SET_CATEGORY",
        transaction_ids: ["t-1", "t-2"],
        category_id: "c-dining",
      });
    });
  });

  it("CAT-R40 names a refused row and leaves the answered ones standing", async () => {
    const api = theQueue({
      "POST /review-queue/bulk": {
        body: {
          action: "LEAVE_UNCATEGORIZED",
          answered: ["t-2"],
          refused: [
            {
              transaction_id: "t-1",
              code: "already_categorized",
              message: "That transaction already carries a category.",
            },
          ],
        },
      },
    });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    fireEvent.click(screen.getByLabelText("Tick all 2 on this page"));
    // `CAT-R40`: the leaving is chosen in the picker — its own first entry — and the press beside it
    // records it. The bar has one press for every answer now.
    fireEvent.change(screen.getByLabelText("The category the press sets"), {
      target: { value: NO_CATEGORY },
    });
    fireEvent.click(screen.getByRole("button", { name: "Set for 2 rows" }));

    await waitFor(() => {
      const [pressed] = callsTo(api.calls, "/review-queue/bulk");
      expect(pressed?.body).toEqual({
        action: "LEAVE_UNCATEGORIZED",
        transaction_ids: ["t-1", "t-2"],
      });
    });
    // The refusal is a fact about that row rather than about the press, so it is named beside it.
    expect(await screen.findByText(/That transaction already carries a category\./)).toBeDefined();
    // The answered row is gone from the next read, so its tick goes with it; the refused one keeps its.
    expect((screen.getByLabelText("Tick HOMEDEPOT #4471") as HTMLInputElement).checked).toBe(true);
    expect((screen.getByLabelText("Tick SQ *COFFEE CO.") as HTMLInputElement).checked).toBe(false);
    expect(screen.getByText("1 selected")).toBeDefined();
  });

  it("CAT-R25 CAT-S23 records the row's own choice, and only when the press is made", async () => {
    let reads = 0;
    const api = theQueue({
      "GET /review-queue": () => {
        reads += 1;
        return reads === 1
          ? { body: QUEUE }
          : {
              body: {
                ...QUEUE,
                transactions: [COFFEE],
                page: { number: 1, per_page: 20, rows: 1, pages: 21 },
                total_count: 411,
                count: 411,
              },
            };
      },
      "POST /review-queue/bulk": {
        body: { action: "SET_CATEGORY", answered: ["t-1"], refused: [] },
      },
    });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    // `CAT-R25` amended: a row offers no picker and no Save of its own, so what a member chooses for
    // one row is chosen in the bar over the ticked rows — and the row's own path to its editor is
    // still there beside it (`CAT-R42`).
    const row = rowOf("HOMEDEPOT");
    expect(within(row).queryByLabelText(/Category for HOMEDEPOT/)).toBeNull();
    expect(within(row).queryByRole("button", { name: "Save" })).toBeNull();
    expect(within(row).getByLabelText("Edit")).toBeDefined();
    fireEvent.click(screen.getByLabelText("Tick HOMEDEPOT #4471"));

    const picker = screen.getByLabelText("The category the press sets") as HTMLSelectElement;
    // The bar's picker names the leaving first and then the categories (`CAT-R40`), and the press
    // beside it is what records whichever of them a member chose.
    expect([...picker.options].map((option) => option.textContent)).toEqual([
      "Uncategorized",
      "Choose a category…",
      "Housing",
      "Shopping",
      "Dining",
    ]);
    // A choice records nothing on its own, so the press waits until the picker changes.
    expect(
      (screen.getByRole("button", { name: "Set for 1 row" }) as HTMLButtonElement).disabled,
    ).toBe(true);
    fireEvent.change(picker, { target: { value: "c-housing" } });
    expect(
      (screen.getByRole("button", { name: "Set for 1 row" }) as HTMLButtonElement).disabled,
    ).toBe(false);
    // `CAT-R40` with `CAT-R25`: the press reads the count it acts on, and a count of one reads the
    // singular (`docs/mocks/phase-18-review-rows-and-list-columns/review-one-row.html`).
    fireEvent.click(screen.getByRole("button", { name: "Set for 1 row" }));

    await waitFor(() => {
      const [pressed] = callsTo(api.calls, "/review-queue/bulk");
      // `CAT-R40` with `ACC-R22`: one request naming the one ticked row, and the one field — so a
      // payee or a note is never erased by this act.
      expect(pressed?.body).toEqual({
        action: "SET_CATEGORY",
        transaction_ids: ["t-1"],
        category_id: "c-housing",
      });
    });
    expect(screen.queryByText("HOMEDEPOT #4471")).toBeNull();
    const waiting = screen.getByText("Need a category").closest("div") as HTMLElement;
    expect(within(waiting).getByText("411")).toBeDefined();
  });

  it("CAT-R25 CAT-R27 CAT-S24 leaves a row uncategorized from the bar's own press", async () => {
    let reads = 0;
    const api = theQueue({
      "GET /review-queue": () => {
        reads += 1;
        return reads === 1
          ? { body: QUEUE }
          : {
              body: {
                ...QUEUE,
                transactions: [COFFEE],
                page: { number: 1, per_page: 20, rows: 1, pages: 21 },
                total_count: 411,
                count: 411,
              },
            };
      },
      "POST /review-queue/bulk": {
        body: { action: "LEAVE_UNCATEGORIZED", answered: ["t-1"], refused: [] },
      },
    });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    // The instant button the mock's change removed is gone, with its own one-click risk — and the
    // row's picker went with it, so `CAT-R27`'s explicit leaving is reached from the bar over the
    // ticked rows: tick the one row, choose *Uncategorized*, press the bar's own press.
    expect(screen.queryByRole("button", { name: "Leave uncategorized" })).toBeNull();
    expect(
      within(rowOf("HOMEDEPOT")).queryByLabelText(/Category for HOMEDEPOT/),
    ).toBeNull();
    fireEvent.click(screen.getByLabelText("Tick HOMEDEPOT #4471"));
    fireEvent.change(screen.getByLabelText("The category the press sets"), {
      target: { value: NO_CATEGORY },
    });
    fireEvent.click(screen.getByRole("button", { name: "Set for 1 row" }));

    await waitFor(() => {
      const [pressed] = callsTo(api.calls, "/review-queue/bulk");
      // One request naming the one ticked row, with the leaving as its action (`CAT-R40`).
      expect(pressed?.body).toEqual({
        action: "LEAVE_UNCATEGORIZED",
        transaction_ids: ["t-1"],
      });
    });
    // The box that announced the leaving is gone with the panel of explanation, so what says the act
    // landed is the row itself: the read that follows the act is what takes it out of the queue.
    await waitFor(() => {
      expect(screen.queryByText("HOMEDEPOT #4471")).toBeNull();
    });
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

  it("CAT-R28 a Viewer reads the page and is offered no tick and no press", async () => {
    theQueue({}, PRIYA);
    mountScreen(<ReviewQueueScreen />);

    expect(await screen.findByText("HOMEDEPOT #4471")).toBeDefined();
    // The controls are absent rather than disabled, because a control that cannot be used is a lie.
    expect(screen.queryAllByRole("checkbox")).toEqual([]);
    expect(screen.queryByLabelText("The category the press sets")).toBeNull();
    expect(screen.queryByLabelText("Category for HOMEDEPOT #4471")).toBeNull();
    expect(screen.queryByRole("button", { name: "Save" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Make a rule" })).toBeNull();
    expect(screen.getByText("You can read the queue, but not answer it")).toBeDefined();
    // Reading is what a Viewer has, and it keeps it: the page, its rows and its figures are drawn.
    expect(screen.getByText("-$86.12")).toBeDefined();
    expect(screen.getByText("Page 1 of 21 · 2 rows of 412")).toBeDefined();
  });

  it("says the queue is empty only when the scope's own count is nought", async () => {
    theQueue({
      "GET /review-queue": {
        body: {
          transactions: [],
          page: { number: 1, per_page: 20, rows: 0, pages: 1 },
          total_count: 0,
          count: 0,
        },
      },
    });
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

  it("SPD-R37 names the row's two icon presses in their words, for a reader and on hover", async () => {
    theQueue();
    mountScreen(<ReviewQueueScreen />);

    // Waited for, because the row is a fact about the read rather than of the first paint.
    await screen.findByText("HOMEDEPOT #4471");
    const row = rowOf("HOMEDEPOT");
    // `CAT-R25` amended: the row's two presses are its Edit and its *Make a rule*, and each carries
    // its words as its accessible name and its tooltip (`SPD-R37`). The Save it used to carry went
    // with the picker that chose what to save.
    expect(within(row).queryByRole("button", { name: "Save" })).toBeNull();
    for (const act of ["Edit", "Make a rule"]) {
      const control = within(row).getByLabelText(act);
      expect(control.getAttribute("title")).toBe(act);
    }
    // The bar's presses and its picker keep their words: a count and a sentence are not a name.
    expect(screen.getByRole("button", { name: /^Set for \d+ rows$/ })).toBeDefined();
  });
  it("CAT-S39 CAT-R42 offers each row an Edit control that opens its own editor", async () => {
    theQueue();
    mountScreen(<ReviewQueueScreen />, {
      at: "/transactions/review?page=2",
      route: "/transactions/review",
    });

    // Waited for, because the row is a fact about the read rather than of the first paint.
    await screen.findByText("HOMEDEPOT #4471");
    const row = rowOf("HOMEDEPOT");
    const edit = within(row).getByLabelText("Edit");
    // `CAT-R42` with `SPD-R37`: its words are its accessible name and its tooltip.
    expect(edit.getAttribute("title")).toBe("Edit");
    // Before the row's *Make a rule*, which is where the amendment of 2026-12-12 put it: the row's
    // picker and its Save used to stand between the two.
    const acts = edit.parentElement as HTMLElement;
    expect([...acts.children].map((one) => one.getAttribute("aria-label"))).toEqual([
      "Edit",
      "Make a rule",
    ]);
    // The address carries this queue, on this page, so the editor's Save comes back to it.
    expect(decodeURIComponent(edit.getAttribute("href") ?? "")).toBe(
      "/transactions/t-1/edit?from=/transactions/review?page=2",
    );
  });

  it("CAT-S39 offers a Viewer no Edit control", async () => {
    theQueue({}, PRIYA);
    mountScreen(<ReviewQueueScreen />);

    await screen.findByText("HOMEDEPOT #4471");
    expect(within(rowOf("HOMEDEPOT")).queryByLabelText("Edit")).toBeNull();
  });

  it("TAG-S27 offers the tags in scope for the category the picker holds", async () => {
    theQueue({ "GET /tags": { body: { tags: [HORSE, TAKEOUT] } } });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    // Nothing is chosen yet, so the tags in scope are the global ones alone (`TAG-R11`).
    expect(tagWords()).toEqual(["Choose a tag…", "Horse (Slate)"]);
    // `TAG-R13`: with Dining chosen, Dining's own tag is in scope too, offered beside the global one.
    fireEvent.change(screen.getByLabelText("The category the press sets"), {
      target: { value: "c-dining" },
    });
    expect(tagWords()).toEqual(["Choose a tag…", "Horse (Slate)", "Takeout (Lime)"]);

    // A tag the bar holds is dropped when the category it is tied to leaves the picker, because it is
    // no longer in scope for the rows the press is about to answer (`TAG-R11`, `TAG-R15`).
    fireEvent.change(screen.getByLabelText("The tag the press adds"), {
      target: { value: "g-takeout" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add Tag" }));
    expect(screen.getByLabelText("Take the tag Takeout off the press")).toBeDefined();
    fireEvent.change(screen.getByLabelText("The category the press sets"), {
      target: { value: "c-shopping" },
    });
    expect(screen.queryByLabelText("Take the tag Takeout off the press")).toBeNull();
    expect(tagWords()).toEqual(["Choose a tag…", "Horse (Slate)"]);
  });

  it("TAG-R23 sends the tags the bar holds with the press", async () => {
    const api = theQueue({
      "GET /tags": { body: { tags: [HORSE] } },
      "POST /review-queue/bulk": {
        body: { action: "SET_CATEGORY", answered: ["t-1", "t-2"], refused: [] },
      },
    });
    mountScreen(<ReviewQueueScreen />);
    await screen.findByText("HOMEDEPOT #4471");

    fireEvent.click(screen.getByLabelText("Tick all 2 on this page"));
    fireEvent.change(screen.getByLabelText("The category the press sets"), {
      target: { value: "c-housing" },
    });
    // Nothing is recorded while the pills stand in the bar: *Add Tag* puts the tag on the bar, and the
    // press is what records it (`CAT-R25`).
    expect(callsTo(api.calls, "/review-queue/bulk")).toHaveLength(0);
    fireEvent.change(screen.getByLabelText("The tag the press adds"), {
      target: { value: "g-horse" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add Tag" }));
    expect(callsTo(api.calls, "/review-queue/bulk")).toHaveLength(0);

    // The pills stand to the left of the category picker, and the bar's controls are right-justified,
    // so a pill added later moves the ones before it to the left.
    const pills = screen.getByRole("list", { name: "Tags the press adds" });
    const categoryPicker = screen.getByLabelText("The category the press sets");
    expect(
      pills.compareDocumentPosition(categoryPicker) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    const actions = pills.parentElement as HTMLElement;
    expect(actions.className).toContain("justify-end");

    fireEvent.click(screen.getByRole("button", { name: "Set for 2 rows" }));

    await waitFor(() => {
      const [pressed] = callsTo(api.calls, "/review-queue/bulk");
      expect(pressed?.body).toEqual({
        action: "SET_CATEGORY",
        transaction_ids: ["t-1", "t-2"],
        category_id: "c-housing",
        tag_ids: ["g-horse"],
      });
    });
    // The press records the tags, so the bar holds none of them afterwards.
    await waitFor(() => {
      expect(screen.queryByRole("list", { name: "Tags the press adds" })).toBeNull();
    });
  });

});
