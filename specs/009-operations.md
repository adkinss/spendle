# Child Specification 009: Operations

> Child of `specs/000-vision.md`. Where this file and the parent differ, the parent wins.

- **Code:** `OPS`
- **Status:** draft for the user's approval, 2026-11-28.
- **Owns:** starting and configuring the instance, database migrations and upgrades, health, the
  scheduled jobs, backup and restore, the full export, household settings, the audit view, logging, and
  the browser security headers.

---

## 1. Scope

This specification covers running Spendle as a household would run it: bringing it up, keeping it
configured, backing it up, restoring it, exporting it, and seeing what it has done. It does not cover
the money features (002 to 008) or the optional narration (010).

**Out of scope:** a hosted service, multi-tenant operation, hosted CI, container orchestration beyond
one Compose file, remote logging, and any telemetry (`SPD-R31`).

---

## 2. Definitions

Terms keep the meanings given in `specs/000-vision.md` section 2. Three more are used here:

- **Instance** — one running Spendle: the API, the worker, the web server and one PostgreSQL database.
- **Job** — one scheduled unit of work: the daily sync (`SYN-R21`), the insights run (`INS-R09`), the
  backup, and the retention pass.
- **Export** — the ZIP of CSV files a member downloads for everything they may read (`SPD-R20`).

---

## 3. Requirements

### 3.1 Starting and configuring it

- **OPS-R01** The instance SHALL start with one command from a clean checkout and SHALL run on
  PostgreSQL 16 with current Docker, installing nothing on the host (`SPD-R32`).
- **OPS-R02** Every setting SHALL be read from the environment, SHALL be validated at startup, and an
  invalid or missing one SHALL stop startup with a message naming the setting and what is wrong with it
  (`SPD-R27`).
- **OPS-R03** Every setting SHALL be declared in `.env.example` with a dummy value and a short
  description of its purpose, and no secret SHALL be committed (`SYN-R10`).
- **OPS-R04** By default the instance SHALL listen on the loopback address only, and the documentation
  SHALL explain how to put it behind a reverse proxy that terminates HTTPS.
- **OPS-R05** The documentation SHALL state that a deployment reachable from the internet needs HTTPS,
  and that Spendle sets its session cookie `Secure` only when the request arrives over HTTPS
  (`IDN-R39`).

### 3.2 Migrations and upgrades

- **OPS-R06** Database migrations SHALL be a separate step that runs before the application starts,
  and the application SHALL refuse to start when the database's schema revision is not the one it
  expects.
- **OPS-R07** A migration SHALL be recorded with its revision and the time it was applied, and applying
  the same migration twice SHALL change nothing (`SPD-R19`).
- **OPS-R08** An upgrade SHALL be: pull the new pinned images, run the migration step, start. A
  downgrade SHALL not be supported, and the documentation SHALL say so.

### 3.3 Health

- **OPS-R09** The instance SHALL answer a liveness check whenever the process is running, and a
  readiness check that also confirms the database is reachable and the schema revision is the expected
  one.
- **OPS-R10** Neither check SHALL return household data, a count of members, an account name or any
  setting value.
- **OPS-R11** The readiness check SHALL answer with a failure code, and say which part failed, when the
  database is unreachable or a migration is pending.

### 3.4 Scheduled jobs

- **OPS-R12** The worker SHALL run the daily sync, the insights run, the backup and the retention pass
  (`SYN-R21`, `INS-R09`).
- **OPS-R13** A job SHALL run at most once at a time, even when two workers are running, and the second
  attempt SHALL do nothing rather than work twice (`SYN-R27`).
- **OPS-R14** A job whose scheduled time passed while the instance was stopped SHALL run once within 15
  minutes of the next start, and SHALL NOT be run many times to catch up.
- **OPS-R15** A failing job SHALL be recorded with its time, its name and its error, and SHALL NOT stop
  the worker (`SPD-R27`).
- **OPS-R16** The schedule hours SHALL be household settings (`OPS-R32`), and every job time SHALL be
  computed in the household's time zone (`SPD-R06`).

