# An amendment to `001-household-identity.md`: a member who is not signed in

**Status: approved by the user on 2026-12-08, and applied to `001-household-identity.md` in the same
change** (`PLAN.md`, D49, whose note is in section 7). This one does touch `/specs`: it adds six
numbered requirements (`IDN-R54` to `IDN-R59`) and nine scenarios (`IDN-S50` to `IDN-S58`) to
`001-household-identity.md`, in section 3.11 and section 4.9, where the file already keeps sign-in,
sessions and the viewer identity. It also settles one thing `IDN-R36` left open — what a member is
looking at *after* they sign out — which is why it is an amendment rather than a bug fix. The drawing
of it is `docs/mocks/phase-12-not-signed-in/`.

Nothing here changes the API. The backend already answers everything these rules need, and the point
of the amendment is that the *browser* must tell those answers apart.

---

## 1. The report

Reading the running application, the user asked for three things:

> *"It should be possible to determine if a user is authenticated or not. Unauthenticated users should
> be dropped into a sign-in page."*
>
> *"If API restarts invalidates something and the user has a cached session, there should be a way to
> retry the cached key to reauthenticate them so they don't go to the sign-in page."*
>
> *"After sign-in, the user should be put back to the page they were on, or be sent to the Dashboard
> page if it is unclear where they were before."*

Asked which of two readings the middle one meant, the user chose the first: **ride out restarts and
dropped connections, and do not build a long-lived credential that survives a session the server has
really ended.**

## 2. What the API already answers, and why the browser must not blur it

Four answers are possible when the application asks who is signed in, and they are not
interchangeable:

| The answer | What it means | What the member must see |
|---|---|---|
| `200` from `GET /api/me` (`IDN-R48`) | A live session is behind this request | The shell, and the page they asked for |
| `401 session_expired` | There is no live session: no cookie, an unknown token, one past `IDN-R40`, or a deactivated member (`IDN-R42`) | The sign-in page |
| `409 setup_required` | No household exists yet (`IDN-R01`) | The setup page |
| Anything else — no answer at all, `502`/`503`/`504`, a `500`, a body that cannot be read | The API has not answered the question | The failure, named, with the way to try again (`SPD-R27`) — and **never** the sign-in page |

**A restart does not end a session, and that is why the fourth row must not be read as the second.**
Sessions are rows in Postgres (`IDN-R38`); the browser holds only the token in an `HttpOnly` cookie
(`IDN-R39`), and the row is keyed by a hash of that token under `SESSION_SECRET`, which is a fixed
value from the environment. Restarting the API leaves the row and the secret as they were, so the
cookie the browser already holds still names a live session the moment the API is back. The key the
user asks for is already in the browser — retrying it means sending it again, once the API is
answering, and nothing else.

**What a restart does cause is a gap**, and the gap is what the member sees today as a failure. The
fourth row is therefore the whole of the second requirement: a member whose API restarted must be
carried through the gap, not signed out of it.

**What this amendment does not do** is bring a member back from a session the server has really
ended — a changed `SESSION_SECRET`, a restored database, an expiry, or a password change made
elsewhere. After those there is no row left, and the only way back without a password would be a new
long-lived credential issued at sign-in; that is a separate decision with its own security weight, and
the user declined it for now (decision 1).

## 3. The behaviour proposed

**Six new requirements, `001-household-identity.md` section 3.11:**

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
  sign a member out of a session that is alive.
- **IDN-R58** When the application is about to show the sign-in page in place of another page, it SHALL
  remember that page so that a successful sign-in returns the member to it, and it SHALL land the
  member on the Dashboard when there is no such page. The remembered page SHALL be a path within this
  application: an address that is not one — an absolute URL, an address on another host, or one of the
  application's own sign-in, setup, invitation and reset pages — SHALL be discarded in favour of the
  Dashboard. A member who is already signed in and asks for the sign-in page SHALL be sent on to the
  remembered page or the Dashboard, and SHALL NOT be shown the sign-in form.
- **IDN-R59** Signing out SHALL end the session (`IDN-R36`), SHALL leave the member on the sign-in
  page with no page to return to, and SHALL discard everything the application has cached about the
  member, so that no figure read for one member is ever shown to the next. The rule SHALL hold wherever
  the act is taken: the member's menu at the header's end, and the *Sign out* beside the sessions of
  `IDN-R43`.

**And the scenarios, `001-household-identity.md` section 4.9, "A member who is not signed in":**

- **IDN-S50** *(R54, R58)* GIVEN a browser that carries no session, WHEN it asks for `/insights`, THEN
  the checking state is shown and then the sign-in page, no screen of the shell is drawn at any point,
  and a successful sign-in returns the member to `/insights`.
