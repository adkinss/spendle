/**
 * The three states the shell itself owns, and the two messages it can show instead of a screen.
 *
 * Each is named in words as well as drawn, because a state is never carried by colour alone
 * (`SPD-R34`), and each keeps the shell around it working: a screen that fails does not blank the
 * navigation (`SPD-R27`). The approved drawings are `docs/mocks/phase-00-foundation/states.html`.
 */
import type { JSX } from "react";
import { useRouteError } from "react-router";

import { WarningGlyph } from "./icons";
import { ApiError } from "../lib/api/client";

/** The shell is up and the screen behind it has not answered yet. */
export function RouteLoading(): JSX.Element {
  return (
    <div className="flex flex-col gap-4">
      <span className="sr-only">Loading</span>
      <div className="skeleton h-6 w-48" aria-hidden="true" />
      <div className="skeleton h-3.5 w-88" aria-hidden="true" />
      <div className="grid grid-cols-3 gap-4" aria-hidden="true">
        <div className="skeleton h-24" />
        <div className="skeleton h-24" />
        <div className="skeleton h-24" />
      </div>
      <div className="skeleton h-40" aria-hidden="true" />
    </div>
  );
}

/** What a route says before its own phase builds the screen (`SPD-R25`). */
export function NotBuiltYet({ label }: { label: string }): JSX.Element {
  return (
    <div>
      <h1 className="m-0 text-2xl font-semibold">{label}</h1>
      <p className="mt-1 mb-6 text-sm text-text-muted">
        The shell, the design tokens, both themes, the logo and the navigation exist now.
      </p>
      <div className="rounded-lg border border-dashed border-line-strong p-8 text-center text-text-muted">
        <p className="mt-0 mb-1 font-semibold text-text">This screen is not built yet</p>
        <p className="m-0">
          It is added when the figures behind it exist, and every figure is read from the API. Nothing
          is shown here before then, because no figure may be drawn that does not come from stored
          data.
        </p>
      </div>
    </div>
  );
}

/** A path the application does not know. */
export function NotFound(): JSX.Element {
  return (
    <div>
      <h1 className="m-0 text-2xl font-semibold">Page not found</h1>
      <p className="mt-1 mb-6 text-sm text-text-muted">
        That address is not one of the application's. The navigation still works.
      </p>
    </div>
  );
}

/**
 * A screen that failed. The failure is contained, the shell keeps working, and the words say which
 * failure it was: an API that could not be reached is not the same thing as a screen that broke.
 */
export function RouteError(): JSX.Element {
  const error = useRouteError();
  const api = error instanceof ApiError ? error : null;
  const title =
    api === null
      ? "This screen could not be shown"
      : api.kind === "unreachable"
        ? "Spendle could not reach its own API"
        : "The API refused this request";
  const detail =
    api === null
      ? "Something in the screen failed while it was drawing. Nothing has been changed, and no stored data has been lost."
      : `${api.message} Nothing has been changed and no stored data has been lost, because this was a read that failed, not a write.`;

  return (
    <div className="flex flex-col gap-4" role="alert">
      <div className="flex items-start gap-4 rounded-md border border-alert bg-alert-soft p-4">
        <span className="text-alert" aria-hidden="true">
          <WarningGlyph />
        </span>
        <div>
          <p className="mt-0 mb-1 font-semibold text-alert">{title}</p>
          <p className="m-0 text-sm text-text-muted">{detail}</p>
        </div>
      </div>
      <div className="rounded-lg border border-dashed border-line-strong p-4">
        <p className="mt-0 mb-1 font-semibold">Try again</p>
        <p className="mt-0 mb-4 text-text-muted">
          The screen fills when the API answers again. A screen that fails does not blank the shell,
          and the rest of the navigation keeps working.
        </p>
        <button
          type="button"
          className="rounded-md border border-primary-strong bg-primary-strong px-4 py-2 text-sm font-semibold text-on-primary"
          onClick={() => window.location.reload()}
        >
          Retry
        </button>
      </div>
    </div>
  );
}
