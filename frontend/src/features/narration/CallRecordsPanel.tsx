/**
 * `LLM-R24`, `LLM-R25`: the record each call leaves, as the panel under the settings.
 *
 * `calls.html` is this panel at full size, and the folder's own answer to question 3 is that the records
 * are **a panel rather than a screen**: `LLM-R20` asks only that a discard be visible to the Owner, and a
 * page of its own would be a second place to look. The panel therefore carries the whole row — the six
 * facts `LLM-S19` reads — rather than the three columns `settings.html` summarises them into, because
 * there is no second screen for a link to point at.
 *
 * **A row holds a fingerprint and never a body.** That is `LLM-R24`'s own shape: the table has a column
 * for the digest of the payload and none for the payload or the narration, and the two lists under it
 * say what a row holds and what it never holds. And the panel computes nothing: the rows are the API's,
 * in the API's order, and the count in its head is the count it was given.
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";

import { ApiError } from "../../lib/api/client";
import {
  readTheCallRecords,
  type NarrationCallFacts,
  type NarrationCallsFacts,
} from "../../lib/api/narration";
import { Banner, Note } from "../../components/ui/primitives";
import { ROLE_WORDS } from "../identity/wording";
import {
  A_REUSE_LEAVES_NO_ROW,
  A_ROW_HOLDS,
  A_ROW_NEVER_HOLDS,
  CALL_COLUMNS,
  moment,
  outcomeGlyph,
  outcomeSkin,
  outcomeWords,
  tokenSplitWords,
  tokenWords,
} from "./wording";

/** `LLM-R24`: how much of a fingerprint the table draws. The whole of it is the cell's own title. */
const FINGERPRINT_SHOWN = 16;

/** `LLM-R25`: one outcome, told apart by its word, its glyph and its border shape (`SPD-R34`). */
function Outcome({ call }: { call: NarrationCallFacts }): JSX.Element {
  return (
    <span className="flex flex-col gap-1">
      <span
        className={`inline-flex w-fit items-center gap-1 rounded-full border px-2 py-0.5 text-xs ${outcomeSkin(
          call.outcome,
        )}`}
      >
        <span aria-hidden="true">{outcomeGlyph(call.outcome)}</span>
        {outcomeWords(call.outcome)}
      </span>
      {call.reason === null ? null : <span className="text-xs text-text-muted">{call.reason}</span>}
    </span>
  );
}

/** One row of the record, as the six columns `LLM-R24` names. */
function CallRow({ call, zone }: { call: NarrationCallFacts; zone: string }): JSX.Element {
  return (
    <tr>
      <td className="border-b border-line p-2 align-top">{moment(call.at, zone)}</td>
      <td className="border-b border-line p-2 align-top">
        <span className="font-semibold">{call.member?.name ?? "A member who has since left"}</span>
        {call.member === null ? null : (
          <span className="block text-xs text-text-muted">{ROLE_WORDS[call.member.role]}</span>
        )}
      </td>
      <td className="border-b border-line p-2 align-top">{call.model}</td>
      <td className="border-b border-line p-2 align-top">
        <span className="money">{tokenWords(call)}</span>
        <span className="block text-xs text-text-muted">{tokenSplitWords(call)}</span>
      </td>
      <td className="border-b border-line p-2 align-top">
        <Outcome call={call} />
      </td>
      <td className="border-b border-line p-2 align-top">
        <span className="money text-xs" title={call.payload_fingerprint}>
          {call.payload_fingerprint.slice(0, FINGERPRINT_SHOWN)}
        </span>
      </td>
    </tr>
  );
}

/** `LLM-R24`: one of the two lists under the table. */
function TheList({ title, said }: { title: string; said: readonly string[] }): JSX.Element {
  return (
    <div className="rounded-md border border-line p-3">
      <h4 className="mt-0 mb-2 text-sm font-semibold">{title}</h4>
      <ul className="m-0 flex list-none flex-col gap-1 p-0 text-sm">
        {said.map((one) => (
          <li key={one}>{one}</li>
        ))}
      </ul>
    </div>
  );
}

export function CallRecordsPanel({ zone }: { zone: string }): JSX.Element {
  const records = useQuery({ queryKey: ["narration", "calls"], queryFn: readTheCallRecords });
  const answer: NarrationCallsFacts | undefined = records.data;
  const rows = answer?.calls ?? [];
  const failed = records.error instanceof ApiError;

  return (
    <section aria-labelledby="calls-title" className="rounded-lg border border-line bg-surface p-4">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="m-0 text-base font-semibold" id="calls-title">
          Recent calls
        </h2>
        <span className="text-xs text-text-muted">
          {records.isPending ? "Last 30 days" : `Last 30 days · ${String(rows.length)} rows`}
        </span>
      </div>

      {records.isPending ? (
        <div>
          <span className="sr-only">Loading the call records</span>
          <div className="skeleton h-40" aria-hidden="true" />
        </div>
      ) : null}

      {failed ? (
        <Banner title="The call records could not be read" tone="alert">
          {records.error instanceof ApiError ? records.error.message : ""}
        </Banner>
      ) : null}

      {records.isPending || failed ? null : (
        <>
          {rows.length === 0 ? (
            <Note>
              No call has reached the provider in the last 30 days. A summary that was reused from a
              stored answer leaves no row here either, because no call was made.
            </Note>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-sm">
                <thead>
                  <tr className="text-left text-text-muted">
                    {CALL_COLUMNS.map((column) => (
                      <th className="border-b border-line p-2" key={column} scope="col">
                        {column}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((call) => (
                    <CallRow
                      call={call}
                      key={`${call.at}-${call.member?.id ?? "gone"}-${call.outcome}`}
                      zone={zone}
                    />
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <p className="mt-3 mb-0 text-xs text-text-muted">{A_REUSE_LEAVES_NO_ROW}</p>

          <div className="mt-4 grid gap-3 md:grid-cols-2">
            <TheList said={A_ROW_HOLDS} title="What a row holds" />
            <TheList said={A_ROW_NEVER_HOLDS} title="What a row never holds" />
          </div>
        </>
      )}
    </section>
  );
}
