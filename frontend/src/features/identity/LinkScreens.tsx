/**
 * The receiving side of a link: joining a household, and setting a new password.
 *
 * Both are the same shape — a page the link answers, then one form — and both end in the same place
 * when the link does not work: the one page `IDN-R24` and `IDN-R30` require, word for word, whatever
 * it was that went wrong. The screen never says which of the four causes it met, because saying so
 * would say whether the token ever existed.
 *
 * Neither form carries the session's token: there is no session yet, and the form that answers is the
 * one that makes one (`IDN-R41`).
 */
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { useNavigate, useParams } from "react-router";

import { ApiError } from "../../lib/api/client";
import {
  acceptInvitation,
  readInviteLink,
  readResetLink,
  setPasswordFromReset,
  type JoinSubmission,
} from "../../lib/api/identity";
import { AuthFrame } from "./AuthFrame";
import {
  AuthTitle,
  Banner,
  Button,
  Field,
  Note,
  Panel,
  inputClass,
} from "../../components/ui/primitives";
import { SETUP_LANDING } from "./routes";

/** The one page a link that is unknown, expired, revoked or already used answers with (`IDN-R24`). */
export function LinkRefused({ message }: { message: string }): JSX.Element {
  const navigate = useNavigate();
  return (
    <AuthFrame>
      <Panel>
        <AuthTitle>This link cannot be used</AuthTitle>
        <Banner title={message} tone="alert">
          Ask an Owner of the household for a new one.
        </Banner>
        <div className="mt-6">
          <Button onClick={() => void navigate("/sign-in")}>Go to sign-in</Button>
        </div>
      </Panel>
      <Note>
        The same page, word for word, for a token that is unknown, expired, revoked or already used.
        Nothing here says which of the four it was, or whether the token ever existed.
      </Note>
    </AuthFrame>
  );
}

function Loading(): JSX.Element {
  return (
    <AuthFrame>
      <Panel>
        <span className="sr-only">Loading</span>
        <div className="skeleton h-6 w-48" aria-hidden="true" />
      </Panel>
    </AuthFrame>
  );
}

/** A field's own refusal, which is what a form is for (`IDN-S05` to `S07`, `IDN-S20`). */
function errorFor(error: unknown, field: string): string | null {
  return error instanceof ApiError && error.field === field ? error.message : null;
}

export function JoinScreen(): JSX.Element {
  const navigate = useNavigate();
  const { inviteToken = "" } = useParams();
  const page = useQuery({
    queryKey: ["invite-link", inviteToken],
    queryFn: () => readInviteLink(inviteToken),
  });
  const [fields, setFields] = useState<JoinSubmission>({
    display_name: "",
    login_name: "",
    password: "",
  });
  const join = useMutation({
    mutationFn: () => acceptInvitation(inviteToken, fields),
    onSuccess: () => {
      void navigate(SETUP_LANDING);
    },
  });

  if (page.isPending) {
    return <Loading />;
  }
  if (page.error instanceof ApiError) {
    return <LinkRefused message={page.error.message} />;
  }
  const invitation = page.data;
  if (invitation === undefined) {
    return <LinkRefused message="This link cannot be used." />;
  }

  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    join.mutate();
  }

  return (
    <AuthFrame>
      <Panel>
        <AuthTitle>Join the {invitation.household_name} household</AuthTitle>
        <p className="mb-6 text-sm text-text-muted">
          You were invited as a {invitation.role === "VIEWER" ? "Viewer" : "Member"}. Choose how you
          sign in.
        </p>

        {join.error instanceof ApiError && join.error.field === null ? (
          <div className="mb-6">
            <Banner title={join.error.message} tone="alert" />
          </div>
        ) : null}

        <form className="flex flex-col gap-4" onSubmit={submit}>
          <Field
            label="Display name"
            htmlFor="accept-display"
            error={errorFor(join.error, "display_name")}
          >
            <input
              className={inputClass(errorFor(join.error, "display_name") !== null)}
              id="accept-display"
              type="text"
              value={fields.display_name}
              onChange={(event) =>
                setFields((held) => ({ ...held, display_name: event.target.value }))
              }
            />
          </Field>

          <Field
            label="Login name"
            htmlFor="accept-login"
            hint="3 to 64 characters, using letters, digits, dot, dash or underscore. Not an email address."
            error={errorFor(join.error, "login_name")}
          >
            <input
              className={inputClass(errorFor(join.error, "login_name") !== null)}
              id="accept-login"
              type="text"
              value={fields.login_name}
              onChange={(event) =>
                setFields((held) => ({ ...held, login_name: event.target.value }))
              }
            />
          </Field>

          <Field
            label="Password"
            htmlFor="accept-password"
            hint="12 to 128 characters, and not your name."
            error={errorFor(join.error, "password")}
          >
            <input
              className={inputClass(errorFor(join.error, "password") !== null)}
              id="accept-password"
              type="password"
              value={fields.password}
              onChange={(event) => setFields((held) => ({ ...held, password: event.target.value }))}
            />
          </Field>

          <div className="mt-2">
            <Button type="submit" disabled={join.isPending}>
              Join the household
            </Button>
          </div>
        </form>
      </Panel>

      <Note>
        Joining creates your account with the invitation's role and signs you in, in a single
        transaction. If a login name is already taken in this household, the form says so here and
        nothing is created.
      </Note>
    </AuthFrame>
  );
}

