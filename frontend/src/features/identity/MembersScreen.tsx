/**
 * Settings → Members: the household's people, and the four things an active Owner does about them.
 *
 * What the screen shows is what the API says, and nothing it does not: the member list with every
 * status in words (`IDN-R47`), the invitations with the state each stands in now (`IDN-R22`), and the
 * reset requests nobody has answered (`IDN-R31`). A role change, a reactivation and a reset link are
 * the Owner's acts of `IDN-R09`, `IDN-R46` and `IDN-R27`; a refusal is shown as the API's own
 * sentence, because each one means something different and only the API knows which.
 *
 * **The two acts that take an access away ask before they are sent** (`IDN-R60`, added 2026-12-12).
 * *Deactivate* and *Revoke* send nothing themselves: each opens the confirmation drawn in
 * `docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-settings.html`, which names what would
 * go — the member, with `IDN-R47`'s promise that their records stay; the invitation, by the facts the
 * API keeps about one (`IDN-R20`) — and the act goes only on the confirmation's own press. A cancelled
 * confirmation sends nothing. The refusal of each is read **inside** the confirmation that asked for
 * the act, rather than in the page's banner, because that is where the act was asked (decision 4 of
 * `docs/amendments/000-vision-an-act-that-removes-asks-first.md`). **The two session acts keep their
 * one press and no dialog**, which is the user's answer of 2026-12-12 — *"Signing a session out does
 * NOT count as removal."* — and `IDN-R60`'s own last sentence.
 *
 * **The words are section 5.4 of the plain-words amendment's**, which is the approved `members.html`
 * redrawn in this pass: *Reset password* in place of *Reset link*, *Role* and *Create invite link*,
 * *Password reset requests*, and an invitation standing in a state a member reads — *waiting*,
 * *accepted*, *revoked*, *expired* — rather than the API's own `PENDING` (defect 3 of section 8).
 * A `DEACTIVATED` member carries the pill alone, because the pill is the word *Deactivated* and two
 * of them on one row said the same thing twice; an `ACTIVE` one keeps its word, which is what
 * `IDN-S46` asks the two rows to be told apart by.
 *
 * A one-time link — an invitation's or a reset's — is shown exactly where it lands, with its expiry
 * and a control that copies it. It is never asked for a second time, because the API answers with the
 * token once and keeps only a hash (`IDN-R19`, `IDN-R20`, `IDN-R27`).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";

import { ApiError } from "../../lib/api/client";
import {
  changeMemberRole,
  createInvitation,
  createResetLink,
  deactivateMember,
  fulfilResetRequest,
  reactivateMember,
  readInvitations,
  readMembers,
  readResetRequests,
  revokeInvitation,
  type InvitationFacts,
  type MadeInvitationFacts,
  type MadeResetFacts,
  type MemberFacts,
  type Role,
} from "../../lib/api/identity";
import {
  Banner,
  Button,
  Field,
  Note,
  Panel,
  Pill,
  inputClass,
} from "../../components/ui/primitives";
import { ConfirmDialog } from "../accounts/ConfirmDialog";
import { INVITATION_STATE_WORDS, ROLE_WORDS, STATUS_WORDS, moment } from "./wording";
import { useViewer, zoneOf } from "./useViewer";

const ROLES: Role[] = ["OWNER", "MEMBER", "VIEWER"];

/** The refusal a screen shows, in the API's own words. */
function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
}

/** The name a confirmation's own control speaks, which is the first word of a display name. */
function firstNameOf(displayName: string): string {
  return displayName.split(" ")[0] ?? displayName;
}

/** The address inside a link, which is what a member copies by hand (`IDN-R19`). */
function linkAddress(kind: "invite" | "reset", token: string): string {
  return new URL(`/${kind}/${token}`, window.location.origin).href;
}

