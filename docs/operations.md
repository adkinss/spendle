# Operations

The runbook of a Spendle instance (`specs/009-operations.md`): how it is started, upgraded, backed up
and restored, and what an operator does by hand. Everything that can be automated is in `scripts/`;
what is here is the part that needs a real outside system, a real browser, a real decision — or a
human who has to know something before they need it.

The sections below that are required by a requirement rather than written for convenience each say
which one, and `backend/tests/unit/test_operations_docs.py` holds this file to them: `OPS-R01`'s one
command, `OPS-R08`'s upgrade path, `OPS-R04`'s reverse-proxy setup, `OPS-R05`'s HTTPS, `OPS-R20`'s two
credentials in a backup and `OPS-R21`'s key kept outside one. The others — what runs by itself, how to
take a backup, how to put one back, the manual check against the real Bridge, the manual check against
a real model provider, and the manual check against a real PayPal account — are here because an
operator needs to read them, and no requirement asks for them.

---

## 1. Starting it: one command

A clean checkout comes up with this and nothing else (`OPS-R01`, `OPS-S01`):

```
docker compose --profile app up -d
```

Copy `.env.example` to `.env` first and edit the copy: the dummies in it are valid shapes, so the
instance starts on them, and the two secrets in it are the ones to replace (`OPS-R03`). Then open
**http://localhost:8080** — the setup page — and make the household's first Owner.

**Nothing is installed on the host.** Every part of the instance is a container built from an image
pinned by version: the database, the API, the worker, the web server, and the toolchain the tests
run in. Docker and Docker Compose are all a machine needs (`SPD-R32`, `OPS-R01`).

**What `--profile app` means.** Without it Compose starts only the throwaway test database; the
`app` profile is what brings up `postgres`, the migration step, the API, the worker and the web
server.

**What happens in what order.** `postgres` becomes healthy, then `migrate` runs — it makes the schema
and the role `DATABASE_URL` names, and it is safe to run again — then `api` and `worker` start, and
`web` serves the browser's side and proxies `/api` to the API. Compose enforces that order: the
application's two processes wait for the migration step to finish rather than meeting a schema that
is not there yet.

**Reading what happened.** `docker compose logs api worker` is where a refusal is: a setting that is
missing or unusable stops the process with a sentence naming it (`OPS-R02`), and the container exits
non-zero rather than running half-configured.

**Stopping it.** `docker compose --profile app down` stops the instance and keeps the data volume;
`down -v` removes the data as well, which is a decision rather than a step.

---

## 2. Upgrading it

**An upgrade is three steps, and a downgrade is not one of them** (`OPS-R08`). The instance refuses
to start against a schema that is not the one its image expects (`OPS-R06`), so the migration step
below is not optional, and neither is the order.

1. **Pull the new pinned images.** Get the new code, then rebuild Spendle's own images and pull the
   pinned base images they are built from:

   ```
   git pull
   docker compose --profile app build --pull
   ```

   Nothing here installs anything on the host (`OPS-R01`).

2. **Run the migration step.**

   ```
   docker compose --profile app run --rm migrate
   ```

   It prints the database and the revision it is now at (`OPS-R07`), and it is safe to run again:
   a migration already applied changes nothing (`OPS-S07`). Skipping this step leaves the API and
   the worker refusing to start, each naming the two revisions they disagree about.

3. **Start.**

   ```
   docker compose --profile app up -d
   ```

**Did it work?** `curl -s http://localhost:8080/readyz` answers
`{"status":"ok","checks":{"database":"ok","schema":"ok"}}` on a ready instance — the `schema` part
is the migration step's own result (`OPS-R09`). A `503` names the part that failed and carries
nothing else: no household's data, no setting's value (`OPS-R10`, `OPS-R11`). *Why* a part failed is
in the log, as it is for everything else here: `docker compose logs api worker`.

**A downgrade is not supported.** Every revision in this repository refuses one, with a sentence
saying what to do instead, so there is no command that steps a database back to an earlier schema,
and `alembic downgrade` is not one to reach for. The way back from an upgrade is the dump a backup
taken before it holds (`OPS-R18`): restore that, put the previous images back, and start. Plan an
upgrade as something to go forward with deliberately rather than something to undo.

**Where the time of each migration is recorded.** The step writes one row per revision the database
has been brought to, holding the instant it first arrived there (`OPS-R07`):

```
docker compose --profile app exec postgres psql -U spendle -d spendle -c \
  'SELECT revision, applied_at FROM migration_records ORDER BY applied_at'
```

The row a revision already has is never changed, which is what makes a second run of the step a
no-op (`OPS-S07`).

---

## 3. What runs by itself

The `worker` container runs the jobs nobody clicks for (`OPS-R12`), and it is the only container that
does. Each job runs **once a day**, at the hour the household set (`OPS-R32`), in the household's own
time zone (`SPD-R06`) — so an Owner changing an hour in the settings changes when the work happens, and
nothing else does. Four jobs run: the daily sync of every connection and the insights run that reads
what the sync stored, both at the household's **sync hour**; and the backup and the retention pass that
prunes old backups, both at its **backup hour** (section 4).

