/**
 * Settings → Audit trail: every act of the household, newest first (`IDN-R51` to `IDN-R53`).
 *
 * The API answers a kind and its details, and the words a member reads are the screen's (`wording.ts`)
 * — which is what keeps an act's phrasing with the screen that renders it. The trail cannot be
 * changed or removed anywhere, and the screen says so. Only an active Owner may read it, so a Member
 * or a Viewer sees the API's refusal naming the role that may not (`IDN-R53`, `IDN-R50`).
 */
import { useQuery } from "@tanstack/react-query";
import { useState, type JSX } from "react";

import { ApiError } from "../../lib/api/client";
import { readAudit, readMembers } from "../../lib/api/identity";
import { Banner, Field, Note, Panel, inputClass } from "../../components/ui/primitives";
import { ACT_KINDS, actWords } from "./wording";
import { useViewer, zoneOf } from "./useViewer";

export function AuditScreen(): JSX.Element {
  const viewer = useViewer();
  const [kind, setKind] = useState("");
  const [member, setMember] = useState("");
  const trail = useQuery({
    queryKey: ["audit", kind, member],
    queryFn: () =>
      readAudit({
        ...(kind === "" ? {} : { kind }),
        ...(member === "" ? {} : { member }),
      }),
  });
  const members = useQuery({ queryKey: ["members"], queryFn: readMembers });

  const refusal = trail.error instanceof ApiError ? trail.error.message : null;
  const zone = zoneOf(viewer.data);
  const events = trail.data?.events ?? [];

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <h2 className="m-0 text-lg font-semibold">Audit trail</h2>

      {refusal === null ? null : <Banner title={refusal} tone="alert" />}

      <Panel className="min-w-0">
        {/* The two selects stand while the list behind them is read again: narrowing the trail is
            asking a second question of the same screen, not leaving it. */}
        <div className="flex flex-wrap items-end gap-4">
          <Field label="Kind of act" htmlFor="audit-kind">
            <select
              className={inputClass()}
              id="audit-kind"
              value={kind}
              onChange={(event) => setKind(event.target.value)}
            >
              <option value="">Every kind of act</option>
              {ACT_KINDS.map((each) => (
                <option key={each.kind} value={each.kind}>
                  {each.words}
                </option>
              ))}
            </select>
          </Field>

          <Field label="Member" htmlFor="audit-member">
            <select
              className={inputClass()}
              id="audit-member"
              value={member}
              onChange={(event) => setMember(event.target.value)}
            >
              <option value="">Every member</option>
              {(members.data?.members ?? []).map((each) => (
                <option key={each.id} value={each.id}>
                  {each.display_name} ({each.login_name})
                </option>
              ))}
            </select>
          </Field>
        </div>

        <ol className="mt-4 flex list-none flex-col gap-2 p-0">
          {trail.isPending ? (
            <li>
              <span className="sr-only">Loading the audit trail</span>
              <div className="skeleton h-40" aria-hidden="true" />
            </li>
          ) : null}
          {events.map((event) => (
            <li
              className="rounded-md border border-line p-3 text-sm"
              key={event.id}
              data-kind={event.kind}
            >
              {actWords(event, zone)}
            </li>
          ))}
          {events.length === 0 && !trail.isPending && refusal === null ? (
            <li className="text-sm text-text-muted">No act matches that.</li>
          ) : null}
        </ol>
      </Panel>

      <Note>
        The trail is newest first, and it cannot be changed or removed: the application has no route
        that adds, changes or deletes a record, and the API answers a kind and its details rather than
        a sentence, so the words you read are this screen's (`IDN-R52`). Only an active Owner sees
        this screen at all.
      </Note>
    </div>
  );
}
