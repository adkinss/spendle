# Child Specification 001: Household & Identity

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `IDN`
- **Status:** draft for the user's approval, 2026-11-28.
- **Owns:** first-run household setup, members, roles, invitations, password resets, sign-in,
  sessions, deactivation, the viewer identity every read is scoped by, and the audit trail.

---

## 1. Scope

This specification covers who may use Spendle, how they get in, what each of them may see and do, and
the record of changes to membership. It does not cover accounts, transactions or money data (002),
the bank connection (003), or backup and settings (009).

**In scope:** first-run setup, members and roles, invite links, reset links, the recovery command for
a locked-out Owner, passwords, sign-in, sessions, deactivation and reactivation, the viewer identity
carried through every request, and the audit trail.

**Out of scope:** email of any kind (the household shares links itself), single sign-on and Google
sign-in, multi-factor authentication (a later amendment), several households on one instance, and
public self-registration.

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Two more are used here:

- **Owner, Member, Viewer** — the three roles of `SPD-R10`. This specification writes them in that
  case; the stored values are `OWNER`, `MEMBER` and `VIEWER`.
- **Founder** — the member created by first-run setup. The Founder is an Owner and is the only member
  who exists before any invitation is accepted.

---

## 3. Requirements

### 3.1 First-run setup

- **IDN-R01** While no household exists, the application SHALL serve a setup page and SHALL refuse
  every other page and API route. Once a household exists, the setup page and its route SHALL refuse
  every request, permanently.
- **IDN-R02** Setup SHALL require a household name, a display time zone, and the Founder's login
  name, display name and password, and SHALL create the household, the Founder as `OWNER`, and one
  signed-in session, in one transaction (`SPD-R26`).
- **IDN-R03** The household's currency SHALL be USD and SHALL NOT be selectable in this version
  (`SPD-R07`).
- **IDN-R04** If two setups run at the same time, exactly one SHALL succeed and exactly one household
  and one Founder SHALL exist.
- **IDN-R05** Setup SHALL reject a password that fails `IDN-R16` and a login name that fails
  `IDN-R14`, without creating anything.

### 3.2 Members and roles

- **IDN-R06** A member SHALL have: an id, a login name, a display name, a password hash, a role
  (`OWNER` | `MEMBER` | `VIEWER`), a status (`ACTIVE` | `DEACTIVATED`), the household id, and a
  creation time (`SPD-R05`).
- **IDN-R07** A household SHALL have at least one `ACTIVE` member whose role is `OWNER` at all times.
- **IDN-R08** A household SHALL have at most 25 members.
- **IDN-R09** Changing a role SHALL be allowed only for an `ACTIVE` Owner, and SHALL be refused when
  it would leave the household without an `ACTIVE` Owner.
- **IDN-R10** A member SHALL NOT change their own role, and SHALL NOT deactivate themselves.
- **IDN-R11** Every role SHALL be able to read shared money data. Only `OWNER` SHALL change
  membership, roles, household settings or the bank connection; `MEMBER` and `VIEWER` SHALL have no
  access to those.
- **IDN-R12** A `VIEWER` SHALL NOT create, change or delete any money data, including their own. A
  `VIEWER` SHALL be able to read shared money data and their own profile.
- **IDN-R13** A member SHALL be able to change their own display name, time zone and password, and
  nothing else about themselves.

### 3.3 Login names and passwords

- **IDN-R14** A login name SHALL be 3 to 64 characters, SHALL contain only letters, digits, dot, dash
  or underscore, and SHALL be unique within the household, compared without regard to case. Login
  names are internal: they are never addressed as an email and are never sent anywhere.
- **IDN-R15** A login name SHALL NOT be an email address. Setup, invitation acceptance and every
  other form SHALL reject one.
- **IDN-R16** A password SHALL be between 12 and 128 characters. Its only other rule is that it SHALL
  NOT equal the login name or the display name, compared without regard to case.