**One run of one job at a time, however many workers there are** (`OPS-R13`). Two `worker` containers
are safe together: each takes that job's own lock in PostgreSQL before it runs it, and the one that
does not get the lock does nothing at all rather than waiting or working twice.

**A day missed while the instance was stopped is not lost** (`OPS-R14`). Nothing has to be started by
hand: when the instance comes back, the first pass finds the job's last run older than the household's
hour and runs it once — one run, not one for each hour the instance was down.

**Every run is recorded, and so is every failure** (`OPS-R15`). `job_runs` holds a row per run, and a
job that failed is a row carrying the words it failed with. The worker also logs that failure at
`warning` with its stack trace — that is what `docker compose logs worker` is for — and goes on to the
next job rather than stopping. Nothing deletes these rows: the application's role may read them and may
not update or delete them.

```
docker compose --profile app exec postgres psql -U spendle -d spendle -c \
  'SELECT job, started_at, finished_at, failure FROM job_runs ORDER BY started_at DESC LIMIT 20'
```

---

## 4. Backing it up, and the key you must keep

**A backup is two files, and the worker takes one a day** (`OPS-R18`). It runs at the household's own
backup hour (section 3) into the `backups` volume, and an operator can take one at any time — the same
backup, through the same code — with:

```
docker compose --profile app exec worker spendle backup
```

It writes a `<name>.dump`, the whole database as plain SQL, and a `<name>.manifest.json` naming the
spendle version, the schema revision, the time it was taken and the dump's SHA-256 (`OPS-R17`). The
command prints both names and the checksum, so a backup can be checked by hand:

```
docker compose --profile app exec worker sha256sum /backups/<name>.dump
```

**Where they live, and how to get one off the machine.** The files are in the `backups` volume, which
survives `docker compose down` and does not survive `down -v`. Copying one out is `docker compose cp`,
which works whether or not the container is running:

```
docker compose --profile app exec worker ls -l /backups
docker compose --profile app cp worker:/backups/<name>.dump .
docker compose --profile app cp worker:/backups/<name>.manifest.json .
```

**The last fourteen are kept** (`OPS-R19`). The retention pass runs straight after the backup,
deletes the oldest beyond fourteen, and never the newest: that is a fortnight of daily backups, still
one a day whatever the household's backup hour is. A file that is not a backup — a dump with no
manifest, which is what a backup that failed part way leaves — is left where it is and named in the
worker's log rather than deleted.

**A backup holds no encryption key, and that is deliberate** (`OPS-R20`, `OPS-R21`). Every
connection's credential is in it only in the encrypted form the database stores it in — the SimpleFIN
Access URL, and a PayPal connection's client ID and secret (`PPL-R05`) — and `ENCRYPTION_KEY` is not in
it at all. **The key is kept outside the backup: in your password manager, and in a copy of `.env` that
is not on the machine running the instance.** Losing the key does not lose the household's data — the
accounts, the transactions and every balance are all there — but it makes each connection's stored
credential unreadable, so the connection is shown as **Needs re-attach** (`SYN-R33`) and the credential
has to be entered again: a SimpleFIN Access URL from the Bridge, or a client ID and secret from PayPal
(section 12). Nothing can recover it, which is why the key belongs somewhere other than the machine it
encrypts.

**A backup that cannot be written is recorded as a failure and deletes nothing** (`OPS-R22`). The
worker writes the failed run to `job_runs` (`OPS-R15`) with the tool's own words in it, so
`docker compose logs worker` and the query in section 3 both say what happened; and the retention pass
that follows finds the same number of backups it found yesterday, because a backup that did not finish
is not counted as one.

---

## 5. Restoring it

**A restore is one command, and it checks before it writes** (`OPS-R23` to `OPS-R25`). It runs in the
migration step's container, because emptying a schema and replaying a dump into it are the owner's
acts — that is the one service given `DATABASE_OWNER_URL` — and that service mounts the `backups`
volume read-only, so a dump the worker wrote can be named by its path:

```
docker compose --profile app run --rm migrate spendle restore /backups/<name>.dump
```

**What it refuses, and what an operator does about it.**

- **A dump that is not its manifest's** (`OPS-R23`). Both digests are printed; a mismatch means the
  file has changed since the backup was taken, and the copy that matters is the one the manifest was
  written for. `sha256sum` on the host is the same check by hand.
- **A schema revision this version does not know** (`OPS-R23`). The dump was written by a different
  version of spendle — later, for every case worth refusing — and no migration in *this* image
  reaches it. Put the version that took the backup back, and restore with that.
- **A database that already holds data** (`OPS-R24`). The refusal names how many members and
  transactions it found; `--replace` is what says writing over them is meant:

  ```
  docker compose --profile app run --rm migrate spendle restore /backups/<name>.dump --replace
  ```

**What it does when it writes.** The `public` schema is emptied and the dump is replayed into it in
*one* transaction, so a dump that fails half way leaves the database exactly as it was. The migration
step then runs (`OPS-R07`): it brings the restored data to the schema this version expects, records
the revision and grants the application's role its rights. The command prints what it restored and
the revision the schema is now at (`OPS-R25`).

**Restart the instance afterwards.** The restore empties the schema under a running API, whose pooled
connections are then looking at tables that were dropped and made again — so a deployment restores
with the instance stopped, or restarts it:

