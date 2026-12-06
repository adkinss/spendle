/**
 * The narration's answers, arranged the way the API really answers them.
 *
 * The household is the approved folder's own (`docs/mocks/phase-10-narration/`): read at 15 Nov 2026,
 * 15:00 in `America/New_York`, so the payload holds the dashboard's own category totals, its three
 * forecast figures, its five upcoming bills and the two insights `insights.html` draws. The summary's
 * prose names only amounts that are in that body, because `LLM-R19` throws away any answer that names
 * one of its own.
 *
 * Nothing here is invented to make a screen look right: every field is one a route really answers with
 * (`spendle/narration/api/facts.py`), and a fixture that lost a field would fail to compile rather
 * than quietly draw a blank.
 */
import type {
  NarrationCallFacts,
  NarrationCallsFacts,
  NarrationFacts,
  NarrationSettingsFacts,
  PayloadPreviewFacts,
} from "../lib/api/narration";

/** The clock the approved folder reads at: 15:00 on 15 November 2026 in New York (EST, five behind). */
export const MADE_AT = "2026-11-15T20:00:00+00:00";

/** `LLM-R01`: a new install — off, nothing saved, and the daily limit a household starts with. */
export const NARRATION_OFF: NarrationSettingsFacts = {
  enabled: false,
  base_url: "",
  model: "",
  daily_limit: 20,
  api_key_saved: false,
};

/** `LLM-R03`, `LLM-R05`: the household the folder draws, with narration on and a key saved. */
export const NARRATION_ON: NarrationSettingsFacts = {
  enabled: true,
  base_url: "https://api.example.com/v1",
  model: "example-small",
  daily_limit: 20,
  api_key_saved: true,
};

/** `LLM-R16`: the requirements text sent beside the body, word for word as the API holds it. */
export const THE_INSTRUCTION = `You are writing a short summary of one household's month.
Use only the figures in the JSON body below. Do not add, estimate,
round or work out any figure of your own: every amount you write must
appear in the body, exactly as it appears there. Write plain prose of
three to six sentences. Name no account, institution, person or
merchant, because none of them is in the body.`;

/** `D34`: the body's SHA-256, which the enable request carries back. */
export const THE_FINGERPRINT = "9f2c1d84a6be7c0e5a4f3d2b1c0e9f8a7b6c5d4e3f2a1b0c9d8e7f6a5b4c3d2e";

/**
 * `LLM-R12`, `LLM-R14`: the exact body, as one string.
 *
 * It is the body `the_payload` builds for this household, which is why its line breaks are the ones a
 * call really sends: `preview.html`'s own, with a bill as its category, its amount and its due date
 * and an insight as its rule, its severity and its figures.
 */
export const THE_BODY = `{
  "as_of": "2026-11-15",
  "month": "2026-11",
  "categories": [
    { "name": "Groceries", "spent": "-286.14" },
    { "name": "Dining", "spent": "-148.90" },
    { "name": "Shopping", "spent": "-112.43" },
    { "name": "Transport", "spent": "-96.00" },
    { "name": "Utilities", "spent": "-74.00" },
    { "name": "Fees & charges", "spent": "-15.00" },
    { "name": "Uncategorized", "spent": "-80.00" }
  ],
  "forecast": [
    { "label": "November 2026, actual", "amount": "-812.47" },
    { "label": "November 2026, committed", "amount": "-1968.49" },
    { "label": "November 2026, projected", "amount": "-1152.00" },
    { "label": "Pay period 25 Oct – 24 Nov, low point", "amount": "-64.20", "on": "2026-11-24" }
  ],
  "bills": [
    { "category": "Internet", "amount": "-64.50", "due": "2026-11-19" },
    { "category": "Entertainment", "amount": "-18.00", "due": "2026-11-22" },
    { "category": "Insurance", "amount": "-142.00", "due": "2026-11-28" },
    { "category": "Housing", "amount": "-1650.00", "due": "2026-12-01" },
    { "category": "Health & fitness", "amount": "-45.00", "due": "2026-12-05" }
  ],
  "insights": [
    { "rule": "PRICE_INCREASED", "severity": "WARNING", "figures": [ "15.99", "18.00", "2.01" ] },
    { "rule": "BANK_FEES", "severity": "INFO", "figures": [ "90.00", "30.00" ] }
  ]
}`;

