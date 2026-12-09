/**
 * The insights screens' words: a severity, a state, a rule, the rows behind a finding, and an instant.
 *
 * Three of these are the parent spec's rules rather than choices. An amount is rendered with its
 * symbol, its separators, two decimals and a sign (`SPD-R08`), which is `accounts/wording`'s `money`
 * and is imported rather than written twice; an instant is written in the member's own zone
 * (`SPD-R05`, `SPD-R06`), which is what `moment` is for; and a state is always said in words as well as
 * drawn, because nothing here is carried by colour alone (`SPD-R34`, `INS-R31`) — which is why every
 * severity wears a glyph and a border shape beside its word.
 *
 * **A count of rows says which rows.** `INS-R02` makes the evidence of a finding the rows it cites, and
 * `evidenceWords` counts them by kind, because "3 transactions" and "3 months" are different answers to
 * "what does this rest on" and a single total would hide that.
 *
 * **The savings label names the state being looked at.** `INS-R29` sums the findings in the state the
 * viewer is looking at and `SPD-R23` forbids presenting the total as money already saved, so the label
 * is built from the chip rather than written once — and the amount beneath it is the answer's own
 * `in_words`, which already says "an estimate".
 */
import { moment } from "../accounts/wording";
import { money as amountIn } from "../accounts/wording";
import type {
  EvidenceFacts,
  EvidenceKind,
  HiddenCountFacts,
  InsightFacts,
  InsightState,
  RuleCountFacts,
  RuleName,
  SeenInsightFacts,
  Severity,
  TheListFacts,
} from "../../lib/api/insights";

export { moment, postedWords } from "../accounts/wording";

/** `SPD-R08`: an amount with its currency, its separators, two decimals and its own sign. */
export function money(minorUnits: number, currency = "USD"): string {
  return amountIn(minorUnits, currency);
}

/** `INS-R31`, `SPD-R34`: the glyph each severity wears beside its own word. */
const SEVERITY_GLYPHS: Record<Severity, string> = { ALERT: "▲", WARNING: "◆", INFO: "●" };

/**
 * The three severities, each told apart by a word, a glyph and a border shape (decision 2).
 *
 * Alert and warning share the sheet's one alert colour and are still told apart, which is the point of
 * the shapes: nothing on a card is carried by colour alone (`INS-R31`, `INS-S34`).
 */
const SEVERITY_SKINS: Record<Severity, string> = {
  ALERT: "border-solid border-alert bg-alert-soft text-alert",
  WARNING: "border-dashed border-alert text-alert",
  INFO: "border-dotted border-line-strong text-text-muted",
};

/** The pill an insight's severity is drawn in. */
export function severitySkin(severity: Severity): string {
  return SEVERITY_SKINS[severity];
}

/** The glyph beside it. */
export function severityGlyph(severity: Severity): string {
  return SEVERITY_GLYPHS[severity];
}

/** `INS-R31`: the edge a card wears, so the three sorts are told apart at a glance as well as by word. */
export function severityEdge(severity: Severity): string {
  return severity === "INFO" ? "border-l-line-strong" : "border-l-alert";
}

const CONFIDENCE_WORDS: Record<InsightFacts["confidence"], string> = {
  LOW: "Low",
  MEDIUM: "Medium",
  HIGH: "High",
};

/** `INS-R05`, decision 3: the word for how sure a rule is, with the measure it came from beside it. */
export function confidenceWords(insight: InsightFacts): string {
  return `${CONFIDENCE_WORDS[insight.confidence]}: ${insight.confidence_measure}`;
}

/**
 * `INS-R32`: each rule's own plain name, which is what a member reads.
 *
 * The spec's identifiers are what a test, a log or a support question quotes; a card, a filter and a
 * page of one finding name the type in words a person would say out loud. Held here once so the
 * list, the chooser, the finding's page and the rules page cannot name one type two ways.
 */
const RULE_WORDS: Record<RuleName, string> = {
  CATEGORY_ABOVE_USUAL: "Spending more than usual",
  BILL_EARLIER_OR_EXTRA: "Bill paid twice",
  DUPLICATE_SUBSCRIPTION: "Similar subscriptions",
  NEW_REPEATING_CHARGE: "New repeating charge",
  PRICE_INCREASED: "Price went up",
  BANK_FEES: "Bank fees",
};

