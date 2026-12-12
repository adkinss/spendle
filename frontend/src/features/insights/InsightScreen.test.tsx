/**
 * One finding taken apart: everything it carries, and the subtraction its estimate is.
 *
 * `docs/mocks/phase-07-insights/insight.html` is the reference. What is proved here is that the page
 * carries every fact `INS-R01` names — the rule, the severity as a word, the confidence with its own
 * measure, the sentence and the sync behind the data (`INS-R30`, `INS-S01`, `INS-S33`,
 * `INS-S34`) — that the estimate is drawn as **the subtraction it is** rather than as a figure to trust
 * (`INS-R04`, `INS-R29`), and that both acts are here as the forms that can carry a reason and a window,
 * redrawing the finding from the answer the act gave (`INS-R22` to `INS-R25`, `INS-S25`, `INS-S28`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { theApi, theShoppingFinding } from "../../test/insights";
import { mountScreen } from "../../test/mount";
import { InsightScreen } from "./InsightScreen";

const THE_ID = theShoppingFinding.insight.id;

function theScreen(): ReturnType<typeof stubApi> {
  const api = stubApi(theApi());
  mountScreen(<InsightScreen />, {
    route: "/insights/:insight_id",
    at: `/insights/${THE_ID}`,
  });
  return api;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("one finding taken apart", () => {
  it("INS-R01 INS-R03 INS-R09 INS-R30 INS-R31 INS-S01 INS-S33 INS-S34 carries every fact of it", async () => {
    theScreen();

    // The page draws its heading while the finding is on its way, so the first thing waited for is a
    // fact only the answer can bring: the severity as a word (`INS-R31`, `INS-S34`).
    expect(await screen.findByText("Alert")).toBeDefined();
    // The sheet of 2026-12-09 names the page after the rule that raised it.
    expect(
      screen.getByRole("heading", { level: 1, name: "Spending more than usual" }),
    ).toBeDefined();
    // `INS-R03`: the engine's own sentence, which is the finding.
    expect(
      screen.getByText(
        "You've spent $400.00 on Shopping so far this month, $100.00 more than the usual $300.00 by this date.",
      ),
    ).toBeDefined();
    // `INS-R05`: the confidence, with the measure it came from beside it.
    expect(
      screen.getByText("High: 3 full months of history, 33% more than usual"),
    ).toBeDefined();
    // `INS-R09`, `INS-R30`, `INS-S33`: when it was raised, and the sync behind its data. The bar the rule
    // had to clear is the rules page's own row (`INS-R06`), where every kind's threshold is drawn.
    expect(screen.getByText("16 Dec 2026, 06:05")).toBeDefined();
    expect(await screen.findByText("16 Dec 2026, 06:00")).toBeDefined();
    // `INS-R11` is the store's business, proved where the store is; the sheet removed the id row from
    // this page because an id means nothing to a member, so nothing here prints one.
    expect(screen.queryByText(THE_ID)).toBeNull();
    // `INS-R02`, decision 7: the rows behind it are a page of their own, reached from here.
    expect(
      screen.getByRole("link", { name: "See what it's based on" }).getAttribute("href"),
    ).toBe(`/insights/${THE_ID}/evidence`);
  });

  it("INS-R04 INS-R29 draws the estimate as the subtraction it is", async () => {
    theScreen();

    expect(await screen.findByText("Could save")).toBeDefined();
    // The sum of the month's rows, the average of the months it is measured against, and the answer's
    // own label as the result — so a member can check the figure rather than trust it.
    expect(screen.getByText("$400.00")).toBeDefined();
    expect(screen.getByText("−")).toBeDefined();
    expect(screen.getByText("$300.00")).toBeDefined();
    expect(screen.getByText("about $100.00 a month")).toBeDefined();
    expect(screen.getByText(/not money already saved/)).toBeDefined();
  });

  it("INS-R22 INS-R23 INS-R24 INS-R25 INS-S25 INS-S27 hides it with a reason and a window", async () => {
    const api = theScreen();

    await screen.findByText("Could save");
    // Both acts are open to any member, and each carries what the member gave (`INS-R22`, `INS-R25`).
    fireEvent.change(screen.getByLabelText("Reason (optional)"), {
      target: { value: "I will ask them to refund it" },
    });
    fireEvent.change(screen.getByLabelText("Snooze for (days)"), { target: { value: "14" } });
    fireEvent.click(screen.getByRole("button", { name: "Snooze" }));

    await waitFor(() => {
      expect(callsTo(api.calls, `/insights/${THE_ID}/snooze`)).toHaveLength(1);
    });
    expect(callsTo(api.calls, `/insights/${THE_ID}/snooze`)[0]?.body).toEqual({
      days: 14,
      reason: "I will ask them to refund it",
    });
    // The act's answer is the row itself, so the page says what it now is (`INS-R22`, `INS-R24`).
    expect(await screen.findByText(/Snoozed by you on 16 Dec 2026, 08:00/)).toBeDefined();
    expect(screen.getByText(/on 30 Dec 2026, 08:00/)).toBeDefined();

    // A dismissal needs no reason at all, and asks none of the window's own words (`INS-R23`). It asks
    // first, though (`INS-R34`), and the act is the confirmation's own press.
    fireEvent.change(screen.getByLabelText("Reason (optional)"), {
      target: { value: "" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Dismiss it" }));
    await waitFor(() => {
      expect(callsTo(api.calls, `/insights/${THE_ID}/dismiss`)).toHaveLength(1);
    });
    expect(callsTo(api.calls, `/insights/${THE_ID}/dismiss`)[0]?.body).toEqual({});
    expect(await screen.findByText(/Dismissed by you on 16 Dec 2026, 08:00/)).toBeDefined();
  });

  it("INS-R34 INS-R23 asks before the page dismisses the finding, and names it", async () => {
    const api = theScreen();
    await screen.findByText("Could save");

    // The reason the member typed is the act's, so it is typed before the press that asks (`INS-R23`).
    fireEvent.change(screen.getByLabelText("Reason (optional)"), {
      target: { value: "I will ask them to refund it" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));

    // Nothing has been sent, and the confirmation names the finding.
    expect(callsTo(api.calls, `/insights/${THE_ID}/dismiss`)).toHaveLength(0);
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Dismiss this finding?")).toBeDefined();
    expect(
      within(dialog).getByText(/stays dismissed while the figures behind it do not change/),
    ).toBeDefined();
    expect(
      within(dialog).getByText(
        "You've spent $400.00 on Shopping so far this month, $100.00 more than the usual $300.00 by this date.",
      ),
    ).toBeDefined();

    // A cancelled confirmation sends nothing.
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(callsTo(api.calls, `/insights/${THE_ID}/dismiss`)).toHaveLength(0);

    // The confirmation's own press carries the reason that was typed.
    fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Dismiss it" }));
    await waitFor(() => {
      expect(callsTo(api.calls, `/insights/${THE_ID}/dismiss`)).toHaveLength(1);
    });
    expect(callsTo(api.calls, `/insights/${THE_ID}/dismiss`)[0]?.body).toEqual({
      reason: "I will ask them to refund it",
    });
  });

  it("SPD-R25 SPD-R27 names a failure of its own when the finding cannot be read", async () => {
    stubApi(
      theApi({
        [`GET /insights/${THE_ID}`]: {
          status: 404,
          body: { error: { code: "not_found", message: "That finding is not one you can read." } },
        },
      }),
    );
    mountScreen(<InsightScreen />, {
      route: "/insights/:insight_id",
      at: `/insights/${THE_ID}`,
    });

    expect(await screen.findByText("Couldn't load this insight.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
  });
});
