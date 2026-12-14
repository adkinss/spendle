/**
 * Settings → Connections → Add connection → Venmo: the one way a Venmo connection is made.
 *
 * `docs/mocks/phase-24-venmo/add-venmo.html` is the approved drawing, and its decisions are what this
 * file holds: Venmo has **one way in** and no other (`VNM-R01`), so the page holds one panel — its mark,
 * its title, who it is for, its three steps in Venmo's own words for its statements, and a name with
 * **Add** — with no credential field, because a Venmo connection holds none and makes no request to
 * Venmo at all (`SPD-R29`); the act lands on the new connection's Edit page, where its one account is
 * chosen (`SYN-R55`, `VNM-R02`); and when Venmo holds its own five connections the page says so and
 * offers no form (`SYN-R06`).
 *
 * **Why one panel and not two tiles.** The drawing's own decision, as PayPal's page took it: the way is
 * chosen once and never changes (`SYN-R58`), and here there is only one way to choose, so the fields
 * that would ask which one are not drawn at all.
 *
 * **What is not here.** No token, no client ID and no secret: there is nothing for Spendle to check and
 * nothing to reach (`VNM-R01`), which is why this page's only sentence about Venmo is that it gives
 * Spendle no access. The statement itself is taken on the next page — Import statement (`VNM-R12`) —
 * after the account is chosen, because a statement's rows need somewhere to go.
 *
 * The addresses here are built rather than read from `routes.tsx`, because that module mounts this page
 * and a page that imported it back would be a circle — `PayPalPage`'s rule, applied here.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { Link, useNavigate } from "react-router";

import { ImportGlyph } from "../../app/icons";
import { Banner, Button, Field, Section, inputClass } from "../../components/ui/primitives";
import { ApiError } from "../../lib/api/client";
import {
  type MadeConnectionFacts,
  type VenmoNameSubmission,
  addVenmoConnection,
  readConnections,
} from "../../lib/api/connections";
import { Step } from "./Steps";
import { VENMO, liveCountOf } from "./services";

/** The list this page was opened from, which is where the form's way out leads (`SYN-R55`). */
const CONNECTIONS_PATH = "/settings/connections";

/** A link drawn as a press, which is what the drawing's *Cancel* is (the sheet's `a.button`). */
const LINK_BUTTON = "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

/** What the name field says, which is the server's own rule for a name left empty (`SYN-R07`). */
const NAME_HINT = "You can leave this empty. Then Spendle uses the name Venmo.";

