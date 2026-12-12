/**
 * The Connections screen: the state of every bank link, the facts an Owner acts on, and the acts.
 *
 * `docs/mocks/phase-03-simplefin/connections.html` is the reference for what it looks like, and its
 * decisions are what this file holds: the state is a word with a sentence after it rather than a
 * colour (`SYN-R30`, `SYN-R31`), the facts an Owner acts on are always on the card (`SYN-R07`), the
 * credential is drawn in no form at all (`SYN-R11`), and a Member or a Viewer is refused the screen
 * entirely, in the API's own words (`SYN-R01`).
 *
 * `SYN-S35` is the scenario this screen *is*: a connection in each of the five states, each named in
 * words, with the last successful sync time shown and no state distinguishable only by its colour.
 *
 * The acts are the API's — a sync answers with the run it made, a claim with the connection it made,
 * a rename with the connection as it now stands — and every refusal a form meets is printed in the
 * API's own sentence rather than replaced by one this screen wrote.
 */
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { Link } from "react-router";

import {
  type ConnectionFacts,
  type ReportedAccountsFacts,
  abandonConnection,
  claimConnection,
  disconnectConnection,
  readConnections,
  readReportedAccounts,
  renameConnection,
  syncConnection,
  validateConnection,
} from "../../lib/api/connections";
import { readMembers, type MemberFacts } from "../../lib/api/identity";
import { ApiError } from "../../lib/api/client";
import {
  Banner,
  Button,
  Field,
  Note,
  Placeholder,
  Section,
  Totals,
  TotalsItem,
  inputClass,
} from "../../components/ui/primitives";
import { useViewer, zoneOf } from "../identity/useViewer";
import { ConfirmDialog } from "../accounts/ConfirmDialog";
import { ConnectionStateBlock } from "./ConnectionStateBlock";
import { moment, momentOrNever, outcomeWords, syncHourWords } from "./wording";

const LINK_BUTTON = "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

/** The name of the member a connection was made by, or their id shortened (`IDN-R11`). */
function memberName(members: MemberFacts[], memberId: string): string {
  return members.find((one) => one.id === memberId)?.display_name ?? memberId.slice(0, 8);
}

/**
 * One connection's card: its name, its state block, the facts `SYN-R07` asks for, and its acts.
 *
 * A removed connection offers none of the acts that reach a bank, because it holds no credential
 * (`SYN-R12`); what it offers is the way back to the accounts it fed, which keep everything
 * (`SYN-R13`). A `NEEDS_REATTACH` connection offers the one thing that ends its state, a new setup
 * token (`SYN-R33`). Every other state offers the sync, and a state a sync may not run for is
 * refused by the server in its own words (`SYN-R26`) rather than by a control this card hides.
 */
