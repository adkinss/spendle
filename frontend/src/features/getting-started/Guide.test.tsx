/**
 * The getting-started guide, over the stubbed API: the nine steps, what decides each one, and the
 * situations a household meets.
 *
 * `docs/mocks/phase-14-getting-started/` is the reference for every pixel, and `specs/012` is what
 * these tests are derived from: the steps and their order (`GST-S01`), the figures their sentences
 * carry (`GST-S02`), a read that has not answered (`GST-S03`), a Member and a Viewer (`GST-S04`,
 * `GST-S05`), the progress (`GST-S06`, `GST-S07`), the hiding (`GST-S08`), the requests the guide
 * makes (`GST-S12`), a household with no connection (`GST-S13`) and a household whose only pairs are
 * paid through a wallet (`GST-S14`).
 *
 * **What this file proves that no capture can:** that a step is done because the household's own data
 * says so and never because a member pressed something (`GST-R02`) — there is no tick anywhere on the
 * page — and that a read which has not answered is counted neither as done nor as to do (`GST-R05`,
 * `GST-R19`).
 *
 * The card on the Dashboard and the member's menu entry are `DashboardCard`'s and `UserMenu`'s own
 * halves of `GST-S05` to `S08`, tested where they are drawn.
 */
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi, type Reply } from "../../test/apiFake";
import {
  A_MEMBER,
  A_VIEWER,
  NO_PAIRS,
  NO_PURCHASES,
  READ_AT,
  THE_FILE_CONNECTION,
  THE_OWNER,
  THE_WINDOW_START,
  THREE_PURCHASES,
  theFinishedHousehold,
  theGuideApi,
} from "../../test/guide";
import { mountScreen } from "../../test/mount";
import { GettingStartedScreen } from "./GettingStartedScreen";
import { GUIDE_HIDDEN_KEY, showGuide } from "./hiding";

/** The one step a title names, found as the item a screener reads it as. */
function theStep(number: number, title: string): HTMLElement {
  return screen.getByRole("listitem", { name: `${String(number)}. ${title}` });
}

function openThePage(
  viewer = THE_OWNER,
  overrides: Record<string, Reply> = {},
): ReturnType<typeof stubApi> {
  const api = stubApi(theGuideApi(viewer, overrides));
  mountScreen(<GettingStartedScreen />, { route: "/getting-started", at: "/getting-started" });
  return api;
}

/** The nine titles, in the order `GST-R01` gives them. */
const THE_NINE = [
  "Add your accounts",
  "Choose accounts to track",
  "Run your first sync",
  "Import older history",
  // `GST-R01` step 5 as restated on 2026-12-12 (`docs/amendments/002-...`): the step counts both kinds
  // of pair, so its words name the pairs rather than the transfers alone.
  "Link the pairs between your accounts",
  "Categorize the last 3 months",
  "Categorize the rest",
  "Confirm your bills",
  "Add rules",
] as const;

beforeEach(() => {
  // The guide is read on a fixed day, so the household window is the drawing's own (`SPD-R06`).
  vi.useFakeTimers({ shouldAdvanceTime: true });
  vi.setSystemTime(new Date(READ_AT));
});

afterEach(() => {
  // The hiding is remembered in the browser, and the store is the module's: each test starts shown.
  showGuide();
  window.localStorage.clear();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  cleanup();
});