```
docker compose --profile app up -d
curl -s http://localhost:8080/readyz
```

`readyz` answering `{"status":"ok",...}` is the end of the round trip: it reads the schema, so it is
only ok once the restored database is at the revision the images expect (`OPS-R09`).

**The backup taken before an upgrade is the way back from one** (section 2). Restore that dump, put
the previous images back, and start: this command's migration step is what makes the restored data
the schema those images expect. The key is a separate matter and is not in the dump — if the restore
runs on a machine whose `ENCRYPTION_KEY` is not the one the backup was taken with, every connection
is shown as **Needs re-attach** (`OPS-R20`, `OPS-R21`), and the connections have to be attached again.

---

## 6. Behind a reverse proxy, with HTTPS

**By default the instance listens on the loopback address only** (`OPS-R04`): `API_BIND` unset is
`127.0.0.1`, so nothing outside this machine can reach it. Serving a household over a network means
putting a reverse proxy in front of it, and that proxy terminates HTTPS.

The instance ships one (`docker/nginx.conf`), inside the `web` container, and it publishes its port
on the loopback address: reach it through your own proxy, or publish its port on an address of your
choosing. Your proxy passes three headers on, and the third is the one that matters here:

```
proxy_set_header Host $host;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
```

**`X-Forwarded-Proto` is how the application knows a request arrived over HTTPS.** `IDN-R39` makes
the session cookie `Secure` when, and only when, the request was secure — so a proxy that drops that
header produces an instance whose cookies are not marked `Secure`, and the browser will then send
them over a plain connection. The shipped `nginx.conf` sets it; a replacement must too.

**Set `APP_BASE_URL` to the address the household uses**, with no path — `https://spendle.example`.
It is what the invite and reset links an Owner copies are built from (`IDN-R19`, `IDN-R27`), so a
wrong value produces links that do not work rather than a refusal.

---

## 7. An instance reachable from the internet needs HTTPS

**`APP_ENV=production`, a public address, and HTTPS in front. Do not expose Spendle over plain
HTTP.** `OPS-R05` states it and it is worth repeating with the reason: the session cookie is only
marked `Secure` when the request arrived over HTTPS (`IDN-R39`), so over plain HTTP a session token
travels in the clear and a network on the path can read it. There is no second protection — Spendle
has no separate token the browser keeps away from the wire.

`APP_ENV=development` is the exception, and it is for one machine: it allows plain HTTP and a
loopback address. An instance set to `development` while reachable from elsewhere is a
misconfiguration, and nothing in the application will stop it.

---

## 8. The manual check against the real SimpleFIN Bridge

Run this once, on the machine that will hold the instance, after phase 3 is deployed and before the
phase is called finished. It takes about ten minutes and it is the only check in this repository that
touches a system nobody controls (`SYN-R05`). It is also the section phase 3 wrote, because a fake
cannot prove the real configuration: the tests reach `tests/support/simplefin_fake/`, which is a real
HTTPS server on a loopback address, and no test can prove that the SimpleFIN Bridge itself answers
Spendle — a certificate chain, a subscription in good standing and an Access URL that really works are
all the outside world's facts.

**What it needs.** A SimpleFIN Bridge account whose subscription is current, and the bridge's own
site open in a browser. Nothing here is automated, and no credential is ever written down.

1. **The instance starts, and refuses to start without its key.** `docker compose --profile app up -d`
   (section 1) and read `docker compose logs api worker`. The API logs its bind address and the day's
   job is running. Then unset `ENCRYPTION_KEY` and start again: the process must refuse to start and
   name the setting (`SYN-R10`, `OPS-R02`). Put it back.
2. **Sign in as the Owner and open Settings → Connections.** The item is the third one — Household and
   Export come before it — and a Member's and a Viewer's Settings do not have it at all (`SYN-R01`,
   `SYN-R48`).
3. **Get a setup token from the bridge**, from the bridge's own site, into the clipboard
   (`SYN-R02`). On Settings → Connections, press the **SimpleFIN Bridge** tile in the *Add connection*
   box, which opens that service's own page (`SYN-R55`); paste the token into *Setup token* and press
   *Connect*.
   - **Expect:** the claim lands on the new connection's **Edit** page, where the connection is
     staged — not checked yet — with *Check connection* offered, and nothing about the credential is
     on any page: no token, no Access URL, not masked (`SYN-R08`, `SYN-R11`). The address the bridge
     answered with is not drawn on any page (`SYN-R54` to `SYN-R57`), so a check that looks for it
     there is looking for something the pages do not show.
   - **If the bridge answers `403`:** the token has been used already, or is not valid. It is not
     retried; get a fresh one (`SYN-R04`). The refusal is drawn under the field (`SYN-R55`).
4. **Press *Check connection* on the connection's Edit page.** It is offered while the connection has
   never been checked, and it makes one call. The connection's state becomes *Active* — or *Payment
   due* if the bridge's subscription has lapsed, or *Needs re-attach* if the credential was refused
   (`SYN-R32`, `SYN-R33`). Read the sentence under the state: it is the one an Owner acts on. Until it
   is pressed the connection is staged, and *Remove* is what deletes it — beside *Disconnect*, in the
   panels that stand apart from the rest (`SYN-R08`, `SYN-R57`).
