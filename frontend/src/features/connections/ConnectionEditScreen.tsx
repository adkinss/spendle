/**
 * Settings → Connections → one connection: **Edit**, the page that holds every act that changes a
 * connection (`SYN-R57`).
 *
 * `docs/mocks/phase-21-connections/edit.html` is the approved drawing, and its decisions are what this
 * file holds: the breadcrumb back to the table and to what the page shows, the head with the
 * connection's name, its state in words and its service beside a **View** press, then the acts in the
 * drawing's own order — the rename, the choice of accounts, a new setup token — and, apart from the
 * rest, the acts that remove.
 *
 * `SYN-S56` is the scenario this page *is*: the rename (`SYN-R07`), the choice of accounts (`SYN-R15`
 * to `SYN-R20`), a new setup token (`SYN-R33`) and Disconnect (`SYN-R12`) are here for every
 * connection; a connection never checked is also offered the check (`SYN-R08`) and Remove (`SYN-R52`);
 * and neither act that removes sends anything until its own confirmation's press (`SPD-R38`).
 *
 * **What stands here, and where it came from.** The rename is the card page's own act; the choice of
 * accounts is the phase 3 screen, moved whole into a panel of this page (`ReportedAccountsPanel`,
 * `ReportedAccountsPanel.tsx`); the setup token is the card's claim form, read as **Reconnect** for a
 * `DISCONNECTED` connection, because that is where a connection that holds no credential is connected
 * again (`SYN-R13`); and the two acts that remove are the card's own, each opening the confirmation it
 * opens today — Disconnect's panel, and `SYN-R52`'s dialog, which names the connection and the day it
 * was claimed — and neither sends anything itself.
 *
 * The addresses here are built rather than read from `routes.tsx`, because that module mounts this page
 * and a page that imported it back would be a circle — `ConnectionsScreen`'s rule, applied here.
 *
 * **The credential panel is the way's** (slice 23.8). `SYN-R57` restated puts **New client ID and
 * secret** in place of the setup token for a PayPal connection by sync (`PPL-R07`), and neither for a
 * connection by file, which holds no credential and makes no call to PayPal at all. The words beside
 * Disconnect and Remove follow the same fact: each connection forgets its own credential, and a
 * connection by file forgets nothing (`forgottenBy`).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { Link, useParams } from "react-router";

import {
  Banner,
  Button,
  Field,
  Note,
  Placeholder,
  Section,
  controlBand,
  inputClass,
} from "../../components/ui/primitives";
import { ApiError } from "../../lib/api/client";
import {
  type ConnectionFacts,
  type ItemRemoval,
  abandonConnection,
  claimConnection,
  disconnectConnection,
  readConnections,
  renameConnection,
  replacePayPalCredential,
  validateConnection,
} from "../../lib/api/connections";
import { askForUpdateLinkToken, reconnectWithPlaid } from "../../lib/api/plaid";
import { openLink } from "../../lib/plaid/link";
import { ConfirmDialog } from "../accounts/ConfirmDialog";
import { useViewer, zoneOf } from "../identity/useViewer";
import { StatePill } from "./ConnectionStateBlock";
import { ReportedAccountsPanel } from "./ReportedAccountsPanel";
import { serviceMark, serviceWords } from "./services";
import { moment, wayWords } from "./wording";

/** The list this page's breadcrumb leads back to (`SYN-R57`). */
const CONNECTIONS_PATH = "/settings/connections";

/** A link drawn as a press keeps the press's look (`docs/mocks/phase-21-connections/change.css`). */
const LINK_BUTTON =
  "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text no-underline";

