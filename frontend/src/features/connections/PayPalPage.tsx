/**
 * Settings → Connections → Add connection → PayPal: the two ways a PayPal connection is made.
 *
 * `docs/mocks/phase-23-paypal/add-paypal.html` is the approved drawing, and its decisions are what this
 * file holds: the two ways stand side by side, each with its own head, its own steps and its own form,
 * because the way is chosen once and never changes (`PPL-R01`); the way by sync is for a PayPal Business
 * account and takes a name, a client ID and a secret, which Spendle checks with one call (`PPL-R02`);
 * the way by file is for any PayPal account, takes a name alone and makes no request to PayPal at all
 * (`PPL-R04`); either lands on the new connection's Edit page, where its account is chosen (`SYN-R15`);
 * and when PayPal holds its own five connections the page says so and offers no form (`SYN-R55`,
 * `SYN-R06`).
 *
 * **Why one page and not two tiles.** The drawing's own decision 1: the way is chosen once and never
 * changes, so both stand here and a member reads them before they choose. The other drawing of the same
 * thing is two tiles in the box.
 *
 * **What is not here.** Nothing shows a credential Spendle holds (`PPL-R05`): the client ID and the
 * secret are typed, sent once and never read back, and a pair PayPal refuses is the API's own sentence
 * drawn under the fields (`PPL-R02`, `IDN-S05`). The file itself is taken on the next page — Import file
 * (`PPL-R20`) — after the account is chosen, because a file needs somewhere to be stored.
 *
 * **The full state is one banner and no form.** The drawing shows it in a panel of its own, and what it
 * shows is the SimpleFIN page's arrangement: the ways and their steps stay, because they are what a
 * PayPal connection is, and the form each way would offer is not drawn — one banner, above them, in the
 * drawing's own words.
 *
 * The addresses here are built rather than read from `routes.tsx`, because that module mounts this page
 * and a page that imported it back would be a circle — `ConnectionsScreen`'s rule, applied here.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";

import { ImportGlyph, SyncGlyph } from "../../app/icons";
import { Banner, Button, Field, Section, inputClass } from "../../components/ui/primitives";
import { ApiError } from "../../lib/api/client";
import {
  type MadeConnectionFacts,
  type PayPalCredentialSubmission,
  type PayPalNameSubmission,
  addPayPalConnection,
  addPayPalFileConnection,
  readConnections,
} from "../../lib/api/connections";
import { useViewer } from "../identity/useViewer";
import { PAYPAL, liveCountOf } from "./services";
import { Step } from "./Steps";
import { syncHourWords } from "./wording";

/** The list this page was opened from, which is where each way's way out leads (`SYN-R55`). */
const CONNECTIONS_PATH = "/settings/connections";

/** A link drawn as a press, which is what each drawing's *Cancel* is (the sheet's `a.button`). */
const LINK_BUTTON = "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

/** What either way's name field says, which is the server's own rule for a name left empty (`SYN-R07`). */
const NAME_HINT = "Optional. If you leave it empty, Spendle uses the name PayPal.";

/**
 * One way's panel (`PPL-R01`): its mark, its title, who it is for, its steps and its form.
 *
 * The panel is a region with the title as its accessible name — the drawing labels each way that way —
 * so a reader is told which way the form under it belongs to, and a test can read one way without the
 * other's fields.
 */
function Way({
  id,
  mark,
  title,
  who,
  steps,
  children,
}: {
  id: string;
  mark: ReactNode;
  title: string;
  who: string;
  steps: ReactNode;
  children: ReactNode;
}): JSX.Element {
  return (
    <section
      aria-labelledby={id}
      className="flex min-w-0 flex-col gap-4 rounded-lg border border-line bg-surface p-6"
    >
      <div className="flex items-center gap-3">
        <span className="grid h-9 w-9 place-items-center rounded-md border border-line-strong bg-surface-high text-accent-text">
          {mark}
        </span>
        <h2 className="m-0 text-lg font-semibold" id={id}>
          {title}
        </h2>
      </div>
      <p className="m-0 text-sm text-text-muted">{who}</p>
      <ol className="m-0 flex list-none flex-col gap-3 p-0">{steps}</ol>
      {/* The form stands at the bottom of its panel, so the two presses line up (the sheet's
          `.way .form { margin-top: auto }`). */}
      <div className="mt-auto flex flex-col gap-3">{children}</div>
    </section>
  );
}