- **IDN-S51** *(R54, R58)* GIVEN a browser that carries no session, WHEN it asks for the application's
  root, THEN the sign-in page is shown, and a successful sign-in lands the member on the Dashboard.
- **IDN-S52** *(R54, R58)* GIVEN a browser that carries no session and a remembered page that is not a
  path of this application — an absolute URL, an address on another host, or one of the application's
  own sign-in, setup, invitation and reset pages — WHEN the member signs in, THEN the Dashboard is
  shown and no other address is.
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
- **IDN-S57** *(R54, R58)* GIVEN a signed-in member, WHEN any page of the application is asked for,
  THEN that page is shown and no sign-in page appears — including the sign-in page itself, which sends
  them on to the remembered page or the Dashboard.
- **IDN-S58** *(R59)* GIVEN a signed-in member, WHEN they sign out from the member's menu, THEN the
  session ends, the sign-in page is shown, and everything cached about them is discarded; and WHEN they
  sign out from Settings → Profile & sessions, THEN the same, so that a second member signing in at the
  same browser is shown their own figures and none of the first member's.

## 4. What this changes, and what it does not

- **Changes, in `/specs`:** `001-household-identity.md` gains section 3.11 (`IDN-R54` to `IDN-R59`) and
  section 4.9 (`IDN-S50` to `IDN-S58`). **One scenario of this draft did not land as its own:** it had a
  tenth, `IDN-S59`, saying that a second member signing in at the same browser sees their own figures
  and none of the first's. That is what `IDN-S58`'s cache clause is *for*, and a scenario exists to have
  a test of its own, so the words were folded into `IDN-S58` rather than written twice. It is recorded
  here rather than dropped silently.
- **Changes, in the frontend:**
  - `frontend/src/lib/auth/returnTo.ts` (new) — reading, checking and writing the remembered page.
  - `frontend/src/app/SignedInGate.tsx` (new) — the ask, the checking state, the retry of `IDN-R56`,
    and the three landings.
  - `frontend/src/features/identity/useSignOut.ts` (new) — one sign-out for both places it is offered.
  - `frontend/src/app/routes.tsx` — a new `appRoutes` puts the shell behind the gate. `shellRoutes`
    stays exactly as it is, so `AppShell.test.tsx` keeps testing the shell it was written for.
  - `frontend/src/app/App.tsx` — one handler for failed reads and writes (`IDN-R57`).
  - `frontend/src/features/identity/SignInScreen.tsx` — the landing becomes the remembered page, or
    the Dashboard.
  - `frontend/src/features/identity/ProfileScreen.tsx` and `frontend/src/app/UserMenu.tsx` — both
    sign-out buttons become the same hook.
- **Does not change:** the API, in any route, status or code; the four answers of section 2; every
  money screen and every settings screen; the sign-in screen's own drawing and rules (`IDN-R34`,
  `IDN-R35`); the setup screen; `IDN-R43`'s sessions table; and `SETUP_LANDING`, which the setup screen
  keeps, because a household that has just been created has people to invite and no figures yet.
- **A long-lived credential is deliberately not built** (decision 1). Retrying a session the server
  has really ended is impossible without one, so `IDN-R40`'s limits and every other end of a session
  keep their present, properly final behaviour.

## 5. Decisions to approve

1. **Restarts and dropped connections are ridden out; a genuinely ended session is not.** Chosen by
   the user on 2026-12-08 over adding a "remember me" credential that would sign a member back in
   without a password. The credential would need a new requirement, a migration, its own rotatable
   secret, revocation beside `IDN-R43`'s sessions, an audit record and an opt-in, and it would
   override `IDN-R40` for whoever used it. It is not part of this change.
2. **The retry timings are a rule, not a constant in the code** — `IDN-R56`'s 1, 2, 4, 8 and 15
   seconds. `000-vision.md` section 7 says a threshold no child specification sets may not be chosen
   silently, and "how long before the application gives up on a restart" is exactly such a threshold.
3. **No new screen is added to the flow, and one is drawn that did not exist**: the state a member
   sees while the application is asking, and the state it shows when the ask cannot be made at all.
   Both are drawn in the frame of the screens before sign-in, because the shell is what the answer has
   not yet permitted (`docs/mocks/phase-12-not-signed-in/`).
4. **Signing out discards the cache.** This is a requirement rather than an implementation detail of
   the two buttons: without it the application would still hold one member's figures when the next one
   signs in at the same browser (`IDN-R59`).
5. **The remembered page is a path, and nothing else.** The guard of `IDN-R58` is the difference
   between "return the member to where they were" and "let a crafted link decide where a signed-in
   member is sent".



