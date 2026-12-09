/**
 * The narration screens' words: a state, an outcome, the settings' names, and the record's own facts.
 *
 * Three of these are the parent spec's rules rather than choices. An instant is written where the
 * household is (`SPD-R05`, `SPD-R06`), which is what `moment` is for and is imported rather than
 * written twice. A state is always said in words as well as drawn, because nothing here is carried by
 * colour alone (`SPD-R34`) — which is why every outcome wears a word beside its pill. And an amount a
 * summary names is the summary's own text (`LLM-R21`): this module formats no money at all, because a
 * narration is prose rather than a figure anything reads.
 *
 * **The trail's changes carry JSON scalars rather than strings.** A narration setting's record holds
 * `false` and `true`, a number, and an empty string (`narration/domain/settings.py`'s `as_details`), so
 * `settingValueWords` turns each of them into the word the page draws — On, Off, the number as it is,
 * and `(empty)` for a value that has never been set.
 *
 * **A narration that was reused is not a call** (`LLM-R18`, `LLM-R25`), so the record's own sentence
 * says so rather than leaving a missing row to be noticed.
 */
import type { AuditRecordFacts } from "../../lib/api/identity";
import type { CallOutcome, NarrationCallFacts, NarrationFacts } from "../../lib/api/narration";
import { moment } from "../accounts/wording";

/** `SPD-R05`, `SPD-R06`: an instant as the household writes it, imported rather than written twice. */
export { moment };

/** `LLM-R03`: what each of the narration's settings is called, as the form and the trail name it. */
export const NARRATION_SETTING_WORDS: Record<string, string> = {
  enabled: "AI summaries",
  base_url: "Service address",
  model: "Model",
  api_key: "Key",
  daily_limit: "Summaries a day",
};

/** One setting as the trail names it, with an unknown one said plainly rather than hidden. */
export function settingWords(setting: string): string {
  return NARRATION_SETTING_WORDS[setting] ?? setting;
}

/** A value as the page draws it: a switch's own words, a number as it is, and `(empty)` for nothing. */
export function settingValueWords(value: unknown): string {
  if (typeof value === "boolean") {
    return value ? "On" : "Off";
  }
  if (typeof value === "number") {
    return String(value);
  }
  if (typeof value === "string") {
    return value === "" ? "(empty)" : value;
  }
  return "—";
}

/** One change of these settings, with both of its values already written out. */
export type NarrationChange = { setting: string; from: string; to: string };

/** `LLM-R05`: the changes a `narration_settings_changed` record holds, in the order it holds them. */
export function narrationChanges(event: AuditRecordFacts): NarrationChange[] {
  const held = event.details.changes;
  if (!Array.isArray(held)) {
    return [];
  }
  return held.flatMap((one) => {
    const change = one as { setting?: unknown; from?: unknown; to?: unknown };
    return typeof change.setting === "string"
      ? [
          {
            setting: change.setting,
            from: settingValueWords(change.from),
            to: settingValueWords(change.to),
          },
        ]
      : [];
  });
}

/** `LLM-R21`: the label every summary is drawn under, and never anything else. */
export const SUMMARY_LABEL = "AI-generated summary";

/** `LLM-R01`, `LLM-R02`: the words a narration's own state is said in, on the page and on the card. */
export function narrationStateWords(enabled: boolean): string {
  return enabled ? "AI summaries are on." : "AI summaries are off.";
}

/** `LLM-R24`, `LLM-R25`: the three outcomes, as a row says them. */
const OUTCOME_WORDS: Record<CallOutcome, string> = {
  SUCCEEDED: "Succeeded",
  DISCARDED: "Discarded",
  FAILED: "Failed",
};

/** The word on a row's outcome pill. */
export function outcomeWords(outcome: CallOutcome): string {
  return OUTCOME_WORDS[outcome];
}

/**
 * `SPD-R34`, `INS-R31`'s pattern: an outcome told apart by a word, a glyph and a border shape.
 *
 * A succeeded call wears the sheet's positive colour; a discard and a failure share the alert colour
 * and are still told apart, because a discard is a judgement about an answer that arrived and a
 * failure is an answer that never did.
 */
export function outcomeSkin(outcome: CallOutcome): string {
  if (outcome === "SUCCEEDED") {
    return "border-solid border-positive text-positive";
  }
  return outcome === "DISCARDED"
    ? "border-dashed border-alert text-alert"
    : "border-dotted border-alert text-alert";
}

/** The glyph beside it. */
export function outcomeGlyph(outcome: CallOutcome): string {
  return outcome === "SUCCEEDED" ? "●" : outcome === "DISCARDED" ? "◆" : "▲";
}

/**
 * `LLM-R24`: what a call cost, as the record's own cell.
 *
 * The cell is one line — the total, then the two counts it is made of — because what the record
 * really holds is the two counts, and section 5.14 of the plain-words amendment writes them "in" and
 * "out" rather than as the provider's own two names for them. A provider that reported no usage at
 * all leaves an em dash.
 */
