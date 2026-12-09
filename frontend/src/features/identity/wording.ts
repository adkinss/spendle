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

/**
 * `IDN-R20`: an invitation's state as a member reads it (section 5.4 of the plain-words amendment:
 * *waiting*, *accepted*, *revoked*, *expired*), never as the API holds it. A pending invitation is
 * *waiting* because that is the word the approved `members.html` draws, and `PENDING` is a code
 * rather than a word.
 */
export const INVITATION_STATE_WORDS: Record<string, string> = {
  PENDING: "waiting",
  ACCEPTED: "accepted",
  REVOKED: "revoked",
  EXPIRED: "expired",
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

/** One value an act recorded, or an empty string when the act did not carry it. */
function detailWords(event: AuditRecordFacts, key: string): string {
  const held = event.details[key];
  return typeof held === "string" ? held : "";
}

/** The address an act came from, which `SPD-R15`'s sign-in attempts record with the attempt. */
function addressWords(event: AuditRecordFacts): string {
  return detailWords(event, "client_address") || "an unknown address";
}

/** The login name an act is about, which every act about a member records (`IDN-R51`). */
function nameWords(event: AuditRecordFacts): string {
  return detailWords(event, "login_name") || detailWords(event, "login_key") || "a member";
}

/** A role as a member reads it, from a record that carries the API's own code for it. */
function roleWords(code: unknown): string {
  const named = typeof code === "string" ? ROLE_WORDS[code as Role] : undefined;
  return named ?? "an unknown role";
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
    setup: `${who} created the household and the first Owner`,
    sign_in: `${who} signed in from ${addressWords(event)}`,
    sign_in_failed: `${who} failed to sign in from ${addressWords(event)}`,
    sign_in_lockout: `Sign-in locked for ${nameWords(event)} after five failures from ${addressWords(event)}`,
    invitation_created: `${who} invited a new member with the role ${roleWords(event.details.role)}`,
    invitation_accepted: `${who} accepted an invitation and joined`,
    invitation_revoked: `${who} revoked an invitation`,
    reset_created: `${who} created a reset link`,
    reset_requested: `${who} asked for a reset link`,
    reset_used: `${who} set a new password from a reset link`,
    // `IDN-R32`: the one act of the recovery command, whose details carry the login name it recovered.
    recovery_run: `${who} recovered access for ${nameWords(event)}`,
    // `IDN-R09`: both roles in words, so the record reads as a sentence rather than as a pair of codes.
    role_change: `${who} changed ${nameWords(event)}'s role from ${roleWords(event.details.from)} to ${roleWords(event.details.to)}`,
    member_deactivated: `${who} deactivated ${nameWords(event)}`,
    member_reactivated: `${who} reactivated ${nameWords(event)}`,
    // `LLM-R05`, defect 4 of section 8 of the amendment: this kind had no sentence at all, and the
    // screen drew its raw code instead.
    narration_settings_changed: `${who} changed an AI summary setting`,
  };
  return `${said[event.kind] ?? `${who} did something this page can't describe`} · ${at}`;
}

/** The kinds the filter offers, in the order a member is most likely to look for them. */
export const ACT_KINDS: { kind: string; words: string }[] = [
  // `OPS-R34`, `OPS-R35`: the acts of the household's own settings, which phase 9 added to the trail.
  { kind: "settings_changed", words: "Settings changed" },
  // `IDN-R51`, `LLM-R05`: the AI summaries' own kind, which exists so this filter finds those changes
  // and no other area's change is mistaken for one of them.
  { kind: "narration_settings_changed", words: "AI summary settings changed" },
  { kind: "sign_in", words: "Sign-ins" },
  { kind: "sign_in_failed", words: "Failed sign-ins" },
  { kind: "sign_in_lockout", words: "Lockouts" },
  { kind: "invitation_created", words: "Invitations sent" },
  { kind: "invitation_accepted", words: "Invitations accepted" },
  { kind: "invitation_revoked", words: "Invitations revoked" },
  { kind: "reset_requested", words: "Password resets asked for" },
  { kind: "reset_created", words: "Password reset links made" },
  { kind: "reset_used", words: "Password reset links used" },
  { kind: "recovery_run", words: "Recoveries" },
  { kind: "role_change", words: "Role changes" },
  { kind: "member_deactivated", words: "Members deactivated" },
  { kind: "member_reactivated", words: "Members reactivated" },
  { kind: "setup", words: "Setup" },
];

/** A member as a list row names them, with the status always in words (`IDN-R47`). */
export function memberWords(member: MemberFacts): string {
  return `${member.display_name} (${member.login_name}) — ${ROLE_WORDS[member.role]}, ${STATUS_WORDS[member.status]}`;
}
