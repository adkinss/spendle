/**
 * The money area's words, held to the parent spec's rendering rules.
 *
 * Three of these are `SPD`'s: money carries its sign, its symbol, its thousands separators and two
 * decimals (`SPD-R08`); a posted date is a calendar date and never shifts, because it is not an
 * instant and has no zone to be shifted by (`SPD-R04`); and every state is said in words rather than
 * carried by a colour alone (`SPD-R34`). The rest is what a fact looks like when a member reads it:
 * an origin, a type and a visibility. A category is not here: its name comes from the household's own
 * list, so that rule is tested beside the list (`./categories.test.ts`).
 */
import {
  TYPE_WORDS,
  money,
  monthWords,
  originWords,
  ownerWords,
  postedWords,
  statusWords,
  typeWords,
  units,
  visibilityWords,
} from "./wording";

describe("money", () => {
  it("SPD-R08 renders a currency symbol, thousands separators, two decimals and a sign", () => {
    expect(money(1248019, "USD")).toBe("+$12,480.19");
    expect(money(-124255, "USD")).toBe("-$1,242.55");
    expect(money(62000, "USD")).toBe("+$620.00");
  });

  it("SPD-R08 gives zero no sign, because zero is not money going either way", () => {
    expect(money(0, "USD")).toBe("$0.00");
  });

  it("SPD-R08 keeps the sign a single minor unit asks for", () => {
    expect(money(-1, "USD")).toBe("-$0.01");
    expect(money(1, "USD")).toBe("+$0.01");
  });

  it("SPD-R01 renders the minor units of the amount it was given, and nothing else", () => {
    expect(money(-4120, "USD")).toBe("-$41.20");
    expect(units(-4120)).toBe("-4120");
  });
});

describe("dates and months", () => {
  it("SPD-R04 renders a posted date as the day it is, never shifted by a zone", () => {
    expect(postedWords("2026-11-29")).toBe("29 Nov 2026");
    expect(postedWords("2026-01-01")).toBe("1 Jan 2026");
    expect(postedWords("2026-12-31")).toBe("31 Dec 2026");
  });

  it("renders a month as the month a member names it", () => {
    expect(monthWords("2026-11")).toBe("November 2026");
    expect(monthWords("2026-01")).toBe("January 2026");
  });

  it("says a date it cannot read plainly rather than guessing one", () => {
    expect(postedWords("not-a-date")).toBe("not-a-date");
    expect(monthWords("2026-13")).toBe("2026-13");
  });
});

describe("the words a fact is said in", () => {
  it("SPD-R34 names an account's type, visibility and status in words", () => {
    expect(typeWords("CREDIT_CARD")).toBe("Credit card");
    expect(typeWords("CHECKING")).toBe("Checking");
    expect(visibilityWords("PRIVATE")).toBe("Private");
    expect(statusWords("ARCHIVED")).toBe("Archived");
  });

  it("ACC-R02 ACC-S75 names the seventh type, in the order the account form offers them", () => {
    // `ACC-R02`: a wallet is the seventh type, and the list the form draws is the drawn order — Wallet
    // sixth, before Other (decision 7 of `docs/mocks/phase-22-paid-through/README.md`).
    expect(typeWords("WALLET")).toBe("Wallet");
    expect(Object.keys(TYPE_WORDS)).toEqual([
      "CHECKING",
      "SAVINGS",
      "CREDIT_CARD",
      "CASH",
      "LOAN",
      "WALLET",
      "OTHER",
    ]);
  });

  it("names an origin in the words the list's pills use", () => {
    expect(originWords("MANUAL")).toBe("Hand");
    expect(originWords("IMPORT")).toBe("Imported");
    expect(originWords("SYNC")).toBe("Synced");
  });

  it("says a fact it does not know plainly rather than inventing a word for it", () => {
    expect(typeWords("BARTER")).toBe("BARTER");
    expect(originWords("TELEPATHY")).toBe("TELEPATHY");
  });

  it("names the owner as the member reading, and anybody else by their id", () => {
    expect(ownerWords("member-sam", "member-sam")).toBe("You");
    expect(ownerWords("member-alexander", "member-sam")).toBe("member-a");
    expect(ownerWords("member-alexander", null)).toBe("member-a");
  });
});
