/**
 * One panel's frame: its heading, the figures it holds, and the four states it can be in.
 *
 * `DSH-R05` makes every panel load and fail on its own, and this is where that is held: the frame is
 * given one panel's query and draws that panel's loading, failing or finished state, so one endpoint
 * being down leaves the other six drawing their figures (`SPD-R27`, `DSH-S06`). The loading state is
 * the shape of what is coming rather than a spinner — the size its figures will take — so the screen
 * cannot jump when the answer arrives (`DSH-R06`); and a panel that waited its ten seconds says the
 * wait it had rather than pretending the endpoint refused it (`DSH-S07`).
 *
 * The two blocks under the figures are `DSH-R12`'s and `DSH-R22`'s: a panel says on itself when its
 * figures are stale, naming the last successful sync, and when they are genuinely incomplete — and it
 * never says anything about an account the viewer may not read, which is a fact about the answer
 * rather than about this markup (`DSH-R11`, `SPD-R12`).
 */
import type { JSX, ReactNode } from "react";

import { PanelGaveUp, type PanelFacts, type PanelName } from "../../lib/api/dashboard";
import { partialWords, staleWords, titleOf } from "./wording";

/** The four states a panel's read can be in, as `useQuery` answers them. */
export type PanelState = {
  isPending: boolean;
  error: unknown;
  data: PanelFacts | undefined;
  refetch: () => void;
};

/** `DSH-R06`: how much room each panel's loading state holds, which is the size its figures take. */
const SKELETON_HEIGHTS: Record<PanelName, string> = {
  income: "h-24",
  spend: "h-24",
  cashflow: "h-24",
  chart: "h-64",
  balance: "h-40",
  bills: "h-56",
  categories: "h-56",
};

export function PanelFrame({
  name,
  monthHasBeenLived,
  state,
  names,
  timeZone,
  count = null,
  children,
}: {
  name: PanelName;
  monthHasBeenLived: boolean;
  state: PanelState;
  names: ReadonlyMap<string, string>;
  timeZone: string;
  count?: ReactNode;
  children: (panel: PanelFacts) => ReactNode;
}): JSX.Element {
  const title = titleOf(name, monthHasBeenLived);

  return (
    <section aria-label={title} className="rounded-lg border border-line bg-surface p-4">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="m-0 text-base font-semibold">{title}</h2>
        <span className="text-xs text-text-muted">{count}</span>
      </div>

      {state.isPending ? <Loading name={name} /> : null}
      {!state.isPending && state.error !== null && state.error !== undefined ? (
        <Failure name={name} error={state.error} again={state.refetch} />
      ) : null}
      {state.data === undefined ? null : (
        <>
          {children(state.data)}
          <ThePanelSays panel={state.data} names={names} timeZone={timeZone} />
        </>
      )}
    </section>
  );
}

/** `DSH-R06`: the panel's own shape, held at the size its figures will take. */
function Loading({ name }: { name: PanelName }): JSX.Element {
  return (
    <div className={SKELETON_HEIGHTS[name]}>
      <span className="sr-only">{`Loading the ${name} panel`}</span>
      <div className="skeleton h-full" aria-hidden="true" />
    </div>
  );
}

/** `DSH-R05`, `DSH-R06`: the panel failed, or gave up waiting — and says which. */
function Failure({
  name,
  error,
  again,
}: {
  name: PanelName;
  error: unknown;
  again: () => void;
}): JSX.Element {
  const gaveUp = error instanceof PanelGaveUp;
  const showed = error instanceof Error ? error.message : null;
  return (
    <div role="alert" className="rounded-md border border-alert bg-alert-soft p-3 text-sm">
      <p className="m-0 font-semibold text-alert">
        {gaveUp ? "Gave up after 10 seconds" : "This panel failed"}
      </p>
      <p className="mt-1 mb-0 text-text-muted">
        {gaveUp
          ? "The panel waited ten seconds and then stopped waiting, so nothing is half-drawn: a panel that has not answered has no figure, and this one says so rather than drawing a nought."
          : `This panel's figures could not be read. Nothing was changed, and no figure is being guessed. The other panels are unaffected: each reads its own route.`}
      </p>
      {showed === null ? null : <p className="mt-1 mb-0 text-xs text-text-muted">{showed}</p>}
      <button
        type="button"
        onClick={again}
        className="mt-2 rounded-md border border-line-strong px-3 py-1 text-xs font-semibold"
      >
        {`Try the ${name} panel again`}
      </button>
    </div>
  );
}

/** `DSH-R12`, `DSH-R22`: what a panel says about its own figures, on itself and nowhere else. */
function ThePanelSays({
  panel,
  names,
  timeZone,
}: {
  panel: PanelFacts;
  names: ReadonlyMap<string, string>;
  timeZone: string;
}): JSX.Element | null {
  const stale = staleWords(panel, timeZone);
  const incomplete = partialWords(panel, names, timeZone);
  if (stale === null && incomplete.length === 0) {
    return null;
  }
  return (
    <div className="mt-3 flex flex-col gap-1 rounded-md border border-line-strong bg-surface-high p-3 text-xs text-text">
      {stale === null ? null : (
        <p className="m-0">
          <strong>Stale.</strong> {stale}
        </p>
      )}
      {incomplete.map((said) => (
        <p className="m-0" key={said}>
          <strong>Incomplete.</strong> {said}
        </p>
      ))}
    </div>
  );
}