function ConnectionCard({
  connection,
  reported,
  members,
  timeZone,
  busy,
  refusal,
  acts,
}: {
  connection: ConnectionFacts;
  reported: ReportedAccountsFacts | undefined;
  members: MemberFacts[];
  timeZone: string;
  busy: boolean;
  refusal: string | null;
  acts: {
    sync: () => void;
    rename: (name: string) => void;
    disconnect: () => void;
    reattach: () => void;
    /** `SYN-R52`: this asks the question rather than removing anything. */
    remove: () => void;
    validate: () => void;
  };
}): JSX.Element {
  const [renaming, setRenaming] = useState(false);
  const [name, setName] = useState(connection.name);
  const counted = reported?.counts;
  const mapped = (reported?.accounts ?? []).filter((one) => one.state === "MAPPED");
  const staged = connection.last_attempt_at === null;

  return (
    <Section className="flex min-w-0 flex-col gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="m-0 text-lg font-semibold">{connection.name}</h2>
        <span className="text-xs text-text-muted">
          {`Added ${moment(connection.created_at, timeZone)} by ${memberName(
            members,
            connection.created_by_member_id,
          )}`}
          {counted === undefined
            ? ""
            : ` · ${String(counted.mapped)} ${counted.mapped === 1 ? "account" : "accounts"}`}
        </span>
      </div>

      <ConnectionStateBlock connection={connection} timeZone={timeZone} />

      <div className="grid gap-3 md:grid-cols-2">
        <div className="flex flex-col gap-1 text-sm">
          <span className="text-xs font-semibold uppercase tracking-wide text-text-muted">
            Last try
          </span>
          <span>
            {`${momentOrNever(connection.last_attempt_at, timeZone)} — ${outcomeWords(
              connection.last_attempt_outcome,
            )}`}
          </span>
        </div>
        <div className="flex flex-col gap-1 text-sm">
          <span className="text-xs font-semibold uppercase tracking-wide text-text-muted">
            Reported by the bank
          </span>
          <span>
            {counted === undefined
              ? "reading…"
              : `${String(counted.reported)} found · ${String(counted.mapped)} synced · ${String(
                  counted.ignored,
                )} ignored · ${String(counted.not_tracked)} not set up`}
          </span>
        </div>
        <div className="flex flex-col gap-1 text-sm md:col-span-2">
          <span className="text-xs font-semibold uppercase tracking-wide text-text-muted">
            Accounts
          </span>
          <span>
            {mapped.length === 0
              ? "none yet"
              : mapped
                  .map(
                    (one) =>
                      `${one.name}${one.no_longer_reported ? " (no longer at the bank)" : ""}`,
                  )
                  .join(", ")}
          </span>
        </div>
      </div>

      {refusal === null ? null : <Banner title={refusal} tone="alert" />}

      {staged ? (
        <div className="flex flex-col gap-3 rounded-md border border-line-strong bg-surface-high p-4">
          <p className="m-0 text-sm">
            Not checked yet. <strong>Check connection</strong> makes one call to prove it works;{" "}
            <strong>Remove</strong> deletes it.
          </p>
          <span className="flex flex-wrap gap-2">
            <Button onClick={acts.validate} disabled={busy}>
              Check connection
            </Button>
            <Button variant="quiet" onClick={acts.remove} disabled={busy}>
              Remove
            </Button>
          </span>
        </div>
      ) : null}

      {renaming ? (
        <form
          className="flex flex-wrap items-end gap-3"
          onSubmit={(event: FormEvent<HTMLFormElement>) => {
            event.preventDefault();
            setRenaming(false);
            acts.rename(name);
          }}
        >
          <Field
            label="Name"
            htmlFor={`rename-${connection.id}`}
            hint="1 to 64 characters. The credential, the state and every time stay as they are."
          >
            <input
              className={inputClass()}
              id={`rename-${connection.id}`}
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </Field>
          <Button type="submit" disabled={busy}>
            Save the name
          </Button>
        </form>
      ) : null}

      <div className="flex flex-wrap gap-2">
        {connection.state === "DISCONNECTED" ? (
          <>
            <Button onClick={acts.reattach} disabled={busy}>
              Reconnect
            </Button>
            <Link className={LINK_BUTTON} to="/accounts">
              Read the accounts
            </Link>
          </>
        ) : (
          <>
            <Button onClick={acts.sync} disabled={busy}>
              {connection.state === "PAYMENT_DUE" ? "Check again now" : "Sync now"}
            </Button>
            <Link className={LINK_BUTTON} to={`/settings/connections/${connection.id}/map-accounts`}>
              Choose accounts
            </Link>
            <Link className={LINK_BUTTON} to={`/settings/connections/${connection.id}/runs`}>
              Sync history
            </Link>
            <Button variant="quiet" onClick={() => setRenaming(!renaming)} disabled={busy}>
              Rename
            </Button>
            {connection.state === "NEEDS_REATTACH" ? (
              <Button onClick={acts.reattach} disabled={busy}>
                Reconnect
              </Button>
            ) : null}
            <Button variant="quiet" onClick={acts.disconnect} disabled={busy}>
              Disconnect
            </Button>
          </>
        )}
      </div>

      <Note>You can sync once an hour.</Note>
    </Section>
  );
}