export function NewPasswordScreen(): JSX.Element {
  const navigate = useNavigate();
  const { resetToken = "" } = useParams();
  const page = useQuery({
    queryKey: ["reset-link", resetToken],
    queryFn: () => readResetLink(resetToken),
  });
  const [chosen, setChosen] = useState({ password: "", repeated: "" });
  const set = useMutation({
    mutationFn: () => setPasswordFromReset(resetToken, chosen.password),
    onSuccess: () => {
      void navigate(SETUP_LANDING);
    },
  });

  if (page.isPending) {
    return <Loading />;
  }
  if (page.error instanceof ApiError) {
    return <LinkRefused message={page.error.message} />;
  }
  const reset = page.data;
  if (reset === undefined) {
    return <LinkRefused message="This link cannot be used." />;
  }

  // A form that asks for the password twice has one rule of its own: the two have to agree. That
  // rule exists only here, so the words are the screen's, and the form says it before asking the API.
  const differ = chosen.repeated !== "" && chosen.password !== chosen.repeated;

  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    if (!differ) {
      set.mutate();
    }
  }

  return (
    <AuthFrame>
      <Panel>
        <AuthTitle>Choose a new password</AuthTitle>
        <p className="mb-6 text-sm text-text-muted">
          For {reset.display_name} in the {reset.household_name} household.
        </p>

        {set.error instanceof ApiError && set.error.field === null ? (
          <div className="mb-6">
            <Banner title={set.error.message} tone="alert" />
          </div>
        ) : null}

        <form className="flex flex-col gap-4" onSubmit={submit}>
          <Field
            label="New password"
            htmlFor="reset-password"
            hint="12 to 128 characters, and not your login or display name."
            error={errorFor(set.error, "new_password")}
          >
            <input
              className={inputClass(errorFor(set.error, "new_password") !== null)}
              id="reset-password"
              type="password"
              value={chosen.password}
              onChange={(event) =>
                setChosen((held) => ({ ...held, password: event.target.value }))
              }
            />
          </Field>

          <Field
            label="Repeat the new password"
            htmlFor="reset-confirm"
            error={differ ? "The two passwords are not the same." : null}
          >
            <input
              className={inputClass(differ)}
              id="reset-confirm"
              type="password"
              value={chosen.repeated}
              onChange={(event) =>
                setChosen((held) => ({ ...held, repeated: event.target.value }))
              }
            />
          </Field>

          <div className="mt-2">
            <Button type="submit" disabled={set.isPending}>
              Set the password and sign in
            </Button>
          </div>
        </form>
      </Panel>

      <Note>
        Setting it ends every session of this member, on every browser, and signs them in here. The
        link works once and expires an hour after it was created.
      </Note>
    </AuthFrame>
  );
}
