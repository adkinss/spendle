/**
 * Settings → Connections → Add connection → SimpleFIN Bridge: the claim of a connection.
 *
 * `docs/mocks/phase-21-connections/add-simplefin.html` is the approved drawing, and its decisions are
 * what this file holds: the four steps in its own words, ending where the member goes next; the name,
 * the token and **Connect**; the API's own refusal under the field it is about (`SYN-R04`, `IDN-S05`);
 * and, when this service holds its own number of connections, the page says so and offers no form at all
 * (`SYN-R06`, `SYN-R55`).
 *
 * `SYN-S54`'s second clause is this page: a household with five SimpleFIN connections opens it and reads
 * that all five are in use. The first clause — the tile that reads *4 of 5 in use* and opens this page —
 * is `ConnectionsScreen`'s, and the two count with one function (`services.ts`'s `liveCountOf`).
 *
 * **A claim that succeeds lands on the new connection's Edit page** (`SYN-R08`, the amendment's decision
 * 5), which is where its accounts are chosen (`SYN-R15`). Edit arrives in slice 21.6; until then that
 * address holds nothing, and 21.7 is where the old addresses are pointed at the new pages.
 *
 * The addresses here are built rather than read from `routes.tsx`, because that module mounts this page
 * and a page that imported it back would be a circle — `ConnectionsScreen`'s rule, applied here.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";

import {
  type ClaimSubmission,
  claimConnection,
  readConnections,
} from "../../lib/api/connections";
import { ApiError } from "../../lib/api/client";
import { Banner, Button, Field, Section, inputClass } from "../../components/ui/primitives";
import { useViewer } from "../identity/useViewer";
import { SIMPLEFIN, liveCountOf } from "./services";
import { syncHourWords } from "./wording";

/** The list this page was opened from, which is where its way out leads (`SYN-R55`). */
const CONNECTIONS_PATH = "/settings/connections";

/** A link drawn as a press, which is what the drawing's *Cancel* is (the sheet's `a.button`). */
const LINK_BUTTON = "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

/**
 * One step of the page (`SYN-R55`): its number, its words, and what it asks of the member.
 *
 * Every step stays visible — the drawing's own decision, which the phase 3 sheet states beside its
 * `.steps` rule: the token, the call it makes and the accounts it reaches for are one decision, so a
 * member reads all four before they paste anything. A step already behind them is marked with the
 * positive colour as well as its position (`SPD-R34`: never colour alone).
 */
function Step({
  number,
  title,
  done = false,
  children,
}: {
  number: string;
  title: string;
  done?: boolean;
  children: ReactNode;
}): JSX.Element {
  return (
    <li className="grid grid-cols-[2rem_minmax(0,1fr)] items-start gap-4">
      <span
        aria-hidden="true"
        className={`grid h-8 w-8 place-items-center rounded-full border text-sm font-semibold tabular-nums ${
          done ? "border-positive text-positive" : "border-line-strong text-text"
        }`}
      >
        {number}
      </span>
      <div className="flex min-w-0 flex-col gap-2">
        <h2 className="m-0 text-base font-semibold">{title}</h2>
        {children}
      </div>
    </li>
  );
}

