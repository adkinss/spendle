/**
 * Settings → Connections → Run history: the last thirty syncs of one connection, newest first.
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
        <span className="sr-only">Loading the runs</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  // `SYN-R48`, `SYN-R01`: a Member or a Viewer is refused the history by role, in the API's words.
  if (runs.error !== null && runs.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Run history</h1>
        <Banner title="The runs could not be read" tone="alert">
          {refusalOf(runs.error)}
        </Banner>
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
        <h1 className="m-0 text-2xl font-semibold">Run history</h1>
        <p className="mt-1 text-sm text-text-muted">
          {`The last 30 syncs of ${connection?.name ?? "this connection"}, newest first. Every run
          leaves a record here, whether it worked or not.`}
        </p>
      </div>

      {sync.error === null || sync.error === undefined ? null : (
        <Banner title={refusalOf(sync.error) ?? "The sync was refused"} tone="alert" />
      )}

      <Section>
        <Totals>
          <TotalsItem
            label="Last run"
            value={newest === null ? "never" : moment(newest.started_at, zone)}
          />
          <TotalsItem label="Outcome" value={newest === null ? "—" : runWords(newest.outcome)} />
          <TotalsItem
            label="Syncs every day at"
            value={syncHour === undefined ? "—" : syncHourWords(syncHour)}
          />
          <TotalsItem
            label="Manual sync allowed from"
            value={momentOrNever(runs.data?.next_manual_sync_allowed_at ?? null, zone)}
          />
        </Totals>
        <Note>
          The window a run asks for covers 7 days before the last successful sync, so a transaction
          that posts late is still caught (`SYN-R23`). The schedule and the hour between manual
          syncs are the server&apos;s rather than this screen&apos;s (`SYN-R21`, `SYN-R46`).
        </Note>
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
          <Placeholder title="No runs yet">
            <p>
              A connection that has been claimed and validated but never synced has this screen
              empty and its first run ahead of it. A first sync asks for the last 90 days
              (`SYN-R23`).
            </p>
          </Placeholder>
        </Section>
      ) : null}

      {held.length === 0 ? null : (
        <Section className="min-w-0">
          <h2 className="mt-0 mb-2 text-lg font-semibold">Runs</h2>
          <Note>
            Each run names the counts that explain it (`SYN-R47`). &quot;Updated&quot; is in the
            record even though a sync never rewrites a stored row: it adds what is new and skips what
            it already has (`SYN-R38`, `SYN-R40`).
          </Note>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[56rem] border-collapse text-sm">
              <thead>
                <tr className="text-left text-text-muted">
                  {[
                    "Started",
                    "Ended",
                    "Outcome",
                    "Added",
                    "Updated",
                    "Duplicates",
                    "Rejected",
                    "Snapshots",
                    "What happened",
                  ].map((heading) => (
                    <th scope="col" className="border-b border-line p-2" key={heading}>
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {held.map((one) => (
                  <tr key={one.id}>
                    <td className="border-b border-line p-2">{moment(one.started_at, zone)}</td>
                    <td className="border-b border-line p-2">{moment(one.ended_at, zone)}</td>
                    <td className="border-b border-line p-2">{runWords(one.outcome)}</td>
                    <td className="border-b border-line p-2">{one.added}</td>
                    <td className="border-b border-line p-2">{one.updated}</td>
                    <td className="border-b border-line p-2">{one.duplicates}</td>
                    <td className="border-b border-line p-2">{one.rejected}</td>
                    <td className="border-b border-line p-2">{one.snapshots}</td>
                    {/* `SYN-R47`, `SYN-R49`: the source's own sentence, and never a description. */}
                    <td className="border-b border-line p-2">
                      {one.error_text ?? (one.added === 0 ? "A quiet day: nothing new." : "—")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Note>
            A run record explains what happened with counts and the source&apos;s own error text. It
            holds no transaction description and no credential (`SYN-R49`, `SYN-R11`), and runs older
            than thirty are not kept (`SYN-R48`).
          </Note>
        </Section>
      )}
    </div>
  );
}
