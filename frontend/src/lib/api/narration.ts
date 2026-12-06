/**
 * The narration area's calls, one function per route of `010-ai-insights.md`.
 *
 * Six functions over four addresses. The settings are read by every member and written by an active
 * Owner alone (`LLM-R02`); the preview is a read that sends nothing (`LLM-R14`); the narration itself
 * is asked for with `POST` and read back with `GET`, and both answer the same shape, because what a
 * member has is one narration (`LLM-R17`, `LLM-R18`); and the call records are the Owner's read
 * (`LLM-R20`, `LLM-R24`).
 *
 * **Three things cross as text and stay text.** The payload is a string rather than an object, because
 * it is what a call sends and what `D34`'s fingerprint is a digest of: a screen draws it as it stands
 * and sends `fingerprint` back with the switch. A narration is plain text (`LLM-R21`) and is never
 * parsed for figures. And the key has no field anywhere (`LLM-R05`): what a route answers about it is
 * `api_key_saved`, which is a fact about the setting rather than a value.
 *
 * **A write repeats the session's token** (`IDN-R41`), which is what `csrfHeaders` is for; the
 * submission is additive, so a setting a form does not name is left as it is.
 */
import { apiRequest } from "./client";
import { csrfHeaders } from "./csrf";
import type { Role } from "./identity";

/** `LLM-R03`, `LLM-R05`: the switch, the four settings, and never the key. */
export type NarrationSettingsFacts = {
  enabled: boolean;
  base_url: string;
  model: string;
  daily_limit: number;
  /** `LLM-R05`: whether a key is stored. The key itself is never in a response. */
  api_key_saved: boolean;
};

/**
 * `LLM-R03`, `LLM-R04`: what a change carries.
 *
 * Optional because the route is additive, and because two of the four are the key and the switch: an
 * empty key means "leave the saved one alone" (a form can never show it), and `enabled: true` is
 * accepted only when it carries the fingerprint of the body the Owner was shown (`D34`).
 */
export type NarrationSettingsSubmission = {
  enabled?: boolean;
  base_url?: string;
  model?: string;
  api_key?: string;
  daily_limit?: number;
  previewed_fingerprint?: string;
};

/** `LLM-R14`, `LLM-R15`, `D34`: the body that would be sent, its instruction, and its digest. */
export type PayloadPreviewFacts = {
  as_of: string;
  month: string;
  instruction: string;
  payload: string;
  fingerprint: string;
};

/** `LLM-R19`, `LLM-R25`: what came of a narration this member has. */
export type NarrationOutcome = "SUCCEEDED" | "DISCARDED";

/** `LLM-R21`, `LLM-R22`, `LLM-R24`: the narration this member has now, and what made it. */
export type NarrationFacts = {
  outcome: NarrationOutcome;
  /** `LLM-R19`: nothing at all for an answer that was discarded whole. */
  text: string | null;
  model: string;
  made_at: string;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  /** `LLM-R20`: why it was discarded, and nothing for one that was kept. */
  reason: string | null;
  fingerprint: string;
};

/** `LLM-R24`, `LLM-R25`: the three outcomes a recorded call can have. */
export type CallOutcome = "SUCCEEDED" | "DISCARDED" | "FAILED";

/** `LLM-R24`: the member behind one row, as that member stands now. */
export type WhoAskedFacts = { id: string; name: string; role: Role };

/** `LLM-R24`, `LLM-S19`: one recorded call, and never the payload or the narration. */
export type NarrationCallFacts = {
  at: string;
  member: WhoAskedFacts | null;
  model: string;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  outcome: CallOutcome;
  reason: string | null;
  payload_fingerprint: string;
};

/** `calls.html`: the rows the panel draws, and the window they were read over. */
export type NarrationCallsFacts = { since: string; calls: NarrationCallFacts[] };

/** A write's own request: the session's token and the body the route's model reads (`IDN-R41`). */
function write(body: unknown): RequestInit {
  const headers = new Headers(csrfHeaders());
  headers.set("content-type", "application/json");
  return { method: "PATCH", headers, body: JSON.stringify(body) };
}

/** `LLM-R01`, `LLM-R03`: the switch and the four settings, answered to every signed-in member. */
export const readNarrationSettings = (): Promise<NarrationSettingsFacts> =>
  apiRequest("narration/settings");

/** `LLM-R02`, `LLM-R04`: an Owner changes a setting; the switch carries the preview's fingerprint. */
export const changeNarrationSettings = (
  submission: NarrationSettingsSubmission,
): Promise<NarrationSettingsFacts> => apiRequest("narration/settings", write(submission));

/** `LLM-R14`: the exact body that would be sent, read without sending anything. */
export const readThePayloadPreview = (): Promise<PayloadPreviewFacts> =>
  apiRequest("narration/preview");

/** `LLM-R18`, `LLM-R22`: the last narration this member was given, and nothing sent for it. */
export const readTheNarration = (): Promise<NarrationFacts> => apiRequest("narration");

/** `LLM-R17`: ask for a narration of this member's own figures — made, or reused (`LLM-R18`). */
export const askForANarration = (): Promise<NarrationFacts> =>
  apiRequest("narration", { method: "POST", headers: csrfHeaders() });

/** `LLM-R20`, `LLM-R24`: the record each call left, which is an active Owner's to read. */
export const readTheCallRecords = (): Promise<NarrationCallsFacts> => apiRequest("narration/calls");