- **IDN-R17** A password SHALL be stored only as an Argon2id hash with a per-password salt. The
  plaintext SHALL never be stored, logged, or returned by any route.
- **IDN-R18** Changing a password SHALL require the current password, and SHALL end every session of
  that member except the one making the change.

### 3.4 Invitations

- **IDN-R19** An `ACTIVE` Owner SHALL be able to create an invitation with a role (`MEMBER` or
  `VIEWER`), and SHALL receive a one-time link whose token is shown exactly once.
- **IDN-R20** Only a hash of the invite token SHALL be stored, together with the invitation's id,
  role, creating member, creation time, expiry time and state (`PENDING` | `ACCEPTED` | `REVOKED` |
  `EXPIRED`).
- **IDN-R21** An invitation SHALL expire 7 days after it is created, and an Owner SHALL be able to
  revoke a pending invitation, which stops its link working immediately.
- **IDN-R22** A household SHALL hold at most 50 pending invitations, and SHALL NOT hold a pending
  invitation once it holds 25 members (`IDN-R08`). Creating one beyond either limit SHALL be refused
  without creating anything.
- **IDN-R23** Accepting an invitation SHALL require a display name, a login name and a password that
  satisfy `IDN-R14` and `IDN-R16`, and SHALL create the member, mark the invitation `ACCEPTED`, and
  sign the new member in, in one transaction.
- **IDN-R24** A link that is expired, already used, revoked or unknown SHALL produce the identical
  generic refusal, and SHALL reveal neither the invitation's state nor whether it ever existed.
- **IDN-R25** An invitation SHALL NOT be accepted once the household holds 25 members (`IDN-R08`),
  and the refusal SHALL be the generic one of `IDN-R24`.
- **IDN-R26** The created member's role SHALL be the invitation's role, and an invitation SHALL NOT
  carry the role `OWNER`; ownership is granted by changing a member's role (`IDN-R09`).

### 3.5 Password resets and Owner recovery

- **IDN-R27** An `ACTIVE` Owner SHALL be able to create a one-time reset link for any member, and
  SHALL see the link exactly once. Only a hash of its token SHALL be stored.
- **IDN-R28** A reset link SHALL expire 1 hour after it is created.
- **IDN-R29** Using a reset link SHALL require a new password satisfying `IDN-R16`, SHALL set it, and
  SHALL end every session of that member (`SPD-R15`), in one transaction.
- **IDN-R30** A reset link SHALL be single use, and a refused one SHALL give the generic refusal of
  `IDN-R24`.
- **IDN-R31** A member who cannot sign in SHALL be able to ask for a reset without being signed in,
  and the answer SHALL be identical whether or not that login name exists. With no email, the ask
  SHALL be recorded as a pending request that every active Owner sees in the application, and a
  signed-in Owner SHALL be able to turn a pending request into a reset link (`IDN-R27`). Asks SHALL
  be limited to 3 per hour per client address, and a refused ask SHALL give the identical answer.
- **IDN-R32** A command-line recovery command SHALL print a fresh reset link for a named `ACTIVE`
  Owner and SHALL record the act in the audit trail. It SHALL refuse a login name that is not an
  `ACTIVE` Owner.
- **IDN-R33** The recovery command SHALL work while no Owner can sign in, and SHALL require neither a
  session nor a password.

### 3.6 Sign-in and sign-out

- **IDN-R34** Sign-in SHALL require an existing `ACTIVE` member and a correct password. Every failure
  — unknown login name, wrong password, deactivated member — SHALL produce one identical generic
  message and a response time within a tolerance the tests fix.
- **IDN-R35** Five failed sign-ins for one login name within 15 minutes SHALL lock that login name for
  15 minutes, and five failed sign-ins from one client address within 15 minutes SHALL lock that
  address for 15 minutes. A locked attempt SHALL give the generic refusal of `IDN-R34`.
