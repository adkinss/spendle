# Phase 12 mocks — a member who is not signed in

This folder is a **revision of phase 1's entry to the application**, not a new feature phase. Phase 1
built the screens before sign-in as addresses a member reaches by typing them
(`docs/mocks/phase-01-identity/`); this sheet draws the gate that sends a member there, the state it
shows while it asks, and the two states it shows when the API cannot be asked at all. It is the
drawing of `docs/amendments/001-household-identity-a-member-who-is-not-signed-in.md`, and **approval of
this folder is the gate before any frontend code changes** (`.clinerules` section 7).

## How they are rendered

```
scripts/render-mocks.sh docs/mocks/phase-12-not-signed-in
```

Each page becomes three PNGs: the page alone at 1440x900, the page inside a browser-window frame
(`*.frame.png`), and the page at a narrow phone width (`*.phone.png`). Headless Firefox does the
rendering in a throwaway container, so nothing is installed on the host (`OPS-R01`). The tokens, the
font, the shell, the buttons, the panels, the banners and the skeleton shapes are
`../phase-00-foundation/`, and the auth frame, the fields and the sign-in page's own classes are
`../phase-01-identity/` — linked rather than copied, so the sheets cannot drift apart.

## The pages

| Page | What it shows | Requirements it answers to |
|---|---|---|
| `checking.html` | The moment between asking for a page and the API answering who is signed in: the brand, one column the width of a form, the state named in words, and the shape of the sign-in form beneath it | `IDN-R54` (the shell is drawn only for a `200`), `IDN-R58`, `SPD-R25`, `SPD-R37` |
| `checking-light.html` | The same page with the theme changed and nothing else, so the two captures differ in exactly the thing under review | `SPD-R35` (dark first, a light theme from the same tokens), `SPD-R34` |
| `reconnecting.html` | The API has not answered, so the page is asking again on its own — a count of the attempts, the seconds to the next one, and a way to try now | `IDN-R56` (the timings, and the promise never to sign anyone out for a failure that is not an answer), `SPD-R27` |
| `no-answer.html` | The same screen once the attempts are spent: the failure named, the way to try again beside it, and still no offer to sign in | `IDN-R56`, `SPD-R27` |
| `landed.html` | Where a member who is not signed in ends up, and where signing out lands them: the approved sign-in page in its ordinary state, with the flow — the page asked for, the refusal, this page, the page remembered in the address, and the page signing in returns to | `IDN-R54`, `IDN-R58`, `IDN-R59`, `IDN-R34` |

Supporting files: `signin.css` (the sheet's own classes — the checking state, the retry line and the
flow strip — every value a token of `../phase-00-foundation/tokens.css`).

## Decisions to approve, all reversible

1. **The checking state, and both states of the unanswered ask, are drawn in the frame of the screens
   before sign-in** — not inside the shell. The shell is what the answer has not yet permitted: for a
   member with no session every control in it leads nowhere, so drawing it on hope is a navigation to
   nowhere (`SPD-R34`).
2. **Each state is named in words**, with a sentence under it, and the skeleton or the count is a
   second, quieter signal rather than the only one. A spinner alone names nothing (`SPD-R37`), and a
   blank page says nothing at all (`SPD-R25`).
3. **An unanswered ask is retried, and is never read as a sign-out.** This is the decision worth
   arguing about. One rule — every failure lands on sign-in — is simpler to write and would pass a
   test; it would also end the session of a member who was signed in perfectly well, every time the API
   restarted, because a restart does not end a session at all (`IDN-R38`, `IDN-R39`) — only the gap it
   opens has to be survived. The attempts are 1, 2, 4, 8 and 15 seconds (`IDN-R56`).
4. **The retries are visible, and a member can also try at once.** The count and the countdown say the
   page has not given up; *Try again now* means a member who knows the API is back does not have to
   watch a countdown (`IDN-R56`).
5. **The page asked for rides in the address as `?next=`, and only a path of this application is ever
   remembered.** An absolute URL, another host, or one of the application's own sign-in, setup,
   invitation and reset pages is discarded for the Dashboard, so a crafted link cannot choose where a
   signed-in member is sent (`IDN-R58`).
6. **Signing out lands on this page with nothing remembered, and discards the cache** (`IDN-R59`). Both
   ways to sign out — the member's menu and the *Sign out* beside the sessions of Profile & sessions —
   end at the same page by the same hook.
7. **The landing itself is phase 1's sign-in page, unchanged.** This sheet draws it because the arrival
   is what the amendment changes, not because anything about the screen does. Phase 1's sheet remains
   its reference.
