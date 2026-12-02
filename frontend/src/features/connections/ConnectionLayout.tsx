/**
 * One connection, and the two screens under it: Map accounts and Run history.
 *
 * Decision 3 of `docs/mocks/phase-03-simplefin/README.md`: a connection has a second level, with the
 * connection's name carried above it so a screen always says which bank it is about. Choosing what
 * to track and reading what happened are two different jobs, and one long page would serve neither.
 *
 * The name is read from the same list the Connections screen reads (`SYN-R07`), because no route
 * answers one connection by id — so the second level is drawn from the household's own list, and an
 * id nobody holds is said so rather than left as a blank heading. The refusal a Member or a Viewer
 * meets here is the API's (`SYN-R01`), in the same words the list itself is refused with.
 */
import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Outlet, useParams } from "react-router";

import { readConnections } from "../../lib/api/connections";
import { ApiError } from "../../lib/api/client";
import { Banner, Button, Note, Placeholder, SectionNav } from "../../components/ui/primitives";

export function ConnectionLayout(): JSX.Element {
  const { connectionId = "" } = useParams();
  const connections = useQuery({ queryKey: ["connections"], queryFn: readConnections });
  const held = (connections.data?.connections ?? []).find((one) => one.id === connectionId);

  if (connections.isPending) {
    return (
      <div className="flex min-w-0 flex-col gap-4">
        <span className="sr-only">Loading the connection</span>
        <div className="skeleton h-6 w-64" aria-hidden="true" />
      </div>
    );
  }

  if (connections.error instanceof ApiError) {
    return (
      <Banner title="The connection could not be read" tone="alert">
        {connections.error.message}
      </Banner>
    );
  }

  if (held === undefined) {
    return (
      <Placeholder title="No such connection">
        <p>
          This household holds no connection with that id — or the one it held has been abandoned,
          which deletes it rather than marking it (`SYN-R08`).
        </p>
      </Placeholder>
    );
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <SectionNav
        label={held.name}
        sections={[
          { path: `/settings/connections/${held.id}/map-accounts`, label: "Map accounts" },
          { path: `/settings/connections/${held.id}/runs`, label: "Run history" },
        ]}
      />
      <Note>{`Everything here is about ${held.name}.`}</Note>
      <div className="min-w-0">
        <Outlet />
      </div>
      <Button variant="quiet" onClick={() => window.history.back()}>
        Back
      </Button>
    </div>
  );
}