- **IDN-R36** Signing out SHALL end the current session and SHALL be safe to repeat.
- **IDN-R37** A successful sign-in SHALL record the time and the client address in the audit trail.


### 3.7 Sessions

- **IDN-R38** A session SHALL be held server-side with a random token, of which only a hash is
  stored, plus the member id, creation time, last-seen time and expiry time (`SPD-R05`).
- **IDN-R39** The session token SHALL be carried in a cookie that is `HttpOnly` and `SameSite=Lax`,
  and `Secure` whenever the request arrives over HTTPS. The cookie SHALL NOT be readable by
  JavaScript.
- **IDN-R40** A session SHALL expire after 14 days without use, and after 30 days in total, whichever
  comes first. Each use SHALL refresh the last-seen time and SHALL NOT extend the total lifetime.
- **IDN-R41** Any request that changes data SHALL require a per-session token in a request header, and
  SHALL be refused when it is missing or wrong, so a page on another origin cannot make the change.
- **IDN-R42** A session belonging to a deactivated member SHALL be refused immediately (`SPD-R15`).
- **IDN-R43** A member SHALL be able to see their own sessions, and to end any one of them or all
  others.

### 3.8 Deactivation and reactivation

- **IDN-R44** Deactivating a member SHALL set their status to `DEACTIVATED` and SHALL end all their
  sessions, in one transaction.
- **IDN-R45** Deactivation SHALL NOT delete or change any money data the member created, and SHALL
  NOT reduce the household below one `ACTIVE` Owner (`IDN-R07`).
- **IDN-R46** Reactivating a member SHALL restore their access with their existing role and SHALL NOT
  restore any ended session.
- **IDN-R47** A `DEACTIVATED` member SHALL appear in the member list, marked as deactivated, and
  SHALL be distinguishable from an `ACTIVE` one by text, not by color alone (`SPD-R34`).

### 3.9 The viewer identity

- **IDN-R48** Every request SHALL be resolved to a viewer identity before it reaches any code that
  reads money data: the household id, the member id, the role, and the member's time zone.
- **IDN-R49** Every read of money data SHALL be scoped by the household id of that identity, and a
  read that is not scoped SHALL be impossible to express (`SPD-R11`).
- **IDN-R50** A request whose role may not perform the act SHALL be refused by role, before any other
  check and before any data is read. The refusal SHALL name the role, and the response of a `VIEWER`
  to a refused write SHALL contain no money data.

### 3.10 Audit trail

- **IDN-R51** The audit trail SHALL record, with the acting member and the time (`SPD-R05`): setup,
  each invitation created, accepted and revoked, each reset requested, created and used, each
  recovery command run, each role change, each deactivation and reactivation, each failed-sign-in
  lockout, and each successful sign-in.
- **IDN-R52** An audit record SHALL NOT be changeable or removable through the application, and the
  application SHALL have no route that deletes one.
- **IDN-R53** Only an `ACTIVE` Owner SHALL be able to read the audit trail.

### 3.11 A member who is not signed in

- **IDN-R54** The application SHALL determine whether a member is signed in before it draws any screen
  of the shell, by asking for the viewer identity (`IDN-R48`). It SHALL draw the shell only when that
  ask is answered `200`; when it is refused `401` it SHALL show the sign-in page in place of the page
  that was asked for; and it SHALL treat every other answer as the failure of `SPD-R27` rather than as
  a member who is not signed in.
- **IDN-R55** While the instance holds no household (`IDN-R01`, answered `409`), the application SHALL
  show the setup page rather than the sign-in page, because no member can sign in before a household
  exists.
- **IDN-R56** A failure that is not the API's answer about identity SHALL NOT end a session in the
  browser's view and SHALL NOT send the member to the sign-in page. An answer that is not reached, a
  `502`, `503` or `504` from whatever stands in front of the API, or a body that cannot be read SHALL
  be retried while the application opens, at 1, 2, 4, 8 and 15 seconds after the previous attempt —
  about thirty seconds in all — and the member SHALL be told that the application is trying again. If
  the API answers during those attempts the member SHALL be carried on to the page they asked for
  without signing in. When the attempts are spent the state SHALL say that the API could not be
  reached (`SPD-R27`) and SHALL offer to try again; it SHALL NOT offer to sign in.