export function ConnectionsScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  const connections = useQuery({ queryKey: ["connections"], queryFn: readConnections });
  const members = useQuery({ queryKey: ["members"], queryFn: readMembers });
  const [pasted, setPasted] = useState("");
  const [refusal, setRefusal] = useState<ApiError | null>(null);
  const [disconnecting, setDisconnecting] = useState<string | null>(null);
  const [reattaching, setReattaching] = useState<string | null>(null);
  // `SYN-R52`: the staged connection a card's *Remove* would take away, held while the confirmation is
  // open, and the refusal it met — the dialog's own, because that is where the act was asked.
  const [removing, setRemoving] = useState<string | null>(null);
  const [removalRefusal, setRemovalRefusal] = useState<string | null>(null);

  const held = connections.data?.connections ?? [];
  // `SYN-R14`: one read per connection, because the counts and the mapped names are that
  // connection's own — and the totals above the cards add the same figures up.
  const reported = useQueries({
    queries: held.map((one) => ({
      queryKey: ["reported-accounts", one.id],
      queryFn: () => readReportedAccounts(one.id),
    })),
  });

  const afterWriting = (): void => {
    void client.invalidateQueries();
  };
  const refused = (error: unknown): void => {
    setRefusal(error instanceof ApiError ? error : null);
  };
  const claim = useMutation({
    mutationFn: (submission: { setup_token: string; connection_id?: string }) =>
      claimConnection(submission),
    onSuccess: () => {
      setPasted("");
      setReattaching(null);
      setRefusal(null);
      afterWriting();
    },
    onError: refused,
  });
  const validate = useMutation({
    mutationFn: (connectionId: string) => validateConnection(connectionId),
    onSuccess: afterWriting,
    onError: refused,
  });
  const abandon = useMutation({
    mutationFn: (connectionId: string) => abandonConnection(connectionId),
    onSuccess: () => {
      // The staged credential is gone, so the confirmation has nothing left to ask about.
      setRemoving(null);
      setRemovalRefusal(null);
      afterWriting();
    },
    onError: (error: unknown) => {
      // `SYN-R52`: the refusal is drawn inside the confirmation that asked for the act.
      setRemovalRefusal(error instanceof ApiError ? error.message : null);
    },
  });
  const rename = useMutation({
    mutationFn: (each: { id: string; name: string }) => renameConnection(each.id, each.name),
    onSuccess: afterWriting,
    onError: refused,
  });
  const sync = useMutation({
    mutationFn: (connectionId: string) => syncConnection(connectionId),
    onSuccess: afterWriting,
    onError: refused,
  });
  const disconnect = useMutation({
    mutationFn: (connectionId: string) => disconnectConnection(connectionId),
    onSuccess: () => {
      setDisconnecting(null);
      afterWriting();
    },
    onError: refused,
  });
  const busy =
    claim.isPending ||
    validate.isPending ||
    abandon.isPending ||
    rename.isPending ||
    sync.isPending ||
    disconnect.isPending;

  function submitClaim(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    claim.mutate({
      setup_token: pasted,
      ...(reattaching === null ? {} : { connection_id: reattaching }),
    });
  }

  if (connections.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the connections</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  // `SYN-R01`, `SYN-S01`: a Member and a Viewer are refused the resource by role, and the sentence
  // is the API's — it names the role that may not act (`IDN-R50`).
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
          The banks Spendle reads from. Spendle can read your accounts and never move money.
        </p>
      </div>

      {/* A refusal that named a field is shown under that field, and nowhere else (`IDN-S05`). */}
      {refusal === null || refusal.field !== null ? null : (
        <Banner title={refusal.message} tone="alert" />
      )}

      <Section>
        <Totals>
          {/* The count that is not active says *inactive*: it covers every state that is not active —
              needs attention, payment due, needs re-attach and disconnected — so no single state's
              word can carry it (`docs/amendments/000-vision-plain-words-second-pass.md` section 5.7). */}
          <TotalsItem label="Connections" value={`${active} active · ${held.length - active} inactive`} />
          <TotalsItem label="Accounts synced" value={String(fed)} />
          <TotalsItem
            label="Syncs daily at"
            value={syncHour === undefined ? "—" : syncHourWords(syncHour)}
          />
          <TotalsItem label="Last sync" value={momentOrNever(lastSync ?? null, zone)} />
        </Totals>
      </Section>

      {held.length === 0 ? (
        <Section>
          <Placeholder title="No banks connected">
            <p>You can still add an account by hand or import a file.</p>
          </Placeholder>
        </Section>
      ) : null}

      {held.map((one, index) => (
        <ConnectionCard
          key={one.id}
          connection={one}
          reported={reported[index]?.data}
          members={members.data?.members ?? []}
          timeZone={zone}
          busy={busy}
          refusal={null}
          acts={{
            sync: () => sync.mutate(one.id),
            rename: (name) => rename.mutate({ id: one.id, name }),
            disconnect: () => setDisconnecting(one.id),
            reattach: () => setReattaching(one.id),
            remove: () => {
              setRemovalRefusal(null);
              setRemoving(one.id);
            },
            validate: () => validate.mutate(one.id),
          }}
        />
      ))}



      {disconnecting === null ? null : (
        <Section>
          <h2 className="mt-0 mb-2 text-lg font-semibold">Disconnect</h2>
          <Note>
            Spendle forgets the bank&apos;s sign-in and stops syncing. The accounts and everything in
            them stay exactly as they are.
          </Note>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button onClick={() => disconnect.mutate(disconnecting)} disabled={busy}>
              {`Disconnect ${held.find((one) => one.id === disconnecting)?.name ?? "this connection"}`}
            </Button>
            <Button variant="quiet" onClick={() => setDisconnecting(null)}>
              Keep it
            </Button>
          </div>
        </Section>
      )}

      {/* `SYN-R52`: the staged card's own *Remove* sends nothing, and this dialog's own press is the act.
          The words are the drawing's own
          (`docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-money.html`), with this
          connection's own name and the day it was claimed (`SYN-R08`). */}
      {removing === null ? null : (
        <ConfirmDialog
          title="Remove this connection?"
          body={`Spendle forgets the setup token of ${
            held.find((one) => one.id === removing)?.name ?? "this connection"
          }, claimed ${moment(
            held.find((one) => one.id === removing)?.created_at ?? "",
            zone,
          )} and never checked. No account was attached, so nothing else changes.`}
          confirmLabel="Remove the connection"
          refusal={removalRefusal}
          pending={abandon.isPending}
          onCancel={() => {
            setRemoving(null);
            setRemovalRefusal(null);
          }}
          onConfirm={() => abandon.mutate(removing)}
        />
      )}

      <Section>
        <h2 className="mt-0 mb-2 text-lg font-semibold">Add a connection</h2>
        <Note>
          {`${String(held.length)} of 5 connections used. Get a setup token from SimpleFIN Bridge,
          paste it below, and connect.`}
        </Note>
        <form className="mt-4 flex flex-col gap-3" onSubmit={submitClaim}>
          <Field
            label="Setup token"
            htmlFor="setup-token"
            error={refusal !== null && refusal.field === "setup_token" ? refusal.message : null}
          >
            <textarea
              className={inputClass(refusal !== null && refusal.field === "setup_token")}
              id="setup-token"
              rows={3}
              value={pasted}
              onChange={(event) => setPasted(event.target.value)}
            />
          </Field>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={busy}>
              {reattaching === null ? "Connect" : "Reconnect"}
            </Button>
            {reattaching === null ? null : (
              <Button variant="quiet" onClick={() => setReattaching(null)}>
                Cancel
              </Button>
            )}
          </div>
        </form>
        <Note>Your bank sign-in is stored encrypted and never shown again.</Note>
      </Section>
    </div>
  );
}