/** One one-time link, with its expiry and the control that copies it. */
function OneTimeLink({
  kind,
  title,
  token,
  expiresAt,
  timeZone,
}: {
  kind: "invite" | "reset";
  title: string;
  token: string;
  expiresAt: string;
  timeZone: string;
}): JSX.Element {
  const address = linkAddress(kind, token);
  return (
    <div className="rounded-md border border-line-strong bg-surface-high p-4">
      <p className="mt-0 mb-1 font-semibold">{title}</p>
      <Note>
        Copy it now — Spendle can&rsquo;t show it again. It stops working after{" "}
        {moment(expiresAt, timeZone)}.
      </Note>
      <p className="mt-2 mb-2 font-mono text-sm break-all">{address}</p>
      <Button
        variant="quiet"
        onClick={() => {
          void navigator.clipboard?.writeText(address);
        }}
      >
        Copy the link
      </Button>
    </div>
  );
}

export function MembersScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  const [inviteRole, setInviteRole] = useState<Role>("MEMBER");
  const members = useQuery({ queryKey: ["members"], queryFn: readMembers });
  const invitations = useQuery({ queryKey: ["invites"], queryFn: readInvitations });
  const requests = useQuery({ queryKey: ["reset-requests"], queryFn: readResetRequests });
  const [madeInvite, setMadeInvite] = useState<MadeInvitationFacts | null>(null);
  const [madeReset, setMadeReset] = useState<MadeResetFacts | null>(null);
  // `IDN-R60`: the member a *Deactivate* would take away, and the invitation a *Revoke* would stop,
  // each held while its confirmation is open — because the press that offers the act sends nothing.
  const [deactivating, setDeactivating] = useState<MemberFacts | null>(null);
  const [revoking, setRevoking] = useState<InvitationFacts | null>(null);

  const afterWriting = (): void => {
    void client.invalidateQueries();
  };
  const invite = useMutation({
    mutationFn: () => createInvitation(inviteRole),
    onSuccess: (made) => {
      setMadeInvite(made);
      afterWriting();
    },
  });
  const changeRole = useMutation({
    mutationFn: (each: { id: string; role: Role }) => changeMemberRole(each.id, each.role),
    onSuccess: afterWriting,
  });
  const deactivate = useMutation({
    mutationFn: (id: string) => deactivateMember(id),
    onSuccess: () => {
      // The member is deactivated, so the confirmation has nothing left to ask about. A refusal is not
      // this: it keeps the dialog open, and the dialog reads it from this mutation's own error.
      setDeactivating(null);
      afterWriting();
    },
  });
  const reactivate = useMutation({
    mutationFn: (id: string) => reactivateMember(id),
    onSuccess: afterWriting,
  });
  const makeResetLink = useMutation({
    mutationFn: (id: string) => createResetLink(id),
    onSuccess: (made) => {
      setMadeReset(made);
      afterWriting();
    },
  });
  const answerRequest = useMutation({
    mutationFn: (requestId: string) => fulfilResetRequest(requestId),
    onSuccess: (made) => {
      setMadeReset(made);
      afterWriting();
    },
  });
  const revoke = useMutation({
    mutationFn: (id: string) => revokeInvitation(id),
    onSuccess: () => {
      // The link is revoked, so the confirmation has nothing left to ask about.
      setRevoking(null);
      afterWriting();
    },
  });

  if (members.isPending) {
    return (
      <Panel>
        <span className="sr-only">Loading the member list</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Panel>
    );
  }

  // `IDN-R11`, `IDN-R53`: membership is an active Owner's, and a Member or a Viewer is refused by
  // role. The words are the API's, because the refusal names the role that may not act (`IDN-R50`).
  // The two acts of `IDN-R60` are deliberately not here: each is refused inside the confirmation that
  // asked for it, so a member reads which rule stopped the act without losing what they had done.
  const refusal =
    refusalOf(members.error) ??
    refusalOf(invitations.error) ??
    refusalOf(requests.error) ??
    refusalOf(invite.error) ??
    refusalOf(changeRole.error) ??
    refusalOf(reactivate.error) ??
    refusalOf(makeResetLink.error) ??
    refusalOf(answerRequest.error);

  const held: MemberFacts[] = members.data?.members ?? [];
  const zone = zoneOf(viewer.data);
  // A refusal and a one-time link are built here rather than inline, because a narrowing of a null-
  // capable value does not survive into JSX children.
  const refused = refusal === null ? null : <Banner title={refusal} tone="alert" />;
  const madeInviteLink =
    madeInvite === null ? null : (
      <OneTimeLink
        kind="invite"
        title="Invitation link"
        token={madeInvite.token}
        expiresAt={madeInvite.invitation.expires_at}
        timeZone={zone}
      />
    );
  const madeResetLink =
    madeReset === null ? null : (
      <OneTimeLink
        kind="reset"
        title="Password reset link"
        token={madeReset.token}
        expiresAt={madeReset.reset.expires_at}
        timeZone={zone}
      />
    );

  function submitInvitation(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    invite.mutate();
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <h2 className="m-0 text-lg font-semibold">Members</h2>
      <p className="m-0 text-sm text-text-muted">
        Who can use this household and what each of them can do.
      </p>

      {refused}
      {madeInviteLink}
      {madeResetLink}

      <Panel className="min-w-0">
        <table className="w-full min-w-[40rem] border-collapse text-sm">
          <caption className="mb-2 text-left text-xs font-semibold uppercase tracking-wide text-text-muted">
            Members
          </caption>
          <thead>
            <tr className="text-left text-text-muted">
              <th scope="col" className="border-b border-line p-2">
                Member
              </th>
              <th scope="col" className="border-b border-line p-2">
                Role
              </th>
              <th scope="col" className="border-b border-line p-2">
                Status
              </th>
              {/* Section 5.4: the heading goes, because the row's own buttons say what they do. */}
              <th scope="col" className="border-b border-line p-2" />
            </tr>
          </thead>
          <tbody>
            {held.map((member) => (
              <tr key={member.id}>
                <td className="border-b border-line p-2">
                  <span className="font-semibold">{member.display_name}</span>{" "}
                  <span className="text-text-muted">({member.login_name})</span>
                </td>
                <td className="border-b border-line p-2">
                  <label className="sr-only" htmlFor={`role-${member.id}`}>
                    Role of {member.display_name}
                  </label>
                  <select
                    className={inputClass()}
                    id={`role-${member.id}`}
                    value={member.role}
                    onChange={(event) =>
                      changeRole.mutate({ id: member.id, role: event.target.value as Role })
                    }
                  >
                    {ROLES.map((role) => (
                      <option key={role} value={role}>
                        {ROLE_WORDS[role]}
                      </option>
                    ))}
                  </select>
                </td>
                {/* `IDN-R47`, `IDN-S46`: the status is read, so the two rows are told apart by text.
                    A deactivated row carries the pill alone — the pill is the word — while an active
                    one keeps its word, because *Active* is the only thing that row says about status. */}
                <td className="border-b border-line p-2">
                  {member.status === "ACTIVE" ? (
                    <span>{STATUS_WORDS[member.status]}</span>
                  ) : (
                    <Pill>Deactivated</Pill>
                  )}
                </td>
                <td className="border-b border-line p-2">
                  <div className="flex flex-wrap gap-2">
                    {member.status === "ACTIVE" ? (
                      <Button variant="quiet" onClick={() => setDeactivating(member)}>
                        Deactivate
                      </Button>
                    ) : (
                      <Button variant="quiet" onClick={() => reactivate.mutate(member.id)}>
                        Reactivate
                      </Button>
                    )}
                    <Button variant="quiet" onClick={() => makeResetLink.mutate(member.id)}>
                      Reset password
                    </Button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>

      <Panel>
        <h3 className="mt-0 mb-4 text-base font-semibold">Invite a member</h3>
        <form className="flex flex-wrap items-end gap-4" onSubmit={submitInvitation}>
          <Field label="Role" htmlFor="invite-role">
            <select
              className={inputClass()}
              id="invite-role"
              value={inviteRole}
              onChange={(event) => setInviteRole(event.target.value as Role)}
            >
              <option value="MEMBER">Member</option>
              <option value="VIEWER">Viewer</option>
            </select>
          </Field>
          <Button type="submit" disabled={invite.isPending}>
            Create invite link
          </Button>
        </form>
        <Note>Invitations are for a Member or a Viewer, never an Owner.</Note>
      </Panel>

      <Panel>
        <h3 className="mt-0 mb-4 text-base font-semibold">Invitations</h3>
        <ul className="mt-0 flex list-none flex-col gap-2 p-0">
          {(invitations.data?.invitations ?? []).map((each) => (
            <li
              className="flex flex-wrap items-center gap-3 rounded-md border border-line p-3 text-sm"
              key={each.id}
            >
              <span>
                {ROLE_WORDS[each.role]} · {INVITATION_STATE_WORDS[each.state] ?? each.state} · expires{" "}
                {moment(each.expires_at, zone)}
              </span>
              {each.state === "PENDING" ? (
                <Button variant="quiet" onClick={() => setRevoking(each)}>
                  Revoke
                </Button>
              ) : null}
            </li>
          ))}
          {(invitations.data?.invitations ?? []).length === 0 ? (
            <li className="text-sm text-text-muted">No invitations have been made.</li>
          ) : null}
        </ul>
        <Note>An invitation expires after seven days.</Note>
      </Panel>

      <Panel>
        <h3 className="mt-0 mb-4 text-base font-semibold">Password reset requests</h3>
        <ul className="mt-0 flex list-none flex-col gap-2 p-0">
          {(requests.data?.requests ?? []).map((each) => (
            <li
              className="flex flex-wrap items-center gap-3 rounded-md border border-line p-3 text-sm"
              key={each.id}
            >
              <span>
                {each.display_name} ({each.login_name}) asked {moment(each.requested_at, zone)}.
                Spendle sends no email, so an Owner makes the link.
              </span>
              <Button variant="quiet" onClick={() => answerRequest.mutate(each.id)}>
                Reset password
              </Button>
            </li>
          ))}
          {(requests.data?.requests ?? []).length === 0 ? (
            <li className="text-sm text-text-muted">Nobody has asked for a reset.</li>
          ) : null}
        </ul>
      </Panel>

      {/* `IDN-R60`: the row's own *Deactivate* sends nothing, and this dialog's own press is the act. The
          words are the drawing's own
          (`docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-settings.html`) with this
          member's own name, and the sentence about their records staying is `IDN-R47`'s own promise. */}
      {deactivating === null ? null : (
        <ConfirmDialog
          title={`Deactivate ${deactivating.display_name}?`}
          body={`${firstNameOf(deactivating.display_name)} keeps every transaction and every record that names them. ${firstNameOf(deactivating.display_name)} cannot sign in until you activate the account again.`}
          confirmLabel={`Deactivate ${firstNameOf(deactivating.display_name)}`}
          refusal={refusalOf(deactivate.error)}
          pending={deactivate.isPending}
          onCancel={() => setDeactivating(null)}
          onConfirm={() => deactivate.mutate(deactivating.id)}
        />
      )}

      {/* `IDN-R60`: *Revoke* sends nothing either. The invitation is named by the facts the API keeps
          about one (`IDN-R20`) — its role, the state it stands in now, and the day its link stops
          working — and the confirmation says what happens to the link (`IDN-R21`). */}
      {revoking === null ? null : (
        <ConfirmDialog
          title="Revoke this invitation?"
          body="The link in the invitation stops working at once. Nobody who has not used it can use it, and you can invite a member again."
          summary={
            <dl className="my-4 grid grid-cols-[9rem_1fr] gap-x-4 gap-y-2 text-sm">
              <dt className="text-text-muted">The invitation</dt>
              <dd className="m-0">
                {ROLE_WORDS[revoking.role]} ·{" "}
                {INVITATION_STATE_WORDS[revoking.state] ?? revoking.state} · expires{" "}
                {moment(revoking.expires_at, zone)}
              </dd>
            </dl>
          }
          confirmLabel="Revoke the invitation"
          refusal={refusalOf(revoke.error)}
          pending={revoke.isPending}
          onCancel={() => setRevoking(null)}
          onConfirm={() => revoke.mutate(revoking.id)}
        />
      )}
    </div>
  );
}

