/**
 * The words the connection screens say an attempt came to, for the two outcomes Plaid adds.
 *
 * `PLD-R18` gives Plaid two outcomes of its own, and `PLD-R19` gives each a state sentence on the
 * server. What a screen writes itself is the short phrase after *Last attempt*, so a phrase that fell
 * back to the raw code (`OUTCOME_WORDS` falls back to the code it is given) would show a member
 * `PLAID_KEYS_REFUSED`. These tests hold that it does not.
 */
import { outcomeWords, stateWords } from "./wording";

describe("the words of a Plaid attempt", () => {
  it("PLD-R18 PLD-R19 says each of Plaid's two outcomes in a phrase rather than a code", () => {
    expect(outcomeWords("PLAID_KEYS_REFUSED")).toBe("refused — Plaid does not accept the household keys");
    expect(outcomeWords("PLAID_HISTORY_TOO_LARGE")).toBe("Plaid cannot send this bank's history");
  });

  it("keeps the five states' own words", () => {
    expect(stateWords("NEEDS_REATTACH")).toBe("Needs re-attach");
  });
});
