# An amendment to `003-simplefin.md`: a redirect the Bridge sends, and what a failure says

**Status: approved by the user on 2026-12-08, and applied in the same change as the code and its tests.**
It added **two new requirements** — `SYN-R50`
(a redirect on the account read) and `SYN-R51` (what a failed call's sentence names) — and **amends
`SYN-R42` and `SYN-R47`** as section 4 writes them. It adds the scenarios `SYN-S47` to `SYN-S49`. No
screen changes, because a run's sentence is the API's and the Run history screen renders it verbatim
(`SYN-R47`). On approval it is recorded as **D54** in `PLAN.md`, and `specs/003-simplefin.md` is amended
in the same change that implements it.

This is written the way `docs/operations.md` section 8 asks: a real connection to the SimpleFIN Bridge
disagreed with what `003` assumed, and the finding is this file rather than a quiet change to the code.

---

## 1. The report

The member's report of 2026-12-08, with two screenshots. **Run history** shows the connection has failed
every scheduled sync since 6 December:

| Started | Outcome | What happened |
|---|---|---|
| 8 Dec 2026, 21:00 | Failed | The bank answered 307, which is not an answer Spendle accepts. |
| 8 Dec 2026, 06:01 | Failed | The bank did not answer: . |
| 7 Dec 2026, 06:01 | Failed | The bank did not answer: . |
| 6 Dec 2026, 15:50 | Succeeded | — |

**The SimpleFIN Bridge's access log** shows the Bridge was reached: one IP subnet
(`73.31.253.137`), first access 6 Dec 14:45, last access 8 Dec 21:01, and **five requests** in total.

Two things follow from the two screenshots, and they are two different defects. Both are places `003`
is silent rather than places the code contradicts what `003` says.

---

## 2. The two findings

### 2.1 A `307` is refused, and the reason the plan gave is about the wrong address

`spendle.sync.adapters.simplefin.SimpleFinProvider._send` builds its client with
`follow_redirects=False` and then reads every non-2xx as a refusal:

```python
if answer.status_code >= SERVER_ERROR:      # 500
    raise ProviderUnreachable(f"it answered {answer.status_code}")
if not answer.is_success:
    raise ProviderRefused(answer.status_code)   # a 307 lands here
```

`ProviderRefused(307)` becomes `AttemptOutcome.REFUSED` (`sync.domain.states.outcome_for_status`), which
is `NEEDS_ATTENTION` and is **not** retried (`may_be_retried` retries `UNAVAILABLE` alone). So the run
fails on its first try, exactly as the screenshot shows.

This is a deliberate decision, recorded in `PLAN.md`:

> **7. No redirect is followed.** `SYN-R05` allows no second request to the address that was called, so
> a `3xx` is a refusal rather than a request somewhere else.

The reasoning does not hold for this call. `SYN-R05` governs the **claim address** — the decoded setup
token's address — and the `307` arrived on the **Access URL's `/accounts`** resource, which is a
different address entirely:

- **`SYN-R04`** — *"Claiming SHALL be exactly one `POST` to the decoded claim address."*
- **`SYN-R05`** — *"Spendle SHALL NOT send any other request to the claim address, and SHALL NOT send
  the setup token anywhere else."*

Both are about the claim. Neither says anything about a redirect on the account read, and `003` says
nothing at all about a `3xx` from `/accounts`. What the outside world says: the SimpleFIN protocol
(`simplefin.org/protocol.html`, v2.0.0-draft) documents only **200 / 402 / 403** for `GET /accounts`, and
the Bridge's own developer guide reaches the endpoint with `curl -L` — i.e. the Bridge's reference client
follows redirects. A `307` from the real Bridge is therefore an answer the specification never
anticipated, and the client's blanket "no redirect" is stricter than anything `003` requires **of this
address**.

### 2.2 A failure's sentence is blank, and the part that would name it is thrown away

`_send` translates a transport failure like this:

```python
except httpx.TransportError as failure:
    raise ProviderUnreachable(str(failure))
```

The run record keeps `str(exception)` and nothing else
(`sync.application.connections.attempt_at_the_bank`, `SyncRun.failed`). When the transport error's own
message is empty, the sentence collapses to **"The bank did not answer: ."** — which loses the one fact
an operator needs: *which kind* of failure it was (a deadline that passed, a name that did not resolve, a
connection that was refused).

The screenshots say the 7 Dec and 8 Dec 06:01 runs **never reached the Bridge**, because the access log
counts five requests and they account for all of them:

- the claim `POST` and the validation `GET` (6 Dec),
- the sync at 6 Dec 14:45 and the sync at 6 Dec 15:50,
- the `307` at 8 Dec 21:00.

An attempt that reached the Bridge would have been counted; an attempt that failed *before* a connection
was made would not. So the two blank rows are a pre-connection failure — DNS or TCP connect — and the
empty sentence is the only trace it left. `003` never says a failed run's sentence must name the kind of
failure; it only says a failed run must have *a* sentence (`SYN-R44`'s own check refuses blank text, and
`"The bank did not answer: ."` is not blank enough to be refused).

---

## 3. The behaviour proposed

### 3.1 One redirect on the account read, and none on the claim

A sync's read of the Access URL's account set follows **at most one** redirect, and only when the
redirect's **target** is an `https` address that itself passes `SYN-R03` (the public-address rule). The
claim's `POST` still follows none: `SYN-R04` and `SYN-R05` are unchanged and are now read as being about
the claim address alone, which is what they always said.

Three reasons for the shape:

- **The target is a different address, so the address rule must judge it.** Following a `Location`
  without re-checking would let a crafted token or a compromised Bridge point a call at a machine inside
  the household's network — the exact thing `SYN-R03` exists to stop. So a redirect whose target is
  refused is `SYN-R03`'s own refusal (`AddressNotPublic` / `AddressNotResolvable`), raised before the
  second packet, not a call to it.
- **One hop, not a chain.** A redirect chain is a number of requests `003` has no rule for; a cap of one
  answers the Bridge's own case and keeps `SYN-R05`'s spirit — no unbounded walking. A second redirect
  is refused as the failure it is, not followed.
- **The claim does not move.** A `307` on the claim address would be a second request to the claim
  address, which `SYN-R04` and `SYN-R05` forbid; that case is left as it is.

### 3.2 A failure's sentence names the kind of failure

When an attempt fails at the transport, the sentence a run records names **what kind** of failure it was,
never a blank:

| The transport error | The sentence says |
|---|---|
| a deadline passed (`httpx.TimeoutException`) | the call did not finish inside the deadline |
| a connection could not be made (`httpx.ConnectError`) | a connection to the bank could not be made |
| a name that did not resolve | the bank's address could not be resolved |
| something else (`httpx.TransportError`) | the failure's own words, or its kind when it has none |

Nothing about credentials changes: the sentence is written through the log redactor and the run record
holds no URL (`SYN-R11`, `SYN-R49`), and this only makes `SYN-R42`'s existing "the sentence it was
recorded with" checkable.

---

## 4. What is amended, and what deliberately is not

**Added**

```diff
+ - **SYN-R50** A sync's read of the Access URL's account set (`SYN-R24`) SHALL follow at most one
+   redirect, and SHALL follow it only when the redirect's target is an `https` address that itself
+   passes `SYN-R03`. A target the rule refuses SHALL be `SYN-R03`'s own refusal, made before any request
+   to it, and a second redirect SHALL NOT be followed. Claiming (`SYN-R04`) SHALL NOT follow a redirect:
+   `SYN-R05` governs the claim address and it is unchanged.
+ - **SYN-R51** When a call fails at the transport (`SYN-R42`), the sentence the run records SHALL name
+   the kind of failure — a deadline that passed, a connection that could not be made, a name that did not
+   resolve — and SHALL NOT be blank (`SYN-R47`, `SYN-R49`).
```

**Amended**

```diff
- - **SYN-R42** A transport failure or a `5xx` answer SHALL be retried 3 times with increasing waits
-   within the same run, and after the last failure the connection SHALL be marked `NEEDS_ATTENTION`
-   and every stored row SHALL be unchanged.
+ - **SYN-R42** A transport failure or a `5xx` answer SHALL be retried 3 times with increasing waits
+   within the same run, and after the last failure the connection SHALL be marked `NEEDS_ATTENTION` and
+   every stored row SHALL be unchanged. The sentence the run is recorded with SHALL name the kind of
+   failure (`SYN-R51`), so a failure that carried no words of its own is still readable.
```

```diff
- - **SYN-R47** Each run SHALL be recorded with its connection, its start and end time, its outcome
-   (`SUCCEEDED` | `FAILED`), the counts of transactions added, updated and skipped as duplicates, the
-   count of balance snapshots written, and the error text when it failed.
+ - **SYN-R47** Each run SHALL be recorded with its connection, its start and end time, its outcome
+   (`SUCCEEDED` | `FAILED`), the counts of transactions added, updated and skipped as duplicates, the
+   count of balance snapshots written, and the error text when it failed. The error text SHALL name the
+   kind of failure (`SYN-R51`) rather than only a status or an empty message.
```

**Not amended**

- `SYN-R03`. The rule does not change; `SYN-R50` applies it to one more address, the redirect's target.
- `SYN-R04` and `SYN-R05`. The claim is still exactly one `POST` and nothing else. This amendment reads
  them as being about the claim address, which is what they say.
- `SYN-R23` and `SYN-R24`. The window and "balances and transactions together" are the same request and
  the same redirect; nothing about what is asked for moves.
- `SYN-R32`, `SYN-R33` and `SYN-R43`. A `402`, a `403` and an unreadable body are answers, not redirects,
  and each keeps its own outcome. Only a `3xx` gets `SYN-R50`'s new reading.
- `SYN-R44`. A failure still changes nothing.

---

## 5. The scenarios this adds

```diff
+ - **SYN-S47** *(R50)* GIVEN the fake server answering its account set with a `307` whose target is
+   another `https` address on the same fake, WHEN a sync runs, THEN exactly two `GET`s reach the
+   server — the first at the Access URL's `/accounts` and the second at the redirect's target — and the
+   run succeeds with the transactions the target reported.
+ - **SYN-S48** *(R50, R03)* GIVEN a `307` whose target is a loopback address, WHEN a sync runs, THEN
+   it is refused by the address rule, no request reaches the target, and the run is recorded as a
+   failure whose sentence names the address rule.
+ - **SYN-S49** *(R51, R42)* GIVEN a bank that accepts the connection and never answers, WHEN the run
+   fails after its retries, THEN the run's recorded sentence names the deadline that passed rather than
+   being blank, and the connection is marked `NEEDS_ATTENTION`.
```

`SYN-S04`, `SYN-S09`, `SYN-S22`, `SYN-S25`, `SYN-S29`, `SYN-S30`, `SYN-S31` and `SYN-S33` are unchanged
and keep proving their own cases: the claim is still one `POST` and no other; a `402`, a `403` and an
unreadable body still land where they did.

---

## 6. What this means for the code, said now rather than discovered

- **The client** (`spendle.sync.adapters.simplefin`): `_send` gains the two changes. For the account
  read, `follow_redirects` stays off but a single `3xx` (with a `Location`) is read by hand: the target
  is resolved and checked with the same `_refuse_a_non_public_address` the first address went through,
  and the second request is made only if the rule passes. The existing `httpx.BasicAuth` is applied to
  the second request as it is to the first — the credential is the Access URL's and the target is the
  same resource by the protocol's definition. The claim path is untouched.
- **The failure translation**: the `except httpx.TransportError` arm reads `httpx.TimeoutException` and
  `httpx.ConnectError` (and `socket.gaierror`-caused `ConnectError`) as named kinds, and falls back to
  `str(failure) or type(failure).__name__` so the sentence is never blank. `ProviderUnreachable` and
  `ProviderAnswerUnreadable` keep their shapes; only the words improve.
- **The fake** (`tests/support/simplefin_fake/server.py`): it gains a knob — `accounts_redirect` — so a
  test can make the account `GET` answer `307` with a `Location`, at a target the test chooses (another
  path on the fake, or a loopback address for `SYN-S48`). The `delay` knob already meets `SYN-S49`.
- **No schema, no route, no screen changes.** The run record holds one more readable sentence and nothing
  new; Run history renders whatever the API says (`SYN-R47`), so no store, no API shape and no React
  component moves. Because the change is data the screen already draws, **no new mock is drawn**; the one
  mock whose example is a failure sentence (`docs/mocks/phase-03-simplefin/run-history.html`) is re-worded
  to the new sentence and re-rendered, and `docs/operations.md` section 8 gains a line telling an operator
  that a `307` is now followed.

### How it is verified: RED, then GREEN

1. **RED**, run and recorded in `PLAN.md` before any change:
   - `backend/tests/unit/sync/test_provider.py` — `test_SYN_S47_a_307_on_the_account_read_is_followed`
     and `test_SYN_S48_a_307_to_a_refused_target_is_refused` (against the fake, `FakeBank`), and
     `test_SYN_S49_a_deadline_names_itself` (using `delay` past the client's deadline).
2. **GREEN** — the two edits in section 6.
3. The slice gate over those files, then the phase gate `scripts/check.sh` with zero failures, since a
   change to the provider is a core-path change.

---

## 7. The alternatives not taken, and why

- **Follow redirects everywhere by flipping `follow_redirects=True`.** Simplest, and rejected: it would
  also follow a redirect on the claim `POST` (against `SYN-R04`/`SYN-R05`) and would follow a `Location`
  to *any* address with **no** `SYN-R03` check — turning a redirect into a live SSRF hole. The one-hop,
  rule-checked follow is the smallest change that keeps every existing invariant.
- **Move the 307 into a state of its own (a new `AttemptOutcome`).** Rejected for now: a redirect is not a
  terminal condition, it is a normal step of fetching a resource the protocol's own client (`curl -L`)
  takes; following it is a better answer than recording it, and it needs no sixth state, no migration and
  no new state sentence.
- **Retry the 307 instead of following it.** Rejected: a `307` is a definite instruction where to go, not
  a bank having a moment, and `SYN-R42`'s retry budget is for a bank that did not answer. Retrying the
  same address would get the same redirect.
- **Leave the blank sentence and only fix the redirect.** Rejected: the screenshots show the *other*
  failure is the one that reads as nothing at all, and a run record that says "The bank did not answer: ."
  is the one thing `SYN-R47`'s error-text column exists to prevent. It is one line of code and it is the
  difference between a diagnosable failure and a silent one.

---

## 8. Corrections made while implementing it, 2026-12-08

Three things the sections above had narrower than the code that satisfies them, all said out loud
rather than left for a reader to find:

1. **"The target is a different address" is load-bearing in section 3.1, and `SYN-S47`'s target is not
   one.** `SYN-S47` redirects to *another path on the server that was called* — the same host and port,
   so the same address, which the read had already judged before its first request. The address rule is
   applied to the redirect's target when the target's host and port differ from the called address's,
   and not when they are the same, which is what makes `SYN-S47` (followed) and `SYN-S48` (refused) two
   real and different cases rather than one case written twice. `SYN-S47` now says "another address on
   the server that was called" for that reason.
2. **`SYN-S48`'s last clause needed a third code change.** It says the run is *recorded* as a failure
   whose sentence names the address rule — and section 6 lists only two edits in the client and the
   fake's knob. `spendle.sync.application.connections.attempt_at_the_bank` caught three of the port's
   refusals and not an address refusal, so an `AddressNotPublic` raised during a sync escaped it
   uncaught: no run row, no state, no sentence. It now reads an address refusal as a failed attempt, in
   the same way a refused status is one. That was a live hole as well as `SYN-S48`'s other half — the
   Access URL is checked for `SYN-R03` on **every** call, so a name that starts resolving to a private
   address after it was claimed would have taken the sync down rather than being recorded.
3. **The test-only setting exempts the address the caller named, and not one a server chose.** With
   `SIMPLEFIN_ALLOW_LOCAL_ADDRESSES` on, the named address is exempt so the fake can stand in for the
   Bridge, but a redirect's target at a *different* address is still judged by `SYN-R03`. That is
   `SYN-R03`'s own words applied to `SYN-R50`'s new address, and it is what lets `SYN-S47` and `SYN-S48`
   both be provable in one run.