- **IDN-R57** When a screen's own read or write is refused `401` while the member is using the
  application, the application SHALL ask for the viewer identity once more before acting on it. It
  SHALL take the member to the sign-in page only when that second ask is refused `401` as well; when
  the second ask is answered `200` the screen SHALL stay where it is, so that one stray refusal cannot
  sign a member out of a session that is alive. A member who is already signed in and asks for the
  sign-in page SHALL be sent on to the page they asked for, and SHALL NOT be shown the sign-in form.
- **IDN-R58** When the application is about to show the sign-in page in place of another page, it SHALL
  remember that page so that a successful sign-in returns the member to it, and it SHALL land the
  member on the Dashboard when there is no such page. The remembered page SHALL be a path within this
  application: an address that is not one — an absolute URL, an address on another host, or one of the
  application's own sign-in, setup, invitation and reset pages — SHALL be discarded in favour of the
  Dashboard.
- **IDN-R59** Signing out SHALL end the session (`IDN-R36`), SHALL leave the member on the sign-in
  page with no page to return to, and SHALL discard everything the application has cached about the
  member, so that no figure read for one member is ever shown to the next. The rule SHALL hold wherever
  the act is taken: the member's menu at the header's end, and the *Sign out* beside the sessions of
  `IDN-R43`.
- **IDN-R60** The two acts of this area that take an access away SHALL each ask before they are sent:
  deactivating a member SHALL name the member and SHALL say that the member's records stay (`IDN-R47`);
  and revoking a pending invitation SHALL name the invitation and SHALL say that its link stops working
  at once (`IDN-R21`). A cancelled confirmation SHALL send nothing. Ending a member's own session and
  ending every other session SHALL NOT ask, because a member ending their own sessions is not removing
  anything from the household. *(Added on 2026-12-12 by
  `docs/amendments/000-vision-an-act-that-removes-asks-first.md`.)*

---

## 4. Acceptance Scenarios

### 4.1 First-run setup

- **IDN-S01** *(R01)* GIVEN no household exists, WHEN any page or API route other than setup is
  requested, THEN the request is refused and no data is returned.
- **IDN-S02** *(R02, R03, R37)* GIVEN no household exists, WHEN setup is submitted with the household
  "The Smiths", time zone `America/New_York`, and the Founder `sam` / "Sam", THEN one household
  exists with currency USD and time zone `America/New_York`, one member `sam` exists with role
  `OWNER` and status `ACTIVE`, and the response carries a signed-in session.
- **IDN-S03** *(R01)* GIVEN a household exists, WHEN the setup route is requested again, THEN it is
  refused and no second household or member is created.
- **IDN-S04** *(R04)* GIVEN no household exists, WHEN two setups are submitted at the same time, THEN
  exactly one succeeds and exactly one household and one Founder exist.
- **IDN-S05** *(R05, R14)* GIVEN no household exists, WHEN setup is submitted with the login name
  `ab`, THEN it is refused and nothing is created.
- **IDN-S06** *(R05, R16)* GIVEN no household exists, WHEN setup is submitted with an 11-character
  password, THEN it is refused and nothing is created.
- **IDN-S07** *(R15)* GIVEN no household exists, WHEN setup is submitted with a login name that is an
  email address, THEN it is refused and nothing is created.

### 4.2 Members and roles

- **IDN-S08** *(R06, R48)* GIVEN the household of `IDN-S02`, WHEN an Owner reads the member list,
  THEN `sam` is listed with role `OWNER`, status `ACTIVE` and a creation time.
