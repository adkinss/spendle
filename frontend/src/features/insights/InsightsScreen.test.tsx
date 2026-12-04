/**
 * The insights list: the four chips, the counts beside them, and one card per finding.
 *
 * `docs/mocks/phase-07-insights/insights.html` is the reference, and three of that folder's decisions
 * are what is proved here. The state a member is looking at is a **filter on one list** rather than a
 * destination (decision 1), and the totals beside it are the answer's own counts for the state chosen
 * (`INS-R26`, `INS-R28`, `INS-R29`, `INS-S29`). A card carries its severity **as a word** as well as a
 * pill, so the three sorts are told apart with colour thrown away (`INS-R31`, `INS-S34`). And the
 * estimate is labelled a month's estimate and never money already saved (`INS-R29`, `INS-S32`).
 *
 * The order is read out in full, because a page that drew the right *number* of cards in the wrong
 * order would pass a test about cards alone (`INS-R27`, `INS-S30`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { anAnswerFrom, theApi } from "../../test/insights";
import { mountScreen } from "../../test/mount";
import { RULES } from "../../lib/api/insights";
import { InsightsScreen } from "./InsightsScreen";

function theScreen(): ReturnType<typeof stubApi> {
  const api = stubApi(theApi());
  mountScreen(<InsightsScreen />, { route: "/insights", at: "/insights" });
  return api;
}

/**
 * One card, found by the rule it names inside the list itself.
 *
 * The rule's name is on a card *and* in the rule chooser's own options (`INS-R28`), so a search of the
 * whole screen would meet two of them; a card is a list item, and that is where this looks.
 */