5. **Find *Choose accounts* on the same Edit page.** It is one of that page's panels, below the name
   and the setup token (`SYN-R57`). The accounts the bridge reports are listed with their currencies.
   Map one to a new Spendle account — the form is the accounts area's own, so the name, the type, the
   visibility and the owner are Spendle's fields (`SYN-R15`). An account in a currency the household
   does not keep cannot be mapped, and the refusal names the currency (`SYN-R17`).
6. **Press *Sync now*.** It stands on the connection's row in the table and on the connection's *View*
   page (`SYN-R54`, `SYN-R56`). The run is recorded and its counts are shown in the *Sync history*
   panel at the foot of the *View* page: added, updated, duplicates, rejected and snapshots written
   (`SYN-R47`). The linked account now has a balance and its transactions (`SYN-R24`, `SYN-R34` to
   `SYN-R39`).
   - **Expect:** transactions arrive dated in the household's own zone, and a second *Sync now* inside
     the hour is refused with the time the next one is allowed (`SYN-R22`, `SYN-R35`).
   - **If the bridge answers a `307`:** Spendle follows it once, to the address the answer names, and
     the sync carries on (`SYN-R50`). The address it is sent to is judged by the same rule as the one
     the connection was claimed with (`SYN-R03`), so a redirect that points inside the household's
     own network is refused before anything is sent to it rather than followed — and a *second*
     redirect is refused rather than walked.
   - **If a run fails:** read its sentence in the *Sync history* panel on the *View* page before doing
     anything else. It names the kind of failure — a deadline that passed, a connection that could not
     be made, a name that could not be resolved — or the bank's own words, and it is never blank
     (`SYN-R42`, `SYN-R51`).
7. **Read the same run twice.** Press *Sync now* again an hour later, and check that the run reports
   the transactions it already has as duplicates rather than storing them twice (`SYN-R38`).
8. **Disconnect the connection from its Edit page**, in the panel that stands apart from the rest, and
   press the confirmation's own press: nothing is sent until it is (`SYN-R12`, `SPD-R38`). Then read
   what is left: the credential is gone, the audit trail holds one record, and the accounts it fed keep
   every transaction and their whole balance history (`SYN-R12`, `SYN-R13`). The *View* page offers
   *Read the accounts* in place of *Sync now* (`NAV-R17`), and Edit reads its token form as
   **Reconnect** (`SYN-R13`).

**What this proves that the tests cannot.** That the real Bridge's TLS chain, its subscription state
and its own Account Set shape are all what `003` assumed: the fake answers the protocol as this
repository read it, and only a real connection can contradict that reading. If a step above disagrees
with `003`, the finding is an amendment under `docs/amendments/`, not a quiet change to the code.

**What it does not prove.** Nothing about PayPal, which is a provider of its own behind the same port
and has a check of its own (section 12), nothing about pending transactions (version 1 does not fetch
them, `SYN-R25`), and nothing about a household with more than five connections (`SYN-R06`).

---

## 9. The household's own settings, the trail, the export, and what the log holds

**The settings are five, every member reads them, and only an active Owner changes them**
(`OPS-R32`, `OPS-R35`). *Settings → Household* holds the household name, the display time zone, the
daily sync hour, the backup hour and the detailed-logging switch. A Member and a Viewer see the same
five and are refused, by role, when they try to write one (`IDN-R11`, `IDN-R50`). The currency is not
among them: `IDN-R03` fixes it at USD for this version, so no screen offers it.

Two of the five decide *when* the instance works rather than how it looks: the sync hour and the
backup hour are the hours section 3's jobs run at, in the household's own zone (`OPS-R16`), so
changing one changes when the work happens and nothing else does.

**Every change is recorded, and a change that moves nothing is not** (`OPS-R34`). *Settings → Activity
log* holds it, newest first, with the member behind the act and, for each setting that moved, its
old value beside its new one. A submission that leaves every setting as it was writes no record at
all, because a record of no change would read as one that happened.

**Changing the display time zone takes two steps** (`OPS-R33`). The first shows what will move — the
month boundaries, the two job times and the days-remaining figures, old value beside new — and the
change is saved only when it is confirmed separately. It is not ceremony: a period boundary is the
household's own midnight (`SPD-R06`), so a zone change moves which day a late-evening transaction
falls in and how many days a month's figures are spread over.

**The audit trail is paged and filtered, and it is read-only** (`OPS-R36`). Narrow it by act, by the
member behind it and by a range of dates; page through the rest. Nothing anywhere in the application
adds, edits or deletes a record: a record is what the use case that acted left behind (`IDN-R52`),
and the application's own database role may not update or delete one.

---

## 10. The export, and what the log holds

**Any member can take away everything they may read, as a ZIP of CSV files** (`OPS-R27`).
*Settings → Export* is the one settings page a Viewer uses, and it is theirs to use: the archive
holds exactly the rows that member may read and no row of an account they may not (`OPS-R28`). An
Owner's export additionally holds the member list — without a password hash or a token hash — the
household's settings and the audit trail (`OPS-R29`, `OPS-R30`). Exporting the same data twice
produces the same rows in the same order (`OPS-R31`), and the README beside the CSVs describes every
column.

