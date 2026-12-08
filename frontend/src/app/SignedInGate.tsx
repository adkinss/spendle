/**
 * The gate in front of the shell (`IDN-R54` to `IDN-R58`).
 *
 * One question decides what the member sees: who is signed in? It is asked once, before any screen of
 * the shell is drawn, and its four possible answers are told apart rather than blurred:
 *
 * - **`200`** — a member. The shell and the page that was asked for are drawn.
 * - **`401`** — no live session. The sign-in page is drawn in place of the page that was asked for,
 *   and that page is remembered in the address so that signing in returns the member to it
 *   (`IDN-R58`).
 * - **`409 setup_required`** — the instance has no household yet (`IDN-R01`). The setup page is drawn,
 *   because there is no member to sign in before one exists (`IDN-R55`).
 * - **anything else** — the question was not answered. A restart, a dropped connection, a `502` and a
 *   body that cannot be read all land here, and none of them is a sign-out. The gate asks again on its
 *   own at the intervals `IDN-R56` fixes, says that it is trying, and — when the attempts are spent —
 *   names the failure and offers to try again. **It never offers to sign in**: nothing here knows that
 *   the member is signed out, and a restart does not end a session, because the session is a row in the
 *   database and the browser still holds the cookie that names it.
 *
 * The states a member sees while the answer is on its way are drawn in the frame of the screens before
 * sign-in rather than inside the shell, because the shell is exactly what the answer has not yet
 * permitted (`SPD-R25`). The drawing is `docs/mocks/phase-12-not-signed-in/`.
 */
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState, type JSX, type ReactNode } from "react";
import { Navigate, useLocation } from "react-router";

import { ApiError } from "../lib/api/client";
import { readMe } from "../lib/api/identity";
import { isSignedOut, THE_VIEWER_KEY } from "../lib/auth/refusals";
import { signInHref } from "../lib/auth/returnTo";
import { Banner, Button, Note, Panel } from "../components/ui/primitives";
import { AuthFrame } from "../features/identity/AuthFrame";

/**
 * `IDN-R56`: how long the gate waits before asking again, and how many times it asks.
 *
 * The five delays are the specification's own — 1, 2, 4, 8 and 15 seconds after the previous attempt,
 * about half a minute in all — and they are a rule rather than a constant of this component, because
 * `000-vision.md` section 7 says a threshold no child specification sets may not be chosen silently.
 * `SignedInGate.test.tsx` holds both numbers to the rule.
 */
export const RETRY_DELAYS_MS = [1000, 2000, 4000, 8000, 15000] as const;
export const RETRY_ATTEMPTS = RETRY_DELAYS_MS.length;

/** `IDN-R55`: where a request goes while the instance has no household. */
const SETUP = "/setup";

/** Whether this refusal is the instance having no household rather than a member having no session. */
function isNoHousehold(error: unknown): boolean {
  return error instanceof ApiError && error.status === 409 && error.code === "setup_required";
}

export function SignedInGate({ children }: { children: ReactNode }): JSX.Element {
  const here = useLocation();
  const viewer = useQuery({ queryKey: THE_VIEWER_KEY, queryFn: readMe, retry: false, staleTime: 0 });
  const [retries, setRetries] = useState(0);
  const { refetch } = viewer;

  // A failure that is not an answer about identity: the gap `IDN-R56` is about.
  const unanswered = viewer.isError && !isSignedOut(viewer.error) && !isNoHousehold(viewer.error);
  const waiting = RETRY_DELAYS_MS[retries] ?? 0;
  const stillTrying = unanswered && retries < RETRY_ATTEMPTS;

  useEffect(() => {
    if (!stillTrying) {
      return;
    }
    const timer = setTimeout(() => {
      setRetries((was) => was + 1);
      void refetch();
    }, waiting);
    return () => clearTimeout(timer);
  }, [stillTrying, waiting, refetch]);

  if (isSignedOut(viewer.error)) {
    return <Navigate to={signInHref(`${here.pathname}${here.search}${here.hash}`)} replace />;
  }
  if (isNoHousehold(viewer.error)) {
    return <Navigate to={SETUP} replace />;
  }
  if (viewer.data !== undefined) {
    return <>{children}</>;
  }

  const askAgain = (): void => {
    setRetries(0);
    void refetch();
  };

  if (unanswered) {
    return stillTrying ? (
      <StillTrying attempt={retries + 1} seconds={Math.round(waiting / 1000)} onTry={askAgain} />
    ) : (
      <CouldNotReach onTry={askAgain} />
    );
  }
  return <Checking />;
}

/** The moment between asking and being answered. Named in words, never a spinner alone (`SPD-R37`). */
function Checking(): JSX.Element {
  return (
    <AuthFrame>
      <Panel>
        <h1 className="mt-0 mb-2 text-2xl font-semibold">Checking your sign-in</h1>
        <Note>
          Spendle is asking the API who this browser is signed in as. The answer decides what you see
          next.
        </Note>
        <div className="mt-4 flex flex-col gap-2" aria-hidden="true">
          <div className="skeleton h-3.5 w-36" />
          <div className="skeleton h-9" />
          <div className="skeleton h-3.5 w-28" />
          <div className="skeleton h-9" />
        </div>
      </Panel>
    </AuthFrame>
  );
}

/** The API has not answered yet, and the gate is asking again on its own (`IDN-R56`). */
function StillTrying({
  attempt,
  seconds,
  onTry,
}: {
  attempt: number;
  seconds: number;
  onTry: () => void;
}): JSX.Element {
  return (
    <AuthFrame>
      <Panel>
        <h1 className="mt-0 mb-2 text-2xl font-semibold">Checking your sign-in</h1>
        <Note>Spendle is asking the API who this browser is signed in as.</Note>
        <div className="mt-4">
          <Banner title="Spendle is not answering yet">
            The API has not answered, so Spendle does not know who you are signed in as. Nothing has
            been changed and no stored data has been lost.
          </Banner>
        </div>
        <p className="mt-4 mb-0 rounded-md border border-line bg-surface-high px-3 py-2 text-sm text-text-muted">
          {`Trying again on its own — attempt ${attempt} of ${RETRY_ATTEMPTS}, next try in ${seconds} second${
            seconds === 1 ? "" : "s"
          }.`}
        </p>
        <div className="mt-4">
          <Button variant="quiet" onClick={onTry}>
            Try again now
          </Button>
        </div>
      </Panel>
    </AuthFrame>
  );
}

/** The attempts are spent. The failure is named, the way to try again is beside it, and that is all. */
function CouldNotReach({ onTry }: { onTry: () => void }): JSX.Element {
  return (
    <AuthFrame>
      <Panel>
        <h1 className="mt-0 mb-2 text-2xl font-semibold">Checking your sign-in</h1>
        <div className="mt-4">
          <Banner title="Spendle could not reach its own API" tone="alert">
            The page is here, but the API has not answered after several tries, so Spendle does not
            know who you are signed in as. Nothing has been changed and no stored data has been lost.
          </Banner>
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Button onClick={onTry}>Try again</Button>
          <Note>The page you asked for is where you will land once the API answers.</Note>
        </div>
      </Panel>
    </AuthFrame>
  );
}