/** `LLM-R14`: the preview the Owner confirms before the switch is turned on. */
export const THE_PREVIEW: PayloadPreviewFacts = {
  as_of: "2026-11-15",
  month: "2026-11",
  instruction: THE_INSTRUCTION,
  payload: THE_BODY,
  fingerprint: THE_FINGERPRINT,
};

/** `LLM-R21`, `LLM-R22`: the narration the folder draws, made by `example-small` at 15:00. */
export const THE_NARRATION: NarrationFacts = {
  outcome: "SUCCEEDED",
  text:
    "November has cost $812.47 so far. The bills you have confirmed come to $1,968.49, and the " +
    "forecast expects a further $1,152.00 before the month is out. Groceries is the largest " +
    "category at $286.14, ahead of Dining at $148.90. A subscription has risen from $15.99 to " +
    "$18.00 a month, and fees have cost $90.00 over 90 days — about $30.00 a month. The pay " +
    "period's low point is $64.20 on 24 November 2026, before the next pay lands.",
  model: "example-small",
  made_at: MADE_AT,
  prompt_tokens: 1_100,
  completion_tokens: 184,
  reason: null,
  fingerprint: THE_FINGERPRINT,
};

/** `LLM-R19`, `LLM-R20`: the same request, discarded whole, with the reason the record keeps. */
export const THE_DISCARDED: NarrationFacts = {
  outcome: "DISCARDED",
  text: null,
  model: "example-small",
  made_at: MADE_AT,
  prompt_tokens: 910,
  completion_tokens: 0,
  reason: "it named an amount that is not in the figures it was given",
  fingerprint: THE_FINGERPRINT,
};

/** `LLM-S18`: a Viewer's own summary — a shorter answer, of their own figures. */
export const THE_VIEWERS_NARRATION: NarrationFacts = {
  ...THE_NARRATION,
  text:
    "November has cost $148.90 so far, all of it Dining, and the forecast expects $1,152.00 more " +
    "before the month is out.",
  made_at: "2026-11-15T20:05:00+00:00",
  prompt_tokens: 540,
  completion_tokens: 72,
};

/** `LLM-R25`: a household that has made no call in the window, so the panel has nothing to draw. */
export const NO_CALLS: NarrationCallsFacts = {
  since: "2026-10-16T04:00:00+00:00",
  calls: [],
};

/** `LLM-R24`: the record, with the six facts `LLM-S19` reads and the two outcomes `LLM-S20` warns of. */
export const THE_CALLS: NarrationCallsFacts = {
  since: "2026-10-16T04:00:00+00:00",
  calls: [
    {
      at: MADE_AT,
      member: { id: "sam", name: "Sam Rivera", role: "OWNER" },
      model: "example-small",
      prompt_tokens: 1_100,
      completion_tokens: 184,
      outcome: "SUCCEEDED",
      reason: null,
      payload_fingerprint: THE_FINGERPRINT,
    },
    {
      at: "2026-11-15T19:22:00+00:00",
      member: { id: "sam", name: "Sam Rivera", role: "OWNER" },
      model: "example-small",
      prompt_tokens: 910,
      completion_tokens: 0,
      outcome: "DISCARDED",
      reason: "it named an amount that is not in the figures it was given",
      payload_fingerprint: THE_FINGERPRINT,
    },
    {
      // `LLM-R27`: the provider did not answer, so it reported no usage at all.
      at: "2026-11-15T19:20:00+00:00",
      member: { id: "sam", name: "Sam Rivera", role: "OWNER" },
      model: "example-small",
      prompt_tokens: null,
      completion_tokens: null,
      outcome: "FAILED",
      reason: "the provider did not answer within 30 seconds",
      payload_fingerprint: THE_FINGERPRINT,
    },
    {
      at: "2026-11-15T20:05:00+00:00",
      member: { id: "priya", name: "Priya Raman", role: "VIEWER" },
      model: "example-small",
      prompt_tokens: 540,
      completion_tokens: 72,
      outcome: "SUCCEEDED",
      reason: null,
      payload_fingerprint: "3a77b0c95e14d2f8a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718",
    },
    {
      at: "2026-11-14T01:58:00+00:00",
      member: { id: "alex", name: "Alex Rivera", role: "MEMBER" },
      model: "example-small",
      prompt_tokens: null,
      completion_tokens: null,
      outcome: "FAILED",
      reason: "the provider answered with a malformed body",
      payload_fingerprint: "7c10fe34b8a29d51c2d3e4f5a6b70819a2b3c4d5e6f708192a3b4c5d6e7f8091",
    },
  ] satisfies NarrationCallFacts[],
};
