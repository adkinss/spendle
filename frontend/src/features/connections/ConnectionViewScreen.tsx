/**
 * Settings → Connections → one connection: **View**, which is the connection's own address (`SYN-R56`).
 *
 * `docs/mocks/phase-21-connections/view.html` is the approved drawing, and its decisions are what this
 * file holds: the breadcrumb back to the table, the head with the connection's name, its state in words
 * and its service beside two presses (**Edit** and **Sync now**), the state's own sentence and the facts
 * of `SYN-R07` under it, the accounts the connection feeds as links, and the sync history whole — the
 * totals, the limit and the table of the last 30 runs (`SYN-R47`, `SYN-R48`).
 *
 * **What came here from where, and why.** What a card showed is this page: the state's sentence
 * (`SYN-R30`, the server's), when the connection was added and by whom, its last sync, its last attempt
 * and what that came to, what the source reported and the accounts it feeds (`SYN-R14`, `SYN-R45`). The
 * sync history is `RunHistoryScreen` of phase 3, moved whole: the second level of *Choose accounts* and
 * *Sync history* is gone (the amendment's decision 6), so each of those has one home — the choice of
 * accounts on Edit (`SYN-R57`, slice 21.6) and the history here.
 *
 * **Nothing on this page is an act that removes** (`SYN-R56`). Disconnect and Remove are Edit's, and
 * they are drawn there apart from the rest (`SYN-R57`).
 *
 * A `DISCONNECTED` connection is offered the accounts it fed — *Read the accounts*, to `/accounts`
 * (`NAV-R17`) — in place of Sync now, because it holds no credential and reaches no bank (`SYN-R12`,
 * `SYN-R13`). Sync now is the act `SYN-R22` names, and a state that may not sync is refused by the
 * server in its own words (`SYN-R26`) rather than by a press this page hides.
 *
 * **The service and the way decide the acts, and the source's word decides the sentences** (slice
 * 23.8). `SYN-R56` offers **Import file** for any PayPal connection, whichever way it reads, because
 * a file is how its account gets history older than the API reaches (`PPL-R20`) — and Sync now only
 * for a connection by sync, because a connection by file reaches no PayPal at all. The three words
 * that talk about the source — *Reported by …*, *Couldn't load what … reported*, the note under the
 * history — say PayPal for a PayPal connection and *the bank* for SimpleFIN (`PPL-R19`'s own
 * distinction, one layer up).
 *
 * The addresses here are built rather than read from `routes.tsx`, because that module mounts this page
 * and a page that imported it back would be a circle — `ConnectionsScreen`'s rule, applied here.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { JSX, ReactNode } from "react";
import { Link, useParams } from "react-router";

import {
  Banner,
  Button,
  Note,
  Placeholder,
  Section,
  Totals,
  TotalsItem,
} from "../../components/ui/primitives";
import { ApiError } from "../../lib/api/client";
import { readAccount } from "../../lib/api/accounts";
import {
  type ReportedAccountFacts,
  type ReportedAccountsFacts,
  readConnections,
  readReportedAccounts,
  readRuns,
  syncConnection,
} from "../../lib/api/connections";
import { type MemberFacts, readMembers } from "../../lib/api/identity";
import { money, monthWords, postedWords } from "../accounts/wording";
import { useViewer, zoneOf } from "../identity/useViewer";
import { StatePill } from "./ConnectionStateBlock";
import {
  serviceFileAct,
  serviceMark,
  serviceSubject,
  serviceTakesFiles,
  serviceWords,
} from "./services";
import {
  THE_ACCOUNT_IS_NOT_CHOSEN,
  moment,
  momentOrNever,
  outcomeWords,
  runWords,
  syncHourWords,
  wayWords,
  whatARunLeftAlone,
} from "./wording";

/** The list this page's breadcrumb leads back to (`SYN-R56`). */
const CONNECTIONS_PATH = "/settings/connections";

/** `NAV-R17`: the accounts list, which is where a disconnected connection's accounts are read. */
const ACCOUNTS_PATH = "/accounts";

/** A link drawn as a press keeps the press's look (`docs/mocks/phase-21-connections/change.css`). */
const LINK_BUTTON =
  "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text no-underline";

/** The refusal a page shows, in the API's own words (`SPD-R27`, `IDN-R50`). */
function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
}

