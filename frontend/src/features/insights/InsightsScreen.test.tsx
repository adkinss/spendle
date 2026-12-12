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

/** `INS-R32`: the six types in the words a member reads, in the order the answer carries them. */
const PLAIN = [
  "Spending more than usual",
  "Bill paid twice",
  "Similar subscriptions",
  "New repeating charge",
  "Price went up",
  "Bank fees",
];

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
  const named = within(screen.getByRole("list", { name: "The findings" })).getByText(rule);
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

    // The type filter offers all six types and the whole list, and asks for nothing until it is used.
    // `INS-R32`: the choice names a type in plain words rather than by its identifier.
    const types = screen.getByLabelText("Type");
    expect(types.tagName).toBe("SELECT");
    expect(within(types).getAllByRole("option")).toHaveLength(7);

    // One figure stands beside the filter: the estimate for the state being looked at, named so it is
    // never read as money already saved (`INS-R29`, `SPD-R23`). The two counts went, because the four
    // chips carry them (`INS-R26`).
    expect(screen.getByText("about $146.00 a month").closest("div")?.textContent).toContain(
      "Could save",
    );

    // One card per open finding, and the four types that have one open for this member.
    expect(screen.getAllByRole("listitem")).toHaveLength(4);
    for (const type of [
      "Spending more than usual",
      "Similar subscriptions",
      "Price went up",
      "Bank fees",
    ]) {
      expect(theCard(type)).toBeDefined();
    }
    // `INS-R28`, `INS-R32`: each type's own two counts are a small table rather than a line of six
    // identifiers, and the page that takes each type apart is linked beneath it.
    const byType = screen.getByRole("table", {
      name: "What each type raised for you, and what you have hidden",
    });
    expect(within(byType).getByRole("row", { name: /Price went up/ })).toBeDefined();
    const twicePaid = within(byType).getByRole("row", { name: /Bill paid twice/ });
    expect(within(twicePaid).getByText("1")).toBeDefined();
    expect(screen.getByRole("link", { name: "How each type is found" }).getAttribute("href")).toBe(
      "/insights/rules",
    );
  });

  it("INS-R27 INS-S30 keeps the answer's order and never sorts it here", async () => {
    theScreen();

    fireEvent.click(await screen.findByRole("button", { name: "All 6" }));

    // The window the answer names is what says the second read has landed (`INS-R27`).
    await screen.findByText(/Showing 1–6 of 6, most urgent first/);
    // Each card's own type, read out of the vocabulary rather than out of a shape of text: a type's
    // name runs into the sentence beside it, so a pattern that guessed at capitals would guess wrong.
    const named = screen
      .getAllByRole("listitem")
      .map((card) => PLAIN.find((name) => (card.textContent ?? "").includes(name)) ?? "");
    expect(named).toEqual([...PLAIN]);
    // The note names the window that was read and the order it came in, because `INS-R27`'s order is
    // the answer's rather than the screen's.
    expect(screen.getByText(/Showing 1–6 of 6, most urgent first\./)).toBeDefined();
  });

  it("INS-R01 INS-R04 INS-R30 INS-R31 INS-S01 INS-S04 INS-S33 INS-S34 draws every fact of a card", async () => {
    theScreen();

    // The instants are drawn once the household's own zone has arrived from `GET /api/me`
    // (`SPD-R06`), so the card is read after one of the findings' own measures has been drawn.
    await screen.findByText("High: 3 full months of history, 33% more than usual");
    const shopping = theCard("Spending more than usual");

    // `INS-R31`, `INS-S34`: the severity is a word, in its own pill, beside the type's own plain name.
    expect(within(shopping).getByText("Alert")).toBeDefined();
    expect(within(shopping).getByText("Spending more than usual")).toBeDefined();
    // `INS-R03`: the sentence is the engine's own, carrying the figures of its own evidence.
    expect(
      within(shopping).getByText(
        "You've spent $400.00 on Shopping so far this month, $100.00 more than the usual $300.00 by this date.",
      ),
    ).toBeDefined();
    // `INS-R33`: each fact is a labelled row of its own rather than one line of small print.
    expect(within(shopping).getByText("Could save")).toBeDefined();
    expect(within(shopping).getByText("How sure")).toBeDefined();
    expect(within(shopping).getByText("Based on")).toBeDefined();
    expect(within(shopping).getByText("Found")).toBeDefined();
    // `INS-R02`, `INS-R05`: what the finding rests on, and how sure the rule that raised it is.
    expect(within(shopping).getByText("3 transactions, 3 months")).toBeDefined();
    expect(
      within(shopping).getByText("High: 3 full months of history, 33% more than usual"),
    ).toBeDefined();
    // `INS-R09`, `INS-S33`: when it was raised, in the household's own zone. The sync is not here:
    // `INS-R30` names it once for the whole list.
    expect(within(shopping).getByText("16 Dec 2026, 06:05")).toBeDefined();
    expect(within(shopping).queryByText(/synced /)).toBeNull();
    // `INS-R04`, `SPD-R23`: the estimate with the answer's own label on it.
    expect(within(shopping).getByText("about $100.00 a month")).toBeDefined();
    // `INS-R25`, `INS-R33`, `SPD-R37`: the three acts, each an icon button carrying its words.
    expect(within(shopping).getByRole("button", { name: "Dismiss" })).toBeDefined();
    expect(within(shopping).getByRole("button", { name: "Snooze for 30 days" })).toBeDefined();
    expect(within(shopping).getByRole("link", { name: "Review" }).getAttribute("href")).toBe(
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
    await screen.findByText("about $146.00 a month");

    fireEvent.click(screen.getByRole("button", { name: "Snoozed 1" }));
    expect(await screen.findByText("Could save (snoozed)")).toBeDefined();
    // The strip's own estimate follows the state the member is looking at, and the card carries the
    // same label, because both draw the answer's `in_words` rather than a caption of their own.
    expect(screen.getByText("Could save (snoozed)").closest("div")?.textContent).toContain(
      "about $95.00 a month",
    );
    expect(
      within(theCard("New repeating charge")).getByText("about $95.00 a month"),
    ).toBeDefined();
    // `INS-R22`, `INS-R33`: the act is a labelled row, with the time it was set and the reason given.
    expect(await screen.findByText(/by you on 2 Dec 2026, 20:41/)).toBeDefined();
    expect(screen.getByText(/I will look at this after the holidays/)).toBeDefined();
    expect(screen.getByText(/on 1 Jan 2027, 20:41/)).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Dismissed 1" }));
    expect(await screen.findByText("Could save (dismissed)")).toBeDefined();
    // A one-off contributes nothing to a monthly total rather than contributing itself.
    expect(screen.getByText("about $0.00 a month")).toBeDefined();
    expect(await screen.findByText(/by you on 5 Dec 2026, 09:12/)).toBeDefined();
    expect(screen.getByText(/I have asked Fibre Net for the refund/)).toBeDefined();
  });

  it("INS-R22 INS-R25 INS-S25 INS-S28 hides a finding from the member who asked, and no one else", async () => {
    const api = theScreen();

    // The card is read once the list has arrived: a type's name is in the chooser too, so this waits
    // inside the list itself (`INS-R28`).
    await within(await screen.findByRole("list", { name: "The findings" })).findByText(
      "Spending more than usual",
    );
    const shopping = theCard("Spending more than usual");

    // A card's buttons are one press each: a dismissal carries no reason, because the reason is
    // optional in the route's own body, and a snooze takes the approved page's own 30 days. The
    // dismissal asks first (`INS-R34`), and the act is the confirmation's own press.
    fireEvent.click(within(shopping).getByRole("button", { name: "Dismiss" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Dismiss it" }));
    await waitFor(() => {
      expect(
        callsTo(api.calls, "/insights/b41d0e2a-6f5c-4a1e-9d7b-2c8f0a5e13a4/dismiss"),
      ).toHaveLength(1);
    });
    expect(
      callsTo(api.calls, "/insights/b41d0e2a-6f5c-4a1e-9d7b-2c8f0a5e13a4/dismiss")[0]?.body,
    ).toEqual({});

    fireEvent.click(
      within(theCard("Similar subscriptions")).getByRole("button", { name: "Snooze for 30 days" }),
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
        "NETFLIX ($18.00 a month) and DISNEY PLUS ($13.99 a month) are similar subscriptions in the same category.",
      ),
    ).toBeNull();
    // The type filter still offers every type, because a type is not hidden with a finding.
    expect(within(screen.getByLabelText("Type")).getAllByRole("option")).toHaveLength(7);
  });

  it("INS-S39 INS-R34 asks before a finding is dismissed from its card, and names it", async () => {
    const api = theScreen();
    const dismissals = "/insights/b41d0e2a-6f5c-4a1e-9d7b-2c8f0a5e13a4/dismiss";
    await within(await screen.findByRole("list", { name: "The findings" })).findByText(
      "Spending more than usual",
    );
    fireEvent.click(within(theCard("Spending more than usual")).getByRole("button", { name: "Dismiss" }));

    // The finding is still open, the open total is unchanged, and the confirmation names it.
    expect(callsTo(api.calls, dismissals)).toHaveLength(0);
    expect(screen.getByRole("button", { name: "Open 4" })).toBeDefined();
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

    // A cancelled confirmation sends nothing and leaves the finding open.
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(callsTo(api.calls, dismissals)).toHaveLength(0);
    expect(screen.getByRole("button", { name: "Open 4" })).toBeDefined();

    // The confirmation's own press is the act, and it carries no reason from a card.
    fireEvent.click(within(theCard("Spending more than usual")).getByRole("button", { name: "Dismiss" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Dismiss it" }));

    await waitFor(() => {
      expect(callsTo(api.calls, dismissals)).toHaveLength(1);
    });
    expect(callsTo(api.calls, dismissals)[0]?.body).toEqual({});
    // It is dismissed for that member and the open total is one smaller (`INS-R23`).
    expect(await screen.findByRole("button", { name: "Open 3" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Dismissed 2" })).toBeDefined();
  });

  it("INS-R06 INS-R10 SPD-R25 INS-S02 draws the empty state when every rule found nothing", async () => {
    stubApi(theApi({ "GET /insights": { body: anAnswerFrom([], []) } }));
    mountScreen(<InsightsScreen />, { route: "/insights", at: "/insights" });

    expect(await screen.findByText("Nothing to look at right now.")).toBeDefined();
    expect(screen.getByText("New ones show up here after each sync.")).toBeDefined();
    // Nothing is drawn as a finding, and every type is still named with its own noughts: a type that
    // looked and found nothing is not a type that failed (`INS-R06`, `INS-R10`).
    expect(screen.queryAllByRole("listitem")).toHaveLength(0);
    const byType = screen.getByRole("table", {
      name: "What each type raised for you, and what you have hidden",
    });
    expect(within(byType).getByRole("row", { name: /Spending more than usual/ })).toBeDefined();
    expect(within(byType).getByRole("row", { name: /Bank fees/ })).toBeDefined();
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
    expect(await screen.findByText("Couldn't load insights.")).toBeDefined();
    expect(screen.getByText("Nothing was changed.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
  });


  it("INS-S36 INS-R32 names each type in plain words and never by its identifier", async () => {
    theScreen();

    // The six types are all held at once, because the Open tab holds only the four this member has not
    // answered (`INS-R28`).
    fireEvent.click(await screen.findByRole("button", { name: "All 6" }));
    const findings = await screen.findByRole("list", { name: "The findings" });
    await within(findings).findByText("New repeating charge");
    // Each type is named in the words a member reads rather than in the spec's own identifier
    // (`INS-R32`). The type's name is on the filter's own choices as well, so this reads inside a card.
    for (const name of PLAIN) {
      expect(within(theCard(name)).getByText(name)).toBeDefined();
    }
    // No card carries an identifier: `CATEGORY_ABOVE_USUAL` and the rest are for a test, a log or a
    // support question, and never for the screen.
    for (const identifier of RULES) {
      expect(within(findings).queryByText(identifier)).toBeNull();
    }
  });

  it("INS-S37 INS-R33 sets out a card's facts as labelled rows with three icon acts", async () => {
    theScreen();

    // The card is read once the list has arrived.
    const findings = await screen.findByRole("list", { name: "The findings" });
    await within(findings).findByText("Spending more than usual");
    const shopping = theCard("Spending more than usual");
    // The type's own plain name is the card's own heading (`INS-R32`).
    expect(within(shopping).getByText("Spending more than usual")).toBeDefined();
    // Each fact is a label of its own, read down rather than run into one line: the estimate, the
    // confidence with its measure, the rows it rests on, and when it was found (`INS-R33`).
    for (const label of ["Could save", "How sure", "Based on", "Found"]) {
      expect(within(shopping).getByText(label)).toBeDefined();
    }
    expect(within(shopping).getByText("about $100.00 a month")).toBeDefined();
    expect(
      within(shopping).getByText("High: 3 full months of history, 33% more than usual"),
    ).toBeDefined();
    // The three acts are icon buttons whose words are their accessible name and their tooltip
    // (`SPD-R37`), and Review opens the finding's own page.
    expect(within(shopping).getByRole("button", { name: "Snooze for 30 days" })).toBeDefined();
    expect(within(shopping).getByRole("button", { name: "Dismiss" })).toBeDefined();
    expect(within(shopping).getByRole("link", { name: "Review" }).getAttribute("href")).toBe(
      "/insights/b41d0e2a-6f5c-4a1e-9d7b-2c8f0a5e13a4",
    );
  });

  it("INS-S38 INS-R30 names the last sync once, under the title, and not on every card", async () => {
    theScreen();

    // The list has to have arrived before the header can be read, because the header names the sync
    // the answer carries (`INS-R30`).
    await screen.findByRole("list", { name: "The findings" });

    expect(
      await screen.findByText(
        "Things in your spending worth a second look. Last synced 16 Dec 2026, 06:00.",
      ),
    ).toBeDefined();
    // Every finding rests on the same sync, so the card carries none of its own (`INS-R30`).
    expect(screen.queryByText(/^synced /)).toBeNull();
  });
});