/**
 * What this connection's own words say the credential is, and what Disconnect and Remove forget.
 *
 * Three drawings give the three answers and none of them can be read from another:
 * `docs/mocks/phase-21-connections/edit.html` for a SimpleFIN connection, whose credential is the
 * bank's sign-in; `docs/mocks/phase-23-paypal/edit-paypal.html` for a PayPal connection by sync,
 * whose credential is the client ID and the secret; and
 * `docs/mocks/phase-23-paypal/states.html` for a connection by file, which holds no credential and
 * makes no call to PayPal at all (`PPL-R07`). The panel's own words are here rather than on the
 * service's entry because the way is what decides them (`SYN-R58`).
 */
function forgottenBy(connection: ConnectionFacts): {
  disconnects: string;
  confirming: string;
  removes: string;
  /** The phrase Remove's confirmation names, or nothing when the connection holds no credential. */
  forgets: string | null;
} {
  if (connection.way === "FILE") {
    return {
      // `VNM-R01`, `SYN-R54`: a connection by file is read by imports, and stopping it stops them —
      // the approved Venmo Edit drawing's own word, which the user's decision of 2026-12-14 holds to for
      // both services.
      disconnects: "Spendle stops the imports for this connection. The account and all its transactions stay.",
      confirming:
        "Spendle stops the imports for this connection. The account and everything in it stays exactly as it is.",
      removes: "Spendle deletes the connection. No account is attached to it yet.",
      forgets: null,
    };
  }
  if (connection.service === "PLAID") {
    return {
      // `PLD-R20`: Disconnect tells Plaid first, then deletes the access (the approved drawing's words).
      disconnects:
        "Spendle tells Plaid to remove this connection. Spendle deletes its access to your bank. The accounts and all their transactions stay.",
      confirming:
        "Spendle tells Plaid to remove this connection, and deletes its access to your bank. The accounts and all their transactions stay. You can connect the bank again later.",
      removes:
        "Spendle tells Plaid to remove this connection and deletes its access to your bank. No account is attached to it yet.",
      forgets: "its access to your bank",
    };
  }
  if (connection.service === "PAYPAL") {
    return {
      disconnects:
        "Spendle forgets the client ID and the secret and stops the sync. The account and all its transactions stay.",
      confirming:
        "Spendle forgets the client ID and the secret and stops syncing. The account and everything in it stays exactly as it is.",
      removes:
        "Spendle forgets the client ID and the secret and deletes the connection. No account is attached to it yet.",
      forgets: "the client ID and the secret",
    };
  }
  return {
    disconnects:
      "Spendle forgets the bank sign-in and stops the sync. The accounts and all their transactions stay.",
    confirming:
      "Spendle forgets the bank's sign-in and stops syncing. The accounts and everything in them stay exactly as they are.",
    removes: "Spendle forgets the setup token and deletes the connection. No account is attached to it yet.",
    forgets: "the setup token",
  };
}

