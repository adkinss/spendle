/**
 * The Connections screen: the box that adds a connection, and the table of the household's own.
 *
 * `docs/mocks/phase-21-connections/connections.html` is the approved drawing and its decisions are what
 * this file holds: the box stands above the table with one tile for each service (`SYN-R55`), a tile
 * says how many of that service's own number of connections the household holds (`SYN-R06`), the
 * connections are one table rather than a card each (`SYN-R54`), and a row's three acts are icons that
 * carry their words (`SPD-R37`) — View, Edit, and the third act the connection's way asks for.
 *
 * `docs/mocks/phase-23-paypal/connections.html` is the second approved drawing of the same screen, and
 * what it adds is what slice 23.7 wrote: the box holds PayPal's tile beside SimpleFIN's (`SYN-R55`), a
 * row says how its connection reads as a small word after the service (`SYN-R58`), and the third act
 * follows that word — **Sync now** for a connection by sync, **Import file** for one by file, which
 * opens the file page of `PPL-R20` — with a connection by file's *Last synced* naming the day of its
 * last import and the word *file* (`SYN-R54`).
 *
 * `SYN-S52` and `SYN-S53` are the scenarios this screen *is*: one row for each connection, naming it,
 * its service, the member who added it, its state in words and its last successful sync, with a
 * `DISCONNECTED` row's Sync now drawn and not available; and Sync now asking for one sync of that
 * connection, refused by the server in its own words rather than by a sentence this screen wrote.
 *
 * **What left this screen with the acts that left it.** The claim of `SYN-R02` to `SYN-R08` is on the
 * service's own page (`SYN-R55`, slice 21.4); what a card showed, the accounts it feeds and its runs are
 * on View (`SYN-R56`, slice 21.5); and the rename, Choose accounts, a new setup token and Disconnect are
 * on Edit (`SYN-R57`, slice 21.6). What stands here is the list, the box that starts a connection, and
 * the one act a row begins — a sync, or an import for a connection that reads files (`SYN-R22`,
 * `SYN-R54`).
 */
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { Link } from "react-router";

import { EyeGlyph, ImportGlyph, PencilGlyph, SyncGlyph } from "../../app/icons";
import {
  Banner,
  Button,
  IconButton,
  IconLink,
  Placeholder,
  Section,
  Totals,
  TotalsItem,
} from "../../components/ui/primitives";
import { ApiError } from "../../lib/api/client";
import {
  type ConnectionFacts,
  readConnections,
  readReportedAccounts,
  syncConnection,
} from "../../lib/api/connections";
import { readMembers, type MemberFacts } from "../../lib/api/identity";
import { useViewer, zoneOf } from "../identity/useViewer";
import { StatePill } from "./ConnectionStateBlock";
import { SERVICES, liveCountOf, serviceFileAct, serviceMark, serviceWords, type ServiceFacts } from "./services";
import { dayOrNever, momentOrNever, syncHourWords, wayWords } from "./wording";

/**
 * The name of the member a connection was made by, or their id shortened (`IDN-R11`).
 */
function memberName(members: MemberFacts[], memberId: string): string {
  return members.find((one) => one.id === memberId)?.display_name ?? memberId.slice(0, 8);
}

/**
 * The words a row's third act carries (`SPD-R37`), and why a removed connection's is not available.
 *
 * `SYN-R13`: a connection that has been removed is reconnected from Edit first, so the act is drawn —
 * the column lines up with the rows above — and it is not available, and its words say what to do
 * instead. Both third acts say it in the same words, because the reason is the same one.
 */
function thirdActWords(act: string, disconnected: boolean): string {
  return disconnected ? `${act}. Reconnect it from Edit first.` : act;
}

/**
 * One service's tile in the box (`SYN-R55`): its mark, its name in words beside it, what it reads, and
 * how many of its own number of connections are in use.
 *
 * The count is `services.ts`'s own (`liveCountOf`), which is the number its page decides with too, so
 * a tile that said *4 of 5* while the page offered the form would be one number in two places.
 *
 * The tile opens the service's own page, where the claim is made. A service holding its number of
 * connections is drawn as it always is and still opens that page, because the page is what says all of
 * them are in use — a tile that vanished would leave a member with nothing to read.
 */
function ServiceTile({
  service,
  held,
}: {
  service: ServiceFacts;
  held: ConnectionFacts[];
}): JSX.Element {
  const Mark = service.mark;
  return (
    <Link
      className="grid w-full grid-cols-[2.75rem_minmax(0,1fr)] items-center gap-3 rounded-lg border border-line-strong bg-surface-high p-4 text-text no-underline hover:border-primary-strong sm:w-[21rem]"
      to={service.page}
    >
      <span className="grid h-11 w-11 place-items-center rounded-md border border-line-strong bg-surface text-accent-text">
        <Mark size={22} />
      </span>
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className="font-semibold">{service.name}</span>
        <span className="text-xs text-text-muted">{service.what}</span>
        <span className="text-xs text-text-muted tabular-nums">
          {`${String(liveCountOf(held, service.code))} of ${String(service.limit)} in use`}
        </span>
      </span>
    </Link>
  );
}

