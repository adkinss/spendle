/**
 * The words the identity screens say, in one place.
 *
 * An audit record carries a kind and its details, not a sentence (`identity/api/facts.py`), so the
 * sentence belongs to the screen that renders it — which is here. Each phrase names the act and, in
 * the member's own zone, when it happened (`SPD-R06`).
 *
 * The one kind whose sentence is built rather than listed is `settings_changed` (`OPS-R34`): what it
 * carries is a list of movements, so the sentence names the setting that moved, and the two values are
 * drawn beside it by `features/operations/ChangeChips.tsx`.
 */
import type { AuditRecordFacts, MemberFacts, Role, Status } from "../../lib/api/identity";
import { settingChanges, settingWords } from "../operations/wording";


export const ROLE_WORDS: Record<Role, string> = {
  OWNER: "Owner",
  MEMBER: "Member",
  VIEWER: "Viewer",
};

export const STATUS_WORDS: Record<Status, string> = {
  ACTIVE: "Active",
  DEACTIVATED: "Deactivated",
};

/** An instant as a member reads it: their own zone, and no seconds to argue about (`SPD-R06`). */
export function moment(instant: string, timeZone: string): string {
  const when = new Date(instant);
  if (Number.isNaN(when.getTime())) {
    return instant;
  }
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone,
  }).format(when);
}

/** One act of the trail, as a sentence. An unknown kind is said plainly rather than hidden. */
export function actWords(event: AuditRecordFacts, timeZone: string): string {
  const who = event.member === null ? "Spendle" : event.member.display_name;
  const at = moment(event.at, timeZone);
  if (event.kind === "settings_changed") {
    // `OPS-R34`, `OPS-S27`: the sentence names the setting, and the chips beside it carry both values.
    const changes = settingChanges(event);
    const only = changes.length === 1 ? changes[0] : undefined;
    if (only !== undefined) {
      return `${who} changed ${settingWords(only.setting)} · ${at}`;
    }
    return `${who} changed ${String(changes.length)} settings · ${at}`;
  }
  const said: Record<string, string> = {
    setup: `${who} set up the household`,
    sign_in: `${who} signed in`,
    sign_in_failed: `${who} failed to sign in`,
    sign_in_lockout: `${who} was locked out after five failed attempts`,
    invitation_created: `${who} created an invitation`,
    invitation_accepted: `${who} accepted an invitation and joined`,
    invitation_revoked: `${who} revoked an invitation`,
    reset_created: `${who} created a reset link`,
    reset_requested: `${who} asked for a reset link`,
    reset_used: `${who} set a new password from a reset link`,
    recovery_run: `${who} was recovered with the recovery command`,
    role_change: `${who} changed a member's role`,
    member_deactivated: `${who} deactivated a member`,
    member_reactivated: `${who} reactivated a member`,
  };
  return `${said[event.kind] ?? `An act was recorded: ${event.kind}`} · ${at}`;
}

/** The kinds the filter offers, in the order a member is most likely to look for them. */
export const ACT_KINDS: { kind: string; words: string }[] = [
  // `OPS-R34`, `OPS-R35`: the acts of the household's own settings, which phase 9 added to the trail.
  { kind: "settings_changed", words: "Settings changed" },
  // `IDN-R51`, `LLM-R05`: the narration's own kind, which exists so this filter finds those changes and
  // no other area's change is mistaken for one of them.
  { kind: "narration_settings_changed", words: "Narration settings changed" },
  { kind: "sign_in", words: "Sign-ins" },
  { kind: "sign_in_failed", words: "Failed sign-ins" },
  { kind: "sign_in_lockout", words: "Lockouts" },
  { kind: "invitation_created", words: "Invitations created" },
  { kind: "invitation_accepted", words: "Invitations accepted" },
  { kind: "invitation_revoked", words: "Invitations revoked" },
  { kind: "reset_created", words: "Reset links created" },
  { kind: "reset_requested", words: "Resets asked for" },
  { kind: "reset_used", words: "Reset links used" },
  { kind: "recovery_run", words: "Recoveries" },
  { kind: "role_change", words: "Role changes" },
  { kind: "member_deactivated", words: "Deactivations" },
  { kind: "member_reactivated", words: "Reactivations" },
  { kind: "setup", words: "Setup" },
];

/** A member as a list row names them, with the status always in words (`IDN-R47`). */
export function memberWords(member: MemberFacts): string {
  return `${member.display_name} (${member.login_name}) — ${ROLE_WORDS[member.role]}, ${STATUS_WORDS[member.status]}`;
}
