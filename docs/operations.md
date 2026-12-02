# Operations

What an operator of a Spendle instance does by hand, and what each check proves. Everything that can
be automated is in `scripts/`; what is here is the part that needs a real outside system, a real
browser or a real decision.

Phase 9 (`specs/009-operations.md`) grows this file into the whole of the runbook. What phase 3 adds
is the first section, because a fake cannot prove the real configuration: the tests reach
`tests/support/simplefin_fake/`, which is a real HTTPS server on a loopback address, and no test can
prove that the SimpleFIN Bridge itself answers Spendle — a certificate chain, a subscription in good
standing and an Access URL that really works are all the outside world's facts.

---

## 1. The manual check against the real SimpleFIN Bridge

Run this once, on the machine that will hold the instance, after phase 3 is deployed and before the
phase is called finished. It takes about ten minutes and it is the only check in this repository that
touches a system nobody controls (`SYN-R05`).

**What it needs.** A SimpleFIN Bridge account whose subscription is current, and the bridge's own
site open in a browser. Nothing here is automated, and no credential is ever written down.

1. **The instance starts, and refuses to start without its key.** `docker compose up -d` and read
   `docker compose logs api worker`. The API logs its bind address and the worker logs that the day's
   job is running. Then unset `ENCRYPTION_KEY` and start again: the process must refuse to start and
   name the setting (`SYN-R10`, `OPS-R02`). Put it back.
2. **Sign in as the Owner and open Settings → Connections.** The item is the second one, and a
   Member's and a Viewer's Settings do not have it at all (`SYN-R01`, `SYN-R48`).
3. **Get a setup token from the bridge**, from the bridge's own site, into the clipboard
   (`SYN-R02`). Paste it into *Setup token* and press *Claim this token*.
   - **Expect:** a connection appears, the claim address is shown redacted to its host, and nothing
     else about the credential is on the page — no token, no Access URL, not masked (`SYN-R11`).
   - **If the bridge answers `403`:** the token has been used already, or is not valid. It is not
     retried; get a fresh one (`SYN-R04`).
4. **Press *Validate*.** One call is made, and the connection's state becomes *Active* — or
   *Payment due* if the bridge's subscription has lapsed, or *Needs re-attach* if the credential was
   refused (`SYN-R32`, `SYN-R33`). Read the sentence under the state: it is the one an Owner acts on.
5. **Open *Map accounts*.** The accounts the bridge reports are listed with their currencies. Map one
   to a new Spendle account — the form is the accounts area's own, so the name, the type, the
   visibility and the owner are Spendle's fields (`SYN-R15`). An account in a currency the household
   does not keep cannot be mapped, and the refusal names the currency (`SYN-R17`).
6. **Press *Sync now*.** The run is recorded and its counts are shown on *Run history*: added,
   updated, duplicates, rejected and snapshots written (`SYN-R47`). The linked account now has a
   balance and its transactions (`SYN-R24`, `SYN-R34` to `SYN-R39`).
   - **Expect:** transactions arrive dated in the household's own zone, and a second *Sync now* inside
     the hour is refused with the time the next one is allowed (`SYN-R22`, `SYN-R35`).
7. **Read the same run twice.** Press *Sync now* again an hour later, and check that the run reports
   the transactions it already has as duplicates rather than storing them twice (`SYN-R38`).
8. **Disconnect the connection**, and read what is left: the credential is gone, the audit trail holds
   one record, and the accounts it fed keep every transaction and their whole balance history
   (`SYN-R12`, `SYN-R13`).

**What this proves that the tests cannot.** That the real Bridge's TLS chain, its subscription state
and its own Account Set shape are all what `003` assumed: the fake answers the protocol as this
repository read it, and only a real connection can contradict that reading. If a step above disagrees
with `003`, the finding is an amendment under `docs/amendments/`, not a quiet change to the code.

**What it does not prove.** Nothing about a second aggregator (the port exists for one, and no
provider but SimpleFIN is implemented), nothing about pending transactions (version 1 does not fetch
them, `SYN-R25`), and nothing about a household with more than five connections (`SYN-R06`).