export function ConnectionEditScreen(): JSX.Element {
  const { connectionId = "" } = useParams();
  const client = useQueryClient();
  const viewer = useViewer();
  const connections = useQuery({ queryKey: ["connections"], queryFn: readConnections });
  // `SYN-R07`: the name as the member types it, and the token of `SYN-R33` — which is never drawn back
  // (`SYN-R11`), so this state holds only what was just pasted.
  const [name, setName] = useState("");
  const [token, setToken] = useState("");
  // `PPL-R07`: the client ID and secret of a PayPal connection by sync, which are pasted and never
  // drawn back either (`PPL-R05`).
  const [clientId, setClientId] = useState("");
  const [secret, setSecret] = useState("");
  // The refusal an act met, held so it is printed in the API's own sentence (`SPD-R27`): under the
  // field it names (`IDN-S05`), and above the panels when it names none.
  const [refusal, setRefusal] = useState<ApiError | null>(null);
  // `SYN-R12`: the disconnection a press asked about, held while its confirmation is open; and
  // `SYN-R52`: the same for the removal, whose refusal is the dialog's own, because that is where the
  // act was asked.
  const [disconnecting, setDisconnecting] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [removalRefusal, setRemovalRefusal] = useState<string | null>(null);
  // `PLD-R20`: what became of a Plaid Item when a connection was removed, said once the act has landed.
  const [itemRemoval, setItemRemoval] = useState<ItemRemoval | null>(null);
  // `PLD-S09`: Link closed before the member finished, which changes nothing and says so.
  const [linkClosed, setLinkClosed] = useState(false);

  const afterWriting = (): void => {
    void client.invalidateQueries();
  };
  const refused = (error: unknown): void => {
    setRefusal(error instanceof ApiError ? error : null);
  };
  const rename = useMutation({
    mutationFn: (renamed: string) => renameConnection(connectionId, renamed),
    onSuccess: afterWriting,
    onError: refused,
  });
  const claim = useMutation({
    // `SYN-R33`: a new token for a connection that already exists is a re-attach, so the claim names the
    // connection it is for. It is the same act for a `DISCONNECTED` connection (`SYN-R13`).
    mutationFn: (pasted: string) =>
      claimConnection({ setup_token: pasted, connection_id: connectionId }),
    onSuccess: () => {
      setToken("");
      setRefusal(null);
      afterWriting();
    },
    onError: refused,
  });
  const validate = useMutation({
    mutationFn: () => validateConnection(connectionId),
    onSuccess: afterWriting,
    onError: refused,
  });
  const credential = useMutation({
    // `PPL-R07`: the same check a creation makes (`PPL-R02`) over a connection that already exists,
    // which is the one act that ends `NEEDS_REATTACH`.
    mutationFn: (pasted: { client_id: string; secret: string }) =>
      replacePayPalCredential(connectionId, pasted),
    onSuccess: () => {
      setClientId("");
      setSecret("");
      setRefusal(null);
      afterWriting();
    },
    onError: refused,
  });
  const reconnect = useMutation({
    // `PLD-R08`: the update link token first, then Link, and only a success is sent. Update mode sends
    // no public token: the connection keeps its token, its cursor and its rows.
    mutationFn: async () => {
      const asked = await askForUpdateLinkToken(connectionId);
      const result = await openLink(asked.link_token);
      if (result.kind === "closed") {
        return null;
      }
      return await reconnectWithPlaid(connectionId);
    },
    onMutate: () => {
      setLinkClosed(false);
      setRefusal(null);
    },
    onSuccess: (made) => {
      if (made === null) {
        setLinkClosed(true);
        return;
      }
      afterWriting();
    },
    onError: refused,
  });
  const abandon = useMutation({
    mutationFn: () => abandonConnection(connectionId),
    onSuccess: (removed) => {
      setItemRemoval(removed === undefined ? null : removed.item_removal);
      // The staged credential is gone, so the confirmation has nothing left to ask about.
      setRemoving(false);
      setRemovalRefusal(null);
      afterWriting();
    },
    onError: (error: unknown) => {
      // `SYN-R52`: the refusal is drawn inside the confirmation that asked for the act.
      setRemovalRefusal(error instanceof ApiError ? error.message : null);
    },
  });
  const disconnect = useMutation({
    mutationFn: () => disconnectConnection(connectionId),
    onSuccess: (done) => {
      setItemRemoval(done.item_removal);
      setDisconnecting(false);
      afterWriting();
    },
    onError: refused,
  });
  const busy =
    rename.isPending ||
    claim.isPending ||
    validate.isPending ||
    credential.isPending ||
    reconnect.isPending ||
    abandon.isPending ||
    disconnect.isPending;

  if (connections.isPending) {
    // The head and the panels are drawn as shapes while the read is in flight, so nothing moves when it
    // answers (`docs/mocks/phase-21-connections/states.html`).
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <span className="sr-only">Loading the connection</span>
        <div className="skeleton h-6 w-64" aria-hidden="true" />
        <div className="skeleton h-40" aria-hidden="true" />
        <div className="skeleton h-40" aria-hidden="true" />
      </div>
    );
  }

  // `SYN-R01`, `SYN-R57`: a Member and a Viewer are refused the connections by role, and the sentence is
  // the API's. A page that could not read the connection has no act to offer.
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
  // `SYN-R07`: the name the read answered with, which is what the rename sends when the member typed
  // nothing — read into its own binding, so the guard above is not what a closure depends on.
  const named = connection.name;
  // `SYN-R08`, `SYN-R52`: a connection that has never been checked has made no attempt at all, which is
  // the one thing the check and Remove are for.
  const staged = connection.last_attempt_at === null;
  // `SYN-R13`: a connection that holds no credential is connected again from here, and the same form
  // says so in its own word.
  const disconnected = connection.state === "DISCONNECTED";
  // `PPL-R07`, `SYN-R12`: what this connection's own words say its credential is, and what the two
  // acts that remove forget — which the way decides rather than the state.
  const forgotten = forgottenBy(connection);
  // `SYN-R52`: the confirmation names the connection, the day it was claimed and what its removal
  // forgets — which is its credential, or nothing at all for a connection by file (`PPL-R07`).
  const removal = `${
    forgotten.forgets === null
      ? `Spendle deletes ${connection.name}`
      : `Spendle forgets ${forgotten.forgets} of ${connection.name}`
  }, claimed ${moment(connection.created_at, zone)} and never checked. No account was attached, so nothing else changes.`;
  const refusedField = (field: string): string | null =>
    refusal !== null && refusal.field === field ? refusal.message : null;

  function submitRename(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    // `SYN-R07`: the name the member typed, or the connection's own when they typed nothing.
    rename.mutate(name ?? named);
  }

  function submitToken(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    setRefusal(null);
    claim.mutate(token);
  }

  function submitCredential(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    setRefusal(null);
    credential.mutate({ client_id: clientId, secret });
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <p className="m-0 mb-2 text-xs text-text-muted">
          <Link className="text-text-muted" to={CONNECTIONS_PATH}>
            Connections
          </Link>
          {` › `}
          <Link className="text-text-muted" to={`${CONNECTIONS_PATH}/${connection.id}`}>
            {connection.name}
          </Link>
          {` › Edit`}
        </p>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <span className="flex flex-wrap items-center gap-3">
            <h1 className="m-0 text-2xl font-semibold">{`Edit ${connection.name}`}</h1>
            {/* `SYN-R29`, `SYN-R31`: the state in its own words, never by colour alone. */}
            <StatePill state={connection.state} service={connection.service} />
            {/* `SYN-R53`, `SYN-R58`: the service it was made with, in words beside its mark, and the
                way it reads — which is what decides the acts below. */}
            <span className="inline-flex items-center gap-2 whitespace-nowrap">
              <span className="grid h-6 w-6 place-items-center rounded-sm border border-line-strong text-accent-text">
                {serviceMark(connection.service)({ size: 14 })}
              </span>
              {serviceWords(connection.service)}
              <span className="text-xs text-text-muted">{wayWords(connection.way)}</span>
            </span>
          </span>
          <span className="flex flex-wrap items-center gap-2">
            <Link className={LINK_BUTTON} to={`${CONNECTIONS_PATH}/${connection.id}`}>
              View
            </Link>
          </span>
        </div>
      </div>

      {/* `PLD-S24`, `PLD-R20`: Plaid did not answer the removal, so the Item can still show in Plaid's
          dashboard. The connection is disconnected all the same. */}
      {itemRemoval === "NOT_REMOVED" ? (
        <Banner title="Plaid did not answer">
          Spendle disconnected the connection and deleted its access. The connection can still show in
          your Plaid dashboard. Remove it there if you want.
        </Banner>
      ) : null}

      {/* A refusal that named a field is shown under that field, and nowhere else (`IDN-S05`). */}
      {refusal === null || refusal.field !== null ? null : (
        <Banner title={refusal.message} tone="alert" />
      )}

      {/* `SYN-R08`: the one call that proves the token works, offered while the connection has never been
          checked — and Remove stands below, in the panel that holds the acts that remove. */}
      {staged ? (
        <div className="flex flex-col gap-3 rounded-md border border-line-strong bg-surface-high p-4">
          <p className="m-0 text-sm">
            Not checked yet. Check connection makes one call to the bridge to prove that the token
            works.
          </p>
          <span className="flex flex-wrap gap-2">
            <Button onClick={() => validate.mutate()} disabled={busy}>
              Check connection
            </Button>
          </span>
        </div>
      ) : null}

      {/* `SYN-R07`: the rename changes the name and nothing else. */}
      <Section>
        <h2 className="mt-0 mb-1 text-lg font-semibold">Name</h2>
        {/* Laid out from the top, not from the bottom: the field carries a hint under its box, so a
            bottom-aligned row stood the button level with the hint. The button stands in the band a
            box is (`controlBand`), offset by the title's own line (`pt-6`), which is the box's line
            (the member's request of 2026-12-13, as `AuditScreen` does for its filters). */}
        <form className="mt-3 flex flex-wrap items-start gap-3" onSubmit={submitRename}>
          <Field
            label="Name"
            htmlFor="connection-name"
            hint="1 to 64 characters. The accounts keep their own names."
            error={refusedField("name")}
          >
            <input
              className={inputClass(refusedField("name") !== null)}
              id="connection-name"
              value={name ?? connection.name}
              onChange={(event) => setName(event.target.value)}
            />
          </Field>
          <div className={`flex ${controlBand} items-center pt-6`}>
            <Button type="submit" disabled={busy}>
              Save the name
            </Button>
          </div>
        </form>
      </Section>

      {/* `SYN-R57`, `SYN-R15` to `SYN-R20`: the choice of accounts is this page's panel, whole. Its own
          title stands above the panel's body, because a page's headings are the page's. */}
      <Section className="min-w-0">
        <h2 className="mt-0 mb-4 text-lg font-semibold">Choose accounts</h2>
        <ReportedAccountsPanel />
      </Section>

      {/* `SYN-R33`, `PPL-R07`: the act that ends `NEEDS_REATTACH`, and the act that connects a
          `DISCONNECTED` connection again (`SYN-R13`) — one form for a SimpleFIN connection, read as
          its state needs it. A PayPal connection's credential is its own pair, and a connection by
          file holds none at all, so each way draws its own panel (slice 23.8). A connection by file
          draws no panel at all: the approved Edit drawing goes from the accounts straight to
          Disconnect (`docs/mocks/phase-24-venmo/edit-venmo.html`). */}
      {connection.way === "FILE" ? null : connection.service === "PLAID" ? (
        <Section>
          <h2 className="mt-0 mb-1 text-lg font-semibold">Plaid</h2>
          <p className="m-0 text-sm text-text-muted">
            Your bank can ask you to sign in again. Then Spendle cannot read this connection until you
            do. Spendle keeps its accounts and its history.
          </p>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button onClick={() => reconnect.mutate()} disabled={busy}>
              Reconnect with Plaid
            </Button>
          </div>
          {linkClosed ? (
            <div className="mt-4">
              <Banner title="Spendle changed nothing">
                You closed Plaid's window before you finished. Select Reconnect with Plaid to try
                again.
              </Banner>
            </div>
          ) : null}
        </Section>
      ) : connection.service === "PAYPAL" ? (
        <Section>
          <h2 className="mt-0 mb-1 text-lg font-semibold">New client ID and secret</h2>
          <p className="m-0 text-sm text-text-muted">
            Paste a new client ID and secret when PayPal refuses the pair that Spendle has. The
            accounts and their history stay.
          </p>
          <form className="mt-4 flex flex-wrap items-start gap-3" onSubmit={submitCredential}>
            <Field
              label="Client ID"
              htmlFor="new-client-id"
              error={refusedField("client_id")}
            >
              <input
                className={inputClass(refusedField("client_id") !== null)}
                id="new-client-id"
                value={clientId}
                onChange={(event) => setClientId(event.target.value)}
              />
            </Field>
            <Field label="Secret" htmlFor="new-client-secret" error={refusedField("secret")}>
              <input
                className={inputClass(refusedField("secret") !== null)}
                id="new-client-secret"
                type="password"
                value={secret}
                onChange={(event) => setSecret(event.target.value)}
              />
            </Field>
            <div className={`flex ${controlBand} items-center pt-6`}>
              <Button type="submit" disabled={busy}>
                Replace the client ID and secret
              </Button>
            </div>
          </form>
        </Section>
      ) : (
        <Section>
          <h2 className="mt-0 mb-1 text-lg font-semibold">Setup token</h2>
          <p className="m-0 text-sm text-text-muted">
            {disconnected
              ? "Paste a new token to connect the bank again. The accounts and their history stay."
              : "Paste a new token when the bank refuses the token that Spendle has. The accounts and their history stay."}
          </p>
          <form className="mt-4 flex flex-col gap-3" onSubmit={submitToken}>
            <Field
              label="New setup token"
              htmlFor="new-setup-token"
              error={refusedField("setup_token")}
            >
              <textarea
                className={inputClass(refusedField("setup_token") !== null)}
                id="new-setup-token"
                rows={2}
                value={token}
                onChange={(event) => setToken(event.target.value)}
              />
            </Field>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" disabled={busy}>
                {disconnected ? "Reconnect" : "Replace setup token"}
              </Button>
            </div>
          </form>
        </Section>
      )}

      {/* `SYN-R57`: the acts that remove stand apart from the rest, each in its own panel and each
          opening the confirmation it opens today rather than sending anything itself (`SPD-R38`). */}
      <Section className="border-alert">
        <h2 className="mt-0 mb-1 text-lg font-semibold text-alert">Disconnect</h2>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-4">
          <p className="m-0 max-w-[46rem] text-sm text-text-muted">{forgotten.disconnects}</p>
          <Button variant="danger" onClick={() => setDisconnecting(true)} disabled={busy}>
            Disconnect
          </Button>
        </div>
      </Section>

      {staged ? (
        <Section className="border-alert">
          <h2 className="mt-0 mb-1 text-lg font-semibold text-alert">Remove</h2>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-4">
            <p className="m-0 max-w-[46rem] text-sm text-text-muted">{forgotten.removes}</p>
            <Button
              variant="danger"
              onClick={() => {
                setRemovalRefusal(null);
                setRemoving(true);
              }}
              disabled={busy}
            >
              Remove
            </Button>
          </div>
        </Section>
      ) : null}


      {/* `SYN-R12`, `SYN-R13`: the disconnection says what is left alone before anything is sent, and
          the press that opened it sent nothing. */}
      {disconnecting ? (
        <Section>
          <h2 className="mt-0 mb-2 text-lg font-semibold">Disconnect</h2>
          <Note>{forgotten.confirming}</Note>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button onClick={() => disconnect.mutate()} disabled={busy}>
              {`Disconnect ${connection.name}`}
            </Button>
            <Button variant="quiet" onClick={() => setDisconnecting(false)}>
              Keep it
            </Button>
          </div>
        </Section>
      ) : null}

      {/* `SYN-R52`: the staged connection's own *Remove* sends nothing, and this dialog's own press is
          the act. The words are the drawing's own
          (`docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-money.html`), with this
          connection's own name and the day it was claimed (`SYN-R08`). */}
      {removing ? (
        <ConfirmDialog
          title="Remove this connection?"
          body={removal}
          confirmLabel="Remove the connection"
          refusal={removalRefusal}
          pending={abandon.isPending}
          onCancel={() => {
            setRemoving(false);
            setRemovalRefusal(null);
          }}
          onConfirm={() => abandon.mutate()}
        />
      ) : null}
    </div>
  );
}