/**
 * One connection's row (`SYN-R54`): its name, its service, the member who added it as its Owner, its
 * state in words and its last successful sync, then its three acts.
 *
 * View and Edit are addresses — the connection's own page and the page that changes it — and they are
 * built here rather than read from `routes.tsx` because that module mounts this screen, and a screen
 * that imported it back would be a circle. Sync now is the press `SYN-R22` names: it asks the server,
 * and a state that may not sync is refused by the server in its own words (`SYN-R26`) rather than by a
 * control this row hides.
 *
 * A `DISCONNECTED` connection is the one state whose Sync now is not offered, because it holds no
 * credential and reaches no bank (`SYN-R12`): the act is drawn, so the column lines up with the rows
 * above, and it is not available, and its words say that the connection is reconnected from Edit first
 * (`SYN-R13`).
 */
function ConnectionRow({
  connection,
  members,
  timeZone,
  busy,
  onSync,
}: {
  connection: ConnectionFacts;
  members: MemberFacts[];
  timeZone: string;
  busy: boolean;
  onSync: () => void;
}): JSX.Element {
  const disconnected = connection.state === "DISCONNECTED";
  const Mark = serviceMark(connection.service);
  // `SYN-R54` as restated, `VNM-R01`: a connection by file's third act is the word its own service's
  // file has — *Import file* for PayPal and *Import statement* for Venmo — so a Venmo row offers the
  // act that names the thing its connection reads.
  const fileAct = serviceFileAct(connection.service);
  return (
    <tr>
      <td className="border-b border-line p-2">{connection.name}</td>
      <td className="border-b border-line p-2">
        <span className="inline-flex items-center gap-2 whitespace-nowrap">
          <span className="grid h-6 w-6 place-items-center rounded-sm border border-line-strong text-accent-text">
            <Mark size={14} />
          </span>
          {serviceWords(connection.service)}
          {/* `SYN-R54`, `SYN-R58`: how the connection reads, so a reader is told why this row's third
              act is the one it is. It is text beside the service rather than a colour (`SPD-R34`). */}
          <span className="rounded-sm border border-line-strong px-1.5 text-xs text-text-muted">
            {wayWords(connection.way)}
          </span>
        </span>
      </td>
      <td className="border-b border-line p-2">
        {memberName(members, connection.created_by_member_id)}
      </td>
      <td className="border-b border-line p-2">
        <StatePill state={connection.state} service={connection.service} />
      </td>
      <td className="border-b border-line p-2">
        {/* `SYN-R54`: a connection by file's last successful sync is the last import it took, so the
            cell names the day of that file and says so — the day it names is a day rather than an
            instant, and a reader is told which of the two they are reading. */}
        {connection.way === "FILE"
          ? `${dayOrNever(connection.last_successful_sync_at, timeZone)} (file)`
          : momentOrNever(connection.last_successful_sync_at, timeZone)}
      </td>
      <td className="border-b border-line p-2 pr-0">
        <span className="flex flex-nowrap justify-end gap-2">
          <IconLink label="View" to={`/settings/connections/${connection.id}`}>
            <EyeGlyph />
          </IconLink>
          <IconLink label="Edit" to={`/settings/connections/${connection.id}/edit`}>
            <PencilGlyph />
          </IconLink>
          {/* `SYN-R54` as restated: the third act follows the way the connection reads. A connection by
              file is never synced — not by the schedule and not by hand (`SYN-R21` as restated) — so its
              act is the import its service's file has, which opens the file page of `PPL-R20`. */}
          {connection.way === "FILE" ? (
            disconnected ? (
              <IconButton label={thirdActWords(fileAct, true)} unavailable>
                <ImportGlyph />
              </IconButton>
            ) : (
              <IconLink label={fileAct} to={`/settings/connections/${connection.id}/import`}>
                <ImportGlyph />
              </IconLink>
            )
          ) : (
            <IconButton
              label={thirdActWords("Sync now", disconnected)}
              unavailable={disconnected}
              disabled={busy}
              onClick={onSync}
            >
              <SyncGlyph />
            </IconButton>
          )}
        </span>
      </td>
    </tr>
  );
}