### 3.5 Backup

- **OPS-R17** A backup SHALL contain a full database dump and a manifest naming the spendle version,
  the schema revision, the time taken and a SHA-256 checksum of the dump.
- **OPS-R18** A backup SHALL be takeable on demand by a command, and SHALL run daily at the household's
  backup hour.
- **OPS-R19** Retention SHALL keep the last 14 backups and SHALL delete older ones, and the retention
  pass SHALL never delete the newest (`SPD-R28`).
- **OPS-R20** A backup SHALL contain every connection's credential — the SimpleFIN Access URL, the
  PayPal client ID and secret, and the Plaid access token — and the household's Plaid keys, only in
  their encrypted form (`SYN-R09`, `PPL-R05`, `PLD-R02`), and SHALL NOT contain the encryption key.
  *(restated 2026-12-13 by `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`, which
  added the PayPal credential, and on 2026-12-15 by
  `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md`, which added Plaid's.)*
- **OPS-R21** The documentation SHALL state that the encryption key is kept outside the backup, that
  losing it makes the connection unusable and forces a re-attach (`SYN-R33`), and where to keep it.
- **OPS-R22** A backup that cannot be written SHALL be recorded as a failure and SHALL NOT delete an
  older backup as if it had succeeded (`SPD-R27`).

### 3.6 Restore

- **OPS-R23** A restore SHALL check the manifest's checksum and schema revision before writing
  anything, and SHALL refuse a dump that fails either check.
- **OPS-R24** A restore SHALL refuse to write into a database that already holds data unless it is
  explicitly told to replace it, and the refusal SHALL say how many members and transactions it found.
- **OPS-R25** A restore SHALL run the migration step afterwards so the restored data reaches the
  expected schema revision, and SHALL report the counts it restored.
- **OPS-R26** A full backup and restore round-trip SHALL be exercised by a test against the real
  Docker setup, comparing the restored data with the original (`SPD-R19`).

### 3.7 Export

- **OPS-R27** Any member SHALL be able to download an export of everything they may read as a ZIP of
  CSV files: accounts, balance snapshots, transactions, splits, transfer links, paid-through links,
  categories, rules, tags, the tags a transaction carries, bills, occurrences and price history.
  *(Amended on 2026-12-10 by `docs/amendments/009-operations-the-tags-in-an-export.md`: the two tag files
  are the eleventh and twelfth, and a member's export holds twelve files. Amended on 2026-12-12 by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`: the paid-through links are the
  sixth file, and a member's export holds thirteen files.)*
- **OPS-R28** An export SHALL contain exactly the rows that member may read, and SHALL NOT contain a
  row of an account they may not read (`ACC-R12`, `ACC-R09`).
- **OPS-R29** An `OWNER`'s export SHALL additionally contain the member list without password hashes or
  tokens, the household settings, and the audit trail.
- **OPS-R30** An export SHALL include a README describing each file's columns and their meaning, and
  SHALL NOT contain a credential or a token hash (`SYN-R11`).
- **OPS-R31** An export SHALL be reproducible: exporting the same data twice SHALL produce the same
  rows in the same order (`SPD-R19`).

### 3.8 Household settings

- **OPS-R32** The household settings SHALL be the household name, the display time zone, the daily sync
  hour, the backup hour and detailed logging (`OPS-R38`), and only an `ACTIVE` Owner SHALL be able to
  change them (`IDN-R11`). *(Amended on 2026-12-05 by
  `docs/amendments/009-operations-log-detail.md`: detailed logging is the fifth, and `R35` is the
  requirement that owns the list.)*
- **OPS-R33** Changing the time zone SHALL show what will change before it is saved: that month
  boundaries, job times and the days-remaining figures move (`SPD-R06`), and SHALL require a
  confirmation separate from the edit.
- **OPS-R34** Every settings change SHALL be recorded in the audit trail with the acting member, the
  old value and the new value (`IDN-R51`).
- **OPS-R35** The settings SHALL be readable by every member, and only the settings of `OPS-R32` SHALL
  be changeable, so no hidden setting can change behaviour without a record.

### 3.9 The audit view, logs and headers

- **OPS-R36** An Owner SHALL be able to page through the audit trail and filter it by act, by member and
  by date, and the view SHALL be read-only (`IDN-R52`, `IDN-R53`).
- **OPS-R37** Logs SHALL be structured lines written to the container's output, SHALL redact every
  credential (`SYN-R11`), and SHALL NOT contain a transaction description, an amount, an account name
  or an institution name at their normal level.
- **OPS-R38** A raise in log detail for debugging SHALL be a setting that an Owner can turn on, SHALL
  be recorded in the audit trail, and SHALL still redact credentials.
- **OPS-R39** Every browser response SHALL carry a Content Security Policy that allows only the
  application's own script and style, **and Plaid Link's script, frame and API host for the environment
  that `PLAID_ENV` names (`PLD-R05`)**, `X-Content-Type-Options: nosniff`, a frame policy that prevents
  the application being embedded in another page, and a referrer policy. *(restated 2026-12-15 by
  `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md`.)*


---

## 4. Acceptance Scenarios

### 4.1 Starting and configuring it

- **OPS-S01** *(R01)* GIVEN a clean checkout and a running Docker, WHEN the one documented command is
  run, THEN the instance answers on the loopback address with the setup page and nothing was installed
  on the host.
- **OPS-S02** *(R02)* GIVEN a missing encryption key, a session secret of the wrong length and a
  database password that is absent, WHEN the application starts, THEN each stops startup with a message
  naming the setting and the problem.
- **OPS-S03** *(R03)* GIVEN the repository, WHEN the example environment file is read, THEN every
  setting the application reads appears in it with a dummy value and a description, and a search of the
  tracked files finds no real secret (`SYN-S12`).
- **OPS-S04** *(R04)* GIVEN a default configuration, WHEN the listening address is read, THEN it is the
  loopback address, and the documentation describes the reverse-proxy setup for HTTPS.
- **OPS-S05** *(R05)* GIVEN a request over HTTPS and one over plain HTTP, WHEN each response is read,
  THEN the session cookie carries `Secure` in the first and not the second, and the documentation says
  an internet-reachable deployment needs HTTPS.

### 4.2 Migrations, upgrades and health

- **OPS-S06** *(R06)* GIVEN a database whose schema revision is older than the application expects,
  WHEN the application starts, THEN it refuses to start and names both revisions.
- **OPS-S07** *(R07)* GIVEN a migration step that has run, WHEN it is run again, THEN nothing changes
  and one migration record exists.
- **OPS-S08** *(R09, R10)* GIVEN a running instance, WHEN the liveness and readiness checks are read,
  THEN both succeed and neither body contains a member count, an account name or a setting value.
- **OPS-S09** *(R11)* GIVEN a database that has been stopped, WHEN the readiness check is read, THEN it
  fails, names the database as the failing part, and the liveness check still succeeds.

### 4.3 Scheduled jobs

- **OPS-S10** *(R12, R16)* GIVEN a household sync hour of 06:00 and backup hour of 03:00 in
  `America/New_York`, WHEN those times pass, THEN the sync and the backup each run once at their local
  hour.
- **OPS-S11** *(R13)* GIVEN two workers running, WHEN the 06:00 sync's time arrives, THEN exactly one
  sync runs and one run record exists for it.
- **OPS-S12** *(R14)* GIVEN the instance stopped from 05:00 to 09:00, WHEN it starts at 09:00, THEN the
  missed sync runs once within 15 minutes and not four times.
- **OPS-S13** *(R15)* GIVEN a job that fails, WHEN the worker is read, THEN the failure is recorded with
  its name, time and error, and the worker is still running other jobs.


### 4.4 Backup and restore

- **OPS-S14** *(R17, R18)* GIVEN a household with data, WHEN a backup is taken on demand, THEN a dump
  and a manifest exist and the manifest's checksum matches the dump.
- **OPS-S15** *(R19)* GIVEN 15 backups, WHEN retention runs, THEN the oldest is deleted, 14 remain and
  the newest is untouched.
- **OPS-S16** *(R20, R21)* GIVEN a connection, WHEN its backup is inspected, THEN the Access URL appears
  only in its encrypted form, the encryption key is nowhere in the backup, and the documentation says
  where the key must be kept.
- **OPS-S17** *(R22)* GIVEN a backup destination that cannot be written, WHEN the backup runs, THEN it
  is recorded as failed and no older backup is deleted.
- **OPS-S18** *(R23)* GIVEN a dump whose checksum does not match its manifest, WHEN a restore is
  attempted, THEN it is refused and nothing is written.
- **OPS-S19** *(R24)* GIVEN a database holding 3 members and 500 transactions, WHEN a restore is
  attempted without the replace flag, THEN it is refused, the counts are named, and the data is
  unchanged.
- **OPS-S20** *(R25, R26)* GIVEN a backup of a household, WHEN it is restored into an empty database
  with the replace flag, THEN the members, accounts, transactions, bills and insights match the
  original row for row, and the schema revision is the expected one.

### 4.5 Export

- **OPS-S21** *(R27)* GIVEN a household with data, WHEN a member downloads their export, THEN it is a
  ZIP holding a CSV for each of accounts, balance snapshots, transactions, splits, transfer links,
  paid-through links, categories, rules, tags, the tags a transaction carries, bills, occurrences and
  price history. *(Amended on 2026-12-12 by
  `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`: the paid-through links are the
  sixth of thirteen files.)*
- **OPS-S22** *(R28)* GIVEN `sam`'s private account and another member, WHEN that member's export is
  read, THEN no row of the private account appears in it, and WHEN `sam`'s export is read, THEN its
  rows do appear.
- **OPS-S23** *(R29)* GIVEN an Owner and a Member, WHEN each exports, THEN the Owner's also holds the
  member list, the settings and the audit trail, and the member list holds no password hash and no
  token hash.
- **OPS-S24** *(R30, R31)* GIVEN an export, WHEN it is taken twice and the README is read, THEN the two
  archives hold the same rows in the same order, each column is described, and no credential appears.

### 4.6 Settings, the audit view, logs and headers

- **OPS-S25** *(R32)* GIVEN an Owner, a Member and a Viewer, WHEN each reads the settings, THEN all
  three see the settings, and WHEN the Member and the Viewer attempt a change, THEN each is refused by
  role.
- **OPS-S26** *(R33)* GIVEN a household in `America/New_York`, WHEN the time zone is changed, THEN what
  will change is shown first and the change is not saved until it is confirmed separately.
- **OPS-S27** *(R34)* GIVEN a settings change from 06:00 to 07:00, WHEN the audit trail is read, THEN
  one record names the member, the old value and the new value.
- **OPS-S28** *(R36)* GIVEN an audit trail of 200 records and a `MEMBER`, WHEN the Member asks for it,
  THEN they are refused; WHEN an Owner filters by act, by member and by date, THEN each filter narrows
  the pages, and the view offers no way to change a record.
- **OPS-S29** *(R37)* GIVEN a successful sync and a failing one, WHEN the container's log is read, THEN
  it holds no Access URL, no password, no transaction description, no amount and no account name at the
  normal level (`SYN-S12`).
- **OPS-S30** *(R38)* GIVEN an Owner who turns on detailed logging, WHEN the log is read, THEN the
  extra detail is present, credentials are still redacted, and the change is recorded in the audit
  trail.
- **OPS-S31** *(R39)* GIVEN any browser response, WHEN its headers are read, THEN it carries a Content
  Security Policy that permits only the application's own script and style, `X-Content-Type-Options:
  nosniff`, a frame policy that forbids embedding, and a referrer policy.


### 4.7 The tags in an export (`OPS-R27`, added 2026-12-10)

- **OPS-S32** *(R27, R30)* GIVEN a household with two tags, one of them carried by three transactions,
  WHEN a member's export is read, THEN it holds a file of the tags and a file of which transaction
  carries which tag, each column of both is described in the README, and the same export taken twice
  holds the same rows in the same order.