- **IDN-S09** *(R09, R26)* GIVEN the household of `IDN-S02` with a pending `MEMBER` invitation
  accepted as `alex`, WHEN the Owner changes `alex` to `OWNER`, THEN `alex` has role `OWNER` and the
  household holds two active Owners.
- **IDN-S10** *(R09)* GIVEN a household whose only active Owner is `sam`, WHEN `sam` attempts to
  change their own role or to be deactivated, THEN the request is refused and `sam` remains the
  active Owner.
- **IDN-S11** *(R10)* GIVEN the household of `IDN-S02`, WHEN a `MEMBER` attempts to invite, to change
  a role, or to change a household setting, THEN each is refused by role and no record changes.
- **IDN-S12** *(R12)* GIVEN a `VIEWER` in the household, WHEN the Viewer attempts to create a
  transaction, THEN the request is refused, the response carries no money data, and nothing is
  stored.
- **IDN-S13** *(R13)* GIVEN a signed-in `MEMBER`, WHEN they change their display name and their time
  zone, THEN both change, and WHEN they attempt to change their own role, THEN it is refused.
- **IDN-S14** *(R08, R22)* GIVEN a household with 25 members, WHEN an Owner creates one more
  invitation, THEN it is refused and no invitation is stored.


### 4.3 Invitations

- **IDN-S15** *(R19, R20)* GIVEN an active Owner, WHEN they create a `MEMBER` invitation, THEN one
  pending invitation exists, its token is returned once, and no plaintext token is stored.
- **IDN-S16** *(R23)* GIVEN a pending invitation, WHEN its link is accepted with the login name
  `alex` and a 12-character password, THEN a member `alex` exists with the invitation's role and
  status `ACTIVE`, the invitation is `ACCEPTED`, and the response carries a session for `alex`.
- **IDN-S17** *(R21)* GIVEN a pending invitation, WHEN its link is used after the expiry time, THEN
  the generic refusal is returned and no member is created.
- **IDN-S18** *(R21)* GIVEN a pending invitation, WHEN the Owner revokes it and its link is then
  used, THEN the generic refusal is returned and no member is created.
- **IDN-S19** *(R23, R24)* GIVEN an invitation accepted by `alex`, WHEN its link is submitted a
  second time with the login name `sam2`, THEN the generic refusal is returned and no second member
  exists.
- **IDN-S20** *(R24)* GIVEN an unknown link token, an expired one, a revoked one and a used one, WHEN
  each is submitted, THEN all four responses are identical in body, status and headers.
- **IDN-S21** *(R22)* GIVEN a household holding 50 pending invitations, WHEN an Owner creates one
  more, THEN it is refused and the count stays at 50.
- **IDN-S22** *(R25, R26)* GIVEN a household of 24 members and a pending invitation, WHEN the
  invitation is accepted, THEN a member is created with the invitation's role, and WHEN a later
  invitation is created carrying the role `OWNER`, THEN creating it is refused.

### 4.4 Password resets and Owner recovery

- **IDN-S23** *(R27, R28)* GIVEN an active Owner and a member `alex`, WHEN the Owner creates a reset
  link for `alex`, THEN one reset is stored with a 1-hour expiry and its token is returned once.
- **IDN-S24** *(R29, R42)* GIVEN a member `alex` signed in on two browsers and a reset link for
  `alex`, WHEN the link is used with a new password, THEN the new password signs `alex` in and the
  two old sessions are refused.
- **IDN-S25** *(R28, R30)* GIVEN a reset link, WHEN its link is used after 1 hour, THEN the generic
  refusal is returned and the old password still works.
- **IDN-S26** *(R31)* GIVEN a login name that exists and one that does not, WHEN a reset is asked for
  each from the same address, THEN both answers are identical, no link is revealed, and a fourth ask
  within the hour is refused with that same answer.
- **IDN-S27** *(R32, R51)* GIVEN an active Owner `sam`, WHEN the recovery command is run for `sam`,
  THEN a fresh reset link is printed and one audit record names the act, the member and the time.