function theCard(rule: string): HTMLElement {
  const named = within(screen.getByRole("list")).getByText(rule);
  const card = named.closest("li");
  if (card === null) {
    throw new Error(`no card holds ${rule}`);
  }
  return card;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the insights list", () => {
  it("INS-R26 INS-R28 INS-S29 INS-S31 draws the four chips with the answer's own counts", async () => {
    theScreen();

    expect(screen.getByRole("heading", { level: 1, name: "Insights" })).toBeDefined();
    // The four chips are the four states, and each carries the count the answer gave for it: four
    // open, one dismissed, one snoozed, six in all. They arrive *with* the answer, because the counts
    // are its own (`INS-R26`) rather than this screen's guess at what is coming.
    expect(await screen.findByRole("button", { name: "Open 4" })).toBeDefined();
    for (const chip of ["Dismissed 1", "Snoozed 1", "All 6"]) {
      expect(screen.getByRole("button", { name: chip })).toBeDefined();
    }
    expect(screen.getByRole("button", { name: "Open 4" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("button", { name: "All 6" }).getAttribute("aria-pressed")).toBe("false");

    // The rule filter offers all six rules and the whole list, and asks for nothing until it is used.
    const rules = screen.getByLabelText("Rule");
    expect(rules.tagName).toBe("SELECT");
    expect(within(rules).getAllByRole("option")).toHaveLength(7);

    // The totals are beside the chips: what is open for this member, what is hidden from them and
    // why, and the month's estimate (`INS-R26`, `INS-R29`).
    expect(screen.getByText("Open, for you")).toBeDefined();
    expect(screen.getByText("Hidden from you · 1 dismissed, 1 snoozed")).toBeDefined();
    expect(screen.getByText("Estimated savings, open · not saved yet")).toBeDefined();
    expect(screen.getByText("$146.00 a month, an estimate")).toBeDefined();

    // One card per open finding, and the four rules that have one open for this member.
    expect(screen.getAllByRole("listitem")).toHaveLength(4);
    for (const rule of [
      "CATEGORY_ABOVE_USUAL",
      "DUPLICATE_SUBSCRIPTION",
      "PRICE_INCREASED",
      "BANK_FEES",
    ]) {
      expect(theCard(rule)).toBeDefined();
    }
    // The line under the list names every rule and what it holds for this member, and points at the
    // page that takes each rule apart (`INS-R28`).
    expect(screen.getByText(/PRICE_INCREASED 1 open, 0 hidden/)).toBeDefined();
    expect(screen.getByText(/BILL_EARLIER_OR_EXTRA 0 open, 1 hidden/)).toBeDefined();
    expect(screen.getByRole("link", { name: "what each rule raised" }).getAttribute("href")).toBe(
      "/insights/rules",
    );
  });

  it("INS-R27 INS-S30 keeps the answer's order and never sorts it here", async () => {
    theScreen();

    fireEvent.click(await screen.findByRole("button", { name: "All 6" }));

    // The window the answer names is what says the second read has landed (`INS-R27`).
    await screen.findByText(/Showing 1–6 of 6 · 25 to a page/);
    // Each card's own rule, read out of the vocabulary rather than out of a shape of text: a rule's
    // name runs into the sentence beside it, so a pattern that guessed at capitals would guess wrong.
    const named = screen
      .getAllByRole("listitem")
      .map((card) => RULES.find((rule) => (card.textContent ?? "").includes(rule)) ?? "");
    expect(named).toEqual([
      "CATEGORY_ABOVE_USUAL",
      "BILL_EARLIER_OR_EXTRA",
      "DUPLICATE_SUBSCRIPTION",
      "NEW_REPEATING_CHARGE",
      "PRICE_INCREASED",
      "BANK_FEES",
    ]);
    // The note names the window that was read and the order it came in, because `INS-R27`'s order is
    // the answer's rather than the screen's.
    expect(
      screen.getByText(/Showing 1–6 of 6 · 25 to a page · ordered by severity, then the newest first/),
    ).toBeDefined();
  });

  it("INS-R01 INS-R04 INS-R30 INS-R31 INS-S01 INS-S04 INS-S33 INS-S34 draws every fact of a card", async () => {
    theScreen();

    // The instants are drawn once the household's own zone has arrived from `GET /api/me`
    // (`SPD-R06`), so the card is read after one of the findings' own measures has been drawn.
    await screen.findByText(
      "confidence High — three complete months averaged, and the excess is 33.3 per cent of the baseline",
    );
    const shopping = theCard("CATEGORY_ABOVE_USUAL");

    // `INS-R31`, `INS-S34`: the severity is a word, in its own pill, beside the rule's own name.
    expect(within(shopping).getByText("Alert")).toBeDefined();
    // `INS-R03`: the sentence is the engine's own, carrying the figures of its own evidence.
    expect(
      within(shopping).getByText(
        "Shopping is $400.00 in the first 16 days of December, $100.00 above its three-month baseline.",
      ),
    ).toBeDefined();
    // `INS-R02`, `INS-R05`: what the finding rests on, and how sure the rule that raised it is.
    expect(within(shopping).getByText("3 transactions · 3 months")).toBeDefined();
    expect(
      within(shopping).getByText(
        "confidence High — three complete months averaged, and the excess is 33.3 per cent of the baseline",
      ),
    ).toBeDefined();
    // `INS-R09`, `INS-R30`, `INS-S33`: when it was raised, and the sync behind its data, in the
    // household's own zone.
    expect(within(shopping).getByText("raised 16 Dec 2026, 06:05")).toBeDefined();
    expect(within(shopping).getByText("synced 16 Dec 2026, 06:00")).toBeDefined();
    // `INS-R04`, `SPD-R23`: the estimate with the answer's own label on it.
    expect(within(shopping).getByText("$100.00 a month, an estimate")).toBeDefined();
    // `INS-R25`, decision 7: the two acts and the way into the page that takes the finding apart.
    expect(within(shopping).getByRole("button", { name: "Dismiss" })).toBeDefined();
    expect(within(shopping).getByRole("button", { name: "Snooze" })).toBeDefined();
    expect(within(shopping).getByRole("link", { name: "Why?" }).getAttribute("href")).toBe(
      "/insights/b41d0e2a-6f5c-4a1e-9d7b-2c8f0a5e13a4",
    );

    // The three severities are words on the page, and never a colour on its own: the open list holds
    // one alert, two warnings and one info (`INS-R31`, `INS-S34`).
    expect(screen.getByText("Alert")).toBeDefined();
    expect(screen.getAllByText("Warning")).toHaveLength(2);
    expect(screen.getByText("Info")).toBeDefined();
  });

  it("INS-R26 INS-R29 INS-S32 follows the state with the estimate, and draws what was hidden", async () => {
    theScreen();

    // The open state is the month's estimates of the four open findings, and the one-off of the
    // dismissed double payment is not a rate at all (`INS-R29`, `INS-S32`).
    await screen.findByText("$146.00 a month, an estimate");

    fireEvent.click(screen.getByRole("button", { name: "Snoozed 1" }));
    expect(await screen.findByText("Estimated savings, snoozed · not saved yet")).toBeDefined();
    // The strip's own savings follow the state the member is looking at, and the card carries the same
    // label, because both draw the answer's `in_words` rather than a caption of their own.
    expect(
      screen.getByText("Estimated savings, snoozed · not saved yet").closest("div")?.textContent,
    ).toContain("$95.00 a month, an estimate");
    expect(
      within(theCard("NEW_REPEATING_CHARGE")).getByText("$95.00 a month, an estimate"),
    ).toBeDefined();
    expect(await screen.findByText(/Snoozed by you on 2 Dec 2026, 20:41/)).toBeDefined();
    expect(screen.getByText(/I will look at this after the holidays/)).toBeDefined();
    expect(screen.getByText(/open again for you on 1 Jan 2027, 20:41/)).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Dismissed 1" }));
    expect(await screen.findByText("Estimated savings, dismissed · not saved yet")).toBeDefined();
    // A one-off contributes nothing to a monthly total rather than contributing itself.
    expect(screen.getByText("$0.00 a month, an estimate")).toBeDefined();
    expect(await screen.findByText(/Dismissed by you on 5 Dec 2026, 09:12/)).toBeDefined();
    expect(screen.getByText(/I have asked Fibre Net for the refund/)).toBeDefined();
  });

  it("INS-R22 INS-R25 INS-S25 INS-S28 hides a finding from the member who asked, and no one else", async () => {
    const api = theScreen();

    // The card is read once the list has arrived: a rule's name is in the chooser too, so this waits
    // inside the list itself (`INS-R28`).
    await within(await screen.findByRole("list")).findByText("CATEGORY_ABOVE_USUAL");
    const shopping = theCard("CATEGORY_ABOVE_USUAL");

    // A card's two buttons are one press each: a dismissal carries no reason, because the reason is
    // optional in the route's own body, and a snooze takes the approved page's own 30 days.
    fireEvent.click(within(shopping).getByRole("button", { name: "Dismiss" }));
    await waitFor(() => {
      expect(
        callsTo(api.calls, "/insights/b41d0e2a-6f5c-4a1e-9d7b-2c8f0a5e13a4/dismiss"),
      ).toHaveLength(1);
    });
    expect(
      callsTo(api.calls, "/insights/b41d0e2a-6f5c-4a1e-9d7b-2c8f0a5e13a4/dismiss")[0]?.body,
    ).toEqual({});

    fireEvent.click(
      within(theCard("DUPLICATE_SUBSCRIPTION")).getByRole("button", { name: "Snooze" }),
    );
    await waitFor(() => {
      expect(
        callsTo(api.calls, "/insights/5d2b8c40-9e13-4f7a-b6c2-0a8d3e5f1c77/snooze"),
      ).toHaveLength(1);
    });
    expect(
      callsTo(api.calls, "/insights/5d2b8c40-9e13-4f7a-b6c2-0a8d3e5f1c77/snooze")[0]?.body,
    ).toEqual({ days: 30 });

    // The act's answer is the row and the list is read again: both findings leave this member's open
    // list — the second one found by the card it was drawn on — and the hidden count rises (`INS-R26`).
    expect(await screen.findByRole("button", { name: "Open 2" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Dismissed 2" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Snoozed 2" })).toBeDefined();
    expect(
      screen.queryByText(
        "Two subscriptions in Subscriptions, 22.3 per cent apart: NETFLIX at $18.00 a month and DISNEY PLUS at $13.99.",
      ),
    ).toBeNull();
    // The rule filter still offers every rule, because a rule is not hidden with a finding.
    expect(within(screen.getByLabelText("Rule")).getAllByRole("option")).toHaveLength(7);
  });

  it("INS-R06 INS-R10 SPD-R25 INS-S02 draws the empty state when every rule found nothing", async () => {
    stubApi(theApi({ "GET /insights": { body: anAnswerFrom([], []) } }));
    mountScreen(<InsightsScreen />, { route: "/insights", at: "/insights" });

    expect(await screen.findByText("No insights")).toBeDefined();
    expect(
      screen.getByText(/Every rule ran and none of them found anything worth telling you/),
    ).toBeDefined();
    // Nothing is drawn as a finding, and every rule is still named with its own noughts: a rule that
    // looked and found nothing is not a rule that failed (`INS-R06`, `INS-R10`).
    expect(screen.queryAllByRole("listitem")).toHaveLength(0);
    expect(screen.getByText(/CATEGORY_ABOVE_USUAL 0 open, 0 hidden/)).toBeDefined();
    expect(screen.getByText(/BANK_FEES 0 open, 0 hidden/)).toBeDefined();
  });

  it("SPD-R25 SPD-R27 shows the shape of what is coming, and names a failure of its own", async () => {
    stubApi(theApi());
    const shown = mountScreen(<InsightsScreen />, { route: "/insights", at: "/insights" });
    expect(screen.getByText("Loading the insights")).toBeDefined();
    shown.unmount();

    stubApi(
      theApi({
        "GET /insights": {
          status: 500,
          body: { error: { code: "internal_error", message: "The insights could not be read." } },
        },
      }),
    );
    mountScreen(<InsightsScreen />, { route: "/insights", at: "/insights" });
    expect(await screen.findByText("The insights could not be read")).toBeDefined();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
  });
});
