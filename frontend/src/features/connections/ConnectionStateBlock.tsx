/**
 * The five states, as the one block every connection card carries: `SYN-R29` to `SYN-R31`.
 *
 * `docs/mocks/phase-03-simplefin/failure-states.html` draws this block five times over so a review
 * can compare the states side by side, and `connections.html` draws it once per card — so it is one
 * component, and the two drawings cannot drift apart. Two things are in it, and each is a rule: the
 * state's own name (`SYN-R29`) and `SYN-R31`'s last successful sync time, and `SYN-R30`'s
 * plain-language sentence — which is the **server's**, printed from `state_text` rather than written
 * here, so a state means one thing in this application.
 *
 * The state is carried by its words (`SYN-R31`), and never by colour alone (`SPD-R34`): the pill's
 * tone is a second signal beside the sentence, and a reader who cannot see the colour still reads
 * exactly which of the five states this is.
 *
 * A second, shorter phrase beside the pill was drawn until slice 15.4 and removed: the pill's own
 * word and the sentence under it are the whole of what a state means, and the phrase only repeated
 * one of them (`docs/amendments/000-vision-plain-words-second-pass.md` section 5.7).
 */
import type { JSX, ReactNode } from "react";

import type { ConnectionFacts, ConnectionState, ServiceCode } from "../../lib/api/connections";
import { momentOrNever, stateWords } from "./wording";

/** The pill's tone, which is a second signal rather than the only one (`SPD-R34`). */
function tone(state: ConnectionState): string {
  if (state === "ACTIVE") {
    return "border-positive text-positive";
  }
  if (state === "DISCONNECTED") {
    return "border-line-strong text-text-muted";
  }
  return "border-alert text-alert";
}

/**
 * The state's own word in its own tone (`SYN-R29`, `SYN-R31`).
 *
 * It is exported because the table draws the same pill in a row (`SYN-R54`): one state has one word and
 * one tone, and a screen that drew its own pill would be the second place a state is named.
 */
export function StatePill({
  state,
  service,
}: {
  state: ConnectionState;
  service?: ServiceCode;
}): JSX.Element {
  return (
    <span className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${tone(state)}`}>
      {stateWords(state, service)}
    </span>
  );
}

export function ConnectionStateBlock({
  connection,
  timeZone,
  children,
}: {
  connection: ConnectionFacts;
  timeZone: string;
  children?: ReactNode;
}): JSX.Element {
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <p className="m-0 flex flex-wrap items-center gap-3">
        <StatePill state={connection.state} service={connection.service} />
      </p>
      <p className="m-0 text-sm">{connection.state_text}</p>
      <p className="m-0 text-xs text-text-muted">
        {`Last sync ${momentOrNever(connection.last_successful_sync_at, timeZone)}`}
      </p>
      {children}
    </div>
  );
}
