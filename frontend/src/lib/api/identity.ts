/**
 * The identity area's calls, one function per route of `001-household-identity.md`.
 *
 * Every screen reads and writes through this module and never through `fetch`, so the shape of an
 * answer is named once and a screen cannot invent a path. Reads carry nothing; every write repeats
 * the session's token in the header of `IDN-R41`, which it takes from the readable cookie the API
 * hands out (`lib/api/csrf.ts`). The three requests that have no session yet — setup, joining
 * through a link, and the ask a member makes when they cannot sign in — are the exceptions, and each
 * says so where it stands.
 */
import { apiRequest } from "./client";
import { csrfHeaders } from "./csrf";

export type Role = "OWNER" | "MEMBER" | "VIEWER";
export type Status = "ACTIVE" | "DEACTIVATED";
export type InvitationState = "PENDING" | "ACCEPTED" | "REVOKED" | "EXPIRED";

export type HouseholdFacts = {
  id: string;
  name: string;
  currency: string;
  time_zone: string;
  /** `SYN-R21`: the hour of the household's own day the daily sync runs at. */
  sync_hour: number;
  /** `OPS-R18`, `OPS-R32`: the hour of the household's own day the daily backup runs at. */
  backup_hour: number;
  /** `OPS-R38`, `OPS-R32`: whether the log carries the extra detail, an Owner's own switch. */
  detailed_logging: boolean;
  created_at: string;
};


export type MemberFacts = {
  id: string;
  login_name: string;
  display_name: string;
  role: Role;
  status: Status;
  created_at: string;
};

/** Who the request is signed in as: the household, the member and the zone they read times in. */
export type ViewerFacts = {
  household: HouseholdFacts;
  member: MemberFacts;
  time_zone: string;
};

export type SignedInFacts = { member: MemberFacts; csrf_token: string };
export type SetupPageFacts = {
  open: boolean;
  currency: string;
  time_zone: string;
  csrf_token: string;
};
export type InvitePageFacts = { household_name: string; role: Role; expires_at: string };
export type ResetPageFacts = { household_name: string; display_name: string; expires_at: string };
export type ResetAskAnswer = { status: string; message: string };
export type InvitationFacts = {
  id: string;
  role: Role;
  state: InvitationState;
  created_by: string;
  created_at: string;
  expires_at: string;
};
export type MadeInvitationFacts = { invitation: InvitationFacts; token: string };
export type ResetRequestFacts = {
  id: string;
  member_id: string;
  login_name: string;
  display_name: string;
  requested_at: string;
};
export type MadeResetFacts = { reset: { id: string; expires_at: string }; token: string };
export type SessionFacts = {
  id: string;
  created_at: string;
  last_seen_at: string;
  expires_at: string;
  current: boolean;
};
export type AuditRecordFacts = {
  id: string;
  kind: string;
  at: string;
  details: Record<string, unknown>;
  member: MemberFacts | null;
};

export type SetupSubmission = {
  household_name: string;
  time_zone: string;
  login_name: string;
  display_name: string;
  password: string;
};
export type SignInSubmission = { login_name: string; password: string };
export type JoinSubmission = { display_name: string; login_name: string; password: string };
export type ProfileSubmission = { display_name: string; time_zone: string | null };
export type PasswordSubmission = { current_password: string; new_password: string };

function write(method: string, body?: unknown, token?: string | null): RequestInit {
  const headers = new Headers(csrfHeaders(token === undefined ? undefined : token));
  if (body !== undefined) {
    headers.set("content-type", "application/json");
  }
  return {
    method,
    headers,
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  };
}

/* First-run setup (`IDN-R01` to `IDN-R05`). The page hands out the token its own submission carries,
   because no session exists yet. */
export const readSetupPage = (): Promise<SetupPageFacts> => apiRequest("setup");

export const createHousehold = (
  submission: SetupSubmission,
  setupToken: string,
): Promise<SignedInFacts> => apiRequest("setup", write("POST", submission, setupToken));

/* Signing in and out (`IDN-R34` to `IDN-R36`). Sign-in has no session token yet; sign-out carries
   the one it ends. */
export const signIn = (submission: SignInSubmission): Promise<SignedInFacts> =>
  apiRequest("sign-in", write("POST", submission, null));

export const signOut = (token?: string | null): Promise<void> =>
  apiRequest("sign-out", write("POST", undefined, token));

/* A member who cannot sign in asks without a session (`IDN-R31`), and gets one sentence back. */
export const askForReset = (loginName: string): Promise<ResetAskAnswer> =>
  apiRequest("reset-asks", write("POST", { login_name: loginName }, null));

/* Following a link (`IDN-R23` to `IDN-R26`, `IDN-R29`, `IDN-R30`). Neither call has a session yet:
   the form that answers is the one that makes one. */
export const readInviteLink = (inviteToken: string): Promise<InvitePageFacts> =>
  apiRequest(`invite-links/${encodeURIComponent(inviteToken)}`);

export const acceptInvitation = (
  inviteToken: string,
  submission: JoinSubmission,
): Promise<SignedInFacts> =>
  apiRequest(
    `invite-links/${encodeURIComponent(inviteToken)}/accept`,
    write("POST", submission, null),
  );