/** The name of the member a connection was made by, or their id shortened (`IDN-R11`). */
function memberName(members: MemberFacts[], memberId: string): string {
  return members.find((one) => one.id === memberId)?.display_name ?? memberId.slice(0, 8);
}

/** What the bank calls a reported account, with `SYN-R45`'s mark when it has stopped reporting it. */
function bankNameOf(one: ReportedAccountFacts): string {
  return `${one.name}${one.no_longer_reported ? " (no longer at the bank)" : ""}`;
}

/** One fact of the connection: its label and its value, which is the drawing's own `.kv__item`. */
function Fact({ label, children }: { label: string; children: ReactNode }): JSX.Element {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <span className="text-xs text-text-muted">{label}</span>
      <span className="text-sm break-words">{children}</span>
    </div>
  );
}

/**
 * The accounts the connection feeds (`SYN-R14`), each a link to that account (`NAV-R17`).
 *
 * Only the accounts it syncs are here: a mapped one feeds an account of the household's (`SYN-R15`),
 * and an ignored or unmapped one feeds nothing (`SYN-R16`). The names are the bank's own, which is
 * what the reported-accounts read answers with, and `SYN-R45`'s mark stands beside one the bank has
 * stopped reporting — it keeps its history and its last balance, so it is named rather than dropped.
 *
 * A read that has not answered says **reading…**, and a read that failed is named where the accounts
 * would be read rather than swallowed (`SPD-R25`): the rest of the page was read, and this one line is
 * the whole of what could not be.
 */
function AccountsItFeeds({
  reported,
  failed,
  subject,
}: {
  reported: ReportedAccountsFacts | undefined;
  failed: boolean;
  subject: string;
}): JSX.Element {
  if (failed) {
    return <span>{`Couldn't load what ${subject} reported.`}</span>;
  }
  if (reported === undefined) {
    return <span>reading…</span>;
  }
  const feeds = reported.accounts.filter((one) => one.state === "MAPPED");
  if (feeds.length === 0) {
    return <span>none yet</span>;
  }
  return (
    <span>
      {feeds.map((one, index) => (
        <span key={one.id}>
          {index === 0 ? null : ", "}
          {/* A mapped account always has one (`SYN-R15`); a row without it is named rather than
              given a link to nowhere. */}
          {one.spendle_account_id === null ? (
            bankNameOf(one)
          ) : (
            <Link className="text-accent-text" to={`/accounts/${one.spendle_account_id}`}>
              {bankNameOf(one)}
            </Link>
          )}
        </span>
      ))}
    </span>
  );
}

