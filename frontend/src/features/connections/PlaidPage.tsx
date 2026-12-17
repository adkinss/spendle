/**
 * Settings → Connections → Add connection → Plaid: the household's keys, and *Connect a bank*.
 *
 * `docs/mocks/phase-27-plaid/add-plaid.html`, `add-plaid-no-keys.html` and `link.html` are the approved
 * drawings, and their decisions are what this file holds (`docs/mocks/phase-27-plaid/README.md`):
 *
 * 1. **The keys live here, above *Connect a bank*.** One panel for the household's keys and one for
 *    the bank, so an Owner does step 1 once and then only step 2.
 * 2. **The secret is never drawn back.** A saved set shows the last four characters of the client ID
 *    and dots (`PLD-R02`, `PLD-R21`); replacing the keys needs both again.
 * 3. **Link is loaded only when *Connect a bank* is pressed**, after one link token was asked for
 *    (`PLD-R05`, `PLD-S06`). The module that loads it is `lib/plaid/link.ts`; a page that is merely
 *    drawn contacts nobody.
 * 4. **A closed Link sends nothing** and the page says so (`PLD-S09`). A success sends the public token
 *    once and lands on the new connection's Edit page, where its accounts are chosen (`PLD-R07`,
 *    `SYN-R15`).
 * 5. **A household that holds Plaid's number of 10 is told so and offered no way to connect**
 *    (`SYN-R06`, `SYN-R55`).
 *
 * The refusals are the API's own sentences (`SPD-R27`): under the keys' form for a refused set, and
 * above the panel for a link token or a public token that was refused.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { Link, useNavigate } from "react-router";

import { ApiError } from "../../lib/api/client";
import { readConnections } from "../../lib/api/connections";
import {
  askForLinkToken,
  connectABank,
  enterPlaidKeys,
  readPlaidKeys,
} from "../../lib/api/plaid";
import { openLink } from "../../lib/plaid/link";
import { Banner, Button, Field, Section, inputClass } from "../../components/ui/primitives";
import { useViewer, zoneOf } from "../identity/useViewer";
import { PLAID, liveCountOf } from "./services";
import { Step } from "./Steps";
import { day, syncHourWords } from "./wording";

/** The list this page was opened from, which is where its way out leads (`SYN-R55`). */
const CONNECTIONS_PATH = "/settings/connections";

/** A link drawn as a press, which is what the drawing's *Cancel* is. */
const LINK_BUTTON = "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

/** `PLD-R02`: the secret is drawn as dots because it is never read back. */
const THE_SECRET_DOTS = "\u2022".repeat(12);

