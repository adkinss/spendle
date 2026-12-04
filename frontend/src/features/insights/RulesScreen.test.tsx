/**
 * What each rule looked at: one card per rule, in the engine's own order.
 *
 * `docs/mocks/phase-07-insights/rules.html` is the reference. What is proved here is that every rule of
 * version 1 is drawn — a rule that found nothing is a rule that looked, not a rule that is absent
 * (`INS-R06`, `INS-S02`) — that each card carries **the bar its rule has to clear**, because a finding
 * without the bar it cleared is a finding a member cannot weigh (decision 6, `INS-R15` to `INS-R20`),
 * that each card draws the finding its rule raised for this member with its rows, its own confidence
 * measure and its estimate beside it (`INS-R02`, `INS-R04`, `INS-R05`, `INS-R22`), and that the two
 * counts on the card are the answer's own `per_rule` rather than a second reading of the list
 * (`INS-R28`).
 *
 * **Two scenarios the plan first expected here are not named, and this is why.** `INS-S05` compares two
 * findings' confidences and `INS-S06` lists the test suite; neither is a fact any screen can show. They
 * stay where they are proved — `backend/tests/unit/insights/test_price_increased.py` and
 * `backend/tests/unit/insights/test_engine.py` — and this file names the requirements they rest on.
 */