**The log is structured lines on the container's output, and it is read with `docker compose`**
(`OPS-R37`):

```
docker compose --profile app logs api worker | tail -50
docker compose --profile app logs -f worker
```

One JSON object per line, holding the time, the level, the logger, the message and whatever fields
the line was given, written at `LOG_LEVEL` (`info` by default). **Every credential is redacted at
every level**, and a connection string's password is scrubbed wherever it appears — in a message, in
a field and in a stack trace — so a log can be pasted into a bug report without being read first.

**At the normal level a line carries no transaction description, no amount, no account name and no
institution name.** Those figures are the household's own data: they live in the database and in the
member's own screens, and the log holds identifiers and counts instead. What a line does carry is
enough to answer "did the job run, and what did it come to" — the run's counts, the job's name, the
probe that failed.

**Turning the detail up is a setting, not an environment variable** (`OPS-R38`). *Settings →
Household*'s **detailed logging** switch raises the level for the whole instance: the household's own
figures appear in the fields of the lines that were already being written, which is what makes it
useful for diagnosing a sync against real data. Three things about it are worth knowing before it is
turned on:

- **The act is recorded** (`OPS-R34`): *Settings → Activity log* shows who turned it on and when, so
  a raise in detail is never invisible.
- **Credentials stay redacted.** *Still redacted*, at the raised level as much as at the normal one:
  the switch raises what a line may carry about a household's money, never what it may carry about a
  credential.
- **It takes effect on the next line, in both processes.** The API and the worker each read the
  setting as they start and follow it when it changes — so a process that was already running writes
  at the new level straight away, and no restart is needed either way.

Turn it off again when the debugging is done. The level is the household's, so it is on for every
member and every process until an Owner turns it off.

---

## 11. The manual check against a real model provider

Run this once, on the machine that will hold the instance, after phase 10 is deployed and before
narration is called finished. It is the second check in this repository that touches a system nobody
controls, and it is a manual step rather than a test (`LLM-R29`): the tests reach
`tests/support/llm_fake/`, a standard-library server on a loopback address (`LLM-R27`), and **this
step is never part of the automated gate** (`LLM-R26`) — nothing in the suite calls a service, and
nothing here is called by the suite.

What a fake cannot prove is that a real service answers Spendle: its own address shape, its own model
names, its own refusals, its own token counts and its own willingness to invent a figure are all the
outside world's facts. The fake answers the protocol as this repository read it (`LLM-R06`), and only
a real call can contradict that reading.

**What it needs.** An account with a provider that offers an OpenAI-style chat completion endpoint —
a public service, or a model on this network such as Ollama or llama.cpp (`LLM-R06`) — and its base
URL, its model name and its API key. Nothing here is automated, and the key is never written down:
it is typed into the form and stored encrypted (`LLM-R08`), and no route ever returns it (`LLM-R05`).

1. **See what would be sent before turning anything on.** *Settings → AI summaries*, signed in as an
   Owner: fill in *Service address*, *Model* and *Key*, then press *Review and turn on…* — and read
   the preview, which *Turn on* then accepts.
   - **Expect:** the month's category totals, the forecast's figures, the bills and the insights, and
     no transaction description, payee, note, account name, institution name, member name or balance
     (`LLM-R12`, `LLM-R13`).
   - **A plain `http://` address is refused** unless it is on this network (`LLM-R07`); a public
     service is reached over `https`.
2. **Confirm it, and ask for a summary.** *Confirm and turn on*, then **Ask for a new summary** on
   the dashboard. The card shows the words, the label *AI-generated summary*, the model that wrote it
   and the time it was made (`LLM-R21`, `LLM-R22`).
3. **Ask again, inside the day.** Press the button a second time.
   - **Expect:** the same words and the same instant as the first answer, and **no new row** in
     *Recent requests* — a reuse makes no call (`LLM-R18`, `LLM-R25`).
4. **Read *Recent requests***, under the settings on the same page: one row per call that reached the
   provider, with the time, the member who asked, the model, the token counts, the outcome and a
   fingerprint of the payload (`LLM-R24`).
   - **Expect:** no row holds the body that was sent or the summary that came back — a fingerprint is
     what tells two requests apart, and it says nothing about the household's figures.
   - **A discarded row is the one to look for.** If the model named an amount that was not in the
     body, the narration was thrown away whole, the rule-based insights are what the page shows, and
     the row says `DISCARDED` with the reason (`LLM-R19`, `LLM-R20`). A real model invents a figure
     far more readily than the fake does, which is the whole reason the check exists.
5. **Set the model name to one the provider does not have**, and ask for a summary again.
   - **Expect:** "summary unavailable" within about a minute — the deadline and its single retry
     (`LLM-R09`) — a `FAILED` row carrying the provider's own refusal as its reason, and every other
     panel on the dashboard still working. Put the model name back.

**What this proves that the tests cannot.** That the real service's address, model names and refusal
shapes are what `010` assumed, that a real model's answer names only the figures it was given, and
that the token counts a real service reports are the ones a row shows. If a step above disagrees with
`010`, the finding is an amendment under `docs/amendments/`, not a quiet change to the code.