describe("the getting started guide", () => {
  it("GST-S01 offers the nine steps in the order of the specification, and none can be ticked by hand", async () => {
    openThePage();
    // The progress reads eight only once every counted step has answered, so it is the settle signal.
    await screen.findByText("3 of 8 done");

    expect(screen.getAllByRole("listitem").map((one) => one.getAttribute("aria-label"))).toEqual(
      THE_NINE.map((title, index) => `${String(index + 1)}. ${title}`),
    );

    // The drawing's own household: the first three done, the optional step optional, the rest to do.
    expect(within(theStep(1, THE_NINE[0])).getByText("Done")).toBeDefined();
    expect(within(theStep(2, THE_NINE[1])).getByText("Done")).toBeDefined();
    expect(within(theStep(3, THE_NINE[2])).getByText("Done")).toBeDefined();
    expect(within(theStep(4, THE_NINE[3])).getByText("Optional")).toBeDefined();
    expect(within(theStep(5, THE_NINE[4])).getByText("To do")).toBeDefined();
    expect(within(theStep(6, THE_NINE[5])).getByText("To do")).toBeDefined();
    expect(within(theStep(7, THE_NINE[6])).getByText("To do")).toBeDefined();
    expect(within(theStep(8, THE_NINE[7])).getByText("To do")).toBeDefined();
    expect(within(theStep(9, THE_NINE[8])).getByText("To do")).toBeDefined();

    // `GST-R02`: a step is done because the household's data says so. Nothing on the page is a press
    // that could tick one — no checkbox, no radio, no switch.
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.queryByRole("radio")).toBeNull();

    // `GST-R20`: step 4 is named Optional and is not counted, so three of the eight count.
    expect(screen.getByText("3 of 8 done")).toBeDefined();
  });

  it("GST-R01 opens the first connection's Edit page from the step that chooses accounts", async () => {
    openThePage();
    await screen.findByText("3 of 8 done");

    // `GST-R01` step 2 as restated on 2026-12-12 (`docs/amendments/003-...`): the choice of accounts is
    // one panel of the connection's Edit page, so the step opens Edit rather than the address that held
    // the choice on its own (`map-accounts`, which leads to Edit).
    expect(
      within(theStep(2, THE_NINE[1]))
        .getByRole("link", { name: "Choose accounts" })
        .getAttribute("href"),
    ).toBe("/settings/connections/conn-1/edit");
  });

  it("GST-R01 PPL-R23 counts a connection by file's import as the sync step 3 asks for", async () => {
    // `GST-R01` step 3 as amended on 2026-12-13: the connection has synced successfully once, or — for
    // a connection by file — has imported a file once (`PPL-R23`), which is the same fact written by a
    // different act. Nothing else about the step changes, and the guide reads no new route for it.
    openThePage(THE_OWNER, { "GET /connections": { body: THE_FILE_CONNECTION } });
    await screen.findByText("3 of 8 done");

    expect(within(theStep(3, THE_NINE[2])).getByText("Done")).toBeDefined();
  });

  it("GST-R01 leaves step 3 to do while a connection by file has imported nothing", async () => {
    // The other half of the same rule: a connection by file that has taken no file has no last
    // successful sync, so the step is to do rather than done.
    openThePage(THE_OWNER, {
      "GET /connections": {
        body: {
          connections: THE_FILE_CONNECTION.connections.map((one) => ({
            ...one,
            last_successful_sync_at: null,
          })),
        },
      },
    });
    await screen.findByText("2 of 8 done");

    expect(within(theStep(3, THE_NINE[2])).getByText("To do")).toBeDefined();
  });

  it("GST-S02 names the figure that is waiting in the sentences of the steps that have one", async () => {
    openThePage();
    await screen.findByText("3 of 8 done");

    expect(within(theStep(5, THE_NINE[4])).getByText(/214 pairs to review/)).toBeDefined();
    expect(within(theStep(6, THE_NINE[5])).getByText(/1,240 to go/)).toBeDefined();
    expect(within(theStep(7, THE_NINE[6])).getByText(/6,012 left/)).toBeDefined();
  });

  it("GST-S03 says Checking… while a read is on its way, and counts only the steps that have been read", async () => {
    openThePage(THE_OWNER, {
      "GET /transfers/suggestions": {
        afterMs: 60_000,
        then: { body: { suggestions: [], page: { number: 1, per_page: 20, rows: 0, pages: 0 }, total_count: 214 } },
      },
    });
    await screen.findByText("3 of 7 done");

    // The pairs' own read has not answered, so its step is neither done nor to do — and the progress
    // is over the seven steps that have answered rather than over all eight.
    expect(within(theStep(5, THE_NINE[4])).getByText("Checking…")).toBeDefined();
  });

  it("GST-S03 says Couldn't check when a read failed, and never counts it as done", async () => {
    openThePage(THE_OWNER, {
      "GET /transfers/suggestions": {
        status: 500,
        body: { error: { code: "read_failed", message: "the pairs could not be read" } },
      },
    });
    await screen.findByText("3 of 7 done");

    const step = theStep(5, THE_NINE[4]);
    expect(within(step).getByText("Couldn't check")).toBeDefined();
    expect(within(step).queryByText("Done")).toBeNull();
    expect(within(step).queryByText("To do")).toBeNull();
    // The card says it once, in the guide's own words (`GST-R05`).
    const card = screen.getByRole("region", { name: "Getting started" });
    expect(within(card).getByText("We couldn't check 1 step. It isn't counted either way.")).toBeDefined();
  });

  it("GST-S04 tells a Member which steps are the household's Owner's, and offers them no control", async () => {
    openThePage(A_MEMBER);
    await screen.findByText("3 of 8 done");

    for (const [number, title] of [
      [1, THE_NINE[0]],
      [2, THE_NINE[1]],
      [3, THE_NINE[2]],
    ] as const) {
      const step = theStep(number, title);
      expect(within(step).getByText("Owner only")).toBeDefined();
      expect(within(step).getByText("Ask your household's Owner to do this")).toBeDefined();
      // `GST-R08`: no control that would lead to a refusal.
      expect(within(step).queryByRole("link")).toBeNull();
      expect(within(step).queryByRole("button")).toBeNull();
    }

    // Steps 4 to 9 are theirs to do, so the step that is waiting carries the way to it.
    expect(
      within(theStep(5, THE_NINE[4])).getByRole("link", { name: "Review transfers" }),
    ).toBeDefined();
  });

  it("GST-S05 draws no step at all for a Viewer", async () => {
    const api = openThePage(A_VIEWER);
    await screen.findByText(/Viewers don't see the guide/);

    expect(screen.queryAllByRole("listitem")).toHaveLength(0);
    expect(screen.queryByText("3 of 8 done")).toBeNull();
    // `GST-R07`: every step is a change a Viewer cannot make, so nothing of the guide is read either.
    expect(api.calls.filter((one) => one.path !== "/me")).toEqual([]);
  });

  it("GST-S06 draws all nine steps with their states, and the progress the household has reached", async () => {
    openThePage();
    await screen.findByText("3 of 8 done");

    expect(screen.getAllByRole("listitem")).toHaveLength(9);
    // The card opens the first step that is not done, with that step's own sentence and its control.
    const card = screen.getByRole("region", { name: "Getting started" });
    expect(
      within(card).getByText(
        "Next: Paying a card or moving money to savings isn't spending. 214 pairs to review.",
      ),
    ).toBeDefined();
    expect(within(card).getByRole("link", { name: "Review transfers" })).toBeDefined();
  });

  it("GST-S07 says so once every step that can be done is done", async () => {
    openThePage(THE_OWNER, theFinishedHousehold());
    await screen.findByText("You're all set");

    expect(screen.getByText("8 of 8 done")).toBeDefined();
    expect(screen.getByText("Your Dashboard, Forecast and Insights are ready.")).toBeDefined();
    expect(screen.getByRole("link", { name: "Go to Dashboard" })).toBeDefined();
    // Nothing is left to do, so no step is waiting.
    expect(screen.queryByText("To do")).toBeNull();
  });

  it("GST-S08 hides the guide from the page, remembers it in the browser, and brings it back when the page is opened", async () => {
    openThePage();
    await screen.findByText("3 of 8 done");

    fireEvent.click(screen.getByRole("button", { name: "Hide guide" }));
    expect(window.localStorage.getItem(GUIDE_HIDDEN_KEY)).toBe("yes");

    // `GST-R12`: opening the page is what brings the guide back, and that is remembered too.
    cleanup();
    openThePage();
    await screen.findByText("3 of 8 done");
    expect(window.localStorage.getItem(GUIDE_HIDDEN_KEY)).toBeNull();
  });

  it("GST-S12 asks only the questions the application already asks, and finds the hiding in the browser", async () => {
    const api = openThePage();
    await screen.findByText("3 of 8 done");

    expect([...new Set(api.calls.map((one) => one.path))].sort()).toEqual([
      "/accounts",
      "/bill-candidates",
      "/bills",
      "/category-rules",
      "/connections",
      "/connections/conn-1/reported-accounts",
      "/me",
      "/paid-through/suggestions",
      "/review-queue",
      "/transactions",
      "/transfers/suggestions",
    ]);
    // The window the guide asks about is the household's own (`GST-R03`, `SPD-R06`), under the words
    // the API reads it by (D52).
    expect(callsTo(api.calls, "/review-queue")[0]?.query.get("from")).toBe(THE_WINDOW_START);
    // `GST-R18`: whether the guide is hidden is this browser's business, so no answer carries it.
    expect(api.calls.every((one) => !one.query.has("hidden") && !one.query.has("guide"))).toBe(true);
  });

  it("GST-S13 reads steps 2 and 3 as Optional for a household with no connection, and counts six steps", async () => {
    openThePage(THE_OWNER, { "GET /connections": { body: { connections: [] } } });
    await screen.findByRole("listitem", { name: "5. Link the pairs between your accounts" });

    // `GST-R20`: nothing to choose and nothing to sync, so neither step keeps the guide unfinished.
    expect(within(theStep(2, THE_NINE[1])).getByText("Optional")).toBeDefined();
    expect(within(theStep(3, THE_NINE[2])).getByText("Optional")).toBeDefined();
    expect(screen.getByText("1 of 6 done")).toBeDefined();
    // No connection is a fact, not a failure, so nothing says a step could not be checked.
    expect(screen.queryByText(/We couldn't check/)).toBeNull();
  });

  it("GST-S13 reads steps 2 and 3 as Couldn't check when the connections read failed, and counts neither", async () => {
    openThePage(THE_OWNER, {
      "GET /connections": {
        status: 500,
        body: { error: { code: "read_failed", message: "the connections could not be read" } },
      },
    });
    await screen.findByRole("listitem", { name: "5. Link the pairs between your accounts" });

    expect(within(theStep(2, THE_NINE[1])).getByText("Couldn't check")).toBeDefined();
    expect(within(theStep(3, THE_NINE[2])).getByText("Couldn't check")).toBeDefined();
    // A failed read never says a household has nothing to do, and is counted neither way.
    expect(screen.getByText("1 of 6 done")).toBeDefined();
  });

  it("waits for the answers rather than drawing a nought while they are on their way", async () => {
    openThePage();
    await waitFor(() => {
      expect(screen.queryByText(/of \d+ done/)).not.toBeNull();
    });
    expect(screen.queryByText("0 of 0 done")).toBeNull();
  });

  it("GST-S14 reads step 5 as To do, with the purchases named, when only the wallet's pairs are waiting", async () => {
    // A household with no suggested transfer and 3 suggested paid-through pairs: step 5 counts both
    // kinds (`GST-R01` as restated), so it is not done, and it names the three that are waiting.
    openThePage(THE_OWNER, {
      "GET /transfers/suggestions": { body: NO_PAIRS },
      "GET /paid-through/suggestions": { body: THREE_PURCHASES },
    });
    await screen.findByText("3 of 8 done");

    const step = theStep(5, THE_NINE[4]);
    expect(within(step).getByText("To do")).toBeDefined();
    expect(within(step).getByText(/3 pairs to review/)).toBeDefined();
  });

  it("GST-S14 reads step 5 as Done once the pairs of both kinds have been answered", async () => {
    openThePage(THE_OWNER, {
      "GET /transfers/suggestions": { body: NO_PAIRS },
      "GET /paid-through/suggestions": { body: NO_PURCHASES },
    });
    await screen.findByText("4 of 8 done");

    const step = theStep(5, THE_NINE[4]);
    expect(within(step).getByText("Done")).toBeDefined();
    // Nothing is left of either kind, so the sentence names no figure (`GST-R03`).
    expect(within(step).queryByText(/pairs to review/)).toBeNull();
  });
});