export const readResetLink = (resetToken: string): Promise<ResetPageFacts> =>
  apiRequest(`reset-links/${encodeURIComponent(resetToken)}`);

export const setPasswordFromReset = (
  resetToken: string,
  newPassword: string,
): Promise<SignedInFacts> =>
  apiRequest(
    `reset-links/${encodeURIComponent(resetToken)}`,
    write("POST", { new_password: newPassword }, null),
  );

/* The member's own profile, password and sessions (`IDN-R13`, `IDN-R18`, `IDN-R43`). */
export const readMe = (): Promise<ViewerFacts> => apiRequest("me");

export const changeProfile = (
  submission: ProfileSubmission,
  token?: string | null,
): Promise<ViewerFacts> => apiRequest("me", write("PATCH", submission, token));

export const changePassword = (
  submission: PasswordSubmission,
  token?: string | null,
): Promise<void> => apiRequest("me/password", write("POST", submission, token));

export const readOwnSessions = (): Promise<{ sessions: SessionFacts[] }> =>
  apiRequest("me/sessions");

export const endOwnSession = (sessionId: string, token?: string | null): Promise<void> =>
  apiRequest(`me/sessions/${encodeURIComponent(sessionId)}`, write("DELETE", undefined, token));

export const endOtherSessions = (token?: string | null): Promise<void> =>
  apiRequest("me/sessions", write("DELETE", undefined, token));

/* Members and roles, an active Owner's work (`IDN-R09`, `IDN-R44`, `IDN-R46`, `IDN-R47`). */
export const readMembers = (): Promise<{ members: MemberFacts[] }> => apiRequest("members");

export const changeMemberRole = (
  memberId: string,
  role: Role,
  token?: string | null,
): Promise<MemberFacts> =>
  apiRequest(`members/${encodeURIComponent(memberId)}/role`, write("PATCH", { role }, token));

export const deactivateMember = (memberId: string, token?: string | null): Promise<MemberFacts> =>
  apiRequest(`members/${encodeURIComponent(memberId)}/deactivate`, write("POST", undefined, token));

export const reactivateMember = (memberId: string, token?: string | null): Promise<MemberFacts> =>
  apiRequest(`members/${encodeURIComponent(memberId)}/reactivate`, write("POST", undefined, token));

/* Invitations and the links they carry (`IDN-R19` to `IDN-R22`). */
export const readInvitations = (): Promise<{ invitations: InvitationFacts[] }> =>
  apiRequest("invites");

export const createInvitation = (
  role: Role,
  token?: string | null,
): Promise<MadeInvitationFacts> => apiRequest("invites", write("POST", { role }, token));

export const revokeInvitation = (
  invitationId: string,
  token?: string | null,
): Promise<InvitationFacts> =>
  apiRequest(`invites/${encodeURIComponent(invitationId)}/revoke`, write("POST", undefined, token));

/* Reset links an Owner makes, and the requests they answer (`IDN-R27`, `IDN-R31`). */
export const readResetRequests = (): Promise<{ requests: ResetRequestFacts[] }> =>
  apiRequest("reset-requests");

export const createResetLink = (
  memberId: string,
  token?: string | null,
): Promise<MadeResetFacts> =>
  apiRequest(`members/${encodeURIComponent(memberId)}/reset-link`, write("POST", undefined, token));

export const fulfilResetRequest = (
  requestId: string,
  token?: string | null,
): Promise<MadeResetFacts> =>
  apiRequest(`reset-requests/${encodeURIComponent(requestId)}/link`, write("POST", undefined, token));

/* The audit trail, which only an active Owner may read (`IDN-R51` to `IDN-R53`), paged and filtered
   by `OPS-R36`. The window is the caller's: no requirement sets a page size, so `limit` and `offset`
   are required here exactly as they are on the route, and a screen that named neither could not be
   answered. */
export type AuditFilters = {
  /** `OPS-R36`: the kind of act, or every kind. */
  kind?: string;
  /** `OPS-R36`: the member behind the act, or every member. */
  member?: string;
  /** `OPS-R36`: the household's own first day, as `YYYY-MM-DD` (`SPD-R06`). */
  since?: string;
  /** `OPS-R36`: the household's own last day, and the whole of it. */
  until?: string;
  limit: number;
  offset: number;
};

/** `IDN-R51`, `OPS-R36`: one page of the trail, and the window and total it was read with. */
export type AuditTrailFacts = {
  events: AuditRecordFacts[];
  limit: number;
  offset: number;
  total: number;
  has_more: boolean;
};

export const readAudit = (filters: AuditFilters): Promise<AuditTrailFacts> => {
  const query = new URLSearchParams({
    limit: String(filters.limit),
    offset: String(filters.offset),
  });
  for (const [name, value] of [
    ["kind", filters.kind],
    ["member", filters.member],
    ["since", filters.since],
    ["until", filters.until],
  ] as const) {
    if (value !== undefined && value !== "") {
      query.set(name, value);
    }
  }
  return apiRequest(`audit?${query.toString()}`);
};