- **IDN-S28** *(R32)* GIVEN a member `alex` whose role is `MEMBER`, WHEN the recovery command is run
  for `alex`, THEN it is refused, no link is printed, and nothing is stored.
- **IDN-S29** *(R33)* GIVEN a household whose every Owner is locked out, WHEN the recovery command is
  run for that Owner, THEN a link is printed and it signs that Owner in after a reset.

### 4.5 Sign-in and sign-out

- **IDN-S30** *(R34)* GIVEN a member `sam`, WHEN sign-in is submitted with the right password, THEN a
  session is created; WHEN it is submitted with a wrong password, an unknown login name and the name
  of a deactivated member, THEN all three give one identical body and status.
- **IDN-S31** *(R35)* GIVEN five failed sign-ins for `sam` within 15 minutes, WHEN a sixth is made
  with the correct password, THEN it is refused with the generic message, and WHEN 15 minutes pass,
  THEN the correct password signs in.
- **IDN-S32** *(R35)* GIVEN five failed sign-ins from one address across five login names, WHEN a
  sixth attempt comes from that address with a valid name and password, THEN it is refused.
- **IDN-S33** *(R17)* GIVEN a member with a password, WHEN the stored record is read, THEN it holds
  an Argon2id hash and a salt, contains neither the plaintext nor the login name, and no log line
  written during sign-in contains the password.
- **IDN-S34** *(R36)* GIVEN a signed-in member, WHEN they sign out twice, THEN both calls succeed and
  the session is refused afterwards.
- **IDN-S35** *(R37, R51)* GIVEN a member `sam`, WHEN a sign-in succeeds, THEN one audit record names
  the member, the time and the client address.


### 4.6 Sessions

- **IDN-S36** *(R39)* GIVEN a session created over HTTPS, WHEN the response headers are read, THEN
  the cookie carries `HttpOnly`, `Secure` and `SameSite=Lax`, and no response body contains its
  token.
- **IDN-S37** *(R40)* GIVEN a session unused for 14 days, WHEN it is used, THEN it is refused; GIVEN
  a session used daily but created 31 days ago, THEN it is also refused.
- **IDN-S38** *(R41)* GIVEN a signed-in member, WHEN a request that changes data is sent without the
  per-session token, or with a wrong one, THEN it is refused and nothing changes.
- **IDN-S39** *(R42, R44)* GIVEN a signed-in member `alex`, WHEN an Owner deactivates `alex`, THEN
  `alex`'s next request is refused and their sessions are gone.
- **IDN-S40** *(R43)* GIVEN a member signed in on two browsers, WHEN they list their sessions and end
  one, THEN the ended one is refused and the other still works.
- **IDN-S41** *(R18)* GIVEN a signed-in member, WHEN they change their password with the correct
  current password, THEN the other sessions are refused and the current one still works; WHEN the
  current password is wrong, THEN nothing changes.

### 4.7 Deactivation, reactivation and the viewer identity

- **IDN-S42** *(R45, R46)* GIVEN a deactivated member who recorded transactions, WHEN an Owner
  reactivates them, THEN the transactions are unchanged and the member signs in with their old
  password and role.
- **IDN-S43** *(R45)* GIVEN a household whose only active Owner is `sam`, WHEN an Owner attempts to
  deactivate `sam`, THEN it is refused, because the only Owner who could act is `sam` himself, whom
  `IDN-R10` forbids, and the household still holds one `ACTIVE` Owner.
- **IDN-S44** *(R48, R49)* GIVEN a member of household A and a member of household B, WHEN the member
  of A reads any account or transaction, THEN no row of household B appears in the answer, and a
  request that carries no viewer identity is refused.
- **IDN-S45** *(R50)* GIVEN a `VIEWER`, WHEN they read shared data, THEN it is returned; WHEN they
  attempt each write route, THEN each is refused by role, the refusal names `VIEWER`, and the body
  holds no money data.
