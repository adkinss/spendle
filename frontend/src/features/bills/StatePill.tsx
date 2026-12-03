/**
 * The pill a date's state is drawn as (`BIL-R29` to `BIL-R32`).
 *
 * `BIL-R31` says a state is carried by its words and not by colour alone, so the text — which the
 * server sends with the state (`spendle.bills.domain.states`) — is always what the pill shows. The
 * class only gives the words a shape and a tone, which is decision 7 of the mock sheet: a paid date
 * a solid outline, a due-soon or overdue one an alert, a skipped or paused one a muted dash. Two
 * pairs share a tone and are still told apart by their words, and every row reads with colour thrown
 * away (`SPD-R34`).
 */
import type { JSX } from "react";

import type { OccurrenceState } from "../../lib/api/bills";

const TONE: Record<OccurrenceState, string> = {
  PAID: "border-positive text-positive",
  DUE_SOON: "border-alert text-alert",
  OVERDUE: "border-alert bg-alert-soft text-alert",
  UPCOMING: "border-line-strong text-text-muted",
  SKIPPED: "border-dashed border-line-strong text-text-muted",
  PAUSED: "border-dashed border-line-strong text-text-muted",
};

export function StatePill({ state, text }: { state: OccurrenceState; text: string }): JSX.Element {
  return (
    <span
      className={`inline-block rounded-full border px-2 py-0.5 text-xs ${TONE[state]}`}
      data-state={state}
    >
      {text}
    </span>
  );
}
