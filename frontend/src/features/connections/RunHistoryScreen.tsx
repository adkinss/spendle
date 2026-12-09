/**
 * Settings → Connections → Sync history: the last thirty syncs of one connection, newest first.
 *
 * `docs/mocks/phase-03-simplefin/run-history.html` is the reference, and its decisions are what this
 * file holds: a run is a row of counts rather than a narrative — added, updated, duplicates,
 * rejected and balance snapshots, with the source's own error text when it failed, and never a
 * transaction description (`SYN-R47`, `SYN-R49`) — and the manual sync is drawn with its limit
 * showing, because the protocol asks for an hour between requests (`SYN-R22`).
 *
 * The limit is the **server's** answer rather than a time this screen works out (`SYN-R46`): the
 * read carries `next_manual_sync_allowed_at`, computed by `schedule.next_sync_allowed_at`, and this
 * screen prints it. The same is true of the state above the table: `SYN-R26`'s "why a run did not
 * happen" is the connection's own state and its own sentence, which the server writes.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { JSX } from "react";
import { useParams } from "react-router";

import { readConnections, readRuns, syncConnection } from "../../lib/api/connections";
import { ApiError } from "../../lib/api/client";
import {
  Banner,
  Button,
  Note,
  Placeholder,
  Section,
  Totals,
  TotalsItem,
} from "../../components/ui/primitives";
import { useViewer, zoneOf } from "../identity/useViewer";
import { ConnectionStateBlock } from "./ConnectionStateBlock";
import { moment, momentOrNever, runWords, syncHourWords } from "./wording";

function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
}

export function RunHistoryScreen(): JSX.Element {
  const { connectionId = "" } = useParams();
  const client = useQueryClient();
  const viewer = useViewer();
  const runs = useQuery({
    queryKey: ["runs", connectionId],
    queryFn: () => readRuns(connectionId),
  });
  const connections = useQuery({ queryKey: ["connections"], queryFn: readConnections });
  const sync = useMutation({
    mutationFn: () => syncConnection(connectionId),
    onSuccess: () => {
      void client.invalidateQueries();
    },
  });

  if (runs.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the syncs</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  // `SYN-R48`, `SYN-R01`: a Member or a Viewer is refused the history by role, in the API's words.
  if (runs.error !== null && runs.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Sync history</h1>
        {/* A failed read is one short banner (`docs/amendments/000-vision-plain-words-second-pass.md`
            section 2): the server's own sentence says nothing a member can act on. */}
        <Banner title="Couldn't load sync history." tone="alert" />
        <div>
          <Button onClick={() => void runs.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const held = runs.data?.runs ?? [];
  const connection = (connections.data?.connections ?? []).find((one) => one.id === connectionId);
  const zone = zoneOf(viewer.data);
  const syncHour = viewer.data?.household.sync_hour;
  const newest = held.length === 0 ? null : (held[0] ?? null);

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">Sync history</h1>
        <p className="mt-1 text-sm text-text-muted">
          {`The last 30 syncs of ${connection?.name ?? "this connection"}, newest first.`}
        </p>
      </div>

      {sync.error === null || sync.error === undefined ? null : (
        <Banner title={refusalOf(sync.error) ?? "The sync couldn't be started."} tone="alert" />
      )}

      <Section>
        <Totals>
          <TotalsItem
            label="Last sync"
            value={newest === null ? "never" : moment(newest.started_at, zone)}
          />
          <TotalsItem label="Result" value={newest === null ? "—" : runWords(newest.outcome)} />
          <TotalsItem
            label="Syncs daily at"
            value={syncHour === undefined ? "—" : syncHourWords(syncHour)}
          />
          <TotalsItem
            label="Sync by hand from"
            value={momentOrNever(runs.data?.next_manual_sync_allowed_at ?? null, zone)}
          />
        </Totals>
      </Section>

      {connection === undefined ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">{connection.name}</h2>
          {/* `SYN-R26`: why a run did not happen is the connection's state, in the server's sentence. */}
          <ConnectionStateBlock connection={connection} timeZone={zone} />
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button onClick={() => sync.mutate()} disabled={sync.isPending}>
              Sync now
            </Button>
            <span className="text-xs text-text-muted">
              {`Allowed from ${momentOrNever(runs.data?.next_manual_sync_allowed_at ?? null, zone)} — one hour between manual syncs.`}
            </span>
          </div>
        </Section>
      )}

      {held.length === 0 ? (
        <Section>
          <Placeholder title="No syncs yet">
            <p>The first sync brings in the last 90 days.</p>
          </Placeholder>
        </Section>
      ) : null}

      {held.length === 0 ? null : (
        <Section className="min-w-0">
          <h2 className="mt-0 mb-2 text-lg font-semibold">Syncs</h2>
          <Note>Each sync names the counts that explain it.</Note>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[56rem] border-collapse text-sm">
              <thead>
                <tr className="text-left text-text-muted">
                  {["Started", "Result", "New", "Skipped", "Rejected", "Balances", "What happened"].map(
                    (heading) => (
                      <th scope="col" className="border-b border-line p-2" key={heading}>
                        {heading}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {held.map((one) => (
                  <tr key={one.id}>
                    <td className="border-b border-line p-2">{moment(one.started_at, zone)}</td>
                    <td className="border-b border-line p-2">{runWords(one.outcome)}</td>
                    <td className="border-b border-line p-2">{one.added}</td>
                    <td className="border-b border-line p-2">{one.duplicates}</td>
                    <td className="border-b border-line p-2">{one.rejected}</td>
                    <td className="border-b border-line p-2">{one.snapshots}</td>
                    {/* `SYN-R47`, `SYN-R49`: the source's own sentence, and never a description. */}
                    <td className="border-b border-line p-2">
                      {one.error_text ?? (one.added === 0 ? "Nothing new." : "—")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Note>{`${String(held.length)} of the last 30 syncs`}</Note>
          <Note>
            A sync records its times, its result, the counts above and the bank&apos;s own error text.
            It never records a transaction description or a bank sign-in.
          </Note>
        </Section>
      )}
    </div>
  );
}