/** The words one type is named in. */
export function ruleWords(rule: RuleName): string {
  return RULE_WORDS[rule];
}

/** `INS-R26`, `INS-R28`: the four things a member can be looking at, as the approved page draws them. */
export type Chip = "OPEN" | "DISMISSED" | "SNOOZED" | "ALL";

/** The four chips in the order they are offered, with `All` last because it asks for everything. */
export const CHIPS: readonly Chip[] = ["OPEN", "DISMISSED", "SNOOZED", "ALL"];

const CHIP_WORDS: Record<Chip, string> = {
  OPEN: "Open",
  DISMISSED: "Dismissed",
  SNOOZED: "Snoozed",
  ALL: "All",
};

/** The word on a chip. */
export function chipWords(chip: Chip): string {
  return CHIP_WORDS[chip];
}

/** `INS-R22`: a state as a member reads it. */
export function stateWords(state: InsightState): string {
  return CHIP_WORDS[state];
}

/** `INS-R29`: the word the savings label uses for the state being looked at. */
export function savingsStateWords(chip: Chip): string {
  return chip === "ALL" ? "every state" : CHIP_WORDS[chip].toLowerCase();
}

/** `INS-R29`, `SPD-R23`: the label the estimate is introduced by, never as money already saved. */
export function savingsLabel(chip: Chip): string {
  return chip === "OPEN" ? "Could save" : `Could save (${savingsStateWords(chip)})`;
}

/** `INS-R26`: how many the answer says are hidden under one state. */
export function hiddenCount(hidden: HiddenCountFacts[], state: "DISMISSED" | "SNOOZED"): number {
  return hidden.find((one) => one.state === state)?.count ?? 0;
}

/** `INS-R26`: the count of everything hidden from this member, added up. */
export function hiddenTotal(hidden: HiddenCountFacts[]): number {
  return hidden.reduce((sum, one) => sum + one.count, 0);
}

/**
 * `INS-R28`: one rule's own two counts as one line — "1 open · 0 hidden".
 *
 * `raised` is the findings of this rule open for this member and `withheld` is the ones hidden from
 * them by their own acts, because that is what `per_rule` counts: this application keeps no record of
 * what a rule examined (`PLAN.md`'s 7.4d note), so the line says open and hidden rather than
 * replicating the approved pages' longer note. Found by rule, so the card and the list's counts line are
 * one number told twice rather than two readings of one list (`SPD-R36`).
 */
export function ruleCountWords(perRule: RuleCountFacts[], rule: RuleName): string {
  const held = perRule.find((one) => one.rule === rule);
  return `${String(held?.raised ?? 0)} open · ${String(held?.withheld ?? 0)} hidden`;
}

const KIND_WORDS: Record<EvidenceKind, [string, string]> = {
  TRANSACTION: ["transaction", "transactions"],
  BILL: ["bill", "bills"],
  MONTH: ["month", "months"],
};

/** `INS-R02`: the rows a finding rests on, counted by kind — "3 transactions · 3 months". */
export function evidenceWords(rows: EvidenceFacts[]): string {
  const parts: string[] = [];
  for (const kind of ["TRANSACTION", "BILL", "MONTH"] as const) {
    const count = rows.filter((row) => row.kind === kind).length;
    if (count === 0) {
      continue;
    }
    const words = KIND_WORDS[kind];
    parts.push(`${String(count)} ${count === 1 ? words[0] : words[1]}`);
  }
  return parts.length === 0 ? "no rows" : parts.join(", ");
}

/** `INS-R09`, `INS-R33`: the moment a card's "Found" row names, which is when it was raised. */
export function foundWords(insight: InsightFacts, zone: string): string {
  return moment(insight.raised_at, zone);
}

/**
 * `INS-R30`, `SPD-R24`: the last successful sync behind this finding's data, as the *Data from* row's
 * own value.
 *
 * A household nothing has ever synced for has no instant at all, and an em dash or a date of nought
 * would both read as a sync — so the absence is said in words instead (`SPD-R25`).
 */
export function syncedWords(seen: SeenInsightFacts, zone: string): string {
  return seen.last_successful_sync_at === null
    ? "no sync has succeeded yet"
    : moment(seen.last_successful_sync_at, zone);
}