**What it does not prove.** Nothing about a provider that is not OpenAI-style (`LLM-R06` names one
protocol), nothing about a household with more than one model configured (version 1 has one), and
nothing about the daily limit under a real month of use — the limit is a count of rows, and the
tests hold it.

---

## 12. The manual check against a real PayPal Business account

Run this once, on the machine that will hold the instance, after phase 23 is deployed and before
PayPal is called finished. It is the third check in this repository that touches a system nobody
controls, and it is a manual step rather than a test (`specs/014-paypal.md` section 4): the tests
reach `backend/tests/support/paypal_fake/`, a standard-library HTTPS server on a loopback address, and
**this step is never part of the automated gate** — nothing in the suite calls PayPal, and nothing
here is called by the suite.

What a fake cannot prove is that PayPal itself answers Spendle: its own TLS chain, its own token
answers, the scope the balances read needs, the sign of a fee, whether one event's `transaction_id` in
the API is its `Transaction ID` in the file, and the header row of a real `Download.CSV` are all the
outside world's facts. The fake answers the protocol as `docs/research/paypal.md` read it, and only a
real account can contradict that reading. **The findings are recorded in `docs/research/paypal.md`
section 4**, which is the section that holds the six facts this check settles.

**What it needs.** A PayPal **Business** account — the Transaction Search API is not available to a
personal one — with its developer dashboard, and, for the file half, a *Reports → Activity Download*
CSV. Nothing here is automated, and no credential is ever written down: the client ID and secret are
typed into the form and stored encrypted (`PPL-R05`), and no route returns them (`SYN-R11`).

1. **Make a PayPal app and copy its client ID and secret.** Sign in at
   `developer.paypal.com/dashboard/applications`, choose **Live** or **Sandbox**, and create an app
   under **Apps & Features**; the app's own page holds the **Client ID** and the **Secret**. A sandbox
   app is made the same way from the dashboard's sandbox view, and it is the one to try first.
2. **Point Spendle at the account the app was made for.** It is one setting, and the sandbox is only
   ever a setting — nothing on a form changes the address called (`PPL-R03`). In `.env`:
   - **Live:** leave `PAYPAL_API_BASE` empty, which is `https://api-m.paypal.com`.
   - **Sandbox:** `PAYPAL_API_BASE=https://api-m.sandbox.paypal.com`.
   - Any other value stops the startup and names the setting. `PAYPAL_ALLOW_LOCAL_ADDRESSES` stays
     `0`: it is the switch the tests reach their fake with, and a deployment that turns it on is a
     misconfiguration.
   Then `docker compose --profile app up -d`, so the API and the worker read it (`OPS-R02`).
3. **Add the connection by sync.** *Settings → Connections*, the **PayPal** tile in the *Add
   connection* box (`SYN-R55`), then **By sync**: paste the client ID and secret and press *Connect*.
   - **Expect:** exactly one token request, and the claim landing on the new connection's **Edit**
     page with the connection **unchecked** — *Check connection* offered, and nothing about the
     credential drawn on any page, not even masked (`PPL-R02`, `SYN-R08`, `SYN-R11`).
   - **If PayPal answers `401`:** the refusal is drawn under the fields, it says PayPal did not accept
     the client ID and secret, nothing is stored, and the pair is not retried (`PPL-R02`).
4. **Press *Check connection*.** One balances read follows (`PPL-R09`) and the connection becomes
   **Active**.
   - **Expect:** the balance PayPal reports, in the account's own currency. A connection left
     **Payment due** is PayPal's own answer about the account's standing rather than a Spendle fault
     (`PPL-R18`). An answer of `403 NOT_AUTHORIZED` means the app lacks the *Transaction search*
     scope: the sentence says PayPal refused the read, and the scope is added to the app in the
     dashboard (`PPL-R18`). This is fact 1 of `docs/research/paypal.md` section 4.
5. **Map the account**, on the same Edit page (`SYN-R15`). PayPal reports the balance in the
   household's currency; a balance in another currency is listed as one that cannot be mapped
   (`PPL-R16`).
6. **Press *Sync now*** — on the connection's row, or on its *View* page (`SYN-R54`, `SYN-R56`) — and
   read the run's sentence and its counts.
   - **Expect:** transactions dated in the household's own zone (`PPL-R13`); a payment received as its
     gross amount with a **fee row** beside it (`PPL-R14`); a purchase funded by a card as the purchase
     alone (`PPL-R15`); and rows in another currency counted rather than stored (`PPL-R16`).
   - **Check facts 2, 3 and 4 here:** the sign of `fee_amount` and of the file's `Fee` on a debit, that
     one event's `transaction_id` in the API is its `Transaction ID` in the file, and whether a hold
     (`T15`, `T21`) arrives at all with `balance_affecting_records_only=Y`.
