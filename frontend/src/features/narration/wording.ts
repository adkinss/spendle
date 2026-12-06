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
  enabled: "Narration",
  base_url: "Base URL",
  model: "Model name",
  api_key: "API key",
  daily_limit: "Daily limit",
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
  return enabled ? "Narration is on" : "Narration is off";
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

/** `LLM-R24`: what a call cost, or an em dash when the provider reported no usage at all. */
export function tokenWords(call: NarrationCallFacts): string {
  if (call.prompt_tokens === null && call.completion_tokens === null) {
    return "—";
  }
  return new Intl.NumberFormat("en-US").format(
    (call.prompt_tokens ?? 0) + (call.completion_tokens ?? 0),
  );
}

/** `LLM-R24`: the two counts the total is made of, which is what the record really holds. */
export function tokenSplitWords(call: NarrationCallFacts): string {
  if (call.prompt_tokens === null && call.completion_tokens === null) {
    return "the provider reported no usage";
  }
  const counts = new Intl.NumberFormat("en-US");
  return `prompt ${counts.format(call.prompt_tokens ?? 0)} · completion ${counts.format(
    call.completion_tokens ?? 0,
  )}`;
}

/** `LLM-R24`: the six facts of a row, in the order `calls.html` draws them. */
export const CALL_COLUMNS: readonly string[] = [
  "When",
  "Who",
  "Model",
  "Tokens",
  "Outcome",
  "Payload fingerprint",
];

/** `LLM-R24`: what a row holds, as `calls.html` lists it. */
export const A_ROW_HOLDS: readonly string[] = [
  "the time of the call",
  "the member who asked for it",
  "the model that answered",
  "the token counts the provider reported",
  "the outcome: succeeded, discarded or failed",
  "a fingerprint of the payload",
];

/** `LLM-R24`: and the four things no row may carry. */
export const A_ROW_NEVER_HOLDS: readonly string[] = [
  "the payload that was sent",
  "the summary that came back",
  "the API key, or any part of it",
  "a transaction, a payee or an account name",
];

/** `LLM-R25`: the sentence under the table, because a reuse is the one call that leaves no row. */
export const A_REUSE_LEAVES_NO_ROW =
  "A member asking again for the same figures on the same day leaves no row: the stored answer is " +
  "returned and no call is made. The fingerprint is of the payload, and two members asking about " +
  "different figures have different ones.";

/** `LLM-R14`: the sentence the dialog is introduced by, naming the day the body was read at. */
export function previewReadAtWords(asOf: string, zone: string): string {
  return `Built from this household's own figures, read at ${theDayWords(asOf)}, zone ${zone}. Nothing has been sent.`;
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
  "Confirming carries the fingerprint beside the body. If the figures move before you confirm, the " +
  "body is built again, the fingerprint no longer matches, and the new one is shown rather than " +
  "narration being turned on against a body nobody has seen.";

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

/** `LLM-R21`, `LLM-R22`: the sentence under a summary, so a reader knows what they are reading. */
export function madeByWords(narration: NarrationFacts, zone: string): string {
  const at = moment(narration.made_at, zone);
  const tokens =
    narration.prompt_tokens === null && narration.completion_tokens === null
      ? ""
      : ` · ${new Intl.NumberFormat("en-US").format(
          (narration.prompt_tokens ?? 0) + (narration.completion_tokens ?? 0),
        )} tokens`;
  return `Made by ${narration.model} at ${at}${tokens} · asked for by you · a summary of the figures on this page, and a replacement for none of them.`;
}

/** `LLM-R01`: the sentence a household with narration off reads on the settings page. */
export const NOTHING_SENT_TITLE = "Narration is off — nothing has been sent";

/** And the rest of what that banner says. */
export const NOTHING_SENT_BODY =
  "No request has left this instance, and none will until it is turned on and what would be sent has " +
  "been confirmed. No summary is shown on any screen while it is off.";