export function PayPalPage(): JSX.Element {
  const navigate = useNavigate();
  const client = useQueryClient();
  const viewer = useViewer();
  // `SYN-R06`: the page counts PayPal's own live connections, which is the same read the box makes.
  const connections = useQuery({ queryKey: ["connections"], queryFn: readConnections });
  // One way's fields each, because the two forms are two forms: a member typing in one of them cannot
  // fill the other by accident.
  const [name, setName] = useState("");
  const [clientId, setClientId] = useState("");
  const [secret, setSecret] = useState("");
  const [fileName, setFileName] = useState("");
  // The refusal an act met, held so it can be printed in the API's own sentence (`SPD-R27`) rather than
  // replaced by one this page wrote: under the fields when it names one (`IDN-S05`), and above the ways
  // when it does not — PayPal filling up behind a form is one of those.
  const [refusal, setRefusal] = useState<ApiError | null>(null);

  const held = connections.data?.connections ?? [];
  const live = liveCountOf(held, PAYPAL.code);
  const full = connections.data !== undefined && live >= PAYPAL.limit;
  const syncHour = viewer.data?.household.sync_hour;

  // `SYN-R55`: either way lands on the new connection's Edit page, which is where the member chooses the
  // account it feeds (`SYN-R15`). One function for both, because it is one rule.
  function landed(made: MadeConnectionFacts): void {
    void client.invalidateQueries();
    void navigate(`${CONNECTIONS_PATH}/${made.connection.id}/edit`);
  }

  const bySync = useMutation({
    mutationFn: (submission: PayPalCredentialSubmission) => addPayPalConnection(submission),
    onSuccess: landed,
    onError: (error: unknown) => setRefusal(error instanceof ApiError ? error : null),
  });
  const byFile = useMutation({
    mutationFn: (submission: PayPalNameSubmission) => addPayPalFileConnection(submission),
    onSuccess: landed,
    onError: (error: unknown) => setRefusal(error instanceof ApiError ? error : null),
  });

  function submitSync(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    setRefusal(null);
    // `PPL-R02`: the two values, and a name only when the member typed one — an empty string would name
    // the connection nothing, so it is left out and the server names it (`SYN-R07`).
    bySync.mutate(
      name === "" ? { client_id: clientId, secret } : { client_id: clientId, secret, name },
    );
  }

  function submitFile(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    setRefusal(null);
    // `PPL-R04`: a name alone, and none at all when the member typed none.
    byFile.mutate(fileName === "" ? {} : { name: fileName });
  }

  if (connections.isPending) {
    // The page is drawn as shapes while the read is in flight, so nothing moves when the answer arrives.
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <span className="sr-only">Loading the connections</span>
        <div className="skeleton h-8 w-72" aria-hidden="true" />
        <div className="skeleton h-64" aria-hidden="true" />
      </div>
    );
  }

  // `SYN-R01`: a Member and a Viewer are refused the resource by role, and the page says the one thing it
  // can (section 2's one shape for a failed read) — it cannot promise there is room for a connection it
  // was not allowed to count.
  if (connections.error !== null && connections.error !== undefined) {
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">{`Add ${PAYPAL.name}`}</h1>
        <Banner title="Couldn't load connections." tone="alert" />
      </div>
    );
  }

  const namedTheSecret = refusal !== null && refusal.field === "secret";

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <p className="m-0 mb-2 text-xs text-text-muted">
          <Link className="text-text-muted" to={CONNECTIONS_PATH}>
            Connections
          </Link>
          {` › Add connection`}
        </p>
        <h1 className="m-0 text-2xl font-semibold">{`Add ${PAYPAL.name}`}</h1>
        <p className="mt-1 text-sm text-text-muted">
          {`Spendle reads your ${PAYPAL.name} activity in one of two ways. Spendle can read it and never moves money.`}
        </p>
      </div>

      {/* A refusal that named a field is shown under that field, and nowhere else (`IDN-S05`). */}
      {refusal === null || refusal.field !== null ? null : (
        <Banner title={refusal.message} tone="alert" />
      )}

      {/* `SYN-R55`: a service holding its number of connections says so and offers no form. */}
      {full ? (
        <Banner
          title={`All ${String(PAYPAL.limit)} ${PAYPAL.words} connections are in use`}
          tone="alert"
        >
          Disconnect a connection that you do not use. Then you can add a new one.
        </Banner>
      ) : null}

      <div className="grid min-w-0 gap-6 lg:grid-cols-2">
        <Way
          id="paypal-sync-title"
          mark={<SyncGlyph size={22} />}
          title="Sync with PayPal"
          who="For a PayPal Business account. Spendle reads your activity once a day."
          steps={
            <>
              <Step number="1" title="Make an app">
                <p className="m-0 text-sm text-text-muted">
                  Sign in to the PayPal developer dashboard with your business account, and make a live
                  app for Spendle.
                </p>
              </Step>
              <Step number="2" title="Turn on Transaction search">
                <p className="m-0 text-sm text-text-muted">
                  In the settings of the app, turn on Transaction search. Spendle needs it to read your
                  activity.
                </p>
              </Step>
              <Step number="3" title="Copy the client ID and the secret">
                <p className="m-0 text-sm text-text-muted">
                  Spendle makes one call to PayPal to check them. Then you choose the account on the
                  next page.
                </p>
              </Step>
            </>
          }
        >
          {full ? null : (
            <form className="flex flex-col gap-3" onSubmit={submitSync}>
              <Field label="Name" htmlFor="paypal-sync-name" hint={NAME_HINT}>
                <input
                  className={inputClass()}
                  id="paypal-sync-name"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                />
              </Field>
              <Field label="Client ID" htmlFor="paypal-client-id">
                <input
                  className={inputClass(namedTheSecret)}
                  id="paypal-client-id"
                  value={clientId}
                  onChange={(event) => setClientId(event.target.value)}
                />
              </Field>
              {/* `PPL-R02`, `IDN-S05`: the refusal names the secret, so its sentence stands under that
                  box and nowhere else. Both boxes are marked, because both were pasted wrong — which is
                  the drawing's own arrangement, and the reason the sentence is not written twice. */}
              <Field
                label="Secret"
                htmlFor="paypal-secret"
                error={namedTheSecret ? refusal.message : null}
              >
                <input
                  className={inputClass(namedTheSecret)}
                  id="paypal-secret"
                  type="password"
                  value={secret}
                  onChange={(event) => setSecret(event.target.value)}
                />
              </Field>
              <div className="flex flex-wrap gap-2">
                <Button type="submit" disabled={bySync.isPending}>
                  Connect
                </Button>
                <Link className={LINK_BUTTON} to={CONNECTIONS_PATH}>
                  Cancel
                </Link>
              </div>
            </form>
          )}
        </Way>

        <Way
          id="paypal-file-title"
          mark={<ImportGlyph size={22} />}
          title="Import activity files"
          who="For any PayPal account. You download a file from PayPal, and Spendle reads it."
          steps={
            <>
              <Step number="1" title="Add the connection">
                <p className="m-0 text-sm text-text-muted">
                  Spendle makes no call to PayPal for this connection.
                </p>
              </Step>
              <Step number="2" title="Choose the account">
                <p className="m-0 text-sm text-text-muted">
                  Spendle keeps the rows of your files in one wallet account.
                </p>
              </Step>
              <Step number="3" title="Import a file">
                <p className="m-0 text-sm text-text-muted">
                  In PayPal, open Activity, then Statements, then Activity download. Choose the CSV
                  format.
                </p>
              </Step>
            </>
          }
        >
          {full ? null : (
            <form className="flex flex-col gap-3" onSubmit={submitFile}>
              <Field label="Name" htmlFor="paypal-file-name" hint={NAME_HINT}>
                <input
                  className={inputClass()}
                  id="paypal-file-name"
                  value={fileName}
                  onChange={(event) => setFileName(event.target.value)}
                />
              </Field>
              <div className="flex flex-wrap gap-2">
                <Button type="submit" disabled={byFile.isPending}>
                  Add
                </Button>
                <Link className={LINK_BUTTON} to={CONNECTIONS_PATH}>
                  Cancel
                </Link>
              </div>
            </form>
          )}
        </Way>
      </div>

      <div className="grid min-w-0 gap-6 lg:grid-cols-2">
        <Section>
          <h2 className="m-0 text-lg font-semibold">This service</h2>
          {/* `SYN-R06`: PayPal's own live connections of both ways against its own number, and the
              household's own sync hour (`SYN-R21`) — the same two figures the tile and the table stand
              on. */}
          <div className="mt-4 grid grid-cols-2 gap-4">
            <span className="flex flex-col gap-0.5">
              <span className="text-xs text-text-muted">Connections</span>
              <span className="text-sm tabular-nums">
                {`${String(live)} of ${String(PAYPAL.limit)} in use`}
              </span>
            </span>
            <span className="flex flex-col gap-0.5">
              <span className="text-xs text-text-muted">Syncs daily at</span>
              <span className="text-sm tabular-nums">
                {syncHour === undefined ? "—" : syncHourWords(syncHour)}
              </span>
            </span>
          </div>
          <p className="mt-4 mb-0 text-xs text-text-muted">
            Spendle keeps the client ID and the secret encrypted and never shows them again.
          </p>
          <p className="mt-2 mb-0 text-xs text-text-muted">
            PayPal shows a new transaction to Spendle up to 3 hours after it happens.
          </p>
        </Section>
      </div>
    </div>
  );
}
