/**
 * Signing in, and the ask of a member who cannot (`IDN-R34`, `IDN-R35`, `IDN-R31`).
 *
 * One refusal answers everything: an unknown login name, a wrong password, a deactivated member and
 * a locked attempt all give the API's one sentence, and the screen shows it as a banner rather than
 * under a field — an error beside a field would name the field, and the requirement is that nothing
 * is named (decision 2 of the approved mock sheet, `IDN-R34`).
 *
 * The reset ask sits on the same screen because that is where a member who cannot get in is: they ask
 * without a session, the ask is recorded for an Owner to answer, and the answer is the identical
 * sentence whether or not the login name exists — which is why this screen never says whether it did.
 */
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router";

import { ApiError } from "../../lib/api/client";
import { askForReset, signIn, type SignInSubmission } from "../../lib/api/identity";
import { landingAfterSignIn } from "../../lib/auth/returnTo";
import { AuthFrame } from "./AuthFrame";
import {
  AuthTitle,
  Banner,
  Button,
  Field,
  Panel,
  inputClass,
} from "../../components/ui/primitives";
import { useViewer } from "./useViewer";

export function SignInScreen(): JSX.Element {
  const navigate = useNavigate();
  const here = useLocation();
  const client = useQueryClient();
  const viewer = useViewer();
  const [credentials, setCredentials] = useState<SignInSubmission>({
    login_name: "",
    password: "",
  });
  const [askingFor, setAskingFor] = useState("");
  const signInNow = useMutation({
    mutationFn: signIn,
    onSuccess: () => {
      // Every answer cached before this sign-in belongs to the browser rather than to the member — the
      // refusal that sent them here included — so none of it is left behind, and the gate's next ask is
      // a fresh one (`IDN-R59`). Then the member goes to the page they asked for, or to the Dashboard
      // (`IDN-R58`).
      client.removeQueries();
      void navigate(landingAfterSignIn(here.search), { replace: true });
    },
  });
  const ask = useMutation({ mutationFn: askForReset });

  const refused = signInNow.error instanceof ApiError ? signInNow.error.message : null;

  // `IDN-R57`: a member who is already signed in is sent on rather than shown the form. Nothing is
  // claimed while `/api/me` has not answered, and nothing is claimed when it failed — the member whose
  // session has ended is exactly who this page is for.
  if (viewer.data !== undefined) {
    return <Navigate to={landingAfterSignIn(here.search)} replace />;
  }

  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    signInNow.mutate(credentials);
  }

  return (
    <AuthFrame>
      <Panel>
        <AuthTitle>Sign in</AuthTitle>

        {refused === null ? null : (
          <div className="mb-6">
            <Banner title={refused} tone="alert" />
          </div>
        )}

        <form className="flex flex-col gap-4" onSubmit={submit}>
          <Field label="Login name" htmlFor="signin-login">
            <input
              className={inputClass()}
              id="signin-login"
              name="login_name"
              type="text"
              value={credentials.login_name}
              onChange={(event) =>
                setCredentials((held) => ({ ...held, login_name: event.target.value }))
              }
            />
          </Field>

          <Field label="Password" htmlFor="signin-password">
            <input
              className={inputClass()}
              id="signin-password"
              name="password"
              type="password"
              value={credentials.password}
              onChange={(event) =>
                setCredentials((held) => ({ ...held, password: event.target.value }))
              }
            />
          </Field>

          <div className="mt-2 flex flex-wrap items-center gap-4">
            <Button type="submit" disabled={signInNow.isPending}>
              Sign in
            </Button>
            <Link className="text-sm text-accent-text" to="#reset-ask">
              I cannot sign in — ask for a reset link
            </Link>
          </div>
        </form>
      </Panel>

      <Panel>
        <h2 className="mt-0 mb-4 text-base font-semibold" id="reset-ask">
          Ask for a reset link
        </h2>
        <div className="flex flex-col gap-4">
          <Field label="Login name" htmlFor="reset-login">
            <input
              className={inputClass()}
              id="reset-login"
              type="text"
              value={askingFor}
              onChange={(event) => setAskingFor(event.target.value)}
            />
          </Field>
          <div>
            <Button
              disabled={ask.isPending}
              onClick={() => ask.mutate(askingFor)}
            >
              Ask for a reset link
            </Button>
          </div>
          {ask.data === undefined ? null : <Banner title="Ask recorded">{ask.data.message}</Banner>}
          {ask.error === null || ask.error === undefined ? null : (
            <Banner title="The ask could not be recorded" tone="alert">
              Spendle could not reach its own API. Try again in a moment.
            </Banner>
          )}
        </div>
      </Panel>

      <p className="text-sm text-text-muted">
        The same words answer an unknown login name, a wrong password and a deactivated member. Five
        failures within fifteen minutes lock that login name, and five from one address lock that
        address, both for fifteen minutes; a locked attempt gives this same message, and the lock
        clears on its own.
      </p>
    </AuthFrame>
  );
}