/**
 * `INS-R22`: what a member's own act made of this finding — the act, the time and the reason.
 *
 * The member is the reader, so the act is said to be theirs rather than naming a person: a read of this
 * list is the reader's own (`INS-R22`), and the answer carries no other member's name at all.
 */
export function hiddenStateWords(seen: SeenInsightFacts, zone: string): string | null {
  if (seen.state === "OPEN") {
    return null;
  }
  const act = seen.state === "DISMISSED" ? "Dismissed" : "Snoozed";
  return `${act} ${byYouWords(seen, zone)}`;
}

/**
 * `INS-R22`, `INS-R33`: the act as the reader's own — the time they set it, and the reason they gave.
 *
 * The member is the reader, so the act is said to be theirs rather than naming a person: a read of this
 * list is the reader's own (`INS-R22`), and the answer carries no other member's name at all. It is the
 * value of a card's own row, whose label already says which act it was (`INS-R33`).
 */
export function byYouWords(seen: SeenInsightFacts, zone: string): string {
  const when = seen.set_at === null ? "" : ` on ${moment(seen.set_at, zone)}`;
  const why =
    seen.reason === null || seen.reason === "" ? "" : ` — “${seen.reason.replaceAll('"', "'")}”`;
  return `by you${when}${why}`;
}

/**
 * `INS-R23`, `INS-R24`: what brings a hidden finding back, which is the rule rather than an act.
 *
 * Nothing brings either back early: a dismissal returns when the finding's evidence changes, and a
 * snooze when its window ends. No screen offers an act for it, because the spec names none (decision 14).
 */
export function backWords(seen: SeenInsightFacts, zone: string): string | null {
  if (seen.state === "SNOOZED") {
    return seen.snoozed_until === null
      ? "when this window ends"
      : `on ${moment(seen.snoozed_until, zone)}`;
  }
  if (seen.state === "DISMISSED") {
    return "if anything about it changes";
  }
  return null;
}

/** `INS-R27`: the note under the list, which names the window read and the order it came in. */
export function showingWords(answer: TheListFacts): string {
  const from = answer.insights.length === 0 ? 0 : answer.offset + 1;
  const to = answer.offset + answer.insights.length;
  return `Showing ${String(from)}–${String(to)} of ${String(answer.total)}, most urgent first.`;
}

/**
 * `INS-R30`: the one line under the title, which names the sync every finding in the list rests on.
 *
 * It is said once for the whole list rather than on each card, because every finding rests on the same
 * data. A household nothing has ever synced for has no instant to name, and the absence is said in
 * words rather than drawn as an em dash that could be read as a time (`SPD-R25`).
 */
export function headerWords(answer: TheListFacts, zone: string): string {
  const intro = "Things in your spending worth a second look.";
  return answer.last_successful_sync_at === null
    ? `${intro} Nothing has synced from your bank yet.`
    : `${intro} Last synced ${moment(answer.last_successful_sync_at, zone)}.`;
}

/** `INS-R33`: the four labels an insight's own facts are set out under, on the card. */
export const ROW_LABELS = {
  couldSave: "Could save",
  howSure: "How sure",
  basedOn: "Based on",
  dataFrom: "Data from",
  found: "Found",
  dismissed: "Dismissed",
  snoozed: "Snoozed",
  back: "Back",
} as const;

/**
 * `INS-R33`, `SPD-R37`: the words the three acts on a card carry, which are both their accessible
 * name and their tooltip. The clock says "later" without saying a window, so the words carry it.
 */
export const CARD_ACTS = {
  review: "Review",
  snooze: "Snooze for 30 days",
  dismiss: "Dismiss",
} as const;

/** `INS-R06`, `INS-R10`, `SPD-R25`: what a list with nothing in it says, and why it is not a failure. */
export const NO_INSIGHTS_WORDS = "Nothing to look at right now.";
export const NO_INSIGHTS_AFTER = "New ones show up here after each sync.";

/** `INS-R28`, `SPD-R25`: a filter that matched nothing. */
export const NOTHING_MATCHES_WORDS = "Nothing matches this filter.";

/** `SPD-R25`, `SPD-R27`: a read that could not be made, in words that do not leak the server's own. */
export const COULD_NOT_READ_TITLE = "Couldn't load insights.";
export const COULD_NOT_READ_BODY = "Nothing was changed.";