- **IDN-S46** *(R47)* GIVEN the member list with one `ACTIVE` and one `DEACTIVATED` member, WHEN it is
  rendered, THEN each is distinguishable by its text and not by color alone.

### 4.8 Audit trail

- **IDN-S47** *(R51)* GIVEN a household with a role change, an invitation, a reset, a recovery, a
  deactivation, a lockout and a sign-in, WHEN an Owner reads the audit trail, THEN each act appears
  with its acting member and time.
- **IDN-S48** *(R52)* GIVEN an audit record, WHEN any route is used in an attempt to change or delete
  it, THEN no such route exists and the record is unchanged.
- **IDN-S49** *(R53)* GIVEN a `MEMBER` and a `VIEWER`, WHEN each asks to read the audit trail, THEN
  both are refused, and WHEN an Owner asks, THEN it is returned.

### 4.9 A member who is not signed in

- **IDN-S50** *(R54, R58)* GIVEN a browser that carries no session, WHEN it asks for `/insights`, THEN
  the checking state is shown and then the sign-in page, no screen of the shell is drawn at any point,
  and a successful sign-in returns the member to `/insights`.
- **IDN-S51** *(R54, R58)* GIVEN a browser that carries no session, WHEN it asks for the application's
  root, THEN the sign-in page is shown, and a successful sign-in lands the member on the Dashboard.
- **IDN-S52** *(R58)* GIVEN a browser that carries no session and a remembered page that is not a path
  of this application — an absolute URL, an address on another host, or one of the application's own
  sign-in, setup, invitation and reset pages — WHEN the member signs in, THEN the Dashboard is shown
  and no other address is.
- **IDN-S53** *(R55)* GIVEN an instance that holds no household (`IDN-R01`), WHEN any page of the
  application is asked for, THEN the setup page is shown and the sign-in page is not.
- **IDN-S54** *(R56)* GIVEN an API that does not answer while the application opens, WHEN it answers
  before the attempts are spent, THEN the shell and the page that was asked for are shown, the member
  is not asked to sign in, and no sign-in page appears at any point.
- **IDN-S55** *(R56)* GIVEN an API that does not answer at all, WHEN the attempts are spent, THEN the
  state names the failure, offers to try again, and does not offer to sign in.
- **IDN-S56** *(R57)* GIVEN a signed-in member whose session has ended, WHEN a screen's read is refused
  `401`, THEN the viewer identity is asked once more, and the member is taken to the sign-in page with
  the page they were on remembered; and GIVEN a member whose read is refused `401` by a fault that the
  second ask answers `200`, THEN the screen stays where it is and the member stays signed in.
- **IDN-S57** *(R57)* GIVEN a signed-in member, WHEN any page of the application is asked for, THEN
  that page is shown and no sign-in page appears — including the sign-in page itself, which sends them
  on to the page they asked for, or the Dashboard.
- **IDN-S58** *(R59)* GIVEN a signed-in member, WHEN they sign out from the member's menu, THEN the
  session ends, the sign-in page is shown, and everything cached about them is discarded; and WHEN they
  sign out from Settings → Your profile, THEN the same, so that a second member signing in at the
  same browser is shown their own figures and none of the first member's.

### 4.10 The acts that remove something ask first (`IDN-R60`, added 2026-12-12)

- **IDN-S59** *(R60, R21, R47)* GIVEN an active member and a pending invitation, WHEN *Deactivate* is
  pressed on the member, THEN the member is still active and a confirmation names them; and WHEN
  *Revoke* is pressed on the invitation, THEN its link still works and a confirmation names the
  invitation; and WHEN each confirmation's own press is made, THEN the member is deactivated and the
  invitation's link stops working; and WHEN *Sign out* is pressed on one of the member's own sessions,
  THEN that session is ended with no confirmation, because that act removes nothing from the household.
  *(Added on 2026-12-12 by `docs/amendments/000-vision-an-act-that-removes-asks-first.md`.)*

