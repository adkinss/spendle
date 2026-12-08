/**
 * Settings → Profile & sessions: what a member may change about themselves, and where they are signed
 * in (`IDN-R13`, `IDN-R18`, `IDN-R43`).
 *
 * Three groups. The display name and time zone, which is all a member may change about themselves —
 * their role is not on the screen at all, because `IDN-R13` does not allow it. The password change,
 * which ends every other session (`IDN-R18`). And the sessions, each with the last time it was used,
 * the time it ends and a control to end it; the one in use is named "You are here" rather than
 * offered, because signing out is how that one ends (decision 7 of the approved mock sheet).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";

import { ApiError } from "../../lib/api/client";
import {
  changePassword,
  changeProfile,
  endOtherSessions,
  endOwnSession,
  readOwnSessions,
} from "../../lib/api/identity";
import { Banner, Button, Field, Note, Panel, inputClass } from "../../components/ui/primitives";
import { moment } from "./wording";
import { useSignOut } from "./useSignOut";
import { useViewer, zoneOf } from "./useViewer";
import { zoneNames } from "../../lib/zoneNames";

const OWN_ZONE = "__household__";

export function ProfileScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  const sessions = useQuery({ queryKey: ["me", "sessions"], queryFn: readOwnSessions });
  const [name, setName] = useState<string | null>(null);
  const [zone, setZone] = useState<string | null>(null);
  const [passwords, setPasswords] = useState({ current: "", next: "" });

  const afterWriting = (): void => {
    void client.invalidateQueries();
  };
  const saveProfile = useMutation({
    mutationFn: () =>
      changeProfile({
        display_name: name ?? viewer.data?.member.display_name ?? "",
        time_zone: zone === OWN_ZONE ? null : zone,
      }),
    onSuccess: afterWriting,
  });
  const savePassword = useMutation({
    mutationFn: () =>
      changePassword({ current_password: passwords.current, new_password: passwords.next }),
    onSuccess: () => {
      setPasswords({ current: "", next: "" });
      afterWriting();
    },
  });
  const endOne = useMutation({
    mutationFn: (id: string) => endOwnSession(id),
    onSuccess: afterWriting,
  });
  const endOthers = useMutation({ mutationFn: () => endOtherSessions(), onSuccess: afterWriting });
  // `IDN-R59`: the same way out the member's own menu offers, so the two cannot behave differently.
  const leave = useSignOut();

  if (viewer.isPending) {
    return (
      <Panel>
        <span className="sr-only">Loading your profile</span>
        <div className="skeleton h-32" aria-hidden="true" />
      </Panel>
    );
  }
  const me = viewer.data;
  if (me === undefined) {
    return (
      <Banner title="Your profile could not be shown" tone="alert">
        {viewer.error instanceof ApiError ? viewer.error.message : "The API did not answer."}
      </Banner>
    );
  }
  const zoneNow = zoneOf(me);
  const shown = {
    name: name ?? me.member.display_name,
    zone: zone ?? me.time_zone,
  };
  const refusal =
    (saveProfile.error instanceof ApiError ? saveProfile.error.message : null) ??
    (savePassword.error instanceof ApiError ? savePassword.error.message : null) ??
    (endOne.error instanceof ApiError ? endOne.error.message : null) ??
    (endOthers.error instanceof ApiError ? endOthers.error.message : null);

  function save(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    saveProfile.mutate();
  }

  function changeThePassword(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    savePassword.mutate();
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <h2 className="m-0 text-lg font-semibold">Profile &amp; sessions</h2>

      {refusal === null ? null : <Banner title={refusal} tone="alert" />}
      {savePassword.isSuccess ? (
        <Banner title="Your password has been changed">
          Every other session of yours has ended. This one is still signed in.
        </Banner>
      ) : null}

      <Panel>
        <h3 className="mt-0 mb-4 text-base font-semibold">Your details</h3>
        <form className="flex flex-col gap-4" onSubmit={save}>
          <Field label="Display name" htmlFor="profile-name">
            <input
              className={inputClass()}
              id="profile-name"
              type="text"
              value={shown.name}
              onChange={(event) => setName(event.target.value)}
            />
          </Field>

          <Field
            label="Time zone"
            htmlFor="profile-zone"
            hint="Your own zone. Every time you read is shown in it."
          >
            <select
              className={inputClass()}
              id="profile-zone"
              value={shown.zone}
              onChange={(event) => setZone(event.target.value)}
            >
              <option value={OWN_ZONE}>The household's zone ({me.household.time_zone})</option>
              {zoneNames(me.household.time_zone).map((each) => (
                <option key={each} value={each}>
                  {each}
                </option>
              ))}
            </select>
          </Field>

          <div>
            <Button type="submit" disabled={saveProfile.isPending}>
              Save my details
            </Button>
          </div>
        </form>
        <Note>
          A member may change their display name, their time zone and their password, and nothing else
          about themselves — their role and their login name are not theirs to change.
        </Note>
      </Panel>

      <Panel>
        <h3 className="mt-0 mb-4 text-base font-semibold">Change your password</h3>
        <form className="flex flex-col gap-4" onSubmit={changeThePassword}>
          <Field label="Current password" htmlFor="password-current">
            <input
              className={inputClass()}
              id="password-current"
              type="password"
              value={passwords.current}
              onChange={(event) =>
                setPasswords((held) => ({ ...held, current: event.target.value }))
              }
            />
          </Field>
          <Field
            label="New password"
            htmlFor="password-next"
            hint="12 to 128 characters, and not your login or display name."
          >
            <input
              className={inputClass()}
              id="password-next"
              type="password"
              value={passwords.next}
              onChange={(event) => setPasswords((held) => ({ ...held, next: event.target.value }))}
            />
          </Field>
          <div>
            <Button type="submit" disabled={savePassword.isPending}>
              Change my password
            </Button>
          </div>
        </form>
        <Note>
          Changing your password ends every other session of yours, on every browser. The session you
          are using carries on.
        </Note>
      </Panel>

      <Panel className="min-w-0">
        <h3 className="mt-0 mb-4 text-base font-semibold">Where you are signed in</h3>
        <table className="w-full min-w-[36rem] border-collapse text-sm">
          <thead>
            <tr className="text-left text-text-muted">
              <th scope="col" className="border-b border-line p-2">
                Session
              </th>
              <th scope="col" className="border-b border-line p-2">
                Made
              </th>
              <th scope="col" className="border-b border-line p-2">
                Last used
              </th>
              <th scope="col" className="border-b border-line p-2">
                Ends
              </th>
              <th scope="col" className="border-b border-line p-2">
                This one
              </th>
            </tr>
          </thead>
          <tbody>
            {(sessions.data?.sessions ?? []).map((held) => (
              <tr key={held.id}>
                <td className="border-b border-line p-2 font-mono text-xs">{held.id.slice(0, 8)}</td>
                <td className="border-b border-line p-2">{moment(held.created_at, zoneNow)}</td>
                <td className="border-b border-line p-2">{moment(held.last_seen_at, zoneNow)}</td>
                <td className="border-b border-line p-2">{moment(held.expires_at, zoneNow)}</td>
                <td className="border-b border-line p-2">
                  {/* Decision 7 of the mock sheet: the session in use is named, not offered. */}
                  {held.current ? (
                    <span className="font-semibold">You are here</span>
                  ) : (
                    <Button variant="quiet" onClick={() => endOne.mutate(held.id)}>
                      End this session
                    </Button>
                  )}
                </td>
              </tr>
            ))}
            {(sessions.data?.sessions ?? []).length === 0 ? (
              <tr>
                <td className="p-2 text-text-muted" colSpan={5}>
                  No session is signed in.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
        <div className="mt-4 flex flex-wrap gap-3">
          <Button variant="quiet" onClick={() => endOthers.mutate()}>
            End every other session
          </Button>
          <Button variant="quiet" onClick={() => leave.mutate()}>
            Sign out
          </Button>
        </div>
      </Panel>
    </div>
  );
}