import { screen, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { anAnswerFrom, theApi } from "../../test/insights";
import { mountScreen } from "../../test/mount";
import { RULES } from "../../lib/api/insights";
import { RULE_THRESHOLDS } from "./wording";
import { RulesScreen } from "./RulesScreen";

function theScreen(): ReturnType<typeof stubApi> {
  const api = stubApi(theApi());
  mountScreen(<RulesScreen />, { route: "/insights/rules", at: "/insights/rules" });
  return api;
}

/**
 * One rule's own card, found by the rule it names.
 *
 * Unlike the list, this page names a rule exactly once — in the card's own header — so the rule's name
 * is a unique handle here, and it is the card that is read from it rather than the whole screen.
 */
function theCard(rule: string): HTMLElement {
  const card = screen.getByText(rule).closest("li");
  if (card === null) {
    throw new Error(`no card holds ${rule}`);
  }
  return card;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("what each rule looked at", () => {
  it("INS-R06 INS-R15 INS-R16 INS-R17 INS-R18 INS-R19 INS-R20 INS-R28 draws every rule with its own bar and counts", async () => {
    theScreen();

    // The heading and the way back to the list are drawn before the six reads land, so what is waited
    // for is a fact only an answer can bring: one rule's own threshold.
    expect(
      screen.getByRole("heading", { level: 1, name: "What each rule looked at" }),
    ).toBeDefined();
    expect(screen.getByRole("link", { name: "Insights" }).getAttribute("href")).toBe("/insights");
    await screen.findByText(RULE_THRESHOLDS.PRICE_INCREASED);

    // One card per rule of version 1 (`INS-R06`), in the order the engine keeps them rather than in the
    // order the rules happened to fire — read out of the vocabulary, because a card's text runs its rule
    // name into the sentence beside it and a pattern that guessed at capitals would guess wrong.
    const named = screen
      .getAllByRole("listitem")
      .map((card) => RULES.find((rule) => (card.textContent ?? "").includes(rule)) ?? "");
    expect(named).toEqual([
      "PRICE_INCREASED",
      "DUPLICATE_SUBSCRIPTION",
      "CATEGORY_ABOVE_USUAL",
      "BILL_EARLIER_OR_EXTRA",
      "NEW_REPEATING_CHARGE",
      "BANK_FEES",
    ]);

    // Each card carries the bar its rule has to clear, in the requirement's own terms (decision 6).
    for (const rule of RULES) {
      expect(within(theCard(rule)).getByText(RULE_THRESHOLDS[rule])).toBeDefined();
    }
    expect(
      screen.getByText(/looks for this month so far at least 25 per cent and at least \$50\.00 above/),
    ).toBeDefined();
    expect(
      screen.getByText(/looks for a candidate found in the last 60 days that no member has answered/),
    ).toBeDefined();

    // And its own two counts, which are the answer's `per_rule` (`INS-R28`): four rules have one finding
    // open for this member, and the two they have hidden say so on their own card.
    for (const rule of [
      "PRICE_INCREASED",
      "DUPLICATE_SUBSCRIPTION",
      "CATEGORY_ABOVE_USUAL",
      "BANK_FEES",
    ]) {
      expect(within(theCard(rule)).getByText("1 raised · 0 hidden")).toBeDefined();
    }
    for (const rule of ["BILL_EARLIER_OR_EXTRA", "NEW_REPEATING_CHARGE"]) {
      expect(within(theCard(rule)).getByText("0 raised · 1 hidden")).toBeDefined();
    }
  });

  it("INS-R02 INS-R04 INS-R05 INS-R22 draws the finding each rule raised, hidden or not", async () => {
    theScreen();

    // The measure a rule's confidence came from is what only the answer brings, so it is what is waited
    // for (`INS-R05`); the instants follow once the household's own zone has arrived.
    await screen.findByText(
      "confidence High — three complete months averaged, and the excess is 33.3 per cent of the baseline",
    );
    const shopping = theCard("CATEGORY_ABOVE_USUAL");

    // `INS-R02`: the rows behind it, counted by kind, so the finding names what it rests on.
    expect(within(shopping).getByText("3 transactions · 3 months")).toBeDefined();
    // `INS-R05`, decision 3: confidence as a word with the measure it came from beside it.
    expect(
      within(shopping).getByText(
        "confidence High — three complete months averaged, and the excess is 33.3 per cent of the baseline",
      ),
    ).toBeDefined();
    // `INS-R04`: the estimate as the answer's own label, so no screen can drop the word "estimate".
    expect(within(shopping).getByText("$100.00 a month, an estimate")).toBeDefined();
    expect(within(shopping).getByText("Alert")).toBeDefined();
    expect(within(shopping).getByText("raised 16 Dec 2026, 06:05")).toBeDefined();

    // A rule's card draws the finding it raised for this member **in whatever state their own act left
    // it** — this page asks for the whole list and not only the open one (`INS-R22`) — so the double
    // payment Sam dismissed appears on its own rule's card, with the act, the time and the reason.
    const double = theCard("BILL_EARLIER_OR_EXTRA");
    expect(
      within(double).getByText(
        "BROADBAND was paid twice for one bill — $64.50 on 19 November, $64.50 again on 23 November.",
      ),
    ).toBeDefined();
    expect(await within(double).findByText(/Dismissed by you on 5 Dec 2026, 09:12/)).toBeDefined();
    expect(within(double).getByText(/I have asked Fibre Net for the refund/)).toBeDefined();
    expect(within(double).getByText("$64.50 one payment, an estimate")).toBeDefined();

    // The three severities the six rules carry are words on the page (`INS-R31`, `INS-S34`).
    expect(screen.getAllByText("Alert")).toHaveLength(2);
    expect(screen.getAllByText("Warning")).toHaveLength(3);
    expect(screen.getByText("Info")).toBeDefined();
  });

  it("INS-R06 INS-S02 says a rule that found nothing is silent, and draws no nought as a finding", async () => {
    stubApi(theApi({ "GET /insights": { body: anAnswerFrom([], []) } }));
    mountScreen(<RulesScreen />, { route: "/insights/rules", at: "/insights/rules" });

    // Every rule is still drawn, because "each rule" is the requirement rather than each rule with
    // something to say: six cards, each naming its rule and the bar it clears.
    expect(await screen.findAllByText(/found nothing for you in this household/)).toHaveLength(6);
    for (const rule of RULES) {
      const card = theCard(rule);
      expect(within(card).getByText(RULE_THRESHOLDS[rule])).toBeDefined();
      expect(within(card).getByText("0 raised · 0 hidden")).toBeDefined();
    }

    // A silence is not a finding with a nought in it: no sentence, no severity and no estimate are drawn
    // for a rule whose threshold was not met (`INS-R06`, `INS-S02`).
    expect(screen.queryByText(/a month, an estimate/)).toBeNull();
    expect(screen.queryByText(/one payment, an estimate/)).toBeNull();
    expect(screen.queryAllByText("Alert")).toHaveLength(0);
    expect(screen.queryAllByText("Warning")).toHaveLength(0);
    expect(screen.queryAllByText("Info")).toHaveLength(0);
    expect(screen.getAllByRole("listitem")).toHaveLength(6);
  });

  it("INS-R28 SPD-R25 SPD-R27 reads the list once per rule, and names a failure of its own", async () => {
    const api = theScreen();

    // The page's own shape while the six reads are on their way (`SPD-R25`): no figure and no sentence,
    // so nothing jumps when the cards arrive.
    expect(screen.getByText("Loading the rules")).toBeDefined();

    await screen.findByText(
      "confidence High — three complete months averaged, and the excess is 33.3 per cent of the baseline",
    );
    // One read per rule of version 1, asking for the whole state — no `state` filter, because a rule's
    // own card draws the finding it raised for this member however they answered it (`INS-R22`) — and
    // asking for one row, because the order the answer comes in puts the finding to draw first.
    const reads = callsTo(api.calls, "/insights");
    expect(reads.map((one) => one.query.get("rule"))).toEqual([...RULES]);
    for (const read of reads) {
      expect(read.query.get("state")).toBeNull();
      expect(read.query.get("limit")).toBe("1");
      expect(read.query.get("offset")).toBe("0");
    }

    // A read that fails is named where the page was, and the page can be asked again (`SPD-R27`).
    vi.unstubAllGlobals();
    stubApi(
      theApi({
        "GET /insights": {
          status: 500,
          body: { error: { code: "internal_error", message: "The rules could not be read." } },
        },
      }),
    );
    mountScreen(<RulesScreen />, { route: "/insights/rules", at: "/insights/rules" });
    expect(await screen.findByText("The rules could not be read")).toBeDefined();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
  });
});