export function ConnectionViewScreen(): JSX.Element {
  const { connectionId = "" } = useParams();
  const client = useQueryClient();
  const viewer = useViewer();
  const connections = useQuery({ queryKey: ["connections"], queryFn: readConnections });
  // `SYN-R48`: the runs are this connection's own, and the read carries the server's own answer to when
  // the next manual sync is allowed (`SYN-R22`, `SYN-R46`) — which is printed, never worked out here.
  const runs = useQuery({ queryKey: ["runs", connectionId], queryFn: () => readRuns(connectionId) });
  // `SYN-R14`: what the bank reported, which is what the *Reported by the bank* line and the accounts
  // the connection feeds are read from.
  const reported = useQuery({
    queryKey: ["reported-accounts", connectionId],
    queryFn: () => readReportedAccounts(connectionId),
  });
  const members = useQuery({ queryKey: ["members"], queryFn: readMembers });
  // `VNM-R02`, `VNM-R10`: the account this connection feeds — the one reported balance in the
  // household's currency, mapped — and the last balance that account holds, which is the statement's
  // own month end. Both are read for any connection, and drawn only where a connection by file's facts
  // name them.
  const currency = viewer.data?.household.currency ?? "USD";
  const feeds = (reported.data?.accounts ?? []).find(
    (one) => one.state === "MAPPED" && one.currency === currency,
  );
  const fedAccountId = feeds?.spendle_account_id ?? null;
  const account = useQuery({
    queryKey: ["account", fedAccountId ?? ""],
    queryFn: () => readAccount(fedAccountId ?? ""),
    enabled: fedAccountId !== null,
  });
  const balance = account.data?.account.balance ?? null;
  const sync = useMutation({
    mutationFn: () => syncConnection(connectionId),
    onSuccess: () => {
      void client.invalidateQueries();
    },
  });

  if (connections.isPending) {
    // The head, the facts and the history are drawn as shapes while the reads are in flight, so nothing
    // moves when they answer (`docs/mocks/phase-21-connections/states.html`).
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <span className="sr-only">Loading the connection</span>
        <div className="skeleton h-6 w-64" aria-hidden="true" />
        <div className="skeleton h-40" aria-hidden="true" />
        <div className="skeleton h-40" aria-hidden="true" />
      </div>
    );
  }

  // `SYN-R01`, `SYN-R56`: a Member and a Viewer are refused the connections by role, and the sentence
  // is the API's. A page that could not read the connection has no facts and no runs to draw.
  if (connections.error !== null && connections.error !== undefined) {
    return (
      <div className="flex min-w-0 flex-col gap-6">
        {/* A failed read is one short banner (`docs/amendments/000-vision-plain-words-second-pass.md`
            section 2): the server's own sentence says nothing a member can act on. */}
        <Banner title="Couldn't load connections." tone="alert" />
        <div>
          <Button onClick={() => void connections.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const connection = (connections.data?.connections ?? []).find((one) => one.id === connectionId);
  if (connection === undefined) {
    // `docs/mocks/phase-21-connections/states.html`: a page of one connection that is not there says
    // so, and offers the way back to the table rather than a heading with nothing under it.
    return (
      <Placeholder title="No such connection">
        <p>
          This household has no connection at that address. Spendle deletes a connection when you
          remove it.
        </p>
        <p>
          <Link className={LINK_BUTTON} to={CONNECTIONS_PATH}>
            Connections
          </Link>
        </p>
      </Placeholder>
    );
  }

  const zone = zoneOf(viewer.data);
  const syncHour = viewer.data?.household.sync_hour;
  const disconnected = connection.state === "DISCONNECTED";
  // `SYN-R53`, `SYN-R58`, `SYN-R56`, `PPL-R20`: the service says which acts this page offers — a PayPal
  // connection takes a file whichever way it reads, and only a connection by sync reaches PayPal at all
  // — and the source's own word is what its sentences say.
  const subject = serviceSubject(connection.service);
  const takesFiles = serviceTakesFiles(connection.service);
  const syncs = connection.way === "SYNC";
  // `VNM-R01`, `SYN-R54`: a connection by file is read by its own service's file and by nothing else, so
  // its act is that file's word — *Import file* for PayPal and *Import statement* for Venmo.
  const fileAct = serviceFileAct(connection.service);
  // `VNM-R14`: `ACTIVE` with no account chosen yet is the one sentence the page writes, because only
  // the page's reads can say whether an account is chosen (`feeds`). Every other state is the server's.
  const accountIsNotChosen =
    connection.service === "VENMO" && connection.state === "ACTIVE" && reported.data !== undefined
      ? feeds === undefined
      : false;
  const stateSentence = accountIsNotChosen ? THE_ACCOUNT_IS_NOT_CHOSEN : connection.state_text;
  const held = runs.data?.runs ?? [];
  const newest = held.length === 0 ? null : (held[0] ?? null);
  const reportedFailed = reported.error !== null && reported.error !== undefined;
  const counted = reported.data?.counts;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <p className="m-0 mb-2 text-xs text-text-muted">
          <Link className="text-text-muted" to={CONNECTIONS_PATH}>
            Connections
          </Link>
          {` › ${connection.name}`}
        </p>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <span className="flex flex-wrap items-center gap-3">
            <h1 className="m-0 text-2xl font-semibold">{connection.name}</h1>
            {/* `SYN-R29`, `SYN-R31`: the state in its own words, never by colour alone. */}
            <StatePill state={connection.state} service={connection.service} />
            {/* `SYN-R53`, `SYN-R58`: the service it was made with, in words beside its mark, and the
                way it reads — which is why one row offers Sync now and another Import file. */}
            <span className="inline-flex items-center gap-2 whitespace-nowrap">
              <span className="grid h-6 w-6 place-items-center rounded-sm border border-line-strong text-accent-text">
                {serviceMark(connection.service)({ size: 14 })}
              </span>
              {serviceWords(connection.service)}
              <span className="text-xs text-text-muted">{wayWords(connection.way)}</span>
            </span>
          </span>
          <span className="flex flex-wrap items-center gap-2">
            <Link className={LINK_BUTTON} to={`${CONNECTIONS_PATH}/${connection.id}/edit`}>
              Edit
            </Link>
            {/* `SYN-R56`, `PPL-R20`: a PayPal connection takes an activity file whichever way it
                reads, so this act is offered here as well as on the table — the file is how the
                account gets history older than the API reaches. */}
            {takesFiles ? (
              <Link className={LINK_BUTTON} to={`${CONNECTIONS_PATH}/${connection.id}/import`}>
                {fileAct}
              </Link>
            ) : null}
            {/* `SYN-R56`: a disconnected connection holds no credential and reaches no bank, so it is
                offered the accounts it fed instead of the act that would ask the bank for more; and
                Sync now is for a connection that reads by sync. */}
            {disconnected ? (
              <Link className={LINK_BUTTON} to={ACCOUNTS_PATH}>
                Read the accounts
              </Link>
            ) : syncs ? (
              <Button onClick={() => sync.mutate()} disabled={sync.isPending}>
                Sync now
              </Button>
            ) : null}
          </span>
        </div>
      </div>

      {/* `SYN-R26`, `SYN-R22`: the refusal stands where the act was pressed, in the server's sentence. */}
      {sync.error === null || sync.error === undefined ? null : (
        <Banner title={refusalOf(sync.error) ?? "The sync couldn't be started."} tone="alert" />
      )}

      <Section>
        {/* `SYN-R30`, `VNM-R14`: the state's own sentence, printed where it arrived rather than written
            here — except for the one sentence `VNM-R14` gives the page, a connection whose account is
            not chosen yet. */}
        <p className="m-0 text-sm">{stateSentence}</p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {/* `SYN-R07`: who made the connection and when. */}
          <Fact label="Added">
            {`${moment(connection.created_at, zone)} by ${memberName(
              members.data?.members ?? [],
              connection.created_by_member_id,
            )}`}
          </Fact>
          {connection.way === "FILE" ? (
            <>
              {/* `VNM-R13`, `SYN-R54`: a connection by file's last successful sync is the last import it
                  took, and the page names it in full — the day and the time the file was read. */}
              <Fact label="Last import">
                {momentOrNever(connection.last_successful_sync_at, zone)}
              </Fact>
              {/* `VNM-R10`: the month the newest statement covered and the balance it closed with, which
                  is the account's snapshot — its own day is the month's last day, so the month is that
                  day's month and the figure is what the statement said. */}
              <Fact label="Newest month">
                {balance === null || balance.as_of === null
                  ? "—"
                  : monthWords(balance.as_of.slice(0, 7))}
              </Fact>
              <Fact
                label={
                  balance === null || balance.as_of === null
                    ? "Balance"
                    : `Balance on ${postedWords(balance.as_of)}`
                }
              >
                {/* `VNM-R10`: a balance is a figure rather than a movement, so it carries no sign —
                    the drawing writes `$86.15`, and the account table's `+$86.15` is an amount. */}
                {balance === null ? "—" : money(balance.minor_units, balance.currency, false)}
              </Fact>
            </>
          ) : (
            <>
              {/* `SYN-R07`: its last successful sync, and its last attempt with what that attempt came
                  to. A connection by file has no last try to draw apart from its last import: nothing but
                  an import records an attempt, so the two would name one instant twice. */}
              <Fact label="Last sync">{momentOrNever(connection.last_successful_sync_at, zone)}</Fact>
              <Fact label="Last try">
                {`${momentOrNever(connection.last_attempt_at, zone)} — ${outcomeWords(
                  connection.last_attempt_outcome,
                )}`}
              </Fact>
            </>
          )}
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <Fact label={`Reported by ${subject}`}>
            {counted === undefined
              ? reportedFailed
                ? "—"
                : "reading…"
              : `${String(counted.reported)} found · ${String(counted.mapped)} synced · ${String(
                  counted.ignored,
                )} ignored · ${String(counted.not_tracked)} not set up`}
          </Fact>
          <Fact label="Accounts">
            <AccountsItFeeds reported={reported.data} failed={reportedFailed} subject={subject} />
          </Fact>
        </div>
      </Section>

      {/* `SYN-R56`, `SYN-R48`, `VNM-R13`: the history is this page's lower panel, whole — the totals,
          the limit and the table of the last 30 runs, newest first. A connection by file's history is
          the history of its imports: nothing is scheduled and nothing is synced by hand, so the three
          totals of a sync are not facts about it and its panel says what it holds instead. */}
      <Section className="min-w-0">
        <h2 className="mt-0 mb-4 text-lg font-semibold">
          {connection.way === "FILE" ? "Import history" : "Sync history"}
        </h2>
        {runs.error !== null && runs.error !== undefined ? (
          <div className="flex flex-col gap-4">
            <Banner title="Couldn't load sync history." tone="alert" />
            <div>
              <Button onClick={() => void runs.refetch()}>Try again</Button>
            </div>
          </div>
        ) : runs.isPending ? (
          <div className="skeleton h-40" aria-hidden="true" />
        ) : (
          <>
            {/* `SYN-R46`: the hour, the daily schedule and the manual limit are the server's, and this
                is the answer it gave — printed, never worked out here. A connection by file has none of
                the three, so its panel stands on the sentence the approved drawing gives it. */}
            {connection.way === "FILE" ? (
              <Note>This table shows the last 30 imports. The newest import is first.</Note>
            ) : (
              <>
                <Totals>
                  <TotalsItem
                    label="Result"
                    value={newest === null ? "—" : runWords(newest.outcome)}
                  />
                  <TotalsItem
                    label="Syncs daily at"
                    value={syncHour === undefined ? "—" : syncHourWords(syncHour)}
                  />
                  <TotalsItem
                    label="Sync by hand from"
                    value={momentOrNever(runs.data?.next_manual_sync_allowed_at ?? null, zone)}
                  />
                </Totals>
                <Note>
                  {takesFiles
                    ? "The last 30 syncs and imports, newest first. Each one names the counts that explain it."
                    : "The last 30 syncs, newest first. Each sync names the counts that explain it."}
                </Note>
              </>
            )}
            {held.length === 0 ? (
              <div className="mt-4">
                <Placeholder
                  title={connection.way === "FILE" ? "No imports yet" : "No syncs yet"}
                >
                  <p>
                    {connection.way === "FILE"
                      ? "The first import adds the transactions of its statement."
                      : "The first sync brings in the last 90 days."}
                  </p>
                </Placeholder>
              </div>
            ) : (
              <div className="mt-4 flex min-w-0 flex-col gap-2">
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[56rem] border-collapse text-sm">
                    <thead>
                      <tr className="text-left text-text-muted">
                        {[
                          "Started",
                          "Result",
                          "New",
                          "Skipped",
                          // `SYN-R62`: the rows a feed's switch-over date kept out.
                          "Before the switch",
                          "Rejected",
                          "Balances",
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
                          <td className="border-b border-line p-2">
                            {moment(one.started_at, zone)}
                          </td>
                          <td className="border-b border-line p-2">{runWords(one.outcome)}</td>
                          <td className="border-b border-line p-2">{one.added}</td>
                          <td className="border-b border-line p-2">{one.duplicates}</td>
                          <td className="border-b border-line p-2">{one.before_the_switch}</td>
                          <td className="border-b border-line p-2">{one.rejected}</td>
                          <td className="border-b border-line p-2">{one.snapshots}</td>
                          {/* `SYN-R47`, `SYN-R49`: the source's own sentence, and never a description. */}
                          <td className="border-b border-line p-2">
                            {one.error_text ??
                              whatARunLeftAlone(one) ??
                              (one.added === 0 ? "Nothing new." : "—")}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Note>
                  {connection.way === "FILE"
                    ? `${String(held.length)} of the last 30 imports`
                    : `${String(held.length)} of the last 30 syncs`}
                </Note>
                <Note>
                  {connection.way === "FILE"
                    ? `An import records its times, its result and the counts above, and it names the file. It never records a transaction description or ${subject}'s sign-in.`
                    : `A sync records its times, its result, the counts above and ${subject}'s own error
                  text. It never records a transaction description or ${subject}'s sign-in.`}
                </Note>
              </div>
            )}

          </>
        )}
      </Section>
    </div>
  );
}