/** `INS-R28`: the head of the counts-by-type table that replaced the one-line list of six rules. */
export const BY_TYPE_HEAD = "Type";

/**
 * `INS-R15` to `INS-R20`: the bar each rule has to clear, in the approved pages' own words.
 *
 * A finding without the bar it cleared is a finding a member cannot weigh (decision 6), so the rule's
 * own threshold is drawn on its card. Each one is the sentence the approved sheet of 2026-12-09 draws:
 * something a member could act on rather than a description of the code that checks it — "when a bill's
 * price goes up", not a paragraph about accepted price changes.
 */
export const RULE_THRESHOLDS: Record<RuleName, string> = {
  PRICE_INCREASED: "when a bill's price goes up",
  DUPLICATE_SUBSCRIPTION: "when two subscriptions in one category are within 25% of each other",
  CATEGORY_ABOVE_USUAL:
    "when a category is at least 25% and $50 above your usual for this point in the month",
  BILL_EARLIER_OR_EXTRA: "when one bill is paid twice in its own period",
  NEW_REPEATING_CHARGE: "when a charge repeats in the last 60 days and isn't a bill yet",
  BANK_FEES: "when bank fees pass $50 in three months",
};

/**
 * `INS-R23`, `INS-R24`: the one line under the two acts, saying what each does and what neither does.
 *
 * These are the two requirements' own rules rather than figures: neither act changes the household's
 * money, which is what the sentence says. The approved sheet of 2026-12-09 removed the table that used
 * to drawn each act against what brings it back, because the fields beside it and this one line say
 * everything a member needs (decision 14: no screen offers an act for bringing a finding back).
 */
export const HIDING_WORDS =
  "Dismiss hides it for you until something about it changes. Snooze hides it for you for the days you " +
  "choose. Neither changes your household's money.";

/** `INS-R02`: the rows of one kind a finding cites, in the order the answer carries them. */
export function rowsOfKind(rows: EvidenceFacts[], kind: EvidenceKind): EvidenceFacts[] {
  return rows.filter((one) => one.kind === kind);
}

/**
 * `INS-R02`, `SPD-R04`: the month this insight's own rows fall in, as "Dec 2026".
 *
 * The approved `evidence.html` heads its first table with the month it covers, so the month is read from
 * the rows themselves rather than from the clock: a fading insight is read as it was when it was raised.
 */
export function monthOfRowsWords(rows: EvidenceFacts[]): string {
  const dated = rows.find((one) => one.on !== null);
  if (dated === undefined || dated.on === null) {
    return "Nothing dated";
  }
  return new Intl.DateTimeFormat("en-GB", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${dated.on}T00:00:00Z`));
}

/** `INS-R03`: what a set of rows comes to, in minor units — the arithmetic a table's own total is. */
export function sumOf(rows: EvidenceFacts[]): number {
  return rows.reduce((sum, one) => sum + one.amount_minor, 0);
}

/**
 * `INS-R03`, `INS-R17`: the months' average, which is the baseline a finding is measured against.
 *
 * Whole minor units, rounded, because an amount here is never a fraction of a cent (`SPD-R01`). The
 * figure is the *rows'* own arithmetic and is drawn beside them; the finding's estimate is the
 * engine's, and stays the answer's (`INS-R04`).
 */
export function averageOf(rows: EvidenceFacts[]): number {
  return rows.length === 0 ? 0 : Math.round(sumOf(rows) / rows.length);
}

/** The size of an amount without its sign, which is how spending is drawn where a sign only repeats it. */
export function magnitudeOf(minorUnits: number): number {
  return Math.abs(minorUnits);
}

/**
 * `SPD-R08`, `Money.format`: an amount as a **size** rather than as a movement — "$400.00", never "+$400.00".
 *
 * The working draws spending against the baseline it is measured against, and both figures are
 * magnitudes: an explicit `+` on the first would read as money coming in, which is the opposite of what
 * the table above it says. `Money.format` prints a positive amount unsigned by default, which is what
 * the answer's own label does — so this is `money`'s own rendering with the sign a size does not have.
 */
export function magnitudeInWords(minorUnits: number, currency = "USD"): string {
  const held = money(Math.abs(minorUnits), currency);
  return held.startsWith("+") ? held.slice(1) : held;
}