export function VenmoPage(): JSX.Element {
  const navigate = useNavigate();
  const client = useQueryClient();
  // `SYN-R06`: the page counts Venmo's own live connections, which is the same read the box makes.
  const connections = useQuery({ queryKey: ["connections"], queryFn: readConnections });
  const [name, setName] = useState("");
  // The refusal the act met, held so it can be printed in the API's own sentence (`SPD-R27`) rather than
  // replaced by one this page wrote: under the field when it names one (`IDN-S05`), and above the panel
  // when it does not — Venmo filling up behind the form is one of those.
  const [refusal, setRefusal] = useState<ApiError | null>(null);

  const held = connections.data?.connections ?? [];
  const live = liveCountOf(held, VENMO.code);
  const full = connections.data !== undefined && live >= VENMO.limit;

  const make = useMutation({
    mutationFn: (submission: VenmoNameSubmission) => addVenmoConnection(submission),
    onSuccess: (made: MadeConnectionFacts) => {
      void client.invalidateQueries();
      // `SYN-R55`, `VNM-R02`: the act lands where the member chooses the connection's one account.
      void navigate(`${CONNECTIONS_PATH}/${made.connection.id}/edit`);
    },
    onError: (error: unknown) => setRefusal(error instanceof ApiError ? error : null),
  });

  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    setRefusal(null);
    // `SYN-R07`, `VNM-R01`: a name alone, and none at all when the member typed none — an empty string
    // would name the connection nothing, so it is left out and the server names it Venmo.
    make.mutate(name === "" ? {} : { name });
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
        <h1 className="m-0 text-2xl font-semibold">Add Venmo</h1>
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
        <h1 className="m-0 text-2xl font-semibold">Add Venmo</h1>
        <p className="mt-1 text-sm text-text-muted">
          Spendle reads your Venmo statements. Spendle does not move money.
        </p>
      </div>

      {/* A refusal that named a field is shown under that field, and nowhere else (`IDN-S05`). */}
      {refusal === null || refusal.field !== null ? null : (
        <Banner title={refusal.message} tone="alert" />
      )}

      <div className="grid min-w-0 gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        {/* `VNM-R01`, `SYN-R55`: Venmo's one way, with its own steps and its own form. */}
        <section
          aria-labelledby="venmo-file-title"
          className="flex min-w-0 flex-col gap-4 rounded-lg border border-line bg-surface p-6"
        >
          <div className="flex items-center gap-3">
            <span className="grid h-9 w-9 place-items-center rounded-md border border-line-strong bg-surface-high text-accent-text">
              <ImportGlyph size={22} />
            </span>
            <h2 className="m-0 text-lg font-semibold" id="venmo-file-title">
              Import Venmo statements
            </h2>
          </div>
          <p className="m-0 text-sm text-text-muted">
            Use this for a personal Venmo account. You download a statement from Venmo. Spendle reads
            the statement.
          </p>
          <ol className="m-0 flex list-none flex-col gap-3 p-0">
            <Step number="1" title="Add the connection">
              <p className="m-0 text-sm text-text-muted">
                Spendle sends nothing to Venmo for this connection.
              </p>
            </Step>
            <Step number="2" title="Select the account">
              <p className="m-0 text-sm text-text-muted">
                Spendle keeps your Venmo balance and its transactions in one wallet account.
              </p>
            </Step>
            <Step number="3" title="Import a statement">
              <p className="m-0 text-sm text-text-muted">
                In Venmo, open Statements and select a month. Then select Download CSV. One file
                contains one month.
              </p>
            </Step>
          </ol>
          {/* The form stands at the bottom of its panel (the sheet's `.way .form { margin-top: auto }`),
              and a service holding its number of connections offers none (`SYN-R55`). */}
          {full ? null : (
            <div className="mt-auto flex flex-col gap-3">
              <form className="flex flex-col gap-3" onSubmit={submit}>
                <Field label="Name" htmlFor="venmo-name" hint={NAME_HINT}>
                  <input
                    className={inputClass()}
                    id="venmo-name"
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                  />
                </Field>
                <div className="flex flex-wrap gap-2">
                  <Button type="submit" disabled={make.isPending}>
                    Add
                  </Button>
                  <Link className={LINK_BUTTON} to={CONNECTIONS_PATH}>
                    Cancel
                  </Link>
                </div>
              </form>
            </div>
          )}
        </section>

        <div className="flex min-w-0 flex-col gap-6">
          <Section>
            <h2 className="m-0 text-lg font-semibold">This service</h2>
            {/* `SYN-R06`: Venmo's own live connections against its own number, and the fact that nothing
                is scheduled (`VNM-R03`) — the same figure the tile stands on. */}
            <div className="mt-4 flex flex-col gap-4">
              <span className="flex flex-col gap-0.5">
                <span className="text-xs text-text-muted">Connections</span>
                <span className="text-sm tabular-nums">
                  {`${String(live)} of ${String(VENMO.limit)} in use`}
                </span>
              </span>
              <span className="flex flex-col gap-0.5">
                <span className="text-xs text-text-muted">Syncs</span>
                <span className="text-sm">Never. You import a statement each month.</span>
              </span>
            </div>
            <p className="mt-4 mb-0 text-xs text-text-muted">
              Venmo gives Spendle no access to your account. A statement is the only source.
            </p>
          </Section>

          {/* `SYN-R55`: the drawing's own panel for the state where Venmo holds its five. */}
          {full ? (
            <Section>
              <h2 className="m-0 text-lg font-semibold">When the service is full</h2>
              <div className="mt-3">
                <Banner
                  title={`All ${String(VENMO.limit)} ${VENMO.words} connections are in use`}
                  tone="alert"
                >
                  Disconnect a connection that you do not use. Then you can add a new one.
                </Banner>
              </div>
            </Section>
          ) : null}
        </div>
      </div>
    </div>
  );
}