7. **Download an activity file and import it.** In the PayPal account, *Reports → Activity Download*,
   choose **CSV** and a period, and download it; then press **Import file** on the connection's
   **View** page and take the file (`PPL-R20`). The file page shows the columns it found and the first
   rows before anything is stored (`PPL-R21`).
   - **Expect:** the import's report, and rows a sync of the same account already stored counted as
     duplicates rather than stored twice (`PPL-R17`, `PPL-R23`).
   - **Check facts 5 and 6 here:** the real header row, and the thousands separator and decimal mark a
     non-US account's file uses. A column the reader does not know is refused row by row with the
     reason, rather than guessed (`PPL-R21`, `PPL-R22`).
8. **Read the history on the View page**, which holds the syncs and the imports together (`SYN-R47`).

**What this proves that the tests cannot.** That PayPal's TLS chain, its token answers and the
*Transaction search* scope behave as `014` assumed; that a real fee, a real hold and a real
`transaction_id` are the shapes the reader was built from; and that a real `Download.CSV`'s columns are
the documented ones. If a step above disagrees with `014`, the finding is an amendment under
`docs/amendments/`, not a quiet change to the code.

**What it does not prove.** Nothing about a personal PayPal account, because the API this uses is a
business one; nothing about pending transactions, which are read again as completed when they settle
(`PPL-R12`); and nothing about a household with more than five connections (`SYN-R06`).

---

## 13. The manual check against a real Venmo statement

Run this once, on the machine that will hold the instance, after phase 24 is deployed and before Venmo
is called finished. It is the fourth check in this repository of a system nobody here controls, and it
is not like the three before it: **Spendle makes no request at all.** A Venmo connection is made by file
and by nothing else (`VNM-R01`), so there is no fake to build and no server to stand in for anything —
the input is a statement the member already holds, and the person running this check downloads it from
Venmo's own site (`specs/015-venmo.md` section 4). **This step is never part of the automated gate:**
nothing in the suite reads a real statement, and nothing here is called by the suite. **The findings are
recorded in `docs/research/venmo.md` section 5**, which holds the seven facts this check settles and
strikes each one out as it is answered; a correction that changes what `015` asks for is an amendment
under `docs/amendments/`, not a quiet change to the code.

**What it needs.** A Venmo account whose statement can be downloaded, and — for the whole check — **one
month that holds four things**: a **received payment**, a **transfer** to or from the account's bank, a
**refund**, and a **purchase**. A month missing one of them leaves that item open, and section 5 says so;
the rest of the check is still worth running. If the household has a business profile or a Teen Account,
one of its statements is wanted for item 13 alone. Nothing here is automated and nothing is typed into
Spendle, because a Venmo connection holds **no credential of any kind** (`VNM-R01`).

1. **Make the connection.** *Settings → Connections*, the **Venmo statement** tile in the *Add
   connection* box (`SYN-R55`), then the name and **Add**.
   - **Expect:** the new connection's **Edit** page, holding **one reported account** — the Venmo
     balance, in the household's currency, to map or ignore as any reported account is (`VNM-R02`,
     `SYN-R15`). The account Spendle makes for it is typed **Wallet** (`ACC-R02`), so a transfer between
     the balance and a bank is related to the bank's own row by phase 22's rules (`ACC-R72` to
     `ACC-R77`) rather than by a rule of Venmo's.
   - **Expect no *Check connection* and no credential field.** Nothing is called and nothing is stored
     but the name (`VNM-R01`, `SYN-R57`).
   - **Expect no *Sync now*.** A Venmo row's third act is **Import statement**, and a sync asked of the
     connection is refused with the words a connection by file gets (`VNM-R03`, `SYN-R54`, `VNM-S04`).
   - **An instance that mapped such a balance before this change holds an account typed *Checking*.** That
     was the defect the household's own import found on 2026-12-14 (`docs/research/venmo.md` section 5): no
     act changes an account's type afterwards, so the owner retypes it, and this instance's *Venmo balance*
     and *PayPal* were retyped the same day. An account whose type is not **Wallet** is a pair phase 22 will
     not offer, and the rest of this check reads as if nothing were wrong.
2. **Choose the month and download the statement.** In the app: *Settings → Statements*, the dropdown to
   choose the **year** and the **month**, then download to the device — or have the file sent to an email
   address, which is what Venmo does with a statement too large to download (`docs/research/venmo.md`
   section 2). On the web: sign in, *Statements* in the sidebar, choose the **month** and **year**, then
   **Download CSV**.
   - **One file is one calendar month** (`VNM-R04`): there is no range to choose and no window to cut, so
     a month's activity is imported once, and a connection's history is built one import per month.
3. **Map the balance.** On the connection's Edit page, map the reported account, or ignore it
   (`SYN-R15`). A connection with no mapped account refuses the file and says to choose the account
   first (`VNM-R12`).
   - **Expect the form's *Type* to be the word **Wallet**, with no field to change it** (`VNM-R02`, and
     `PPL-R04` for a PayPal balance): a payment service reports one balance, and that balance is a wallet,
     so the form offers no other type and the server refuses one a client sends anyway. The account's
     **name**, its **visibility** and its **owning member** are still the member's answers.
