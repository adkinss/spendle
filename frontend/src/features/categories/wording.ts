/**
 * The categories area's words: how a kind, a state, a colour, a condition and a skip are said.
 *
 * Two of these are rules rather than choices. A state and a kind are always said in words as well as
 * drawn, because a state is never carried by colour alone (`SPD-R34`) — which is why every unknown
 * value falls back to itself rather than to a blank. And money is rendered with its symbol, its
 * separators, two decimals and a sign (`SPD-R08`), which is one rule and therefore one function:
 * `money` and `monthWords` are the accounts area's, where phase 2 wrote them, and this area reads
 * them from there rather than keeping a second copy that could drift.
 *
 * `normalize` is the interesting one. `CAT-R14` compares a description and a payee in a normalized
 * form — lower case, punctuation and repeated spaces set aside — and the server's rule is the
 * authority. What this does is draw the *same* rule for the member's own value, so the editor can
 * show what a comparison is made against instead of asserting it in a sentence (decision 8 of the
 * phase 4 mock sheet). It is a rendering of a comparison, never a rewrite: nothing here is ever sent.
 */
import { money } from "../accounts/wording";

export const KIND_WORDS: Record<string, string> = {
  INCOME: "Income",
  EXPENSE: "Expense",
};

export const STATE_WORDS: Record<string, string> = {
  ACTIVE: "Active",
  PAUSED: "Paused",
};

export const TEST_WORDS: Record<string, string> = {
  CONTAINS: "Contains",
  EQUALS: "Equals",
  STARTS_WITH: "Starts with",
};

/** `CAT-R05`: the eight colours of the project's chart palette, named as the tokens they are. */
export const COLOR_WORDS: Record<string, string> = {
  "chart-1": "Violet",
  "chart-2": "Cyan",
  "chart-3": "Pink",
  "chart-4": "Blue",
  "chart-5": "Lime",
  "chart-6": "Amber",
  "chart-7": "Teal",
  "chart-8": "Slate",
};

export const COLOR_TOKENS: readonly string[] = Object.keys(COLOR_WORDS);

/** `CAT-R22`: the two reasons an application leaves a row it matched exactly as it is. */
export const SKIP_WORDS: Record<string, string> = {
  A_MEMBER_SET_IT: "a member set this",
  IT_CARRIES_A_SPLIT: "it carries a split",
};

/** The word a fact is said in, or the fact itself when this screen has no word for it. */
function word(words: Record<string, string>, value: string): string {
  return words[value] ?? value;
}

export const kindWords = (kind: string): string => word(KIND_WORDS, kind);
export const stateWords = (state: string): string => word(STATE_WORDS, state);
export const testWords = (test: string): string => word(TEST_WORDS, test);
export const colorWords = (color: string): string => word(COLOR_WORDS, color);
export const skipWords = (reason: string): string => word(SKIP_WORDS, reason);

/** The token a colour is drawn with: `chart-3` is `--color-chart-3` in the application's sheet. */
export function colorToken(color: string): string {
  return `var(--color-${color})`;
}

/**
 * `CAT-R14`: what a description or a payee is compared as.
 *
 * Every character that is not a letter or a digit becomes a space, runs of spaces become one, the
 * ends are trimmed and the whole is lower-cased — the server's own rule, drawn for the member.
 */
export function normalize(text: string): string {
  return text
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim()
    .toLowerCase();
}

/**
 * The month a screen means when it says "this month".
 *
 * The screen states the month rather than the server working one out (`CAT-R34`, `DSH-R01`), and the
 * clock it reads is the reader's own — the household's zone is the member's (`SPD-R06`).
 */
export function thisMonth(now: Date = new Date()): string {
  return `${String(now.getFullYear())}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

/**
 * An amount a member typed, as the minor units the API reads (`SPD-R01`).
 *
 * Money is never a floating-point number, so the typing is not parsed as one: the digits are split on
 * the decimal point and the whole thing is assembled as an integer. `null` means the text is not an
 * amount at all, which is the one refusal a *screen* makes — there is nothing to send, so there is no
 * request for the API to answer.
 */
export function minorUnitsOf(text: string): number | null {
  const parts = /^([+-]?)(\d*)(?:\.(\d{0,2}))?$/.exec(text.trim().replace(/,/g, ""));
  if (parts === null) {
    return null;
  }
  const [, sign, whole, fraction = ""] = parts;
  if (whole === "" && fraction === "") {
    return null;
  }
  const minor = Number(`${whole === "" ? "0" : whole}${fraction.padEnd(2, "0")}`);
  if (!Number.isFinite(minor)) {
    return null;
  }
  return sign === "-" ? -minor : minor;
}

/** The minor units a member typed, as the text a field shows (`SPD-R01`). */
export function amountText(minorUnits: number | null): string {
  if (minorUnits === null) {
    return "";
  }
  const sign = minorUnits < 0 ? "-" : "";
  const digits = String(Math.abs(minorUnits)).padStart(3, "0");
  return `${sign}${digits.slice(0, -2)}.${digits.slice(-2)}`;
}

/**
 * `CAT-R13`: a rule's conditions, each in the words the list and the editor draw them in.
 *
 * The four alternatives are `CONTAINS`, `EQUALS` and `STARTS_WITH` on the description or the payee,
 * an amount range, and an account — and a rule may hold several, all of which have to hold. Every
 * line is a fact the rule carries; none is invented here. An account crosses as its id, so the
 * caller hands in the name it knows (`CAT-R11`, decision 9 of the phase 2 mock sheet: an id a screen
 * does not know is shown as itself rather than hidden).
 */
export function conditionWords(
  rule: {
    description_test: string | null;
    description_value: string | null;
    payee_test: string | null;
    payee_value: string | null;
    amount_min_minor: number | null;
    amount_max_minor: number | null;
    account_id: string | null;
  },
  currency: string,
  accountName: (accountId: string) => string,
): string[] {
  const lines: string[] = [];
  if (rule.description_test !== null && rule.description_value !== null) {
    lines.push(`Name ${testWords(rule.description_test).toLowerCase()} ${rule.description_value}`);
  }
  if (rule.payee_test !== null && rule.payee_value !== null) {
    lines.push(`Payee ${testWords(rule.payee_test).toLowerCase()} ${rule.payee_value}`);
  }
  const least = rule.amount_min_minor;
  const most = rule.amount_max_minor;
  if (least !== null && most !== null) {
    lines.push(`Amount ${money(least, currency)} to ${money(most, currency)}`);
  } else if (least !== null) {
    lines.push(`Amount at least ${money(least, currency)}`);
  } else if (most !== null) {
    lines.push(`Amount at most ${money(most, currency)}`);
  }
  if (rule.account_id !== null) {
    lines.push(`Account is ${accountName(rule.account_id)}`);
  }
  return lines;
}