export function ConnectionsScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  const connections = useQuery({ queryKey: ["connections"], queryFn: readConnections });
  const members = useQuery({ queryKey: ["members"], queryFn: readMembers });
  // The refusal a row's sync met, held so it can be printed in the API's own sentence rather than
  // replaced by one this screen wrote.
  const [refusal, setRefusal] = useState<ApiError | null>(null);

  const held = connections.data?.connections ?? [];
  // `SYN-R14`: one read per connection, because the mapped accounts are that connection's own — and the
  // total above the table adds the same figures up.
  const reported = useQueries({
    queries: held.map((one) => ({
      queryKey: ["reported-accounts", one.id],
      queryFn: () => readReportedAccounts(one.id),
    })),
  });

  const sync = useMutation({
    mutationFn: (connectionId: string) => syncConnection(connectionId),
    onSuccess: () => {
      setRefusal(null);
      void client.invalidateQueries();
    },
    onError: (error: unknown) => {
      setRefusal(error instanceof ApiError ? error : null);
    },
  });

  if (connections.isPending) {
    // The box and the table are drawn as shapes while the read is in flight, so nothing moves when the
    // answer arrives (`docs/mocks/phase-21-connections/states.html`).
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <span className="sr-only">Loading the connections</span>
        <div className="skeleton h-10 w-56" aria-hidden="true" />
        <div className="skeleton h-28 w-full max-w-[21rem]" aria-hidden="true" />
        <div className="skeleton h-40" aria-hidden="true" />
      </div>
    );
  }

  // `SYN-R01`, `SYN-S01`: a Member and a Viewer are refused the resource by role, and the sentence is
  // the API's — it names the role that may not act (`IDN-R50`).
  if (connections.error !== null && connections.error !== undefined) {
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">Connections</h1>
        {/* A failed read is one short banner (`docs/amendments/000-vision-plain-words-second-pass.md`
            section 2): the server's own sentence says nothing a member can act on. */}
        <Banner title="Couldn't load connections." tone="alert" />
        <div>
          <Button onClick={() => void connections.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const zone = zoneOf(viewer.data);
  const syncHour = viewer.data?.household.sync_hour;
  const fed = reported.reduce((total, one) => total + (one.data?.counts.mapped ?? 0), 0);
  const syncedAt = held
    .map((one) => one.last_successful_sync_at)
    .filter((one): one is string => one !== null)
    .sort();
  const lastSync = syncedAt.length === 0 ? null : syncedAt[syncedAt.length - 1];
  const active = held.filter((one) => one.state === "ACTIVE").length;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">Connections</h1>
        <p className="mt-1 text-sm text-text-muted">
          Spendle reads your accounts from these services. Spendle can read your accounts and never
          moves money.
        </p>
      </div>

      {/* `SYN-R55`: the box is first, and it holds one tile for each service. */}
      <Section>
        <h2 className="mt-0 mb-1 text-lg font-semibold">Add connection</h2>
        <p className="m-0 text-sm text-text-muted">Choose the service that holds your accounts.</p>
        <div className="mt-4 flex flex-wrap gap-4">
          {SERVICES.map((service) => (
            <ServiceTile key={service.code} service={service} held={held} />
          ))}
        </div>
      </Section>

      {held.length === 0 ? (
        <Section>
          <Placeholder title="No connections yet">
            <p>You can also add an account by hand or import a file.</p>
          </Placeholder>
        </Section>
      ) : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">Your connections</h2>

          {/* The refusal stands above the table, where the act that met it was pressed. */}
          {refusal === null ? null : <Banner title={refusal.message} tone="alert" />}

          <Totals>
            {/* The count that is not active says *inactive*: it covers every state that is not active —
                needs attention, payment due, needs re-attach and disconnected — so no single state's
                word can carry it (`docs/amendments/000-vision-plain-words-second-pass.md` section 5.7). */}
            <TotalsItem
              label="Connections"
              value={`${String(active)} active · ${String(held.length - active)} inactive`}
            />
            <TotalsItem label="Accounts synced" value={String(fed)} />
            <TotalsItem
              label="Syncs daily at"
              value={syncHour === undefined ? "—" : syncHourWords(syncHour)}
            />
            <TotalsItem label="Last sync" value={momentOrNever(lastSync ?? null, zone)} />
          </Totals>

          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[48rem] whitespace-nowrap border-collapse text-sm">
              <thead>
                <tr className="text-left text-text-muted">
                  {[
                    // `SYN-R54`: the name takes the width the other columns leave, so the acts column is
                    // as wide as its own controls and no wider.
                    { heading: "Name", extra: " w-full" },
                    { heading: "Service", extra: "" },
                    { heading: "Owner", extra: "" },
                    { heading: "State", extra: "" },
                    { heading: "Last synced", extra: "" },
                    { heading: "Actions", extra: " pr-0" },
                  ].map((column) => (
                    <th
                      scope="col"
                      className={`border-b border-line p-2${column.extra}`}
                      key={column.heading}
                    >
                      {column.heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {held.map((one) => (
                  <ConnectionRow
                    key={one.id}
                    connection={one}
                    members={members.data?.members ?? []}
                    timeZone={zone}
                    busy={sync.isPending}
                    onSync={() => sync.mutate(one.id)}
                  />
                ))}
              </tbody>
            </table>
          </div>

          <p className="mt-4 mb-0 text-sm text-text-muted">
            You can sync a connection once an hour. Spendle also syncs each connection once a day.
          </p>
        </Section>
      )}
    </div>
  );
}