export function PlaidPage(): JSX.Element {
  const navigate = useNavigate();
  const client = useQueryClient();
  const viewer = useViewer();
  const connections = useQuery({ queryKey: ["connections"], queryFn: readConnections });
  const keys = useQuery({ queryKey: ["plaid-keys"], queryFn: readPlaidKeys });
  const [clientId, setClientId] = useState("");
  const [secret, setSecret] = useState("");
  // `PLD-R01`: a household that holds keys shows them as facts, and the form is opened to replace them.
  const [replacing, setReplacing] = useState(false);
  const [keysRefusal, setKeysRefusal] = useState<string | null>(null);
  // A refusal of the link token or of the public token, and the one thing a closed Link says.
  const [refusal, setRefusal] = useState<string | null>(null);
  const [closed, setClosed] = useState(false);

  const held = connections.data?.connections ?? [];
  const live = liveCountOf(held, PLAID.code);
  const full = connections.data !== undefined && live >= PLAID.limit;
  const syncHour = viewer.data?.household.sync_hour;
  const facts = keys.data?.keys;
  const holdsKeys = facts?.held === true;
  const keysFormOpen = keys.data !== undefined && (!holdsKeys || replacing);

  const save = useMutation({
    mutationFn: (typed: { client_id: string; secret: string }) => enterPlaidKeys(typed),
    onSuccess: () => {
      // Nothing of the secret stays in the page once Plaid has accepted it (`PLD-R02`).
      setClientId("");
      setSecret("");
      setReplacing(false);
      setKeysRefusal(null);
      void client.invalidateQueries({ queryKey: ["plaid-keys"] });
    },
    onError: (error: unknown) => {
      setKeysRefusal(error instanceof ApiError ? error.message : "The keys could not be checked.");
    },
  });

  const connect = useMutation({
    mutationFn: async () => {
      // `PLD-R05`: the link token first, and Link's script only after the server has answered.
      const asked = await askForLinkToken();
      const result = await openLink(asked.link_token);
      if (result.kind === "closed") {
        return null;
      }
      // `PLD-R07`: the public token goes to the server once, with the institution's name.
      return await connectABank({
        public_token: result.publicToken,
        ...(result.institutionName === null ? {} : { institution_name: result.institutionName }),
      });
    },
    onMutate: () => {
      setRefusal(null);
      setClosed(false);
    },
    onSuccess: (made) => {
      if (made === null) {
        // `PLD-S09`: nothing was sent, and the page says that nothing was connected.
        setClosed(true);
        return;
      }
      void client.invalidateQueries();
      void navigate(`${CONNECTIONS_PATH}/${made.connection.id}/edit`);
    },
    onError: (error: unknown) => {
      setRefusal(error instanceof ApiError ? error.message : "Plaid could not be reached.");
    },
  });

  function submitKeys(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    setKeysRefusal(null);
    save.mutate({ client_id: clientId, secret });
  }

  if (connections.isPending || keys.isPending) {
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <span className="sr-only">Loading Plaid</span>
        <div className="skeleton h-8 w-72" aria-hidden="true" />
        <div className="skeleton h-64" aria-hidden="true" />
      </div>
    );
  }

  // `SYN-R01`: a Member and a Viewer are refused by role, and the page says the one thing it can.
  if (
    (connections.error !== null && connections.error !== undefined) ||
    (keys.error !== null && keys.error !== undefined)
  ) {
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">{`Add ${PLAID.name}`}</h1>
        <Banner title="Couldn't load Plaid." tone="alert" />
      </div>
    );
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <p className="m-0 mb-2 text-xs text-text-muted">
          <Link className="text-text-muted" to={CONNECTIONS_PATH}>
            Connections
          </Link>
          {` › Add connection`}
        </p>
        <h1 className="m-0 text-2xl font-semibold">{`Add ${PLAID.name}`}</h1>
        <p className="mt-1 text-sm text-text-muted">
          Spendle reads your accounts through Plaid. Spendle does not move money.
        </p>
      </div>

      {refusal === null ? null : <Banner title={refusal} tone="alert" />}

      <div className="grid min-w-0 gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div className="flex min-w-0 flex-col gap-6">
          {/* `PLD-R01`, `PLD-R21`: the household's keys, and only what Spendle may say about them. */}
          <section
            aria-labelledby="plaid-keys-title"
            className="rounded-lg border border-line bg-surface p-6"
          >
            <h2 id="plaid-keys-title" className="m-0 text-lg font-semibold">
              The household keys
            </h2>
            <p className="mt-1 mb-0 text-sm text-text-muted">
              One set of keys serves the whole household. Each owner connects their own banks with it.
            </p>

            {holdsKeys && facts !== undefined ? (
              <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
                <span className="flex flex-col gap-0.5">
                  <span className="text-xs text-text-muted">Client ID</span>
                  <span className="text-sm tabular-nums">{`ends in ${facts.client_id_ends_in ?? "—"}`}</span>
                </span>
                <span className="flex flex-col gap-0.5">
                  <span className="text-xs text-text-muted">Secret</span>
                  <span className="text-sm">{THE_SECRET_DOTS}</span>
                </span>
                <span className="flex flex-col gap-0.5">
                  <span className="text-xs text-text-muted">Checked</span>
                  <span className="text-sm">
                    {facts.checked_at === null || facts.checked_at === undefined
                      ? "never"
                      : `${day(facts.checked_at, zoneOf(viewer.data))}${
                          facts.checked_by === null || facts.checked_by === undefined
                            ? ""
                            : `, by ${facts.checked_by}`
                        }`}
                  </span>
                </span>
              </div>
            ) : null}

            {holdsKeys && !replacing ? (
              <>
                <p className="mt-4 mb-0 text-xs text-text-muted">
                  Spendle keeps the secret encrypted and never shows it again. To use new keys, enter
                  both again.
                </p>
                <div className="mt-4">
                  <Button variant="quiet" onClick={() => setReplacing(true)}>
                    Replace the keys
                  </Button>
                </div>
              </>
            ) : null}

            {keysFormOpen ? (
              <form className="mt-4 flex flex-col gap-3" onSubmit={submitKeys}>
                <Field
                  label="Client ID"
                  htmlFor="plaid-client-id"
                  error={keysRefusal}
                >
                  <input
                    className={inputClass(keysRefusal !== null)}
                    id="plaid-client-id"
                    autoComplete="off"
                    value={clientId}
                    onChange={(event) => setClientId(event.target.value)}
                  />
                </Field>
                <Field
                  label="Secret"
                  htmlFor="plaid-secret"
                  hint="Use the Production secret from your Plaid dashboard."
                >
                  <input
                    className={inputClass(keysRefusal !== null)}
                    id="plaid-secret"
                    type="password"
                    autoComplete="off"
                    value={secret}
                    onChange={(event) => setSecret(event.target.value)}
                  />
                </Field>
                <div className="flex flex-wrap gap-2">
                  <Button type="submit" disabled={save.isPending}>
                    Check and save the keys
                  </Button>
                  {replacing ? (
                    <Button
                      variant="quiet"
                      onClick={() => {
                        setReplacing(false);
                        setKeysRefusal(null);
                        setClientId("");
                        setSecret("");
                      }}
                    >
                      Keep the keys
                    </Button>
                  ) : null}
                </div>
              </form>
            ) : null}
          </section>

          <Section>
            <h2 className="m-0 text-lg font-semibold">Connect a bank</h2>
            <p className="mt-1 mb-0 text-sm text-text-muted">
              Use this for any bank that Plaid supports. Spendle reads your accounts each day.
            </p>
            <ol className="mt-4 mb-0 flex list-none flex-col gap-6 p-0">
              <Step number="1" title="Enter the household keys" done={holdsKeys}>
                <p className="m-0 text-sm text-text-muted">
                  Do this once. Plaid gives you a client ID and a secret when you sign up. Spendle
                  checks them with Plaid and keeps them encrypted.
                </p>
              </Step>
              <Step number="2" title="Connect a bank">
                <p className="m-0 text-sm text-text-muted">
                  Select Connect a bank. Plaid opens its own window. You sign in to your bank in that
                  window. Spendle never sees your bank password.
                </p>
                {/* `SYN-R55`: a service holding its number of connections says so and offers no way
                    to connect. */}
                {full ? (
                  <Banner
                    title={`All ${String(PLAID.limit)} ${PLAID.words} connections are in use`}
                    tone="alert"
                  >
                    Disconnect a connection that you do not use. Then you can add a new one.
                  </Banner>
                ) : (
                  <>
                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        disabled={!holdsKeys || connect.isPending}
                        onClick={() => connect.mutate()}
                      >
                        Connect a bank
                      </Button>
                      <Link className={LINK_BUTTON} to={CONNECTIONS_PATH}>
                        Cancel
                      </Link>
                    </div>
                    {/* `PLD-R04`: the button is drawn, unavailable, with its reason beside it. */}
                    <p className="m-0 text-xs text-text-muted">
                      {holdsKeys
                        ? "Plaid opens its own window. Spendle opens it only when you select this button."
                        : "Enter the household keys first. Then you can connect a bank."}
                    </p>
                  </>
                )}
                {connect.isPending ? (
                  <p className="m-0 text-sm" role="status">
                    Spendle is saving the connection and asking Plaid for your accounts.
                  </p>
                ) : null}
                {closed ? (
                  <Banner title="Spendle connected nothing">
                    You closed Plaid's window before you finished. Spendle stored nothing. Select
                    Connect a bank to try again.
                  </Banner>
                ) : null}
              </Step>
              <Step number="3" title="Select the accounts">
                <p className="m-0 text-sm text-text-muted">
                  Spendle lists the accounts that Plaid found. You add the ones that you want. Spendle
                  reads them each day.
                </p>
              </Step>
            </ol>
          </Section>
        </div>

        <div className="flex min-w-0 flex-col gap-6">
          <Section>
            <h2 className="m-0 text-lg font-semibold">This service</h2>
            <div className="mt-4 grid grid-cols-2 gap-4">
              <span className="flex flex-col gap-0.5">
                <span className="text-xs text-text-muted">Connections</span>
                <span className="text-sm tabular-nums">
                  {`${String(live)} of ${String(PLAID.limit)} in use`}
                </span>
              </span>
              <span className="flex flex-col gap-0.5">
                <span className="text-xs text-text-muted">Syncs</span>
                <span className="text-sm">
                  {syncHour === undefined
                    ? "—"
                    : `Each day at ${syncHourWords(syncHour)}, and when you select Sync now.`}
                </span>
              </span>
            </div>
            <p className="mt-4 mb-0 text-xs text-text-muted">
              Plaid is a company that connects Spendle to your bank. Plaid has its own prices. Spendle
              does not pay Plaid for you.
            </p>
          </Section>
        </div>
      </div>
    </div>
  );
}