export function tokenWords(call: NarrationCallFacts): string {
  if (call.prompt_tokens === null && call.completion_tokens === null) {
    return "—";
  }
  const counts = new Intl.NumberFormat("en-US");
  const asked = call.prompt_tokens ?? 0;
  const answered = call.completion_tokens ?? 0;
  return `${counts.format(asked + answered)} · ${counts.format(asked)} in · ${counts.format(
    answered,
  )} out`;
}

/** `LLM-R24`: the six facts of a row, in the order `calls.html` draws them. */
export const CALL_COLUMNS: readonly string[] = [
  "When",
  "Who",
  "Model",
  "Tokens",
  "Outcome",
  "Fingerprint",
];

/**
 * `LLM-R24`: what a row holds, and the four things it may never hold, as one line.
 *
 * The two lists `calls.html` drew became this sentence in section 5.14 of the plain-words amendment:
 * a row keeps six facts and never keeps what was sent or what came back.
 */
export const A_ROW_KEEPS =
  "A row keeps the time, who asked, the model, the token counts, the result and a fingerprint. It " +
  "never keeps what was sent, the summary, your key, or any name.";

/** `LLM-R25`: the sentence under the table, because a reuse is the one call that leaves no row. */
export const A_REUSE_LEAVES_NO_ROW =
  "Asking again for the same figures on the same day returns the stored answer: no new request is " +
  "made. The fingerprint is of what was sent, and two members asking about different figures have " +
  "different ones.";

/** `LLM-R14`: the sentence the dialog is introduced by, naming the day the body was read at. */
export function previewReadAtWords(asOf: string): string {
  return `Built from your own figures on ${theDayWords(asOf)}. Nothing has been sent.`;
}

/** `LLM-R14`: the path the provider adapter appends to a service address (`narration/adapters/openai.py`). */
const COMPLETIONS_PATH = "chat/completions";

/**
 * `LLM-R14`: the address a call would be posted to, as `preview.html`'s caption names it.
 *
 * The caption carries the address beside the fingerprint, with no sentence around them, so an Owner
 * reads where the body would go as well as what it is. The path is the adapter's own, written here so
 * the dialog names the address a call really uses rather than a second name for it.
 */
export function thePostAddressWords(serviceAddress: string): string {
  // The adapter strips a trailing slash before it appends its path, so the caption names the address a
  // call really uses rather than one with two slashes in it.
  return `POST ${serviceAddress.replace(/\/+$/, "")}/${COMPLETIONS_PATH}`;
}

/**
 * `SPD-R04`: a calendar day as a member writes it.
 *
 * A day has no zone, so it is read at noon UTC and written in UTC: a date rendered in the household's
 * own zone could fall on the day before for a household far enough east or west of it, which would be a
 * date nobody typed.
 */
export function theDayWords(day: string): string {
  const at = new Date(`${day}T12:00:00Z`);
  if (Number.isNaN(at.getTime())) {
    return day;
  }
  return new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeZone: "UTC" }).format(at);
}

/** `LLM-R14`, `D34`: the note under the body, which is what confirming carries. */
export const THE_FINGERPRINT_NOTE =
  "If your figures change before you confirm, the new body is shown first.";

/** `LLM-R13`: what is in the body, as `preview.html` lists it. */
export const IN_THE_BODY: readonly string[] = [
  "the month's category totals",
  "the forecast's period figures, each with its label",
  "each confirmed bill's category, amount and due date",
  "each open insight's rule, severity and figures",
];

/** `LLM-R13`: the four kinds of thing the body may never hold. */
export const NEVER_IN_IT: readonly string[] = [
  "a transaction description, a payee or a note",
  "an account name or an institution name",
  "a member's name or a login name",
  "a balance, an internal id or a credential",
];

/**
 * `LLM-R22`: the sentence under a summary — the model that wrote it and when, and nothing else.
 *
 * The approved `summary.html` of 2026-12-07 writes it "Written by example-small, 15 Nov 2026,
 * 15:00." The token count belongs to the Owner's call records (`LLM-R24`), where it is already
 * shown, and the card's own label already says it is an AI-generated summary (`LLM-R21`).
 */
export function madeByWords(narration: NarrationFacts, zone: string): string {
  return `Written by ${narration.model}, ${moment(narration.made_at, zone)}.`;
}

/** `LLM-R01`, `LLM-R02`: the banner a household with AI summaries off reads on the settings page. */
export const NOTHING_SENT_TITLE = narrationStateWords(false);

/** And the rest of what that banner says. */
export const NOTHING_SENT_BODY =
  "Nothing has been sent, and none will be until you turn them on.";

/** `LLM-R02`: the banner once they are on, on the same page. */
export const SUMMARIES_ON_BODY =
  "A summary is made only when you ask for one, from your own figures.";