4. **Import the statement.** Press **Import statement** on the connection's **View** page and take the
   file (`VNM-R12`). The page shows the columns it found and the first rows **before anything is
   stored** (`VNM-R05`), and the import ends with a report.
   - **Expect:** the month's activity stored, and the statement's **ending balance** stored as the
     account's balance snapshot at the month's last day (`VNM-R10`) — which is what the *View* page's
     **Balance on …** and **Newest month** facts read back (`VNM-R10`, `SYN-R56`).
   - **Expect an import of the same file twice to store nothing the second time:** every row is counted
     as a duplicate (`VNM-R11`), whether an earlier statement or a PayPal file stored it.
   - **A file missing any of `ID`, `Datetime`, `Type`, `Status` and `Amount (total)` is refused whole**,
     with each missing name given (`VNM-R05`). A refusal is about the columns, not the file's name.
5. **Check item 7 — the credit's amount form.** Open the downloaded CSV of the month with a received
   payment and read that row's **`Amount (total)`**: money in is either `$48.00` or `+ $48.00`, and which
   one decides whether a bare value is a credit (`VNM-R07`). Read the same payment in Venmo's own app and
   compare the amount and the direction Spendle stored.
6. **Check item 8 — the time zone `Datetime` is written in.** Take that row's **`Datetime`** — an ISO
   8601 local value with no zone — and compare the instant with the time Venmo's own app shows for the
   same payment. A value near midnight is the one that tells: when the two fall on different days, the
   file's zone is the one the household's own zone (`SPD-R06`) has to be read against, and the stored
   date is the one the app shows.
7. **Check item 9 — the other status words.** Look for a row whose **`Status`** is not `Complete` — a
   pending, reversed or failed row, if the month holds one — and read the import's report. `VNM-R06`
   stores a `Complete` row only, counts every other status as **not complete**, and neither stores it nor
   counts it as rejected (`VNM-S07`). A word that turns out to mean *settled* is a word the reader has to
   learn, which is exactly why this item is here.
8. **Check items 10 and 11 — the other type words, and whether a transfer appears as a row.** Read the
   **`Type`** column of the month's purchase, its refund and its transfer to the bank: `Payment` is the
   word the reader was built from, and the others are what tell one kind of row from another without
   reading English (`VNM-R07`). Then look for the transfer in the account's transactions.
   - **If the transfer is a row of its own**, phase 22's rules find the bank's side and offer the pair
     (`ACC-R72` to `ACC-R77`).
   - **If it is not**, a transfer pair has one side missing and phase 22's link finds nothing to pair.
     That is what section 5's item 11 asked, and the household's import of 2026-12-14 answered it: see the
     bullet below.
   - **The first real import found the pair the other way round, on 2026-12-14:** the Venmo statement held
     the payment, the bank held the transfer to Venmo as its own row, and phase 22 offered the pair once the
     Venmo account was typed **Wallet**. So a pair that is not offered is worth reading as a *type* before it
     is reported as a missing row — that is what `docs/research/venmo.md` section 5 records and what
     `docs/amendments/003-simplefin-a-wallet-a-mapping-creates.md` changed.
9. **Check item 12 — whether `Amount (total)` includes the tip, tax and fee.** On a tipped purchase, read
   `Amount (tip)`, `Amount (tax)` and **`Amount (fee)`** beside the total. The stored row is
   **`Amount (total)`** and, when `Amount (fee)` is not zero, a **fee row** of its own is stored beside it
   with the description *Venmo fee* (`VNM-R08`) — so the two together must equal the money the balance
   actually moved. Read the balance change in the app against the two stored rows.
10. **Check item 13 — a business or Teen statement's columns.** If the household has such an account,
    download a month and import it: a header carrying the same names is read by this reader, and a name
    that is missing is what an amendment adds. The check is worth its minute because a statement whose
    columns differ is refused whole rather than guessed at (`VNM-R05`).
11. **Read the history.** **Import history** on the connection's *View* page holds the imports of every
    month together, each with the run's own sentence and its counts (`SYN-R47`, `VNM-R13`), and the
    connection's **Last import** moves with the newest one (`SYN-R56`).

**What this proves that the tests cannot.** That a real month's remaining forms are what `015` assumed:
the credit's amount form, the zone the file's dates are written in, the other status and type words, what
`Amount (total)` includes, and whether the other account kinds write the same header. The fixtures hold the
shape the one real statement read on 2026-12-13 gave, and only a later statement can contradict that
reading. If a step above disagrees with `015`, the finding is an amendment under `docs/amendments/`, not a
quiet change to the code. **The transfer question, item 11, is answered rather than open:** the household's
own import of 2026-12-14 found the pair with the bank holding the transfer as its own row, and the defect it
found was the account's type, not the statement's rows (`docs/research/venmo.md` section 5).

**What it does not prove.** Nothing about a Venmo connection that syncs, because there is nothing to call
and no such connection is made (`VNM-R01`, `VNM-R03`); nothing about a statement in another format than
the CSV the *Statements* page writes; nothing about a month written across two files, or one file joining
several months; nothing about crypto activity or the Venmo Debit Card, which `015` puts out of scope;
nothing about a household whose currency is not the US dollar, which `VNM-R09` refuses a statement for;
and nothing about a household with more than five connections (`SYN-R06`). The reader's own rules — the
header found rather than assumed, the 21 columns, the two balance records — are what the fixtures hold,
and those tests are the gate's.

