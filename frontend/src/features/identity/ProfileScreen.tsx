/**
 * Settings → Your profile: what a member may change about themselves, and where they are signed in
 * (`IDN-R13`, `IDN-R18`, `IDN-R43`).
 *
 * Three groups. The display name and time zone, which is all a member may change about themselves —
 * their role is not on the screen at all, because `IDN-R13` does not allow it. The password change,
 * which ends every other session (`IDN-R18`). And the sessions, each with the last time it was used,
 * the time it ends and a control to end it; the one in use is named *This device* rather than offered,
 * because signing out is how that one ends (decision 7 of the approved mock sheet, and `IDN-R59`'s own
 * *Sign out* beside the sessions).
 *
 * **The words are section 5.5 of the plain-words amendment's**, which is the approved `sessions.html`
 * redrawn in this pass: *Your profile* for the heading and the rail, *You sign in as …*, *Change
 * password*, *This device* for *You are here*, *Sign out* and *Sign out everywhere else*, and the
 * sentence about how long a session lasts. **The session id column went**, which is defect 5 of
 * section 8: it drew eight characters of an internal identifier, and no member can do anything with it.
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
      <div className="flex flex-col gap-4">
        <h2 className="m-0 text-lg font-semibold">Your profile</h2>
        {/* A failed read is one short banner (section 2 of the plain-words amendment). */}
        <Banner title="Couldn't load your profile." tone="alert" />
        <div>
          <Button onClick={() => void viewer.refetch()}>Try again</Button>
        </div>
      </div>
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
      <h2 className="m-0 text-lg font-semibold">Your profile</h2>
      <p className="m-0 text-sm text-text-muted">
        You sign in as <span className="font-semibold">{me.member.login_name}</span>.
      </p>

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
            hint="Every time you read is shown in this zone."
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
      </Panel>

      <Panel>
        <h3 className="mt-0 mb-4 text-base font-semibold">Change password</h3>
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
        <p className="mt-0 mb-4 text-sm text-text-muted">
          A session ends after 30 days, or after 14 days without use.
        </p>
        <table className="w-full min-w-[36rem] border-collapse text-sm">
          <thead>
            <tr className="text-left text-text-muted">
              <th scope="col" className="border-b border-line p-2">
                Made
              </th>
              <th scope="col" className="border-b border-line p-2">
                Last used
              </th>
              <th scope="col" className="border-b border-line p-2">
                Ends
              </th>
              {/* Section 5.5: the last column carries a control, so its heading is a dash rather than
                  a word. The session's own id had a column of its own until this pass and no longer
                  does — defect 5 of section 8. */}
              <th scope="col" className="border-b border-line p-2">
                —
              </th>
            </tr>
          </thead>
          <tbody>
            {(sessions.data?.sessions ?? []).map((held) => (
              <tr key={held.id}>
                <td className="border-b border-line p-2">{moment(held.created_at, zoneNow)}</td>
                <td className="border-b border-line p-2">{moment(held.last_seen_at, zoneNow)}</td>
                <td className="border-b border-line p-2">{moment(held.expires_at, zoneNow)}</td>
                <td className="border-b border-line p-2">
                  {/* Decision 7 of the mock sheet: the session in use is named, not offered. */}
                  {held.current ? (
                    <span className="font-semibold">This device</span>
                  ) : (
                    <Button variant="quiet" onClick={() => endOne.mutate(held.id)}>
                      Sign out
                    </Button>
                  )}
                </td>
              </tr>
            ))}
            {(sessions.data?.sessions ?? []).length === 0 ? (
              <tr>
                <td className="p-2 text-text-muted" colSpan={4}>
                  No session is signed in.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
        <div className="mt-4 flex flex-wrap gap-3">
          <Button variant="quiet" onClick={() => endOthers.mutate()}>
            Sign out everywhere else
          </Button>
          {/* `IDN-R59`: the page's own *Sign out* beside the sessions, which is the same act as the
              member's menu offers. */}
          <Button variant="quiet" onClick={() => leave.mutate()}>
            Sign out
          </Button>
        </div>
      </Panel>
    </div>
  );
}