export function SimpleFINPage(): JSX.Element {
  const navigate = useNavigate();
  const client = useQueryClient();
  const viewer = useViewer();
  // `SYN-R06`: the page counts this service's own live connections, which is the same read the box makes.
  const connections = useQuery({ queryKey: ["connections"], queryFn: readConnections });
  const [name, setName] = useState("");
  const [token, setToken] = useState("");
  // The refusal a claim met, held so it can be printed in the API's own sentence (`SPD-R27`) rather than
  // replaced by one this page wrote: under the field when it names one (`SYN-R04`, `IDN-S05`), and above
  // the form when it does not — the service filling up behind the form is one of those.
  const [refusal, setRefusal] = useState<ApiError | null>(null);

  const held = connections.data?.connections ?? [];
  const live = liveCountOf(held, SIMPLEFIN.code);
  const full = connections.data !== undefined && live >= SIMPLEFIN.limit;
  const syncHour = viewer.data?.household.sync_hour;

  const claim = useMutation({
    mutationFn: (submission: ClaimSubmission) => claimConnection(submission),
    onSuccess: (made) => {
      void client.invalidateQueries();
      // The amendment's decision 5: a claim lands where the member chooses its accounts (`SYN-R15`).
      void navigate(`${CONNECTIONS_PATH}/${made.claim.connection.id}/edit`);
    },
    onError: (error: unknown) => {
      setRefusal(error instanceof ApiError ? error : null);
    },
  });

  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    setRefusal(null);
    // `SYN-R07`: a name the member typed wins, and an empty one is left out rather than sent as an empty
    // string, so the server names the connection from the address the token named.
    claim.mutate(name === "" ? { setup_token: token } : { setup_token: token, name });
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

  // `SYN-R01`: a Member and a Viewer are refused the resource by role, and the page says the one thing
  // it can (section 2's one shape for a failed read) — it cannot promise there is room for a connection
  // it was not allowed to count.
  if (connections.error !== null && connections.error !== undefined) {
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">{`Add ${SIMPLEFIN.name}`}</h1>
        <Banner title="Couldn't load connections." tone="alert" />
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
        <h1 className="m-0 text-2xl font-semibold">{`Add ${SIMPLEFIN.name}`}</h1>
        <p className="mt-1 text-sm text-text-muted">
          {`${SIMPLEFIN.name} reads your bank and card accounts. Spendle can read them and never moves money.`}
        </p>
      </div>

      {/* A refusal that named a field is shown under that field, and nowhere else (`IDN-S05`). */}
      {refusal === null || refusal.field !== null ? null : (
        <Banner title={refusal.message} tone="alert" />
      )}

      <div className="grid min-w-0 gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <Section>
          <ol className="m-0 flex list-none flex-col gap-6 p-0">
            <Step number="1" title="Get a setup token" done>
              <p className="m-0 text-sm text-text-muted">
                Sign in to SimpleFIN Bridge, connect your banks there, and create a setup token for
                Spendle.
              </p>
            </Step>

            <Step number="2" title="Paste the token">
              {/* `SYN-R55`: a service holding its number of connections says so and offers no form. */}
              {full ? (
                <Banner
                  title={`All ${String(SIMPLEFIN.limit)} ${SIMPLEFIN.words} connections are in use`}
                  tone="alert"
                >
                  Disconnect a connection that you do not use. Then you can add a new one.
                </Banner>
              ) : (
                <form className="flex flex-col gap-3" onSubmit={submit}>
                  <Field
                    label="Name"
                    htmlFor="connection-name"
                    hint="Optional. If you leave it empty, Spendle uses the name of the bridge."
                  >
                    <input
                      className={inputClass()}
                      id="connection-name"
                      value={name}
                      onChange={(event) => setName(event.target.value)}
                    />
                  </Field>
                  <Field
                    label="Setup token"
                    htmlFor="setup-token"
                    error={refusal !== null && refusal.field === "setup_token" ? refusal.message : null}
                  >
                    <textarea
                      className={inputClass(refusal !== null && refusal.field === "setup_token")}
                      id="setup-token"
                      rows={3}
                      value={token}
                      onChange={(event) => setToken(event.target.value)}
                    />
                  </Field>
                  <div className="flex flex-wrap gap-2">
                    <Button type="submit" disabled={claim.isPending}>
                      Connect
                    </Button>
                    <Link className={LINK_BUTTON} to={CONNECTIONS_PATH}>
                      Cancel
                    </Link>
                  </div>
                </form>
              )}
            </Step>

            <Step number="3" title="Check the connection">
              <p className="m-0 text-sm text-text-muted">
                Spendle makes one call to the bridge to prove that the token works.
              </p>
            </Step>

            <Step number="4" title="Choose accounts">
              <p className="m-0 text-sm text-text-muted">
                You choose which accounts Spendle syncs. Spendle syncs no account until you add it.
              </p>
            </Step>
          </ol>
        </Section>

        <div className="flex min-w-0 flex-col gap-6">
          <Section>
            <h2 className="m-0 text-lg font-semibold">This service</h2>
            {/* `SYN-R06`: this service's own live connections against its own number, and the household's
                own sync hour (`SYN-R21`) — the same two figures the tile and the table stand on. */}
            <div className="mt-4 grid grid-cols-2 gap-4">
              <span className="flex flex-col gap-0.5">
                <span className="text-xs text-text-muted">Connections</span>
                <span className="text-sm tabular-nums">
                  {`${String(live)} of ${String(SIMPLEFIN.limit)} in use`}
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
              Spendle keeps your bank sign-in encrypted and never shows it again.
            </p>
          </Section>
        </div>
      </div>
    </div>
  );
}
