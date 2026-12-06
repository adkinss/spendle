# PLAN.md

# Spendle — Implementation Plan

- **Status:** draft for the user's approval, 2026-11-28. No application code exists yet.
- **Specs this plan implements:** `specs/000-vision.md` (the parent) and children `001` to `010`.
- **Research behind it:** `docs/research/discovery.md`, which is non-normative; where it and a spec
  differ, the spec wins.
- **How to read it:** section 1 fixes the decisions; sections 2 to 5 set the layout, data rules, test
  strategy and the two gates; section 6 is the phased checklist that work follows; section 7 is where
  each slice records its evidence.

---

## 1. Decisions fixed for this plan

These are decided and are not open to a slice changing them on its own. A change to any of them is a
change to the spec or to this plan, and needs the user's approval first.

| # | Decision | Where it comes from |
|---|---|---|
| D1 | Self-hosted household instance, one household per instance, Docker Compose | `000` sections 1 and 5 |
| D2 | Members with roles `OWNER`, `MEMBER`, `VIEWER`; several Owners allowed, at least one active | `IDN-R07` |
| D3 | No email anywhere: invite and reset links are copied by the household; a command recovers a locked-out Owner | `IDN-R19`, `IDN-R32` |
| D4 | SimpleFIN Bridge only, behind a provider port; manual entry and CSV/OFX import beside it | `SYN`, `ACC` 3.8 and 3.9 |
| D5 | Money is a signed integer of minor units; one currency (USD) and one time zone per household | `SPD-R01`, `SPD-R07` |
| D6 | A transaction's date is a calendar date; instants are stored in UTC and shown in the household's zone | `SPD-R04`, `SPD-R05`, `SPD-R06` |
| D7 | Private accounts are invisible to every other member, including an Owner | `SPD-R12`, `ACC-R09`, `ACC-R11` |
| D8 | Every figure covers exactly the accounts the viewer may read, and says nothing about any other | `CAT-R35`, `FCT-R14`, `DSH-R11` |
| D9 | No budgets, envelopes or spending targets in version 1; the mock's *Monthly Progress* and *Progress to Plan* are not built | `000` section 5 |
| D10 | Forecast horizon: the current month plus 3; variable spending is each category's 3-month average less its committed part | `FCT-R01`, `FCT-R15` |
| D11 | The dashboard's third panel is *Cash Flow*: the current pay period's low point — the smallest projected running balance before the next pay lands — and not a calendar month's net. Amended on 2026-12-04 by the user's approval of `docs/amendments/008-dashboard-pay-period-cash-flow.md`; it read *Potential Savings shows projected surplus, income less spend, labelled as a projection* | `DSH-R24` to `DSH-R28`, `FCT-R32` to `FCT-R38` |
| D12 | Insights are deterministic rules with evidence; every rule is separately tested | `INS-R06` |
| D13 | AI narration is off by default, uses any OpenAI-style endpoint, and sends summary figures only | `LLM-R01`, `LLM-R06`, `LLM-R12` |
| D14 | Toolchain: Python 3.13, Node 22, PostgreSQL 16, pinned in images; nothing installed on the host | `OPS-R01` |
| D15 | Money is displayed with a symbol, thousands separators, two decimals and an explicit sign | `SPD-R08` |
| D16 | Dark theme first from the tokens of `docs/research/discovery.md`, with a light theme from the same tokens | `SPD-R35` |
| D17 | The dashboard's panels are one route each — `income`, `spend`, `cashflow`, `balance`, `chart`, `bills`, `categories` — each returning the same wrapper (its source, its freshness, whether it is stale, why it is partial), chosen by the user on 2026-12-04 and made seven by that day's amendment | `DSH-R04`, `DSH-R05`, `DSH-R06`, `DSH-R27` |
| D18 | The household's pay schedule is read from its own income history — an anchor date and a cadence — and never configured, so the schedule follows the household. *(Corrected on 2026-12-05: this row used to end "a member who is paid differently corrects it in phase 9's settings", and no such setting exists — `FCT-R32` says "computed and never configured", and `OPS-R32` lists five settings of which it is not one. The specification wins, and phase 9 builds no correction screen.)* | `FCT-R32`, amendment of 2026-12-04 |
| D19 | The running balance covers one account at a time, and "too much out of the bank" is the line crossing zero: there is no floor, because a floor is a spending target and version 1 has none | `FCT-R34`, `FCT-R35`, `000` section 5, D9 |
| D20 | A backup's dump is made with `pg_dump` and restored with `pg_restore`, from a pinned `postgresql-client-16` installed into the backend image, so the result is a standard dump an operator can restore by hand. Chosen by the user on 2026-12-05 over writing the dump in Python and over a second Compose service | `OPS-R17`, `OPS-R23` to `OPS-R26` |
| D21 | Detailed logging is the fifth household setting an Owner may change: on or off, off by default, read by the API and the worker, and recorded in the audit trail like the other four. Added by the user's approval of `docs/amendments/009-operations-log-detail.md` | `OPS-R32`, `OPS-R35`, `OPS-R38` |
| D22 | The `ops-tools` service is built from a Dockerfile of its own and carries the Docker client pinned by version — `docker` and **both** of its plugins, the Compose and buildx ones, copied from `docker:29.10.1-cli` — because the operations tests start real stacks through the host's socket; without the buildx plugin Compose falls back to the classic builder, and the backend image's `RUN --mount=type=cache` cannot be built that way. Chosen by the user on 2026-12-05 over adding the Python Docker SDK | `OPS-S01`, `OPS-R26` |
| D23 | The record `OPS-R07` asks for — a migration's revision **and the time it was applied** — is a table of its own, `migration_records`, created by revision `0018_migration_records`, which the step writes one row per revision the database is brought to (`ON CONFLICT DO NOTHING`, so a second run changes nothing). Chosen by the user on 2026-12-05 over DDL the step runs outside the chain, so every table still arrives by a revision; the application role is granted it like any other table and its `INSERT`, `UPDATE` and `DELETE` are taken back beside `audit_events`' | `OPS-R07`, `OPS-S07` |
| D24 | Slice 9.3 builds `OPS-R12`'s machinery — the schedule, the one-at-a-time job lock, the catch-up and the failure record — over the two jobs whose work exists (the daily sync and the insights run); the backup and the retention pass are entries of the same schedule, and they arrive in slice 9.4 beside the dump and the retention policy they call, which is also where `OPS-S10`'s backup half is tested. Chosen by the user on 2026-12-05 over building the four-job worker now with those two jobs' work declared as ports 9.4 would implement, which would have recorded runs of jobs nothing could run | `OPS-R12` to `OPS-R16`, `OPS-S10` to `S13` |
| D25 | The pinned `postgresql-client-16` a dump is taken with also goes into the **test toolchain image** — a new `docker/backend-tools.Dockerfile`, the same base and the same apt repository as the backend image — so the tests of `OPS-S14` to `S17` take a real dump in the container the slice gate runs pytest in, and the worker's four-job composition is still driven exactly as the process builds it. Chosen by the user on 2026-12-05 over putting those scenarios in the ops group, which would have left the integration suite driving a schedule (two jobs of four) that the process does not build, and over leaving `OPS-S14` and `OPS-S16` untested until 9.5's round trip. `scripts/tool.sh` builds that image on every backend command (`run` would otherwise reuse a stale one) | `OPS-S14`, `OPS-S16`, `OPS-R17`, D20 |
| D26 | A backup lands in the Compose **named volume** `backups`, mounted at `/backups` in the worker and named by the `BACKUP_DIR` setting (default `/backups`, declared in `.env.example` as `OPS-R03` asks). A named volume because the backend image makes `/backups` belong to the unprivileged user the container runs as, which Docker gives a fresh volume, so nothing has to be `chown`'d on the host — and because the files outlive the container and an operator copies one off the machine with `docker compose cp`. Chosen over a bind mount of a host directory, which would have needed the operator to own it as uid 10001 | `OPS-R17`, `OPS-R18`, `OPS-R22` |
| D27 | **A backup's dump stays plain text and a restore replays it with `psql`**, amending D20's second half. Slice 9.4 chose `pg_dump --format=plain` because `OPS-R17` asks for a dump "an operator can restore by hand" and `OPS-S16` inspects the file — a text dump is read, searched and compared with `sha256sum` — and a text dump is what `psql` reads: `pg_restore` takes the custom and tar formats and refuses a text one. `psql` comes from the very same pinned `postgresql-client-16` D20 installs for `pg_dump`, so nothing about the toolchain changes, and D20's substance — a pinned client in the backend image, a standard dump, a restore by hand — is what this keeps. Chosen by the user on 2026-12-05 over `pg_restore` as D20's words had it, which would have meant taking custom-format dumps and reopening slice 9.4's `OPS-S16` test and runbook, and over adding `--clean --if-exists` to the dump so it drops what it replaces itself (still `psql`, but a dump that deletes things when replayed, and 9.4's artifacts changed again). The restore therefore empties `public` and replays the dump in **one** `psql --single-transaction`, so a dump that fails half way leaves the database as it was; it runs in the migration step's container, which is the one service given `DATABASE_OWNER_URL`, and that service mounts the `backups` volume read-only so a dump in it can be named | `OPS-R23`, `OPS-R24`, `OPS-R25`, `OPS-R17`, `OPS-S18` to `S20` |

**Screens are built inside their own phase's UI slice**, so a feature is usable the day it lands.
**Mocks are made per phase**, at the start of the phase that builds those screens (decision of
2026-11-28); Phase 0 mocks only the design system, the logo and the app shell.

---

## 2. Dependencies

Nothing on this list may be replaced or added to inside a slice. Anything else needs the user's
approval first (`.clinerules` section 2).

**Backend, runtime**

| Package | Why it is here |
|---|---|
| `fastapi` | The HTTP layer and the request/response schemas |
| `uvicorn` | The ASGI server |
| `pydantic` | Request, response and settings models |
| `sqlalchemy[asyncio]` | Database access |
| `asyncpg` | The PostgreSQL driver |
| `alembic` | Migrations (`OPS-R06`) |
| `postgresql-client-16` | `pg_dump` and `pg_restore` for the backup and the restore, installed into the image from the PostgreSQL apt repository at the server's own version (`OPS-R17`, `OPS-R23`, **D20**) |
| `argon2-cffi` | Argon2id password hashing (`IDN-R17`) |
| `cryptography` | Encrypting the SimpleFIN credential and the AI key (`SYN-R09`, `LLM-R08`) |
| `httpx` | The SimpleFIN client, the AI provider client, and the test client (`SYN-R04`, `LLM-R11`) |
| `python-multipart` | CSV and OFX file upload (`ACC-R39`) |

**Backend, development** (a separate group, never installed in the running image)

| Package | Why it is here |
|---|---|
| `pytest` | The test runner |
| `anyio` | The async test support FastAPI already brings; no `pytest-asyncio` |
| `pytest-timeout` | Stops a hung test at 60 seconds and prints every thread's stack |
| `pytest-xdist` | Runs the suite across processes, which keeps the phase gate quick |
| `mypy` | `--strict` type checking |
| `ruff` | Lint and format |

**Frontend**

| Package | Why it is here |
|---|---|
| `react`, `react-dom` | The UI |
| `react-router` | Page routing |
| `@tanstack/react-query` | Fetching, caching and per-panel loading and error states (`DSH-R05`) |
| `recharts` | The Spends & Forecast chart (`DSH-R16`), approved 2026-11-28 |
| `tailwindcss` | Styling from the design tokens |
| `vite`, `typescript` | Build and types |
| `vitest`, `@testing-library/react`, `jsdom` | Component and logic tests |

**Deliberately not added, with the reason**

| Not added | Why |
|---|---|
| Any AI vendor SDK | The provider is an OpenAI-style HTTP endpoint, which `httpx` reaches (`LLM-R11`) |
| Any OFX library | The OFX 1.x (SGML) and 2.x (XML) reader is hand-written in the import adapter, so no licence and no dependency (decided 2026-11-28) |
| `testcontainers` | Tests use the Compose services |
| Plaid or any second aggregator | Only SimpleFIN is in version 1; the provider port leaves room (`D4`) |
| `import-linter` | A small `ast`-based test enforces the layering of section 3 |
| An email library | There is no email (`D3`) |
| A scheduler library | The four jobs of `OPS-R12` are a single worker loop over the database's own locking `OPS-R13` |

**Pinned toolchain images:** `ghcr.io/astral-sh/uv:0.9.30-python3.13-bookworm-slim` for the backend,
`node:22.23.3-bookworm-slim` for the frontend, and `postgres:16.15-bookworm` for the database. The
exact versions land in `uv.lock` and `pnpm-lock.yaml` in Phase 0.

**Two more the operations phase added, both pinned and both approved by the user on 2026-12-05:**
`postgresql-client-16` in the backend image, so the backup and the restore call `pg_dump` and
`pg_restore` (**D20**); and the Docker client, with its Compose and buildx plugins, in the
`ops-tools` image, so the operations tests can start a real stack (**D22**). Neither is installed on
the host.


---

## 3. Repository layout

```
backend/                     a uv project (pyproject.toml, uv.lock)
  src/spendle/
    shared/                  money, clock, timezone, ids, errors, encryption, the viewer identity,
                             audit writer, pagination
    identity/    accounts/   sync/      categories/  bills/
    forecast/    insights/   dashboard/ operations/  narration/
      domain/                pure rules; the standard library and shared/domain only
      application/           use cases; domain and ports only
      adapters/              SQLAlchemy repositories, the SimpleFIN client, the AI client, file readers
      api/                   FastAPI routers and Pydantic schemas
    entrypoints/             api.py, worker.py, cli.py
  migrations/                Alembic
  tests/
    unit/ integration/ api/ ops/   grouped by area
    support/                 simplefin_fake/, llm_fake/, fixtures, the fixed clock
frontend/                    a pnpm project
  src/app/                   the shell, routing, the design tokens
  src/features/<area>/       one folder per area of the backend
  src/components/ui/         buttons, fields, panels, charts, tables
  src/lib/api/               the typed client
docker/                      backend.Dockerfile, frontend.Dockerfile, nginx.conf
docs/                        research/, mocks/phase-NN-<name>/, ui/, operations.md
scripts/                     watched-run.sh, await-run.sh, check.sh, check-slice.sh,
                             check-scenarios.sh, render-mocks.sh, tool.sh, lib.sh
docker-compose.yml           api, worker, web, postgres, postgres-test
.env.example
PLAN.md
```

**The layering rule, and how it is enforced.** Inside each area, `domain` imports only the standard
library and `shared/domain`; `application` imports `domain` and ports; `adapters` implement ports and
import nothing from `api`; `api` imports `application`. A test walks the import graph with `ast` and
fails when an arrow points the wrong way, so no extra library is needed and a violation is caught the
day it is written.

**Bounded contexts and the spec each one answers to**

| Area | Spec | Owns |
|---|---|---|
| `shared` | `000` | Money, time, ids, errors, the viewer identity, the audit writer, encryption |
| `identity` | `001` | Setup, members, roles, invites, resets, sessions, audit |
| `accounts` | `002` | Accounts, balances, transactions, splits, transfers, import, export |
| `sync` | `003` | The connection, the claim flow, mapping, the sync, run records |
| `categories` | `004` | Categories, rules, the review queue, monthly totals |
| `bills` | `005` | Detection, bills, occurrences, matching, price history |
| `forecast` | `006` | The horizon and the three kinds of figure |
| `insights` | `007` | The engine, the six rules, per-member states |
| `dashboard` | `008` | The combined panel answer, the month control, freshness |
| `operations` | `009` | Settings, jobs, backup, restore, export, audit view, headers |
| `narration` | `010` | The provider, the payload, the check, the call record |


---

## 4. Test strategy

- **Real dependencies inside the process.** Tests use a real PostgreSQL database, the real HTTP layer
  and the real rules. Nothing of ours is doubled: not the database, not the repositories, not the
  engine.
- **Fakes only for outside systems we do not control.** There are exactly three, each named by a spec,
  and each is a local server or a local object:
  1. **The bank:** `backend/tests/support/simplefin_fake/`, a standard-library HTTP server answering a
     claim and an `/accounts` set, with a knob for each failure `003` names (`SYN-S05`, `SYN-S29` to
     `SYN-S33`). Named in `003` section 4.
  2. **The model provider:** `backend/tests/support/llm_fake/`, a standard-library HTTP server
     answering an OpenAI-style request with a normal reply, an invented amount, a delay, a refusal and
     a malformed body (`LLM-R27`). Named in `010` section 3.5.
  3. **The clock:** one object the application reads instead of the system time (`FCT-R03`,
     `SYN-R23`). It is not a network service; it is the seam that makes a forecast and a sync window
     testable exactly.
  Any other fake needs the user's approval first.
- **One database per test file.** Each test file creates its own database from the migrations, so tests
  never meet. `pytest-xdist` runs files in parallel for the same reason.
- **Names carry the scenario.** A test function is named after its scenario, as in
  `test_ACC_S36_month_boundary_in_household_timezone`. `scripts/check-scenarios.sh` reads every
  `specs/*.md`, collects each `- **XXX-Snn**` definition, collects each `test_XXX_Snn…` name, and fails
  the gate for a scenario with no test, a test naming a scenario that does not exist, a skipped test, a
  gap in a spec's numbering, or a scenario that only looks covered.
- **The suite stops a hang.** `backend/pyproject.toml` sets `timeout = 60` and
  `timeout_method = "thread"`, so a waiting test ends the run with every thread's stack. A test that
  hangs is a bug to find, never a limit to raise.
- **Browser-level tests.** The icons, the tokens and a few component behaviours run in `vitest` with
  `jsdom`. Pixel work is checked by the mocks and by the responsive scenario `DSH-S09`, not by a
  screenshot test.
- **Operations tests.** Backup, restore, startup failure, the job lock and the security headers run
  against the real Docker setup through `scripts/test-ops.sh`, because they are about containers and
  the socket rather than about Python.
- **Performance.** `DSH-R07` and `SPD-R33` are checked by a test that seeds 20,000 transactions and 12
  months and asserts the answer arrives within the budget.
- **The rules that are never bent:** a test is written before its code and its failing run is recorded
  here; a test is never weakened, skipped, deleted or renumbered to get a green run; a test that would
  pass with the code deleted is not a test.

---

## 5. The two gates

**`scripts/check.sh` — the phase gate.** Runs in order and stops at the first failure, then prints
`GATE PASSED`. Scenario coverage is checked for the specs the phase implements, because the later
phases' own tests do not exist yet: the gate takes `--only` and a list of spec codes, as in
`scripts/check.sh --only IDN` for Phase 1. A phase that implements no spec at all, which is Phase 0,
takes `--no-specs`: then no scenario needs a test yet, while every other check of that step still
runs. `--no-specs` and `--only` together are refused, because they are two answers to one question.
With no option at all it requires every spec to be covered, which is the end state of Phase 10. A code
that no spec defines fails the gate.

```
scripts/tool.sh backend  uv run ruff check .
scripts/tool.sh backend  uv run ruff format --check .
scripts/tool.sh backend  uv run mypy --strict <the directories that exist>
docker compose up -d --wait postgres-test
scripts/tool.sh backend  uv run pytest -n auto -q
scripts/test-ops.sh
scripts/tool.sh frontend pnpm tsc --noEmit
scripts/tool.sh frontend pnpm vitest run
docker compose config -q
scripts/check-scenarios.sh <the phase's spec codes, or --no-specs for phase 0>
```

The phase's spec codes, for the gate of its last slice:

| Phase | `--only` |
|---|---|
| 0 | `--no-specs` (the phase implements no spec) |
| 1 | `IDN` |
| 2 | `ACC` |
| 3 | `SYN` |
| 4 | `CAT` |
| 5 | `BIL` |
| 6 | `FCT` |
| 7 | `INS` |
| 8 | `DSH` |
| 9 | `OPS` |
| 10 | `LLM` (or no option, which requires every spec) |

**Scenarios deferred to a later phase.** A scenario a phase cannot test yet, because the data it needs
belongs to another area, is listed here with the spec code that will cover it. The coverage check does
not require it while that spec is not part of the run, and requires it the moment it is — so Phase 1's
gate can pass honestly, and Phase 2's gate (`--only ACC IDN`) cannot drop it. Listing a scenario that a
test already names fails the check, so the list cannot outlive its reason.

```
(none: no scenario is deferred today)
```

*(The block is empty as of phase 8's slice 8.1, which named all six of the scenarios phase 6 had
deferred to this phase — `FCT-S29` to `S34` — in
`backend/tests/integration/forecast/test_cashflow.py`. Before them, phase 1 had deferred four
scenarios to phase 2 — `IDN-S12`, `IDN-S42`, `IDN-S44` and `IDN-S45` — and phase 2 closed all four
in `backend/tests/integration/accounts/test_identity_deferrals.py`, whose own RED run was exactly
those four reported as unnamed. A deferral cannot outlive its reason: the check fails while a
scenario both has a test and is still listed here.)*

**`scripts/check-slice.sh <test paths...>` — the slice gate.** Lints, format-checks and type-checks
only the changed files, then runs only the named test files. It is the check a slice uses while the
rest of its phase is still unwritten.

**The toolchain.** Every command runs inside a pinned container through `scripts/tool.sh`, so nothing
is installed on the host (`OPS-R01`).

**Every run goes through the watcher.** A long job is started once as
`setsid nohup scripts/watched-run.sh <name> -- <command> > /dev/null 2>&1 &`, which polls every 10
seconds and stops a job whose log's byte size has not grown for 300 seconds. The result is read with
`scripts/await-run.sh <name>`, which follows `/tmp/<name>.status` every 10 seconds and exits with the
job's code. A run is reported from the status file, never from a guess.

**Per-phase protocol.** For each phase:
1. Re-read the phase's spec and list its scenarios.
2. **MOCKS FIRST** for a phase with screens: build the mock pages, render them to PNG, list them with
   the spec ids they show, and **stop for the user's approval**. No UI test and no UI code is written
   before that.
3. **RED:** write each slice's tests from its scenarios and record the failing run in section 7.
4. **GREEN:** write the least code that passes, in the order domain, adapters, application, api, ui.
5. **REFACTOR:** run the slice gate; on the phase's last slice run the full gate.
6. Tick the phase, report the handoff with the status lines and the files changed, and stop.


---

## 6. Phased checklist

Legend: `[ ]` not started, `[x]` done and its gate passed. Each phase ends with the gate named in its
last slice, a handoff, and a stop.

### Phase 0 — Foundation `[x]`
Spec: none; this phase builds what every later phase stands on.
Mocks: `docs/mocks/phase-00-foundation/` — the design tokens, the logo redrawn as SVG, and the app
shell. **Stop for approval before any frontend code.**
- [x] **0.1 Repository skeleton and toolchain.** `backend/pyproject.toml` with the section 2
  dependencies, `frontend/package.json`, `docker-compose.yml` (api, worker, web, postgres,
  postgres-test), `docker/*.Dockerfile`, `.env.example` with every setting and its purpose, and
  `scripts/tool.sh` with `scripts/lib.sh`. Gate: `scripts/check-slice.sh` over a trivially passing
  test, plus `docker compose config -q`.
- [x] **0.2 The scripts, tested.** `watched-run.sh` (10-second poll, 300-second byte-size stall,
  `running`/`finished`/`stalled` verdicts), `await-run.sh`, `check.sh`, `check-slice.sh`,
  `render-mocks.sh` and `check-scenarios.sh`. Each has a test that runs it against a fixture
  (`tests/unit/test_scripts.py`, `tests/support/`): a job that finishes, a job that goes quiet and is
  stopped, a scenario that is missing its test, and a mock that renders to a PNG. Gate: the slice
  gate.
- [x] **0.3 Shared foundations.** Money (parse to minor units with half-away-from-zero, render with
  symbol, separators, two decimals and sign), the clock seam, the household time zone, ids, errors,
  pagination and the viewer identity. Gate: the slice gate.
- [x] **0.4 The backend app shell.** Application factory, settings validation that refuses to start
  and names the bad setting (`OPS-R02`), health routes that leak nothing (`OPS-R09`, `OPS-R10`),
  structured logging with redaction (`OPS-R37`), and the security headers (`OPS-R39`). Gate: the slice
  gate.
- [x] **0.5 The frontend shell.** Tokens from `docs/research/discovery.md`, the light and dark themes,
  the app shell and route skeleton, the SVG logo, and the typed API client. Gate: the slice gate plus
  `tsc --noEmit`.
- [x] **0.6 The mock toolchain proven.** Render the Phase 0 mocks to PNG at 1440x900 and at a narrow
  width, with and without the browser frame, and write their `README.md`. Gate: the slice gate.
  **Then the full gate, a handoff and a stop.**

### Phase 1 — Household and identity `[x]`
Spec: `001-household-identity.md`, all 49 scenarios, 45 of them named by a test and 4 deferred to
`ACC` in section 5. The phase gate is `scripts/check.sh --only IDN`, and it passes.
Mocks: `docs/mocks/phase-01-identity/` — Setup, Sign-in, Members, Invite and reset links, Sessions.
**Stop for approval before any UI test or UI code.**
- [x] **1.0 The mocks.** Seven pages — `setup.html`, `sign-in.html`, `members.html`, `links.html`,
  `accept.html`, `sessions.html`, `audit.html` — their `README.md` with the spec ids each one answers
  to, and every page rendered three ways. Gate: the slice gate over the scripts tests, and a render
  that leaves 21 PNGs. **Approved by the user on 2026-11-29, all nine decisions with it. Re-opened and
  re-approved the same day**, after four of the seven phone captures turned out to be clipped and the
  note below had claimed they were not; the correction is the last part of this slice's progress note.
- [x] **1.1 Identity domain.** Login name and password rules, roles, the last-Owner rule, invite and
  reset states and expiries, session lifetimes. Its tests are named after the requirements they hold
  (`test_IDN_R14_…`), not after scenarios: every scenario in this area ends in "nothing is created" or
  "no record changes", which only a test with the database and the HTTP layer can prove. Those
  scenario-named tests are written where the whole scenario can run: setup's refusals in 1.3, and the
  role and member-list scenarios in 1.5. It also carries the `ast` layering test of section 3, which
  had no owner until now.
- [x] **1.2 Migration and the household.** `households`, `members`, `sessions`, `invites`,
  `resets`, `audit_events`, with the constraints that make `IDN-R07` and `IDN-R14` impossible to
  break. `IDN-S03`, `S08`, `S14` were planned here and were moved to the slices where the route
  they name exists: `S03` to 1.3, `S08` to 1.5, `S14` to 1.6. Every one of the three is about what a
  *route* does or refuses, and `PLAN.md` section 4 puts a scenario-named test where the whole
  scenario can run. What this slice holds of them instead is their database half: one household and
  one member are stored and read back with the fields the rules name, a second household cannot be
  stored at all, and a deactivated member keeps the time it happened. The member and invitation
  *counts* are not stored facts, so they stay where the rules are: the domain (1.1) and the routes.
  This slice also builds the test-database harness of section 4 — one database per test file and per
  worker, made by the migrations, because `pytest-xdist` distributes tests rather than files.
- [x] **1.3 Setup.** `IDN-S01`, `S02`, `S03`, `S04`, `S05` to `S07`, with `S03` here rather than in
  1.2, because the route it names exists from this slice on. The progress note below records the
  three decisions this slice makes that the spec does not settle, and asks for them to be confirmed.
- [x] **1.4 Sign-in, sign-out and lockout.** `IDN-S30` to `S35`, `S37`. It adds the seventh table —
  `sign_in_attempts`, in its own revision — because `IDN-R35` counts failures and a count needs
  somewhere to be kept. The progress note below records the four decisions this slice makes that the
  spec does not settle, and asks for them to be confirmed.
- [x] **1.5 Sessions, roles and the viewer identity.** `IDN-S09` to `S11`, `S13`, `S36`, `S38` to
  `S41`, and `S08` from 1.2: the member list a signed-in Owner reads. The progress note below records
  the decisions this slice makes that the spec does not settle, and asks for them to be confirmed.
- [x] **1.6 Invites.** `IDN-S15` to `S22`, and `S14` from 1.2: the 26th member is refused. The
  progress note below records the nine decisions this slice makes that the spec does not settle, and
  asks for them to be confirmed.
- [x] **1.7 Resets and Owner recovery.** `IDN-S23` to `S29`, which is `IDN-R27` to `IDN-R33`: the
  one-hour reset link, the ask that needs no session, the request an Owner answers, and the command
  that gets a locked-out Owner back in. It adds an eighth and ninth table — `reset_asks` and
  `reset_requests`, in its own revision — and a console script, `spendle recover`, because the one
  act of this slice that cannot be a route is the act that works when nobody can sign in. The progress
  note below records the nine decisions this slice makes that the spec does not settle, and asks for
  them to be confirmed.
- [x] **1.8 Deactivation and the audit trail.** `IDN-S43`, `S47` to `S49`. It adds `IDN-R46`'s
  reactivation — the route `POST /api/members/{id}/reactivate`, the status back with the role the
  member already held, and no session restored — and `GET /api/audit`, the one reader of the trail
  `IDN-R53` allows, newest first, narrowed by the kind of act or the member behind it. `IDN-S43`'s
  literal request is unreachable, so the test says so and the scenario was **amended, and applied, on
  2026-11-29** (`docs/amendments/001-household-identity-S43.md`); the rule of `IDN-R45` is asserted
  where it is reachable. The progress note below records the nine decisions this slice makes that the
  spec does not settle, and asks for them to be confirmed.
- [x] **1.9 Identity UI** from the approved mocks, with the passkey-free flows, the generic refusals
  and the session list (`IDN-S46`: a deactivated member is told apart by its text, not by colour alone).
  It carries one layout rule the mocks established: the shell's main grid track is
  `minmax(0, 1fr)` and the main region has `min-w-0`, or a member table widens the page on a phone.
  jsdom cannot measure layout, so the phone captures of this folder are what check it.
  It also needed one thing the backend had never had to answer — a reloaded tab holds only an
  `HttpOnly` cookie and no per-session token — and the user chose the readable `spendle_csrf` cookie
  for it (`IDN-R41`). The progress note below records that, the one phase 0 bug this slice found, the
  one place the test-first order slipped, and the six decisions this slice makes that the spec does
  not settle, and asks for them to be confirmed. **Phase 1 is complete**: the gate is
  `scripts/check.sh --only IDN` and it prints `GATE PASSED`.

### Phase 2 — Accounts and transactions `[x]`
Spec: `002-accounts-transactions.md`, all 52 scenarios.
Mocks: `docs/mocks/phase-02-accounts/` — Accounts, Account detail, Transactions list, Add transaction,
Split, Import (mapping and preview), Import report. **Stop for approval.** Drawn and rendered
2026-11-29: `scripts/render-mocks.sh docs/mocks/phase-02-accounts` finished `exit=0`, seven pages and
twenty-one captures. The twelve decisions it asks to be confirmed are listed in
`docs/mocks/phase-02-accounts/README.md`; the one that needs more than a nod is decision 11 — the split
editor offers the default category set that phase 4 seeds, because `ACC-R31` gives every part a category
while `004` owns the set. **Nothing of phase 2 is built, and no phase 2 UI test is written, until this
folder is approved** (`.clinerules` section 7).
- [x] **2.1 Accounts domain and the money boundary.** `ACC-S01` to `S04`, `S17`. The `Account` record
  with the facts `ACC-R01` lists, the name rule of `ACC-R03` (1 to 64 characters, unique among the
  active accounts without regard to case), the six types of `ACC-R02` and the two whose negative
  balance is money owed, the role rules of `ACC-R05` and `ACC-R13` (an active member makes a manual
  account, only an Owner makes a linked one, a Viewer changes none), the visibility rule of `ACC-R04`,
  and the balance of `ACC-R15` computed in minor units. The progress note below records the one test
  that had to be corrected, and the `ACC-S15` gap it found in this very checklist.
- [x] **2.2 Migration and accounts.** The six tables — `accounts`, `balance_snapshots`,
  `transactions`, `transaction_splits`, `transfer_links`, `account_grants` — in one revision, with the
  uniqueness that makes `ACC-R03`, `R14`, `R25` and `R18` hold and two deferred constraint triggers for
  `ACC-R27`, `R31` and `R32`. `ACC-S05`, `S07` and `S14` are named by tests against the real schema;
  `S06` and `S08` moved to 2.3, because each ends in a refusal or an audit record that the act makes,
  and the act is 2.3's.
- [x] **2.3 Visibility and access, and the account acts.** The accounts API over the schema of 2.2:
  the account resource (`POST /api/accounts`, the list with its status filter, one account by id),
  the rows of one account, `GET /api/net-worth`, and the acts — archive, delete, grant, revoke —
  with the rules of `ACC-R09` to `ACC-R17` as pure modules under them. `ACC-S01` to `S13` and `S16`
  are named, `S06` and `S08` from 2.2's discovery among them. The progress note below records what
  the slice decided where the spec was silent; the user confirmed all twelve decisions on
  2026-11-29.
- [x] **2.4 Manual transactions.** `ACC-S18` to `S24`, and `S15` from this slice's discovery: it was in
  no slice, and its missing half is the deletion that arrives with `S19`'s undo. Its wording was amended
  on 2026-11-29 (`docs/amendments/002-accounts-transactions-S15.md`, **applied**), so the test named
  after it belongs here, where a real deletion exists to assert it. Also here: the other half of
  `ACC-S05` (an archived account takes no new entry) and the transaction half of `ACC-S13` (a Viewer is
  refused every change). The progress note below records the ten decisions the slice makes where the
  spec is silent — all ten confirmed by the user on 2026-11-29 — the failing runs, the gates, and one
  mistake of mine in this slice and its repair.
- [x] **2.5 Transfers.** `ACC-S25` to `S28`, and the one table this slice adds: revision `0005` for the
  dismissal `ACC-R30` lets a member give, which had nowhere to live — `transfer_links` holds a link,
  and a dismissal is not one. The user chose a table of its own over holding it in the trail alone or
  deferring it to the UI slice, before any of it was written. The progress note below records the
  decisions the slice makes where the spec is silent — all ten confirmed by the user on 2026-11-29 —
  the failing runs and the gates.
- [x] **2.6 Splits.** `ACC-S29` to `S31`, over `ACC-R31` to `ACC-R34`, and the slice's one schema
  change: revision `0006`, which replaces the splits trigger function of `0004` with one that also
  refuses a transaction carrying a category and splits at once (`ACC-R33` is the third rule of the
  family already there, and a table constraint cannot express a fact about a row and its parts). The
  progress note below records the six decisions the slice makes where the spec is silent — all six
  confirmed by the user on 2026-11-29 — the failing runs and the gates.
- [x] **2.7 The transaction list.** `ACC-S32` to `S36`, over `ACC-R35` to `ACC-R38`: the one order, the
  six filters that combine, the count over every page, the visibility of every figure, and the month's
  income, spending and net — which is the route `ACC-R23`'s, `ACC-S25`'s and `ACC-S30`'s figures halves
  have been waiting for. No schema change: `ACC-R35`'s ordering index arrived with the table in 2.2. The
  progress note below records the five decisions the slice makes where the spec is silent — all five
  confirmed by the user on 2026-11-29 — the failing runs, the gates, and what it leaves to 2.11.
- [x] **2.8 CSV import.** `ACC-S37` to `S46`, over `ACC-R39` to `ACC-R48`, and the slice's one schema
  change: revision `0007`, which adds the two facts `ACC-R48` and `ACC-S46` read back off a stored row
  — the file it was imported from and the member who imported it — since `transactions` held neither
  and a report could not name them. The user chose the two columns over the trail alone before any of
  it was written. Also here: the reader (`adapters/csv_file.py`, the file-reader port of `PLAN.md`
  section 3), the mapping and row rules (`domain/importing.py`), the two use cases, the two routes, and
  the report `ACC-R47` ends an import with. The progress note below records the slice's eleven
  decisions — all confirmed by the user on 2026-11-30 — the failing runs, the gates, and the existing
  test this slice's schema change corrected.
- [x] **2.9 OFX and QFX import.** `ACC-S47` to `S50`, over `ACC-R49` to `R53`, with the hand-written
  reader and samples of both versions: `adapters/ofx_file.py` reads a Quicken `.qfx` (OFX 1.x, whose
  leaves are open tags) and an OFX 2.x `.ofx` (whose every leaf is closed) into one tree of elements,
  and `domain/ofx.py` reads that tree for the account, the currency and the transactions. No schema
  change: `ACC-R49`'s `FITID` becomes the `source_id` `transactions` has held since 2.4, and the
  duplicate is the second identity `ACC-R46` already counts. The progress note below records the
  slice's nine decisions — all confirmed by the user on 2026-11-30 — the failing runs, the gates, the
  two things it corrected outside itself, and the rewrap of its own prose that went wrong and was put
  back.
- [x] **2.10 CSV export.** `ACC-S51`, `S52`, over `ACC-R54` and `R55`, and no schema change: the ten
  columns are facts a stored row already carries. New here: `GET /api/transactions.csv`, which takes
  the list's own filters and one fewer (the page is not a filter) and parses them with the list's own
  parser; `domain/exporting.py`, which decides the ten columns, what one row's fields say and what the
  file is called; `adapters/csv_writer.py` behind the `CsvWriter` port, because `PLAN.md` section 3
  keeps the `csv` module in the adapters layer; and `Transactions.all_matching`, which is the count
  and the page's own `_matching` clause with no page, so a file cannot hold a row the list would not.
  The progress note below records the slice's six decisions — all confirmed by the user on
  2026-11-30 — the failing runs, the gates, and the one run made twice because the first was fast
  enough to want checking.
- [x] **2.11 Accounts UI and import UI.** The seven screens of the approved
  `docs/mocks/phase-02-accounts/`, over the routes slices 2.3 to 2.10 built, and the three routes the
  mocks needed and nothing answered: `POST /api/accounts/{id}/visibility` (`ACC-R04`, which 2.3's note
  says arrives here), `GET /api/accounts/{id}/grants` (`ACC-R10`, so a grant can be found and taken
  off) and `GET /api/transactions/{id}` (`ACC-R20`'s edit and split acts address a row by its id, and
  nothing read one back). The money area gains the sub-navigation the mock's decision 1 approves, and
  everything lives under `/transactions`. **Then the full gate, a handoff and a stop.** The progress
  note below records the slice's decisions, the RED run and what it found about the schema, the gates,
  and the two panels the mocks draw that this slice does not.


### Phase 3 — The SimpleFIN connection `[x]`
Spec: `003-simplefin.md`, all 46 scenarios.
Mocks: `docs/mocks/phase-03-simplefin/` — Connections, Map accounts, Run history, Failure states.
**Stop for approval.**
- [x] **3.1 The provider port and the fake.** `tests/support/simplefin_fake/` with its fixture Account
  Set and its failure knob; the port the client talks to. `SYN-S04`.
- [x] **3.2 The claim flow.** Token decoding, the `https` rule, the address rule, one `POST`.
  `SYN-S01` to `S05`, `S09`.
- [x] **3.3 Encryption and the settings.** `SYN-S10` to `S12`.
- [x] **3.4 Migration and connections.** `connections`, `connection_accounts`, `sync_runs`; the
  `402`/`403` states; the disconnect that deletes the credential in one transaction. `SYN-S13`,
  `S29`, `S30`.
- [x] **3.5 Mapping.** `SYN-S14` to `S19`. `S15`'s and `S19`'s sync clauses are slice 3.6's; see the
  note below.
- [x] **3.6 The sync.** The window, the storage rules, the date conversion, the amount parsing, the
  deduplication. `SYN-S15`, `S19`, `S22` to `S25`, `S36` to `S42` — with `S20` and `S21` the
  scheduler's (3.8, below) and `S43` to `S46` 3.7's. New here: `sync/domain/window.py` (`SYN-R23`),
  `sync/domain/storing.py` (`SYN-R34` to `R37`), `sync/domain/runs.py` (`SYN-R47`),
  `sync/application/syncing.py` and `POST /api/connections/{id}/sync` (`SYN-R22`'s manual sync), and
  the three writers the rules forced — `sync/adapters/runs.py`, `accounts/adapters/synced.py` behind
  a `SyncedRows` port, and `SqlHouseholds.time_zone_of` behind a `Households` port. The progress note
  below records the RED runs, the gates, the four faults its own tests had, and the nine decisions.
- [x] **3.7 Failures.** `SYN-S26`, `S27`, `S31` to `S35`, `S43` to `S46`. New here:
  `sync/application/retrying.py` (`SYN-R42`'s three retries and the wait handed in as a seam),
  `sync/application/history.py` (`SYN-R48`'s read) and `ReportedSet.error_about` (`SYN-R41`), the run
  written twice — begun and finished (`SYN-R27`) — and the first migration since 3.4
  (`0009_a_seventh_attempt_outcome`). `S26` is held as far as a server can hold it: the refusal is
  tested through the manual route, and the *scheduled* run that reaches it is 3.8's. `S35`'s screen is
  3.9's; what is held here is the half the server owns. The progress note below records the RED runs,
  the gates, the five faults its own tests had, and the decisions.
- [x] **3.8 The scheduler and the worker.** `SYN-S20`, `S21`, `S26`'s scheduled half and `S28`. New
  here: `sync/domain/schedule.py` (`SYN-R21`'s day and `SYN-R22`'s hour as rules over instants),
  `sync/application/scheduling.py` (the day's work, one connection at a time, containing each one's
  refusal — `SYN-R28`), `entrypoints/worker.py` (the process, and the sync job it runs), the
  household's own `sync_hour` (migration `0010_a_household_sync_hour`, set by an Owner through
  `IDN-R11`'s route), and `SyncTooSoon` — the refusal that names when the next sync is allowed. The
  progress note below records the RED runs, the gates, the one real regression this slice's own rule
  caused (a validation call is not a sync), the thirteen faults it then found, and the decisions.
- [x] **3.9 The connection screens.** The three screens of the approved
  `docs/mocks/phase-03-simplefin/` — Connections, Map accounts, Run history — over the routes slices
  3.1 to 3.8 built, with the state block that `failure-states.html` draws five times as one
  component (`SYN-S35`), the sub-navigation Connections becomes under Settings, and the three
  backend things the mocks need and nothing answered: `PATCH /api/connections/{id}` (`SYN-R01`'s
  edit, with the mock's Rename control behind it), `RunsFacts.next_manual_sync_allowed_at`
  (`SYN-R22`'s limit, named by the server rather than worked out by the screen) and
  `ConnectionFacts.created_by_member_id` (`SYN-R07`'s creator, which the card prints and no response
  had carried). **Then the full gate, a handoff and a stop.** This phase also ends with the manual
  check against the real SimpleFIN Bridge, written into `docs/operations.md`, because a fake cannot
  prove the real configuration. The progress note below records the files, the RED runs, the gates,
  the faults the screens found in the API and in my own tests, and the decisions.

### Phase 4 — Categories and rules `[x]`
Spec: `004-categories.md`, all 30 scenarios.
Mocks: `docs/mocks/phase-04-categories/` — Categories, Rules list, Rule editor, Apply-to-existing
preview, Review queue. **Stop for approval.**
- **Approved** (2026-12-02), and the three things it had to settle were settled as drawn: the set is
  a **Settings** item with the rules under it (decision 1); the queue is a **third item in the money
  area's sub-navigation**, which changes a page phase 2 approved (decision 2); and `CAT-R05`'s chart
  palette takes **six colours added to the approved token sheet** as `--chart-3` to `--chart-8`,
  which are now declared there with their ratios beside them and in `frontend/src/app/tokens.css` as
  `--color-chart-3` to `--color-chart-8` (`backend/tests/unit/test_tokens.py` holds the two sheets
  equal, and the phase 0 renders are unchanged by the addition — no approved page drew those six).
  The five pages, their PNGs at 1440x900, in a browser frame and at a phone width, `categories.css`
  and the `README.md` with its twelve decisions are what was approved.
- **Four corrections before slice 4.7 began** (2026-12-02), all the spec's and all recorded in the
  folder's README under "What slice 4.7's review changed": `review.html`'s "left alone" line named a
  member and a time `CAT-R27` and `CAT-R36` do not record; `apply-to-existing.html`'s skip report
  named one reason where `CAT-R22` asks for **each** reason, and its two rows of "already Groceries"
  are the split reason's rows; the apply report's largest figure was 40 where the rows it would
  change number 35 (`CAT-R20`, `CAT-S18`); and `rules.html` and `rule-editor.html` drew a per-rule
  "Matched, 30 days" figure and a "Matched this month" total that **no requirement asks for and
  nothing in this phase computes**. The render was repeated as `p4-mocks-render4` (`exit=0`, 11 pages
  = 33 captures over both folders; the phase 0 PNGs are untouched, which is what adding a token
  nothing draws looks like). One limitation is recorded rather than papered over: the two corrections
  that land below the fold — the review queue's line and the editor's panel — are **not visible in
  the PNGs**, because the renderer captures a 1440x900 viewport and the pages are longer than one.
- **Read against the spec word by word, before slice 4.1** (2026-12-01), and it found two more faults,
  both the mocks': `CAT-R03`'s default set is **fourteen** (two income plus the twelve expense names
  `CAT-S01` counts) and the pages said fifteen in five places, and the empty state offered a
  "Restore the default set" control that **no requirement gives a member**. The spec won both; the
  corrections and why they were easy to miss are in the folder's README under "What the review against
  the spec changed", and the render was repeated as `p4-mocks-render3` (`exit=0`, 15 captures).
- [x] **4.1 Category domain and the default set.** `CAT-S01` to `S04`, `S09`. The `Category` record
  of `CAT-R01`, the name rule of `CAT-R02` (1 to 40 characters, unique in the household without regard
  to case and across both kinds), the two kinds of `CAT-R01` and `CAT-R07` (settled at creation),
  the eight-slot chart palette of `CAT-R05`, the hundred-category limit of `CAT-R04`, the role rules of
  `CAT-R06` (an active Member creates; a Viewer creates, renames, recolours and deletes nothing), and
  the fourteen categories of `CAT-R03` that setup makes. The progress note below records the RED run
  that failed on my own syntax error before it failed for the right reason, and the count the mocks had
  wrong.
- [x] **4.2 Migration and categories.** `categories`, `category_rules`; the unique name and the
  unique priority. `CAT-S05` to `S08`. Revision `0011_categories_and_rules` creates both tables with
  the checks that hold `CAT-R01`, `R02`, `R05`, `R07` and `R12`, the two keys `0004` deferred on
  `transactions.category_id` and `transaction_splits.category_id`, and the two triggers a table
  constraint cannot express — the hundred-category count of `CAT-R04`, deferred, and the kind of
  `CAT-R07`, which no update may change. New here: `categories/adapters/*` (the tables, the store,
  the area's database and the writer `CAT-R03`'s set is made by), `accounts/adapters/categorised.py`
  (the four rows a delete moves, behind a port), `categories/domain/acts.py` (the rename, the recolour
  and the delete's target, with five refusals), `categories/application/*` (the five acts, the read,
  the trail's four kinds), the setup seam that gives a new household its fourteen categories in the
  transaction that makes it, and three test files — `test_schema.py`, `test_category_acts.py` and
  `test_setup_categories.py`. `CAT-S01`'s storage half is here too, named with the domain's. The
  progress note below records the three genuine RED runs, the run that failed on my own lint and was
  retaken honestly, the four of accounts' schema tests the new keys broke, the three identity files
  whose `TRUNCATE` lists gained the two tables, and the decisions.
- [x] **4.3 The rules engine.** Conditions, normalization, priority and the first match.
  `CAT-S10` to `S15`, `S21`. `categories/domain/rules.py` is the engine: the four conditions of
  `CAT-R13` with all of them having to hold, `CAT-R14`'s normalized comparison (no case, no
  punctuation, nothing rewritten), `CAT-R15`'s first match in priority order with a paused rule
  passed over, and `CAT-R12`'s checks — at least one condition, a priority the household does not
  hold, a state that is one of the two. Nine new refusals, `categories/application/rules.py` (the
  create, the pause and the resume as one act, the delete, the read), `categories/adapters/rules.py`
  (the store) and `categories/adapters/choosing.py` — the one implementation the accounts area and
  the sync area are each handed through a port of their own. The three moments `CAT-R16` names are
  wired: a manual entry and an imported row ask in the accounts area's own use cases, and a synced
  row asks in `sync/application/syncing.py` before it is stored, every one of them on the caller's
  own connection so the category commits with the row. `accounts/adapters/known.py` is the read
  behind `CAT-R13`'s account condition. The progress note below records the three RED runs, the run
  that stopped at the type check, the twelve phase-2 tests slice 4.2's key had broken without its
  gate seeing it, the file that had to be rebuilt after three inserts landed inside functions, and
  the decisions.
- [x] **4.4 Apply to existing, and undo.** `CAT-S16` to `S20`. Before any code: an amendment, approved.
  `CAT-R17` and `CAT-R22` turn on telling a category a member set from one a rule set, `CAT-R21`'s undo
  needs what each row had before, and the schema held neither fact — so
  `docs/amendments/004-categories-a-member-set-it.md` was written and the user approved it, adding
  `CAT-R36` to `004` and clarifying `CAT-R16`, `CAT-R17` and `CAT-R22`. Then revision
  `0012_category_source_and_changes` adds one column and one table —
  `transactions.category_source` (`MEMBER` | `RULE` | `REVIEWED`, with the value held to the category it
  describes) and `rule_application_changes`, one row per transaction an application changed, which is
  what the undo restores from. `categories/domain/applications.py` is the decision (`plan_application`:
  the rows this rule is the winner for, the member-set skips, the split skips, the ones already
  carrying its category, and the previous category of every change), `categories/domain/rules.py` gains
  `prefilled_from` (`CAT-R18`), and `categories/application/applications.py` is the three acts —
  `ApplyRule` (the report and the confirmation as one act with two answers), `UndoRuleApplication`, and
  `CreateRuleFromATransaction`. `shared/domain/categorisation.py` holds the two values two areas both
  speak, `accounts/adapters/candidates.py` is the accounts area's reader and writer for the rows an
  application runs over (`CAT-R23`'s scope is that area's rule), and `categories/adapters/applications.py`
  is the record. The column is written by every act that sets a category: a member's entry and edit
  (`MEMBER`), the `CAT-R16` seam of the import and the sync, and this slice's application (`RULE`). The
  progress note below records the eight failing runs between the first RED and the green, the three
  rounds of damage my own prose-reflowing script did to eight files, the revision id that was too long
  for Alembic's own column, and the decisions.
- [x] **4.5 The review queue.** `CAT-S22` to `S25`. The queue is one read and one act, and neither
  invents a way to set a category: `categories/domain/queue.py` is what the queue is (`ReviewQueue`
  and the count `CAT-R26` asks for, and `leaving_it_uncategorized` — the decision that writes
  `REVIEWED`, refusing a row that already carries a category), `categories/application/queue.py` is
  `ReadReviewQueue` and `LeaveUncategorized`, `accounts/adapters/waiting.py` is the query — waiting
  is no category and no `REVIEWED`, a row whose value is in its parts is not waiting, newest first —
  and `accounts/adapters/scope.py` is `ACC-R11`'s visibility in one place, now shared with slice
  4.4's own reader. `WaitingTransaction` joins `CategorySource` and `CategorisableRow` in
  `shared/domain/categorisation.py`, because the queue is this area's and the query is the accounts
  area's. Setting a category from a queue row stays the transactions screen's own edit (`ACC-R22`),
  which `CAT-S23` and the second half of `CAT-S25` drive through the real route. The progress note
  below records the two RED runs, the sync limit its own test walked into, and the decisions.
- [x] **4.6 Monthly totals.** `CAT-S26` to `S30`. This is the figure `006` and `008` both read.
  `categories/domain/totals.py` is the arithmetic and the four records it answers with — a split
  counted by its parts (`CAT-R29`), the two sides of the month decided by the categories' own kinds
  so a refund lowers what its category spent and nothing is netted (`CAT-R31`), every category
  answered for with a zero rather than left to the reader to supply (`CAT-R32`), and the
  uncategorized money carried beside the categories rather than folded into one (`CAT-R33`) —
  `categories/application/totals.py` is `ReadMonthlyTotals`, the one use case the categories
  endpoint, the dashboard's panel and the forecast all read (`CAT-R34`, `SPD-R36`), and
  `accounts/adapters/totals.py` is the query: the month's rows through that area's own repository,
  with the ones that count chosen by that area's own `counted_in_figures` (`ACC-R20`, `ACC-R23`,
  `ACC-R28`) rather than by a second rule written in SQL, and the one part of the scope a figure
  cannot be made of — a linked account holding no live transaction (`CAT-R32`, `SPD-R25`).
  `CountedTransaction` joins the shared records for the same reason the others are there.
  `CAT-S30`'s first clause names three readers and one of them exists in this phase: what makes the
  three answers identical — one computation — is asserted, and the identity itself is named by phases
  6 and 8 when the other two readers exist. The progress note below records the three RED runs, the
  four faults its own tests had, and the decisions.
- [x] **4.7 Categories UI.** **Gate passed (`scripts/check.sh --only CAT`), handoff made.** Two halves,
  both done and verified — see the two progress notes below. The API half is `categories/api/` —
  `categories.py` (the set, the acts on one category with `CAT-R08`'s counts beside it, and `CAT-R34`'s
  month), `rules.py` (the four acts on a rule, the rule a transaction prefills and the three that are
  about applying one), `queue.py` (the read and `CAT-R27`'s act) and `facts.py` — with `viewer.py`
  declaring this area's own
  `RequestViewer`, wired in `entrypoints/api.py` on the categories area's own database. Two acts were
  found missing and added: **`EditRule`**, because `CAT-R19` names "change" and the approved
  `rule-editor.html` has drawn a Save since its first render, and **`ReadOneCategory`**, because the
  approved `categories.html` shows what a delete would move beside the control that deletes. The second
  half is `features/categories/` — the set, the rules, one rule, the apply sheet and the queue — with
  `lib/api/categories.ts`, seven vitest files (58 tests), the Settings item, the money area's third
  sub-navigation item and the count beside it, and three figures the mocks drew moved to the screens of
  the acts that produce them. **Zero mock or stub code; every refactor left the gates green.**

### Phase 5 — Bills `[x]`
Spec: `005-bills.md`, all 37 scenarios.
Mocks: `docs/mocks/phase-05-bills/` — eleven pages: the Bills list, the next thirty days, the findings
to confirm, the confirm sheet, the dismissals, one bill with its dates, the price history, linking a
payment by hand, adding and changing, the six states, and who reads what. **Approved 2026-12-02.**
- [x] **5.1 Detection.** Grouping, cadences, thresholds, the price step, repeatability, and the
  exclusions. `BIL-S01` to `S09`. *(the computation; slice 5.2 stores and repeats it — see the note)*
- [x] **5.2 Migration and bills.** `bills`, `bill_occurrences`, `bill_candidates`,
  `bill_dismissals`, `bill_price_history`. `BIL-S10` to `S14`. *(the five tables, the acts, the
  dismissal of `BIL-R12` and the one row a repeated run leaves — see the note)*
- [x] **5.3 Due dates.** `BIL-S15` to `S18`. *(the twelve months, the clamp, the window, a moved
  date and a paused bill — see the note)*
- [x] **5.4 Matching.** `BIL-S19` to `BIL-S26`. *(the six conditions, both ways in, the member's own
  unlink and the sixth table — see the note)*
- [x] **5.5 States.** `BIL-S27` to `S32`. *(the state, the text it is read as, the skip a member
  makes and the thirty days they read next — see the note)*
- [x] **5.6 Price history and visibility.** `BIL-S33` to `S37`. *(the entry a hand link records, the
  acceptance that prices a bill, and the scope every read and act is answered in — see the note)*
- [x] **5.7 Bills UI.** *(the routes and the eight screens over them — see the two notes below;
  their vitest files and the phase's full gate are green, and the gate prints `GATE PASSED`)* **Then
  the full gate, a handoff and a stop.**

### Phase 6 — Forecast `[x]`
Spec: `006-forecast.md`, all 28 scenarios.
Mocks: `docs/mocks/phase-06-forecast/` — the Forecast page with the chart, the period table and the
basis statement. **Approved 2026-12-03.**
- [x] **6.1 The horizon and the clock.** `FCT-S01` to `S04`. *(the four months, the month in progress
  with its days, and the two rules that nothing is stored and no past month appears — see the note)*
- [x] **6.2 Actual.** `FCT-S05`, `S06`. *(no arithmetic at all: the figures are the categories
  area's one computation, read across a port — see the note)*
- [x] **6.3 Committed.** `FCT-S07` to `S14`. *(the dates come from the bills area across a port; the
  period rule, the overdue rule and the label are the forecast's own — see the note)*
- [x] **6.4 Projected.** `FCT-S15` to `S20`, including the subtraction of committed amounts and the
  days-remaining scaling with exact rounding. *(each category's own months, less what its bills cost
  in them; a month's days with the leftover on the last; the months the household has — see the note)*
- [x] **6.5 The guarantees and the basis statement.** `FCT-S21` to `S28`. *(the one answer of
  `FCT-R26`, the statement generated from its own figures, the age of the synced input, and the
  determinism, read-only, scope and one-computation guarantees — see the note)*
- [x] **6.6 Forecast UI.** *(the route the page and the panels read, and the six screens over it — see
  the two notes below; the phase's full `scripts/check.sh --only FCT` battery prints `GATE PASSED`)*
  **Then the full gate, a handoff and a stop.**


### Phase 7 — Insights `[x]`
Spec: `007-insights.md`, all 34 scenarios.
Mocks: `docs/mocks/phase-07-insights/` — the Insights page, one card per rule, and the dismissed and
snoozed states. Drawn on 2026-12-03: seven pages, twenty-one images, fifteen decisions and seven
questions, all in the note at the end of section 7. **Approved on 2026-12-03**, after
`insights.phone.png`'s filter chips were wrapped and reviewed; no UI test and no UI code before that
came (`.clinerules` section 7).
- [x] **7.1 The engine.** Deduplication, determinism, one rule failing alone, update and withdrawal.
  `INS-S01` to `S06`, `S07` to `S14`.
- [x] **7.2 Migration.** `insights`, `insight_evidence`, `insight_states`.
- [x] **7.2 continued, the store.** `SqlInsights.known_of_household` and `SqlInsights.save`.
  `INS-S01`, `S07`, `S11`, `S12` and `S14` are facts about the database (the last one had been
  waiting since 7.1). See the note below.
- [x] **7.3 The six rules.** `PRICE_INCREASED` `INS-S15`; `DUPLICATE_SUBSCRIPTION` `S16`, `S17`;
  `CATEGORY_ABOVE_USUAL` `S18`, `S19`; `BILL_EARLIER_OR_EXTRA` `S20`; `NEW_REPEATING_CHARGE` `S21`,
  `S22`; `BANK_FEES` `S23`, `S24`. Each rule gets its own slice if it needs one.
- [x] **7.3 first, `PRICE_INCREASED`.** `spendle.insights.domain.rules.price_increased`, with the
  survey, the monthly arithmetic and the rules package it needed. Named by `INS-S15` and `INS-S05`.
  Built on the approved folder's severities, which the note below records.
- [x] **7.3 second, `DUPLICATE_SUBSCRIPTION`.** The pair rule, with the two facts the survey was
  missing (a bill's kind and its expected amount). Named by `INS-S16` and `INS-S17`, with a third
  test pinning the 25 per cent's base as the approved folder reads it.
- [x] **7.3 third, `CATEGORY_ABOVE_USUAL`.** The two-threshold baseline rule, with the survey's
  three records for a category's month and the months behind it. Named by `INS-S18` and `INS-S19`.
- [x] **7.3 fourth, `BILL_EARLIER_OR_EXTRA`.** A window paid twice, with the survey's record of a
  bill's window and the payments inside it. Named by `INS-S20`.
- [x] **7.3 fifth, `NEW_REPEATING_CHARGE`.** A proposal nobody has answered inside the last 60 days,
  with the survey's record of a candidate, its detection day and the run's own read day. Named by
  `INS-S21` and `INS-S22`.
- [x] **7.3 sixth, `BANK_FEES`.** The fees category over its last 90 days, tracked by its own id, with
  the survey's fee row and nothing at all when that category has been deleted. Named by `INS-S23`.
- [x] **7.3 seventh, the amendment `INS-R20`'s read needs.** `CAT-R37` and revision `0016`: setup
  records the name `CAT-R03` gave each category, so the "Fees" category is findable by an id that a
  rename does not move. Named by `CAT-S31`; `docs/amendments/004-the-name-setup-recorded.md` is the
  amendment the user approved on 2026-12-03.
- [x] **7.3 eighth, the accounts crossing of the read.** The household's rows a figure is made of,
  over a span of days, crossed from the accounts area as `SiftedTransaction` through
  `spendle.accounts.adapters.insights`. Named by `INS-R17`, `INS-R21` and `INS-R02`.
- [x] **7.3 ninth, the bills crossing of the read, begun.** The household's bills and their price
  history, crossed from the bills area as `spendle.shared.domain.billing` through
  `spendle.bills.adapters.insights`. Named by `INS-R07`, `INS-R15` and `INS-R21`.
- [x] **7.3 tenth, the bills crossing continued: the due dates.** Each date a bill falls due on,
  its `BIL-R18` window and the payments inside it, crossed the same way (`DueDateAsRead`,
  `PaymentAsRead`). Named by `INS-R07`, `INS-R18` and `INS-R21`.
- [x] **7.3 eleventh, the bills crossing finished: the candidates.** Each proposal, the rows
  `BIL-R01` grouped under it, whether a bill came from it and its detection day in the household's
  own zone (`CandidateAsRead`, `SpendingAsRead`). Named by `INS-R19`, `INS-S22` and `BIL-R08`.
- [x] **7.3 twelfth, the fees category crossing.** `TheFeesCategory`'s answer proven against the
  real schema: the id and the name it has now, a rename keeping the id, a deleted category answering
  nothing, and the lookup being the name **setup recorded** (`CAT-R37`) rather than the current one.
  No production code was needed; the teeth of the tests are shown by mutation. Named by `INS-R20`
  and `CAT-R37`.
- [x] **7.3 thirteenth, the run's own household.** Who a run is for and the zone its days are its own
  crossed from the identity area (`TheHouseholdOfTheRun` port, `TheHouseholdForTheInsights` adapter).
  Named by `INS-R07`, `SPD-R05` and `IDN-R01`.
- [x] **7.3 fourteenth, the household's categories.** The id each row carries and the name it has now,
  crossed from the categories area (`TheCategoriesOfTheHousehold` port,
  `TheCategoriesForTheInsights` adapter), which is the last thing the assembly waits for. Named by
  `INS-R17`, `CAT-R02`, `CAT-R08` and `CAT-R11`.
- [x] **7.3 fifteenth, the read that gathers a survey.** This area's own database
  (`spendle.insights.adapters.database`, poolless, taking the categories area's reader of `CAT-R37`
  as a constructor argument and building it per transaction), the `Database`/`Repositories` protocols
  beside the ports, and `ReadTheSurvey` (`spendle.insights.application.survey`) — the household asked
  for once, `read_on` as `to_local(clock.now(), zone).date()`, one span that covers the three baseline
  months and `INS-R20`'s ninety days together, the months cut out of what comes back with a short
  month capped at its own length, and the eight records of `Survey` assembled from the five crossings.
  Seven tests over the real database in `backend/tests/integration/insights/test_the_survey.py`, with
  the two crossings whose own tests live elsewhere (the accounts rows and the bills area's five
  records) as readers built from literal records. Named by `INS-R07`, `INS-R10`, `INS-R17`, `INS-R19`,
  `INS-R20`, `INS-R21`, `SPD-R01`, `SPD-R05`, `SPD-R26`, `SPD-R36`, `CAT-R29`, `CAT-R33` and
  `CAT-R37`. The whole gate still waits for the run: `INS-R09`'s port and adapter, the composition
  root, and `scripts/check.sh`.
- [x] **7.3 sixteenth, the `Insights` port.** `spendle.insights.application.ports.Insights` — what a run
  does to this area's own rows: `known_of_household` before the rules are asked and `save` after them,
  the household's `Insight` records in and out, with `SqlInsights` of `adapters/store.py` the adapter
  that satisfies it. One test added to `backend/tests/integration/insights/test_store.py` (six there
  now): a real run reading and writing its household through the port rather than through the class.
  Named by `INS-R09`, `INS-R11` and `INS-R12`. RED was `Module "spendle.insights.application.ports"
  has no attribute "Insights"`; the slice gate then passed with 6 passed, and the guards — the insights
  suites, `test_layering` and the unit tests of this area — 137 passed.
- [x] **7.3 seventeenth, the store a transaction hands over.** `Repositories.insights` in
  `spendle.insights.application.ports`, and `spendle.insights.adapters.database` builds it per
  transaction (`SqlInsights(connection, clock=...)`), so `create_database` and `SqlDatabase` now take
  the clock the store mints an evidence row's id from. That is the bills area's own arrangement —
  `Repositories.bills`, `.candidates`, `.occurrences` — applied to this area's table. One test added
  to `backend/tests/integration/insights/test_the_fees_database.py` (three there now):
  `SPD-R26`/`INS-R11`, the store a transaction hands over is a real one over the real tables. Named by
  `SPD-R26`, `INS-R11` and `INS-R12`. RED was `Unexpected keyword argument "clock" for
  "create_database"` plus `"Repositories" has no attribute "insights"`; the slice gate then passed with
  50 passed over the whole insights integration suite, and the guards — that suite, `test_layering`,
  the unit tests of this area and the bills crossing — 157 passed. **Two test call sites changed
  because the constructor changed**, `test_the_fees_database.py:42` and `test_the_survey.py:148`, each
  gaining `clock=FixedClock(now)`; no assertion moved.
- [x] **7.3 eighteenth, the run itself — the silence paths (17a).** `spendle.insights.application.run`,
  `RunTheInsights`, taking `TheHouseholdOfTheRun`, `ReadTheSurvey`, this area's `Database` and the
  `Clock`. Order: ask the household and answer nothing while unset up (`IDN-R10`); read the survey and
  answer nothing if the read says so; then one transaction — `known_of_household`, the six rules asked,
  `the_engine_run` once over all six reports, `save`.
  **The one design point that has to be got right:** `run_the_rules` is generic in the survey type and
  each rule's protocol is narrower than the whole `Survey`, so the six are asked as six calls —
  `run_the_rules(rules=[PriceIncreased()], survey=survey)`, then `DuplicateSubscriptions()`,
  `CategoryAboveUsual()`, `BillEarlierOrExtra()`, `NewRepeatingCharge()`, `BankFees()`, each `*`-unpacked
  into one `reports` tuple — which keeps the type parameter concrete instead of forcing an `Any`, which
  this project's lint rules forbid. All six rules are argument-free (no `__init__` in any of the six
  modules), so nothing is threaded into them. That fixed order is also what `INS-R08` rests on. Then
  `the_engine_run(household_id=…, reports=…, known=…, clock=…)` **once**, over all six reports together,
  so two rules reaching one dedup key still leave one row (`SPD-R19`), and `await
  repositories.insights.save(outcome)` — the read and the write commit together or not at all (`SPD-R26`).
  Tests in `backend/tests/integration/insights/test_the_run.py`, needing only an identity household and
  this area's tables: an unset-up household answers nothing; a set-up one with no rows raises nothing,
  stores nothing and changes no other area's row (`INS-R07`, `INS-R14`); two runs over that data answer
  the same outcome (`INS-R08`).
  **Built, and verified.** `backend/src/spendle/insights/application/run.py` — `RunTheInsights` and
  `the_six_rules`, and `backend/tests/integration/insights/test_the_run.py` — four tests over three
  real databases made by the real migrations (identity, categories, insights) with the real crossings
  and nothing-standing-in readers for the accounts rows and the bills records: an unset-up household
  answers `None`; a household with no rows asks all six rules in `THE_SIX`'s order, fails none, raises
  nothing and leaves zero rows in `insights` and `insight_evidence`; two runs answer an equal outcome;
  and the identity and categories tables hold the same counts before and after. **One thing the plan
  got wrong and the code fixed:** `DuplicateSubscriptions` is `DuplicateSubscription`, singular — the
  mypy error named it. Also met here: `ruff check --fix` was run over the two new files for the one
  `I001` import-ordering fix, and no other file was touched by it.

  ```
  7-3-18-red:    finished name=7-3-18-red exit=1  lint on my new test first: two E501s and an
                 undefined `uuid` (my heredoc dropped the import)
  7-3-18-red2:   finished name=7-3-18-red2 exit=1  the RED, for the right reason:
                 test_the_run.py:44: "spendle.insights.application.run": module is installed, but
                 missing library stubs or py.typed marker
  7-3-18-green:  exit=1  format only
  7-3-18-green2: exit=1  206 errors: my docstring rewrite had written a bare `"""` into the test's
                 first line, so the file's head was a string, not a docstring; and run.py's
                 import block needed sorting
  7-3-18-green3: exit=1  mypy: no attribute "DuplicateSubscriptions"; maybe "DuplicateSubscription"
  7-3-18-green4: finished name=7-3-18-green4 exit=0 seconds=10  ruff … All checks passed!
                 mypy --strict … Success: no issues found in 491 source files  pytest … 4 passed
  7-3-18-guards: finished name=7-3-18-guards exit=0 seconds=20  the insights suites,
                 test_layering and this area's unit tests — 142 passed in 5.67s
  ```

- [x] **7.3 nineteenth, the run's stored finding (17b).** The same run with a fees category and rows
  inside it, so `BANK_FEES` finds something: the insight is stored under its key and a second run raises
  no new row (`INS-S07`), and one rule failing leaves the others alone (`INS-S10`).

  **The two crossings, read and pinned (start of 17b).** Neither is a bare callable, and both wrap this
  side's own use case rather than reaching into the other area's layers:

  - `spendle.accounts.adapters.insights.SiftedTransactionsForTheInsights(*, sifted: ReadSiftedTransactions)`
    — `await crossing(household_id=…, since=date, until=date) -> list[SiftedTransaction]`, wrapping
    `spendle.accounts.application.insights.ReadSiftedTransactions` (`INS-R17`, `INS-R20`, `INS-R21`).
    Rows are named in `spendle.shared.domain.categorisation.SiftedTransaction`.
  - `spendle.bills.adapters.insights.BillsForTheInsights(*, read: ReadTheBillsForTheInsights)` —
    `await crossing.all_for_the_insights(household_id=…, zone: Zone) -> BillsAsRead`, wrapping
    `spendle.bills.application.insights.ReadTheBillsForTheInsights` (`INS-R07`, `INS-R15`, `INS-R19`).
    Rows are named in `spendle.shared.domain.billing.BillsAsRead`.

  So this half arranges a fees category with rows inside it through the **accounts** area's own rows and
  its test-support factory, and answers the bills side with a stair that stands in for it unless the
  assertion needs bill candidates. Next reads before the RED: `spendle.accounts.application.insights`,
  `spendle.views.accounts`' schema for the table a `SiftedTransaction` is read out of, and
  `tests/support/accounts.py`, since this area has no `tests/support/insights.py` and `test_the_survey.py`
  doubles these two crossings rather than using them.

  **Built, and verified — with one thing said plainly.** `backend/tests/integration/insights/
  test_the_finding.py` is new and no source file changed: the run's own chain was already complete, so
  this slice's work was arranging rows a rule looks at and proving what the store does with them. The
  RED was therefore *not* a missing-module RED — `7-3-19-red` and `7-3-19-red2` both failed on defects in
  my own new test (a hardcoded-password `S106`, a compound `PT018`, `the_finding` annotated `Finding`
  where the store hands back `Insight`, and a `starting=` argument the identity database requires), which
  is the wrong reason to fail and is recorded as such rather than dressed up as a red step. What stands
  in its place is that the file's three assertions are ones the implementation could fail: if `save` did
  not dedup, the second run would leave two rows and `INS-S07`'s test would say so.

  The arrangement: four real charges of `-3000` on the 10th of September, October, November and December,
  written through the real metadata, read by the real `SiftedTransactionsForTheInsights`; a run day of
  2026-12-16, so the window holds three of them over ninety days (the drawn `$90.00`, `$30.00` a month)
  and the September charge falls outside it into a baseline; the household's fees category is a real row
  carrying `default_name='Fees'`. `BANK_FEES` is then the only finding, `INFO` and `HIGH`, keyed by the
  category's id, with three evidence rows.

  **`INS-S10` is not proven here and 17b is done anyway.** Making one rule genuinely fail needs a rule
  that raises over the real read, and no honest arrangement produces that; the engine's own
  `failures` handling is proven where the engine is, in this area's unit tests. The plan line keeps
  `INS-S10`'s name, so this is a gap to close deliberately — with a rule that raises on purpose, or by
  naming the engine test that already covers it — rather than to leave as an unexamined box.

  ```
  7-3-19-red:    finished name=7-3-19-red exit=1   my test's own defects: S106 and PT018
  7-3-19-red2:   finished name=7-3-19-red2 exit=1  my test's own defects: two mypy errors —
                 "Missing named argument \"starting\"" and "got \"Insight\", expected \"Finding\""
  7-3-19-green:  finished name=7-3-19-green exit=0 seconds=10  ruff … All checks passed!
                 mypy --strict … clean  3 passed in 0.75s
  7-3-19-guards: finished name=7-3-19-guards exit=0 seconds=20  the insights suites,
                 test_layering and this area's unit tests — 145 passed in 5.98s
  ```
- [x] **7.4 Per-member states and the list.** `INS-S25` to `S34`, in six sub-slices: a member's own
  state, the list's order and totals, its filters, the savings figure and the freshness are five
  different reads over four different sources, and each is worth its own red.
  - [x] **7.4a A member's act kept: dismissing a finding.** `INS-S25`, `S26`, `R22`, `R23`, `R25`.
  - [x] **7.4b A snooze and its window.** `INS-S27`, `R24`.
  - [x] **7.4c The list: order, paging, the open total and what is hidden.** `INS-S29`, `S30`, `S13`'s
    read, `R26`, `R27`, and `INS-R13`'s scope — an insight on an account the viewer may not read is
    not returned.
  - [x] **7.4d Filters, and what each rule raised or withheld.** `INS-S31`, `R28`.
  - [x] **7.4e The savings total and the freshness of the data behind it.** `INS-S32`, `S33`, `R29`,
    `R30`.
  - [x] **7.4f Severity in words, and the money change refused by role.** `INS-S34`, `S28`'s second
    half, `R31`.
  - [x] **7.4g The insights area's routes, and its place in the composition root.** The acts of 7.4a
    and 7.4b and the reads of 7.4c to 7.4f are served to a screen here, and the area is wired into
    `entrypoints/api.py` for the first time. Moved out of 7.4c on this slice's evidence — see the
    design note below. Three sub-slices, because a route cannot be tested without the root that
    builds it, and because the four moments of `INS-R09` are a second subject from the reads they
    follow:
    - [x] **7.4g1 The area in the composition root, and its four routes.** The list, one finding,
      the dismiss and the snooze over HTTP, and the database, the five crossings and the disposal
      that serve them.
    - [x] **7.4g2 `INS-S09`'s sync, import and on-demand moments.** The run after a successful sync
      and after an import, and the recomputation a member may ask for behind
      `POST /api/insights/run`.
    - [x] **7.4g3 `INS-S09`'s once-a-day moment.** The insights job in the worker (`OPS-R12`'s
      second job), with the record of each run in a fourth table (`0017`) that "once a day" is read
      from.
  - [x] **7.4h `INS-S24`: the read's exclusions across the bills crossing.** A candidate whose rows
    are marked "leave out of reports" and a bill whose occurrence is skipped, over the real run —
    the last scenario of this phase with no test named after it.

  **The design of 7.4c, pinned before its test.** 7.4a and 7.4b answer for one finding at a time; what
  is missing is the read that answers with many, and the scope `INS-R13` puts on every one of them.

  - **The domain is `spendle/insights/domain/the_list.py`.** Three things and no I/O:
    `the_order_of(seen)` is `INS-R27` — alerts first, then warnings, then info, newest raised first
    within a severity — and it is a *total* order, so paging it twice cannot return one finding twice
    or drop one. The severity ranks are `Severity.rank`'s, already written for this; the order settles
    ties by id, because `INS-R27`'s "stable order" has to mean an order that is the same on every read
    of the same rows. `the_totals_of(seen)` is `INS-R26`: the count the viewer sees open, and, for
    **every** state a row can hold, how many are hidden from them and why — a count of nought included,
    because a reason left out of an answer is a client guessing whether it was nought or unknown
    (`SPD-R25`). `rests_only_on_rows_the_viewer_may_read(insight, …, readable_transactions,
    readable_bills)` is `INS-R13` as a predicate: a transaction or a bill whose account is not one the
    viewer may read puts the finding out of their reach. A month row is in no account, so it is in no
    private one either — the reading `BIL-R37` makes of a bill with no account.
  - **`TheList` is the domain's answer**: the page (the shared `spendle.shared.domain.pagination.Page`,
    so an insight list has the shape every other list an endpoint returns has) and the totals.
  - **Two crossings are added, one per area that owns a row.** No adapter in this application reads
    another area's tables (every one of the 38 that import a `tables` module imports its own), so the
    question "which of these rows may this member read?" is answered where each row lives:
    `spendle.insights.application.ports.ReadableTransactions`, satisfied by
    `spendle.accounts.adapters.insights.ReadableTransactionsForTheInsights` — one query over
    `transactions` scoped by that area's own `the_accounts_a_member_may_read` (`ACC-R09`, `ACC-R11`) —
    and `ReadableBills`, satisfied by `spendle.bills.adapters.insights.ReadableBillsForTheInsights`,
    which reads the household's bills through `SqlBills` and keeps the ones `spendle.bills.domain.
    visibility.is_readable` allows (`BIL-R36`). The bill side reuses that area's rule rather than
    writing the same condition again in SQL, which is the same reason `is_readable` exists once.
  - **`InsightStates` gains `the_acts_of`**, mapping every insight id this member has acted on to
    their act, read in one query joined to the household's insights. `INS-R26`'s totals and `INS-R27`'s
    order are over *many* findings, so the per-finding `the_act_of` of 7.4a would be one query per row.
  - **`ReadTheList` is the order and the read.** It reads the household's insights, the member's acts,
    the two scopes, drops the findings out of reach, applies `the_state_a_member_sees` to each, orders,
    totals, and pages. **The page holds the hidden ones too**, each carrying the viewer's own state,
    because `INS-R28` filters the list by state and a filter over rows the list never held would have
    nothing to narrow; `INS-R26` is about the *totals*, which is where the hidden ones stop counting.
    **The scope is applied to the household's insights before the states**, so an
    out-of-reach finding is absent from the page, from the open total *and* from the counts of what is
    hidden: `ACC-R11`'s "as if it did not exist" forbids the count too (`CAT-R35` says it of a
    category's incomplete total for the same reason).
  - **`INS-R13` is applied to `_the_insight` as well**, the helper the two acts and `ReadOneInsight`
    share, because `INS-R13` says an insight out of reach is not *returned* — and an act on one would
    say it exists, which is the leak the same sentence forbids. One predicate, four callers.
    `INS-R13`'s own scenario is `INS-S13`, so it is proven here and not by the rules' tests.
  - **A withdrawn finding is not in the list.** `INS-R12` keeps the row after its finding stopped being
    true, and a list a member acts from holds findings: what is kept for the record is not advice. The
    tests' arrangement raises findings through the real store (`SqlInsights`), so a withdrawn row is
    one `save` wrote, not one a test made up.
  - **What is *not* in this slice, said plainly.** The routes: the insights area is in no composition
    root at all (`entrypoints/api.py` builds five areas' databases and not this one's), so serving the
    list and the acts means wiring the whole area into the application — its database, its engine run
    and its two crossings from the root — which is a sub-slice of its own. It is **7.4g** above rather
    than an omission, and this slice's evidence records that its own tests hand the crossings in
    themselves.

  **`the_references` lives in one place.** Both reads need "the rows of one kind these findings
  cite" — the list, to ask `INS-R13` about many findings, and `_the_insight`, to ask about the one it
  is looking for — so it is one domain function rather than a private copy in each application
  module. `7-4c-green6` is the run after that tidy-up: `160 passed`.

  **7.4c, built and verified.** `domain/the_list.py` is new (`HiddenCount`, `Totals`, `TheList`,
  `the_order_of`, `the_totals_of`, `rests_only_on_rows_the_viewer_may_read`, `the_findings_in_reach`),
  as is `application/the_list.py` (`ReadTheList`). The ports gain `ReadableTransactions`,
  `ReadableBills`, `InsightStates.the_acts_of` and the two `Repositories` entries;
  `adapters/states.py` implements `the_acts_of` in one query joined to the household's insights;
  `adapters/database.py` takes and builds the two readers per transaction;
  `spendle.accounts.adapters.insights` gains `ReadableTransactionsForTheInsights` and
  `spendle.bills.adapters.insights` gains `ReadableBillsForTheInsights`; and `_the_insight`, shared by
  the two acts and `ReadOneInsight`, now applies `INS-R13` as well as the list does. The list's tests
  are new (`test_the_list.py`, five tests), and the three tests that build this area's database
  themselves hand the two readers in as the root will.

  **The five tests, and what each could get wrong.** `INS-S29` arranges eight findings and dismisses
  three through `DismissTheInsight`, then reads the open total as 5 with `(DISMISSED, 3)` and
  `(SNOOZED, 0)` — a total that counted a hidden finding, or that left a reason out, fails it.
  `INS-S30` puts two findings of each severity at instants of their own and reads the whole list, then
  reads it again as three pages of two and one page past the end: the order is severity first and
  newest first within it, and the pages put back together are the whole list, each finding once. The
  two `INS-S13` tests use a **real run** over a household whose fees are charged on `sam`'s `PRIVATE`
  account: `sam` reads the finding and a `MEMBER` reads nothing at all — no page, no total, and no
  count of what is hidden either — and the `MEMBER`'s dismissal and single read are both refused as
  `InsightNotFound` while `sam`'s dismissal still works. `INS-R12`'s test writes one withdrawn row and
  one live one through the store and reads only the live one.

  **What the findings are and are not.** They are written through the real `SqlInsights.save`, so a
  row the list reads is one a run's own write produced, and the dismissals are real acts. What is
  arranged rather than run is the *raising*: no honest arrangement of one household's charges makes
  five open findings and three dismissed ones, and `tests/support/insights.py`'s `a_finding` says so.
  A finding with no evidence is refused by the table and `INS-R02`, which is why the builder gives each
  one a month row by default — a month is in no account, so a finding resting on it alone is in every
  member's reach.

  **The layering guard caught a real violation, and the fix was the right one.** `ReadableBillsForThe
  Insights` first built the accounts area's `SqlReadableAccounts` itself, and
  `tests/unit/test_layering.py` failed: *"a adapters module imports spendle.accounts.adapters.scope,
  which belongs to another area"*. The reader is now handed in as the bills area's own
  `ReadableAccounts` port, exactly as that area's bill list takes it, and `tests/support/insights.py`'s
  `readable_bills_for_the_insights` stands for the composition root where a test builds the database.
  That failure is the guard doing its job, and the class's docstring records it.

  ```
  7-4c-red4:       finished name=7-4c-red4 exit=1  the right reason, after my own faults below:
                   tests/integration/insights/test_the_list.py:33: error: Skipping analyzing
                   "spendle.insights.application.the_list": module is installed, but missing
                   library stubs … [import-untyped]
  7-4c-green4:     finished name=7-4c-green4 exit=1  a real fault in three other tests:
                   Missing named argument "readable_transactions"/"readable_bills" for
                   "create_database" — test_the_survey, test_the_run, test_the_fees_database
  7-4c-green5:     finished name=7-4c-green5 exit=0 seconds=10  ruff … All checks passed!
                   mypy --strict … clean   29 passed in 3.12s
  7-4c-guards:     finished name=7-4c-guards exit=1 seconds=120  the layering guard:
                   "a adapters module imports spendle.accounts.adapters.scope, which belongs to
                   another area" — 1 failed, 381 passed
  7-4c-guards3:    finished name=7-4c-guards3 exit=0 seconds=20  ruff, mypy, insights
                   integration, this area's unit tests and the layering guard — 160 passed
  ```

  **Runs that were mine rather than the code's.** `7-4c-red` and `7-4c-red2` (16 then 1 ruff faults of
  my own writing, mostly prose at 101 characters — the same friction as 7.4b), `7-4c-red3` (a format
  fault), `7-4c-green`, `7-4c-green2` and `7-4c-green3` (prose again, then a docstring my own rewrap
  helper damaged at the closing quotes), and `7-4c-guards2` (import order after a scripted edit). Six
  of my own faults, and the lesson this session keeps teaching: write prose at about ninety characters
  and run the linter before the watcher.

  **The design of 7.4d, pinned before its test.** `INS-R28` adds two things to the list 7.4c built: a
  filter, and a count per rule. Two questions had to be settled first, and the second is the one the
  spec's words do not answer on their own.

  *What "each rule has raised or withheld" counts, and why it is not the mock's number.* The approved
  folder's `rules.html` counts what a rule *looked at* and did not raise about — `CATEGORY_ABOVE_USUAL
  1 raised · 11 withheld`, "ten categories under their own baseline and Travel 20 per cent above but
  only $20.00 more". Nothing in this application can answer that: `Rule.inspect` answers with findings
  and nothing else, no column records what a rule examined, and a rule's failure (`INS-R10`) is
  returned in `RunOutcome.failures` and then discarded. `INS-R28`'s own words are narrower — "how many
  **insights** each rule has raised or withheld" — and `INS-S31` settles it the rest of the way:
  "the counts per rule match the rows returned". So the count is of stored insights and no schema
  changes: per rule, `raised` is its insights this member sees open and `withheld` is its insights
  hidden from them. The folder's `rules.html` numbers stay out of reach until a later slice records
  what a rule inspected, and that page is corrected then rather than faked now.

  *A finding out of reach is in neither count.* The approved reading of this slice, as first offered,
  had `withheld` include findings out of the member's reach; it does not, because `INS-R13` forbids the
  answer saying that account exists and 7.4c has already settled that a finding out of reach is absent
  from *every* number the list reports — "as if it did not exist" (`ACC-R11`). A count that moved when
  another member put a finding on a private account would be that leak in the smallest form, so `raised`
  and `withheld` are over the findings in reach, exactly as `Totals` is.

  *The filter narrows the rows; the counts and the totals do not narrow with it.* The folder decided
  that "(Open, Dismissed, Snoozed, All) is a filter on one list rather than a destination of its own",
  and its four chips carry counts for all three states at once — so what a filter narrows is the page,
  and `Totals` (7.4c) and the per-rule counts stay over the member's whole list. That is also what
  makes `INS-R28`'s "report how many insights each rule has raised or withheld" readable as one line
  beside the list rather than as a number that changes under the reader's hands.

  *The shape is the accounts area's.* A frozen `InsightFilters` in the domain, holding `state: State |
  None` and `rule: RuleName | None` — `None` being all, which is the folder's "All" — and carried into
  `ReadTheList` as a keyword argument with a default, so 7.4c's five tests and their call sites are
  left exactly as they are. `the_rows_a_member_asked_for` narrows the ordered list, `the_counts_per_rule`
  names all six rules of `RuleName` in the spec's own order (a rule with nothing to say is named with
  noughts, because "each rule" is the requirement), and `TheList` gains `per_rule`. No new port, no new
  table and no migration: every fact is a stored row and a member's own act.


  **7.4d, built and verified.** `spendle.insights.domain.the_list` gains `InsightFilters`,
  `NOTHING_ASKED_FOR`, `RuleCount`, `the_rows_a_member_asked_for` and `the_counts_per_rule`, and
  `TheList` gains `per_rule`; `ReadTheList` gains `filters`, defaulted to nothing asked for, and
  narrows the page with it. No port, no table and no migration: the files touched are the two
  `the_list` modules, the new test and `PLAN.md`.

  **What the test does, and what each half of it could get wrong.** One household holds a finding for
  every rule but `BANK_FEES`, which holds none — the sixth case the line has to answer for. The three
  findings of `THE_RULES_THEY_SEE` are left open; the member dismisses one rule's finding through
  `DismissTheInsight` and snoozes another's through `SnoozeTheInsight`, so the withheld half comes
  from the acts rather than from rows a test set. Six readings are then made: whole, `OPEN`,
  `DISMISSED`, `SNOOZED`, one rule, and one rule and `OPEN` together — and every claim `INS-S31`
  makes is read off them: each filter narrows, the state reading is the whole list filtered the same
  way, the two filters combine to nothing, the line names all six rules in `RuleName`'s order, and
  for each rule `raised` is what the `OPEN` reading returns for it, `withheld` is the dismissed and
  snoozed readings together, and the sum is what the unfiltered reading holds. The last two
  assertions hold the decision rather than a note: reading with a filter returns the *same* `totals`
  and the same `per_rule` as reading without one.

  **Two faults were the test's own, and both were found by running it.** The first run asserted an
  order among three findings of one severity raised at one instant — which `INS-R27` leaves to the
  id, so the expectation was a mistake and the assertion now compares the filtered reading with the
  whole list filtered the same way instead (the order is 7.4c's subject and `INS-S30`'s test). The
  second gave `BANK_FEES` a finding while calling it the rule with nothing to say, so the count it
  asserted (0/0) could never have been true; the arrangement now leaves that rule with no finding at
  all. Nothing about the code changed for either: `7-4d-green` and `7-4d-green2` failed, `7-4d-green3`
  passed.

  ```
  7-4d-red2:    finished name=7-4d-red2 exit=1  the right reason — the three things 7.4d adds are
                missing: no attribute "InsightFilters" in domain.the_list, no "filters" argument for
                ReadTheList.__call__, no attribute "per_rule" on TheList
  7-4d-green:   finished name=7-4d-green exit=1  my own expectation of an order among equals:
                AssertionError on the OPEN reading's ids
  7-4d-green2:  finished name=7-4d-green2 exit=1  my own arrangement: BANK_FEES held a finding and
                was asserted to count 0/0
  7-4d-green3:  finished name=7-4d-green3 exit=0 seconds=10  ruff … All checks passed!
                mypy --strict … clean   1 passed in 0.57s
  7-4d-guards:  finished name=7-4d-guards exit=0 seconds=20  ruff, mypy, the insights integration
                and unit suites and the layering guard — 161 passed in 8.03s
  ```

  **What the folder's `rules.html` still cannot show.** Its `1 raised · 11 withheld` counts what
  `CATEGORY_ABOVE_USUAL` *looked at* and did not raise about, which is a fact of the run that nothing
  stores: `Rule.inspect` answers with findings, and a rule's failure is returned by `RunOutcome` and
  dropped. This slice reports what `INS-R28`'s own words and `INS-S31`'s own measure ask for —
  insights raised, and insights held back from the member — and `rules.html` is a page whose numbers
  a later slice has to earn, by recording what each rule inspected. That is a limitation of this
  slice, stated here rather than discovered when the screen is built.

  **The design of 7.4e, pinned before its test.** `INS-R29` adds what the findings being read are
  worth a month, and `INS-R30` adds when the data behind each of them was last refreshed. Neither
  question is settled by the spec's words alone, so both are argued here first.

  *The total is over the state being read, not over the page.* `INS-R29` is explicit — "the sum of
  the monthly estimates of the insights in the state the viewer is looking at" — so the savings
  figure follows the state chip and, like the chip, is one number rather than the page's: 7.4d's
  rule filter narrows the rows and leaves the totals, the per-rule counts and this figure where they
  were. Over the folder's "All" it is the whole list's, and over "Dismissed" it is what was set
  aside. The rows it sums are `the_rows_a_member_asked_for`'s with a state and no rule, which is
  that sentence in code rather than a second narrowing written beside it — and a finding out of
  reach is in no number here either (`INS-R13`, 7.4c's reading).

  *A one-payment estimate is not a monthly one, so it is in no total.* `INS-R18`'s second payment is
  "the amount of the second payment" — an `EstimatePeriod.ONE_PAYMENT` estimate, not a rate a month
  — and `INS-R29` sums *monthly* estimates. The approved folder drew the one-off out of the strip and
  its README put the question directly (question 3), so the reading is the folder's: 300, 1599 and
  9000 sum to 10899 whether or not a 6450 one-off sits on the same list. The sum *is* an
  `spendle.insights.domain.insight.Estimate` rather than a second record of its own, because that
  class was written with this requirement in mind — its own docstring says "`INS-R29`'s total is a
  month's" — and its `in_words` is already `SPD-R23`'s label, "$108.99 a month, an estimate", which
  is what "the screen SHALL name the period" asks for.

  *The sync behind the data travels with the insight, not with the list.* `INS-R30` is "every
  **insight** SHALL name when the data behind it was last refreshed, by naming the last successful
  sync", and `INS-S33`'s "when an insight is read, THEN it names that sync" is the reading of *one*
  insight — the read 7.4a already built. So the freshness sits on `SeenInsight` beside the state,
  and both reads answer with it: the rows of a list each name the same instant, which is what the
  approved folder draws, "synced 16 Dec 06:00" on every card. Putting it once on `TheList` was the
  alternative and is rejected: it would leave `ReadOneInsight`'s answer unable to name the sync at
  all, and the requirement is about the insight rather than about the list.

  *The instant, not an age.* `FCT-R30` has a forecast name "the last successful sync **and its
  age**"; `INS-R30` names the sync and stops there. So what crosses is
  `spendle.shared.domain.syncing.SyncedData` — the record the sync area already answers the forecast
  with, and one both areas may name — and no age is computed here. This is one more port of this
  area, satisfied by the sync area's own `ReadTheLastSuccessfulSync` through a new
  `spendle.sync.adapters.insights`, exactly as `LastSyncForTheForecast` satisfies the forecast's.
  `spendle.sync.application.forecast` is renamed to `spendle.sync.application.synced` in this
  slice, because the read is no longer the forecast's own; nothing about the read changes but where
  it lives.

  **7.4e, built and verified.** `spendle.insights.domain.the_list` gains `the_savings_of` and
  `TheList.savings`; `spendle.insights.domain.states` gains `SeenInsight.synced`, which every branch
  of `the_state_a_member_sees` now takes as a parameter; `spendle.insights.application.ports` gains
  `SyncedDataReader` and `Repositories.last_sync`, and this area's database carries it through its
  constructor chain; the list read, the read of one finding and both acts name it. On the other side
  of the crossing `spendle.sync.adapters.insights` is new and `spendle.sync.application.forecast` is
  renamed to `spendle.sync.application.synced`, with the imports that pointed at it moved
  (`spendle.sync.adapters.forecast`, `entrypoints/api.py` and `tests/support/forecast.py`). The test
  is `tests/integration/insights/test_the_savings.py`.

  **What the test does, and what each half could get wrong.** One household holds the scenario's
  three monthly estimates, 300, 1599 and 9000, and two findings besides: a fourth with a monthly
  estimate that is dismissed through the real act, and a fifth carrying `INS-R18`'s one-off. The
  connection holds a last successful sync five hours before the reference time. The first test reads
  the list twice — whole, and narrowed to `OPEN` — and asserts 10899 on the open reading, 13399 on
  the whole one (so the dismissed 2500 is in the reading that looks at it and not in the other), the
  period and the label `"$108.99 a month, an estimate"` (`INS-R29`'s "the screen SHALL name the
  period", and `SPD-R23`'s never-money-saved), and four rows on the open page — so the one-off is
  *present* and its 6450 is in neither number, which is what makes that assertion a test of the sum
  rather than of an arrangement. The second test asserts the same instant on the one finding 7.4a's
  read answers with and on every row of the list, which is the requirement's "every insight" read
  both ways it can be read. The third asserts that a household with no connection names nothing,
  derived from `INS-R30`'s "the last successful sync" and `SYN-R07`'s own absence.

  ```
  7-4e-red3:    finished name=7-4e-red3 exit=1  the right reason — the two things 7.4e adds are
                missing: `"TheList" has no attribute "savings"` at four lines and `"SeenInsight" has
                no attribute "synced"` at three
  7-4e-green5:  finished name=7-4e-green5 exit=0 seconds=10  ruff … All checks passed!
                ruff format … 505 files already formatted
                mypy --strict … Success: no issues found in 505 source files
                3 passed in 0.69s
  7-4e-guards:  finished name=7-4e-guards exit=0 seconds=131  ruff, format and mypy clean
                the insights, sync, forecast and identity suites, the layering guard and the
                entrypoint's — 551 passed in 115.49s
  ```

  **Five runs before those two were mine, and one of the six was the arrangement's.** `7-4e-red`,
  `-red2`, `-green`, `-green2` and `-green3` failed on prose at 101 or 102 columns, on one line ruff
  would have joined, and on two import blocks left unsorted after the module rename — the same
  friction this phase keeps recording, and again fixed before the run that mattered. `7-4e-green4`
  failed in the arrangement rather than in the code: `add_connection` wrote an `ACTIVE` connection
  with no credential and `0015`'s sibling check refused the row, which is `SYN-R12`'s "a connection
  that is not removed holds one" doing its job. No product code changed for any of the six; the
  arrangement and the prose did.

  **Edits to earlier slices' tests, and none of them touches an assertion.**
  `insights_database(...)` gained a required `last_sync`, so the three files that build this area's
  database themselves — `test_the_survey.py`, `test_the_run.py`, `test_the_fees_database.py` — now
  wrap it in `tests/support/insights.py`'s new `the_last_sync` block, and the import
  `tests/support/forecast.py` makes of the renamed module moved. `SeenInsight` also gained a required
  field, and nothing constructs one but `the_state_a_member_sees`. Every other call site in the phase
  is untouched, which is the point of carrying the crossing on `Repositories`: the alternative — a
  port on each of the four reads — was twenty-five construction sites in five files.

  **The design of 7.4f, pinned before its test.** `INS-R31` asks that an insight be *readable as
  text*, with its severity named in words and not shown by a colour alone (`SPD-R34`), and `INS-S34`
  asks it of the list when it is rendered. Two things follow, and they are this slice's two halves.

  - **The words are this layer's; the glyph and the colour are the sheet's.** The bills area settled
    this shape for `BIL-R31`: the state's text is the domain's, so no screen invents it (`SPD-R21`),
    and the mark drawn beside it is the approved sheet's. So `Severity` gains `in_words` — "Alert",
    "Warning", "Info", the three words the approved `insights.html` draws inside its pills — and
    nothing else. `SeenInsight` carries it as `severity_text`, the way `ShownOccurrence.text` carries
    a bill's state, so every read that answers with a finding names its severity in words.
  - **What "not colour alone" is testable as, and what it is not.** A backend cannot see a colour, so
    the assertion with teeth is the one the approved folder makes possible: `insights.css` gives
    `ALERT` and `WARNING` the *same* alert colour and tells those two apart by a glyph and the edge
    of the card, so the two that share a colour must not share a word. A row reading "Alert" for both
    would tell a member the same thing about two different situations — which is `INS-S34`'s "the
    rows differ", on the one channel this layer owns. That the client draws the glyph and the dashed
    edge is the frontend's half of the scenario, and is proven where the screens are.
  - **`INS-S28`'s second half is a crossing, and it adds no code to this area.** "WHEN they attempt
    to change a bill or a transaction through the insights screen, THEN that is refused by role" —
    and the approved `viewer.html` answers it in words: "refused by role: no control for it exists on
    this screen, for anyone". This area owns no write of money at all; its two acts are the role-free
    ones `INS-R25` names. So the refusal is the owning area's (`ACC-R13`, `BIL-R13`, `IDN-R50`),
    reached from the rows a finding rests on: the evidence names the transactions and the bills, and
    a `VIEWER` who tries to change *those rows* is refused before anything is read. The test drives
    the accounts area's `EditTransaction` and the bills area's `ChangeBill` in process — this area's
    routes arrive with 7.4g — and what it proves is not each area's guard (each proves its own) but
    that the rows behind a finding are behind them too, so the insights screen is no way around
    either. The forecast's `FCT-S24` is the precedent: it proves its half through the bills route
    because its area has one.

  **7.4f, built and verified.** `spendle.insights.domain.insight` gains `Severity.in_words` and the
  three words beside the three severities; `spendle.insights.domain.states` gains
  `SeenInsight.severity_text`, so both reads that answer with a finding — the rows of the list, and
  the one finding 7.4a reads — carry the words. The tests are `tests/unit/insights/test_severity.py`,
  `tests/integration/insights/test_the_severity.py` and `tests/integration/insights/test_the_viewer.py`.

  **What each half proves.** The unit test is the vocabulary: three severities, three words, none
  blank and no two alike — the shape `BIL-R31`'s own unit test has. `INS-S34`'s test arranges one
  finding of each severity through the real store, reads the list and then reads each finding on its
  own, and asserts the three words are the ones the approved folder draws and are pairwise distinct,
  with the pair that matters named: `ALERT` and `WARNING`, which the sheet gives one colour, must not
  read as one word. `INS-S28`'s test is the crossing the design note describes — a `VIEWER` sees the
  finding 7.4a's read answers with, then attempts to change the transactions it rests on and a bill
  beside them; each attempt is refused by role, nothing is written, and no `bill_changed` record
  reaches the trail.

  ```
  7-4f-red:      finished name=7-4f-red exit=1  the right reason, and the third test green:
                 `AttributeError: 'Severity' object has no attribute "in_words"` at
                 test_severity.py:23 and `'SeenInsight' object has no attribute
                 "severity_text"` at test_the_severity.py:92 — 2 failed, 1 passed
  7-4f-green4:   finished name=7-4f-green4 exit=0 seconds=10  ruff … All checks passed!
                 ruff format --check … 508 files already formatted
                 mypy --strict … Success: no issues found in 508 source files
                 3 passed in 0.83s
  7-4f-guards2:  finished name=7-4f-guards2 exit=0 seconds=20  the insights unit and
                 integration suites and the layering guard — 167 passed in 8.94s
  ```

  **The two runs before those failed, and both were mine.** `7-4f-green` and `7-4f-green2` were E501 —
  fourteen lines of my prose at 101 characters, the friction this whole phase keeps recording — which
  the rewrap helper at `/tmp/rewrap_docstrings.py` filled again, with one code line and one summary
  line split by hand. `7-4f-green3` was green, and the fourth run followed a strengthened assertion:
  the one-finding reads of `INS-S34` now name the words themselves rather than re-reading them off the
  property they came from, and the guards were run again so the result quoted above is the final
  code's.

  **`INS-S28`'s second half added no product code, and that is a finding rather than an omission.**
  The change the scenario names is refused because this area owns no write of money at all: its two
  acts are the role-free ones, and the money is behind the accounts and bills areas' own guards
  (`ACC-R13`, `BIL-R13`, `IDN-R50`). So its test is green before this slice's own code is written —
  said here rather than discovered later — and what it adds is the proof that the rows a finding names
  are the rows behind those guards, so the insights screen is no way around either. `FCT-S24` has the
  same shape.

  **Still owed before phase 7's last slice is called done.** `scripts/check-scenarios.sh INS` ran after
  this slice and named two scenarios with no test: `INS-S09` and `INS-S24`, both recorded above as
  7.4's own shopping list rather than this slice's. `INS-S10`'s gap (17b) and the full gate,
  `scripts/check.sh`, are owed as well.

  **The design of 7.4g, pinned before its test.** Seven sub-slices have built a domain, two adapters,
  three use cases and twenty tests, and none of it is reachable: `entrypoints/api.py` builds five
  areas' databases and not this one's, so `spendle.insights.api` does not exist at all, and
  `RunTheInsights` is named by no module under `src/` — the engine has never run in the application.
  Serving a screen is therefore two subjects, split because a route cannot be tested without the root
  that builds it while the moments `INS-R09` names are a second rule from the reads they follow.

  - **7.4g1 — the area in the root, and its four routes.** The read of 7.4c to 7.4f and the two acts
    of 7.4a and 7.4b behind `GET /api/insights`, `GET /api/insights/{insight_id}`,
    `POST /api/insights/{insight_id}/dismiss` and `POST /api/insights/{insight_id}/snooze`.
  - **7.4g2 — `INS-S09`'s sync, import and on-demand moments.** The engine run after a successful
    sync and after an import, and the recomputation `INS-R09`'s "on demand" asks for. This is where
    `INS-S09` is named by a test, and its design is pinned then, because the trigger is a wiring
    question with three candidate shapes and the answer belongs beside the code that takes it.
  - **7.4g3 — `INS-S09`'s once-a-day moment.** The worker's second job (`OPS-R12`), which
    `entrypoints/worker.py` says in as many words is 9.3's — except for this one, whose requirement
    is 7's, so the daily run of the engine arrives here and the lock, the catch-up and the failure
    record stay 9.3's.
  - **7.4h — `INS-S24`,** the read's exclusions across the bills crossing: the last scenario of this
    phase with no test named after it, and the one 7.3's last slice said would land there. It is a
    sibling rather than a part of 7.4g because it is about the read and not about the routes.

  **7.4g1's design, pinned here.** Four routes over three use cases that already exist, and the root
  that builds the area they run on.

  - **`spendle/insights/api/` is a new package of three modules**, in the shape `spendle.bills.api`
    and `spendle.forecast.api` have: `viewer.py` declares this area's `RequestViewer` protocol (the
    same four lines the bills, accounts, categories, sync and forecast areas each declare, because an
    area does not import another's api layer), `facts.py` holds the pydantic shapes a response is made
    of, and `insights.py` holds `insights_router`.
  - **The addresses.** `/api/insights` is the list, and it is read through `ReadTheList` with the
    window and the two filters as query parameters; `/api/insights/{insight_id}` is one finding as
    this member sees it (`ReadOneInsight`); and the two acts are `POST`s under it, which is the shape
    the bills area gives a state move (`/api/bills/{bill_id}/pause`). A read passes
    `viewer_for(request)` and an act passes `viewer_for(request, writes=True)`, because a dismiss and
    a snooze write a row and a trail record and `IDN-R41` wants the session's own token for a write —
    and **no route passes a role**, because `INS-R25` makes both acts open to a `VIEWER`:
    `require_can_write` is not called by either use case and the route must not call it either.
    `writes=True` is about the token and not about the role
    (`spendle.identity.application.who_is_asking`), which is exactly the distinction `INS-S28` rests
    on.
  - **`limit` and `offset` are query parameters with no default.** `INS-R27` makes the list pageable
    and `spendle.shared.domain.pagination` says in as many words that no requirement sets a page size,
    so the route does not invent one: the caller names its window, and a window that cannot mean
    anything (`limit` below one, a negative `offset`) is refused by `paginate` in the application's own
    words — a `ValidationFailed` the error translator answers as a 422 with a code and a message,
    rather than the framework's own body for a missing parameter. Which page size the approved sheet's
    screen asks for is 7.5's, not this route's.
  - **`state` and `rule` are optional, and an unknown word is refused where the vocabulary is.**
    `INS-R28`'s two filters cross as the words `State` and `RuleName` already carry, parsed by the
    domain's own vocabulary and no other: a word outside the three states or the six rules is a new
    refusal of this area's (`spendle.insights.domain.errors.UnknownInsightFilter`, a
    `ValidationFailed` naming the field) rather than a filter silently ignored — a client that asked to
    narrow the list and was handed the whole of it would have no way to tell.

  - **The facts carry what the cards draw, and the money in minor units.** `INS-R31`'s words travel on
    every row (`Severity.in_words` and `SeenInsight.severity_text`), the state and the reason and the
    window travel with them (`INS-R22` to `INS-R24`), the totals carry every reason a finding is hidden
    (`INS-R26`, a count of nought included), the savings carry their period and the word "estimate"
    (`INS-R29`, `SPD-R23`), each rule's own line travels beside them (`INS-R28`), and every row names
    the data behind it (`INS-R30`). Nothing is formatted for a screen (`SPD-R08`) and no instant is
    rendered without its zone (`SPD-R05`): the one sentence that crosses is the finding's own
    explanation, because the engine made it from the finding's own figures (`INS-R03`).
  - **The root joins two areas, and it is the only layer that may.** This area's database takes the
    five crossings `create_database` already declares: the categories area's reader of `CAT-R37`'s
    record (`SqlSetupCategories`), the accounts area's answer about which transactions a member may
    read (`ReadableTransactionsForTheInsights`, built from a connection), the bills area's answer about
    its own rows — **which needs the accounts area's reader of who may read an account handed to it**,
    the one join here, and therefore a three-line function in `entrypoints/api.py` beside `viewer_for`,
    exactly as the tests' own harness stands in for today — the sync area's read of the last successful
    sync (`LastSyncForTheInsights` over the sync database the root already builds), and the identity
    area's trail. The area's engine is added to `_dispose_when_stopped` with the five that are there,
    or a stopped server would leave an engine behind.
  - **What this slice does *not* claim.** No trigger runs the engine, so the finding a route serves is
    one a run has written — the tests arrange findings through the real store (`store_findings`) or run
    the engine themselves with the harness's own `the_run`, which is the arrangement 7.4c to 7.4f
    already use. `INS-S09` is 7.4g2's, and `INS-S24` is 7.4h's; the coverage run after this slice will
    still name both.

  **7.4g1, built and verified.** `spendle/insights/api/` is new — `__init__.py`, `viewer.py`,
  `facts.py` and `insights.py` with `insights_router` and the four routes — `domain/errors.py` gains
  `UnknownInsightFilter`, and `entrypoints/api.py` gains the insights database (its five crossings,
  the join between the bills and accounts areas written as `_readable_bills_for_the_insights` beside
  `viewer_for`), the router, and the area's engine in `_dispose_when_stopped` with the five that
  were there. `tests/support/insights.py` gains the four route helpers (`INSIGHTS_PATH`,
  `the_path_of`, `read_the_list`, `read_the_finding`, `dismiss_the_finding`, `snooze_the_finding`),
  and `tests/integration/insights/test_the_api.py` is new, five tests over the real application.

  **What each test holds.** `INS-S29` to `S34` read one household twice — through the route and
  through `ReadTheList` — and assert the page, its window, the open total, every reason a finding is
  hidden, the savings figure with its period, all six rules' lines, and every row's state and
  severity *in words* are one answer, with the figures themselves named beside the comparison
  (`SPD-R36`). `INS-S28` and `S25` and `S27` have a `VIEWER` dismiss one finding and snooze another
  over HTTP, both granted, with the trail naming them and the Owner's own view untouched; a window of
  nought days is refused in the rule's words with `field: days`. `INS-R28`'s test has the two filters
  narrow the page while the open total and the rule lines stay over the whole list — and it is the
  one that shows a *hidden* row still inside a filtered page, because the filter is over the rows the
  list holds and `INS-R26` is about the totals — plus a word outside either vocabulary refused with
  `unknown_insight_filter` and the field. `INS-R27`'s test pages three findings as three pages of
  one and refuses `limit=0` and `offset=-1` in `pagination`'s own words. The last test reads all
  three routes with no identity behind them and gets the identity area's own 401.

  ```
  7-4g1-red7:    finished name=7-4g1-red7 exit=1  the right reason: ruff … All checks passed!
                 format … 509 files already formatted   mypy … Success: no issues found
                 5 failed in 1.77s — every one `404 Not Found` for a route that does not exist
  7-4g1-green5:  finished name=7-4g1-green5 exit=0 seconds=10  ruff … All checks passed!
                 format … 513 files already formatted
                 mypy --strict … Success: no issues found in 513 source files
                 5 passed in 2.14s
  7-4g1-pytest:  finished name=7-4g1-pytest exit=0 seconds=60  the whole backend suite, because the
                 composition root is what every area's integration tests build — 1398 passed in 56.30s
  7-4g1-ops:     finished name=7-4g1-ops exit=0  the entrypoints' own tests, which is where a root
                 change would show — "no docker_stack tests yet: backend/tests/docker_stack arrives
                 with slice 9.5"
  7-4g1-scenarios: finished exit=1  as the design note said it would:
                 `INS-S09` and `INS-S24` have no test named after them
  ```

  **The runs before those were mine rather than the code's, and all of them are told here.**
  `7-4g1-red` and `7-4g1-red2` were E501 — prose of mine at 101 characters, four lines of it — and
  `7-4g1-red3`/`red4` were the same after two hand-made rewraps made other lines longer, which is
  what `/tmp/rewrap_docstrings.py` then fixed; `7-4g1-red5` and `red6` were the rewrap's own trailing
  blank lines and one `Response` used where a `.json()` was meant, both caught by `ruff format
  --check` and `mypy`. Then `7-4g1-green` and `green2` were the same trailing blank lines in the new
  source files, and `green3` and `green4` were *wrong expectations in my tests*, not faults in the
  code: the list's ties are settled by id (`the_order_of` sorts by id before the instant), so two
  findings of one severity raised at one instant do not come back in the order they were arranged;
  `open_total` is over the whole list, so a filtered page does not move it; and the last read of one
  finding was made *after* the browser's `with` had closed, which the fixture answered with
  `RuntimeError: Cannot send a request, as the client has been closed`. Each was corrected in the
  test, with nothing weakened: the assertions that replaced them are stricter (a set comparison
  where an order was never promised, a hidden row inside a filtered page, the read moved inside the
  client it uses).

  **The one decision this slice makes that the design note did not settle, for review.** The two
  filter words are refused by this area's own `UnknownInsightFilter` rather than by the framework's
  body for a bad enum, and `limit` and `offset` are required with no upper bound. So an unknown
  filter is `422` with `code`, `message` and `field`, while a missing `limit` is the framework's own
  `422` — one shape for the refusals this application makes and one for the request that never
  reached it, which is the split `SPD-R27` already draws elsewhere.

  **7.4g2's design, pinned here, before its test.** `INS-R09` names four moments. Three are events
  and one is an ask, and the three events take the same shape.

  *Who knows each moment.* A successful sync is known by `SynchroniseConnection.synchronise`, which
  both callers reach — the Owner's manual sync (`__call__`, the route of `SYN-R22`) and the day's job
  (`RunDailySyncs`, the worker's) — and a success is `SyncRun.outcome is RunOutcome.SUCCEEDED` and
  nothing else: a run that failed, a connection refused and a pass passed over never reach a trigger.
  An import is known by the two use cases `ImportCsvTransactions` and `ImportOfxTransactions`, which
  the two archive routes call; an import that returned has stored its file (`ACC-R45`), so the call
  after it is the moment.

  *The shape: a port in each acting area, satisfied by this area's run.* Sync and accounts each
  declare the same one-method protocol, `TheInsightsRun`, in their own `application/ports.py` — the
  convention this codebase already has, where the area that demands a fact declares the port and the
  area that owns what answers it satisfies it (`RuleCategories` and `BillMatching` in the sync area's
  ports, both satisfied by the area that owns those rows; `SyncedDataReader` declared twice over).
  Two candidates were rejected. The acts importing `spendle.insights.application.run` would be one
  area reaching into another's layers, which `PLAN.md` section 3 forbids and
  `tests/unit/test_layering.py` fails the build over. A "synchronise, then run" wrapper composed in
  the root would have to be handed to the sync router, to the day's job and to both archive routes —
  and built twice, once per root — while hiding the moment from the three acts that own it.

  *The port answers nothing, and the run cannot satisfy it directly.* `RunTheInsights` answers its own
  area's `RunOutcome | None`, and neither sync nor accounts may name
  `spendle.insights.domain.engine.RunOutcome`, so the insights area stands an adapter in front of its
  own use case — the arrangement `spendle/sync/adapters/insights.py` already has for a crossing that
  is another area's *use case* — one per asking area, because each has its own reason:
  `spendle/insights/adapters/after_a_sync.py` and `.../after_an_import.py`. Nothing is passed in: a run
  resolves the household itself (`TheHouseholdOfTheRun`, one household per instance, `IDN-R04`), and
  the caller's answer stays about its own act.

  *The call comes after the acting transaction has committed, and that is the load-bearing part.* The
  run opens its own transaction over its own database, and a second transaction cannot see rows the
  first has not committed: a run called inside the sync's or the import's block would read the
  household's *old* rows, and `INS-S09`'s "any new finding is present" would be false. So the trigger
  is awaited after the block whose end is the commit (`SPD-R26`), and the test's own arrangement is
  what proves it — the row the sync stores is the row the finding is made of.

  *On demand is a writer's act, and it answers nothing.* `INS-R09`'s "recomputable on demand" has no
  scenario, no role and no control on the approved folder's screens, so this was put to the user, who
  chose the codebase's default for a write no requirement opens: `POST /api/insights/run`,
  `writes=True` for the session's own token (`IDN-R41`), and a use case
  (`spendle/insights/application/on_demand.py`) that calls `viewer.require_can_write()` — the role
  check lives in the application layer, as it does in every other area (`IDN-R50`) — and answers `204`,
  which is what this application answers with when an act has nothing to hand back
  (`POST /api/me/password`). No response shape is invented: no screen of the folder draws one, and a
  run's reports and failures are served nowhere yet — the per-rule numbers `rules.html` and the counts
  line of `insights.html` draw are still out of reach, as 7.4d already recorded.

  *A failure of the run is not swallowed.* A rule's own failure is contained by the engine (`INS-R10`)
  and answered in `RunOutcome.failures`; anything that escapes the run is a database or a crossing
  rather than a rule, and this codebase's stance is to raise that rather than describe the household
  as healthy (`spendle/sync/application/scheduling.py`'s `_reason_for`, in as many words). The raise
  cannot undo anything: the sync's run row and its rows, and the import's file and its rows, are
  committed before the trigger is reached, so a failure says only that the recomputation did not
  happen, and the next sync, the next import or the day's job runs it again. **For review**: the
  consequence is that a sync whose data is stored answers `500` when the recomputation behind it
  fails. Catching it was rejected because a swallowed failure needs a channel no requirement names to
  be recorded in.

  *The worker's engine arrives here, because a scheduled sync is a sync.* `build_daily_syncs` builds
  the whole engine and hands the sync act its trigger, or the day's sync would store rows nobody made
  findings from. Both roots therefore assemble the same thing, so that composition is written once,
  in `spendle/entrypoints/the_insights_engine.py`: the run, its survey with its five crossings, and
  the bills-and-accounts join that was `api.py`'s `_readable_bills_for_the_insights`. `entrypoints/`
  is the one layer allowed to assemble every area (`tests/support/layering.py`), and 7.4g3 is then
  only the day's own job of `OPS-R12`; the lock, the catch-up and the failure record stay 9.3's.

  *What this slice does not claim.* `INS-S09`'s third moment, "a new day", is 7.4g3's: 7.4g2's tests
  prove a sync, an import and an ask, and the test module says so in as many words. `INS-S24` is
  7.4h's. Nothing new is served about a run's own outcome.

  **7.4g2, built and verified.** The trigger is the shape the note above pinned: `TheInsightsRun` is
  declared in `spendle/sync/application/ports.py` and `spendle/accounts/application/ports.py`,
  satisfied by `spendle/insights/adapters/after_a_sync.py` and `.../after_an_import.py` over this
  area's run, and asked by `SynchroniseConnection.synchronise` (for a run whose outcome is
  `SUCCEEDED`) and by both archive use cases (`ImportCsvTransactions`, `ImportOfxTransactions`) —
  each of them after its own transaction has committed. On demand is the writer's act the user chose:
  `spendle/insights/application/on_demand.py`, behind `POST /api/insights/run`, answering `204`. The
  engine is composed once for both roots in `spendle/entrypoints/the_insights_engine.py` (the run,
  its survey and its five crossings, and the bills-and-accounts join that was `api.py`'s), so
  `worker.py` now builds the five databases the day's sync needs to run it; `api.py` wires the three
  triggers and the route. `tests/support/insights.py` gains `THE_RUN_PATH` and `run_the_insights`, and
  `tests/integration/insights/test_the_triggers.py` is new — three tests over the real application,
  the fake bank of `003` section 4 and the real import.

  **What each test holds.** `INS-S09`'s two events: a claimed and mapped connection whose bank
  reports one fee, a sync through the real route, and the finding that only that run could have made;
  then a CSV stored through `POST /api/imports`, and the same finding a month bigger. `INS-S09`'s
  fourth moment: a fee arranged where a row is, the list empty, `POST /api/insights/run` answering
  `204`, and the finding there afterwards — asked twice, and still one finding, which is `INS-R07`'s
  deduplication key. `INS-R09` with `IDN-R50`: a `VIEWER`'s ask is refused `403 "forbidden"` naming
  the role, and the viewer's list is empty afterwards, because a refusal that ran the engine would
  not be a refusal. Every value asserted is the rule's own arithmetic: a row of `$12.00` in the fees
  category is `400` minor units a month (`INS-R20`'s twelfth of four quarters), so one row is `400`
  and two are `800`.

  ```
  7-4g2-red6:      finished name=7-4g2-red6 exit=1  the right reasons  ruff … All checks passed!
                   format … clean   the failures: `assert [] == ['BANK_FEES']` after a successful
                   sync, and `405 Method Not Allowed` for POST /api/insights/run
  7-4g2-green4:    finished name=7-4g2-green4 exit=0 seconds=10  ruff … All checks passed!
                   format … 518 files already formatted
                   mypy --strict … Success: no issues found in 518 source files   3 passed in 2.09s
  7-4g2-pytest:    finished name=7-4g2-pytest exit=0 seconds=56  the whole backend suite, which is
                   where the two roots and the two other areas' application layers show —
                   1401 passed in 55.82s (the 1398 of 7.4g1 plus this slice's three)
  7-4g2-ops:       finished name=7-4g2-ops exit=0  "no docker_stack tests yet: backend/tests/
                   docker_stack arrives with slice 9.5"
  7-4g2-scenarios: finished exit=1  `INS-S09` is gone from the list, so `007` owes only `INS-S24`
                   now: "007-insights.md: INS-S24 has no test named after it"
  ```

  **The fault the RED-to-GREEN found was the application's own behaviour, and it was mine in the
  arrangement.** The first green run failed with two findings where the test expected one:
  `CATEGORY_ABOVE_USUAL` fired beside the fees, and the probe run (`7-4g2-probe2`) printed why —
  "Fees is $60.00 so far this month, $60.00 above its usual $0.00 a month". The rule is right and the
  test was wrong: a household that has just been set up has no three-month average, so *any* first
  month over `INS-R17`'s 5000-minor bar is above it, and two synced rows of `-30.00` had cleared it.
  The arrangement now stores `-12.00` a row, under the bar however many rows three moments store, so
  `BANK_FEES` is the one finding a run makes over this household. The other corrected expectation was
  arithmetic of mine: the ask's test arranges one row, not three, so its finding is `400` a month and
  not `3000`. Nothing was weakened — the fee is smaller, and the assertions are the same assertions.

  **The runs before those were mine, and all of them are told here.** `7-4g2-red` and `red2` were E501
  — prose of mine at 101 characters — `red3` was the formatter joining a line I had wrapped,
  `red4`/`red5` were the two harness faults of my own test file (three blank lines where two belong;
  no `empty_tables` fixture, so the second test's `setup` met an instance already set up and its
  `KeyError: 'csrf_token'` was a house rule the sibling test files all follow). `green` and `green2`
  were E501 again, from the same prose, and `7-4g2-probe` was a path I gave the container wrongly
  (`backend/tests/...` where the root is `backend/`) — my invocation, not a failed test.

  **One thing this slice does not claim.** `INS-S09`'s third moment, "a new day", is 7.4g3's, and the
  test module says so in as many words; the worker's engine is here, so 7.4g3's job is the day's
  pass of `OPS-R12` alone. `INS-S24` is 7.4h's, and `INS-S10`'s deliberate gap stands.

  **The design of 7.4g3, pinned here, before its test.** `INS-R09`'s fourth moment is the one that is
  not an event: "once a day". The other three are built — a successful sync, an import and an ask all
  run the engine (7.4g2) — and what is left is the worker's own job, the second of the four `OPS-R12`
  names. Two questions had to be settled first, and both were put to the user.

  - **What tells the day's job that today's run has happened.** Nothing recorded it: this area owns
    three tables, and a run that finds nothing writes nothing, so "the engine ran today" was a fact no
    row held. Three shapes were put to the user — a record of the run's own passing; the household's
    hour as the only gate, with every later pass repeating a computation that writes nothing; and the
    day's successful sync standing in for the day's run. The user chose the first, which is this
    codebase's own shape for this question: `SYN-R21`'s "once a day" is read from the connection's own
    last run (`SYN-R47`) rather than from a scheduler's note, and only this shape is exact — it is
    restart-safe, it cannot count a day twice, and it cannot lose a day to a sync that failed.
  - **Which hour the day turns at.** `OPS-R16` has every job time computed in the household's zone and
    `OPS-R32` holds exactly two hours — the sync's and the backup's — so the insights run has none of
    its own and must keep one of them. It keeps the household's **sync hour**: the engine is about the
    data a sync stores, and a run at the hour the data arrives is a run over the day it belongs to. The
    backup's hour is the backup's.

  **The shape, then.** A fourth insights table, `insight_runs` (`0017_insight_runs`), one row per rule
  per run: the rule, the instant the run happened, and the reason where that rule failed — which is
  `INS-R10`'s record, the one rule of `007` that had nowhere to be written. A run writes its rows in
  the transaction it already had (`SPD-R26`), so the record of a run and what it found commit together
  or not at all, and a run that failed leaves neither — which is what lets the day's job try again.
  Every run writes it, whichever of the four moments asked for it, and that is the point: a day whose
  sync ran the engine is a day whose run has happened, and the day's job can see it.

  "Once a day" is then one read of that table and `SYN-R21`'s own arithmetic, in this area's domain
  (`spendle/insights/domain/the_day.py`): `why_not_owed(now, zone, hour, last_run_at)` answers
  `BEFORE_THE_HOUR` or `ALREADY_RUN_TODAY`, or nothing at all when today's run is owed. The hour is
  resolved the way the sync's is, so the shared arithmetic moves to
  `spendle.shared.domain.timezone.today_at` and `sync.domain.schedule.todays_sync_hour` delegates to
  it — one statement of one boundary, for the reason `start_of_day` has one home already.

  **The job is `spendle/insights/application/the_day.py`**, `RunTheDaysInsights`, and it answers a
  `DayRun`: the run's own outcome, or the reason the day's run was not owed, or neither where there is
  no household to run for (`IDN-R10`). It reads two things through ports: this area's own runs
  (`InsightRuns`, in `Repositories`, written by the run and read by the job — the shape `SyncRuns` has)
  and the household with its zone and its hour, which is a new crossing in the identity area's
  `adapters/insights.py` answering `TheHouseholdOfTheDay`. It asks `RunTheInsights` when it is owed,
  and nothing at all when it is not.

  **The worker composes once.** `build_daily_syncs` becomes `build_the_days_work`, answering a
  `TheDaysWork` of the two jobs — the day's syncs (`SYN-R21`) and the day's insights (`INS-R09`) — so
  the six databases are built once for the process and the engine is one instance handed to both the
  sync's trigger and the day's job. `_pass_after_pass` runs both, in that order: the data first, the
  findings made from it second. `tests/support/sync.py`'s `run_the_days_syncs` builds the same work and
  runs its syncs, which is what it did before.

  **What the tests hold.** `tests/unit/insights/test_the_day.py` walks the rule's own boundaries —
  before the hour, the hour exactly, a run already made today, a run made yesterday, and a zone whose
  hour is not UTC's. `tests/integration/insights/test_the_days_run.py` drives the job the worker builds,
  over the real databases: `INS-S09`'s third moment (a household with rows and no run yet — before its
  hour the day's run is not owed and the list is empty, and at the hour the run happens and the finding
  is there), `INS-R09`'s "once" (asked again at the same instant the job passes over, and the record is
  the six rows one run wrote rather than twelve), and `IDN-R10` (an instance that is not set up has no
  day to run, and nothing is written). `tests/integration/insights/test_schema.py` gains the table's own
  checks: one of the six rules, a failure that is not blank, and a household that is not there.

  *What this slice does not claim.* `INS-S24` is 7.4h's, and `INS-S10`'s scenario stays the engine's
  unit test as 17b recorded — what is new is that a failure's words now have a row. The job lock, the
  missed-run catch-up and the failure record (`OPS-R13` to `OPS-R15`) stay 9.3's, and a run that raises
  still raises out of the pass rather than being swallowed.

  **7.4g3, built and verified.** The table is `insight_runs` (`0017_insight_runs`): one row per rule
  per run, carrying the rule, the instant the run happened and the reason where that rule failed. The
  run writes it in the transaction it already had (`spendle.insights.application.run`), through a new
  port of this area's own — `InsightRuns`, beside the store in the database's repositories, whose two
  halves are `record` and `the_last_run_at`, the shape `SyncRuns` has. "Once a day" is
  `spendle.insights.domain.the_day`'s rule: `why_not_owed(now, zone, hour, last_run_at)` answers
  `BEFORE_THE_HOUR` or `ALREADY_RUN_TODAY`, and the run that settles a day is one today's hour has
  reached, whichever of the other three moments made it. The job is
  `spendle.insights.application.the_day.RunTheDaysInsights`, answering a `DayRun` — the run's outcome,
  or the reason it was not owed, or neither where there is no household to run for. Its household
  crossing is new in the identity area (`TheHouseholdOfTheDayForTheInsights`: the id, the zone and the
  row's `sync_hour`), and the worker composes both jobs once in `build_the_days_work` → `TheDaysWork`,
  so the six databases are built once and one engine serves the sync's trigger and the day's job. The
  hour's arithmetic moved to `spendle.shared.domain.timezone.today_at`, with the sync's
  `todays_sync_hour` delegating to it, and `tests/support/sync.py` builds the same work and runs its
  syncs, which is what it did before.

  **What each test holds.** `tests/unit/insights/test_the_day.py` walks the rule's own boundaries:
  before the hour, the hour itself, a run the hour has reached, yesterday's run, a run the hour beats,
  and a July day whose 06:00 is 10:00 UTC — so a fixed offset would be caught. `tests/integration/
  insights/test_the_days_run.py` drives the worker's own composition over the real databases:
  `INS-S09`'s third moment (before the hour the job passes over and the list is empty; at the hour the
  run happens and the finding is there), the record itself (`THE_SIX_RULES` rows for one run, unchanged
  by a pass later the same day, and twelve after the next day's hour), and `IDN-R01` (an instance
  nobody has set up has no day, no run and no record). `tests/integration/insights/test_schema.py`
  gains the table's columns, its key, and two tests: a seventh rule name and a blank failure are
  refused while a failure's words are written, and a run naming a household nobody made is refused.

  ```
  7-4g3-red3:      finished name=7-4g3-red3 exit=1  the right reasons — ruff `All checks passed!`,
                   `520 files already formatted`, and mypy naming exactly what was missing:
                   `spendle.insights.domain.the_day`, `spendle.insights.application.the_day`,
                   `tables.insight_runs` and `worker.build_the_days_work`
  7-4g3-green3:    finished name=7-4g3-green3 exit=0 seconds=20  ruff … All checks passed!
                   format … 523 files already formatted   mypy --strict … Success: no issues found
                   in 523 source files   34 passed in 8.38s — the three test files, and the sync
                   area's scheduling tests, which now compose the day's work
  7-4g3-pytest:    finished name=7-4g3-pytest exit=0 seconds=270  the whole backend suite:
                   1412 passed in 263.49s (7.4g2's 1401 plus this slice's eleven — six unit, three
                   integration and two schema tests)
  7-4g3-ops:       finished name=7-4g3-ops exit=0  "no docker_stack tests yet: backend/tests/
                   docker_stack arrives with slice 9.5"
  7-4g3-scenarios: finished exit=1  `INS-S09` is still named and `007` owes only `INS-S24`:
                   "007-insights.md: INS-S24 has no test named after it"
  ```

  **The runs before those failed on my own work, and one of them is worth writing down.** `7-4g3-red`
  and `red2` were prose of mine at 101 characters and a formatter re-flow, `green` and `green2` were
  that plus two import-order findings: the same drafting faults 7.4g2 recorded, and no test ever failed
  for a reason of the application's. What is worth writing down is a re-wrapping *script* I wrote for
  that prose. It was meant to re-flow the over-long lines and only those, and it got the docstring
  state wrong around one-line docstrings, so in `tables.py` it folded a comment's continuation lines
  and a table's declaration into paragraphs — a file that no longer parsed. It was caught by compiling
  every file the script had touched and comparing each file's definitions with `HEAD`'s, repaired by
  hand from the diff, and the two folds it left (a marker mid-line, and code joined into a paragraph)
  are exactly what `ruff format` cannot see, because both are still valid Python. Nothing of it
  remains: ruff, `ruff format --check` and `mypy --strict` pass over the tree. The lesson is the one
  5.7 already recorded and which I did not follow — `ruff format` is the only thing that formats
  anything here, and prose is wrapped by hand.

  *What it does not claim.* The backup and the retention pass (`OPS-R12`'s other two jobs), the lock,
  the catch-up and the failure record stay 9.3's; `INS-S24` is 7.4h's; `INS-S10`'s scenario is still
  the engine's unit test, with the words a failure failed with now having a row of their own.

  **7.4h, built and verified, and no production code needed.** `INS-R21`'s exclusions were built where
  they live — `spendle.bills.application.insights`'s `_the_group_of` (through `takes_part_in_detection`
  of `BIL-R08`) for a proposal's rows and `_the_due_dates_of`'s `is_skipped` filter for a bill's dates,
  both 7.3's — so what this slice owes is the test the scenario asks for, and the file is
  `backend/tests/integration/insights/test_the_exclusions.py`, whose one test names `INS-S24`. It
  arranges the scenario's two things over the real application — the household through setup, the
  account and its rows through the accounts routes, the two proposals through the bills area's own
  detection, the two bills, the two hand ties and the skip through the bills routes — and runs the
  engine through `POST /api/insights/run`, reading back the list a member reads. The group's rows are
  marked *after* detection found the proposal, because `BIL-R08` refuses a marked row: the proposal is
  the application's, the mark is a member's later act, and the run is what says neither produced an
  insight.

  **Each excluded thing stands beside a sibling, and that is where the file's teeth are.** A run that
  finds nothing proves nothing about an exclusion unless the same shape beside it finds something, so
  the arrangement holds four things: a flagged group and an unflagged one, a bill whose
  finding-bearing date is skipped and one whose date is not. The answer must hold exactly two findings
  — `BILL_EARLIER_OR_EXTRA` for the bill and `NEW_REPEATING_CHARGE` for the group — every row they
  name must be a sibling's, and no row of either excluded thing may be named at all.

  **The bill half's shape is a reading, and it is written down because the scenario's own words cannot
  be arranged.** `INS-S24` says "a bill whose only occurrence is skipped", and a bill with one date
  cannot raise `INS-R18`'s finding in any case: the payments a window holds are the ones the bill's
  *dates* name (`BIL-R22`), one to a date, so two payments in one window need two dates — and the date
  a finding rests on has to be unpaid to be skippable at all, because `BIL-R30` refuses to skip a date
  a transaction has paid. The file therefore arranges the reachable shape: a weekly bill with three
  dates, its two payments posted inside the *first* date's window and tied by hand to the two later
  ones (`BIL-R26`; a row outside `BIL-R23`'s room is one no rule could have tied), and that first date
  skipped. The two bills differ in that skip and in nothing else, and the window the finding rests on
  is the skipped date's — so the skip is load-bearing rather than beside the point.

  ```
  7-4h-slice1:      finished name=7-4h-slice1 exit=1  my own drafting, twice: ruff's import order
                    (`bills as bills_api` belongs on its own line) and one 101-character line
  7-4h-slice2:      finished name=7-4h-slice2 exit=1  ruff check clean; `ruff format --check`
                    named one line — the blank line the file ended with
  7-4h-slice3:      finished name=7-4h-slice3 exit=0 seconds=10  ruff … All checks passed!
                    format … 524 files already formatted   mypy --strict … Success: no issues found
                    in 524 source files   pytest … 1 passed in 1.25s
  7-4h-mutate-a:    finished exit=1  `takes_part_in_detection`'s "leave out of reports" refusal
                    removed: the marked group's finding appeared — "Left contains one more item:
                    'NEW_REPEATING_CHARGE'" — with ruff, format and mypy still clean
  7-4h-mutate-b:    finished exit=1  `_the_due_dates_of`'s `is_skipped` filter removed: a second
                    `BILL_EARLIER_OR_EXTRA` appeared — "At index 1 diff: 'BILL_EARLIER_OR_EXTRA'
                    != 'NEW_REPEATING_CHARGE'"
  7-4h-gate:        finished name=7-4h-gate exit=0 seconds=80  `scripts/check.sh --only INS`: ruff,
                    format (542 files) and mypy --strict (542) clean; pytest 1413 passed in 59.71s;
                    the ops tests "no docker_stack tests yet"; tsc --noEmit clean; vitest 40 files
                    / 234 tests passed; compose config quiet; "scenario coverage: 277 scenario
                    tests, every spec covered"; GATE PASSED
  ```

  Both mutations were reverted, and the green slice run above is the state that stands: `git diff` of
  the two files they touched is empty. `scripts/check-scenarios.sh INS` answers "277 scenario tests,
  every spec covered", so `007`'s coverage is closed and no scenario of this phase is owed a test any
  more. `INS-S10`'s gap (17b) is the engine's *unit* test rather than a missing name, and it stands as
  the record below says.

  **This slice does not close the phase, and the gate above is not that claim.** `scripts/check.sh
  --only INS` is the phase's gate and it passes over this tree, but the phase's last slice is **7.5,
  the Insights UI** — the screens over the routes 7.4g built — whose own line carries "the full gate, a
  handoff and a stop". So `### Phase 7 — Insights` and `7.5` both stay unticked, the gate is owed again
  over the tree 7.5 leaves, and the three umbrellas whose every sub-slice was already ticked (`7.3`,
  `7.4`, `7.4g`) are ticked beside this note rather than left as stale boxes. An earlier handoff of
  this turn read the green gate as the phase's end; it was the phase gate *command* mid-phase, not the
  phase's own last gate, and this paragraph is the correction.

  *What it does not claim.* No production file changed: the exclusions were 7.3's, and this slice only
  names them at the level the scenario speaks of. The bill half's shape is this reading of the
  scenario and not a rewrite of it — "a bill whose only occurrence is skipped" does not describe an
  arrangement this application can reach, and the paragraph above says so rather than arranging
  quietly around it.

  **The design of 7.4a, pinned before its test.** The tables are already there (`0015`): an act is a row
  in `insight_states` carrying the member, the word, the reason, the instant, the snooze's window and
  the evidence fingerprint it was set against. What is missing is the domain that reads a row back as
  what *a member* sees, and the two acts.

  - `spendle/insights/domain/states.py` is the domain: `State`, the three words `INS-R22` names, and
    `the_state_a_member_sees(insight, state, now)`, which is `INS-R23` and `INS-R24` in one place — a row
    whose `evidence_fingerprint` differs from the insight's is a finding that is `OPEN` again, and a
    snooze whose window has passed is `OPEN` for that member even though nothing about the finding
    moved. Following the bills area, the two words the table stores are taken from `State` rather than
    written again in `adapters/tables.py`; the check keeps the same string it has today.
  - `spendle/insights/application/states.py` is the order and the read: `DismissTheInsight` and the
    snooze (`7.4b`) take a `Viewer`, and **neither calls `require_can_write`**, because `INS-R25` has a
    `VIEWER` able to act: this is a preference about their own view, not a change to money data. The
    scope for 7.4a is the viewer's own household, and `INS-R13`'s account scope arrives with the list in
    `7.4c` — said here so it is not read as done.
  - One crossing is added: the act is appended to the trail (`INS-R22` names `IDN-R51`), so this area's
    `Repositories` gains an `audit` and its database takes the writer as a constructor argument, exactly
    as the bills area's does — `spendle.identity.adapters.audit.SqlAuditTrail`, handed in by the
    composition root. This area's own `insight_states` store is built on the transaction like
    `SqlInsights` is. The routes come with the area's own composition root rather than with the list:
    **7.4g**'s design note records why they are not in `7.4c` after all.

  **7.4a, built and verified.** `spendle/insights/domain/states.py` (`State`, `STORED_STATES`, `Act`,
  `SeenInsight`, `dismissing`, `the_state_a_member_sees`, `the_reason_they_gave`),
  `spendle/insights/domain/errors.py` (`InsightNotFound`), `spendle/insights/application/states.py`
  (`INSIGHT_DISMISSED_KIND`, `DismissTheInsight`, `ReadOneInsight`), `spendle/insights/adapters/states.py`
  (`SqlInsightStates`, an upsert over the unique member-and-finding pair), the three new ports
  (`InsightStates`, `AuditTrail`, and `Repositories`' `states` and `audit`), and the database now takes
  the trail writer as the composition root hands it. `adapters/tables.py` now takes the two stored words
  from `State` rather than writing them again, and this area's schema test confirms `0015`'s check is
  the same string it was. `tests/support/insights.py` is new — the arrangement lifted out of
  `test_the_finding.py`, which is now the subject and its assertions and nothing else.

  **There was a real RED this time.** `7-4a-red3` failed for the right reason — the three modules did
  not exist and `create_database` had no `trail` argument:

  ```
  7-4a-red3:      finished name=7-4a-red3 exit=1
    tests/integration/insights/test_the_states.py:36: error: Skipping analyzing
      "spendle.insights.application.states": module is installed, but missing library stubs
    …:41: error: Skipping analyzing "spendle.insights.domain.errors": …
    …:42: error: Skipping analyzing "spendle.insights.domain.states": …
    …:115: error: Unexpected keyword argument "trail" for "create_database"  [call-arg]
  7-4a-green8:    finished name=7-4a-green8 exit=0 seconds=20  ruff … All checks passed!
                  ruff format --check … 496 files already formatted
                  mypy --strict … clean   70 passed in 6.66s
  7-4a-guards:    finished name=7-4a-guards exit=0 seconds=20
                  this area's unit tests, test_layering and the insights suites: 150 passed in 6.75s
  ```

  **Two runs before that failed on my own test, and six after on my own lint.** `7-4a-red` and
  `7-4a-red2` were E501 and F401 in the new files, not defects in the subject. After the implementation:
  two E501, two import-order faults, two format faults — and, the one worth naming, a duplicated tail in
  `adapters/database.py`, because a `replace_in_file` whose `SEARCH` block was too narrow left the old
  `SqlRepositories`/`SqlDatabase`/`create_database` below the new ones. It was cut with
  `sed -i '105,149d'` after reading the boundary, and `ruff`'s `F811` is what found it. That is a
  sloppy edit rather than a discovered requirement, and it is recorded so the next slice's edits start
  from whole blocks.

  **The design of 7.4b, pinned before its test.** The row, the window and the expiry are all already
  there — `Act.snoozed_until`, the table's two checks, and `INS-R24`'s turn back to open inside
  `the_state_a_member_sees`. What 7.4b adds is the act and the limit, and the limit moves to where the
  rule is:

  - `spendle/insights/domain/states.py` gains `THE_MOST_DAYS_OF_A_SNOOZE = 90` and `snoozing(...)`,
    which is `dismissing`'s twin with a window: the instant plus the days, and the same reason and
    fingerprint. `adapters/tables.py`'s `MOST_SNOOZE_SECONDS` is then computed from it rather than
    written again, as the two stored words already are, so `0015`'s check and the rule cannot drift.
  - A window of nought days would be refused by the table's own `snoozed_until > set_at` check, so the
    domain refuses it first: `InvalidSnoozeWindow` in `spendle/insights/domain/errors.py`, the shape
    `InvalidBillAmount` has — a `ValidationFailed` with a `code` and a `field` — because a member who
    asks for no time or for more than ninety days has sent something that cannot mean anything.
  - `spendle/insights/application/states.py` gains `INSIGHT_SNOOZED_KIND` and `SnoozeTheInsight`, the
    same act over the same table, with the window and the rule in the trail's record. It does not call
    `require_can_write` either, for `INS-R25`'s own reason.
  - What "hidden" comes to here: the member who snoozed reads `SNOOZED` with the window, which is what
    the list of 7.4c will leave out. This sub-slice proves the state and its expiry; the list's
    leaving it out is 7.4c's, and is not claimed here.

  **7.4b, built and verified.** `domain/states.py` gains `THE_MOST_DAYS_OF_A_SNOOZE` and `snoozing`,
  `domain/errors.py` gains `InvalidSnoozeWindow`, `application/states.py` gains `INSIGHT_SNOOZED_KIND`
  and `SnoozeTheInsight`, and `adapters/tables.py`'s `MOST_SNOOZE_SECONDS` is now computed from the
  domain's limit. `tests/support/insights.py` gains `our_database`, which hands over this area's
  database and its clock, so a window can be read through an instant that has moved;
  `test_the_states.py`'s own arrangement now goes through it too. `test_the_snooze.py` is new, five
  tests: the act and its window, hidden for the snoozer and open for another member the next day, open
  again after thirty-one days with no run and no evidence changing, a window of ninety-one days refused,
  and ninety days allowed — the boundary, which is where the rule's number and the table's constraint
  are proven to be one number.

  **A circular import was designed out rather than fixed afterwards.** `InvalidSnoozeWindow`'s message
  names the limit, and naming it by importing `THE_MOST_DAYS_OF_A_SNOOZE` into `domain/errors.py` would
  have `errors` import `states` while `states` imports `errors`. The limit is therefore passed *in*,
  `raise InvalidSnoozeWindow(THE_MOST_DAYS_OF_A_SNOOZE)`, and the docstring says why. Worth recording
  because the obvious version would have been a genuine cycle rather than a lint nit.

  ```
  7-4b-red3:     finished name=7-4b-red3 exit=1  the right reason — four names missing:
                 "spendle.insights.application.states" has no attribute "INSIGHT_SNOOZED_KIND"
                 … has no attribute "SnoozeTheInsight"
                 "spendle.insights.domain.errors" has no attribute "InvalidSnoozeWindow"
                 "spendle.insights.domain.states" has no attribute "THE_MOST_DAYS_OF_A_SNOOZE"
  7-4b-green2:   finished name=7-4b-green2 exit=0 seconds=10  ruff … All checks passed!
                 mypy --strict … clean   10 passed in 1.68s
  7-4b-guards:   finished name=7-4b-guards exit=0 seconds=20  155 passed in 7.20s
  ```

  **Runs that were mine rather than the code's.** `7-4b-red` (an E501 in the new file's docstring),
  `7-4b-red2` and `7-4b-red3`'s first launch (format, and one launch that never started because a
  `&&` chain with a background `&` swallowed it — the log and status files were absent, so nothing ran
  and nothing was concluded), then `7-4b-green` (F821: `ValidationFailed` used and not imported in the
  new errors module). Four more of my own faults, none of them a finding about the subject.
- [x] **7.5 Insights UI.** **Then the full gate, a handoff and a stop.**

  **7.5's design, pinned here, before any test.** Four screens over the five routes 7.4g built, the one
  module that reads them, the fixtures the four test files share, and the two facts the approved pages
  draw that no route serves — said out loud here rather than discovered on a screen later.

  - **The pages that are screens, and the pages that are states.** This is phase 6's reading of a mock
    folder again (its 6.6 note: "nine mock pages became six screens"). `insights.html` is
    `InsightsScreen` at `/insights` — the list, the four-way state filter and the counts beside it;
    `insight.html` is `InsightScreen` at `/insights/:insight_id`, one finding taken apart with the two
    acts on it; `evidence.html` is `EvidenceScreen` at `/insights/:insight_id/evidence`, the rows the
    finding rests on and the arithmetic its estimate is; and `rules.html` is `RulesScreen` at
    `/insights/rules`, the page the list's counts line links to (`INS-R06`, `INS-R28`). The other three
    pages add no address, and for the reasons their own README gives: `dismissed.html` is the same list
    under its `Dismissed` and `Snoozed` chips — hidden findings drawn in full, with the act, the time
    and the reason on each (decision 9) — while its two-member table is a review aid, because a read is
    the reader's own and `INS-R22` makes one member's choice theirs alone; `states.html` is the list's
    loading and empty states (its two other panels are discussed below); and `viewer.html` is the same
    list read by a `Viewer`, which `INS-R25` and 7.4's own reads already answer, with the guarantees that
    page lists carried as the short notes under the screens' tables, which is how phases 2, 5 and 6 hold
    a review page's prose. There is **no sub-navigation**, because decision 1 makes the four states one
    list seen four ways rather than four destinations.

  - **The two facts the approved pages draw that no route serves, and the reading taken here.**
    **A rule's failed run is recorded and is not drawn.** `insight_runs` keeps `INS-R10`'s failures
    (7.4g3) and nothing reads them back: no route answers with a run, and `TheListFacts` carries
    `per_rule` counts of findings and nothing about a run. So `states.html`'s banner, and the "its last
    run failed and is recorded" clause on the approved list and on `rules.html`'s
    `BILL_EARLIER_OR_EXTRA` card, are not drawn. `INS-R10` is satisfied where it is a requirement — the
    failure is recorded, `INS-S10` names it, and a run that fails withdraws nothing — and a screen that
    inferred a failed run from a count of noughts would be exactly the confusion the requirement exists
    to prevent. **What a rule examined is not recorded either.** 7.4d settled that this application
    keeps no record of it, so `RuleCount`'s two numbers are counts of *findings*: the ones open for this
    member, and the ones hidden from them by their own acts. The list's counts line and `RulesScreen`
    therefore say "raised for you · hidden from you" and never what a rule looked at and withheld — the
    approved pages' "1 raised · 11 withheld" and "thirteen things were looked at and withheld" are the
    one part of those pages this build does not draw, because no number it is handed means that. Both
    gaps are put to the user in 7.5's handoff rather than papered over.

  - **And five smaller facts the approved pages draw that the rows do not carry**, each dropped for
    the same reason rather than invented: **an `updated_at`** — the approved card's "raised 5 Nov,
    updated 30 Nov" is drawn as *raised* only, because `InsightFacts` carries the instant it was raised
    and no second one; **whether an insight's evidence has changed since a dismissal** — the approved
    `dismissed.html`'s "its evidence is unchanged, so it stays dismissed for him" is a state the read
    infers rather than a fact it holds, so the screen draws the act, the time and the reason and says
    `INS-R23`'s rule as the note under the card instead; **another member's state of a hidden finding** —
    "Robin still sees it, open" is a fact about Robin, and a read is the reader's own (`INS-R22`), so the
    note says the rule rather than pretending to know Robin's answer; **the account beside a transaction
    row** — the approved `evidence.html` prints "Rewards Card · tx_8f21c9" and an evidence row carries a
    label, an id, an amount and a date and no account, so the row draws the label and the id; and **the
    empty state's last-run instant** (above). None of the five changes a figure, and each is a fact about
    a different read rather than a gap in this one.

  - **What one card carries, word by word.** The severity pill is `severity_text` with the approved
    glyph and edge, the rule name is `rule` in monospace (decision 10), the sentence is `explanation`
    drawn as text exactly as the engine wrote it — the mock's inline emphasis of the figures inside it is
    not reproduced, which is phase 6's reading of the same choice and for the same reason — and the facts
    line is **the count of evidence rows by kind** ("3 transactions · 3 months", said by the rows rather
    than by an adjective), **confidence with the measure it came from** (`confidence` and
    `confidence_measure`, which is what turns the mock's "11 occurrences at the old amount" into a fact
    the answer holds), and **raised** and **synced** through `moment`. The estimate is drawn **as the
    answer's own label** (`EstimateFacts.in_words`: "$100.00 a month, an estimate") rather than as a
    figure with the screen's own caption, because `spendle.insights.api.facts` makes `in_words` the whole
    label precisely so that no screen can assemble a second sentence that could disagree or drop the word
    "estimate". The totals strip draws `savings.in_words` for the same reason.

  - **The four chips are the answer's own counts, and the totals are not recomputed from the page.**
    `Open` is `open_total`; `Dismissed` and `Snoozed` are the two rows of `hidden`; `All` is those three
    added (`INS-R26`, `INS-R28`). A chip is a request — `state=OPEN`, `state=DISMISSED`,
    `state=SNOOZED`, and `All` is no request at all, which is the domain's own `NOTHING_ASKED_FOR`.
    `savings` follows the state chip and not the rule filter (`INS-R29`), so the strip is drawn from the
    answer as it stands: nothing on this screen adds a page of rows up to make a total, because
    `INS-R26`'s counts are the member's whole list rather than the window in front of them.

  - **The page size is the screen's, and the note under the list says which one.** `limit` and `offset`
    are the caller's, because no requirement in `007` sets a page size
    (`spendle.shared.domain.pagination`, as 7.4g1's pin records), so `InsightsScreen` asks for **25** —
    the approved page's own "25 to a page" — and draws the answering note ("Showing 1–6 of 6 · 25 to a
    page · ordered by severity, then the newest first within each"), with Previous and Next beside it
    when there is more than one window. **Nothing is sorted on the client**: `INS-R27`'s order is the
    answer's and it is total, so a client sort would be a second opinion about a stable order and the
    first place a finding could be met twice or missed.

  - **The acts, and where a reason is given.** A card carries `Dismiss`, `Snooze` and `Why?` exactly as
    the approved page draws them. The two card buttons **post without a reason**, because a card is one
    press and `reason` is optional in the route's own body (`INS-R22`: the record names a reason "where
    they gave one"), and a snooze from a card takes the approved page's own example — 30 days — because
    the route requires a window and no approved page draws a chooser on a card. `insight.html`'s two acts
    are drawn as the forms that make a reason possible — a
    reason field on both, and a days field for the snooze bounded by `INS-R24`'s 90 — which is where the
    reason `dismissed.html` reads back comes from. **An act's answer is the row itself**, so the card is
    redrawn from the answer that act gave and the surrounding reads are invalidated, rather than the
    screen guessing what changed (`INS-R22`, `INS-R30`, and `spendle.insights.api.facts`'s note that the
    three routes answer with one shape). `POST /api/insights/run` **is called by no screen**: no approved
    page draws a control for it, which is phase 6's reading of `viewer.html` again, and the function
    still belongs in the client module because that module is one function per route.

  - **The instants are the member's own zone, and a state is a word before it is a colour.** The list's
    answer carries no zone — `SPD-R05` puts an instant in the zone it was stored in and `SPD-R06` puts
    the reader in the household's — so the screens read `useViewer`'s zone as the bills and forecast
    screens do, and draw every instant through `moment` (raised, updated, synced, set, snoozed until).
    Every severity, every state pill and every count is **text a screener can read out** (`INS-R31`,
    `SPD-R34`), with the approved sheet's glyph and border shape beside it, so alert, warning and info
    are told apart with colour thrown away.

  - **The empty state says what the answer holds and no more.** "No insights" with the six rules' own
    noughts, which is what "every rule ran and found nothing" comes to when nothing records what a rule
    looked at. The approved page's "Last checked 16 December 2026, 06:05" names a **run's** instant, and
    no read of a run exists (above), so the screen does not invent one; a rule that failed is not drawn
    (above); and a withdrawn insight is not drawn either, because `INS-R12` records it, `states.html`
    draws one as an example, and the folder's own "deliberately not here" says no screen reads that
    record. The loading state is the approved skeleton — a sentence, a line of facts and an estimate per
    finding — so nothing jumps when the answer arrives (`SPD-R25`).

  - **`RulesScreen` reads the list once per rule.** One card per rule in `RuleName`'s order, holding the
    bar the rule has to clear (the spec's own threshold, in this area's `wording.ts`, because it is a
    rule's definition and not a figure), the finding that rule raised for this member — the first row of
    `/api/insights?rule=<name>` with the whole state asked for, which is that rule's newest of its
    highest severity — with its confidence and the measure it came from beside it (`INS-R05`), its
    estimate (`INS-R04`), and its two counts. The counts come from the same answer's `per_rule`, so the
    line under the list and the card are one number told twice rather than two readings of one list
    (`SPD-R36`). A rule with nothing raised says so in words and draws no sentence, because a silence is
    not a finding with a nought in it (`INS-R06`).

  - **The client module is one function per route, as the bills area's is.**
    `frontend/src/lib/api/insights.ts` names the five shapes a response is made of (`InsightFacts`,
    `EvidenceFacts`, `EstimateFacts`, `SeenInsightFacts`, `TheListFacts`) and the five calls:
    `readInsights(filters)`, `readOneInsight(id)`, `dismissInsight(id, reason)`, `snoozeInsight(id,
    days, reason)` and `runTheInsights()`. The window, the two filters and the two act bodies are the
    route's own words, and every screen of this area reads through here and never through `fetch`.

  - **The fixtures are the approved household at its own clock, built once.**
    `frontend/src/test/insights.ts` holds the six findings of `docs/mocks/phase-07-insights/` — 16
    December 2026 08:00, `America/New_York`, last successful sync 06:00, six rules fired once each, Sam's
    four open at $146.00 a month with one dismissed and one snoozed — behind `aList()`, `oneFinding()`
    and the variant a second member reads. They are **internally consistent**, because the tests read
    them as an answer rather than as a fixture: a card's estimate is the subtraction its evidence lists,
    a "3 transactions" fact is three rows, and the per-rule counts add up to what the list holds.

  - **The four test files name what the screens are.** `InsightsScreen.test.tsx` proves the chips, the
    counts, the cards, the order and the note (`INS-R26` to `INS-R31`, `INS-S29` to `S32`, `S34`);
    `InsightScreen.test.tsx` proves the fields, the working and the two acts with the calls they make
    (`INS-R01`, `R03`, `R04`, `R22` to `R25`, `R30`, `INS-S01`, `S25` to `S28`, `S33`);
    `EvidenceScreen.test.tsx` proves the rows, their sum and the average they are measured against
    (`INS-R02`, `R03`, `R14`, `INS-S02`, `S03`); and `RulesScreen.test.tsx` proves one card per rule
    with its threshold and its counts (`INS-R02`, `R04` to `R06`, `R28`, `INS-S05`). `007`'s coverage is
    already complete in the backend (7.4h), so these files prove the half of each scenario that is a
    screen and name the requirements they rest on, with the mock folder's own page table as the map.

  - **`AppShell.test.tsx` moves for the third time, and it is the only existing test that changes.** Its
    not-built placeholder points at `/insights`, which 6.6 made true for its own predecessor and this
    slice makes false; it moves to the dashboard (`/`), which is phase 8's and is the only destination
    still to come. Corrected rather than hidden, in the words the phase 6 note used for the same edit.
    `app/routes.tsx` mounts `insightsRoutes` where the phase 0 placeholder for `/insights` stood.

  **The first failing run, recorded before any screen was written.** Three pieces go into 7.5 — the
  client module and the list, then the finding and the evidence behind it, then the rule cards — and each
  begins with its test failing for the right reason rather than for a typo. The first is `7-5-red`, over
  the list's own test and the fixtures it reads: **two modules missing**, the screen the test imports and
  the client module the fixtures import, which is the same class of failure 6.6's first run recorded.

  ```
  7-5-red:        finished name=7-5-red exit=1 seconds=10   Test Files 1 failed (1), Tests no tests:
                  Failed to resolve import "./InsightsScreen" from
                  "src/features/insights/InsightsScreen.test.tsx". Does the file exist?
                  Test Files  1 failed (1)   Tests  no tests
  ```

  **The list is green, and every fault it found was mine.** `7-5-green4`, over the list's own test and
  the shell's:

  ```
  7-5-green:      finished name=7-5-green exit=1 seconds=10   5 failed | 11 passed — six faults, all:
                  the fixtures spelled an estimate with a "+" sign, which `Money.format`'s default does
                  not and the backend's own tests pin unsigned; `theCard` searched the whole screen,
                  where a rule's name is also a chooser option; three waits named text that is not
                  unique (two findings raised at one instant, a rule that is also an option); the order
                  read guessed a rule's name from capitals and matched into the sentence beside it;
                  `getByText("Warning")` met three cards; and "$95.00 a month, an estimate" is both a
                  card's label and the strip's own value
  7-5-probe…3:    finished exit=1 — three diagnostic runs of mine, the last of which printed the strip's
                  own markup and named the "+" the fixture was adding
  7-5-green2:     finished exit=1 seconds=10   3 failed | 13 passed — the test-side three above, fixed
                  by waiting inside the list, reading a rule out of `RULES`, and saying which warning
  7-5-tsc:        finished exit=1 seconds=10   src/test/insights.ts(53,5): error TS2322: Type 'string' is
                  not assignable to type '"MONTH" | "ONE_PAYMENT"' — `anEstimate`'s period parameter
  7-5-green4:     finished exit=0 seconds=10   Test Files 2 passed (2); Tests 16 passed (16) — the list's
                  seven tests and the shell's nine, with `7-5-tsc2` (the frontend type check) clean
  ```

  **No test was weakened to get there.** Two assertions changed *what they point at* rather than what
  they say — a card's rule is read out of the vocabulary instead of out of a pattern of capitals, and the
  strip's own savings are read from the strip's own row rather than from the page — and
  `AppShell.test.tsx` was corrected for the third time because the behaviour genuinely moved. The one
  `act()` warning in the suite comes from that file's theme test and predates this slice.

  **The finding and the evidence behind it are green too.** `7-5-red2` recorded the two missing modules
  before either screen existed, and `7-5-green8` — with `7-5-tsc4` — is the run over all three test files
  and the shell's:

  ```
  7-5-red2:       finished name=7-5-red2 exit=1 seconds=10   Failed to resolve import "./InsightScreen"
                  and "./EvidenceScreen"; Test Files 2 failed (2), Tests no tests
  7-5-green5:     finished exit=1 seconds=10   4 failed | 10 passed — three faults of mine: the working
                  drew its two operands through `money`, which signs a positive amount, so spending read
                  as "+$400.00" and looked like money coming in; and two tests waited on a heading the
                  loading state already draws rather than on a fact only the answer brings
  7-5-green6:     finished exit=1 seconds=10   3 failed | 11 passed — three more of mine: a rule's name
                  appears in the subtitle *and* in the note beneath the tables, so a regex met two
                  elements; the same for the link to the evidence, which both panels carried; and one
                  expectation of mine was lower case where the page writes "Whole minor units"
  7-5-tsc3:       finished exit=1 seconds=10   src/features/insights/InsightScreen.tsx(40,3): error TS6133:
                  'money' is declared but its value is never read — left behind when the working moved to
                  `magnitudeInWords`
  7-5-tsc4:       finished exit=0 seconds=10   the frontend type check, silent
  7-5-green8:     finished exit=0 seconds=10   Test Files 4 passed (4); Tests 23 passed (23) — the list's
                  seven, the finding's four, the evidence's three and the shell's nine
  ```

  **One of the faults was a real one and is worth naming.** `magnitudeInWords` exists because `money`
  signs a positive amount (`SPD-R08`): the working shows spending against the baseline it is measured
  against and both figures are sizes, so `+$400.00` would have read as money coming in — the opposite of
  what the table above it says. The backend's own `Money.format` prints a positive amount unsigned by
  default, which is what the answer's label does, so the screen now draws a size as a size. Every other
  fault above was a test reading its own page a little too early or a little too literally, and no
  assertion was weakened to fix one: where an assertion changed it was because the page writes something
  else — "Whole minor units", or a link that exists once rather than twice.

  **The rules page is green, and the gate over the phase's last tree passes.** `7-5-red3` recorded the
  missing module before the screen existed, and the screen then passed on its first run — no fault of mine
  in the screen itself to record this time, which is said plainly rather than left as a gap in the pattern.
  The one fault this slice has is in a route proof added after the first gate, and it is below.

  ```
  7-5-red3:   finished name=7-5-red3 exit=1 seconds=10   Failed to resolve import "./RulesScreen" from
              "src/features/insights/RulesScreen.test.tsx"; Test Files 1 failed (1), Tests no tests
  7-5-green9: finished exit=0 seconds=10   Test Files 1 passed (1); Tests 4 passed (4)
  7-5-vitest: finished exit=0 seconds=10   Test Files 44 passed (44); Tests 252 passed (252) — the whole
              frontend suite, on the tree the four test files and the shell leave
  7-5-gate:   finished exit=0 seconds=80   ruff check: All checks passed!; ruff format --check: 542 files
              already formatted; mypy --strict: Success: no issues found in 542 source files;
              pytest: 1413 passed in 59.39s; tsc --noEmit: silent; vitest: 44 files and 252 tests passed;
              docker compose config: quiet; scenario coverage: 277 scenario tests, every spec covered;
              GATE PASSED
  7-5-green10: finished exit=1 seconds=10   my own new test, failing first: "Unable to find role
              \"heading\" and name \"What each rule looked at\"" — and the DOM the failure printed held
              "This screen could not be shown" over a React error, because `show()` renders the shell
              without a query client
  7-5-green11: finished exit=0 seconds=10   Test Files 2 passed (2); Tests 14 passed (14)
  7-5-gate2:  finished exit=0 seconds=80   the whole battery again over the final tree: ruff clean, 542
              files formatted, mypy --strict clean, pytest 1413 passed in 59.50s, tsc --noEmit silent,
              vitest 44 files and 253 tests passed, compose config quiet, "scenario coverage: 277
              scenario tests, every spec covered", GATE PASSED
  ```

  **One proof was added after that first gate, so the gate was run again.** `app/routes.tsx` registering
  the area's four addresses is what makes `/insights/rules` — the address the list's counts line points at
  — reach the rules page, and until now nothing proved it: each screen's own test mounts the screen it
  tests, so a typo in the route table, or `rules` written after `:insight_id` so that the word became a
  finding's id, would have passed every test in the repository. `AppShell.test.tsx` now renders that
  address through the application's own route table and requires the rules page inside the shell
  (`7-5-green11`). It found one fault, and it was mine rather than the route's: the shell's tests render
  the router without a query client, so the screen threw with "No QueryClient set" instead of drawing.
  `show()` now wraps the router in the providers `App.tsx` uses, which is the tree the shell is really
  rendered in, and the address answers. The gate was then run a second time (`7-5-gate2`) rather than the
  first verdict being carried over a changed tree.

  Three things this slice settled that the pin did not name, each recorded where it belongs rather than
  discovered later. **The cards are `InsightCard`s with the bar and the counts as children**, so the rules
  page draws the same finding the list does, in the same markup, and the threshold lands in the facts line
  where the approved page also puts it — no second card component exists to disagree with the first.
  **The page reads the list once per rule through `useQueries`**, one query per rule of `RULES`, with
  `state` asked for as nothing (the whole state) and `limit=1`, because `INS-R27`'s order puts the finding
  to draw first: a rule whose finding this member dismissed or snoozed still draws it, with their act on it
  (`INS-R22`, `INS-R28`). And **`rules` is registered before `:insight_id`**, because the two are siblings
  under `/insights` and a literal has to be matched before the path that reads an id.

  **Two scenarios the pin expected on this file are not named on it, and the reason is the scenario rather
  than the screen.** `INS-S05` compares the confidence of two findings and `INS-S06` lists the test suite;
  neither is a fact a screen can show. They stay proven where they already are — `INS-S05` in
  `backend/tests/unit/insights/test_price_increased.py`, `INS-S06` in
  `backend/tests/unit/insights/test_engine.py` — and `RulesScreen.test.tsx` names `INS-R05` and `INS-R06`
  instead, which are the requirements the cards actually draw. The counts say "1 raised · 0 hidden" rather
  than the approved page's "1 raised · 0 withheld": `per_rule` counts findings raised for this member and
  findings hidden from them, because nothing records what a rule examined (7.4d), and the words have to
  mean what the numbers are.

  **7.5 is done and the phase closes with it**, so `7.5` and `### Phase 7 — Insights` are ticked together:
  this slice's gate is the phase's last gate and it passes over the tree the four screens leave.

  *What it does not claim.* The two facts the approved pages draw that no route serves are still not
  drawn — a rule's failed run is recorded by the engine and read back by nothing, and what a rule examined
  is not recorded at all — and they go to the user in this handoff rather than being papered over. The
  sentence a silent rule is drawn with says "found nothing", never "failed", because the two are the
  confusion `INS-R10` exists to prevent and only one of them is knowable from here.

  **Next: phase 8's mocks, which are the stop before any dashboard code** (`.clinerules` section 7). Phase 7
  has no sub-slice left: all 34 scenarios of `007` were proven by 7.1 to 7.5, and this gate is the phase's.

### Phase 8 — Dashboard `[ ]`
Spec: `008-dashboard.md`, all 28 scenarios, and the seven new ones of `006` section 3.7 (`FCT-S29` to
`S34`, deferred to this phase on 2026-12-04).
Mocks: `docs/mocks/phase-08-dashboard/` — seven pages: the dashboard from `docs/mocks/mock.jpg`, a
past month with the thirteen months the control offers, the four states a panel can be in, loading and
failure, a household with nothing in it, stale and partial figures, and who reads what. Drawn and
rendered on 2026-12-04: seven pages, twenty-one images, thirteen decisions and seven questions, all in
the folder's own `README.md`, whose render finished `exit=0`. **Reviewed the same day: approved except
for its third panel**, which asked for a change of intent — the shortfall aligned to the household's
**pay periods** rather than full months, so the screen shows when spending takes too much out of the
bank before the income arrives. **Settled the same day**: the user approved
`docs/amendments/008-dashboard-pay-period-cash-flow.md` with all seven recommendations, so `006` gained
section 3.7 and `FCT-R32` to `R38`, `008` withdrew `DSH-R15` and `R23` and gained `DSH-R24` to `R28`,
`DSH-S16` was rewritten and `DSH-S25` to `S28` added, decisions **D11** and **D17** were amended and
**D18** and **D19** added. The folder's third panel and its running-balance panel are redrawn to match
**before slice 8.1 starts**; nothing else in the folder changes.
- [x] **8.1 The pay-period projection.** `FCT-S29` to `S34`: the pay schedule read from the household's
  own income history, the pay periods, the running balance day by day — with the daily spread of the
  month's projection that keeps the parts summing exactly — and each period's low point. A forecast-area
  slice, because the arithmetic and its guarantees are `006`'s, and the tests are the six deferred
  scenarios arriving home. **Done on 2026-12-04**: `p8-8.1-green13 exit=0`, "15 passed", with the
  readings taken written out in section 7's note.
- [x] **8.2 The seven panel routes.** One route per panel — `income`, `spend`, `cashflow`, `balance`,
  `chart`, `bills`, `categories` — each returning the same wrapper: the panel's figures, the endpoint
  they came from, the freshness of the synced input, whether it is stale and, when it is, why it is
  partial. Seven routes rather than one combined answer (decision **D17**, the user's choice of
  2026-12-04, made seven when the running balance gained its own panel), because `DSH-S06` and `S07`
  speak of *a panel whose endpoint* fails or answers late, and one route each is what lets a panel
  really load, fail and time out on its own. Make no figure up: each route reads the area that owns it,
  and the rule that nothing is said about an account the viewer may not read is built here. `DSH-S04`,
  `S13`, `S23`, `S24`. **Done on 2026-12-05**: `p8-8.2-green7 exit=0`, "13 passed", with the readings
  taken and the one requirement left partly built written out in section 7's note.
- [x] **8.3 The month control and past months.** `DSH-S01`, `S02`, `S03`: the control's own address
  (`GET /api/dashboard/months`) carrying the month a screen is showing and the thirteen months it
  offers, and what a past month does to the first three tiles — that month's own actuals, each saying
  what kind of figure it is (`kind`), the third of them the month's net over `MonthTotals.net`. The
  default month itself was built in 8.2, so `S01`'s test names it rather than earning it. **Done on
  2026-12-05**: `p8-8.3-green4 exit=0`, "21 passed", with the readings taken and the two shape
  assertions that grew written out in section 7's note.
- [x] **8.4 Panel independence, timeouts and performance.** `DSH-S05` to `S08`, including the 20,000
  transaction seed. **Done on 2026-12-05, with `S06` and `S07` moved to 8.6 by the user's own
  decision**, asked for rather than taken: `DSH-R06`'s ten seconds and both error states are the
  screen's, through the per-panel loading and error states `PLAN.md` section 2 already names
  `@tanstack/react-query` for, so the backend needs nothing for them beyond decision **D17**'s one
  route per panel. `S05` (every figure equal to the endpoint that owns it, held for two viewers) and
  `S08` (twelve months and twenty thousand rows answered inside `DSH-R07`'s two seconds) are proven
  here with real, fake-free tests. **Done on 2026-12-05**: `p8-8.4-green4 exit=0`, "8 passed in
  11.57s", with the reading, the one test of mine that was wrong and the cross-area difference the
  equality test surfaced all written out in section 7's note.
- [x] **8.5 The panels.** `DSH-S09` to `S28`, including the cash-flow panel, its period and account, and
  the running-balance line. **Done on 2026-12-05, with six scenarios left to 8.6 by the user's decision
  again**, asked for rather than taken: `S09`, `S10`, `S11` and `S18` cannot be held from an API at all
  (a viewport 1280 and one 390 wide, a figure rendered with its symbol and its tabular digits, a state
  carrying text as well as colour, and a legend, an axis and a pattern), and `S22`'s "says what to do
  next" and `S26`'s "is the only place a surplus appears" are sentences about the drawing. The slice
  built the two things the seven panels were missing — `DSH-R13`'s comparison of a month with the one
  before it, and `DSH-R12`'s third reason (`SYN-R45`, which 8.2 deferred here by name) — **found a
  third nobody had noticed** (`DSH-R20`'s "ordered largest first", which no panel did), and corrected
  the mock folder's hand-drawn running balance. **Done on 2026-12-05**: `p8-8.5-green13 exit=0`, ruff
  "All checks passed!", mypy --strict "Success: no issues found in 564 source files", "64 passed in
  35.40s", with the readings, the five existing tests my grown shapes obliged, my own mistakes and the
  reflow that broke my test file all written out in section 7's note.
- [x] **8.6 Dashboard UI.** The screen itself, and the eight scenarios 8.4 and 8.5 left here: `S06`,
  `S07`, `S09`, `S10`, `S11`, `S18`, `S22`, `S26`. **Done on 2026-12-05, and it took one decision from
  the user before it could start**: `S11`'s third state — a category above its own usual, which the
  approved `shortfall.html` draws on a Categorized Spending row — cannot be drawn from the seven
  panels' answers, because the fact is `INS-R17`'s and the categories area's month carries no baseline
  at all. The user chose the first of four options put to them: **the fact joins the categories panel's
  own answer**, computed by the insights area's own rule behind a port, which is the shape 8.5 used for
  `stopped_reporting`. The slice built that, and then the screen from the approved folder. **Done on
  2026-12-05**: `p8-8.6-phase3 exit=0`, `GATE PASSED` — ruff "All checks passed!", mypy --strict
  "Success: no issues found in 585 source files", "1472 passed in 61.55s", 45 frontend files and 261
  tests, `tsc --noEmit` clean, "311 scenario tests, every spec covered" — with the readings, the one
  test the grown `sources` obliged, the two mock corrections and my own mistakes all written out in
  section 7's note.

*(The slices were renumbered on 2026-12-04: the pay-period projection became 8.1, so the seven routes
moved from 8.1 to 8.2 and each later slice moved with them. Nothing was started under the old
numbering.)*

**The mocks come before all of it.** `docs/mocks/phase-08-dashboard/` is drawn and rendered, and
listed with the spec ids each page shows, **before any dashboard code or dashboard UI test is
written** (`.clinerules` section 7, `PLAN.md` section 5 step 2); the user approves that folder, or
sends it back, and the build follows it. That folder has now been through the loop once — approved
with its third panel sent back, amended, and redrawn — and the redraw is what slice 8.1 waits on.

### Phase 9 — Operations `[ ]`
Spec: `009-operations.md`, all 31 scenarios.
Mocks: `docs/mocks/phase-09-operations/` — Settings, Audit view, Export, Connection states. **Stop for
approval.**

**The folder is drawn and rendered, and it is waiting for the user's review**: `p9-mocks2 exit=0`,
six pages and eighteen PNGs, listed with the spec ids each page shows in the folder's `README.md`,
which also puts six questions to the review. Two of them were answered *before* a page could be
drawn, because a page could not be drawn honestly without them: how a dump is made (**D20**, the
pinned `postgresql-client-16`) and whether detailed logging is a household setting (**D21**, and
`docs/amendments/009-operations-log-detail.md`, approved the same day and landed in `specs/009`).
Nothing of this phase is built until the folder is approved or corrected.

*(The slice ranges were corrected on 2026-12-05, before any of them was started: `9.1`'s "`S01` to
`S09`" and `9.2`'s own list both claimed `S06` to `S08`, so each scenario was in two slices and the
health half of 9.2 was in neither. `S01` to `S05` are startup and configuration, and `S06` to `S09` are
the migration step and the two health checks, which belong together because the readiness check of
`S08` and `S09` reads the schema revision `S06` is about.)*

- [x] **9.1 Starting and configuring it.** `OPS-S01` to `S05`: one documented command from a clean
  checkout, on the loopback address, installing nothing on the host; every setting read from the
  environment and validated at startup with a message naming the setting and the problem;
  `.env.example` holding every one of them with a valid dummy and a description, and no secret
  committed; the loopback default and the reverse-proxy documentation; and the session cookie `Secure`
  only over HTTPS. **Two gaps a clean checkout met, and both are closed here**: the `migrate` service
  ran `spendle migrate`, which no command line defined, and `DATABASE_URL` named the application role
  `spendle_app`, which nothing created and granted. **Done on 2026-12-05**: `p9-9.1-green9 exit=0`
  (ruff "All checks passed!", "574 files already formatted", mypy --strict "Success: no issues found
  in 574 source files", "93 passed in 11.65s") and `p9-9.1-ops5 exit=0` ("2 passed in 30.15s" — the
  real stack, brought up by the one documented command), with the RED, the three tests that name
  slice 0.4's behaviour rather than earning it, my own mistakes and the one decision the user made
  for this slice all written out in section 7's note.
- [x] **9.2 Migrations, upgrades and health.** `OPS-S06` to `S09`: the migration step as a command of
  its own that runs before the application, and an application that refuses to start when the
  database's revision is not the one it expects, naming both; a migration recorded with its revision
  *and the time it was applied*, applying the same one twice changing nothing; the liveness and
  readiness checks, with readiness confirming the database and the schema revision and saying which
  part failed, and neither body carrying household data; and the upgrade documentation with the
  statement that a downgrade is not supported. **Done on 2026-12-05**: `p9-9.2-green4 exit=0` (ruff
  "All checks passed!", mypy --strict clean over 580 files, "22 passed in 1.42s"), `p9-9.2-green5
  exit=0` ("45 passed in 1.04s" — every file the shared changes reach: health, the system-time rule,
  the layering checker, compose, roles, and both migration files), `p9-9.2-ops1 exit=0` ("2 passed in
  34.94s" — the real stack, whose instance now refuses to start against a schema it does not expect)
  and `p9-9.2-scen exit=1` ("`OPS-S10` … `OPS-S31` has no test named after it", 22 of them, which is
  slices 9.3 to 9.7's work and nobody else's). The **D23** decision, the RED, my own mistakes and the
  one test that had to change are written out in section 7's note.
- [x] **9.3 The jobs.** `OPS-S10` to `S13`: the lock that keeps one run of one job at a time across
  two workers, a missed run caught up once within fifteen minutes of the next start rather than once
  per missed day, a failure recorded with its time, its name and its error, and every job time
  computed in the household's own zone. **The machinery is here and two of `OPS-R12`'s four jobs run
  under it** — the daily sync and the insights run — because the backup and the retention pass are
  the work of `OPS-R17` to `R22`, which is slice 9.4's: the user chose that split when it was put to
  them, and **D24** records it. The schedule is built from a list, so those two entries join it in
  9.4 without the machinery changing. **Done on 2026-12-05**: `p9-9.3-green4 exit=0` (ruff "All
  checks passed!", mypy --strict clean over 590 files, "15 passed in 5.12s" — the three new test
  files), `p9-9.3-green5 exit=1` (1013 passed and **one failure that was 9.2's**, found by running
  wide: the credential search of `OPS-S03` over a line 9.2 wrote), `p9-9.3-green6 exit=0` ("56
  passed in 6.49s" — with that repaired), `p9-9.3-ops1 exit=0` (the real stack, whose worker now runs
  its jobs under the lock) and `p9-9.3-scen exit=1` ("`OPS-S14` … `OPS-S31` has no test named after
  it", 18 of them: S01 to S13 are covered, and the rest are slices 9.4 to 9.7's). The scope decision,
  the readings and every run are written out in section 7's note.
- [x] **9.4 Backup and retention.** `OPS-S14` to `S17`: a dump and a manifest naming the version, the
  revision, the time and the dump's SHA-256; on demand by a command and daily at the household's backup
  hour; the last fourteen kept and older ones deleted, never the newest; the credential only in its
  encrypted form and the encryption key nowhere in it, with the documentation saying where the key must
  be kept; and a backup that cannot be written recorded as a failure that deletes nothing. **The
  worker's schedule now holds all four of `OPS-R12`'s jobs** — D24 fulfilled, with the two entries
  added beside the work they are — and the household gained the second of `OPS-R32`'s two hours, which
  is what times them. **Done on 2026-12-05**: the toolchain image built (`p9-9.4-build exit=0`, 20
  seconds), the slice gate green (`p9-9.4-green4 exit=0`: ruff "All checks passed!", "600 files already
  formatted", mypy "Success: no issues found in 600 source files", "121 passed in 9.75s"), the whole
  suite green (`p9-9.4-wide2 exit=0`: "1533 passed in 61.24s"), the real stack green (`p9-9.4-ops1
  exit=0`: "2 passed in 49.65s", and its backend image now carries `pg_dump` 16.16 and a `/backups`
  directory belonging to the user the worker runs as) and the scenario check naming `OPS-S18` first
  (`p9-9.4-scen exit=1`: S01 to S17 are covered, and the rest are 9.5's to 9.7's). **A gap in the gate
  itself was found by running the gate's own pytest step** (`p9-9.4-wide exit=1`: "1 failed, 1531
  passed, 2 errors" — both errors at the setup of `OPS-S01`'s tests, which need a Docker socket the
  toolchain container does not have): `scripts/check.sh` never passed `-m "not docker_stack"`, though
  `tests/docker_stack/__init__.py` says the marker is left out. Repaired here, with a test holding it.
  The **D25** and **D26** decisions, the RED, all of my own mistakes, the readings, and the one timing
  flake (the dashboard budget, green on its own) are written out in section 7's note.
- [x] **9.5 Restore, with its Docker round-trip test.** `OPS-S18` to `S20`: the checksum and the
  revision checked before anything is written; a database that already holds rows refused unless it is
  told to replace them, with the member and transaction counts named; the migration step run afterwards
  and the restored counts reported; and the round trip exercised against the real Docker setup,
  comparing the restored data with the original. **The user chose the tool on 2026-12-05** — the dump
  stays plain text and `psql` replays it, amending D20's second half — which is **D27**, with the two
  options not taken and the reason for each. **Done on 2026-12-05**: the slice gate green
  (`p9-9.5-green5 exit=0`: ruff "All checks passed!", "608 files already formatted", mypy "Success: no
  issues found in 608 source files", "26 passed in 2.26s", and again on the finished tree as
  `p9-9.5-green6 exit=0`: "110 passed in 13.86s"), the whole suite on the finished tree (`p9-9.5-wide3`:
  1 failure, which is the dashboard budget under load, and "1544 passed"), the real stack green
  (`p9-9.5-ops4 exit=0`:
  "3 passed in 51.93s", the `OPS-S20` round trip among them — the household by the published port, the
  worker's backup, the restore over the same database, every row of six tables digest-equal and
  `readyz` ok) and the scenario check naming `OPS-S21` first (`p9-9.5-scen-ops exit=1`: S01 to S20 are
  covered, and the rest are 9.6's and 9.7's). **A defect in the stack was found by this slice's own
  test**: the API and the worker waited on PostgreSQL alone, so a cold start raced the migration step
  and leaned on `restart: unless-stopped` — the order the runbook has claimed since 9.1 was enforced
  nowhere. They now wait for the step to complete, and section 1 says so. **D27**, the RED, all of my
  own mistakes, the readings and the two failures that are not this slice's are written out in section
  7's note.
- [ ] **9.6 Export.** `OPS-S21` to `S24`: the ZIP of ten CSVs a member may download for everything they
  may read, holding no row of an account they may not; an Owner's export additionally holding the
  member list without hashes or tokens, the settings and the audit trail; a README describing each
  file's columns; and the same rows in the same order twice over.
- [ ] **9.7 Settings, the audit view, log masking and headers.** `OPS-S25` to `S31`: the settings
  readable by every member and changed only by an active Owner, with the time zone's change shown
  before it is saved and confirmed separately; every change recorded with the acting member and the old
  and new values; the audit trail paged and filtered by act, member and date, read-only, and refused to
  a Member; logs redacted at the normal level and the household's own detail switch raising it without
  leaking a credential; the security headers on every browser response; and `docs/operations.md`
  holding the runbook the requirements point at.
- [ ] **9.8 Operations UI.** The screens of the approved `docs/mocks/phase-09-operations/` folder — the
  settings page, the time-zone change with its own confirmation, the audit view's filters and pages,
  the export control, and the connection state a restore onto a different key leaves. **Then the full
  gate, a handoff and a stop.**

### Phase 10 — Optional AI narration `[ ]`
Spec: `010-ai-insights.md`, all 22 scenarios.
Mocks: `docs/mocks/phase-10-narration/` — Narration settings with the payload preview, and the summary
card. **Stop for approval.**
- [ ] **10.1 The fake provider and the port.** `LLM-S08`, `S21`.
- [ ] **10.2 Settings, the address rule and encryption.** `LLM-S01` to `S07`.
- [ ] **10.3 The payload and the preview.** `LLM-S09` to `S12`.
- [ ] **10.4 Per-member narration, reuse and the amount check.** `LLM-S13` to `S18`.
- [ ] **10.5 Call records and the manual check note.** `LLM-S19`, `S20`, `S22`.
- [ ] **10.6 Narration UI.** **Then the full gate, a handoff and a stop.** Version 1 is complete.

---

## 7. Progress notes

One entry per slice, written as it happens, holding:
- the exact test command and the failing output quoted from `/tmp/<name>.status` and the log, before
  the code existed;
- the gate command and its `GATE PASSED` line, or the slice gate's result;
- any test that had to be corrected, with the reason, said out loud;
- anything the slice could not finish and why.

### Phase 0, slice 0.1 — repository skeleton and toolchain

**What was built.** `backend/pyproject.toml` (the section 2 dependencies, plus a `dev` group with
pytest, mypy, ruff and the two plugins) and `backend/uv.lock`; `frontend/package.json` and
`frontend/tsconfig.json`; `docker-compose.yml` with `postgres`, `postgres-test`, `migrate`, `api`,
`worker`, `web`, `backend-tools`, `frontend-tools` and `ops-tools`; `docker/backend.Dockerfile`,
`docker/frontend.Dockerfile` and `docker/nginx.conf`; `.env.example` with every setting the specs
name; `.dockerignore`; and the gates: `scripts/lib.sh`, `tool.sh`, `check.sh`, `check-slice.sh`,
`test-ops.sh`, `check-scenarios.sh`, `render-mocks.sh`, `watched-run.sh` and `await-run.sh`.
`backend/tests/support/scenarios.py` is the real scenario-coverage checker that
`check-scenarios.sh` runs.

**The failing run, before the code worked.** Started through the watcher as the rules require:

```
setsid nohup scripts/watched-run.sh slice-0-1 --poll 10 --idle 300 -- \
    scripts/check-slice.sh backend/tests/unit/test_skeleton.py \
    backend/tests/unit/test_toolchain.py > /dev/null 2>&1 &
```

The first verdict was a failure for the right reason — the tool was not where the gate looked:
`/tmp/slice-0-1.status` said `finished name=slice-0-1 exit=2`, and the log ended
`error: Failed to spawn: 'ruff'`. Two faults were found and fixed: `scripts/tool.sh` synced only the
runtime group, so `[tool.uv] default-groups = ["dev"]` was added; and `check-slice.sh` handed the
containers host paths, so it now strips the `backend/` prefix. Later runs failed on a formatting
drift (`1 file would be reformatted`) and on two ruff rules (`E501`, `PT018`) and a `S108` from the
tests reading `/tmp` on purpose; the `S108` ignore is written beside its reason in
`backend/pyproject.toml`.

**The gate, run and passed.** `scripts/check-slice.sh backend/tests/unit/test_skeleton.py
backend/tests/unit/test_toolchain.py` through the watcher, run `slice-0-1i`:

```
/tmp/slice-0-1i.status:  finished name=slice-0-1i exit=0 seconds=10 ...
log tail:                ruff check ... All checks passed!
                         ruff format --check ... 2 files already formatted
                         mypy --strict ... Success: no issues found in 3 source files
                         pytest ... 12 passed in 5.30s
```

`docker compose --profile app --profile tools config -q` also exits 0.

**Tests that were corrected, and why.** Four, all mistakes in the tests themselves and all said out
loud here:
- `test_skeleton_pytest_timeout_is_sixty_seconds` first read `getoption("timeout")`, which is the
  command-line flag and is rightly empty; it now reads `getini("timeout")` and
  `getini("timeout_method")`, the values the plugin actually applies.
- `test_scripts_are_documented_and_executable` demanded a usage line from `lib.sh`, which is sourced
  rather than run; it now checks `lib.sh` for its interpreter line only.
- The coverage test counted 772, which is requirements *and* scenarios together; the scenario total
  is 353, and each child spec's count is now fixed in the test as well.
- `scenarios.py` read its own mention list as two groups (`ValueError: too many values to unpack`),
  a bug in the checker's code rather than in a test.

**Decided here, and written into PLAN.md.** The phase gate takes `--only <spec codes>`, because a
phase's scenario coverage can only be complete for the specs that phase implements; section 5 names
each phase's codes. The gate type-checks the directories that exist, because `migrations` and the
frontend arrive with their own slices. The slice gate lints, format-checks and type-checks the whole
`tests/` tree rather than only the named files, because a slice's shared support module (here
`tests/support/scenarios.py`) is under test too and would otherwise escape the check.

**Not done yet, and expected.** The frontend is not installed or built (slice 0.5), so `tsc --noEmit`
and `vitest run` are not yet exercised; `frontend/pnpm-lock.yaml` is written in slice 0.5.
`backend/tests/docker_stack` does not exist yet, so `test-ops.sh` reports that and exits 0 (slice
9.5). No UI exists, so no mocks exist yet (slice 0.5 and 0.6).

### Phase 0, slice 0.2 — the scripts, tested

**What was built.** `backend/tests/unit/test_scripts.py` (26 tests) and
`backend/tests/support/render_fixture.py`, a real PNG writer that stands where the browser stands.
`scripts/check.sh` gained `--steps` (and `-h`), which prints the gate's ten steps in PLAN order from a
single data list, so the list the gate runs and the list a reader sees cannot drift apart.
`scripts/render-mocks.sh` gained the second capture of the section 7 deliverable — the page inside a
browser-window frame — and a renderer seam. `tests/support/scenarios.py` can be pointed at fixture
specs, and its scenario reader is named `named_scenarios` so ruff no longer mistakes it for a test.
`.gitignore` ignores the temporary `*.frame.html` wrapper (the `*.frame.png` beside it is committed).

**The failing run, before the code worked.** `slice-0-2-red`, the same slice gate:
`/tmp/slice-0-2-red.status` said `finished name=slice-0-2-red exit=1`, with 13 ruff problems in
`test_scripts.py`: five `E501` on section banners one character too long, five `S108` for reading
`/tmp/<name>.log` and the status file on purpose, one `I001` import-order, and two `PT028` on
`scenarios.py`'s `test_names` helper, whose default arguments ruff read as a test function's.

**The gate, run and passed.** `scripts/check-slice.sh backend/tests/unit/test_skeleton.py
backend/tests/unit/test_scripts.py` through the watcher, run `slice-0-2b`:

```
/tmp/slice-0-2b.status:  finished name=slice-0-2b exit=0 seconds=20 ...
log tail:                ruff check (tests) ... All checks passed!
                         ruff format --check (tests) ... 7 files already formatted
                         mypy --strict (src and tests) ... Success: no issues found in 8 source files
                         pytest ... 30 passed in 10.31s
```

**Tests that were corrected, and why.** One, and it was wrong about the script, not the other way
round: `test_check_sh_rejects_an_unknown_option` looked for the usage on stdout, but an error's usage
belongs on stderr and the script puts it there; the assertion now reads stderr. The `S108`, `E501`,
`I001` and `PT028` findings were all fixed in the code, not by silencing a rule except for `S108`,
whose ignore now covers the whole `tests/` tree with its reason written beside it.

**Decisions made here, and why.**
- **`tests/unit/test_scripts.py` is the home of the script tests.** The six script tests of slice 0.1
  lived in `tests/unit/test_toolchain.py`; PLAN.md section 6 puts them in `test_scripts.py`, so the
  file was renamed to `test_scripts.py` and its tests moved over unchanged, beside the new ones.
  Nothing was weakened, skipped or renumbered.
- **The browser is behind a seam.** The gates run inside the `backend-tools` container, which has no
  browser and no Docker socket, so `render-mocks.sh` cannot render there with Firefox. It now calls
  `MOCK_RENDERER` when that is set and the Firefox container otherwise. The test sets it to
  `tests/support/render_fixture.py`, a real program that writes a genuine PNG of the requested size;
  the test then reads the IHDR back to prove the script captured each page at 1440x900, at 1440x900
  framed and at 390x844. The Firefox path itself is exercised when the Phase 0 mocks are rendered in
  slice 0.6, from the host, where Docker is.
- **One import path for the support modules.** They are imported as `tests.support.*`, which is how
  `check-scenarios.sh` already runs the checker; the `pythonpath = ["tests"]` setting that allowed a
  second name for the same file was removed, and `mypy_path` stayed `src`.

**Not done yet, and expected.** `render-mocks.sh`'s Firefox container image is still unproven here:
the mock pages it will render arrive in slice 0.5 and are rendered in 0.6. The frontend is not
installed, so `tsc` and `vitest` are still unexercised, and `test-ops.sh` still reports the missing
`docker_stack` tests.

### Phase 0, slice 0.3 — shared foundations

**What was built.** `backend/src/spendle/shared/` with `domain/money.py` (`Money`, `Currency`,
`sum_money`), `domain/clock.py` (the `Clock` port and `SystemClock`), `domain/timezone.py`
(`YearMonth`, `parse_zone`, `to_local`, `as_local_iso`, `current_year_month`, `month_bounds`,
`days_elapsed`, `days_remaining`), `domain/ids.py` (version 7 UUIDs minted from the clock),
`domain/errors.py` (one root with a stable code each), `domain/pagination.py` (`Page`, `paginate`)
and `domain/viewer.py` (`Role`, `Viewer`). `tests/support/fixed_clock.py` is the clock the tests pin,
and `tests/unit/test_money.py`, `test_time.py` and `test_shared.py` hold the 42 test functions (49
cases, the money round trip being parametrized).

**The failing run, before the code worked.** `slice-0-3-red`, the same slice gate:
`/tmp/slice-0-3-red.status` said `finished name=slice-0-3-red exit=1`, with seven ruff problems —
three `E501` docstrings a character or three too long, two `I001` import blocks, and two `PT011`
`pytest.raises(ValueError)` calls that were too broad to say what they meant.

**The gate, run and passed.** `scripts/check-slice.sh backend/tests/unit/test_money.py
backend/tests/unit/test_time.py backend/tests/unit/test_shared.py` through the watcher, run
`slice-0-3-final`:

```
/tmp/slice-0-3-final.status:  finished name=slice-0-3-final exit=0 seconds=10 ...
log tail:                     ruff check (src tests) ... All checks passed!
                              ruff format --check (src tests) ... 21 files already formatted
                              mypy --strict (src and tests) ... Success: no issues found in 21 files
                              pytest ... 49 passed in 0.04s
```

**Tests that were corrected, and why.** Three, all wrong in the test rather than in the code:
- the two `PT011` raises were made specific: a bad month is now `InvalidDate`, which is a domain
  error with a code rather than a bare `ValueError`, and the fixed clock's refusal is matched on its
  message (`match="zone"`). Both assertions became stronger, not weaker.
- `test_money_is_not_a_float_and_never_equals_one` compared a `Money` with the literal `1.0`, which
  mypy rightly called a non-overlapping comparison; the float is held in an `object` variable now, so
  the type checker stays quiet and the claim is unchanged.
- `assert writer.require_can_write() is None` was flagged by mypy for using the result of a function
  that only ever returns `None`; the call is now a statement, and the role it permits is asserted.

**A gap this slice found, and fixed.** The slice gate ran `ruff check tests` only, so the new `src`
tree would have gone unlinted. It now lints `src tests` whenever `src` exists and says which it
linted.

**Decided here, and why.**
- **Pagination has no default page size.** No requirement sets one (`000` section 7 forbids choosing
  a threshold silently), so `paginate` requires `limit` and `offset` and a test reads
  `inspect.signature` to keep it that way.
- **The three roles live in `shared`.** `SPD-R10` defines them in the parent spec and the viewer
  identity needs them, so `Role` is here rather than in `identity`, which adds its own rules later.
- **Instants come only from the clock.** A test walks `src/spendle/**` with `ast` and fails if any
  module other than `clock.py` calls `datetime.now`, `date.today` or `time.time`, which is what makes
  `FCT-R03` and `SPD-R05` more than a promise.
- **Time zones need no new dependency.** The pinned image carries `/usr/share/zoneinfo`, verified in
  the container, so `zoneinfo` is used from the standard library and `America/New_York` resolves with
  its real DST offsets; no package was added.

**Noted for slice 0.6.** Phase 0 implements no spec, so the phase gate's scenario-coverage step
cannot pass for it, and `check.sh` has no way to skip that step (`--only` needs at least one code, and
no code's scenarios are covered yet). The flag that skips it, with its test, belongs with 0.6, which
runs the full gate; it is recorded here so it is not discovered then.

### Phase 0, slice 0.4 — the backend app shell

**What was built.** `spendle/operations/`: `domain/settings.py` (one rule per setting, pure),
`adapters/environment.py` (`Settings` and `read_settings`), `adapters/database.py`
(`DatabaseProbe`), `adapters/logging.py` (`Redactor`, `JsonFormatter`, `configure_logging`),
`application/ports.py` (`ReadinessProbe`), `application/health.py`, `api/health.py` (`/healthz`,
`/readyz`), `api/headers.py` (`SecurityHeaders`), `api/app.py` (`build_api_app`, `create_app`) and
`entrypoints/api.py` (`build`, `main`). `shared/domain/errors.py` gains `InvalidSetting`, which
carries the setting's name. New tests: `test_settings.py`, `test_logging.py`, `test_health.py`,
`test_headers.py`, `test_entrypoint.py`, and `tests/support/environment.py` (`.env.example` as data).

**The failing run, before the code worked.** `slice-0-4-red`: `finished name=slice-0-4-red exit=1`.
The first RED failed on nine lint problems in the new tests, so the tests were tidied until the run
failed for the real reason: `Module "spendle.shared.domain.errors" has no attribute "InvalidSetting"`
and `spendle.operations.**` unresolvable, because none of it existed yet.

**The gate, run and passed.** `scripts/check-slice.sh …` over the five test files, run
`slice-0-4-final`:

```
/tmp/slice-0-4-final.status:  finished name=slice-0-4-final exit=0 seconds=10 ...
log tail:                     ruff check (src tests) ... All checks passed!
                              ruff format --check (src tests) ... 43 files already formatted
                              mypy --strict (src and tests) ... Success: no issues found in 43 files
                              pytest ... 58 passed in 0.39s
```

`docker compose --profile app config` was read too: the web service publishes `${APP_PORT:-8080}`,
and the file still validates (`config -q` exits 0).

**Code faults the tests caught.** `read_settings` first fed the environment names into the model
without lower-casing them, so pydantic reported every setting missing at once (20 errors). The
settings test found it before it went anywhere.

**Test faults corrected, and why.** Four, each said out loud: `tests/support/environment.py` used
`parents[2]` where the repository root is `parents[3]` (every test that read `.env.example` failed on
a missing file); the logging helper took `**kwargs`, which mypy cannot type against the keyword-only
`detail`, so it takes a mapping; the reader of a log line assumed a `fields` key, which a line with
nothing to add does not carry; and the failed-readiness test read `fields` on every line, where httpx
logs a line of its own. None of these weakened a claim.

**The example file was corrected, not the test.** `.env.example` held an encryption key that is not
Base64 at all, and its comment blocks described several settings at once. The dummies are now valid
shapes, so a clean checkout boots (`OPS-S01`), each setting has its own line above it (`OPS-R03`), and
`.env.example` is a test fixture: the settings test feeds it to the real reader.

**Decided here, and why.**
- **The security headers are the outer ASGI layer, not `add_middleware`.** Starlette's
  `ServerErrorMiddleware` sits outside the middleware stack, so a route that raised would answer a 500
  without them. `create_app` is `build_api_app` wrapped in `SecurityHeaders`, and a test proves a 500
  and a 404 carry all four.
- **One policy decides what may be logged.** A credential field is always replaced, a connection
  string's password is scrubbed in any text, the instance's own secrets are scrubbed wherever they
  appear — a stack trace included — and household figures (an account name, an institution, a
  description, an amount) are left out at the normal level, with `detail` as the switch `OPS-R38`
  turns on in Phase 9.
- **Readiness opens its own connection, with `NullPool`.** A health poll therefore never holds a
  pooled connection, and a failure is logged and answered rather than raised.
- **Interactive documentation is off.** No requirement asks for it, it would be an unauthenticated
  surface, and its pages need inline script, which `OPS-R39` forbids.
- **The same four headers are set in `docker/nginx.conf`**, because the browser also loads the shell
  from there. A test reads the file and holds it in step with `SECURITY_HEADERS`.
- **`APP_PORT` now means something.** It was declared in `.env.example` but used nowhere; Compose
  publishes `${APP_PORT:-8080}` from it. The API's own port inside the instance is 8000, which is the
  port the container healthcheck and nginx already name.

**Known, and stated with the code.** `OPS-R09` asks readiness to confirm the schema revision as well
as the database. There are no migrations until slice 1.2, so readiness checks the database only, and
the check is a list of named probes so the schema probe is an added element rather than a rewrite.
`OPS-R04`, `OPS-R05` and `OPS-R08` each have a documentation half — the reverse-proxy setup, the
statement that an internet-reachable deployment needs HTTPS, and that a downgrade is not supported —
which belongs with `docs/operations.md` in the operations phase, not here.

**Unassigned in the plan, noted.** Section 3 says a test walks the import graph with `ast` to enforce
the layering rule; no slice owned it until slice 1.1 took it. It is
`backend/tests/support/layering.py` with `backend/tests/unit/test_layering.py`, it enforces the four
arrows section 3 names (and nothing more: `api` importing `adapters` in the composition root is not
one of them), and its eight tests are seven fixture trees that must each be reported plus the real
tree, which must not be.

### Phase 0, slice 0.5, first half — the Phase 0 mocks, built and rendered, awaiting approval

**Built.** `docs/mocks/phase-00-foundation/`: `tokens.css` (every token with its measured ratio
beside it), `sheet.css` (the mock's classes and the self-hosted font), `logo.svg` (the mark redrawn),
and six pages — `tokens-colour.html`, `tokens-type.html`, `logo.html`, `shell-dark.html`,
`shell-light.html` and `states.html` — each rendered plain at 1440x900, inside a browser frame, and at
a phone width: eighteen PNGs. `README.md` names what each page shows, the requirement ids it answers
to, and the six decisions to approve.

**The font, and why it is a script.** `PLAN.md` 0.5 asks for the tokens of
`docs/research/discovery.md`, which name one self-hosted family at two weights with tabular figures
for money. So `scripts/build-font.sh` and `scripts/build_font.py` were added, mirroring the sibling
project's pattern: the release is pinned by commit (`be6cb018…`, tag v2.0.3), and each download by the
SHA-256 of its bytes (`6d7fb937…` for the variable font, `140d3723…` for the licence). The build
subsets to Latin and Latin-extended with every layout feature kept and **fails if `tnum` does not
survive**, because `SPD-R08` renders money in tabular figures. Result: `frontend/public/fonts/`
holds `figtree-2.0.3-variable.woff2` (23,648 bytes, weights 300–900, 438 glyphs, `tnum=yes`, quoted
from `build-font`'s log) and `OFL.txt`. The metric-compatible fallback was computed from the two
fonts' tables (average lowercase advance 0.4988 against 0.4895 em; ascent 950 and descent 250 in 1000
units): `size-adjust: 101.89%`, `ascent-override: 93.23%`, `descent-override: 24.54%`.

**Every contrast pair was measured, not assumed.** A throwaway script computed WCAG 2.2 ratios for
each token against the surface it is drawn on, and the number is written beside the value in
`tokens.css`. Two results changed the design: white on the mock's primary `#0284C7` measures 4.10, so
a filled button uses `#0369A1` (5.93); and the light theme needs `#0369A1` for links and the active
item, where `#0284C7` measures 4.10 on white. `--line` is decorative and deliberately below 3:1,
`--line-strong` is a control's boundary and is not.

**The renderer was broken, and is fixed.** `scripts/render-mocks.sh` named a `firefox` that the image
does not put on the `PATH`; three things were wrong at once. The image is the Playwright build, which
keeps its browser under a build-numbered directory, so the binary is now resolved at run time; it runs
as its own unprivileged user, who cannot write into the mounted repository, so the renderer now runs
as the invoking user; and Firefox needs its profile directory to exist. Evidence: the run
`render-phase0c` failed with `Could not find profile folder`, and after the fix `render-phase0d`
reported `finished name=render-phase0d exit=0` for five pages and `render-phase0f` the same for six,
leaving the eighteen PNGs. The `MOCK_RENDERER` seam is untouched, so the script's own tests still
drive it without a browser.

**Found while rendering, for slice 0.6.** `render-mocks.sh` accepts only absolute folder paths — a
relative one exits 2, because the script compares the argument against its own root — and the image is
pinned only as `:latest`, so the Playwright build number inside it can move. 0.6 should pin the image
by digest and either accept a relative path or say plainly that it does not.

**The gate.** `slice-0-5-mocks` failed with exit=4 in ten seconds: `ERROR: file or directory not
found: tests/unit/test_toolchain.py`, which was folded into `test_scripts.py` back in 0.2 and no
longer exists. The corrected run, `slice-0-5b` over the ten backend test files:

```
/tmp/slice-0-5b.status:  finished name=slice-0-5b exit=0 seconds=20
log tail:                ruff check (src tests) ... All checks passed!
                         ruff format --check (src tests) ... 43 files already formatted
                         mypy --strict (src and tests) ... Success: no issues found in 43 files
                         pytest ... 137 passed in 10.68s
```

**Not ticked, and why.** `.clinerules` section 7 makes the mock review a stop point: no frontend test
and no frontend code before the user has approved these pages. The other half of 0.5 — the tokens as
the application's Tailwind `@theme`, the theme switch, the route skeleton and the typed API client —
follows the approval, and 0.6 then holds `README.md`'s remaining checks and the full gate.

### Phase 0, slice 0.5, second half — the frontend shell itself

**Approved, then built.** The mocks above were approved as they stood, so the shell was written to
them: `frontend/src/app/tokens.css` (the mock's tokens as Tailwind's `@theme static`, with the light
theme under `[data-theme="light"]`), `fonts.css` (the self-hosted Figtree and its metric-matched
fallback), `index.css`, `theme.ts` and `public/theme-init.js`, `Logo.tsx`, `icons.tsx`, `states.tsx`,
`AppShell.tsx`, `routes.tsx`, `App.tsx`, `src/lib/api/client.ts`, `src/main.tsx` and `index.html`;
`frontend/public/logo.svg`; `pnpm-workspace.yaml` and `pnpm-lock.yaml`.

**What the shell does.** The rail and the header carry the five destinations and Settings, each marked
current by a shape as well as a colour (`SPD-R34`). The theme is a member's choice, then the device,
then dark (`SPD-R35`): a plain script applies it before the first frame, `theme.ts` follows the device
while no choice is stored, and `theme.test.ts` holds the two to the same storage key and the same
device question. An unknown path answers with the not-found state rather than a blank screen. A screen
that fails is caught by **its own** route's boundary, so the navigation survives it and the words name
which failure it was (`SPD-R27`) — a screen that broke is not an API that could not be reached. The
client turns every failure into one typed `ApiError` with a `kind` (`refused`, `unreachable`,
`unreadable`), so no screen has to see a raw `TypeError`.

**The failing run, before the shell worked.** `slice-0-5-red` did not get as far as testing: the gate
handed vitest repository-relative paths and vitest answered `No test files found`, so no frontend slice
could be gated at all. `slice-0-5-red2`, after that was fixed, failed for the right reason: five
`Failed to resolve import "./AppShell"` (and `./Logo`, `./theme`, `./client`) because the modules did
not exist.

**The gate, run and passed.** `slice-0-5-final3` and then the whole suite, `slice-0-5-all`:

```
/tmp/slice-0-5-all.status:  finished name=slice-0-5-all exit=0 seconds=20
log:  ruff check ... All checks passed!          ruff format --check ... 44 files already formatted
      mypy --strict ... Success: no issues found in 44 source files      pytest ... 143 passed in 10.81s
      vitest ... Test Files 4 passed (4), Tests 30 passed (30)
slice-0-5-final3:          TSC_EXIT=0
frontend-build:            ✓ built in 142ms  (dist/assets/index-*.css 13.02 kB, index-*.js 320.15 kB)
```

**Toolchain faults found and fixed, each of which had made a frontend slice impossible.**
1. `scripts/tool.sh frontend …` ran `uv sync` in the Node image, which answers `exec: uv: not found`;
   the sync is now per toolchain (uv for the backend, `pnpm install --frozen-lockfile` for the frontend).
2. `scripts/check-slice.sh` handed vitest repository-relative paths; it now strips the `frontend/`
   prefix exactly as the backend branch already did.
3. `frontend/pnpm-lock.yaml` and `pnpm-workspace.yaml` did not exist, and the second is copied by
   `docker/frontend.Dockerfile`; both are committed now, the lock file generated in the container.
4. `vitest` had `types: ["vitest/globals"]` in `tsconfig.json` but no `globals: true` in its own
   config, so every suite died on `describe is not defined`.
5. `tsconfig.json` set `baseUrl`, which TypeScript 7 has removed (`error TS5102`); the `@/*` paths work
   without it, and `vite/client` joined the types, which is what types a `*.css` import.
6. `index.css`'s Tailwind build failed with ``@theme` blocks must only contain custom properties or
   `@keyframes` `` because `color-scheme: dark` sat inside the block; it is a `:root` rule now.

**Test faults corrected, said out loud.** The theme-of-a-page test needed the device double to answer
`matches` freshly, as a real `MediaQueryList` does, and the AppShell test had two mistakes of mine: it
iterated `DESTINATIONS` (a record) instead of `NAV` (the list), and it expected the unreachable-API
wording for a *screen* that threw. That last one was a wrong expectation, not a wrong screen: the test
now asserts "This screen could not be shown" for a broken screen and keeps a second case for the API.
The client test handed two calls one `Response`, whose body can only be read once — over the network
each call gets its own.

**Where the token parity test lives, and why not in `vitest`.** The frontend version of it could not
work: a stylesheet imported in a test hands it no text, and `?raw` answers with an empty string (probed
directly: `LENGTH 0`). So the comparison — every colour the mock declares exists in the application
under its Tailwind name with the same value in both themes, no colour the mock does not have, the other
shared tokens equal, and `--spacing` equal to the mock's 4px step — is
`backend/tests/unit/test_tokens.py`, where Python reads both files as files. It is the same pattern
`test_headers.py` already uses to hold `docker/nginx.conf` against the headers the API sets in code.
That test was written after `tokens.css`, in the same slice, so it did not start red; its first run
failed on a wrong block heading (`:root` where the application says `@theme static`) and passes now.

**Decided here, and why.**
- **An error boundary per screen, not on the shell.** A boundary on the shell route replaces the whole
  shell, which is the opposite of the containment `SPD-R27` asks for; the test proves the navigation
  survives a screen that throws.
- **A `Suspense` boundary around the route content**, with `RouteLoading` as its fallback. Phase 0 has
  no screen that suspends, so the test proves the boundary with a route that does; the first real lazy
  screen arrives with phase 1.
- **No data provider yet.** Nothing fetches anything in phase 0, so `App.tsx` mounts the router alone
  and TanStack Query arrives with the first screen that needs it, rather than as unused wiring.
- **`process.env` is not read in `vite.config.ts`**, because that needs Node's types, which are not a
  dependency of this project; the development proxy target is written plainly instead.

**Known, and stated with the code.** The development proxy in `vite.config.ts` is unproven: no screen
fetches anything yet, and the API publishes no host port, so nothing exercises it until phase 1. The
frontend image has not been built (`docker/frontend.Dockerfile`), which belongs with phase 9's
operations tests; `pnpm build` runs in the container and passes.

### Phase 0, slice 0.6 — the mock toolchain, proven, and the full gate

**What 0.6 turned out to be.** The renders and the mocks' `README.md` were already in place from the
0.5 mock half, so this slice became the two things that were found while rendering and the one thing
the phase gate itself was missing: a phase that implements no spec could not pass it.

**The gate hole, and what was done about it.** The scenario-coverage step could be pointed at a list
of specs (`--only`) or at every spec, and Phase 0 is neither. The step now takes `--no-specs`, which
drops the coverage requirement and keeps every other check it makes: a test naming a scenario no spec
defines, a scenario mentioned but never defined, a gap in a spec's numbering, and a test that does not
run. `--no-specs` with `--only` is refused (exit 2), because they answer the same question twice, and
the same pair is refused inside `check-scenarios.sh` (exit 2). `PLAN.md` section 5 documents the flag,
including its own row in the phase table.

**The skip check was not checking anything.** `skipped_tests()` read `pytest --collect-only -q` for
`SKIPPED` and `XFAIL` lines. That run lists the tests it found and never evaluates the markers that
stop them, so it reported nothing however many tests were skipped — a check that could not fail, and
no test covered it because every checker test skipped the collection. Written as a test first, and
recorded as it failed:

```
slice-0-6-red7: 3 failed, 32 passed. One of the three:
    >  assert _check(specs, tests, frontend, "--no-specs", skips=True) == 1
    E  assert 0 == 1
    Captured stdout call: scenario coverage: no spec required; 2 scenario tests, no skipped test
```

The fixture tree held `@pytest.mark.skip` and the check called it clean. It is now
`not_running_tests()`, which reads the markers from the source: `pytest` marks in the backend, and
`it`/`test`/`describe` with `skip`/`todo`/`only` in the frontend. The three tests that came with it
(a skipped backend test, a focused and a skipped frontend test, and the real tree passing) go red on
the old code and green on the new, which is why the old function was deleted rather than left beside
the working one.

**The renderer, pinned.** `FIREFOX_IMAGE` was `:latest`; a moved release would have changed what an
approved mock shows with no line of ours changing. It is now the digest
`ghcr.io/browserless/firefox@sha256:6ce63246…c8c7f5` (browserless 2.64.4, Firefox build 1572), which
is the image the approved PNGs were rendered with. A test holds the reference to a digest, so a tag
cannot creep back in. Re-rendering the Phase 0 folder with it changed **no PNG**: `md5sum -c` over all
eighteen before and after reports every one `OK`.

**A relative folder is now accepted.** `render-mocks.sh` compared its argument against the repository
root, so `docs/mocks/phase-00-foundation` exited 2 as "outside the repository" while
`$ROOT/docs/mocks/phase-00-foundation` worked; its own header promises the renderer `--input ABS
--output ABS`. Folders are resolved to absolute paths first, and `render_fixture.py` now refuses a
relative `--input` or `--output` so the contract the script documents is the contract its double
holds to. The RED, recorded by reverting the fix for one run:

```
slice-0-6-red9: 1 failed, 34 passed
    E  render-fixture: --input must be absolute: ../tmp/pytest-of-unknown/pytest-0/.../sign-in.html
    E  assert 2 == 0
```

**The gate, run and passed.** `slice-0-6-green` (the slice gate over the two changed test files) and
then the whole phase gate, `scripts/check.sh --no-specs`, through the watcher:

```
/tmp/gate-phase0.status:  finished name=gate-phase0 exit=0 seconds=20
log:  ruff check ... All checks passed!     ruff format --check ... 44 files already formatted
      mypy --strict ... Success: no issues found in 44 source files     pytest ... 152 passed in 6.71s
      ops tests ... no docker_stack tests yet: backend/tests/docker_stack arrives with slice 9.5
      tsc --noEmit (clean)     vitest ... Test Files 4 passed (4), Tests 30 passed (30)
      docker compose config -q (clean)
      scenario coverage: no spec required; 0 scenario tests, no skipped test
GATE PASSED
slice-0-6-green: exit=0, 41 passed (test_scripts.py and test_tokens.py)
```

**Decided here, and why.**
- **A flag rather than an empty list.** `--only` with no codes stays a usage error (a test already
  held that), so the new mode is a separate flag with its own meaning, and the two together are
  refused rather than one silently winning.
- **Numbering gaps are now checked for every spec, always.** They are a property of the spec files,
  which are complete, not of the phase being gated, so cross-checking only the wanted specs was
  leaving the rest unwatched.
- **The renderer double got stricter, not looser.** It now enforces the absolute-path contract instead
  of accepting whatever it is handed. It refuses more than it did, and nothing it used to accept was a
  case the real renderer would have survived.

### Phase 1, slice 1.0 — the mocks, approved

**What was made.** `docs/mocks/phase-01-identity/`: seven pages covering every screen phase 1 builds —
setup, sign-in, members, the one-time links and the recovery command, the receiving side of a link,
profile and sessions, and the audit trail — each rendered by `render-mocks.sh` three ways (1440x900,
in the browser frame, and at 390x844), which is 21 PNGs, plus `identity.css` and a `README.md` that
lists each page against the requirement and scenario ids it answers to and the nine decisions to
approve. The pages load the approved phase 0 `tokens.css`, `sheet.css` and `logo.svg` rather than
copying them, so the design system has one source.

**No test of ours, and why that is not a hole.** The deliverable of this slice is images and prose, so
there is nothing executable to write first: the checks that ran are the slice gate over the scripts
and token tests, the renderer itself, and the review. The approval is this slice's gate.

**Four faults found by looking at the renders, not by a test.** Each was found because the capture was
read rather than assumed, which is the reason section 6 rule 2 has the mocks made before the code:
- **A flex box split a sentence.** `.field__error` is a flex row (glyph, then text), so a `<code>` in
  the middle of a sentence became a third flex item and the sentence scattered across the panel. The
  whole sentence is now one span.
- **The audit trail's last column was right-aligned.** The table's last column is right-aligned because
  a table of money ends in a figure; the audit trail ends in prose. It has a log modifier now, and the
  rule is written where the reason is.
- **The members screen ran past the fold.** Five member rows, the invitation panel and the pending
  invitation panel do not fit one 1440x900 capture together, so the reset requests moved under the
  member list, where they belong to the member being acted on.
- **A table was meant to scroll inside its panel.** `.table-scroll` was added with `min-width: 0` on
  the grid items, and the fourth fault was called fixed on the strength of the desktop capture alone.
  The phone capture said otherwise, and that is the correction below.

**Evidence.** Nine renders, each through the watcher, the last of them at the time:
render-phase1i:  finished name=render-phase1i exit=0 seconds=20      (all seven pages, three ways)
                 21 PNGs in docs/mocks/phase-01-identity, no leftover frame file
slice-1-0:       exit=0, 41 passed (test_scripts.py and test_tokens.py),
                 ruff clean, 44 files formatted, mypy --strict clean
```

**Approved, and what that settles.** The user approved the folder and all nine decisions on
2026-11-29, and the sheets are the UI's reference: where a mock and a spec differ, the spec wins and
the mock is corrected. Nothing in this folder changes without a review, because the UI slice is built
against it.

**Correction, 2026-11-29 — the phone claim was false.** The paragraph committed in `baadbcb` said the
phone capture showed a table scrolling inside its panel. It did not, and decision 9 was approved on
that description rather than on a capture.

What the four broken captures actually showed — `members`, `audit`, `sessions` and `links` at 390x844:
- the panel ran off the right edge with no border, clipping the Added column mid-character and putting
  every action button out of reach;
- the header's `Sam · Owner` pill was clipped with it;
- the sub-navigation broke *Profile & sessions* over three lines and drew a scrollbar under itself on
  the audit and sessions sheets;
- member rows were about 160px tall, because the cells wrapped instead of the panel scrolling.

The real cause was one level above where the first attempt looked. `sheet.css` had
`grid-template-columns: var(--rail-width) 1fr`, and a bare `1fr` track cannot be narrower than its
smallest content, so a wide table set the width of the whole column and the `min-width: 0` rules
inside it had nothing to constrain. The fix:
- `sheet.css`: the track is `var(--rail-width) minmax(0, 1fr)`, and `.main` carries `min-width: 0`;
- `identity.css`: `.subnav` wraps and its items never break mid-phrase, so no scrollbar is drawn;
  `.table-scroll table.identity-table` keeps its cells on one line, so the table holds its width and
  the panel scrolls; the audit trail's prose column wraps with a 14rem minimum;
- the `.main > *` rule that never fixed anything is gone.

**Evidence, and how it was checked.** Two renders, each through the watcher, against copies of the
approved PNGs taken from `baadbcb`:

```
render-phase0-fix:  exit=0, 18/18 PNGs byte-identical (cmp) — the approved phase 0 sheets are untouched
render-phase1-fix:  exit=0, 17/21 identical; the four that differ are exactly members/audit/sessions/
                    links at phone width, and no desktop capture moved
slice-1-0-fix:      exit=0, ruff clean, 44 files formatted, mypy --strict clean, 41 passed
```

All seven phone captures were then read, including `setup`, `sign-in` and `accept`, which the first
review never opened: the header, the sub-navigation and every panel now fit the screen.

**The reviewer's confirmation.** The user confirmed the corrected layout on 2026-11-29, so 1.0 is
ticked again and the folder stands as approved.

### Phase 1, before slice 1.1 — the deferral list in the gate

**Why it exists.** Planning 1.1 turned up four scenarios of `001` that no phase 1 slice can test:
`IDN-S12` (a Viewer creating a transaction), `IDN-S42` (the transactions a member recorded),
`IDN-S44` (another household's accounts and transactions) and `IDN-S45` (every write route for money
data). Each needs money data, which arrives in phase 2. Phase 1's gate is `scripts/check.sh --only IDN`
and it requires every scenario of `IDN` to be named by a test, so without something in the plan the
honest options were to write four tests that prove nothing, or to leave the gate red at the end of the
phase. Both are worse than saying which four, and who covers them.

**What was built, tests first.** `backend/tests/support/scenarios.py` now reads a deferral list from
`PLAN.md` section 5 — a scenario and the spec code that will cover it — and behaves as follows: a
deferred scenario is not required while that spec is outside the run, and *is* required the moment the
run includes it, so Phase 1's gate passes honestly and Phase 2's gate (`--only ACC IDN`) cannot drop it.
The list is read from the plan rather than passed as a flag, so there is one copy of it and no phase can
forget it. Three dishonesty cases fail the check: a deferral naming a scenario no spec defines, a
deferral pointing at a code no spec defines, and a deferral whose scenario already has a test.

**RED, recorded before the implementation.** Seven tests were added to
`backend/tests/unit/test_scripts.py` and run first:

```
red-deferral3  (slice gate)      exit=1 — ruff "All checks passed!", then mypy:
                                 test_scripts.py:313: Unexpected keyword argument "plan_path" for "main"
                                 test_scripts.py:558: no attribute "read_deferrals"
red-deferral-pytest              exit=1 — 17 failed, 24 passed
                                 TypeError: main() got an unexpected keyword argument 'plan_path'  ×12
                                 ImportError: cannot import name 'read_deferrals'                      ×1
```
The gate stops at mypy, so the tests' own failures were captured by running the file directly; the
failures are the missing argument and the missing function, not a broken test.

**Two faults the RED run found, both mine.**
- The fixture wrote the literal text `def test_SEC_S01_case()` into `test_scripts.py`, and the checker
  scans the real tree for tests named after scenarios, so it reported `SEC-S01 named by a test does not
  exist in any spec: backend/tests/unit/test_scripts.py`. The name is now built by joining its parts,
  as this file already did for the skipped-test fixture.
- `DEFERRAL_LINE_RE` demanded three letters for the covering code, so a mistyped covering code of four
  letters was dropped silently and the scenario became quietly unrequired — the exact failure the check
  exists to prevent. It now reads any token and lets the "matches no spec" check report it. Its own test
  caught this.

**GREEN.**

```
green-deferral4  (slice gate)    exit=0 — ruff "All checks passed!", "44 files already formatted",
                                 mypy "Success: no issues found in 44 source files", 41 passed in 10.36s
idn-coverage     (the real tree) exit=1 — 45 scenarios reported with no test, and IDN-S12/S42/S44/S45
                                 absent from that list: 49 − 4. The exit is expected on purpose; no
                                 phase 1 scenario test exists yet, and 1.4 to 1.9 write them.
```

**The slice mapping, corrected in the same pass.** `IDN-S12` was listed under 1.1 and 1.3, and
`IDN-S19` under 1.6 and 1.8. A check of the phase 1 checklist now reports 45 scenarios assigned, each
exactly once, and the only four unassigned are the four deferred ones. The corrected assignments:
- 1.3 setup takes `S05`–`S07`, because their scenario-named tests belong where "nothing is created" can
  be checked; 1.5 takes `S09`–`S11` and `S13` for the same reason, and `S46` moved to 1.9, where it is
  drawn; 1.8 keeps `S43` and `S47`–`S49` and gives up its duplicate `S19` and its phase 2 `S42`.

### Phase 1, slice 1.1 — the identity domain, tested by requirement

**What was made.** `backend/src/spendle/identity/domain/`: `credentials.py` (`IDN-R14`–`R16`),
`members.py` (`R06`–`R10`, `R22`, `R26`, `R50`), `links.py` (`R19`–`R21`, `R25`, `R27`, `R28`,
`R30`), `sessions.py` (`R38`, `R40`), `tokens.py` (`R20`, `R27`, `R38`) and `errors.py`. Plus the
layering checker that section 3 promised and no slice owned: `tests/support/layering.py` and
`tests/unit/test_layering.py`. The six test files hold 60 tests, named after their requirements.

**Why requirement-named tests and no scenario tests here.** Every scenario in this area ends in
"nothing is created" or "no record changes", and only a test with the database and the HTTP layer can
prove that. This slice holds the rules; the scenario-named tests are written where the whole scenario
can run, which is what the phase 1 checklist already assigns.

**The decisions, and why.**
- **Login names are ASCII.** `IDN-R14` says "letters" and does not say which; the user chose ASCII
  letters, so uniqueness without regard to case is a plain `lower()` and a name that only looks like
  another (a Cyrillic "a" in `sam`) cannot be created. The spec is unchanged; a test holds the
  look-alike refusal.
- **An email address is refused by its own rule first.** `sam@example.com` fails the character rule
  too, but `IDN-R15` names it, so the refusal names it: the email sentence, not the character one.
- **Passwords are kept composed (NFC) and measured in characters.** The same password typed on two
  keyboards is one password, and 128 characters are 128 characters however many bytes they take.
- **Token hashes are keyed with `SESSION_SECRET`**, passed in as bytes, so the domain holds no
  settings and a stolen row is not a token. `.env.example` describes that setting as signing the
  session cookie; that wording is corrected in 1.4, when the cookie arrives.
- **Links and sessions are half-open.** A link or session is live while `now < expires_at`, so the
  edge is the same sentence wherever it is tested, and a test holds each side of it.
- **The role refusal comes first** (`IDN-R50`), then the self rule (`IDN-R10`), then the last-Owner
  rule (`IDN-R07`). A test pins that order for a Member changing their own role.
- **`LinkRefused` takes no argument at all**, so `IDN-R24` is true by construction: expired, revoked,
  used, over-full and unknown all produce one sentence, and a test constructs it with a reason to
  prove it cannot carry one. The repository raises the same class for an unknown token in 1.2.
- **The last-Owner rule is unreachable through the rules above** — an actor must be an active Owner
  who is not the target, so a change cannot empty the household. It is still checked, and a property
  test walks every actor, target and role to prove no allowed change breaks `IDN-R07`.
- **`S105` is suppressed for one file, with its reason beside it** in `backend/pyproject.toml`: the
  rule reads `PASSWORD_…` in a constant's name as a credential, and the two constants it flags are
  sentences a member reads on a form.

**RED.** The first two runs failed on my own test files, not on the missing code — a list split by an
edit, and seven lint faults (two undefined names from a function body written twice, four long lines,
one unused import). Those were fixed, and the run that counts is the one below.

```
red-1-1d        (slice gate) exit=1 — ruff "All checks passed!", "52 files already formatted",
                              mypy: 10 errors, every one of them "Skipping analyzing
                              spendle.identity.domain....: module is installed, but missing library
                              stubs or py.typed marker", plus one unused type: ignore that becomes
                              needed once the class exists
red-1-1-pytest  (the tests)  exit=2 — 5 collection errors, each
                              ModuleNotFoundError: No module named 'spendle.identity'
                              (test_layering.py, the sixth file, collected and passed)
```

**GREEN.**

```
green-1-1   (slice gate) exit=1 — ruff: S105 (the false positive above) and one long docstring
green-1-1b  (slice gate) exit=1 — ruff, format and mypy clean; pytest 1 failed, 67 passed
green-1-1c  (slice gate) exit=0 — ruff "All checks passed!", "60 files already formatted",
                                 mypy "Success: no issues found in 60 source files",
                                 "68 passed in 0.07s"
```

**One test was wrong, and it was mine.** `test_IDN_R40_a_session_ends_thirty_days_after_it_was_created`
first made its "used every day" session with a single `touch` on day 29 — 29 idle days, refused by the
14-day idle limit long before the total lifetime mattered. The code was right; the expectation was
wrong. It now uses the session every ten days, and its docstring says what changed and why. No other
assertion was weakened, skipped or renumbered, and no test was deleted.

**Known, and stated with the code.**
- `IDN-R17` (Argon2id) is not here: `argon2-cffi` is a third-party library, so hashing and
  verification belong behind an application port in 1.2/1.3. The `password_hash` field is a string
  this slice never writes.
- `IDN-R35` (lockout) and `IDN-R31` (the reset-ask limit) are not rules here either; 1.4 and 1.7 own
  them, as the checklist already said.
- The refusal "A password cannot be your login name or display name." and "This session has ended.
  Sign in again." have no approved mock copy yet. Both are shown to the user with the 1.9 UI review.
- The layering checker enforces the four arrows section 3 states. It does not forbid `api` importing
  `adapters`, which `operations/api/app.py` already does: section 3 does not name that arrow.
- `IDN-S43`'s wording still reads contradictorily ("the only active Owner is `sam`", then "another
  Owner attempts to deactivate `sam`"). The rule covers it either way; the scenario was raised as a
  possible spec amendment when 1.8 wrote its test, and **that amendment was applied on 2026-11-29**
  (`docs/amendments/001-household-identity-S43.md`), so the scenario now names the refusal it means.

### Phase 1, slice 1.2 — the migration, the six tables, and the constraints that hold the rules

**What was made.** `backend/migrations/` (`env.py`, `script.py.mako`,
`versions/0001_household_and_identity.py`) with `backend/alembic.ini`; the six tables as
`backend/src/spendle/identity/adapters/tables.py`; the test-database harness of section 4
(`backend/tests/support/database.py` and the `database` fixture in `backend/tests/conftest.py`); and
`backend/tests/integration/identity/` — `test_schema.py` and `test_migration.py`, 48 tests named
after the requirements they hold.

**The constraints that make the two rules impossible to break.**
- **`IDN-R01` / `IDN-R04`, one household per instance:** a unique index over a constant expression
  (`uq_households_one_household`), so the database settles two setups racing rather than the
  application. The test opens two connections and commits both, and asserts that exactly one wins
  and one row exists.
- **`IDN-R14`, a login name unique without regard to case:** `login_key` is a *generated* column and
  the unique index is over `(household_id, login_key)`, so a row cannot disagree with its own name,
  and `Sam` cannot exist beside `sam`. The shape (3–64 of letters, digits, dot, dash, underscore) is
  a check beside it, and `IDN-R15` falls out of the same check because an email address carries a
  character the shape forbids.
- **`IDN-R07`, always one `ACTIVE` `OWNER`:** a deferred constraint trigger
  (`members_keep_an_active_owner`, calling `spendle_keep_an_active_owner`). Deferred to the commit is
  the whole point: the tests prove that demoting the last Owner, deactivating them, or emptying the
  household is refused *at commit*, while handing ownership over inside one transaction is allowed.
  A check that fired per row would refuse the demotion before the promotion had happened.

**The schema was corrected against the domain, and the tests caught it.** The first GREEN run failed
on three tests: the row signing in writes — `expires_at` thirty days out, `last_seen_at` now — was
refused by a check of my own making. The domain settles it: `has_ended` reads the idle half of
`IDN-R40` from `last_seen_at`, so idleness is not a property of a stored row, and only the 30-day
total is a cap the row carries. Aligning with `spendle.identity.domain.sessions` also meant
`last_seen_at` rather than `last_used_at`, a `csrf_hash` for the request token of `IDN-R41`, and the
`household_id` the domain's `Session` already holds for `IDN-R48`. From `links.py` the same pass
added an invitation's `accepted_at`, checked to agree with its state, and left a reset's
`created_by_member_id` nullable, because `IDN-R32`'s recovery command has no member behind it.

**A real fault in the harness, found by the whole suite.** `pytest-xdist` distributes *tests*, not
files, so four workers were inside one file at once and two of them ran `CREATE DATABASE` on the same
name: 44 errors under `-n auto`, which is how the gate runs it. A test file's database is now named
after the file *and* the worker.

**Decisions, and why.**
- **Clearing between tests is `TRUNCATE`, not `DELETE`.** A `DELETE` fires the row trigger of
  `IDN-R07` and would refuse to empty a household — including at the start of a test that wants an
  empty schema.
- **Alembic runs in a worker thread.** `migrations/env.py` calls `asyncio.run` for the asyncpg
  engine, which cannot be called from the loop a test is already inside.
- **Every constraint name in the revision is wrapped in `op.f(...)`.** Without it Alembic applied the
  naming convention of `tables.py` a second time and the database held
  `ck_sessions_ck_sessions_a_session_never_outlives_its_total_lifetime`, so one constraint had two
  names depending on whether the schema came from the revision or from the metadata.
- **A downgrade raises** (`OPS-R08`) instead of half-reversing, and a test holds both the refusal and
  the fact that the schema is untouched.
- **The revision is a frozen snapshot of literals** and the application reads `tables.py`. The tests
  write their rows through that metadata against a database the revision built, so drift between the
  two fails the suite instead of being discovered later.
- **`audit_events.kind` is free text.** `IDN-R51`'s list is the identity area's; the later areas
  append their own acts to the same trail, and a check would mean a revision per new act.

**RED.** The first two attempts failed on my own test files — eleven lint faults in `test_schema.py`
(a statement built from a string, four credential-shaped arguments, four long lines) and a formatting
pass — which were fixed before the run that counts.

```
red-1-2c        (slice gate) exit=1 — ruff "All checks passed!", "68 files already formatted",
                              mypy: 1 error, "Skipping analyzing spendle.identity.adapters: module is
                              installed, but missing library stubs or py.typed marker"
red-1-2-pytest  (the tests)  exit=2 — a collection error,
                              ModuleNotFoundError: No module named 'spendle.identity.adapters'
```

**GREEN.**

```
green-1-2    (slice gate) exit=1 — ruff and format clean, mypy clean; pytest: 3 failed, 44 passed
                               — the three were the session check above, corrected in the schema
green-1-2b   (slice gate) exit=0 — our first fully green slice gate over these files
green-1-2c   (slice gate) exit=0 — ruff "All checks passed!", "68 files already formatted",
                               mypy "Success: no issues found in 68 source files", "48 passed in 1.80s"
full-1-2b    (mypy)              mypy --strict src tests migrations: "Success: no issues found in
                               70 source files"
full-1-2b    (whole suite)       pytest -n auto -q: "230 passed, 44 errors" — the duplicate database
                               name of the harness, fixed there
full-1-2c    (whole suite)       pytest -n auto -q: "274 passed in 6.11s", exit=0, no warnings
```

**Known, and stated with the code.**
- `OPS-R09`'s schema probe is still Phase 9's, as the 0.5 note said. `alembic_version` now holds a
  revision for that probe to read.
- `OPS-R07` asks a migration to be recorded with the revision *and the time it was applied*;
  `alembic_version` holds the revision only. Phase 9.2 owns the rest of `OPS-R06`/`R07`; what this
  slice holds is the other half — applying the same revision twice changes nothing.
- Nothing yet creates the application's database role or its grants, so `audit_events` is as
  unchangeable as the routes make it (`IDN-R52`) and no more. That role is `OPS-R06`, in Phase 9.
- The trigger is bypassed by `SET session_replication_role = replica`, which needs superuser rights
  the application's role will not have.
- `IDN-R35`'s failed-attempt counters and `IDN-R31`'s reset requests have no table here: the plan's
  list for 1.2 names neither, so 1.4 and 1.7 add their own revisions.

**Next:** slice 1.3, setup — the repositories and the routes behind `IDN-S01` to `S07`, over the
schema this slice holds.

### Phase 1, slice 1.3 — setup: the gate, the two routes, and the first rows

**What was made.** The identity area's first three layers over the schema of 1.2: the household rule
(`identity/domain/households.py`, and `new_founder` in `domain/members.py`), the ports and the two use
cases (`application/ports.py`, `application/setup.py`, `application/instance.py`), the repositories and
the hasher (`adapters/`: `database.py`, `households.py`, `members.py`, `sessions.py`, `audit.py`,
`passwords.py`), and the HTTP layer (`api/`: `setup.py`, `gate.py`, `csrf.py`, `cookies.py`). Two
shared pieces: one translation of a refusal into a response (`operations/api/errors.py`, with
`SpendleError.as_body()`), and the composition root the entrypoint now is (`entrypoints/api.py` builds
the engines, the hasher and the routes, and `operations/api/app.py` takes a router and a middleware
rather than importing an area's api layer).
Tests: `tests/unit/identity/test_households.py`, the founder's rules in `test_members.py`, and
`tests/integration/identity/test_setup.py` — 39 tests, 15 of them named after `IDN-S01` to `S07`.

**`IDN-R01` is one gate, not a list of routes.** `identity/api/gate.py` sits in front of every route of
the application and asks the database one question before it hands a request on. Nothing else answers
while no household exists, including a route that does not exist yet — the test holds that a path which
is `setup_required` before setup is an honest 404 after it, which is how the gate's refusal is told
apart from a missing route. Once a household exists the gate stands aside, and setup's own two routes
refuse themselves, so `IDN-R01`'s "permanently" is two independent things rather than one.

**The three rows and the fourth line.** `IDN-R02`: the household, the Founder and the session are
written in one transaction, and the act is recorded in the same one (`IDN-R51`). Every refusal of
`IDN-R05` happens *before* the transaction opens, so "without creating anything" is not a promise about
a rollback — nothing was written to roll back. The atomicity itself is tested the only way it can be
without a double: a display name PostgreSQL refuses (a NUL character) fails the member's insert with
the household already in the transaction, and the test then reads all four tables and finds them
empty.

**`IDN-R04` is settled by the index and translated by the adapter.** The second setup to commit meets
`uq_households_one_household`; `adapters/households.py` turns that one refusal into `AlreadySetUp`, and
the route answers `setup_already_done`. The test submits two setups at once through two clients and
asserts that exactly one of each row exists.

**`IDN-R17` and `IDN-R38` are kept by what is *not* in the row.** The hasher is `argon2-cffi` at its own
defaults, so a member's password is an Argon2id hash with a salt of its own, and the test reads the
row back, splits the hash, and asserts a non-empty salt and that the plaintext appears in no column, no
response body and no log line. A session stores `token_hash` and `csrf_hash`, both HMAC-SHA256 of a
token under `SESSION_SECRET`; the test recomputes the hash from the cookie it was handed and finds it.

**One refusal, one shape, one status.** `SpendleError.as_body()` (shared) says how a refusal reads —
`code`, `message`, and the `field` a form must mark — and `operations/api/errors.py` is the only place
that decides a status: 422 for a value that cannot mean anything, 403 for a role or a request that may
not act, 404 for something that is not there, 409 for a state that refuses the act. That is what the
setup page of the mocks needs: decision 3 there draws refusals as field errors, and `IDN-S05` to `S07`
assert the field is named.

**Nothing of one area reaches into another.** `identity/api/setup.py` takes a default time zone as a
string rather than an `operations` `Settings`, and the gate and the error translator keep to their own
areas; the assembly happens in `entrypoints/api.py`, which the layering checker leaves alone because it
is the composition root. The `ast` test of `test_layering.py` passes over the whole tree with the new
modules in it.

**Decisions this slice makes that the spec does not settle, for the user to confirm or correct.**
1. **The setup submission carries a token.** `IDN-R41` is written for a session's per-session token,
   and setup is the only write there is before any session exists. Reading it as "any request that
   changes data" applies the rule here too, with the page serving its own token in a `SameSite=Lax`
   cookie and the submission bringing it back in `X-CSRF-Token`. Without it a page on another origin
   could perform the first run of an instance that is still open. If the reading is wrong, one check
   comes out of `csrf.py` and of the route.
2. **The health routes are not "other routes".** `IDN-R01` refuses every other page and API route; the
   gate lets `/healthz` and `/readyz` through, because they are the container's healthcheck and
   refusing them would leave an instance that cannot be reached to be set up. `OPS-R09` wants them
   answering, and the test holds that they do while nothing else does.
3. **`setup_required` is 409 and `setup_already_done` is 409.** Both are refusals of state rather than
   temporary failures, so a client shows "this instance is not set up" instead of retrying.
4. **`GET /api/setup` answers `open`, `currency`, `time_zone` and `csrf_token`.** The page needs a
   starting zone and the currency it may not change; `open` is there so the shell can ask the question
   it is really asking without reading a status code.
5. **The identity engine is poolless.** An asyncpg connection belongs to the loop that made it, and a
   test builds an application per test, each in a loop of its own; a pool would hand a connection
   across loops and fail like a database fault. One connection per transaction is the cost.
6. **The gate asks the database once per request, with no cache.** The answer changes exactly once in
   an instance's life, and a cached "not set up" that outlived it would send a signed-in household back
   to setup — the one failure worth a query to avoid.

**RED.** The first three attempts failed on my own files — 24 lines over the limit in the new modules
and tests, four `S106` findings for credential-shaped arguments, a formatting pass, and a stray
duplicate assertion — and every one was fixed before the run that counts.

```
red-1-3      (slice gate) exit=1 — ruff "All checks passed!", "71 files already formatted",
                            mypy: 4 errors, and they are exactly the missing pieces:
                            "Module spendle.identity.domain.members has no attribute new_founder",
                            "Module spendle.identity.domain.errors has no attribute
                            InvalidHouseholdName",
                            "Skipping analyzing spendle.identity.domain.households: module is
                            installed, but missing library stubs or py.typed marker",
                            "Unexpected keyword argument clock for build"
red-1-3-pytest (the tests) exit=1 — a collection error, ImportError: cannot import name
                            'InvalidHouseholdName' from 'spendle.identity.domain.errors'
```

**GREEN.**

```
green-1-3e   (slice gate) exit=1 — 1 failed, 38 passed: CrossSiteRefused reached no status in the
                            translation and answered 500 where the test wanted 403. The error kind
                            was wrong, not the check: UnsafeRequest now sits in shared/domain, where
                            every area with a write route meets it, and maps to 403
green-1-3f   (slice gate) exit=0 — ruff "All checks passed!", "86 files already formatted",
                            mypy "Success: no issues found in 86 source files", "39 passed in 1.24s"
full-1-3     (whole suite)      pytest -n auto -q: "304 passed in 7.36s", exit=0
scenarios-1-3                   exit=1 with 38 scenarios still untested — `IDN-S01` to `S07` are
                            covered, and the four deferred ones (S12, S42, S44, S45) are still absent
```

**Known, and stated with the code.**
- **Setup's cookie is not signed.** The check is a double submit and relies on `SameSite=Lax` plus the
  browser's refusal to send a cross-site cookie; nothing is stored to compare against, because there is
  no row yet. `csrf.py` says so, and the session tokens of 1.5 compare against their hashes instead.
- **`Argon2idHasher` only hashes, this slice.** `verify` arrives with sign-in (`IDN-R34`), where it can
  be tested against a real refusal; writing it now would be code with no test behind it.
- **The member's own time zone and deactivation instant are written null.** `IDN-R13` and `IDN-R44`
  own them, and `IDN-R48`'s viewer identity arrives in 1.5.
- **A database failure inside setup is a 500.** `IDN-R02`'s transaction is what leaves nothing behind,
  and that is what the test asserts; the status is the framework's, because a fault of that kind is
  something to read in the log rather than a refusal with a code.
- **No HTML.** This slice is the API. The setup page itself is `setup.html` of the approved mocks, and
  it is built in 1.9 with the rest of the screens.

**`IDN-R34` is one refusal, and it costs the same whoever it was about.** A login name that belongs to
nobody, a password that is wrong, a member who is deactivated and a locked attempt are one sentence
with one status. The first and third have no password to verify — so `PasswordHasher.verify_nobody`
verifies against a hash the hasher made, of a secret nobody typed, and the answer can only be no; the
`test_IDN_R34_the_three_refusals_take_about_the_same_time` test fixes the tolerance the requirement
leaves to the tests, and fails when a refusal short-circuits.

**Four decisions this slice makes that the spec does not settle, for the user to confirm or correct.**
**The user confirmed all four on 2026-11-29**, so they stand as the spec's reading until something
contradicts them.
1. **The lockout counters are a table of their own**, `sign_in_attempts`, added by revision `0002` —
   which is what slice 1.2's note said would happen: the plan's list for 1.2 named no counters, so
   1.4 adds its own revision. A failure keeps the login name *as typed* (which need not belong to
   anybody), the client address, and the instant; it names no member and holds no foreign key, because
   `S32`'s lockout is five failures on names nobody holds. Nothing is ever deleted: the window is what
   takes a row out of play.
2. **Sign-in carries no token of its own.** `IDN-R41` is written for a request that has a session's
   token to carry, and sign-in is the request that makes the session. There is also nothing for a page
   on another origin to win here: the instance holds one household, and a member can only be signed in
   as themselves. `IDN-R41` is enforced from the first route that has a session — sign-out, in this
   slice — and 1.5 extends it to every write. If the reading is wrong, the answer is a `GET` for the
   page's token and one more pre-session cookie, which is what setup has.
3. **An ended session is refused when it is used, and signing-out is how this slice uses one.** `S37`
   needs a route that uses a session and `S34` needs signing out twice to succeed, so the two are kept
   apart by what signing out does: the first call deletes the row, the second finds nothing and
   succeeds, while a session that ran out of time is still stored and is refused with `session_expired`
   (401). 1.5's viewer route becomes the second way to use one.
4. **A malformed login name is still a field refusal.** `IDN-R34`'s one message is for a name that is
   *unknown*; a name that is not a login name at all (`IDN-R14`) is a form mistake and keeps its field
   named, because it reveals nothing about anyone. `invalid_login_name` (422) and `sign_in_refused`
   (401) are therefore two answers to two different questions.

**RED.** The first attempts failed on my own test files — 20 long lines, one `S106` finding for a
token-shaped argument, and a formatting pass — and every one was fixed before the run that counts.

```
red-1-4      (slice gate) exit=1 — ruff: 20 E501 findings, all in the three new test files
red-1-4c     (slice gate) exit=1 — ruff clean, "2 files would be reformatted"
red-1-4d     (slice gate) exit=1 — ruff "All checks passed!", "88 files already formatted",
                            mypy: 5 errors, and they are exactly the missing pieces:
                            "Skipping analyzing spendle.identity.domain.sign_in: module is installed,
                            but missing library stubs or py.typed marker", three of
                            "Module has no attribute sign_in_attempts", and
                            "Returning Any from function declared to return bool"
red-1-4-pytest (the tests)  exit=2 — two collection errors: ModuleNotFoundError: No module named
                            'spendle.identity.domain.sign_in', and AttributeError: module
                            'spendle.identity.adapters.tables' has no attribute 'sign_in_attempts'
```

**GREEN.**

```
green-1-4    (slice gate) exit=1 — 1 failed, 71 passed: test_IDN_R36_signing_out_without_a_session...
                            asserted 204 and got 409, because that test never set the instance up and
                            the gate of `IDN-R01` refused it. The test was wrong, not the code
green-1-4b   (slice gate) exit=0 — ruff "All checks passed!", "97 files already formatted",
                            mypy "Success: no issues found in 97 source files", "72 passed in 4.83s"
full-1-4     (whole suite)      pytest -n auto -q: "328 passed in 6.51s", exit=0
scenarios-1-4                   exit=1 with 31 scenarios still untested, down from 38: `IDN-S30` to
                            `S37` are now covered, and every scenario this slice owns is among them
```

**Known, and stated with the code.**
- **`IDN-R35`'s counters grow without bound.** Five rows per lockout per name or address keeps the
  table small in any real household, and nothing prunes it; a retention job is a later phase's, and
  the two indexes are what keep the counting query cheap if it is ever needed.
- **A locked attempt writes no failure and no record.** A second lockout for the same name after the
  window passes writes another, so the trail can hold two lockouts for one name; that is honest, and
  it is what `IDN-R51` asks for.
- **`Argon2idHasher.verify` answers no for a mismatch and raises for a value that is not a hash.**
  The column refuses anything but an `$argon2id$` hash (`IDN-R17`), so such a value is a fault to
  read in the log rather than a password to reject; a test does not cover it because nothing can
  store one.
- **A session that has ended is never deleted.** `IDN-R40` makes it useless from the moment it ends,
  and the refusal says so; sweeping stale rows is a later phase's, and the sign-out of this slice is
  what removes a row a member ends on purpose.
- **`S36` (the cookie's flags) is still 1.5's.** The session cookie sign-in sets is the same one
  setup sets, built by the same `api/cookies.py`, and the plan puts the test for it with the rest of
  the session rules.
- **No HTML.** This slice is the API. The sign-in page is `sign-in.html` of the approved mocks, and
  it is built in 1.9 with the rest of the screens.

**Next:** slice 1.5, sessions, roles and the viewer identity — `IDN-S09` to `S11`, `S13`, `S36`,
`S38` to `S41`, and `S08` from 1.2 — which extends `IDN-R41` to every write and adds the route that
reads a session as a viewer.

### Phase 1, slice 1.4 — sign-in, the lockout around it, and sign-out

**What was made.** The identity area's second row of use cases over the same household, and the
seventh table they needed. `identity/domain/sign_in.py` holds the one piece of arithmetic in this
phase (`IDN-R35`); `application/sign_in.py` and `application/sign_out.py` are the two use cases, with
`application/signed_in.py` carrying the record both signing-in routes answer with; the repositories
are `adapters/sign_in_attempts.py` plus a read-back method each on `households.py`, `members.py` and
`sessions.py`; the edge is `api/sign_in.py`, `api/sign_out.py`, `api/facts.py` (the two response
shapes setup and sign-in share) and `api/client.py`; the schema is `0002_sign_in_attempts.py`. The
tests are `tests/unit/identity/test_sign_in.py` and `tests/integration/identity/test_sign_in.py`,
with `test_schema.py` and `test_migration.py` grown to hold the new table and the new head.

**`IDN-R35` is arithmetic, so it is tested as arithmetic.** Five failures for one login name inside
fifteen minutes lock that name; five from one client address lock that address; either lock clears on
its own fifteen minutes after the fifth failure. `locks_the_login_name`, `locks_the_address` and
`is_locked` are pure functions over the failures a request's own name and address are part of, so the
window is tested at its boundary — a failure exactly fifteen minutes old has left it — without a
database or a clock, and the routes are tested separately with both.

**The fifth failure is the one that locks, and a locked attempt is not a sixth.** A locked attempt is
refused before anything is written; written down, it would move the window forward every time and the
lock could never clear.

**A failure is committed before its refusal is raised.** `IDN-R35` counts the failure and `IDN-R51`
records it, so the refusal is raised *after* the transaction commits: raising through the block would
roll the attempt back and no fifth failure would ever arrive. It is the opposite of setup's
`IDN-R05`, where a refusal must leave nothing behind — and both are the rule that applies there.

### Phase 1, slice 1.5 — sessions, roles and the viewer identity

**RED, recorded before the implementation.** Four runs, in the order they happened, through the
watcher:

```
red-1-5a      (slice gate) exit=1 — ruff 30 findings, all in the files this slice wrote: 27 lines
                            over 100 columns, two unused `Iterator` imports and one unused
                            unpacked variable. All of them mine, all fixed before the run that counts.
red-1-5b      (slice gate) exit=1 — ruff "All checks passed!", "101 files already formatted", then
                            mypy --strict:
                            tests/unit/identity/test_profiles.py:15: error: Module
                              "spendle.identity.domain.members" has no attribute "check_time_zone"
                            tests/unit/identity/test_profiles.py:15: error: … no attribute
                              "display_time_zone"                                            [attr-defined]
red-1-5-pytest             exit=2 — pytest, the three files: ImportError: cannot import name
                            'check_time_zone' from 'spendle.identity.domain.members'; the gate stops
                            at mypy, so this is the tests' own failing output.
red-1-5-routes             exit=1 — the two integration files alone: 7 errors and 6 failed, 1 passed.
                            The errors were my own fault, not the code's: an `alex` fixture wrote a
                            second member before the household it belongs to existed. It is now a
                            helper called after setup.
red-1-5c      (the routes) exit=1 — 13 failed, 1 passed, and every failure is `assert 404 == 200`,
                            `404 == 204` or `404 == 422`: the routes this slice writes do not exist
                            yet. The one that passes is `IDN-S36`, the cookie's flags, which 1.4's
                            `api/cookies.py` already sets — the plan left that scenario here, and the
                            test says so rather than pretending it is new.
```


**What was made.** The identity area's third row of use cases, and the first route that reads a
session as a viewer. In `domain/members.py` the two pure rules of a member's own zone (`IDN-R13`,
`IDN-R48`) and in `domain/errors.py` five refusals (`member_not_found`, `session_not_found`,
`current_session`, `already_deactivated`, `invalid_current_password`). The ports grew by ten methods —
`Members` six, `Sessions` three, `Households` one — and the repositories their implementations. The
use cases are `application/who_is_asking.py` (the viewer identity of `IDN-R48`, the session rules of
`IDN-R40`, `IDN-R42` and the token of `IDN-R41` in one place), `application/members.py` (the list, a
role change, a deactivation), `application/profile.py`, `application/password_change.py`,
`application/own_sessions.py` and `application/household_settings.py`. The edge is `api/asking.py`
(where a request becomes an `Asking`), `api/me.py`, `api/members.py`, `api/household.py` and the
session shape in `api/facts.py`; `CSRF_HEADER` moved into `api/csrf.py`, because three modules now
name it and two copies of a header's name is two chances to spell it differently. No migration: the
schema of 1.2 already holds a member's zone and a session's last-seen instant, which is the whole of
what this slice needed to write.

**The guard is one place, so no route enforces `IDN-R41` differently from its neighbour.**
`WhoIsAsking` is called by every route that needs to know who is asking, with `writes=True` for every
request that changes data. It refuses, in this order: no session or an unknown token; a session past
`IDN-R40`; a session whose member is deactivated (`IDN-R42`); and then, for a write, the missing or
wrong per-session token (`IDN-R41`) — all before any use case runs, and all inside the transaction, so
a refused request records nothing. A use that gets through moves the last-seen instant and never the
total lifetime (`IDN-R40`), which is now tested for real: `test_IDN_R40_…` reads the row, advances the
clock, reads again, and then ages the session past thirty days.

**A member's own zone is not a field of `Member`.** `IDN-R06` lists a member's facts and a display
zone is not among them, and 1.1's `test_IDN_R06_a_member_holds_the_facts_the_spec_names` holds that
record to the list. So `Member` is unchanged and the zone is read and written on its own —
`own_time_zone`, `set_profile` — and resolved against the household's by `display_time_zone` where the
viewer is built. The cost is one extra read per request, which a household instance does not notice;
the gain is that a record the spec fixes stays fixed.

**What a route answers, and what it refuses.** `GET /api/members` is the member list (`IDN-S08`,
`IDN-R47`); `PATCH /api/members/{id}/role` is `IDN-R09`; `POST /api/members/{id}/deactivate` is
`IDN-R44`; `GET` and `PATCH /api/me` are `IDN-R48` and `IDN-R13`; `POST /api/me/password` is
`IDN-R18`; `GET /api/me/sessions`, `DELETE /api/me/sessions/{id}` and `DELETE /api/me/sessions` are
`IDN-R43`; and `PATCH /api/household` is `IDN-R11`. A role that may not act is refused with `403` and
the role named (`IDN-R50`), a member id that names nobody is `404 member_not_found`, a session id that
is not one of the member's own is `404 session_not_found`, a self change is `409 self_change`, and a
request with no usable identity is `401 session_expired`.

**The decisions this slice makes that the spec does not settle, for the user to confirm or correct.**
**The user confirmed all eight on 2026-11-29**, so they stand as the spec's reading until something
contradicts them.

1. **The member list is an active Owner's screen.** `IDN-R11` keeps membership and roles with the
   Owner, and who is in the household is not shared money data, so a MEMBER or a VIEWER reading the
   list is refused by role. If a member should see their household, that is one check to move.
2. **The refusal by role comes before the self rule.** `IDN-R50` says a role that may not perform an
   act is refused "before any other check", so a MEMBER asking to change their own role is refused as
   a MEMBER (`403 forbidden`), and the self refusal of `IDN-R10` is what an Owner meets (`409
   self_change`, `IDN-S10`). One test of mine asserted the other way round, and the RED run found it.
3. **Deactivation is this slice's, reactivation is 1.8's.** `IDN-S39` is about a member whose sessions
   are gone and whose next request is refused, and no such test can be written without the route, so
   `IDN-R44` is here and `IDN-R46` stays where the plan put it. A member who is already deactivated is
   refused (`409 already_deactivated`) rather than deactivated twice, so the instant they stopped
   being able to sign in is the one that stands.
4. **`PATCH /api/household` exists now, without a screen.** `IDN-S11` names a household setting as the
   third act a MEMBER is refused for, and the settings screen is phase 9's (the approved mock sheet
   draws it beside backup and instance settings). The route takes a name and a time zone and no
   currency, because `IDN-R03` fixes it.
5. **Ending the session you are using is refused, and signing out is how it ends.** `IDN-R43` lets a
   member end any of their sessions, and decision 7 of the approved mock sheet draws the current one
   as "You are here" with no control for it, so `DELETE /api/me/sessions/{id}` answers `409
   current_session` for the session making the request.
6. **A wrong current password is a field refusal.** `IDN-R18` requires the current password, and a
   member who mistypes it is a form mistake rather than a request without an identity, so it is `422
   invalid_current_password` naming the field, as setup's two name rules are.
7. **`PATCH /api/me` carries the profile in full.** Both the display name and the zone are in the
   body, and a zone of `null` is the value that means "wherever the household is". A partial update
   would need a way to say "leave it alone" that `null` cannot carry.
8. **A role change to the role a member already holds is accepted and recorded.** `IDN-R09` does not
   settle it, and the audit record's `from` and `to` make the no-op visible rather than hiding it.




**GREEN, and what the runs found.**

```
green-1-5        (slice gate) exit=1 — 2 lines over 100 columns, both mine
green-1-5b       (slice gate) exit=1 — 3 failed, 15 passed, and every failure was a fault in my own
                            tests: the session list held setup's own session because the helper
                            dropped the cookie instead of ending the session; a "nothing changed"
                            comparison read the members before setup made the Founder; and `IDN-S13`
                            expected the self refusal where `IDN-R50` gives the role one. All three
                            are fixed, and the helper now signs setup's own session out.
green-1-5c       (slice gate) exit=1 — the three long lines those fixes added
green-1-5d       (slice gate) exit=0 — ruff "All checks passed!", "111 files already formatted",
                            mypy "Success: no issues found in 111 source files", "18 passed in 3.83s"
full-1-5         (whole suite)   exit=1 — 1 failed, 345 passed: 1.3's `test_IDN_S01` asserted that
                            `GET /api/household` is a 404 once the instance is set up, "because no
                            members route exists yet". It does now, both of them, so that test now
                            asserts what the two new routes answer: the member list of the client
                            signed in by setup is a 200 holding one member, a read of the write-only
                            household route is a 405, and an unknown path is still a 404.
full-1-5c        (whole suite)   exit=0 — "346 passed in 6.50s"
scenarios-1-5                    exit=1 with 21 scenarios still untested, down from 31: every
                            scenario this slice owns is covered (`S08` to `S11`, `S13`, `S36`,
                            `S38` to `S41`), and the 21 that remain belong to 1.6 to 1.9
```

**Two tests were edited, and one was written after its code.**
- **1.3's `test_IDN_S01`** now asserts what the two routes 1.5 added answer, for the reason above.
  Nothing was weakened: the paths are still checked for the gate's 409 before setup, and after setup
  three routes are checked rather than one.
- **Three faults in this slice's own tests** were found by the RED and GREEN runs — the session count
  in `S40`, the "nothing changed" comparison in `R09`, and the 403-versus-409 expectation in `S13` —
  and each was the expectation being wrong rather than the code, as described above.
- **`test_IDN_R44_deactivating_a_member_who_is_already_deactivated_is_refused` was written after its
  code**, because the decision to refuse rather than repeat came up while implementing (decision 3).
  It is reported as what it is rather than dressed up as a RED run.

**Known, and stated with the code.**
- **The per-session token of `IDN-R41` is handed out once.** It arrives in the setup and sign-in
  bodies, and only its hash is stored (`IDN-R38`), so a page reloaded in the same browser cannot ask
  for it again; the frontend of 1.9 has to keep it in memory for the life of the page, and a reload
  means signing in again. If that is too strict for the UI, the answer is a second token in a readable
  cookie, and it is a change to `api/cookies.py` rather than to a rule.
- **`IDN-R43`'s list is not paginated.** A member's sessions are few by nature, nothing in the spec
  asks for a page, and `shared/domain/pagination.py` is there when something does.
- **An ended session is deleted, and nothing records that it ended.** `IDN-R40`'s sessions are refused
  while stored, `IDN-R36` and `IDN-R43` delete the row, and `IDN-R44` deletes every row of the member.
  A later "was this session ended or simply abandoned" question would need a column that does not
  exist, and nothing in this phase asks it.
- **The guard reads the member twice** — the row, then their own zone — because the zone is not a
  field of the record the domain keeps. One query per request is the cost of that decision.
- **A role change on a deactivated member is allowed.** `IDN-R09` speaks of the acting Owner's state,
  and a deactivated member is listed with their role (`IDN-R47`); the change cannot break `IDN-R07`,
  because the count that rule checks is of active members.

**Next:** slice 1.6, invites — `IDN-S15` to `S22` and `S14` from 1.2: the 26th member is refused.
`S11`'s invitation clause is asserted there, where the route that creates an invitation exists.


### Phase 1, slice 1.6 — invitations: creating one, following one, and the member it makes

**What was made.** The identity area's fourth row of use cases, and the first routes that answer to
somebody with no session at all. Two use-case modules: `application/invitations.py`
(`CreateInvitation`, `ReadInvitations`, `RevokeInvitation`, and the `InvitationLink` record that
carries the one showing of a token) and `application/acceptance.py` (`ReadInvitationLink`,
`AcceptInvitation`). Two routers: `api/invites.py` for the Owner's three acts — `POST /api/invites`,
`GET /api/invites`, `POST /api/invites/{id}/revoke` — and `api/invite_links.py` for the two the link's
address offers, `GET /api/invite-links/{token}` and `POST /api/invite-links/{token}/accept`. The ports
grew a sixth repository, `Invitations`, with six methods, and `adapters/invitations.py` implements it.
The domain grew one function, `new_invitation_member` (`IDN-R23`, `IDN-R26`), and two refusals,
`InviteNotFound` and a `LinkRefused` that is now a kind of `NotFound` so that a dead link has a status
at all (decision 2). No migration: `invites` has been in the schema since 1.2, with the two check
constraints that make an Owner invitation and an acceptance without a time impossible to store.

**Three things that were one and are now one place each.** The session that signing in produces was
written three times by this slice's end — setup's, sign-in's, and the acceptance's — so it is now
`start_session` in `application/signed_in.py`: one place that makes the two tokens, writes only their
hashes (`IDN-R38`) and records the act that made them (`IDN-R51`). The response shape sign-in answers
with was defined in `api/sign_in.py` and needed again by the acceptance, so it is now `SignedInFacts`
in `api/facts.py` — one shape for one thing. Both are behaviour-preserving refactors of slices 1.3
and 1.4, and their tests are unchanged and green.

**The four refusals of a link are one answer, and it has a status.** `IDN-R24` wants an unknown token,
an expired one, a revoked one and an already used one to be indistinguishable, in body, status and
headers, and `IDN-S20` asserts all three. `LinkRefused` took no argument already, so the sentence was
identical; what it did not have was a status, because a bare `SpendleError` translates as a 500. It is
now a kind of `NotFound`, which is what the API layer's taxonomy calls a thing the household cannot be
asked for, and both the page and the submission answer `404 link_refused`. The refusal is raised in
the use case before anything is written, so a refused link changes nothing, not even the row of the
invitation it belonged to.

**An invitation's state is written by an act, and `EXPIRED` is read from the clock.** 1.1 settled that
`invitation_state` answers `EXPIRED` for a pending invitation that has reached its seven days, and
this slice keeps that reading rather than writing a new state on somebody's refused request: an
expired invitation keeps its `PENDING` row, its link is refused, and it counts for nothing against
`IDN-R22`'s fifty, which is why the limit counts a list rather than reading a column; `IDN-S21`
asserts that a fifty-first invitation is refused, that an expired one frees a slot, and that a revoked
one does too.

**What this slice decides that the spec does not settle, for the user to confirm or correct.**
**The user confirmed all nine on 2026-11-29**, so they stand as the spec's reading until something
contradicts them.

1. **An invitation is an Owner's act, and so is the list of them.** `IDN-R11` keeps membership and
   household settings with the Owner; who may join is membership, so a MEMBER is refused by role for
   both creating one and reading them (`IDN-R50`). `IDN-S11`'s invitation clause is asserted here.
2. **A refused link is a `404`.** The four causes `IDN-R24` folds together get the status the taxonomy
   gives a thing that cannot be asked for; the alternatives were a route that answers 500, which
   `SPD-R27` exists to prevent, or a second vocabulary for one sentence.
3. **Acceptance carries no per-session token.** `IDN-R41` is about a write made with an identity
   already signed in; this request is the one that makes the identity, and an accepting browser has
   none. It is the reading 1.4 recorded for sign-in, and it applies for the same reason: there is
   nothing for a page on another origin to win, because the visitor typed the password themselves.
4. **A role or a name that cannot be used is a form refusal, not a link refusal.** A login name
   already in the household is `422 invalid_login_name` naming the field (`IDN-R14`), and the form's
   other faults are setup's own refusals: this is a mistake to correct, not a link to hide behind. A
   full household, an expired link, a revoked one and a used one stay the generic refusal (`IDN-R25`).
5. **An invitation's token is what the answer carries, and the link's URL shape is the frontend's.**
   `POST /api/invites` answers `{invitation, token}` and nothing else; composing the address the Owner
   copies (`/accept?token=…`) is 1.9's, where the accept page exists. `links.html` draws the copied
   link, and the shape of that string is the page's own business.
6. **Acceptance records `invitation_accepted`, not a second sign-in.** `IDN-R51` lists the acts
   separately, and a member who arrived by link did not sign in; the session the acceptance makes is
   part of the acceptance, whose record names the member it created.
7. **Revoking an invitation that is not pending is a `409`, and one that is not there is a `404`.**
   The first is the state refusing the act (`Conflict`), the second is an id naming nobody
   (`InviteNotFound`), the same split slices 1.5 uses for a session and a member.
8. **An invitation that carried `OWNER` would be refused by the domain too.** `check_invitation_role`
   is called where the member is made (`new_invitation_member`) as well as where the invitation is
   (`IDN-R26`), and the schema refuses such a row besides; the check cannot fire through a route, and
   the note says so rather than pretending a test covers it.
9. **The token stays in the link's path, so the access log records it.** `GET` and `POST` at
   `/api/invite-links/{token}` put a bearer credential in the request line, and uvicorn's access log is
   on by default. The alternatives are a header (`GET /api/invite-links` with `X-Invite-Token`) or no
   access log at all, and each changes what an operator sees, so it is asked rather than chosen.

**GREEN, and what the runs found.**

```
red-1-6a         (slice gate) exit=1 — 29 findings, all in the tests this slice wrote: 21 lines over
                            100 columns, an unused import, two in a test an insert had split in
                            half, and four S106s for literal token and hash arguments
red-1-6b         (slice gate) exit=1 — ruff clean, and two files ruff would reformat
red-1-6c         (slice gate) exit=1 — ruff and format clean; mypy names exactly what does not
                            exist yet: `Module "spendle.identity.domain.members" has no attribute
                            "new_invitation_member"` [attr-defined]
red-1-6-pytest   (the new tests) exit=2 — ImportError: cannot import name 'new_invitation_member'
red-1-6d         (the new tests) exit=1 — "15 failed, 21 passed in 5.05s": the domain function exists
                            by then, and every integration test fails as `assert 404 == 201` with
                            `POST /api/invites "HTTP/1.1 404 Not Found"`, which is the routes of this
                            slice not existing; the 21 that pass are the earlier unit tests plus the
                            three domain tests this slice added
green-1-6a..d    (slice gate) exit=1 — 14 findings, then 2, then 1, then 4 files ruff would
                            reformat: all of them mine, all in the code this slice wrote
green-1-6e       (slice gate) exit=1 — "2 failed, 34 passed": both were my own expectations, one that
                            no sign-in was in the trail when the Owner's own sign-in is, one that
                            read the trail before the member it signs in had signed in
green-1-6f       (slice gate) exit=0 — ruff "All checks passed!", "118 files already formatted",
                            mypy "Success: no issues found in 118 source files", "36 passed in 6.02s"
full-1-6         (whole gate)  exit=1 — the format check over `.` found
                            `migrations/versions/0002_sign_in_attempts.py` unformatted: slice 1.4's
                            file, which no slice gate ever sees, because a slice gate formats `src`
                            and `tests` and the whole gate formats everything
full-1-6b        (whole gate)  exit=1 — ruff, format (121 files), mypy (121 files), pytest "367
                            passed in 6.90s", the ops tests, tsc, vitest "30 passed (30)" and the
                            Compose check all passed; the only failure is the last step, scenario
                            coverage, which this gate runs without a prefix and which cannot pass
                            until 1.9
scenarios-1-6                 exit=1 with 12 identity scenarios untested, down from 21: every
                            scenario this slice owns is covered (`S14` to `S22`), and what remains is
                            1.7's (`S23` to `S29`) and 1.8's and 1.9's (`S43`, `S46` to `S49`)
```

**One test was edited after a RED run, and it was mine.** `green-1-6e`'s two failures were both
expectations in the tests this slice wrote, not faults in the code: `IDN-S16` asserted that no sign-in
was in the trail, when of course the Owner's own sign-in is, so it now asserts that the acceptance is
recorded as itself and that the only sign-in belongs to the Owner; and `IDN-S11` read the trail before
the MEMBER it signs in had signed in, so the comparison now starts inside that sign-in. Both are
described here rather than quietly fixed. One file of slice 1.4 was reformatted by the whole gate's
own format check, which is the finding above and not a change of behaviour.

**Known, and stated with the code.**

- **The token travels in the path, so a request log records it** — decision 9 above, with the two ways
  out of it.
- **`GET /api/invites` is not paginated and returns every invitation ever made.** `IDN-R22` bounds the
  *pending* ones at fifty, and nothing bounds the accepted and revoked ones, so this list grows with
  the household's lifetime. The members screen wants the pending ones; a filter is the frontend's to
  ask for, and `shared/domain/pagination.py` is there when it does.
- **The Owner's screen and the stranger's page share one token-hashing secret.** Invitation tokens are
  hashed with the session secret (`IDN-R20`), which is the instance's, and nothing separates the two
  namespaces; the hash is keyed, so the table alone opens nothing.
- **An accepted invitation keeps its row and its `token_hash`.** It is the evidence of what happened,
  nothing can use it again (`IDN-R24`), and a household that invites for years accumulates rows.
- **The two capacity checks count list reads.** `check_member_capacity` and
  `check_invitation_capacity` take numbers, and both come from `all_in` here, because the alternative
  was two count queries and a second place where "pending" is defined.

**Next:** slice 1.7, resets and Owner recovery — `IDN-S23` to `S29`, which is `IDN-R27` to `IDN-R33`:
the one-hour reset link, the pending requests an Owner sees, the ask limit of three an hour, and the
command-line recovery that works while no Owner can sign in.

### Phase 1, slice 1.7 — resets: the ask, the request, the link, and the way back in

**What was made.** The identity area's fifth row of use cases, and the only act in it that is not a
route. Two use-case modules — `application/resets.py` (`CreateResetLink`, `ReadResetRequests`,
`FulfilResetRequest`, `AskForReset`, `ReadResetLink`, `SetPasswordFromReset`) and
`application/recovery.py` (`RecoverOwner`) — one adapter, `adapters/resets.py`, over the eighth and
ninth tables, which `migrations/versions/0003_reset_asks.py` adds; two routers, `api/resets.py` for
the Owner's three acts and the ask, and `api/reset_links.py` for the two the link's address offers;
and the command line's first command, `entrypoints/cli.py`'s `recover`, wired to the console script
`spendle` in `pyproject.toml`, so a container runs it as the approved `links.html` draws it:
`docker compose exec api spendle recover sam`.

The ports grew a seventh repository, `Resets`, with ten methods and `SqlRepositories` names it;
`domain/links.py` grew the ask and the request beside the link it already held; and
`domain/credentials.py` grew `compared_name`, which is `IDN-R14`'s comparison without the judgement of
whether what it was given is a login name at all — the ask needs exactly that. The `resets` table itself
needed nothing: 1.2 gave it a nullable `created_by_member_id` for this command, and said so at the time.

**An ask and a request are two records, and the schema says why.** `IDN-R31` limits asks per client
address and shows an Owner the requests, and one table cannot do both. The limit counts every ask from
an address, including asks about login names nobody holds, or a fourth ask for a name that does not
exist would be answered differently from a fourth ask for one that does — which is the one thing the
identical answer must never reveal. So `reset_asks` names an address, an instant and nothing else,
exactly as `sign_in_attempts` names no member for `IDN-R35`; and `reset_requests` names the member,
because the Owner's screen shows which member asked and when. One pending request per member is a
partial unique index over `fulfilled_at IS NULL`, so the "one ask per member" the screen promises is a
state the database refuses to reach rather than a rule a use case remembers.

**Two refusals, and the reason for each.** A refused ask writes *nothing at all*, the way a locked
sign-in attempt writes nothing: were the fourth ask recorded, the window would move forward with every
attempt and it would never clear. And the link is read *before* the form is judged, because the
password's own rule (`IDN-R16`) needs the member behind the link, so a dead link answers `404
link_refused` whatever was sent with it — which is what `IDN-S25` asks for. That is the one place this
slice differs from 1.6's acceptance of an invitation, where the form is checked first.

**One command, and why it is not a route.** `IDN-R33` asks the recovery to work with neither a session
nor a password. No route can do that without being an unauthenticated way into any household, so the
command is a console script instead: `entrypoints/cli.py` reads the same settings the API process does,
builds its own engine, calls the same application layer, and prints what an operator copies. The
dispatcher is `argparse` with one subcommand, and `Parser.error` raises rather than exits, so `main`
answers `REFUSED_USAGE` the way `entrypoints/api.main` answers a bad setting (`OPS-R02`) instead of a
`SystemExit` no test can drive.

**What this slice decides that the spec does not settle, for the user to confirm or correct.**

1. **A link for a member is `POST /api/members/{id}/reset-link`**, an active Owner's act (`IDN-R11`,
   `IDN-R27`), refused by role for a `MEMBER` like every other membership act (`IDN-R50`); an id that
   names no member of this household is `404 member_not_found`.
2. **The ask answers one sentence with one status, always.** `POST /api/reset-asks` answers
   `{"status": "asked", "message": …}` with `200` whether the login name exists, whether a request was
   written, whether one was already pending, and whether the ask was refused by the limit. The words
   are the approved `sign-in.html`'s, word for word.
3. **Only an active member's ask becomes a request.** A login name nobody holds writes an ask and no
   request, and so does a deactivated member's: `IDN-R46` restores a deactivated member by reactivating
   them, and a link is not that.
4. **The Owner's list is every unfulfilled request, oldest first, unfiltered** — not by the member's
   status and not by age. `IDN-R31` bounds the asks, and says nothing that would let a request go
   unanswered.
5. **Answering a request is `POST /api/reset-requests/{id}/link`**, and its answer carries the token
   exactly once, like `IDN-R27`'s own route. An id that names nothing is `404 reset_request_not_found`;
   one already answered is `409 conflict`, the split 1.5 and 1.6 use for a state that refuses an act.
6. **Using a link ends every session of the member and then makes one, recorded once as `reset_used`.**
   `IDN-R29` sets the password and ends the sessions in one transaction and `IDN-S24` wants the new
   password to sign the member in, so the act's own session is made after the ending — and it is not
   ended with the others, because it is the act's. One record, for the reason 1.6's decision 6 gives:
   `IDN-R51` lists "each reset … used", and the sign-in is part of that act.
7. **A deactivated member's link is refused with the dead ones.** `IDN-R29` does not name the case and
   `IDN-R42` refuses a deactivated member's session, so a link that signed one in would hand out a
   session the next request refuses, and would let a deactivated member back in that `IDN-R46` says
   only reactivation may. The refusal is the generic one, so it reveals nothing.
8. **The command is `spendle recover <login name>`, and its record is one.** `IDN-R32` asks it to print
   a link and record the act; `IDN-S27` counts one record, so the record is the command —
   `recovery_run`, naming the Owner and the time — and not a second `reset_created`. Its link names no
   creator, and a login name that is not an active Owner is refused with one sentence on stderr and a
   non-zero status, writing nothing at all.
9. **The command's clock is a parameter**, `main(argv, clock=None)`: the seam `build()` uses
   (`FCT-R03`), so a test drives a recovery at an instant it chooses and `IDN-S27`'s "the time" can be
   asserted. The console script passes nothing and gets the system clock.

These nine are put to you for confirmation, as 1.6's nine were.
**The user confirmed all nine on 2026-11-29**, so they stand as the spec's reading until something
contradicts them.

**GREEN, and what the runs found.**

```
red-1-7a        (slice gate) exit=1 — 13 findings, all in the tests this slice wrote: twelve over-long
                            lines and one unused unpacked variable
red-1-7b        exit=1 — two more over-long lines of mine, both in `test_recovery.py`'s header
red-1-7c        exit=1 — one over-long line left, the comment inside `S29`
red-1-7d        exit=1 — ruff check clean; two files ruff would reformat, both of them mine
red-1-7e        exit=1 — ruff and format clean, and the RED this slice records: mypy names exactly what
                            does not exist yet — `spendle.entrypoints` has no attribute `cli`, `links`
                            has no `ResetAsk`, `ResetRequest`, `new_ask`, `over_the_ask_limit`,
                            `fulfil_reset_request` or `new_reset_request`, `errors` has no
                            `RecoveryRefused`, `members` has no `require_a_recoverable_owner`, and
                            `tables` has neither new table (20 errors, 6 files)
green-1-7a      (slice gate) exit=1 — ruff's 30-odd E501 across the new modules and routers, and one
                            import to sort
green-1-7b..d   exit=1 — over-long lines, then two files to reformat, then mypy's cached package
                            symbol table (the wart below)
green-1-7e      exit=1 — one mypy cache stale entry and 4 real failures: two of my own expectations and
                            two faults in my own test setup (below)
green-1-7f      (slice gate) exit=0 — ruff "All checks passed!", "128 files already formatted",
                            mypy "Success: no issues found in 128 source files", "90 passed in 5.01s"
full-1-7        (whole gate)  exit=1 — the format check over `.` found three over-long lines in
                            `migrations/versions/0003_reset_asks.py`, which no slice gate ever sees:
                            a slice gate formats `src tests` and the whole gate formats everything
full-1-7b       (whole gate)  exit=1 — the whole suite stopped at "cannot truncate a table referenced in
                            a foreign key constraint": two older test files keep their own table lists
full-1-7c       (whole gate)  exit=1 — ruff, format, mypy, pytest "386 passed in 7.06s", the ops tests,
                            tsc, vitest "30 passed (30)" and the Compose check all passed; the only
                            failure is the last step, scenario coverage, which this gate runs without a
                            prefix and which cannot pass until 1.9
scenarios-1-7b                exit=1 with 5 identity scenarios untested, down from 12: every scenario
                            this slice owns (`S23` to `S29`) is covered, and what remains is 1.8's
                            (`S43`, `S47` to `S49`) and 1.9's (`S46`)
```

**Four of my own expectations were wrong, and the runs found them.** Each was a mistake in a test this
slice wrote, not in the code, and each is corrected there:

- the domain's `over_the_ask_limit` asks "would a *further* ask be refused", so three recorded asks are
  *at* the limit; the test asserted the boundary one ask late. It now checks two recorded asks allow a
  third and three reach the limit.
- the command line's own `argparse` message for a second login name is "unrecognized arguments: alex",
  not a sentence about login names (that is the message for *no* name); the test now asserts the extra
  name is named and refused.
- `IDN-S25` asserted the audit trail held *one* record after a refused link, having forgotten that the
  Owner's own link-creation is one of the records. It now records the trail before the refusals and
  asserts it is unchanged afterwards, and that no `reset_used` is in it.
- the schema test wrote a second pending request for a member that already held one, so its last block
  tripped the partial unique index. It now answers the pending row it wrote and then asks again, which
  is what "pending" means.

**The whole gate found two things a slice gate cannot see.** The first is the three over-long lines in
the migration. The second is a real cross-file coupling: `test_setup.py` and `test_sign_in.py` each keep
their own table list for their empty-schema fixture, and `reset_requests` names `households` and
`members`, so their `TRUNCATE` was refused until the two new tables joined both lists. Both are updated,
and the lists are the one place where a new table has to be added twice.

**A toolchain wart, found and worked around.** `green-1-7d` failed on a mypy error that was no longer
true: `Module "spendle.entrypoints" has no attribute "cli"`. The incremental cache in the shared
`/cache/mypy` volume had the package's symbol table from the RED run, when `cli.py` did not exist yet,
and a new module inside an existing package does not invalidate it. Clearing `/cache/mypy` once and
re-running the slice gate was green (`green-1-7f`), so the code was right and the cache was wrong. Any
slice that adds a module to an existing package will meet this; the workaround is one command.

**The command line, checked as the container runs it.** `uv lock --check` resolves the lock with the new
console script; `uv run spendle --help` prints the two lines the container's PATH resolves, with
`recover` in them; and `uv run spendle` alone prints the usage and `spendle: a command is required:
spendle recover <login name>` — the refusal the unit test asserts a status for.

**Known, and stated with the code.**
- **The ask table grows without bound.** Three asks an hour from *one address* is the limit, and an
  address is cheap: nothing bounds how many addresses ask, and nothing ever deletes an ask or an
  answered request. Nothing reads the table but the limit's own query, and that query is indexed.
- **`reset_asks` holds an address and an instant, and no member.** That is deliberate (decision 3), and
  the consequence is that the household cannot say afterwards *which* login names were asked about — it
  can only see the requests that were made for its own members, which is what `IDN-R31` wants shown.
- **The recovery command is documented in this note and nowhere else.** `docs/operations.md` — the
  operator's page `OPS-R08` names — does not exist yet; it is Phase 9's, and when it arrives it should
  carry this command beside the migrate and backup commands.
- **`GET /api/reset-requests` is not paginated**, like `GET /api/invites`: a household of twenty-five
  members can have at most twenty-five pending requests, so the list is bounded by the member limit
  rather than by a page.
- **The lockout of `S29` is not cleared by the recovery.** Using the link sets the password and signs the
  member in without touching `sign_in_attempts`, so a sign-in with the new password is still refused
  until the fifteen minutes are up — which `S29` shows by moving the clock, and which is `IDN-R35`
  working as written.

**Next:** slice 1.8, deactivation and the audit trail — `IDN-S43` and `S47` to `S49`, which is
`IDN-R44` to `IDN-R47`, `IDN-R51` to `IDN-R53`: the member a deactivation ends the sessions of, the
member list that shows one as deactivated by its words, and the trail only an active Owner reads, over
the acts 1.3 to 1.7 have been writing all along.

### Phase 1, slice 1.8 — the way back from a deactivation, and the trail an active Owner reads

**What was made.** The two neighbours of slice 1.5's deactivation, and the reader of the trail every
slice since 1.3 has been writing to. One new domain module (`domain/audit.py`: `AuditRecord` and
`require_an_owner_who_may_read`), one new use case module (`application/audit.py`: `ReadAuditTrail`
and `AuditEntry`), one new router (`api/audit.py`, `GET /api/audit`), a new use case in
`application/members.py` (`ReactivateMember`) with its rule in `domain/members.py`
(`check_reactivation`) and its error in `domain/errors.py` (`AlreadyActive`), the two port methods
they need (`Members.reactivate`, `AuditTrail.read`), the route `POST /api/members/{id}/reactivate`,
and the facts both routes answer with (`AuditRecordFacts`, `AuditTrailFacts`, `audit_facts`). Its
tests are `IDN-S43`, `S47` to `S49`, and the rules they rest on.

**`IDN-R46`'s reactivation.** The status goes back to `ACTIVE` and the instant of the deactivation is
cleared with it, because the schema keeps the two together
(`members.deactivation_and_its_time_agree`); the role is not written at all, because a deactivation
never changed it; and no session is written, because `IDN-R46` says the sessions `IDN-R44` ended stay
ended. The household is not read before the change, unlike the deactivation: reactivation adds an
`ACTIVE` member, so it cannot leave a household without an active Owner (`IDN-R07`), and
`check_reactivation` says so where the rule lives.

**The trail's read.** `AuditTrail.read` returns a household's records newest first, ordered by the
instant and then by the id descending, which is a total order because ids are version 7 and carry the
instant they were made: two acts recorded in one millisecond still have one order, and the same read
twice gives the same answer. `ReadAuditTrail` refuses a reader who is not an `ACTIVE` Owner before
anything is read (`IDN-R50`, `IDN-R53`), scopes the read by the viewer's household (`IDN-R49`), and
answers each record with the member behind it as that member stands *now* — the record holds an id and
not a copy of a name, which is what keeps `IDN-R52`'s promise that no later act rewrites an earlier
record. The route is a read, so it carries no per-session token (`IDN-R41`).

**`IDN-S43`, and the amendment it needed.** The scenario's GIVEN and WHEN could not both be true, so
the test named after it asserted the refusals the route does give: `sam`, the household's only active
Owner, cannot deactivate himself (`409 self_change`), and the household's other Owner — deactivated,
and so without a session (`IDN-R42`) — cannot act at all, with the members and the trail unchanged.
Beside it, the other half of `IDN-R45` is asserted: with a second `ACTIVE` Owner the deactivation
succeeds and one active Owner remains. The reasoning was written up as a proposal, and **the user
approved it and it was applied to `specs/001-household-identity.md` on 2026-11-29** — the scenario now
reads "WHEN an Owner attempts to deactivate `sam`, THEN it is refused, because the only Owner who
could act is `sam` himself, whom `IDN-R10` forbids, and the household still holds one `ACTIVE` Owner".
`IDN-R45` and every other scenario are unchanged; the diff and the alternative that was not taken are
in `docs/amendments/001-household-identity-S43.md`, and the test's docstring records the same.

**Nine decisions this slice makes that the spec does not settle, for the user to confirm or correct.**
**The user confirmed all nine on 2026-11-29**, so they stand as the spec's reading until something
contradicts them.

1. **Reactivation is its own route**, `POST /api/members/{id}/reactivate`, an active Owner's act; a
   member who is already active is refused `409 already_active`, mirroring 1.5's `already_deactivated`
   rather than repeating an act whose first doing is the truthful record.
2. **Reactivation restores the role by leaving it alone** and restores no session: nothing is written
   to members but the status and its cleared instant, and nothing at all to sessions.
3. **The trail is read at `GET /api/audit`, newest first**, with two optional filters — `kind`, the
   exact kind of act, and `member`, the id of the member behind it — because those are the two selects
   the approved `audit.html` draws.
4. **The trail's "who" is the member as they are now.** A record keeps the acting member's id; the
   name, role and status the read shows are the member's current ones, so a later change of either
   shows through every earlier record about them without rewriting one.
5. **The API answers a kind and its details, not a sentence.** The words the mock draws — "Deactivated
   Casey Doyle" — are 1.9's rendering of `kind` and `details`, which keeps each act's wording with the
   screen that shows it.
6. **`IDN-R53`'s refusal is its own rule**, `require_an_owner_who_may_read`, so a MEMBER or a VIEWER
   gets `403 forbidden` with their role named and the words "may not read the audit trail" — not the
   membership wording of `require_an_owner_who_may_act`. A deactivated Owner never reaches it: their
   session is refused first (`IDN-R42`), which is the "active" half of the requirement.
7. **The trail's order within one instant is the ids' descending.** Tests drive a fixed clock, so
   several acts share an instant; the id is a version-7 UUID and carries its own instant, so the
   order is total and a read twice gives the same list.
8. **`IDN-R52` is asserted against the routes.** `PATCH`, `PUT`, `POST` and `DELETE` at a record's
   address and at the collection are each answered `404` or `405` — there is no route to change or
   remove one — and the stored rows are compared before and after. The port's shape is asserted too:
   `AuditTrail` holds `record` and `read`, and no third method.
9. **A record of an act with no member behind it carries no member.** A failed sign-in for a login
   name nobody holds names nobody, and the read answers `null` there rather than inventing one.

**Verification, from the watcher.**

```
red-1-8a        (slice gate) exit=1 — 14 findings, all in the tests this slice wrote: twelve over-long
                            lines, and two more that were a stray bracket of my own left at the end of
                            a block by the edit that inserted it
red-1-8b        exit=1 — one over-long line left, and nothing else
red-1-8c        exit=1 — ruff "All checks passed!"; three files to reformat, all of them mine
red-1-8d        exit=1 — ruff and format clean, and the RED this slice records: mypy names exactly
                            what does not exist yet — `domain.members` has no attribute
                            `check_reactivation`, and `spendle.identity.domain.audit` is not a module
                            (2 errors, 2 files)
green-1-8a      (slice gate) exit=1 — ruff's import sort in `entrypoints/api.py`, two files with no
                            trailing newline, and thirteen over-long lines of my own
green-1-8b      (slice gate) exit=0 — ruff "All checks passed!", "134 files already formatted",
                            mypy "Success: no issues found in 134 source files",
                            "37 passed in 3.47s"
scenarios-1-8   exit=1 — one identity scenario untested, down from five: `IDN-S46` alone, which is
                            1.9's, where the member list is drawn
full-1-8        (whole gate)  exit=1 — ruff "All checks passed!", "138 files already formatted", mypy
                            "Success: no issues found in 138 source files", pytest "401 passed in
                            8.42s", tsc, vitest "30 passed (30)" and the Compose check all passed; the
                            only failure is the last step, scenario coverage, which this gate runs
                            without a prefix and which cannot pass until 1.9
```

`mypy` had to re-read the three new modules of this slice — `domain/audit.py`, `application/audit.py`
and `api/audit.py` — and did so without the cache wart of 1.7 biting, because the source changed
alongside them; the wart of `PLAN.md` 1.7's note (a new module added to a package whose symbol table
is already cached) still stands for a slice that adds a module and touches nothing else.

**What the runs found, and what was corrected.** The RED of this slice was the two names mypy could
not find, which is exactly what a test-first run should say. After that, every failure but one was
mine and cosmetic — over-long lines and files the formatter would rewrite — and the one that was not
cosmetic was caught by reading the tests back before running them: the first draft of the deactivation
test compared the whole audit trail *after* a refused sign-in, and a refused sign-in writes its own
record (`IDN-R35`), so the comparison would have failed for the right reason but asserted the wrong
thing. It now compares the members and the trail before that attempt, and afterwards asserts the two
kinds that a refused request may leave behind. No test was weakened, skipped or renumbered, and none
was deleted.

**Known, and stated with the code.**

- **The trail's read is unpaginated.** Every act of the household comes back in one answer. The
  household is one family's membership trail, not money data, and the acts are a few per member per
  year; a window belongs with `docs/operations.md` in Phase 9 if a real household ever needs one.
- **`GET /api/audit`'s two filters are exact matches**, `kind` and the member id. The approved mock's
  second select groups kinds in words ("Sign-ins and lockouts"), and that grouping is 1.9's to render
  from the kinds the read returns; the API does not invent a taxonomy of acts.
- **A record's "who" is current, not historical** (decision 4). A member renamed after an act shows
  their new name beside that act. The alternative — storing a name in each record — would make the
  trail hold data that a later act must not be able to change (`IDN-R52`), and would still be wrong
  after a rename.
- **`IDN-S43` was amended on 2026-11-29** so that it can be tested as written; the decision is the
  user's, the diff is in `docs/amendments/001-household-identity-S43.md`, and no requirement changed.
- **The audit trail has no route that adds a record either.** An act's record is written by the use
  case that performs the act, inside the same transaction (`SPD-R26`); that is what makes `IDN-R51`'s
  "with the acting member and the time" true rather than best-effort.

**Next:** slice 1.9, the identity UI, from the approved mocks — every screen of
`docs/mocks/phase-01-identity/` against the routes 1.3 to 1.8 built, with `IDN-S46` asserted where the
member list is drawn (a deactivated member told apart by its words, not by colour alone), the passkey
free flows, the generic refusals, and the layout rule the mocks established for a phone. **Then the
full gate, a handoff and a stop.**




### Phase 1, slice 1.9 — the identity screens, and the token a reload needs

**What was built.** The seven screens of the approved `docs/mocks/phase-01-identity/`, over the routes
slices 1.3 to 1.8 built, and nothing invented:

| Area | Files |
|---|---|
| Setup | `frontend/src/features/identity/SetupScreen.tsx` |
| Sign-in, and the reset ask beside it | `SignInScreen.tsx` |
| Joining a household, setting a new password, the page a dead link gets | `LinkScreens.tsx` |
| Settings, its sub-navigation and the four sections | `SettingsLayout.tsx`, `MembersScreen.tsx`, `ProfileScreen.tsx`, `AuditScreen.tsx` |
| The words, the zones, the viewer | `wording.ts`, `zoneNames.ts`, `useViewer.ts`, `AuthFrame.tsx` |
| The pieces every screen is drawn from | `frontend/src/components/ui/primitives.tsx` |
| The API's calls, one per route, and the token | `frontend/src/lib/api/identity.ts`, `csrf.ts` |
| The routes: eight with no shell, four inside it | `features/identity/routes.tsx`, `app/routes.tsx`, `app/screenRoute.tsx`, `app/App.tsx` |
| The test process's own API | `frontend/src/test/apiFake.ts`, `mount.tsx` |

**The gap the slice hit, and the decision it needed.** A reloaded tab holds only the session cookie,
which is `HttpOnly`, and the per-session token of `IDN-R41` was issued once, at sign-in, with only its
hash kept — so a reloaded Members screen could read and every write came back `403 cross_site_refused`.
That is a backend question, and it was put to the user rather than decided here. **The user chose the
readable cookie**: a non-`HttpOnly` `spendle_csrf` is set beside the session cookie at setup, sign-in,
invitation acceptance and reset, cleared when the session ends, read by `csrf.ts`, and repeated in the
header. The check itself did not change. Five backend tests hold it — the round trip and one for each
route that makes a session — and their RED run is below.

**A phase 0 bug this slice found.** `lib/api/client.ts` read a refusal as a *flat* `{code, message}`
body, and the API answers `{"error": {code, message, field}}` (`SpendleError.as_body`). Every refusal
was therefore read as its status alone and shown as "The API refused this request (404)": the code, the
sentence and the field were all thrown away, so no screen could branch on a refusal or mark a field.
The client now reads the shape the API promises, and the fixture in `client.test.ts` that had encoded
the flat body — a shape the API never sends — was corrected with it. That is the one test this slice
edited rather than added, and it was wrong.

**The one place the test-first order slipped.** `lib/api/identity.ts` was written before
`identity.test.ts`: it is a mechanical translation of forty routes the backend's own tests already
hold. Nothing else in the slice did — every screen, and the client's `field`, were written as failing
tests first, and the RED runs below are the evidence. It is said here rather than left to look as
though the order held everywhere.



**RED, recorded before the implementation.**

```
red-1-9a   (slice gate)  exit=1 — ruff E501 ×3 in the new test docstrings
red-1-9b   (slice gate)  exit=1 — ruff E501 ×1, the last of them
red-1-9c   (slice gate)  exit=1 — ruff "All checks passed!", mypy clean, then
                         "5 failed, 35 passed in 8.76s", every failure reading
                         "AssertionError: 0 readable-token cookies in one response"
                         (test_sessions, test_setup, test_acceptance, test_resets)
red-1-9d   (vitest)      exit=1 — "2 failed, 7 passed": client.test.ts,
                         "expected undefined to be 'login_name'" and "… to be null",
                         the field the API names being dropped by the client
```

The five backend failures are the right ones: the cookie did not exist, so it could not be read. The
vitest RED was the `field` the client did not keep. The two rounds of ruff failures before them are my
own over-long docstring lines, recorded rather than smoothed over.

**GREEN.**

```
green-1-9a  exit=1 — ruff E501 ×2, mypy not reached
green-1-9b  (slice gate)  exit=0 — "All checks passed!", format clean,
                            "Success: no issues found in 134 source files",
                            "40 passed in 8.49s"
vitest-1-9f exit=0 — "48 passed", after the client's error shape was corrected
vitest-1-9i (the whole frontend) exit=0 — "10 passed (10) test files, 65 passed (65) tests"
tsc-1-9c    exit=0 — "tsc --noEmit" clean
```

**The phase gate, run once at the end.**

```
gate-1-9    (scripts/check.sh --only IDN)  exit=0
  ruff "All checks passed!" · "138 files already formatted"
  mypy "Success: no issues found in 138 source files"
  pytest "406 passed in 8.69s"
  ops tests · tsc · vitest "30 passed" · docker compose config
  scenario coverage: "45 scenario tests, every spec covered; 4 deferred
                      (IDN-S12 is deferred to ACC; IDN-S42 …; IDN-S44 …; IDN-S45 …)"
GATE PASSED
```

`IDN-S46` is named by `it("IDN-S46 …")` in `MembersScreen.test.tsx`, which is the scenario this phase
had left untested: the member list carries each status in words ("Active" / "Deactivated") beside the
pill, and the test reads both rows' text to say the two differ without a colour.


**Decisions this slice makes that the spec does not settle, all reversible.**

1. **Signed-in members land on Settings → Members.** Setup, sign-in and joining all leave the member
   at `/settings/members`, because every other destination is still `NotBuiltYet` and landing on an
   empty dashboard would be a worse answer than landing on the one screen this phase built.
2. **Settings → Household is named and not built.** The sub-navigation draws it and it answers with
   `NotBuiltYet`, because decision 1 of the mock sheet says it is named so the sub-navigation is
   complete from the first screen; phase 9 draws it.
3. **The household's screens are all under `/settings`.** Members, profile and audit are
   `/settings/members`, `/settings/profile` and `/settings/audit`, with `/settings` itself the member
   list, so the four sections have one owner and one place to add the next one.
4. **A session is named by the first eight characters of its id.** The API answers an opaque id and the
   approved `sessions.html` shows a short handle beside the times; the id is not a secret, because
   `IDN-R38` keeps only a hash of the token.
5. **The password form's own rule is the screen's.** The reset page asks for the password twice because
   the mock draws it that way, and a mismatch is shown under the second field in the screen's words
   ("The two passwords are not the same."), before the API is asked anything. No requirement names this
   rule; the API's own rules come from the API.
6. **Sign out is on the profile screen.** `IDN-R36` needs a control somewhere and the approved sheet
   has no header menu, so the button is beside the sessions it ends.

**The known limits of this slice, stated rather than discovered later.** jsdom measures no layout, so
the phone captures of `docs/mocks/phase-01-identity/` remain the evidence for the layout rule; all this
slice's own test can do is read the two classes (`AppShell.test.tsx`). The screens fetch through
`@tanstack/react-query` with `retry: false`, so a failed read says so at once rather than appearing to
hang, and the screen's own boundary contains it. And one thing the UI does not do yet: the theme
control stays in the shell header, on the approved mock sheet's instruction, so no identity screen
carries one of its own.

### Phase 2, slice 2.1 — the account record, the rules that make one, and the money boundary

**What was built.** A new bounded context, `spendle.accounts`, with its domain layer only so far:
`backend/src/spendle/accounts/domain/accounts.py` (the `Account` record of `ACC-R01` with its type,
visibility, status and `linked_to`; the six `AccountType`s of `ACC-R02` with `negative_is_owed` for a
credit card and a loan; the `Actor` this area reads a member as; and `require_a_writer`,
`require_a_creator`, `parse_account_type`, `check_account_name`, `check_visibility_change` and
`new_account` for `ACC-R03` to `ACC-R05`), `.../domain/balances.py` (`current_balance`, `ACC-R15`),
`.../domain/errors.py` (`UnknownAccountType`, `InvalidAccountName`, `DuplicateAccountName`,
`NotAccountOwner`), and the two package docstrings. Its tests are
`backend/tests/unit/accounts/test_accounts.py` (nine tests) and `.../test_balances.py` (three).

**The failing run, before the code existed.** Started through the watcher as section 4 requires:

```
setsid nohup scripts/watched-run.sh slice-2-1-red -- scripts/tool.sh backend uv run pytest -q \
    tests/unit/accounts > /dev/null 2>&1 &
```

`/tmp/slice-2-1-red.status` said `finished name=slice-2-1-red exit=2 seconds=10`, and the log failed for
the right reason:

```
tests/unit/accounts/test_accounts.py:19: in <module>
    from spendle.accounts.domain.accounts import (
E   ModuleNotFoundError: No module named 'spendle.accounts'
...
ERROR tests/unit/accounts/test_balances.py
!!!!!!!!!!!!!!!!!!! Interrupted: 2 errors during collection !!!!!!!!!!!!!!!!!!!!
2 errors in 0.07s
```

**What the scenario-named tests of this slice hold.** `ACC-S01` to `S04` each end in "nothing is stored"
or "one account exists", and this slice has no database; what it has is the record and the order of the
refusals, so that is what the four tests assert, and each docstring names the slice that proves its
storage half (2.2 for the table, 2.3 for the routes). `test_ACC_S03_...` is the one that earns its name
at this level: the Viewer's call carries a duplicate name and an unknown type, and the refusal it gets
is the role's, which is what makes "without storing anything" a consequence of the order rather than a
coincidence (`IDN-R50`).

**The one test that had to be corrected, and why.** `test_ACC_S03_...` first asserted
`made.owner_member_id == "member-alex"` while building the Member's account with the helper's default
owner, so it failed with `assert 'member-sam' == 'member-alex'`. The mistake was the test's and not the
code's: `new_account` takes the owner from its caller rather than from the actor, deliberately, because
the spec sets no rule that the creator owns the account, and the test now names the owner it means.
Edited, and said out loud here, as `.clinerules` section 4 requires.

**The gates, run and passed.**

```
slice-2-1c:         finished name=slice-2-1c exit=0 seconds=10
                    ruff check (src tests) ... All checks passed!
                    ruff format --check (src tests) ... 142 files already formatted
                    mypy --strict (src and tests) ... Success: no issues found in 142 source files
                    pytest (named backend tests) ... 12 passed in 0.03s
slice-2-1-layering: finished name=slice-2-1-layering exit=0 seconds=10 ... 8 passed in 0.05s
```

The second run is `tests/unit/test_layering.py` on its own, because the slice gate runs only the test
files it is given and a new area is exactly what that test's real-tree case exists to judge: everything
in `spendle/accounts/domain` imports the standard library and `shared/domain`, and nothing else.

**What this slice found, and what was done about it.** `ACC-S15` was in no slice of section 6 — slices
2.1 to 2.10 accounted for 51 of `002`'s 52 scenarios — and it could not be tested as it stood: its own
rows give 9000 minor units (`10000 - 2500 - 1500 + 3000`), while its deletion half asserted 5500, which no
single deletion of those rows produces (11500, 10500 or 6000). Slice 2.1 wrote the arithmetic up as a
proposal under `.clinerules` section 6 rather than bending a test around it, and **the user approved the
smallest wording on 2026-11-29**: the GIVEN and the 9000 are kept, the row that is deleted is named, and
the figure is 6000. The amendment is applied to `specs/002-accounts-transactions.md`
(`docs/amendments/002-accounts-transactions-S15.md`), the two alternatives it records were not taken, and
the checklist gives the scenario to slice 2.4, where a real deletion exists to assert it. `ACC-R15`, the
rule it serves, is asserted today by
`test_ACC_R15_a_manual_balance_is_its_opening_balance_plus_the_rows_it_holds`, including that a row no
longer among them leaves the balance.

**After the amendment was applied.** Two more runs, because the wording lives in `specs/` and the
deferral list in `PLAN.md`, and both are read by the gate rather than by any single test:

```
slice-2-1-cover: finished name=slice-2-1-cover exit=0 seconds=10
                 scenario coverage: 50 scenario tests, every spec covered; 4 deferred
                 (IDN-S12 is deferred to ACC; IDN-S42 is deferred to ACC; IDN-S44 is deferred to ACC;
                 IDN-S45 is deferred to ACC)
slice-2-1-tests: finished name=slice-2-1-tests exit=0 seconds=20
                 ruff check ... All checks passed!
                 ruff format --check ... 142 files already formatted
                 mypy --strict ... Success: no issues found in 142 source files
                 pytest ... 53 passed in 10.42s
```

The coverage run is `scripts/check-scenarios.sh IDN`, Phase 1's own requirement, and it is the evidence
that the amended `specs/002-accounts-transactions.md` still parses and that nothing it mentions was
renumbered. The second run is the whole accounts test directory beside `test_scripts.py`, the file that
reads `PLAN.md` and counts the specs' scenarios (353 across the tree, unchanged).

### Phase 2, slice 2.2 — the six tables, and the constraints that hold the accounts rules

**What was built.** `backend/migrations/versions/0004_accounts_and_transactions.py` (revising
`0003_reset_asks`), `backend/src/spendle/accounts/adapters/tables.py` (the six tables and their
constraints), `backend/src/spendle/accounts/domain/snapshots.py` (the linked balance of `ACC-R14` and
the two times of `ACC-R16`), `backend/src/spendle/accounts/domain/transactions.py` (the three origins of
`ACC-R18`), and two more lines in `migrations/env.py` so `target_metadata` is every area's metadata
rather than the identity area's alone.

**The rules the schema makes impossible to break.**
- **`ACC-R03`**: `name_key` is a generated column (`lower(btrim(name))`) and the unique index over
  `(household_id, name_key)` is *partial*, limited to the active rows, so a name is unique among the
  active accounts of a household without regard to case and an archived account keeps its history
  without keeping its name in the way of a new one (`ACC-R06`).
- **`ACC-R14`**: `uq_balance_snapshots_one_snapshot_per_account_per_day` makes "the snapshot with the
  latest balance date" one row rather than a tie between two writes, and makes a re-synced day an
  update. The rule that reads it is `spendle.accounts.domain.snapshots`, which takes the latest
  *balance date* rather than the latest row written.
- **`ACC-R25`**: two partial unique indexes, one over `(account_id, source_id)` and one over
  `(account_id, fingerprint)`, each limited to the rows that carry the key — a manual row carries
  neither and may be stored as often as a member enters one.
- **`ACC-R31`**, **`ACC-R32`**: a deferred constraint trigger on `transactions` and
  `transaction_splits` (`spendle_splits_match_their_transaction`, fired by
  `transactions_keep_their_splits_whole` and `transaction_splits_match_their_transaction`) refuses a
  commit in which a transaction's parts number other than 2 to 20 or do not sum to the whole. Deferring
  is what lets a transaction and its parts be written in one commit, and what makes `ACC-R33`'s
  clearing of one when the other is set pass.
- **`ACC-R27`**: a deferred constraint trigger (`spendle_keep_transfer_links_one_to_one`, fired by
  `transfer_links_are_one_to_one`) plus a unique index over the unordered pair, so neither transaction
  takes part in two links (`ACC-S26`) while a link can still be moved inside one transaction
  (`ACC-R29`).

**The scenario names, and where each is held.** `ACC-S05` (archiving keeps three transactions reading
back and counting while the default list no longer holds the account), `ACC-S07` (a delete is refused
while a transaction points at the account, and an account with none is deletable) and `ACC-S14` (the
latest balance date wins, and both times are named) are named in
`backend/tests/integration/accounts/test_schema.py` against rows the real database holds. `ACC-S06` and
`ACC-S08` are **not** named there, and the checklist above now gives them to 2.3: `S06` ends in an audit
record that the deletion writes, and `S08` ends in a refusal that names the blocking links — both are
things an act does, not things a table holds, and writing the audit row by hand in a test would assert
nothing but the test's own insert. This is the same judgement slice 2.1 made about `ACC-S15`, recorded
rather than papered over.

**The failing run, before any of it existed.**

```
slice-2-2-red: finished name=slice-2-2-red exit=2 seconds=10
               tests/integration/accounts/test_schema.py:49: E ModuleNotFoundError:
                 No module named 'spendle.accounts.adapters'
               tests/unit/accounts/test_snapshots.py:13: E ModuleNotFoundError:
                 No module named 'spendle.accounts.domain.snapshots'
               2 errors in 0.11s
```

**The gates, run and passed.**

```
slice-2-2-f:        finished exit=0 — ruff "All checks passed!", "150 files already formatted",
                    mypy --strict "Success: no issues found in 150 source files", 41 passed in 1.41s
slice-2-2-layering: finished exit=0 — tests/unit/test_layering.py on its own, for the new `adapters/`
                    layer: it imports the standard library, sqlalchemy, and its own domain
slice-2-2-mypy2:    finished exit=0 — mypy --strict src tests migrations, the migration included
slice-2-2-suite2:   finished exit=0 — pytest -n auto -q: 447 passed in 8.05s, the whole backend
```

**What the tests found, and what was changed because of it.**
1. **A tab is not a blank.** `test_ACC_R19_a_stored_description_is_never_blank` writes `""`, `"   "` and
   `"\t"`, and the first green run refused only the first two: PostgreSQL's one-argument `btrim` trims
   spaces, so a description of a tab was storable. The check now names the whitespace it means
   (`btrim(description, E' \t\n\r\f') <> ''`), and the same treatment went to the account name, the
   institution name, the source id and the fingerprint, because the domain's `strip()` already refuses
   all of them. The test found a real hole and was not changed to fit it.
2. **The identity tests' `TRUNCATE` had to grow.** The first whole-suite run of this slice came back
   `320 passed, 127 errors`, every error at setup with
   `cannot truncate a table referenced in a foreign key constraint`: `households` and `members` are now
   pointed at by the accounts tables, so a `TRUNCATE` that leaves them out is refused. This is the same
   ripple slice 1.7 recorded when `reset_requests` did it, and it is fixed the same way: the six
   accounts tables were added to the truncate list in `tests/support/identity.py` and in the three
   identity test files that keep their own (`test_setup.py`, `test_schema.py`, `test_sign_in.py`), each
   with a comment saying why. No assertion was weakened; what a test starts from is still an empty
   schema. The suite then reported `447 passed`, and the slice gate stayed green.
3. **Faults of my own making, found by the gate.** The first slice gate named 51 long lines and three
   `pytest.raises` blocks holding two statements instead of one — the helper `add_split_transaction` is
   what the third wanted — and three of the long lines the rewrap left behind were still over the
   limit. Every one was found by `scripts/check-slice.sh`, not by eye.

**Known, and stated with the code.**
- The keys that leave the accounts area — to `households` and to `members` — are the migration's alone:
  an area's metadata cannot hold a `ForeignKey` to another area's table without importing it, which
  `tests/unit/test_layering.py` forbids. `FOREIGN_KEYS` in `adapters/tables.py` is the list, and
  `test_the_keys_the_six_tables_carry_are_the_ones_this_area_names` reads all ten keys back from
  PostgreSQL's own catalogue, so a missing or a stray one fails the suite. The consequence is recorded
  in `migrations/env.py`: `alembic revision --autogenerate` cannot be run against this chain, and every
  revision here is written by hand from the spec.
- `transactions.category_id` and `transaction_splits.category_id` name a category with no key, because
  `004` owns the categories and no such table exists yet. The keys arrive with that area's table.
- `ACC-R35`'s ordering index is the only index written for a rule that is not this slice's own: the list
  arrives in 2.7, and the index is here because the table is.
- The deferred triggers are bypassed by `SET session_replication_role = replica`, which needs rights the
  application's role will not have — the same note slice 1.2 recorded for `IDN-R07`.

**Next:** slice 2.3, the repositories, the account acts and the visibility rules over this schema —
`ACC-S09` to `S13` and `S16`, with `ACC-S06` and `S08` from this slice.

### Phase 2, slice 2.3 — the accounts API, visibility, and the acts on an account

**What was made.** The accounts area's three layers over the schema of 2.2, and the wiring that puts
them on the running application.

| Layer | Files |
|---|---|
| domain | `accounts/domain/visibility.py` (`ACC-R09` to `R13`), `acts.py` (`ACC-R06` to `R08`), `net_worth.py` (`ACC-R17`), and additions to `balances.py` (`AccountBalance`, `ACC-R14`/`R16`), `transactions.py` (`Transaction`, `ACC-R18`), `errors.py`, `accounts.py` (`parse_visibility`) |
| application | `accounts/application/ports.py`, `accounts.py` (nine use cases), `balances.py` (the one place a balance is composed) |
| adapters | `accounts/adapters/{accounts,grants,transactions,snapshots,database}.py` |
| api | `accounts/api/{accounts,facts,viewer}.py` |
| composition root | `entrypoints/api.py`: the accounts router, the accounts database, and `viewer_for` |
| tests | `tests/support/accounts.py`, `tests/unit/accounts/{test_visibility,test_acts,test_net_worth}.py`, additions to `test_balances.py`, `tests/integration/accounts/{test_creation,test_visibility,test_account_acts}.py` |

**The routes, and the rules behind each.**

| Route | Rule |
|---|---|
| `POST /api/accounts` | `ACC-R01` to `R05`: the name, the type, the visibility and the opening balance; a Viewer is refused by role before anything is read (`ACC-S03`'s "without storing anything") |
| `GET /api/accounts[?status=]` | `ACC-R06`, `R09`, `R11`, `R12`: the active accounts by default, each with its balance and that balance's time |
| `GET /api/accounts/{id}` | `ACC-R11`, `R12`: the account, or `404` with the code an id nobody holds gets |
| `GET /api/accounts/{id}/transactions` | `ACC-R12`, `R20`, `R35`: the account's live rows, newest posted first, refused with the account |
| `GET /api/net-worth` | `ACC-R17` with `ACC-R11`: the total over the accounts the viewer may see, how many that is, and how many have no balance yet |
| `POST /api/accounts/{id}/archive` | `ACC-R06`, `R08`: one status written, or the count of blocking links named |
| `DELETE /api/accounts/{id}` | `ACC-R06` to `R08`: the row removed and one audit record of its whole record, in one transaction |
| `POST`/`DELETE /api/accounts/{id}/grants[/{member_id}]` | `ACC-R10` with `R13`: the owning member or a household Owner, and a Viewer never |

**Decisions the spec does not settle, and why each went the way it did. Confirmed by the user on
2026-11-29.**

1. **A Viewer is refused before anything is read.** `require_a_creator`/`require_a_writer` run before
   the household's name list is fetched, so `ACC-S03`'s "refused without storing anything" is a
   property of the order rather than of luck. `ACC-S05`'s and `S09`'s reads still happen for a Viewer,
   which is `ACC-R13`'s whole point.
2. **The member who makes an account owns it.** The request has no owner field: `ACC-R01` gives an
   account an owning member and `ACC-R04` gives that member its visibility, and the spec never says
   the creator is the owner, so the route takes the step that cannot invent one.
3. **A linked account cannot be made through this route.** Its connection and source account id belong
   to a connection `003` owns and this phase has not got, so the body has no field for either and the
   state `ACC-S04` refuses is unreachable rather than half-built. `ACC-R05`'s linked half stays
   asserted where it is reachable, in 2.1's domain test.
4. **A linked account is refused the delete** (`linked_account_not_deletable`, a `409`). `ACC-R07` is
   written for a manual account and the spec settles nothing about a linked one; the row is what a
   connection's mapping will point at, so the archive of `ACC-R06` is the way such an account stops
   being used. If you would rather a linked account were deletable, this is the one line to change.
5. **Net worth covers archived accounts too.** `ACC-R06` keeps an archived account's history and its
   money, so a total that dropped it would be silently short; the count names how many accounts it
   covers, which is what `ACC-R17` and `ACC-R11` together ask for. The default *list* still hides them.
6. **A manual balance is taken at the instant it is read**, and carries no sync: `ACC-R15` computes it
   from the rows, so `ACC-R16`'s "the time it was taken" is the read's own time, and a manual account
   has never synced. A linked balance carries the snapshot's date, the time it was taken, and the time
   of the newest sync.
7. **An account whose balance is not known is named, not dropped.** A linked account no sync has
   reported on has `"balance": null` in the list and counts in net worth's `account_count` while
   adding nothing, with `without_a_balance` saying how many such accounts there are (`SPD-R25`).
8. **The audit record of a deletion carries the account's whole record**, because the row is gone
   afterwards and `SPD-R28` wants enough to reconstruct it: id, name, type, institution, owner,
   visibility, status, opening balance, creation time and whether it was linked.
9. **The trail's writer is handed in by the composition root.** The trail is one table with one
   adapter (the identity area's `SqlAuditTrail`), and the accounts area declares an `AuditTrail` port;
   the entrypoint builds the accounts transaction's writer over the accounts connection, so a deletion
   and its record commit together. The alternative — a second definition of `audit_events` in the
   accounts metadata — would give one table two owners, which the layering rule exists to prevent.
10. **`ACC-R12`'s household scoping is asserted in the query.** The schema refuses a second household
    (`uq_households_one_household`, `D1`, asserted by the test), so no account of another household can
    be stored either, and the scenario's first half is tested where the scoping lives — the repository,
    by household — with the route's half (a request with no viewer) asserted over HTTP. This is the
    same judgement `IDN-S44` is deferred under.
11. **`ACC-R04`'s visibility *change* has no route yet.** No scenario names that act, so the rule stays
    the one 2.1 tested (`check_visibility_change`); the account screen's control for it arrives with
    2.11, and the route with it.
12. **`ACC-S13`'s transaction half waits for the route that changes one.** The Viewer is refused both
    acts this slice has — the archive and the delete — and "attempt to change a transaction" arrives
    with the edit route in 2.4, where its test belongs.

**The failing runs, before any of the implementation existed.**

```
slice-2-3-red       (slice gate) exit=1 — ruff "All checks passed!", ruff format clean, and mypy
                                  naming the four rule modules that were not written yet:
                                  `spendle.accounts.domain.balances` has no attribute "AccountBalance",
                                  `...domain.errors` has no attribute "AccountNotFound",
                                  "AccountHasTransactions", "AccountHasTransferLinks",
                                  "LinkedAccountNotDeletable", and
                                  `spendle.accounts.domain.{visibility,acts,net_worth}` missing
                                  entirely — "Found 9 errors in 4 files (checked 157 source files)"
slice-2-3-redtests  (the tests)  exit=2 — "Interrupted: 4 errors during collection", each the right
                                  one: ImportError: cannot import name 'AccountBalance' from
                                  'spendle.accounts.domain.balances'; the same for 'AccountNotFound'
                                  from 'spendle.accounts.domain.errors', and the two rule modules
```

**The gates, run and passed.**

```
slice-2-3-green3  (slice gate) exit=0 — ruff "All checks passed!", "173 files already formatted",
                                mypy --strict "Success: no issues found in 173 source files",
                                "84 passed in 5.95s" (accounts unit and integration, plus layering)
slice-2-3-suite   (whole suite) exit=0 — pytest -n auto -q: "482 passed in 12.64s"
```

Two runs before `green3` failed, and both are worth recording rather than smoothing over:

1. **`green` exit=1, `1 failed, 83 passed`** — `ACC-S12`'s own test, on
   `IntegrityError: duplicate key value violates unique constraint "uq_households_one_household"`. The
   test had tried to store a second household to be the "other household" of the scenario, and the
   schema refuses one: `D1` and `IDN-R01` make a household a singleton, so a second row — and with it
   any account of another household — cannot exist. The test was wrong about the world, not the code;
   it now asserts that refusal, tests the scoping where it lives, and the decision is item 10 above.
2. **`green2` exit=1, `1 failed, 83 passed`** — the same test, on
   `assert 'session_expired' == 'unauthenticated'`. A request with no session is refused with the
   identity area's `SessionExpired` (a `401`), which is the same refusal a request with an ended
   session gets (`IDN-R40`); the test expected the wrong code and was corrected to the one the
   application actually answers with. The status was right in both runs.

**Known, and stated with the code.**
- `transactions.category_id` still names a category with no key, as 2.2 recorded: `004` owns the
  categories and no such table exists yet. Nothing in this slice reads one.
- The routes read `Transaction` rows and never write one: `ACC-R19`'s rules, the edit rules of
  `ACC-R21` and the delete of `ACC-R20` arrive with 2.4, and the two reads here already leave a
  deleted row out and keep an out-of-reports one in.
- The accounts area builds its own engine on the same URL as the identity area's. Both are poolless,
  a household instance does not notice the second connection, and it is what keeps one area's
  adapters out of the other's.
- `GET /api/accounts?status=` takes a value the framework parses (`AccountStatus`), so a status that
  is neither of the two is the framework's own `422` rather than an accounts `code`. The two *body*
  fields that carry a rule — the type and the visibility — are parsed by the domain and answer with
  its codes.

**Next:** slice 2.4, manual transactions — `ACC-S18` to `S24` and `S15`, which is where a transaction
is made, edited, deleted and brought back, and where `ACC-S13`'s other half lands.

### Phase 2, slice 2.4 — manual transactions

**What was made.** The rules that make and change a transaction, the use cases over them, and the four
routes that expose them.

| Layer | Files |
|---|---|
| domain | `domain/reporting.py` (new: `ACC-R23`'s figures and the month they cover), and `domain/transactions.py` grown into the rules: `check_amount`, `check_description`, `parse_posted_date`, `check_source_id`, `fingerprint_of`, `require_entry_allowed`, `new_transaction`, `edited`, `deleted`, `restored`, `TransactionChanges` |
| application | `application/transactions.py` (new: `CreateTransaction`, `EditTransaction`, `DeleteTransaction`, `RestoreTransaction`, and `readable_transaction`), `application/ports.py` (`Transactions` grows `find_by_id`, `store`, `save`) |
| adapters | `adapters/transactions.py`: the three writes — `store` (`ACC-R25`'s dedupe over the two partial unique indexes), `save` (the columns an edit, a delete or an undo changes), `find_by_id` |
| api | `api/transactions.py` (new: the four routes and the two request models), `api/facts.py` (`deleted_at`, `MadeTransactionFacts`) |
| composition root | `entrypoints/api.py`: `transactions_router` and the four use cases |
| tests | `tests/unit/accounts/test_transactions.py`, `test_reporting.py`, `tests/integration/accounts/test_transaction_entry.py`, `test_transaction_storage.py`, and `tests/support/accounts.py` (route helpers, row writers, a record builder) |

**The routes.** `POST /api/accounts/{id}/transactions` (`ACC-R19`); `PATCH /api/transactions/{id}`
(`ACC-R21`, `R22`); `DELETE /api/transactions/{id}` (`ACC-R20`); `POST /api/transactions/{id}/restore`
(`ACC-R20`'s undo). The account-scoped read of the same collection stayed where 2.3 wrote it.

**The rules, and where each lives.** `ACC-R19`'s account is a required keyword, so half the rule is
the signature's; the amount, the description and `ACC-R26`'s zero are `check_amount` and
`check_description`, and the latter refuses a description of nothing but whitespace for *every*
origin, because the schema does (`description_is_not_blank`). `ACC-R21` is `_with_source_fields`, and
it refuses only an actual *change*: a whole-form submission that repeats the three source fields is
not refused, or the form would be unusable on exactly the rows it is most needed for. The source id
is not a field of `TransactionChanges` at all, so `ACC-R21`'s fourth protection holds by shape rather
than by check. `ACC-R22` is `_with_member_fields`, on a row of any origin. `ACC-R24` and `ACC-R25` are
`fingerprint_of` and `SqlTransactions.store`; `ACC-R23` is `domain/reporting.py`; `ACC-R20` is
`deleted`/`restored` and the two recorded acts.

**Ten decisions the spec does not settle, and why each went the way it did. Confirmed by the user on
2026-11-29.**

1. **A manual transaction is not entered on a linked account** (`linked_account_takes_no_manual_entry`,
   a `409`). A linked account's balance is the snapshots its connection reported (`ACC-R14`), so a
   hand-entered row would sit in its list and in no figure at all — a row nobody could reconcile.
2. **A deleted row is reached by the undo and by nothing else.** Every other act looks a live row up,
   so a second delete and a restore of a live row are both `transaction_not_found`, and no act is ever
   done twice.
3. **Both acts are recorded** — `transaction_deleted` and `transaction_restored`. `ACC-R20`'s "its
   restoration is recorded" is read as the undo being an act of the trail's own, alongside the delete.
4. **A description is stored exactly as it was typed**, and measured as typed: no trimming, no
   case-folding, whatever the origin (`ACC-R24` is explicit for a source's). A description of nothing
   but whitespace is refused for every origin; a payee or a note of nothing but whitespace is stored
   as *nothing*, because neither is a fact a row has to have.
5. **What the trail keeps of a transaction act is the act's own account of it** — the row's id, its
   account, its date, its amount, its description and its origin — rather than the whole record, which
   is the difference from an account's delete: the row survives this one, so there is nothing to
   reconstruct (`SPD-R28`).
6. **A patch's source fields sent as `null` mean "nothing said about them"**, while a member's field
   sent as `null` is a member clearing it. A date and an amount have no nothing to be set to, so the
   two readings cannot be one.
7. **Only *creation* is refused on an archived account.** `ACC-R06`'s words are "hidden from new
   entries", so an archived account's old rows may still be corrected, re-categorised or deleted.
8. **`ACC-R23`'s month figure has no route yet.** It is `domain/reporting.py`, tested where it lives;
   the route that serves it is the transaction list's, in 2.7 (`ACC-R38`).
9. **`ACC-S22`, `S23` and `S24` are asserted at the storage boundary**, driven through the accounts
   area's own database rather than through a route: the CSV file and its report are 2.8's, the sync is
   phase 3's, and the rule all three are about — identity, the fingerprint, a zero amount refused at
   entry — is the write's, which is what `ACC-R24` to `R26` are about.
10. **A blank source id is not an id.** `ACC-R25` identifies a row by its source id *when the source
    provides one*, and the schema refuses a blank one, so a blank or space-only id is held as none and
    the row falls back to the fingerprint identity rather than being refused by PostgreSQL.

**The failing runs, before any of the implementation existed.**

```
slice-2-4-red       (slice gate) exit=1 — ruff "All checks passed!" and "177 files already formatted",
                                  and mypy naming only what was not written yet: 29 errors in 4
                                  files, among them `spendle.accounts.domain.transactions` has no
                                  attribute "check_description" / "deleted" / "edited" /
                                  "fingerprint_of" / "new_transaction" / "parse_posted_date" /
                                  "require_entry_allowed" / "restored", no attribute
                                  "ZeroTransactionAmount" on domain.errors, no module
                                  `spendle.accounts.domain.reporting`, and "Transactions" with no
                                  attribute "store"
slice-2-4-redtests  (the tests)  exit=2 — "Interrupted: 4 errors during collection", each an
                                  ImportError for `ZeroTransactionAmount`, for
                                  `spendle.accounts.domain.reporting`, and for the missing rules
```

**The gates, run and passed.**

```
slice-2-4-green3  (slice gate) exit=0 — ruff "All checks passed!", "180 files already formatted",
                                mypy --strict "Success: no issues found in 180 source files",
                                "37 passed in 3.74s"
slice-2-4-suite   (whole suite) exit=0 — pytest -q -n auto: "519 passed in 10.20s" (482 before this
                                slice)
scripts/check-scenarios.sh ACC — the first scenario with no test named after it is `ACC-S25`, so
                                `ACC-S01` to `S24` are each named (28 of the 52 still to come)
```

**One mistake in this slice, and its repair — stated rather than smoothed over.** The prose in the new
and changed modules had lines over the 100-column limit, and instead of fixing them by hand I ran a
short script to re-wrap them. The script's test for "am I inside a docstring" was wrong for a closing
`"""` on a line of its own, so it treated the code after such a docstring as prose and joined short
lines there too: five files — `domain/transactions.py`, `application/ports.py`,
`application/transactions.py`, `adapters/transactions.py` and `api/transactions.py` — came out with
joined statements, and `ruff` refused to parse them. Nothing was lost (each join only ever appended
one line to the line before it, and one join turned a two-statement line into a valid but wrong one),
but the files could not be trusted line by line, so all five were written again in full from their
intended content rather than patched, and the whole suite was then run: the 2.3 tests that cover the
rewritten ports and adapter — `test_visibility`, `test_account_acts`, `test_creation`, `test_schema`
and the unit rules — pass unchanged, which is what shows the rewrite kept what was there. Two lessons,
both now mine: never script over source prose, and count a docstring's quotes by *where* they are
rather than by how many there are.

**Known, and stated with the code.**
- `transactions.category_id` still names a category `004` owns, with no key, as 2.2 recorded.
- `domain/reporting.py` serves no route yet (decision 8): the list of 2.7 is its reader.

### Phase 2, slice 2.5 — transfers, and the pair a member is asked about

Transfers: `ACC-S25` to `S28`, over the rules `ACC-R27` to `ACC-R30`. Two rows of two accounts are one
link (`ACC-R27`), the pair leaves income and spending and stays in both lists and balances
(`ACC-R28`), the link is removed and the removal is recorded (`ACC-R29`), and a pair whose amounts are
exact opposites within three days is suggested, to be accepted or dismissed (`ACC-R30`).

**What landed.** All of it is the accounts area, and four things arrived beside it:

- `domain/transfers.py` — `TransferLink`, `TransferDismissal`, `TransferSuggestion`,
  `require_two_accounts`, `require_no_existing_link`, `require_not_in_transfer`, `new_link`,
  `new_dismissal`, `are_a_transfer_pair` and `suggestions`, which is where the three conditions of
  `ACC-R30` and the dismissal filter live.
- `domain/reporting.py` — `counted_in_figures` now reads `ACC-R28` as well, which is the one place a
  figure decides a row is not part of it. `domain/transactions.py` carries the fact that reader needs:
  `transfer_link_id`, the link a row is an end of, and `is_in_transfer`.
- `application/transfers.py` — the four use cases (`LinkTransfer`, `RemoveTransferLink`,
  `ReadTransferSuggestions`, `DismissTransferSuggestion`), each running the role, the scoping and then
  the rule, as every act of 2.4 does.
- `api/transfers.py` and its facts — `POST /api/transfers`, `DELETE /api/transfers/{id}`,
  `GET /api/transfers/suggestions` and `POST /api/transfers/suggestions/dismiss`, with
  `TransactionFacts` gaining `transfer_link_id` so a screen can say "linked as a transfer" and offer
  the removal.
- `adapters/transfers.py` — `SqlTransfers`, and the reads of a transaction now left-join the link it is
  an end of. The write is where `ACC-S26` is answered even when the read was overtaken.
- Migration `0005_transfer_dismissals` and `tables.transfer_dismissals`: the table the user chose,
  written the way its neighbours are, with the pair unique whichever way round it is written down.


**Ten decisions the slice makes where the spec is silent. Each changed behaviour, so each was put to
the user; all ten were confirmed on 2026-11-29, together with the dismissal table above. Six are new
and four are the shape a rule already had.**

1. **A row that is an end of a link is not deleted until the link goes.** `ACC-R20` lets a member
   delete a row and `ACC-R29` removes a link, and the spec never says which comes first. A delete that
   went through first would leave a link in no list, in no balance and on no screen, while `ACC-R08`
   still refused the account's archive because of it — a link nobody could see and so nobody could
   remove. So `require_not_in_transfer` refuses the delete with `transaction_in_transfer`, the same
   shape `ACC-R08` already gives an account: remove the link, then the row.
2. **Removing a link dismisses that pair.** `ACC-R29` returns both rows to ordinary spending and income,
   and `ACC-R30`'s conditions are all still true of them, so the next read would offer the member the
   very pair they have just unlinked. The removal therefore writes the dismissal too, in the same
   transaction. It is not a second act in the trail: `ACC-S27` asks for one record of the removal, and
   the trail holds exactly one `transfer_unlinked` record.
3. **A link does not get a trail record of its own.** `ACC-R29` names the removal as the act to record;
   `ACC-R27` does not name a link. The link is a row that is read, named on both rows it joins and
   removed by an act that is recorded, so it is the record — the same reading that makes a split's
   parts rows rather than acts. `transfer_unlinked` and `transfer_suggestion_dismissed` are the two
   kinds this slice adds to the trail.
4. **What the trail keeps of a removal is the link and its two rows.** The link's row is gone
   afterwards, so the record carries `link_id` and the two transaction ids — the pair is what the act
   was about. It does not repeat the amounts: the two rows survive, and `ACC-R20`'s record already
   keeps an account's own account of a row it moved.
5. **A dismissal is stored *and* recorded.** The row says which pair and which member; the trail says
   when, in the household's own history of acts, and it is the user's chosen answer's second half
   ("the act is recorded in the trail as well").
6. **A link the viewer may not see answers as a link nobody holds.** `ACC-R11`'s "as if it did not
   exist" applied to a link: `DELETE /api/transfers/{id}` for a link whose ends are in another member's
   private account is `transfer_link_not_found`, exactly as an id nobody holds is. Nothing about the
   refusal says whether the other exists.
7. **Dismissing a pair that is already linked is refused.** A linked pair is not a suggestion, and
   storing "these two are not a transfer" beside a link that says they are would be a contradiction in
   the record. It is refused with `transaction_already_linked`, which is the code for "one of these is
   already part of a transfer".
8. **The suggestion read covers every account the viewer may read, archived ones included, and a row
   flagged out of reports can still be half of one.** `ACC-R30` names three conditions and no others,
   and an archived account still holds rows a member may read (`ACC-R06`). Being linked is what takes
   a row out of the figures (`ACC-R28`); being flagged is a separate fact with a separate meaning, so
   the suggestion does not quietly add a fourth condition.
9. **A suggestion names the earlier row as `transaction_a`, and the list is ordered.** The pair is
   order-free in the schema, and the response needs one order so that two reads of the same rows are
   the same answer. The earlier posted date comes first, then the ids.
10. **`ACC-S25`'s and `S27`'s figures half is asserted at the storage boundary.** `ACC-R38`'s month
    figure has no route until slice 2.7's list, exactly as `ACC-R23` had none in 2.4. The rows are read
    back through the application's own repository — so the link is PostgreSQL's — and the figure is the
    domain's own `month_figures` over them. Nothing is doubled: what is called is the function the list
    of 2.7 will call.

**The table, and why it is a second revision.** `ACC-R30` says a suggestion is "accepted or dismissed
by a member". Accepting is the link `ACC-R27` already makes. A dismissal had nowhere to live: it is

**One more thing is the slice's rather than the spec's, and it is not a behaviour: the write's
guard rail.** The one-to-one rule of `ACC-R27` is the migration's *deferred* constraint trigger,
because a link has to be movable inside one transaction (`ACC-R29`). An insert that broke it would
therefore fail at the commit, past every place the application could catch it, and a race would be a
500 rather than a refusal. So `SqlTransfers.add` asks for the trigger to fire inside a savepoint
(`SET CONSTRAINTS transfer_links_are_one_to_one IMMEDIATE`), which brings the refusal forward and
makes it local — the same shape `ACC-R25`'s duplicate already has in the transactions adapter. The
rule's own check is still the read the domain makes; this is what answers a writer that overtook it.

**The failing runs, before any of the implementation existed.**

```
slice-2-5-red5      (slice gate) exit=1 — ruff "All checks passed!" and "182 files already formatted",
                                  and mypy naming only what was not written yet: 15 errors in 4 files,
                                  among them no attribute "TransactionAlreadyLinked" on
                                  domain.errors, no module `spendle.accounts.domain.transfers`,
                                  "Transaction" with no attribute "transfer_link_id", "Repositories"
                                  with no attribute "transfers", and no attribute "transfer_dismissals"
                                  on the tables module
slice-2-5-redtests  (the tests)  exit=2 — "Interrupted: 2 errors during collection", each an
                                  ImportError for `TransactionAlreadyLinked`
```

An earlier run of the same gate (`slice-2-5-red`) failed on 18 lines of my own prose over the 100-column
limit rather than on anything missing. Those were fixed by hand before the run above, so that the RED
record names the missing code and nothing of mine — the same discipline 2.4's note argues for.

**The gates, run and passed.**

```
slice-2-5-green6  (slice gate) exit=0 — ruff "All checks passed!", "186 files already formatted",
                                mypy --strict "Success: no issues found in 186 source files",
                                "28 passed in 2.92s"
slice-2-5-suite   (whole suite) exit=0 — pytest -q -n auto: "543 passed in 10.86s" (519 before this
                                slice; the migration's new revision is applied by the test database
                                build, so `test_migration` and the schema tests cover it)
scripts/check-scenarios.sh ACC — the first scenario with no test named after it is `ACC-S29`, so
                                `ACC-S01` to `S28` are each named (24 of the 52 still to come)
```

not a link (nothing is linked), not a delete, not a flag on either row — it is a fact about the
*pair*, and a suggestion that came back after being dismissed would not be a dismissal. The question

**Known, and stated with the code.**
- `ACC-R38`'s month figure still has no route: `domain/reporting.py` is read by tests and will be read
  by 2.7's list, and `ACC-S25`'s and `S27`'s figures half is asserted at the storage boundary.
- A row's facts carry the link it is an end of, not the account at the other end of it: a screen that
  says "linked with Everyday Checking" reads the other row, which is slice 2.11's to arrange.
- A dismissal has no undo route. It is stored and recorded (`ACC-R30`), and nothing in the spec asks
  for its reversal; re-linking the pair is the way a member changes their mind, and the dismissal stays.
- This slice is backend only: no screen reads any of these four routes until 2.11, and no frontend test
  is written for one before then.

**Next:** slice 2.6, splits — `ACC-S29` to `S31`: a transaction split into 2 to 20 parts with a
category and a non-zero amount each (`ACC-R31`), the parts summing exactly to the whole (`ACC-R32`),
and the category-on-the-whole and the parts being exclusive (`ACC-R33`), with the deferred constraint
triggers `0004` already carries as the schema's own half of it.

was put to the user before any of this was written, with three answers on the table, and the user
chose a table of its own in the accounts schema over holding the answer in the audit trail and reading
it back, or deferring the behaviour to the UI slice. Phase 5's bills store their dismissals as state
in the same way (`BIL-R11`, `BIL-R12`), so this is the shape this spec family already uses.

- `ACC-S22`'s and `S24`'s "imported" is a call to the storage boundary, not to a file (decision 9).
- This slice is backend only: no screen reads any of these four routes until 2.11, and no frontend
  test is written for one before then.

**Next:** slice 2.5, transfers — `ACC-S25` to `S28`: linking two rows as a transfer (`ACC-R27`), the
pair's exclusion from income and spending (`ACC-R28`, which joins `counted_in_figures`), removing a
link (`ACC-R29`) and the suggestion a member accepts or dismisses (`ACC-R30`).


### Phase 2, slice 2.6 — splits, and the one way a transaction is counted

Splits: `ACC-S29` to `S31`, over the rules `ACC-R31` to `ACC-R34`. A transaction is splittable into 2
to 20 parts, each with a category and an amount that is not zero (`ACC-R31`); the parts sum exactly to
the whole (`ACC-R32`); a transaction carries a category or a split and never both, because setting one
clears the other (`ACC-R33`); and splits are changeable on a row of any origin (`ACC-R34`).

**What landed.**

- `domain/splits.py` — `SplitPart` and `RequestedPart`, `new_parts` (which builds the parts and then
  checks the set, so a refusal stores nothing), `require_usable_parts`, `require_parts_sum_to_the_whole`,
  `total_of`, `cleared_of_its_category` (the split's half of `ACC-R33`) and `the_refusal_for`, which is
  the schema's own refusal read back in the domain's words.
- `application/splits.py` — the three use cases (`ReadTransactionSplits`, `SetTransactionSplits`,
  `RemoveTransactionSplits`), the two acts' kinds, and the trail builders `split_details`,
  `cleared_details` and `part_details`.
- `adapters/splits.py` — `SqlSplits`: the parts of a row, and the one write, which replaces the whole
  set in a single commit.
- `api/splits.py` — `GET`, `PUT` and `DELETE /api/transactions/{id}/splits`, with the parts carried as
  text the domain parses, as every other amount of this area is.
- `application/rows.py` — a new module holding `readable_transaction` and `transaction_details`, moved
  out of `application/transactions.py` unchanged in behaviour: the split acts need the row read and the
  transaction acts need the split record, so the two would have imported each other. `transfers.py`'s
  import follows the move.
- `application/transactions.py` — `EditTransaction` gains the clock, `ACC-R32`'s refusal of an amount
  the stored parts do not add up to, and `ACC-R33`'s clearing of the splits with its record.
- `adapters/tables.py` (the docstring's list of schema rules), `adapters/database.py`,
  `application/ports.py` (the `Splits` port), `api/facts.py`, `entrypoints/api.py`, and five refusals
  in `domain/errors.py`.
- Migration `0006_a_category_excludes_a_split`: no new table, and no new trigger — the function both

**Why `ACC-R33` is in the schema as well as in the domain.** `0004` put `ACC-R31` and `ACC-R32` in a
deferred constraint trigger, because a fact about a group of rows is not something a table constraint
can express, and left `ACC-R33` to the application — it had nothing to act on until splits existed.
`ACC-R33` is a fact of the same shape: a statement about one row (its category) and the rows of its
split, which is exactly what a trigger reads and a check cannot. So revision `0006` replaces the
function with one that adds the branch, and the application's acts keep it unreachable in practice:
setting a split clears the category, setting a category clears the parts. The trigger is therefore a
backstop for a writer this slice does not have — an import or a sync of a later phase — and the
adapter translates its refusal into the domain's rather than letting a commit fail as a 500.

**Six decisions the slice makes where the spec is silent. Each changed behaviour, so each was put to
the user and all six were confirmed on 2026-11-29.**

1. **A split act is recorded in the trail** (`SPD-R28`'s second half, and the slice's own reading of
   it). `ACC-R31` makes the parts of a transaction the whole set of them, so setting a split *replaces*
   whatever stood, and giving one up destroys it: the amounts and the categories that were there are
   reconstructible from nothing else, which is the case `SPD-R28` asks a record for. `transaction_split`
   names the row and both sets of parts — the ones replaced and the ones written — and
   `transaction_splits_removed` names the parts a clearing took away. The alternative reading, that a
   split act is undoable by a member and so needs no record, does not hold for a replacement: the
   previous parts are gone the moment it commits.
2. **Giving up a split a row does not have changes nothing.** The row is already in the state the
   request asked for, so there is no act to write and none to record, and `DELETE` answers `204`
   either way: a client that retries a removal needs to know nothing about the state it was in. The
   count the use case answers with is what distinguishes the two cases for anything that wants to know.
3. **An amount the stored parts do not add up to is refused, not written past.** `ACC-R21` gives a
   manual row's amount to its member and `ACC-R32` says the parts are the whole, so an edit that moved
   the amount alone would leave the two disagreeing — the state the rule exists to prevent. The refusal
   is `ACC-R32`'s own code with the whole's field, and the member changes the split before the amount.
   The other candidate, clearing the parts silently, would destroy a split nobody asked to lose.
4. **The clearing is each act's own, and never a refusal.** Setting a split clears the row's category
   and setting a category clears the parts, which is the rule's words; a refusal would be a rule the
   spec does not have. The `PUT` answers with the transaction as well as the parts, so a client sees
   the clearing without a second read, and the edit's clearing is recorded because it destroyed
   something.
5. **A part's place in the split is not stored.** The schema gives a part neither a position nor a
   creation time, and `ACC-R31` asks for a set of parts rather than an ordered list, so nothing here
   invents one: a read orders by amount and then by id, which two reads agree on, and the trail keeps
   the order the request itself was entered in.

**The failing runs, before the implementation existed.**

```
slice-2-6-red       (slice gate) exit=1 — 22 ruff errors, every one of them a line of my own
                                  test prose over the 100-column limit rather than anything missing
slice-2-6-red2/3/4  (slice gate) exit=1 — my own prose again, narrowed each time by hand, and then
                                  ruff clean, format clean, and mypy naming exactly what was not
                                  written yet: the five refusals absent from `domain.errors`, no
                                  module `spendle.accounts.domain.splits`, `Repositories` with no
                                  `splits`, and the two test files importing what did not exist
slice-2-6-redtests  (the tests)  exit=2 — "Interrupted: 2 errors during collection", both the missing
                                  module, which is the right reason
```

**The runs that were not green, and why.** Each is recorded because each one taught the slice
something it would otherwise have shipped.

```
slice-2-6-green   exit=1 — 49 ruff errors: long lines in the new `src/` prose and two unused imports.
                           Fixed by hand, not by a script, which is what 2.4's note argues for.
slice-2-6-green4  exit=1 — 8 failed of 39. The write asked for the deferred check *before* writing the
                           parts, so the trigger fired after the first insert and read a split of one
                           part: every split was refused as an `ACC-R31` count with an `ACC-R33`
                           sentence, because the translation re-read the parts it held. The fix is in
                           `SqlSplits.replace`: the parts go in first and `SET CONSTRAINTS ... IMMEDIATE`
                           is asked for afterwards, so each deferred check reads the whole set. A test
                           would not have caught it — only running it did.
slice-2-6-green5  exit=1 — 7 failed of 39. The test file named its two categories `category-food` and
                           `category-travel`; the column is a UUID, so PostgreSQL refused every write.
                           The test now names two the way the application would.
slice-2-6-green6/7/8/9/10 exit=1 — one assertion of my own at a time: a unit test built its
                           twenty-one parts through the rule that refuses them, then a trail record
                           was asserted in the order the read returns rather than as the set of two
                           records made at one instant, and the parts a record names turned out to be
                           the request's order rather than the read's.
slice-2-6-green11 (slice gate) exit=0 — ruff "All checks passed!", "193 files already formatted",
                           mypy --strict "Success: no issues found in 193 source files",
                           "39 passed in 3.66s"
slice-2-6-suite   (whole suite) exit=0 — pytest -q -n auto: "560 passed in 11.20s" (543 before this
                           slice). The migration's new revision is applied by the test database build,
                           so `test_migration`'s "the recorded revision is the head of the chain"
                           covers `0006`, and the schema test holds its behaviour.
scripts/check-scenarios.sh ACC — the first scenario with no test named after it is `ACC-S32`, so
                           `ACC-S01` to `S31` are each named (21 of the 52 still to come)
```

6. **A part's category is not checked to exist.** `ACC-R31` says a part has a category, and the
   categories themselves belong to phase 4: `transaction_splits.category_id` carries no key until
   that area's table arrives, exactly as `transactions.category_id` does not. The write checks that a
   category is *given*, which is what the rule states, and not that it names a row this database holds.

  `0004` triggers call is replaced with one that also refuses a categorised transaction holding parts.

**Known, and stated with the code.**
- The order of a split's parts is nowhere: the schema keeps none, and the spec asks for none. A screen
  that shows parts grouped by category is reading a set, and a re-read may order it differently than
  the last one while holding the same parts.
- A split's parts are not on the transaction facts. `GET /api/transactions/{id}/splits` is how a client
  reads them, and slice 2.7's list — which may want to show a row as split — will need either a second
  read or a fact of its own. Nothing here decides that.
- `ACC-R38`'s month figure still has no route until 2.7, so `ACC-S30`'s figures half is asserted at the
  storage boundary, as 2.4's and 2.5's notes record for their own.
- `ACC-R34`'s coverage is a test of its own name (`test_ACC_R34_a_row_of_any_origin_takes_a_split_and_
  gives_it_up`) rather than a scenario, because the spec gives the rule none: `ACC-S29` to `S31` name
  `R31`, `R32` and `R33`.
- A split on a linked row is allowed: `ACC-R27` says nothing about splits, and a transfer of one row of
  a split is a state a member could reach. Nothing in this slice refuses it, and nothing in the spec
  says it should — a note rather than a decision, so that a later slice meets it knowingly.
- This slice is backend only: the split editor is 2.11's, and no frontend test is written before then.

**Next:** slice 2.7, the transaction list — `ACC-S32` to `S36` over `ACC-R35` to `ACC-R38`: one order
(posted date, then creation time, both descending, `ACC-R35`), the filters by month or range, account,
category, payee and text (`ACC-R36`), every figure covering exactly the rows the viewer may see
(`ACC-R37`), and the month's income, spending and net (`ACC-R38`) — which is the route `ACC-R23`'s,
`ACC-S25`'s and `ACC-S30`'s figures halves have been waiting for.

- Tests: `tests/unit/accounts/test_splits.py`, `tests/integration/accounts/test_split_transactions.py`,
  an `ACC-R33` test in `tests/integration/accounts/test_schema.py`, and the routes, rows and builder
  the integration file uses in `tests/support/accounts.py`.

### Phase 2, slice 2.7 — the list, its pages and the month it totals

The list: `ACC-S32` to `S36`, over `ACC-R35` to `ACC-R38`. One order — posted date, then creation time,
both descending, with the row's id as the last word — read twenty rows at a time; six filters that
combine with AND and a count over every page; every figure covering exactly the accounts the viewer may
see; and the month's income, spending and net summed from the rows themselves, which is the figure the
dashboard will read. No schema change: the ordering index `ACC-R35` asks for arrived with the table in
2.2, and this slice reads by a household and a set of accounts rather than by a new key.

**What landed.**

- `domain/listing.py` — `TransactionFilters` (the six filters and the page), `Page`, `parse_filters`
  (which reads the four texts as the domain's own values and refuses what cannot mean anything),
  `parse_month`, `parse_origin`, `the_days_it_covers` (a month's own first and last day, or a range's
  two), `offset_for`, `pages_for` and `the_month_it_totals`. `PER_PAGE` is 20 and `NO_CATEGORY` is the
  word a category filter uses to ask for the rows that carry none.
- `domain/reporting.py` — `MonthFigures.net`, income added to spending, so the figure the list shows as
  a total needs no re-signing by a reader.
- `domain/errors.py` — three refusals: `UnknownTransactionOrigin`, `InvalidPageNumber` and
  `ContradictoryFilters` (which carries the field a form has to mark).
- `application/listing.py` — `ReadTransactions` and `ReadMonthFigures`, the `TransactionList` record,
  and the three helpers they share: `visible_account_ids` (`ACC-R09`, `ACC-R37`),
  `the_accounts_it_covers` (one account the request named, or every one the viewer may see) and
  `the_month_figures` (which reads the month's rows and sums them).
- `application/ports.py` — `Transactions` gains the list's three reads: `count`, `a_page` and
  `all_in_month`.
- `adapters/transactions.py` — those three, over one `_matching` clause that the count and the page
  share, so what a client is told matches and what it can page through are one answer. The query shape
  is now one helper (`_the_rows_with_their_link`), used by the account's list, a row by id, a page and
  the month.
- `api/listings.py` — `GET /api/transactions` and `GET /api/months/{month}`, the list and the month the
  dashboard reads, with one use case behind both.
- `api/facts.py` — `PageFacts`, `MonthFiguresFacts`, `TransactionsPageFacts`, `MonthAnswer` and their
  builders; the module's docstring now covers the list's two answer shapes as well as the row's.
- `entrypoints/api.py` — the two routes wired into the composition root.
- Tests: `tests/unit/accounts/test_listing.py`, `tests/integration/accounts/test_transaction_list.py`,
  one test of the net in `tests/unit/accounts/test_reporting.py`, and the two route helpers and paths
  the integration file drives in `tests/support/accounts.py`.

**The routes, and the rules behind each.**

| Route | Rule |
|---|---|
| `GET /api/transactions?month=&from=&to=&account_id=&category_id=&text=&amount_from=&amount_to=&origin=&page=` | `ACC-R35` to `ACC-R38`: the page (20 rows, one order), the count of matches over every page, and the month's income, spending and net |
| `GET /api/months/{month}` | `ACC-R38` with `ACC-S35`: the month's figures, the same computation the list's body carries |

**Five decisions the slice makes where the spec is silent. Each changed behaviour, so each was put to
the user, and all five were confirmed on 2026-11-29.**

1. **The month's figures cover the month, not the list's other filters.** `ACC-R38` requires them to
   agree with "the same month's dashboard figure", and the dashboard has no filters: a total narrowed by
   a text search or an amount range would be a different figure for the same month and the same viewer,
   which is exactly the disagreement `SPD-R36` exists to prevent. So a filtered list reports the month's
   own income, spending and net over the accounts the viewer may see, and the mock's totals caption
   ("November 2026 · this selection") is corrected when 2.11 builds the screen: the figures are the
   month's, and the *rows* are the selection's.
2. **A range is not a month, so such a list reports no total.** A request names a month *or* an explicit
   range; a request that names both is refused (`contradictory_filters`, naming the month), and one that
   names a range gets `month: null` rather than a month chosen for it. A request that names no date at
   all totals the household's current month, which is where the dashboard starts (`DSH-R01`).
3. **Twenty rows a page, and the size is not a request's.** `ACC-S32` says "paged 20 at a time" and the
   mock shows twenty-row pages, so there is no `per_page` parameter: a client cannot ask for a page the
   size of the list, and `page.rows` reports how many the page actually holds. A page past the end is
   answered — no rows and the true count — rather than refused, because a list can shrink between two
   requests and a client must be able to tell that from a bad request; `page=0` and below is refused.
4. **The filter by category reads the row's own category; "No category" is the word `none`.** A row is
   filtered by the category set on it directly (`ACC-R36`), which is the same fact `ACC-R33` counts a
   transaction by; a split row carries no category of its own, so it is found by "No category" and not
   by its parts' categories. The mock offers "No category", so the filter needs a word for it, and
   `category_id=none` is the one this slice chose. Categories themselves are phase 4's, so a category id
   is not checked to exist — the same decision 2.6 made for a split part's category.
5. **A filter by an account the viewer may not see is `404 account_not_found`.** The account is read the
   way every other read reads one (`readable_account`), so `ACC-R12`'s "as if it did not exist" holds for
   a filter exactly as it holds for a route. The alternative — an empty list — would answer a question
   about an account the viewer may not know exists with a `200` that says nothing.

**One thing the slice decided not to build, and what 2.11 must know.** The row facts do not say whether
a row is split. `ACC-R18` lists a transaction's facts and a split is not among them — the parts are read
by `GET /api/transactions/{id}/splits` — so the list sends the row's own facts, and the mock's "Split ·
2" cell needs 2.11 to read the parts of the rows it shows, or a spec amendment adding the count to
`ACC-R18`. Adding it here would have been a fact the spec does not give a transaction, which is drift.

**The failing runs, before the implementation existed.**

```
slice-2-7-red       (slice gate) exit=1 — ruff: 13 errors, every one of them a line of my own test
                                  prose over the 100-column limit rather than anything missing
slice-2-7-red2      (slice gate) exit=1 — the same 13 narrowed by hand and still over, and one file
                                  unformatted: a signature ruff format wanted on one line, and the
                                  trailing blank lines my appends left
slice-2-7-red3      (slice gate) exit=1 — ruff "All checks passed!" and "195 files already formatted",
                                  and mypy naming exactly what was not written yet: the three refusals
                                  absent from `domain.errors`, no module
                                  `spendle.accounts.domain.listing`, and `MonthFigures` with no
                                  attribute "net"
```

**The runs that were not green, and each one's lesson.** The first two are the same wall 2.6's note
records — my own prose, not the code — and the last two are the slice's own mistakes.

```
slice-2-7-green     (slice gate) exit=1 — 31 errors, all long lines in the new `src/` prose, each one
                                  between one and four characters over the limit and fixed by hand.
slice-2-7-green2    (slice gate) exit=1 — ruff clean, and three files ruff format wanted rewrapped:
                                  a call ruff wanted on one line, and two long returns.
slice-2-7-green3    (slice gate) exit=1 — mypy: six errors, all of them one mistake — the scope
                                  parameters of `count` and `a_page` were passed as `**scope`, a
                                  `dict[str, object]` that loses what each argument is. Written out
                                  as the three named arguments instead, which is also what a reader
                                  wants.
slice-2-7-green4    (slice gate) exit=0 — ruff "All checks passed!", "198 files already formatted",
                                  mypy --strict "Success: no issues found in 198 source files",
                                  "27 passed in 3.15s"
slice-2-7-suite     (whole suite) exit=0 — pytest -q -n auto: "581 passed in 11.36s" (560 before this
                                  slice). The list's adapter change touches the reads every other
                                  accounts test goes through, and none of them moved.
slice-2-7-suite-final (whole suite) exit=0 — the same run again on the tree this note describes,
                                  "581 passed in 13.61s"
slice-2-7-plan4     (slice gate) exit=0 — test_scripts, every accounts test, the layering check and the
                                  entrypoint: "227 passed in 27.41s"
scripts/check-scenarios.sh ACC — the first scenario with no test named after it is `ACC-S37`, so
                                  `ACC-S01` to `S36` are each named (16 of the 52 still to come)
```

**Known, and stated with the code.**
- **The mock's totals caption is corrected when 2.11 builds the screen.** `transactions.html` labels the
  totals "November 2026 · this selection" where the figure is the month's own and the *rows* are the
  selection's, which is decision 1 above. The PNGs are not re-rendered here: the screen is 2.11's, and a
  mock change with the screen is one review rather than two.
- **The list's rows do not say a row is split**, and 2.11 must read the parts of the rows it shows to
  draw the mock's "Split · 2" cell (see above).
- **The "Recently deleted" panel has no route.** `ACC-R20` keeps a deleted row and records its
  restoration, and nothing in `002` asks for a *list* of deleted rows: the mock shows one, so 2.11 needs
  either a filter here (`state=deleted`) or a route of its own. The grace period the mock implies is not
  in the spec at all, which is why nothing here invents one.
- **The count and the page are two queries.** `ACC-R36` wants a count over every page and `ACC-R35` a
  page of it, so the list answers with one `COUNT(*)` and one ordered, limited read over the same
  clause. A window function could return both in one round trip; nothing in the spec asks for it, and
  `SPD-R33`'s two-second budget is the dashboard's, measured in phase 8.
- **`ACC-R38`'s agreement is now between two routes here, and three later.** The list and
  `/api/months/{month}` call one computation, so they cannot disagree. Phase 4's per-category endpoint
  (`CAT-R31`, `CAT-R35`) is a third reader of the same month and must agree with these two; the shape it
  has to agree with is this one.
- **`ACC-S36`'s instant-to-date half is phase 3's.** A row the source reported at 03:00 UTC on
  1 December is stored as 30 November — the conversion is the sync's (`003`) — and this slice's test
  proves the boundary that makes such a row belong to November: the stored date, the month's list and
  the month's figures, in the household's own zone.
- This slice is backend only: the list screen is 2.11's, and no frontend test is written before then.

**Next:** slice 2.8, the CSV import — `ACC-S37` to `S46` over `ACC-R39` to `ACC-R48`: the member's
mapping of the file's columns, the date format and order it names, the twenty-row preview, the parse in
minor units and the refusals a row gets with its line number, the file's size and row limits, the
all-or-nothing write, the duplicate rules, and the report the import ends with.

### Phase 2, slice 2.8 — the CSV import, and the two facts a stored row had nowhere to keep

`ACC-S37` to `S46`, over `ACC-R39` to `ACC-R48`, and the slice's one schema change: revision `0007`
adds `import_file_name` and `imported_by_member_id` to `transactions`. `ACC-R48` says an import records
its origin as `IMPORT` with the file's name and the importing member, and `ACC-S46` reads those facts
back off every row it stored; the origin had a column, those two had none. **The user chose the two
columns over recording the file in the trail alone, before any of it was written** — the precedent is
2.5's, where a schema decision is put to the user first. The key to `members` is created by the
migration rather than declared on the table, for the reason `tables.py` records: `members` is the
identity area's, and this area's metadata cannot name it without importing that area.

**What landed.** `accounts/domain/importing.py` is the rules: the mapping (`ACC-R39`), the format and
the order (`ACC-R40`), the twenty-row preview and its limit (`ACC-R41`), the amount rule handed to
`shared/domain/money` so `ACC-R42`'s rounding is `SPD-R02`'s one implementation, the description rule
handed to `domain/transactions` so `ACC-R43` is `ACC-R18`'s own check, the two file limits
(`ACC-R44`), and the row-by-row mapping that answers a `MappedRow` or a `Rejection` with its line.
`accounts/adapters/csv_file.py` is the reader `PLAN.md` section 3 puts in the adapters layer, reached
through a `CsvFiles` port so `application` never imports it: `csv.reader(..., strict=True)` is what
makes `ACC-R45`'s unclosed quoted field a refusal rather than a value that quietly swallows the rest
of the file. `accounts/application/importing.py` is the two use cases over one `_the_files_rows`, so a
preview and the import that follows cannot read the same bytes two ways; `accounts/api/imports.py` is
the two multipart routes; `accounts/adapters/transactions.py` gains `stored_by_fingerprint` (one read
of the rows an import's rows could collide with) and writes the two new columns; `api/facts.py` gains
the preview, the report and the two row facts; `entrypoints/api.py` wires it all.

**`ACC-R45` is a shape rather than a rollback.** The whole file is read, mapped and counted before the
first write, so a file that cannot be read, a mapping that cannot be used and a file over the limits
are all refused with nothing stored — and the writes that follow are one transaction's (`SPD-R26`), so
a failure among them takes the block with it. `store` is still the writer's own answer for a duplicate
(`ACC-R25`), with the schema's unique index making a race the same answer; `stored_by_fingerprint` is
what the *report* reads to name the row a duplicate already is.

**Decisions the slice makes where the spec is silent. Each changed behaviour, so each was put to the
user, and all eleven were confirmed on 2026-11-30 — one of them before any of it was written: the
two columns of `0007`.**

1. **A mapping that names a category column is refused** (`category_column_not_supported`, 422).
   `ACC-R39` lets a mapping carry one and `004` owns the categories: there is no category to
   resolve a name to yet, so accepting the column would drop what the member mapped without saying
   so. The refusal lands at the preview, before anything is stored, with the mapping still on
   screen to correct. The mock's own sample never maps it, and its preview shows three columns.

2. **An import into a linked account is allowed; only an archived one is refused.** `ACC-R19`'s
   refusal of manual entry on an account a connection feeds is about a hand-typed row, and an
   imported row carries the identity `ACC-R25` needs, so a later sync meets it as a duplicate
   rather than as a second row. `ACC-R06`'s archived account takes no new entry at all, and that
   is the one refusal here.

3. **The preview counts every row of the file and shows the first twenty.** `ACC-R41` fixes what a
   preview shows; `accepted`, `duplicates`, `rejected` and `will_be_stored` are over the whole
   file, so the button that says how many rows will be stored — the mock's approved decision 8 —
   names the number the import will actually store. The duplicate count is one read of the rows
   the account already holds (`ACC-R46`), so the promise is made before the write rather than
   after it.

4. **The report is the answer to the import**, not a route a client reads afterwards: `ACC-R47`
   says an import *ends* with a report, and the body of the act is where a client reads it. The
   mock's report page is the render of this body.

5. **`ACC-R44`'s row count is the file's data rows.** The header is what the mapping names rather
   than a transaction, so a file with a header and 20,000 rows is at the limit and one with 20,001
   is refused. The size limit is the member's own file, measured before a byte of it is decoded.

6. **A debit and a credit pair is read by the column, not by the number.** What a debit holds is
   money out and what a credit holds is money in, so `250.00` is `-25000` in one and `25000` in
   the other (`ACC-S40`), and a bank that writes its debits as negative numbers means the same by
   them. A row that fills both, or neither, is a row with no one amount and is rejected with a
   reason rather than guessed.

7. **The date order is required only where the format is ambiguous**, and an order that disagrees
   with the format is refused rather than obeyed. `YYYY-MM-DD` carries its own order; the two
   slashed formats name theirs, and a member who sends `DD/MM/YYYY` with `MONTH_FIRST` has said
   two things. A year that is not four digits is not a date, so `02/11/26` is rejected rather than
   stored as the year 26.

8. **A rejected row keeps what it could read.** `Rejection` carries the date, the amount and the
   description that *were* read, and the reason names the field that stopped it, because the
   approved mock shows a rejected row in place with its amount and description beside the reason.

9. **An import is one act in the trail** (`SPD-R28`, `IDN-R51`): `import_completed`, with the
   file's name, the account, and the four counts, and no rows — every stored row already carries
   the file's own name (`ACC-R48`), so the record is what happened rather than a second copy of
   the file.

10. **The schema's checks are the one-way half of `ACC-R48`.** A file's name belongs to an
    `IMPORT` row, the name and the member travel together, and neither is ever blank; that an
    *imported* row has both is the use case's, and `ACC-S46` proves it by reading each stored row
    back. A two-way check would have refused the `IMPORT` rows four existing tests write for other
    reasons.

11. **A CSV row carries no source id.** `ACC-R39` maps no such column, so a CSV row's identity is
    its account and its fingerprint (`ACC-R24`), which is `ACC-R46`'s second half; `ACC-R49`'s
    `FITID` is what gives an OFX row the first half in 2.9.

**Two existing tests this slice's schema change corrected, said out loud.** `test_schema.py`'s
`TRANSACTION_FACTS` set is the columns the table must hold, read back from PostgreSQL, and `0007`
adds two facts `ACC-R18` does not name — the file and the importing member — so the set and that
test's docstring now name them and say whose they are (`ACC-R48`). Nothing was weakened, skipped
or renumbered: the assertion is the same assertion over a schema that legitimately grew, and the
suite went from `1 failed, 611 passed` to `612 passed` when the list was corrected. The other
correction was mine, in this slice's own tests, and it is in the runs below.

**Runs, through the watcher.**

- slice-2-8-red: exit=1. Sixteen ruff errors in the two new test files: eight lines of my own
  prose over 100 columns, and eight parse errors — two assertions an edit had split in half, which
  is a mistake of mine in *writing* the tests rather than a rule of the slice.
- slice-2-8-red2: exit=1. ruff clean; `ruff format` wanted the two files rewrapped, which it did.
- slice-2-8-red3: exit=1. ruff "All checks passed!" and format clean, and mypy --strict naming
  exactly what was not written yet: the eight refusals absent from `domain/errors.py` and no
  module `spendle.accounts.domain.importing` — nine errors, and the reason the tests never got to
  run.
- slice-2-8-green: exit=1. Thirteen ruff errors: `B008` twice (`File` called in an argument
  default, which is what `Annotated[UploadFile, File()]` is for), one parse error from an edit
  that split a return, and my own long lines in the new `src` prose.
- slice-2-8-green2: exit=1. Four errors: `Annotated[UploadFile, File()]` written without a default
  *after* parameters that had one, which is a syntax error rather than a style one — the file
  parameter now comes first, after the request — plus an en dash ruff reads as ambiguous and one
  long line.
- slice-2-8-green3: exit=1. ruff and mypy clean, and the tests ran: `6 failed, 25 passed`. Four of
  the six were mistakes of mine in the tests (a mapping checked against a header without the
  columns it named, a first row expected on 1 November when the generator's first row is the 2nd,
  a date compared as a `date` against an ISO string, and a day-first file written with ISO dates).
  The other two were real: `Rejection` carried no parsed facts, so a preview could not show a
  rejected row's amount as the approved mock does, and the stored amounts of `ACC-S39` were
  asserted in the wrong order.
- slice-2-8-green5: exit=0. ruff "All checks passed!", format clean, mypy --strict "Success: no
  issues found in 204 source files", "31 passed in 2.76s".
- slice-2-8-suite: exit=1. The whole backend: `1 failed, 611 passed in 11.92s`, and the failure
  was `test_ACC_R18_a_transaction_holds_every_fact_the_rule_names` naming the two columns `0007`
  adds.
- slice-2-8-suite2: exit=0. The whole backend again: "612 passed in 11.71s" (581 before this slice).
- scripts/check-scenarios.sh ACC: exit=1, and the first scenario with no test named after it is
  `ACC-S47`, so `ACC-S01` to `S46` are each named.

**What the slice leaves behind.** `ACC-R49` to `R53` (2.9) share this slice's reader port, its
limits, its all-or-nothing write and its report, so the OFX reader is the only thing 2.9 adds to
them. The import screen is 2.11's: `import.html`'s four steps and `import-report.html`'s report
are fed by these two bodies, and the preview's rejected row and the report's duplicate row both
carry what the mock shows. One thing the mock asks for that no route yet answers is the same gap
2.7 recorded — nothing lists a deleted row — and the import screen's "Recently deleted" panel is
still 2.11's to raise.

**Next:** slice 2.9, the OFX and QFX import — `ACC-S47` to `S50` over `ACC-R49` to `R53`: the
hand-written reader for both the SGML and the XML version, the `FITID` that becomes a row's source
id, the currency refusal, the malformed-file refusal, and the same limits, write and report this
slice built.

### Phase 2, slice 2.9 — the OFX and QFX import, and the one walk that reads both versions

`ACC-S47` to `S50` over `ACC-R49` to `R53`, and **no schema change**: `ACC-R49`'s `FITID` becomes
the `source_id` `transactions` has held since 2.4, and a second import is the duplicate `ACC-R46`'s
second identity already counts. What is new is a format that states its own account, its own
currency and its own transactions, so there is nothing for a member to map and no column for a
mapping to name.

**The reader is hand-written, and both versions are one walk.** `PLAN.md` section 2 has refused an
OFX library since 2026-11-28, so `adapters/ofx_file.py` is a scanner: it finds each tag, takes the
text between a tag and the next one as that element's own, and reads the nesting its closing tags
describe. One rule covers both versions, because OFX 1.x writes a leaf as an open tag with its text
after it and closes only its aggregates, while OFX 2.x closes every leaf: a tag that holds text is a
leaf, a tag that holds none is an aggregate, and a closing tag for a leaf already read is the file's
own way of saying where the text ended. The samples are real files —
`tests/support/ofx/northfield-nov-2026.qfx`, CRLF lines, the Intuit tags and unclosed leaves, and
`northfield-nov-2026-x.ofx`, the same statement as OFX 2.x — so what is read is what a member would
hand over.

**Where each rule lives.** The reader is the syntax, and `ACC-R52` is why it refuses rather than
repairs: a file that does not announce itself, a tag that is never closed, a closing tag that closes
nothing and an aggregate that is never closed are all a file that cannot be read to its end, and
half a statement is worse than none. `domain/ofx.py` is the meaning — `ACC-R49`'s account, currency
and transactions, `ACC-R42`'s one amount rule, `ACC-R43`'s description rule, `ACC-R51`'s currency
check — and `adapters/text_file.py` is the decoding rule the CSV reader and this one now share.
`_the_statements_rows` in `application/importing.py` is the one place a file becomes rows, as
`_the_files_rows` is for a CSV, and `_the_preview_of` and `_import_the_rows` are the tail both
formats end in: that is what `ACC-R53` means by an OFX import following the limits, the
all-or-nothing write and the report of a CSV's, and it is why neither format's use case writes a row
of its own. `stored_by_source_id` is the second half of the duplicate read (`ACC-R46`), and
`_the_rows_already_stored` asks both identities once, so a preview's count and a report's rows are
the same answer.

**Nine decisions, each of which changes behaviour, so each was put to the user — and all nine were
confirmed on 2026-11-30.**

1. **The two routes are two more, not one that sniffs the file.** A CSV's mapping fields are
   required *of its request* (`ACC-R39`), so one route carrying both shapes would make 2.8's
   refusals unreachable. `POST /api/imports/ofx/preview` and `POST /api/imports/ofx` take the file
   and the account, and both answer the body 2.8's routes answer with — one screen, one shape.
2. **A file has to announce itself.** An SGML file's header block must name `OFXHEADER`, and an XML
   file must open with a processing instruction (`<?xml`, `<?OFX`); a file that begins with an
   element has announced nothing. That is `ACC-S50`'s broken header, and it is refused as malformed.
3. **The file's own account id is read, required and shown, and is not compared with the account it
   goes into.** A file names a bank's account number and a Spendle account is its own id, and
   nothing in phase 2 maps one to the other — that is phase 3's connection — so a comparison would
   be between two namespaces. What the file says its account is, is a fact of the preview and the
   report, which is what reading the file *for its account* means.
4. **A stamp's first eight digits are the posted day.** `DTPOSTED` is `YYYYMMDD` with an optional
   time, fraction and offset after it, and only the day is a fact this record holds (`SPD-R04`):
   moving it by the offset would make the imported row disagree with the statement a member is
   reconciling against. `ACC-S36`'s instant-to-day conversion is phase 3's, for a source that
   reports instants rather than a posted date.
5. **A transaction's `NAME` is its description and its `MEMO` the note.** A statement that writes
   only a memo has written the description (`ACC-R24`), and the same text twice is not two facts.
   One with neither has nothing to say, and it is rejected with a reason while the rest of the file
   imports — `ACC-R43`'s shape, which `ACC-R53` hands the report the same way.
6. **A transaction with no `FITID` is stored under its fingerprint**, exactly as a CSV row is: a
   source that gave no id does not make the row unreadable, and the same file twice is still a
   duplicate (`ACC-R25`'s "otherwise", `ACC-R50`).
7. **The first account block is the one read.** One import is one account's (`ACC-R48`), so a file
   that states two statements is a file whose second one no member asked for, and reading the first
   is what makes `ACC-R52`'s refusal of a missing block mean something.
8. **An account block with no currency is refused as malformed**, not as `ACC-R51`'s other currency:
   a missing currency cannot be checked against the household's, and importing amounts nothing can
   check is what `ACC-R51` exists to prevent.
9. **The duplicate read is one helper over both identities.** A row whose account already holds its
   fingerprint is a duplicate even when its source id is new (`ACC-R46`'s first half), so the
   preview counts and the report names the row by whichever identity found it — the same transaction
   imported once as a CSV row and once as an OFX one is one row.

**Four limitations, stated with the slice rather than found later.** The file is decoded as UTF-8
with a byte-order mark allowed, which is 2.8's rule moved to `adapters/text_file.py`: a legacy OFX
1.x file that declares `CHARSET:1252` and holds a non-ASCII byte is refused as `file_is_not_text`,
and the spec says nothing about encodings. `TRNTYPE`, `CHECKNUM` and every other tag the record has
no field for are read and ignored. A character reference that stands for no character — beyond the
last code point, or a lone surrogate — is left exactly as the file wrote it, so a malformed file
cannot make a write fail with a 500. And a statement with no transactions stores nothing and refuses
nothing, which is the shape a CSV of only a header has.

**Runs, through the watcher.**

- slice-2-9-red: exit=1. Twelve long lines in the three new test files: my own prose over 100
  columns, which is a mistake of mine in writing the tests rather than a rule of the slice.
- slice-2-9-red2: exit=1. ruff clean, and `ruff format` wanted the three files rewrapped, which it
  did.
- slice-2-9-red3: exit=1. ruff "All checks passed!" and format clean, and mypy --strict naming
  exactly what was not written yet: `OfxFileCannotBeRead` and `FileCurrencyIsNotTheHouseholds`
  absent from `domain/errors.py`, no module `spendle.accounts.domain.ofx`, no module
  `spendle.accounts.adapters.ofx_file`, and no `source_id` on `MappedRow` — nine errors, and the
  reason the tests never got to run.
- slice-2-9-green: exit=1. Twenty-three long lines in the new `src` modules, all of my own prose.
- slice-2-9-green2: exit=1. ruff clean, and `ruff format` wanted four files, which it rewrapped.
- slice-2-9-green3: exit=1. ruff and mypy clean and the tests ran: `12 failed, 22 passed`. Two
  causes, and both were real: the XML sample met a closing tag for a leaf the reader had already
  read, so the reader now swallows a closing tag that closes the leaf just read, and eleven of the
  twelve integration tests had no `@pytest.mark.anyio`, so pytest never ran them as async at all.
- slice-2-9-green4: exit=1. `1 failed, 33 passed`, and the failure was mine in the test:
  `source_fields_not_editable` is a `Conflict`, so `ACC-R21`'s refusal is 409 — the code 2.4's own
  test asserts — and my assertion had said 422.
- slice-2-9-green5: exit=0. ruff "All checks passed!", format clean, mypy --strict "Success: no
  issues found in 210 source files", `34 passed in 42.01s`.
- slice-2-9-suite: exit=1. The phase gate's first step, `ruff check`, over everything including
  `migrations/`: twelve long lines in `migrations/env.py`, `0004`, `0005` and `0006`, none of them
  this slice's and none of them ever met by a gate before, because no phase-2 slice has been its
  last one. They are rewrapped here — prose only, nothing else touched — so the phase gate can pass
  at 2.11.
- slice-2-9-suite2: exit=1. `scripts/check.sh --only ACC`: ruff, `ruff format --check`, mypy
  --strict, `646 passed in 48.08s`, the operations tests, `tsc --noEmit`, vitest's `65 passed` and
  `docker compose config` all pass, and the last step names the only two scenarios with no test
  named after them: `ACC-S51` and `ACC-S52`, which are 2.10's.

**One thing this slice did to itself, said out loud.** The tool used to rewrap my own over-long
prose ran past the end of three docstrings and joined the code that followed into them, in
`domain/ofx.py`, `adapters/ofx_file.py` and `application/importing.py`. `ast.parse` found it — three
files would not compile — and each damaged region was put back from the code as it was written, with
`ast.parse` and then the gates above run on the repaired files. Nothing of the slice's behaviour
changed; what changed is the tool, which now stops at a closing `"""`.

**What the slice leaves behind.** 2.10's CSV export shares nothing with this slice but the list's
filters (`ACC-R54`): the export's columns are `ACC-R18`'s facts, and `ACC-S52`'s re-import is 2.8's
CSV import unchanged. The import screen is 2.11's, and both of these routes answer the body 2.8's
do, with `file_account_id` and `file_currency` beside them for the panel `import.html` draws.

**Next:** slice 2.10, the CSV export — `ACC-S51` and `S52` over `ACC-R54` and `R55`: the ten
columns, a header row, ISO dates and no thousands separators, the same filters as the list, and a
re-import of its own output that recreates the same transactions and creates nothing the second
time.

### Phase 2, slice 2.10 — the CSV export, and the file that reads back as the transactions

`ACC-S51` and `S52` over `ACC-R54` and `R55`, and **no schema change**: the ten columns are facts a
stored row already carries (`ACC-R18`), so the export is a read with a file on the end of it. What
is new is one route (`GET /api/transactions.csv`), one rule about text (`domain/exporting.py`), one
adapter that writes a file down (`adapters/csv_writer.py`), and one read that takes no page
(`Transactions.all_matching`).

**The export is the list, not a second list.** The route takes the list's own query words and one
fewer — the page is not a filter — and it parses them with the list's own parser
(`domain.listing.parse_filters`), so a month that is not one is refused here exactly as it is there.
The rows come from `_matching`, the same clause `count` and `a_page` are read with, in `ACC-R35`'s
own order, and through `the_accounts_it_covers`, the list's own scope (`ACC-R37`, and `ACC-R12`'s
refusal for an account the viewer may not see). So a file cannot hold a row the list would not, or
miss one it would: that is `ACC-R54`'s "the same filters as the list" made structural rather than
promised.

**Six decisions, each of which changes what a member gets, and all six confirmed on 2026-11-30.**

1. **The route is `GET /api/transactions.csv`** — the list's own resource in another representation,
   rather than a route of its own under `/api/exports`. It answers as a download
   (`Content-Disposition: attachment`, `text/csv; charset=utf-8`), because a browser that rendered a
   file instead of saving it would be showing a member their transactions as one long line of text.
2. **The ten column names** are `account_id, posted_date, amount_minor, amount, description, payee,
   note, category_id, origin, source_id`. The requirement names the facts; the file names them as
   the rest of the application does, because a file is read back by a mapping that names its columns
   (`ACC-R39`), and `amount_minor` beside `amount` is the requirement's own way of telling the two
   apart. A mapping that names `amount` re-imports the file; one that names `amount_minor` gets the
   same number a hundred times too large, which is what the two columns mean.
3. **The decimal amount is written plain** — `-1234.56`, no symbol, no thousands separators, two
   decimals and the sign the value carries — by a new `Money.as_a_decimal`, beside `SPD-R08`'s
   rendering for a screen. `ACC-R55` says "no thousands separators" for exactly this reason: a file
   that is read back as a number is a file whose amount column a spreadsheet can add up.
4. **The file is named for the month it holds** — `transactions-2026-11.csv` when the request named
   a month, `transactions.csv` otherwise. A member who exports November and then October gets two
   files rather than one overwriting the other, and the name is derived from the filters rather than
   sent by the client.
5. **The file holds every match, and no page of them.** `ACC-R35`'s twenty rows at a time is the
   screen's window, not the file's: an export of one page would be twenty rows called the
   transactions a member may see. The count is in the answer (`ExportedCsv.rows`) so a caller can
   say how many rows it wrote without parsing them.
6. **A fact a row has not got is an empty field, and every row holds all ten.** A column that
   vanished for some rows would make the file's shape a function of its rows, which is not something
   a reader — a spreadsheet, or the import that reads it back — should have to work out.

**Two things here are design rather than decision, and both follow `PLAN.md` section 3.**
The `csv` module is in the adapters layer, exactly as it is for reading, so the writing crosses the
`CsvWriter` port and the domain decides only what each field *says*; and the writer writes CRLF
lines and UTF-8 with no byte-order mark, because `adapters/text_file.py` decodes UTF-8 and a mark in
front of the first column name would be a first column name a mapping does not look for (`ACC-R39`).
The quoting is the `csv` module's own, which is what makes `ACC-S52` work: the same module reads the
file back.

**The round trip is the point of the slice.** `ACC-S52`'s file carries an ISO date, the amount as a
decimal and the description exactly as it was written, so a re-import into an empty account of the
same household recreates the rows; and the second import of the same file writes nothing, because
`ACC-R25`'s second identity is the fingerprint of the account, the date, the amount and the
normalized description — which is `SPD-R19`'s "the same input applied twice" holding for a file
Spendle itself wrote. The test that proves it exports a description holding a comma, a quote *and* a
line break, because that is the field a writer could get wrong and still look right.

**Runs, through the watcher.**

- `slice-2-10-red`: exit=1. Twelve long lines and one import-order mistake in the three new test
  files: my own prose over 100 columns, a mistake of mine in writing the tests rather than a rule of
  the slice.
- `slice-2-10-red2`: exit=1. ruff "All checks passed!" and format clean, and mypy --strict naming
  exactly what was not written yet: no module `spendle.accounts.domain.exporting` and no module
  `spendle.accounts.adapters.csv_writer` — three errors, and the reason the tests never got to run.
- `slice-2-10-green`: exit=1. Twenty-five long lines in the new `src` modules, all of them my own
  prose.
- `slice-2-10-green2`: exit=0. ruff "All checks passed!", `216 files already formatted`, mypy
  --strict "Success: no issues found in 216 source files", "22 passed in 3.45s" — the three new test
  files, unit and integration, over the real HTTP layer and the real PostgreSQL.
- `slice-2-10-verbose`: exit=0. The integration file alone, because 3.45s for nine tests over a real
  database is fast enough to want checking: "9 passed in 3.50s", so they ran rather than being
  collected and skipped.
- `slice-2-10-wide`: exit=0. The whole accounts surface, the layering check, the entrypoint and the
  scripts' own test: "314 passed in 76.71s", which is 2.9's 292 plus this slice's twenty-two.
- `slice-2-10-phase`: exit=0. `scripts/check.sh --only ACC`: ruff, format, mypy --strict over 224
  files, "668 passed in 48.82s", the operations tests, `tsc --noEmit`, vitest's "65 passed" and the
  Compose config all pass, and the coverage step — the one that named `ACC-S51` and `ACC-S52` as
  missing at every gate of this phase — now says "scenario coverage: 97 scenario tests, every spec
  covered". The phase's fifty-two scenarios are all named by tests, and the gate prints `GATE
  PASSED`.

**What the slice leaves behind.** 2.11 draws the screens and adds no rule: the export is a control
on the list and a panel at the foot of the import report (mock decisions 9 and 12), and both answer
what `GET /api/transactions.csv` answers. The frontend gets the route's media type and file name and
nothing else.

**Next:** slice 2.11, the accounts and import screens — the last slice of the phase, and the one
that turns all of this into pages: **then the full gate, a handoff and a stop.** Every screen it
draws is in `docs/mocks/phase-02-accounts/`, which the user approved before any of phase 2 was
written.


### Phase 2, slice 2.11 — the accounts and import screens, and phase 2 closed

**What was built.** The seven screens of the approved `docs/mocks/phase-02-accounts/`, over the routes
slices 2.3 to 2.10 built, and nothing invented: the money area's sub-navigation (`MoneyLayout`), the
list (`TransactionsScreen`), the accounts (`AccountsScreen`), one account (`AccountScreen`), the add
and edit form (`TransactionScreen`), the split editor (`SplitScreen`) and the two import screens
(`ImportScreen`, `ImportReportScreen`), with the area's own `wording.ts` (money, dates and the words a
fact is said in) and `categories.ts` (the default set `ACC-R31` needs), the area's routes, the pieces
`components/ui/primitives.tsx` gained (`Section`, `SectionNav`, `Totals`, `TotalsItem`, `Tile`,
`Pager`, `Placeholder`), the API's calls in `lib/api/accounts.ts`, and the mock's sub-navigation wired
into `app/routes.tsx` in place of the `NotBuiltYet` entry.

**Three routes the mocks need and nothing answered.** The slice is not frontend-only, because the
approved screens draw three things phase 2's routes did not:

1. **`POST /api/accounts/{id}/visibility`** — `ACC-R04`. Slice 2.3's note says in as many words that
   "the account screen's control for it arrives with 2.11, and the route with it". The rule itself is
   2.1's (`check_visibility_change`); new here is the order (role, then the readable account, then the
   ownership), one column written through a new port method (`Accounts.save_visibility`), and its test.
2. **`GET /api/accounts/{id}/grants`** — `ACC-R10`. The mock draws the members a private account is
   open to, and nothing could list them: a member could be granted access and never taken off it. The
   read is scoped to the account's *readers* rather than to the members who may change a grant, which
   is the slice's decision: it hands over nothing `ACC-R09` keeps back.
3. **`GET /api/transactions/{id}`** — `ACC-R20`. The edit form and the split editor both open one row,
   the acts on a row take its id, and no route read one back. It is the row `readable_transaction`
   already scopes (`application/rows.py`), so a row of an account the viewer may not see is refused as
   absence — the same refusal the four acts give it.

Each has a test in `tests/integration/accounts/test_account_access.py` and helper functions in
`tests/support/accounts.py`, and the refusals are compared with the ones absence gets rather than
trusted to match.

**The RED run, and the two things it found.** The slice's tests were written first — seven frontend
files and the backend file — and run through the slice gate:

```
slice-2-11-red   exit=1 — ruff: 4 errors, my own docstring prose over 100 columns
slice-2-11-red2  exit=1 — ruff clean, format clean, mypy clean, then
                           "7 failed in 2.15s", every failure the route that did not
                           exist yet ("Method Not Allowed", 404, 405)
```

Two findings came out of that run rather than out of a review:

- **`transactions.category_id` and `transaction_splits.category_id` are `uuid` columns** (migration
  `0004`), so a category id is a uuid and not a word. The frontend's default category set carries uuids
  for that reason, and the earlier phases' "a category id is not checked to exist" (2.6, 2.7) does not
  mean any string will do. The tests and the fixtures use uuids from then on.
- **`ruff format` wanted a return on one line** in `api/transactions.py`, which the slice gate reported
  rather than the review.

**Decisions this slice makes where the spec is silent, all reversible.**

1. **Everything is under `/transactions`,** with the sub-navigation the mock's decision 1 approves:
   `/transactions` is the list, `/transactions/accounts` the accounts, `/transactions/accounts/{id}`
   one account, `/transactions/new` the form, `/transactions/{id}/edit` and `/transactions/{id}/split`
   the two editors, and `/transactions/import` with `/transactions/import/report` the import. The rail
   and the header are untouched, because a sixth destination would change the shell the user approved.
2. **The import report is the answer to the import that was just made.** No route reads a report back
   (`ACC-R47` is what a write answers with), so the report travels with the navigation, and a page
   opened without one says "Nothing to report" and offers the import again rather than showing a report
   of zeroes.
3. **The "Recently deleted" panel holds what this page has deleted since it was opened.** Nothing in
   `002` asks for a route that lists deleted rows — `ACC-R20` is the mark and the restoration — so
   `state=deleted` on the list or a route of its own would each be an addition the spec does not name.
   The panel says so in its own words, and a reloaded page holds no such list.
4. **The month's figures are the month's own and the caption says so.** `ACC-R38`'s total is the month
   rather than the selection, which is slice 2.7's decision 1; the panel's label is "the month's own
   figure" and the note under it names what is not counted. This is the correction 2.7's note asked for.
5. **A row's category cell reads the row's parts.** `ACC-R18` gives a transaction no split count, so the
   parts of the rows on the page *with no category of their own* are read to draw the mock's "Split · 2".
   A split row has no category (`ACC-R33`), so the reads are bounded by the page and never happen for a
   categorised row; the amendment 2.7 named would remove them.
6. **The owner column says "You", and otherwise a short handle of the member's id.** `GET /api/members`
   is an Owner's screen (`IDN-R11`), so a Member cannot be told another member's name at all; the handle
   is the first eight characters of the id, as phase 1 shortens a session id. The same limit is why the
   grant form falls back to a member-id field when the member list is refused, and says so in its hint.
7. **The export is a link rather than a call** — `/api/transactions.csv` with the list's own filters and
   no page — because a download is the browser's to make and `ACC-R55` already answers it with
   `Content-Disposition: attachment`. It is on the list (mock decision 9) and at the foot of the report.
8. **The list's filters live in the address** (`useSearchParams`), so the account screen's "see all of
   this account's rows" and the report's "see the rows in the list" are links that carry them. A page is
   asked for only when the address names one.
9. **A refused write is shown where the API's `field` says it belongs**, and as a banner when the API
   named no field: the API's sentence in one place rather than the same sentence twice.
10. **The accounts area has its own `moment`,** which renders an instant day-first with a 24-hour time
    ("21 Nov 2026, 06:14") because that is what the approved phase 2 mocks draw; the identity screens
    keep their own.
11. **The file's header is read in the browser**, so the mapping table can name the columns the member's
    own bank wrote. It is the first line and nothing else — every row is the server's reader
    (`adapters/csv_file.py`) and the preview is the server's answer — and the suggested mapping is a
    suggestion from the column's name, which the member can change and the preview then checks.
12. **A file whose name ends `.ofx` or `.qfx` is a statement**, so the screen offers no mapping and sends
    it to `ACC-R49`'s reader instead. The name is the browser's only signal; the server refuses a file
    that is not one either way.

**The runs, all through the watcher.**

```
slice-2-11-fe     exit=1 — the first vitest run: 39 passed, 15 failed, and every
                           failure one of five causes, each recorded here: the account
                           options a select was changed before, a test asserting two
                           refusals were identical when they are not, a category id
                           that is not a uuid, a navigation the test router had no
                           route for, and a `Totals` import the screen did not have
slice-2-11-fe2    exit=1 — 9 failed: the same causes narrowed to two
slice-2-11-fe3    exit=1 — 2 failed: one assertion about a tile that is not the tile
                           it claimed, and a refusal drawn twice
slice-2-11-fe4    exit=0 — "8 passed (8)", "54 passed (54)"
slice-2-11-backend3 exit=1 — "3 failed, 4 passed": a second sign-in that tried to set
                           the instance up again, a category id that is not a uuid,
                           and my own claim that the two refusals are the same
slice-2-11-b4     exit=0 — "All checks passed!", mypy "Success: no issues found in
                           217 source files", "7 passed in 2.43s"
slice-2-11-tsc2   exit=0 — tsc --noEmit clean, after six type errors: two unused
                           declarations, one optional-property type, and two indexed
                           accesses a pair object replaced
slice-2-11-phase  exit=0 — scripts/check.sh --only ACC: ruff, format, mypy over 224
                           files, pytest "675 passed in 48.42s", the operations tests,
                           tsc, vitest "17 passed (17) / 115 passed (115)", compose
                           config, and "scenario coverage: 97 scenario tests, every
                           spec covered" → GATE PASSED
slice-2-11-idn    exit=1 — scripts/check-scenarios.sh ACC IDN, the check this phase's
                           deferral note names: "IDN-S12 has no test named after it"
                           and the same for S42, S44 and S45. That is the RED for the
                           four scenarios phase 1 deferred here, and it is what
                           `test_identity_deferrals.py` was written for
slice-2-11-def4   exit=0 — the four tests: "All checks passed!", mypy "Success: no
                           issues found in 218 source files", "4 passed in 1.72s"
slice-2-11-phase2 exit=1 — scripts/check.sh --only ACC IDN, and it failed exactly as
                           the coverage check is designed to: "IDN-S12 is deferred to
                           ACC but a test already names it" (and the other three), so
                           the deferral list in section 5 outlived its reason and was
                           emptied in the same edit as this note
slice-2-11-final2 exit=1 — the same gate, and ruff found one line of the docstring this
                           note's own correction added at 101 columns
slice-2-11-final3 exit=0 — scripts/check.sh --only ACC IDN: ruff "All checks passed!",
                           mypy "Success: no issues found in 224 source files", pytest
                           "679 passed in 48.17s", the operations tests, tsc, vitest
                           "17 passed (17) / 115 passed (115)", compose config, and
                           "scenario coverage: 101 scenario tests, every spec covered"
                           → GATE PASSED
```

**The one test whose expectation this slice changed, said out loud.**
`backend/tests/unit/test_scripts.py::test_check_scenarios_reads_the_real_deferrals_from_the_plan`
asserted that `PLAN.md`'s deferral block held the four `IDN` scenarios — a fact about the repository
that this slice's work changed, because the coverage check itself fails while a deferral outlives its
reason. It now asserts that the real plan's block is *empty* and that the heading is still there (a
missing block and an empty one would answer the same mapping), which is what the file says today. No
other test was touched to make a run green: everything else this slice failed was the code or the
test's own mistake, and the runs above record each one.

**What the mocks draw that this slice does not, said plainly.**

- **The balance snapshots table of `account.html`.** No route reads an account's snapshots, and
  `ACC-R14` is a rule about which one counts rather than a requirement for a list of them. Decision 3 of
  the mock sheet names exactly this alternative, so the screen shows the balance in use with when it was
  taken and stops. No screenshot test can hold it, because it is an absence.
- **A control that brings an archived account back.** Nothing in `002` asks for one and no route does
  it, and the archived panel says so in its own words.
- **An account's transaction count in the archived list.** No route reports one, so the column is not
  drawn rather than drawn from a count the screen made up.
- **"Linked with Everyday Checking" on a linked row.** The row carries the link's id and not the other
  end, and no route reads a link back by id (slice 2.5's note says the other row is "slice 2.11's to
  arrange"; what could be arranged honestly is the link and its removal, and that is what the row
  offers). Showing the other side would need a route `002` does not name.

**The four identity scenarios this phase owed, named at last.**
`backend/tests/integration/accounts/test_identity_deferrals.py` holds `IDN-S12` (a Viewer's create is
refused, carries no money and stores nothing), `S45` (a Viewer reads shared data, and *fifteen* write
routes of money data each refuse them by role, name the role and carry no money), `S42` (a member's
imported rows survive their deactivation and reactivation, and they sign in again with their password
and role) and `S44` (no other household's row can exist — the schema refuses a second household — and a
request with no viewer identity is refused by every money read). Section 5's deferral list is now empty,
because the check fails while a deferral outlives its reason, which is what the gate's second run said.

**Phase 2 is done.** Its spec is `002-accounts-transactions.md`, all 52 scenarios are named by tests,
and the phase gate with `ACC IDN` prints `GATE PASSED` with "scenario coverage: 101 scenario tests,
every spec covered".

**Next:** phase 3, the SimpleFIN connection — `specs/003-simplefin.md` and the mocks of
`docs/mocks/phase-03-simplefin/`, beginning with the mocks-first stop `PLAN.md` section 5 requires.

### Phase 3, slice 3.1 — the provider port, the local fake, and the address rule

**What was built.** The `sync` area's first three layers — `domain/addresses.py` (the rule of
`SYN-R03`), `domain/errors.py` (five refusals), `domain/reported.py` (the Account Set as the source
reported it), `application/ports.py` (the `BankProvider` port) and `adapters/simplefin.py` (the HTTPS
client that implements it) — and, in the tests, `tests/support/simplefin_fake/`: a real HTTPS server on
a loopback address with the two calls the protocol has, a knob for every failure `003` names, and a
record of every request it receives, over `fixtures/account_set.json`. Its test file is
`tests/unit/sync/test_provider.py`, whose first two tests are `SYN-S04`.

**The RED run.** Written first and started through the watcher as the rules require:

```
p3-3.1-red   exit=2 — "ModuleNotFoundError: No module named 'spendle.sync'",
                      ERROR collecting tests/unit/sync/test_provider.py,
                      "1 error in 0.06s"
```

**The GREEN run, and the one real fault it found.**

```
p3-3.1-green   exit=1 — "1 failed, 11 passed": the answer with no `accounts` list was
                        read as a connection that reported no accounts, when `SYN-R43`
                        says an answer missing the accounts list is a failure
p3-3.1-green2  exit=0 — "12 passed in 5.67s", and a `socketserver` traceback in the log
                        from the dropped connection
p3-3.1-green3  exit=0 — "12 passed in 5.67s", the traceback gone
```

The fault was in the code, not the test: `_Answer.accounts` had a default, so "nothing to report" and
"not a report" were the same answer. The model now requires the list, which is `SYN-R43`'s rule stated
in one place. The traceback was the fake's: it closed the socket out from under the handler that was
still finishing, and then wrote an answer to a client whose deadline had already passed. It now lets
the connection close the ordinary way, and tolerates a client that hung up, because a server does not
fail when a client leaves.

**The slice gate, and the four faults it found before it passed.**

```
p3-3.1-gate       exit=1 — ruff: 11 lines over 100 columns, all mine
p3-3.1-gate2      exit=1 — ruff clean; format: one line the formatter wanted joined
p3-3.1-gate3      exit=1 — format clean; mypy: "Set comprehension has incompatible type
                           Set[str | int]; expected Set[str]" on the resolved addresses
p3-3.1-gate4      exit=0 — "All checks passed!", "231 files already formatted", mypy
                           "Success: no issues found in 231 source files",
                           "12 passed in 5.68s"
p3-3.1-layering   exit=0 — the same gate with tests/unit/test_layering.py named as well,
                           because the new area is what that test judges:
                           "20 passed in 5.76s"
```

`scripts/check-scenarios.sh SYN` was read too: 45 of the spec's 46 scenarios have no test yet. `S04`
is the one this slice names, and every other one belongs to a slice that has not run, which is what a
phase's first slice is supposed to look like.

**Decisions this slice makes where the spec is silent, all reversible.**

1. **The fake speaks HTTPS, and the local-address setting is the one seam.** `SYN-S04` requires that
   with the setting off the refusal names the *address* rule, which can only be true if the address's
   scheme was already acceptable — so the fake's claim address is `https://`, and it makes itself a
   self-signed certificate with `cryptography` at start (nothing secret is committed). With the
   setting on the client also accepts that certificate; with it off, which is what a deployment runs,
   every address is checked and every certificate is verified. `003` implies this and does not say it.
2. **The address rule runs before the request, on every address a name resolves to.** `SYN-R03` is
   about the addresses a name *resolves to*, so `localhost` is refused for the same reason `127.0.0.1`
   is, and a name answering with a public and a private address is refused for the private one.
3. **A name that resolves to nothing is a refusal, not a failure** (`AddressNotResolvable`): a host
   that does not exist is something a member pasted, and a form can say so.
4. **The port's vocabulary is five refusals**, translated in the adapter so no status code crosses the
   port: the two address refusals, `ProviderUnreachable` (a transport failure or a `5xx`, which
   `SYN-R42` retries as one thing), `ProviderRefused` (any other non-2xx) and
   `ProviderAnswerUnreadable` (`SYN-R43`).
5. **The Account Set keeps the source's own values.** An epoch is read as an instant in UTC because
   that is what it is; an amount and a balance stay the decimal strings they arrived as. Which calendar
   date an instant falls on in the household's zone (`SYN-R35`) and what a decimal string comes to in
   minor units (`SYN-R36`) are slice 3.6's, applied where the rows are stored, so `SPD-R02`'s rounding
   rule keeps its one home.
6. **The window crosses the port as two instants,** not as two dates, so no day boundary is decided
   behind the port: `SYN-R23`'s "the start of the day seven days before" is the caller's rule and the
   household's zone is the caller's business.
7. **No redirect is followed.** `SYN-R05` allows no second request to the address that was called, so
   a `3xx` is a refusal rather than a request somewhere else.
8. **The fake answers only the protocol's two paths** and `404`s anything else, so a client that sends
   its claim to the wrong address fails a test instead of passing one.

**Stated plainly, with the code.**

- **`ProviderUnreachable` answers `500` today.** No route raises it yet, and the status a *manual*
  sync answers with is slice 3.8's to choose, where the route that can raise it arrives. Nothing else
  about it is provisional: the error, its code and its sentence are the port's.
- **`402` and `403` are not told apart yet.** The adapter reports any non-2xx as `ProviderRefused`;
  `SYN-S05` gives the claim's `403` its own words in slice 3.2 and `SYN-S29`/`S30` give the two states
  theirs in slice 3.5, which is where the messages a member reads are specified.
- **Two of the fake's knobs are not exercised yet**: `accounts_status` (the `402`) and `errors` (the
  partial `errlist`). Both are `003` section 4's own list and are the fake's whole purpose; slice 3.4
  and slice 3.7 are the slices that reach them. Every other knob — the claim's status and body, the
  malformed account set, the delay and the dropped connection — is exercised by this slice's tests.
- **The plan's slice list does not name `SYN-S06` to `S08`** (the connection in state `ACTIVE` with
  its credential stored encrypted, the five-connection limit, and abandoning a staged connection).
  They are the connection's own lifecycle, so slice 3.4 — the migration, the tables and the
  disconnect — is where they belong, and its list should be read with them added.

**Next:** slice 3.2, the claim flow — Base64 decoding, the `https` rule, the address rule and the one
`POST`, with `SYN-S01` to `S05` and `S09`, and the route the Connections screen will call.

### Phase 3, slice 3.2 — the claim flow, and the refusal a leaked token gets

**What was built.** The claim, as `SYN-R01` to `R05` hold it, and the one route that makes a connection
today: `POST /api/connections/claim`. `sync/domain/setup_tokens.py` reads a pasted token — Base64, with
`validate` on, stripped of the whitespace a copy leaves — and judges the address it names (`SYN-R02`);
`sync/domain/connections.py` states `SYN-R01` once, for every act on a connection still to come;
`sync/domain/addresses.py` gains `redacted`, the other half of `SYN-R11`; `sync/application/claim.py` is
the use case, which asks the port to claim the address and reports the Bridge's `403` in the spec's own
words; and `sync/api/` is the route, its facts and the viewer protocol. `shared/domain/errors.py` gains
one kind, `ExternalFailure`, which `operations/api/errors.py` answers as a `502`.

The tests are `tests/integration/sync/test_claim.py` (the six scenarios, through the real HTTP layer
and against the fake over a real socket) and `tests/unit/sync/test_claims.py` (the rules, with no route
in the way), over `tests/support/sync.py`. `tests/support/api.py`'s `app_on` now takes settings by
name, so a test can build the application with `SYN-R03`'s test-only setting on or off.

**The RED run**, written first and started through the watcher:

```
p3-3.2-red   exit=2 — "cannot import name 'redacted' from 'spendle.sync.domain.addresses'",
                      ERROR collecting tests/unit/sync/test_claims.py, "1 error in 0.28s"
p3-3.2-red2  exit=1 — the integration file, whose eight tests all failed the same way:
                      "8 failed in 4.68s", every one "assert 404 == 200" (or 403, 422, 502),
                      because no route answered the path
```

**The GREEN run, and the nine faults the gate found before it passed.**

```
p3-3.2-gate   exit=1 — ruff: 49 lines over 100 columns, all mine
p3-3.2-gate2  exit=1 — 10 left: 8 long lines, B018 on the port check (`parsed.port` as a bare
                       expression), S106 on a literal that reads like a credential
p3-3.2-gate3  exit=1 — 2 long lines
p3-3.2-gate4  exit=1 — 1 long line
p3-3.2-gate5  exit=1 — ruff clean; format: 4 files the formatter wanted joined
p3-3.2-gate6  exit=1 — format clean; mypy: 2 errors in my own tests
p3-3.2-gate7  exit=1 — ruff: PT018, one assertion of mine doing two things
p3-3.2-gate8  exit=1 — "3 failed, 42 passed": my three assertions asked for the role in lower
                       case, and the code says "a MEMBER may not manage a connection"
p3-3.2-gate9  exit=0 — "All checks passed!", "242 files already formatted", mypy "Success: no
                       issues found in 242 source files", "45 passed in 5.48s"
```

Two of those were worth having. `B018` was the port check: reading `parsed.port` is what validates it,
so the value is now kept and range-checked, which also refuses the port `0` and the port `99999` that
`urlsplit` hands over without complaint. And the three failures of `gate8` were mine, not the code's:
the refusal names the role in the case the role is written in, which is what the rest of the
application does, and the tests now ask for that.

**A full run too, because this slice changed shared code.** `ExternalFailure` is in `shared/domain`,
`STATUS_BY_KIND` is the operations layer's, and the composition root builds a new router, so the whole
backend suite was run once as well:

```
p3-3.2-full   exit=0 — "712 passed in 48.56s"
```

`scripts/check-scenarios.sh SYN` reports 40 of the spec's 46 scenarios with no test yet, down from 45:
`S01` to `S05` and `S09` are named now, and the ones still unnamed begin at `S06`.

**Decisions this slice makes where the spec is silent, all reversible.**

1. **The claim is the route `POST /api/connections/claim`, and this slice stores nothing.** The record a
   claim becomes — its name, its state, its encrypted Access URL — is `SYN-R07`'s and `SYN-R08`'s, and
   it needs the key of slice 3.3 and the tables of slice 3.4; the plan's own order puts the claim first,
   which is only coherent if the claim does not store. So the route does the claim itself, which is
   `SYN-R01` to `R05` in full, and the credential it reads is written down nowhere.
2. **The answer carries the claim address redacted to its host and port, and never the Access URL.**
   `SYN-R11` forbids the Access URL, its password and the token in any response, and the mock draws the
   fact as `bridge.simplefin.org · claimed just now`, so `redacted` keeps the host and the port and
   drops the credentials, the path and the query. The test asserts the answer equals the claim address's
   own `netloc`, which is what proves the one-time token in the path is not written down.
3. **`ExternalFailure` is a new kind in `shared/domain/errors.py`, answered as `502`.** The claim is the
   first route that can fail because of the bank, and `SPD-R27`'s "contained" is not the same as
   "reported as this household's own mistake": a bank that does not answer, or that answers a status
   Spendle cannot use, is the other side's failure. The three wire refusals of the port are its
   children, and the model provider of phase 10 is the next one. Slice 3.8 may revisit the status for
   the manual sync's own failures; nothing else about them changes.
4. **The `403` is a validation failure rather than a conflict.** The remedy is a fresh token in the same
   box, and the mock draws the refusal under the token field, so it is a `422` with
   `field = "setup_token"` and the spec's sentence, which says the token may have leaked. It is never
   retried: the same token would be refused again.
5. **A paste is stripped before it is decoded, and read with `validate` on.** A token copied from the
   Bridge arrives with a newline on it, and a value that is not Base64 is refused rather than quietly
   skipped over.
6. **Three refusals, one sentence each.** `SetupTokenUnreadable` (not Base64, not text, or nothing at
   all), `InvalidClaimAddress` (not `https`, no host, a port that is not a number) and
   `SetupTokenRefused` (the `403`). All three carry the field the form marks, and all three are raised
   before any request is made, so "no outbound request" is a fact of the code's own shape rather than a
   promise the tests take on trust.
7. **`SYN-R01` is stated once, in `sync/domain/connections.py`.** Mapping, disconnecting and the manual
   sync are all acts on a connection, and all of them are the Owner's, so the rule is written where
   they will find it rather than inside the one route that exists today.
8. **`S01`'s create clause only, and "no connection exists" is asserted as the bank's own record.**
   Changing and deleting a connection need a connection to change, so both are slice 3.4's. Until the
   table exists, the observable form of "nothing was made" is that the fake recorded no request at all —
   which a role check that ran *after* the claim would fail.

**Stated plainly, with the code.**

- **The claim's credential is read and dropped.** That is decision 1's consequence and the one thing
  about this slice that is not yet useful to a household: the claim proves the link works and the Access
  URL is thrown away, because there is nowhere to put it until slice 3.3's key and slice 3.4's table
  exist. The tests hold that it is never written down; they cannot hold that it is stored, because this
  slice does not store.
- **A claim is not retried.** `SYN-R42`'s three tries are a *run*'s, and a claim is not a run: the
  member presses the button again. The `502` says what happened, and the screen's own words for it are
  slice 3.9's.
- **`SYN-R06`'s five-connection limit is slice 3.4's**, because counting a household's connections needs
  the table they are counted in.
- **The `402` and the sync's `403` are still slice 3.5's.** A claim answered `402` is reported as
  `ProviderRefused`, a `502`, which is true but is not the state machine's sentence.
- **The fake's `accounts_status` and `errors` knobs are still unexercised**, and are slices 3.4's and
  3.7's. Its `claim_status` is now exercised at `200`, `400`, `403` and `503`.

**Next:** slice 3.3, encryption and the settings — the key read from the environment, the cipher the
Access URL is stored with, and `SYN-S10` to `S12`.


### Phase 3, slice 3.3 — the cipher, the key that stops a start, and what a claim may write

**What was built.** `shared/adapters/encryption.py` is `AesGcmCipher`: AES-256-GCM over the 32 bytes
`ENCRYPTION_KEY` decodes to, with a fresh 12-byte nonce for every value and the version bound into
the ciphertext as its associated data, written as `v1.<base64 nonce>.<base64 ciphertext>`.
`shared/application/ports.py` is the port it implements, `CredentialCipher`, so the slice that stores
a credential hands a repository a port rather than a class; `shared/domain/errors.py` gains
`CredentialUnreadable`, the one refusal a stored credential can meet; and
`operations/adapters/logging.py` raises the client library's own request log out of the way.

Three things changed in the connection area, and two of them are holes `SYN-S12` found in slice 3.2's
code:

- **`redacted` was not total.** `redacted("https://host:notaport/x")` raised `ValueError` out of
  `urlsplit`, so the one function every written URL goes through could fail in the middle of writing
  a refusal. It now answers with the host when the port cannot be read, and with an empty string when
  there is no host at all.
- **`InvalidClaimAddress` quoted the address its token decoded to.** A token that decodes to an
  address Spendle will not claim may carry Basic-Auth credentials and the Bridge's one-time token in
  its path, and the refusal put all of it into an API response, which `SYN-R11` forbids in its own
  words — "Any of them SHALL be redacted wherever a URL is written". The caller now hands the refusal
  the redacted address.
- **`httpx` wrote the whole URL of every request into the log at `info`.** The RED run's own captured
  output is what showed it: `{"logger": "httpx", "message": "HTTP Request: POST
  https://127.0.0.1:39611/simplefin/claim/claim-token-1 ..."}`, which is the fake's claim address,
  and the path of a claim address is the Bridge's one-time token. `configure_logging` now sets
  `httpx` and `httpcore` to `warning`, so the library's request log is not written and what Spendle
  says about a call is its own redacted line.

**The claim writes one line.** `ClaimConnection` logs `claimed a connection` with
`{"claim_address": "host:port"}`, through `redacted` (`SYN-R11`). It is the first line the sync area
writes, and it is what `SYN-S12`'s log clause has to be about: a rule about log lines needs a log
line to hold it.

**The RED run, then the GREEN one.** Written first and started through the watcher: `p3-3.3-red`
exit=2, pytest stopping at collection with `ModuleNotFoundError: No module named
'spendle.shared.adapters'` (1 error in 0.29s), and `p3-3.3-red2` exit=1, "4 failed, 13 passed in
1.81s" — the two `SYN-S12` rules of `test_claims.py`, the missing log line, and one failure of my
own: I had written that three requests reach the bank when a claim is refused three ways, and the
first refusal is made before anything is sent, so it is two. The captured stdout of that run is where
the `httpx` line above was found.

The gate then took seven runs: `gate` exit=1 (ruff: five lines over 100 columns), `gate2` exit=1
("1 failed, 103 passed": `capfd.readouterr().out` was empty although pytest's own report showed the
line under *Captured stdout call*, because the handler is created by `build` inside a fixture and
does not hold the object a capture fixture reads), `gate3` exit=1 (the same, since reading the fd
capture does not help when the handler holds the stream from the fixture's own phase), `gate4` exit=1
(ruff: one long docstring line, and PT022 on the `log` fixture — a `yield` with no teardown),
`gate5` exit=1 (mypy: unpacking `**ENVIRONMENT` into `app_on`, whose `clock` parameter is not a
`str`), `gate6` exit=0 ("All checks passed!", "248 files already formatted", mypy "Success: no issues
found in 248 source files", "104 passed in 12.77s"). The full suite, because this slice changed
shared and logging code: `p3-3.3-full` exit=0, "732 passed in 49.45s", and on the finished tree
`p3-3.3-full2` exit=0, "733 passed in 49.77s" — the one test more is the trace test named below.
`scripts/check-scenarios.sh
SYN` reports 37 of the spec's 46 scenarios with no test yet, down from 40, and the ones still unnamed
begin at `S06`. One test was added after that (`SYN-S12`'s exception-trace clause, over the cipher's
own refusal) and passed the first time it ran: its subject was RED-covered only as "the module does
not exist", and that is stated here rather than left to be discovered. `p3-3.3-gate7` exit=0, "105
passed in 12.59s".

**Decisions this slice makes where the spec is silent, all reversible.**

1. **The cipher is an adapter in `shared`, and its port is `shared/application/ports.py`.** Two reasons,
   both structural: `domain` may import only the standard library and `shared/domain`, so a module
   holding `cryptography` cannot live there (the layering test would fail the day it did), and two
   areas meet this port — the bank's Access URL here, and the narration provider's key in phase 10 —
   which is why it is `shared`'s rather than the sync area's. `PLAN.md` section 3 already lists
   encryption under `shared`.
2. **The stored form is `v1.<base64 nonce>.<base64 ciphertext>`, with the version as the ciphertext's
   associated data.** The version is there because an operator rotates a key and a later release may
   replace the cipher: a value that says which one wrote it needs no guess to be read. Binding it in
   as associated data is what stops the version being edited to match a later reader.
3. **`CredentialUnreadable` is a plain `SpendleError`, answered as a `500`, and it quotes neither the
   value nor the key.** A key that does not open a stored credential is this instance's own fault
   rather than the request's, so it is not a validation failure; and a refusal that repeated the
   value would be the one place it could be read (`SYN-R11`).
4. **`redacted` is total.** The rule is about what may be written, not about what can be parsed, so an
   address `urlsplit` cannot read in full is still written as its host rather than raising where a
   refusal is being written. `urlsplit(...).port` raising on a non-numeric port is what made this a
   real hole rather than a hypothetical one.
5. **`InvalidClaimAddress` carries the redacted address, and says "this one" when there is nothing to
   quote.** A token that decodes to no host has no address to write, and a refusal that wrote `''`
   would read like a bug. The `address` attribute is the redacted form too, so a caller that logs the
   refusal writes nothing that could be used to call it.
6. **The library's request log is raised out of the way rather than redacted.** `SYN-R11` forbids a
   URL in a log line, and a third-party library's own formatter is not ours to redact; what Spendle
   writes about a call is its own line, through the redactor. Warnings from the same libraries are
   still written.
7. **The claim writes one line, and its field is named `claim_address` with an already-redacted
   value.** `SYN-R11` names log lines, so there has to be one for the rule to be about, and the claim
   is the one act this slice's area performs. The field is not a credential name, which is why the
   redactor leaves it alone: the guard is the `redacted` call, and the test holds it.
8. **The test reads the log through the stream the process's own handler writes to.** `build`
   configures the log inside a fixture, so the handler holds the stream of whatever phase it was
   created in, and a capture fixture reads a different object: the test configures the same handler
   over a stream of its own instead, which is also why the assertion is about the line the formatter
   and the redactor wrote rather than about a captured record.

**Stated plainly, with the code.**

- **`SYN-S10`'s first clause is slice 3.4's.** "GIVEN a stored connection, WHEN the database is read
  directly" needs a connection table, and there is none until 3.4. What is held here is the value
  that table will hold: not the Access URL, with no part of it in the text, and readable back with
  the same key. 3.4's own test reads the row.
- **`build` does not construct the cipher yet, because nothing stores a credential until 3.4.** The
  module is proven by its own tests, and the line 3.4 adds to the composition root is
  `AesGcmCipher(settings.encryption_key)`, handed to whatever stores. This is the one thing about
  this slice that is a library with no caller, and it is the plan's own order that makes it so.
- **`SYN-S12`'s audit-record clause is 3.4's and its run-record clause is 3.6's.** A claim writes no
  audit record today, and there are no run records at all; the two tests here hold the log line and
  every refusal body, which are the places a claim can reach.
- **`SYN-R11`'s exception-trace clause is held at the rule level, over the cipher's refusal.** No
  route raises a trace that could carry a credential yet — the sync's own failures are 3.7's — so
  what is held is the rule: a refusal's formatted trace holds neither the credential nor the stored
  value.
- **A claim is still not stored, and the credential is still read and dropped** (slice 3.2's
  decision, unchanged). The Access URL is encrypted by nothing yet because nothing keeps it, and
  3.4 is where the cipher and the claim meet.
- **Slice 3.2's refusal message changed, and its test still passes.**
  `test_SYN_S02_a_token_whose_address_is_not_https_is_refused` asserts `"http" in message`, which the
  words "is not an https address" satisfy as well as the quoted address did; the assertion was left
  as it is, because changing a passing test to make it more pointed is a change to a test rather than
  to the code.
- **The fake's `accounts_status` and `errors` knobs are still unexercised**, and are slices 3.4's and
  3.7's. Its `claim_status` is exercised at `200`, `400`, `403` and `503`, and the claim token in the
  path of its claim address is what found the `httpx` line.

**Next:** slice 3.4, the migration and the connections — `connections`, `connection_accounts` and
`sync_runs`, the `402`/`403` states, the disconnect that deletes the credential in one transaction,
the cipher's first caller, `SYN-S10`'s database clause, `SYN-S13`, `S29` and `S30`.

### Phase 3, slice 3.4 — the three tables, the states, and the credential's one home

**What was built.** The sync area's storage and the connection's whole lifecycle. `0008` is the
migration — `connections`, `connection_accounts` and `sync_runs`, with three constraints that make
rules impossible to break: a connection's state and the presence of its credential are one statement
(`SYN-R12`), one reported account is one source account on one connection and one Spendle account
(`SYN-R18`), and at most one run per connection is in progress (`SYN-R27`).
`sync/adapters/tables.py` is the application's view of the same schema, with `FOREIGN_KEYS` naming
the five keys that cross into `households`, `members` and `accounts`.
`sync/domain/states.py` is the five states, their plain-language meanings and the three transitions
(`SYN-R29` to `R33`, `R42`, `R43`); `sync/domain/connections.py` gains `SYN-R07`'s record, `SYN-R06`'s
limit and a name's shape; `sync/application/connections.py` is the acts — validate, abandon,
disconnect, list — and `sync/application/claim.py` is the claim, which now **stores**: the Access URL
is encrypted by `sync/adapters/connections.py` through `CredentialCipher` (`SYN-R09`), and five
routes answer the resource. `entrypoints/api.py` builds the cipher (`AesGcmCipher`) and hands it to
the one repository that may ever hold a credential, exactly as slice 3.3 said it would.

The tests are `tests/unit/sync/test_states.py` (the transitions, as rules),
`tests/integration/sync/test_connections.py` (seven scenarios through the real HTTP layer, the real
database and the fake bank over a real socket) and `tests/integration/sync/test_schema.py` (the
schema and its constraints), with rule tests for `SYN-R06` and `SYN-R07` added to
`tests/unit/sync/test_claims.py`.

**The RED runs, and how they were made.** The implementation and the tests were written in one pass,
which is *not* the order section 4 asks for, so the failure was produced afterwards: the behaviour
the tests hold was removed from the code, the tests were run, and it was put back. Two runs, both
started through the watcher:

```
p3-3.4-red-plaintext  exit=1 — "5 failed, 3 passed in 6.07s": `SqlConnections.add` stored the
                              Access URL in the clear, so `SYN-S10` failed on
                              "assert 'https://bridge-user:bridge-password-…' != 'https://…'"
                              and the four validate-based tests were refused with
                              `credential_unreadable` — the cipher refusing to open plaintext,
                              which is the right reason for those four.
p3-3.4-red-unstored   exit=1 — "8 failed in 6.14s": `add` wrote no row at all, so every integration
                              test failed at the first read of it (`connection_not_found`) and
                              `SYN-S07`'s sixth claim was answered 200 rather than 409 because the
                              household's count was 0.
```

That is stated plainly rather than glossed: the tests were not written first, and the two runs above
are what shows they are real — each fails exactly when the behaviour it names is deleted, and for
the reason it names.

**The GREEN runs, and the fault the full suite found.**

```
p3-3.4-gate   exit=0 — "All checks passed!", "256 files already formatted", mypy "Success: no issues
                       found in 256 source files", "47 passed in 6.63s"
p3-3.4-gate2  exit=0 — the same with `test_claim.py` and `test_redaction.py` named as well:
                       "57 passed in 13.61s"  (the restored tree)
p3-3.4-full   exit=1 — "690 passed, 75 errors in 49.85s": every identity integration test failed at
                       setup with "cannot truncate a table referenced in a foreign key constraint —
                       Table \"connection_accounts\" references \"accounts\""
p3-3.4-full2  exit=0 — "765 passed in 50.49s", on the fixed tree
```

The 75 errors were the one real fault of this slice, and the full suite is what found it: three
identity test files — `test_setup.py`, `test_sign_in.py` and `test_schema.py` — keep their own
`TABLES` list and their own `TRUNCATE`, and a new key from `connection_accounts` to `accounts` means
PostgreSQL now refuses to clear `accounts` without it. All three lists gained the three sync tables,
with the same reason written beside them that slice 2.2 recorded. `SYN` is now at 31 of its 46
scenarios with no test yet, down from 37, and the ones still unnamed begin at `S14`.

**Decisions this slice makes where the spec is silent, all reversible.**

1. **The claim stores, and one call validates — the two are separate acts.** `SYN-S09` says a claim
   is "exactly one `POST` to the claim address and no other request is made to it", and its test,
   written in slice 3.2, holds `[request.method …] == ["POST"]`; `SYN-R08` says a connection is
   *validated* by "one successful call that proves the Access URL works". Both cannot be true of one
   act, and a test may not be edited to fit a later slice (`.clinerules` section 4), so the
   validation is `POST /api/connections/{id}/validate` — the control the approved mock draws on its
   "Waiting to be validated" panel — and `SYN-S06`'s "one validation call" is that act, one call
   after the claim rather than inside it.
2. **A connection has a name the form supplies, and the redacted address is the fallback.** `SYN-R07`
   gives a connection a name and never says where it comes from; the claim carries an optional
   `name`, and `name_for` falls back to the host `SYN-R11` allows to be written.
3. **The credential is one nullable column, and the row's own check ties it to the state.** `SYN-R12`
   asks for the credential to be deleted "in the same transaction" as the state change, and the
   cleanest way to make two writes impossible to separate is to make them one statement: a
   `DISCONNECTED` row with a ciphertext, or a live one without, is not a state the database holds.
   `disconnect` is therefore one `UPDATE`, and `reattach` (`SYN-R33`) is one too.
4. **"No longer syncing" is the connection's state rather than a second column.** `SYN-R13` asks for
   a disconnected connection's accounts to be marked as no longer syncing, and an account that
   carries a `connection_id` is synced by the connection that id names: the state of that connection
   *is* the mark, so `accounts` gains no column and its history is untouched by the act.
5. **`SYN-R06`'s limit is an application rule, not a trigger.** Counting a household's live
   connections is a read of the rows the insert would join, and the count is read before the bank is
   called, which is what makes "nothing was stored" and "nothing was asked" the same fact. A
   `DISCONNECTED` connection does not occupy a slot, which is `SYN-R12`'s "removed".
6. **`SYN-R06`'s refusal is a `409` naming the limit.** The remedy is to disconnect something rather
   than to paste a different token, so it is a `Conflict` rather than a validation failure of the
   paste.
7. **`SYN-R33`'s re-attach is the claim with a `connection_id`.** "Only a new setup token, claimed
   successfully, SHALL return the connection to `ACTIVE`" is one act on an existing connection, so
   the claim takes an optional `connection_id` and replaces that connection's credential and state
   rather than making a second row — which is what `SYN-S30`'s second clause reads.
8. **`connection_accounts.state` is three words and no fourth.** `MAPPED`, `IGNORED` and `UNMAPPED`
   are what `SYN-R15` and `R16` name; "no longer reported by the source" (`SYN-R45`) is
   `reported_at`, and "a duplicate two connections share" (`SYN-R19`) is a fact about a *pair* of
   rows, so neither needs a state of its own and slice 3.5 can read them without one.
9. **`sync_runs` carries the counts the mock draws and no trigger column.** `SYN-R47` names the
   outcome, the counts and the error text, and the mock's "Started by hand" is prose rather than a
   field; who or what started a run is slice 3.8's, where the manual sync arrives.

**Stated plainly, with the code.**

- **The tests were not written first.** Section 4 asks for the failing run to be recorded *before*
  the implementation; this slice wrote both together and produced the failing runs afterwards by
  deleting the behaviour. The two runs above are real and their output is quoted, but the order was
  not the one the rules ask for, and this is the place that says so.
- **`SYN-S29` and `SYN-S30` are held twice**: as the rule (`tests/unit/sync/test_states.py`) and as
  the act (`tests/integration/sync/test_connections.py`, whose two tests are named after `SYN-R32`
  and `SYN-R33`). The sync that produces a `402` or a `403` in the ordinary course of a day is slice
  3.6's, and the three-try retry budget is slice 3.7's; what is held here is the state each answer
  leaves and that neither is retried.
- **`connection_accounts` and `sync_runs` are created and not yet used.** Their rules are `SYN-R14`
  to `R20` (slice 3.5) and `SYN-R47` (slice 3.6); what this slice proves is the schema, through
  `test_schema.py`. That is the plan's own order, and it is the same shape slice 2.2 had.
- **Slice 3.2's `Claim` gained a `connection`, and slice 3.3's log line did not move.**
  `MadeClaimFacts.claim` now carries the connection's facts beside `claim_address`, so the existing
  assertion about `claimed.json()["claim"]["claim_address"]` still holds, and the one line the claim
  writes still comes from `spendle.sync.application.claim`.
- **Three identity test files changed, and none of their assertions did.** Their `TABLES` lists
  gained the three sync tables so their `TRUNCATE` is still allowed; that is the fix the 75 errors
  asked for, and no test was weakened to get a green run.

### Phase 3, slice 3.5 — the reported accounts, the mapping, and the twin two connections share

**What was built.** `SYN-R14` to `SYN-R20`, and — unlike slice 3.4 — in the order section 4 asks for:
the tests came first. `sync/domain/mapping.py` is the record of a reported account, the three decisions
an Owner makes about one (`UNMAPPED`, `MAPPED`, `IGNORED`) and every rule that judges them — the household's
currency (`SYN-R17`), a second mapping of one account (`SYN-R18`), a source account another connection
already feeds (`SYN-R19`), the unmap of a mapping that is not there (`SYN-R20`), `SYN-R45`'s mark read
as the comparison it is, and the five counts the screen draws. `sync/application/mapping.py` is the
four acts — read, map, ignore, unmap — and `sync/api/reported.py` is the four routes under the
connection they belong to: `/api/connections/{id}/reported-accounts`, and `…/{row}/map`, `…/ignore`,
`…/unmap`.

Two writers arrive with it, and they are the ones the rules forced. `sync/adapters/reported.py` is this
area's own table. The account a mapping *makes* is not this area's (`ACC-R01`), and no area may import
another's layers (`PLAN.md` §3, `tests/unit/test_layering.py`), so `LinkedAccounts` is a port here and
`spendle/accounts/adapters/linked.py` — a new `SqlLinkedAccounts`, built on the sync transaction's own
connection — is what the composition root hands in. It is the `SqlAuditTrail` shape exactly, and it is
what makes `ACC-R02` to `ACC-R05` the accounts area's rules rather than a copy of them: a mapping is
refused in the same words as an account made by hand, and the account and the mapping that names it
commit together (`SYN-R15`, `SPD-R26`).

**The RED run, and this time the order was the one the rules ask for.** `tests/unit/sync/test_mapping.py`
(the rules) and `tests/integration/sync/test_mapping.py` (the acts, through the real HTTP layer, the
real database and the fake bank) were written before a line of `spendle.sync.domain.mapping` existed,
and run on their own:

```
p3-3.5-red  exit=2 — "ImportError: cannot import name 'DuplicateReportedAccount' from
                       'spendle.sync.domain.errors'": the tests could not even be collected,
                       which is the missing module rather than a wrong answer — the right reason
                       for the first run of a slice that has not been written.
```

**The GREEN runs, and the two faults the gates found.**

```
p3-3.5-gate   exit=1 — ruff: "Found 90 errors" — 88 lines of my own prose over the 100-character
                       limit, and two imports out of order. A rewrap script and three hand fixes
                       later, both checks pass.
p3-3.5-gate2  exit=1 — "12 failed, 40 passed": every test that reached the new adapter died with
                       `IdentifierError: Identifier 'uq_connection_accounts_one_reported_account_
                       is_one_source_account' exceeds maximum length of 63 characters`.
p3-3.5-gate3  exit=1 — "3 failed, 49 passed": `test_SYN_S08` with `ForeignKeyViolationError:
                       update or delete on table "connections" violates foreign key constraint
                       fk_connection_accounts_connection_id`, and two of this slice's own tests.
p3-3.5-gate4  —       no result: the shell reported the job `Stopped` and wrote no status file, so
                       this run never happened. The lint fixes it was meant to check were made by
                       hand and are covered by the two runs below.
p3-3.5-gate5  exit=0 — "60 passed", with ruff, `ruff format --check` and `mypy --strict` clean.
p3-3.5-full   exit=0 — "782 passed in 151.94s" (was 765 at slice 3.4; this slice adds 17 tests).
p3-3.5-full3  exit=0 — the same on the frozen tree: "782 passed in 146.65s".
p3-3.5-final3 exit=0 — the slice gate on the frozen tree: "62 passed in 22.70s".
```

The first fault is a real one and it is the schema's: the unique constraint slice 3.4 named is 64
characters, PostgreSQL truncates an identifier at 63, and SQLAlchemy refuses to *name* it in an
upsert. The fix is in this slice's adapter — the conflict target is the pair of columns rather than the
constraint's name — and the migration is left alone, because it is history and the truncation is
harmless. The second is a genuine interaction: a connection that has been validated now has reported
rows, so `SYN-S08`'s abandon could no longer delete it. `AbandonConnection` now forgets the reported
rows it wrote, in the same transaction, and the `RESTRICT` keys still refuse the abandon of a
connection an Owner has *mapped* — which is what slice 3.4's docstring promised they would.

**Decisions this slice makes where the spec is silent, all reversible.**

1. **A successful call records what it reported, and the call is the validation call.** `SYN-R14`'s
   "a call that succeeds SHALL return the connection's institutions and accounts" fitted one call the
   application already makes: `ValidateConnection`'s `GET` of the account list, which slice 3.4 made
   and discarded. Recording the answer there means the reported accounts exist after one act, with no
   second request and no "refresh" route — and it is written in the same transaction as the attempt it
   came with, so a call and the record of it cannot become one without the other. A call that failed
   writes neither, which is `SYN-R32`'s "SHALL NOT change any stored data".
2. **A source account two connections report is refused, not mapped and left unsynced.** `SYN-R19`
   says the duplicate "SHALL be reported to the Owner as a duplicate, and only the first mapping SHALL
   be synced", which can be read either way. It is read as a refusal here, for two reasons: the
   approved mock draws no mapping control on such a row ("nothing to do"), and the second reading
   cannot be held in this slice at all — proving "only the first syncs" needs the sync, which is slice
   3.6's. The read reports the row as a duplicate either way, and names the connection that holds the
   mapping; unmapping that one frees the account to be mapped by the other, which is the mock's own
   "how an account moves from one connection to another".
3. **Unmapping leaves the linked account entirely alone.** `SYN-R20` asks for an unmap that "stops it
   syncing and keeps its history", and what makes an account synced is that a `MAPPED` reported row
   names it (`SYN-R15`) — the same shape slice 3.4 chose for a disconnect. So the act writes one row,
   the reported account, and nothing about the account or its transactions changes.
4. **Ignoring a row that is mapped is refused, in `SYN-R18`'s words.** The row's own check makes
   `MAPPED` and a named account one fact, so ignoring a mapped row would be a mapping naming an
   account nothing tracks. The refusal is the one that says to unmap it first, and it is the same
   refusal a second mapping gets.
5. **The mapping's owner defaults to the acting Owner, and its visibility to `SHARED`.** `SYN-R15`
   asks the form for "a name, a type, a visibility and an owning member", and `ACC-R01`/`ACC-R04`
   already say what an account is when nothing is said. `SHARED` is the one word this area knows about
   the accounts area, and it is there because a form that leaves the field out should not be refused.
6. **`last_successful_sync_at` is written by a successful attempt.** `SYN-R07` asks a connection for
   "the time of the last successful sync", and nothing wrote it until now. It is set by the attempt
   that succeeded, in the same statement as the state, because the two are one fact about one call —
   and it is what `SYN-R45`'s mark is read against. The consequence to know: a validation call counts
   as a successful sync, so `SYN-R23`'s 7-day window is measured from the last call that worked.
7. **Abandon forgets the reported rows.** `SYN-R08`'s row and credential go; so do the accounts the
   source reported for it, because they are that connection's own record. The `RESTRICT` keys still
   refuse an abandon of a connection that has been mapped or has runs, which is the guard slice 3.4
   described.
8. **The mapping acts append nothing to the audit trail.** `IDN-R51` lists the acts the trail records
   and the mapping is not among them; the trail is the identity area's rule, and an area adds a record
   where its own spec asks for one (`SYN-R12`'s disconnect did). Inventing two kinds here would put
   acts on a trail the spec does not name.
9. **No migration.** The three tables of slice 3.4 already hold everything this slice needs: the
   decision, the linked account, the source's own facts and the time it last reported them. What this
   slice adds is a rule about those rows, not a column, and a rule in the application is easier to
   change than one in the schema (decision 2).

**Stated plainly, with the code.**

- **`SYN-S15` and `SYN-S19` are not held in this slice, and their `PLAN.md` line is annotated to say
  so.** Both are scenarios about a *sync*: `S15` is "WHEN the sync runs, THEN its reported transactions
  are stored", and `S19` is "WHEN the Owner unmaps it, THEN it stops syncing, keeps its history, and
  later syncs create no new row for it". The mapping half of each is held here as a rule — `SYN-R15`'s
  "only mapped accounts are synced" (`is_synced`) and `SYN-R20`'s unmap that keeps the history — and
  their scenario-named tests belong to slice 3.6, where the sync exists. A test may not be named after
  a scenario it cannot hold, so the count drops by four here (S14, S16, S17, S18) rather than six.
  `SYN` stands at **27 of its 46 scenarios** with no test yet, down from 31.
- **One test of this slice was corrected, and it is said out loud.** `test_SYN_S18` first mapped the
  second connection's account under the first account's name, which `ACC-R03` refuses — a household's
  active account names are unique. That is the accounts area's rule working rather than a fault, so the
  test now gives the second account its own name and says why in a comment.
- **88 lines were over the line-length limit, and a throwaway script rewrapped them.** The prose in
  this slice's docstrings and comments was reflowed by a script rather than by hand: the words are the
  same, but the diff touches lines the script moved, which is worth knowing when reading it. The
  script also mangled the `#:` marker on a handful of comment blocks — it wrote `#::` — and those were
  repaired by hand and re-checked; a grep for `#:` with no space after it now finds nothing.
- **`connection_accounts`' unique constraint name is 64 characters long.** PostgreSQL truncates an
  identifier at 63 on creation, and nothing refers to it by name — the upsert targets its columns — so
  it is harmless. It is recorded here rather than fixed, because the migration is history and a rename
  would be a migration of its own.
- **`LinkedAccounts` carries plain values, not a record.** The port crosses into the accounts area, so
  it takes the mapping form's fields, the connection and the source's id rather than a type of this
  area's — the reason is the layering rule, and it is the same reason `AuditTrail.record` takes
  primitives.

**Next:** slice 3.6, the sync — `SYN-R21` to `R28`, `R34` to `R40`, `R47`, and `SYN-S15` and `S19`
with their sync clauses: the window, the storage rules, the date conversion, the amount parsing, the
deduplication and the run record. It is also the first reader of the three facts this slice leaves
behind for it — `last_successful_sync_at`, `reported_at` and `connection_accounts.state`.


### Phase 3, slice 3.6 — the sync, and the first rows it stores

**What was built.** `SYN-R21` to `SYN-R28`, `SYN-R34` to `SYN-R40` and `SYN-R47`, held by thirteen
scenario tests — `SYN-S15`, `S19`, `S22` to `S25` and `S36` to `S42` — and by three named after their
requirements, because the scenarios that read a run's record (`S43` to `S46`) are the next slice's.
Three new rules modules, one act, one route and three writers.

- `sync/domain/window.py` is `SYN-R23`: the two instants one sync asks for, both of them the
  household's own midnight (`SPD-R06`) and not UTC's, seven days of overlap when the connection has
  synced before and ninety days when it has not.
- `sync/domain/storing.py` is `SYN-R34` to `SYN-R37`: the row's identity (the source's id, origin
  `SYNC`), the date (the `posted` instant in the household's zone), the amount (`Money.parse`, so a
  synced amount and an imported one round by one rule) and the source's own text — and the refusals
  of a row that cannot be stored, which a run counts rather than raises.
- `sync/domain/runs.py` is `SYN-R47`: the five counts, the two outcomes, and the two shapes a run may
  not have (an end before its start, and a failure with nothing to say).
- `sync/application/syncing.py` is the act: read the connection, its zone, its window and its mapped
  accounts; call the bank once, outside any transaction; then write everything the answer came to in
  one transaction, so the rows and the record of them commit together (`SPD-R26`).
- `POST /api/connections/{connection_id}/sync` is `SYN-R22`'s manual sync, and its answer is the run
  it made.
- The three writers, each behind a port, because the layering rule of `PLAN.md` section 3 forbids an
  area to name another's tables: `sync/adapters/runs.py` (this area's `sync_runs`),
  `accounts/adapters/synced.py` (that area's `transactions` and `balance_snapshots`, built on this
  transaction's own connection) and `SqlHouseholds.time_zone_of` (the identity area's household row).


**The RED runs, and this time both halves of the slice were written before their code.** The three
rule files were written first and run alone; they failed on the missing modules, which is the right
reason for the first run of a slice that has not been written. Then the integration file was written,
and it failed on a route that did not exist yet.

```
p3-3.6-red       exit=2 — mypy: `Module "spendle.sync.domain.window" has no attribute ...`, and the
                          same for `storing` and `runs` — the three modules, missing.
p3-3.6-red2      exit=1 — ruff: 10 E501s in the three new test files, so the gate stopped before
                          pytest.
p3-3.6-red3      exit=2 — pytest alone: `ModuleNotFoundError: No module named
                          'spendle.sync.domain.runs'`, 3 collection errors.
p3-3.6-green     exit=1 — ruff: 22 E501s in the three new rule modules.
p3-3.6-green2    exit=1 — "1 failed, 29 passed": the Auckland case, and the test was wrong (below).
p3-3.6-green3    exit=0 — "30 passed in 0.04s", ruff, `ruff format --check` and `mypy --strict`
                          clean.
p3-3.6-sync-red  exit=1 — mypy: `Argument 3 to "a_reported_account" has incompatible type
                          "**dict[str, object]"` — the test helper's own signature.
p3-3.6-sync-red2 exit=1 — "16 failed": every test met `assert 404 == 200`, the route that did not
                          exist yet.
p3-3.6-green-int exit=1 — ruff: 19 E501s and two import orders, in the new modules and the wiring.
p3-3.6-int2      exit=1 — "6 failed, 10 passed": four faults, all of them in the tests (below).
p3-3.6-int3      exit=1 — "2 failed": two more of the same key.
p3-3.6-int4      exit=1 — "1 failed": the order of two rows that fall on one household date.
p3-3.6-int5      exit=0 — "16 passed in 13.46s".
p3-3.6-slice     exit=0 — "46 passed in 13.46s" for the whole slice, every check clean.
p3-3.6-full      exit=0 — "828 passed in 146.51s" (was 782 at slice 3.5; this slice adds 46 tests).
p3-3.6-final3    exit=0 — the slice gate again on the frozen tree: "46 passed in 13.40s".
p3-3.6-full2     exit=0 — the full suite again on the frozen tree: "828 passed in 146.81s".
```

`scripts/check-scenarios.sh SYN` reports **14 of the 46 scenarios with no test yet** — down from 27 —
and the ones it names are exactly the ones the plan gives away: `S20` and `S21` to the scheduler
(3.8), `S26` to `S28` and `S31` to `S35` to the failures (3.7), and `S43` to `S46` to the run history
(3.7).

**Four faults the runs found, and all four were in the tests rather than in the code.** They are
recorded because a test that was wrong for two runs is worth knowing about when it is read.

1. **The Auckland window.** One test asserted a single expectation for three zones, but an instant
   falls on a *different household date* east of UTC: the last success of 27 November 11:14 UTC is
   the 28th in Auckland, so that connection's seven days begin a day later. The rule is right and the
   test was wrong; it now pins all three zones' instants and says why in its docstring.
2. **The facts key.** Three tests read `run["duplicate"]` where the response names the count
   `duplicates`, as `SYN-R47`'s own list does.
3. **A request after the client closed.** One test read the connection list after its `httpx` client
   had been closed, so the read raised instead of asserting.
4. **The order of two rows on one day.** A test expected the three stored rows in the source's order,
   but two of them are on the same household date — 03:00 UTC on 1 December is 30 November in New
   York — and the order of two rows on one day is the id's, not the source's. It is asserted as a
   mapping keyed by source id now.

No test was weakened to pass: each was corrected where it was wrong, and each correction is described
here.


**Decisions this slice makes where the spec is silent, all reversible.**

1. **A manual sync exists here; its once-an-hour limit does not.** `SYN-R22` has two halves, and the
   route is the half that has to exist for the sync to be tested at all: `POST /sync` runs one, and
   nothing yet refuses a second within the hour. That refusal is `SYN-R22`'s own second sentence and
   `SYN-R46`'s "enforced by the server", and both are the scheduler's — slice 3.8, where `SYN-S21` is
   written. Until then a manual sync may be started as often as an Owner clicks, which is a gap this
   slice opens deliberately and closes two slices on.
2. **A run is one row, written when it ended.** `SYN-R47` asks for a run's start and end time and its
   outcome, and both times are stored — but the row is written once, at the end, rather than begun and
   then finished. Nothing is ever in the "in progress" state that `SYN-R27`'s partial index makes
   unstoreable; that refusal belongs to slice 3.7, which is where a run that can be interrupted (by
   retries) makes an in-progress row mean something.
3. **A connection waiting for the Owner is refused, in the state's own words.** `SYN-R26` is kept here
   even though its scenario (`SYN-S26`) is 3.7's, because a sync that called a bank whose subscription
   had lapsed would be the request the rule forbids. The refusal is a `409` whose message is
   `SYN-R30`'s meaning for that state, so `SYN-S26`'s own assertion — "the Owner can read why" — is
   already true of it.
4. **The window is measured in the household's zone, and so is every date.** A viewer's zone is the
   *member's* (`IDN-R13`), and a member may set it to somewhere the household does not live, so the
   sync reads the household's own zone through a `Households` port instead of taking the viewer's.
   This is the one place this slice departs from what the rest of the application does with
   `Viewer.time_zone`, and it is deliberate.
5. **A transaction that cannot be stored is counted, not raised.** `SYN-S38` names two — an amount of
   zero (`ACC-R26`'s rule, which is about transactions and not about how one was entered) and an
   amount that is not a number (`Money.parse`'s refusal) — and a third is added here: a description of
   nothing, which the schema refuses for every origin (`description_is_not_blank`) and which would
   otherwise be a `500` rather than a rejected row. The three are one count, `transactions_rejected`,
   because `SYN-R47` names no fourth and the approved run history draws five columns.
6. **A balance that cannot be read fails the run instead.** The contrast with the row above is
   deliberate: `SYN-S38` gives a transaction a count to be rejected into, and a *balance* has no such
   count — so an answer whose balance is not an amount is read as `SYN-R43`'s unreadable answer, which
   changes nothing at all and records the failure. The whole answer is read before the first write,
   which is what makes that "nothing" structural rather than lucky.
7. **A sync records what it reported, exactly as the validation call does.** Without it `reported_at`
   would only ever advance on a validation, and `SYN-R45`'s "no longer reported by the source" — a
   comparison between `reported_at` and `last_successful_sync_at` — would call every mapped account
   stale the moment a sync succeeded, because the success moves the second and nothing would move the
   first. Writing the answer down beside the rows keeps the two comparable, and it is the same helper
   slice 3.5 wrote.
8. **A duplicate is left exactly as it is, so `updated` is always zero.** `SYN-R37` says a
   source-provided payee is stored "as the payee of a transaction that has none", which could be read
   as filling one in on a row that already exists. It is read as `SYN-R38` and the approved run
   history read it: a row the account already holds is not written at all, which is how a member's own
   category, payee, note and flag survive a sync (`SYN-R40`) and why the "Updated" column is drawn
   with a zero in it.
9. **No migration, and no sixth column.** The three tables of slice 3.4 already hold everything: the
   run's counts and its sentence, and the transaction's identity. The one thing the approved run
   history draws that the record cannot hold is named below rather than invented.


**Stated plainly, with the code.**

- **`SYN-S20` and `SYN-S21` are not held in this slice, and the plan's line is annotated to say so.**
  The first is the daily job at the household's sync hour and the second the once-an-hour limit on a
  manual sync: both are the scheduler's, which is slice 3.8, and neither can be held by a test that
  has no schedule to run. The plan's 3.6 line now names the four scenarios it does hold first, and
  3.8's line names `S20` alongside `S21`. `SYN-S43` to `S46` stay where the plan put them — slice 3.7
  — so this slice's run-record tests are named after `SYN-R47` rather than after a scenario it does
  not hold. The three are `test_SYN_R47_a_run_records_its_connection_its_two_times_and_its_counts`,
  `test_SYN_R47_a_run_that_failed_names_what_happened_and_stores_nothing` and
  `test_SYN_R26_a_sync_does_not_call_a_bank_that_is_waiting_for_the_owner`.
- **The approved run history draws a sentence the schema has no column for.** `run-history.html` shows
  a manual run as "Started by hand by Sam", and `sync_runs` records no trigger and no member:
  `SYN-R47`'s list is the counts, the two times, the outcome and the error text, and slice 3.4 wrote
  the table from it. Nothing here invents a column; if that sentence is wanted it is a spec amendment
  (`SYN-R47` plus a migration) and belongs with the screen that draws it, which is 3.9. It is recorded
  here so the difference is not discovered at the screen.
- **Four faults were in the tests, and three of them were found by a run rather than by reading.** No
  test was weakened to pass: each was corrected where it was wrong, and each correction is described
  above.
- **Over-long lines were split by a throwaway script, twice, and the second pass is worth
  recording.** The prose in this slice's new modules was rewrapped by a script that only ever splits
  a long line and never joins two, so the `#:` mangling the 3.5 note records cannot happen here — a
  grep for a comment marker with no space after it finds nothing. But its first pass split at 100 and
  left ten lines at 101 characters, and its second split them at 96 and left four-word tails on lines
  of their own. Both were put right by hand, all seven files were checked for a line over the limit
  and for a paragraph orphaned onto a line of one word, and the two runs above (`final3`, `full2`)
  are the gates of the result. `ruff check --fix` fixed the two import-order complaints, which is a
  formatter rather than a hand edit.
- **`HouseholdNotFound` is new in the identity area, and nothing in that area can raise it.** A
  household is a singleton and a viewer's session points at the one there is, so the refusal exists
  only so that the `Households` port cannot answer with a zone nobody declared. It mirrors
  `MemberNotFound`, and it is unreachable through the application's own routes.
- **`SYN-R33`'s re-attach still returns a connection to `ACTIVE` without a sync**, which is what
  slice 3.4 built and what `SYN-S30` holds. Nothing here changed it; what is new is that a connection
  in `NEEDS_REATTACH` is now refused a run (`SYN-R26`) rather than calling a bank that has already
  said no.

**Next:** slice 3.7, the failures — `SYN-S26`, `S27`, `S31` to `S35` and `S43` to `S46`: the retries
of `SYN-R42`, the `errlist` of `SYN-R41`, the unreadable bodies of `SYN-R43`, the run history an Owner
reads (`SYN-R48`, `R49`) and the run that is refused while another is in progress (`SYN-R27`). It is
the first slice that will write a run row twice — begun and then finished — and the first reader of
`sync_runs`.

### Phase 3, slice 3.7 — the failures, and the run that is written twice

**What was built.** `sync/application/retrying.py` (`SYN-R42`: `RETRY_WAITS` — three retries with
increasing waits — the `Sleeper` seam and `attempt_at_the_bank_with_retries`),
`sync/application/history.py` (`ReadRuns`, `SYN-R48`'s thirty newest runs of one connection, an
Owner's alone) and `ReportedSet.error_about` with `ReportedError.sentence` (`SYN-R41`'s "which
connection is this error about, and what does it say"). `sync/domain/runs.py` gains `RunInProgress`
— the half-written row `SYN-R27` is refused by — and `RECENT_RUNS` (`SYN-R48`'s thirty);
`sync/domain/states.py` gains `REPORTED_AN_ERROR`, the seventh attempt outcome;
`sync/domain/errors.py` gains `SyncAlreadyRunning`; and migration `0009_a_seventh_attempt_outcome`
replaces the six-word check on `connections.last_attempt_outcome` with a seven-word one. The sync
act now begins its run in the transaction that reads the connection, calls the bank with the
retries outside any transaction, and finishes the run in the transaction that writes what it
stored; a run whose answer names this connection in its `errlist` fails with the source's own code
and text and stores nothing. `GET /api/connections/{id}/runs` (`RunsFacts`) is the new route, and
`build(settings, *, clock, sleeper)` is the composition root's second seam.

**The failing run, before the code worked.** Started through the watcher, as the rules require:

```
setsid nohup scripts/watched-run.sh p3-3.7-red3 -- scripts/check-slice.sh \
    backend/tests/unit/sync/test_reported.py backend/tests/unit/sync/test_runs.py \
    backend/tests/unit/sync/test_states.py backend/tests/integration/sync/test_failures.py \
    backend/tests/integration/sync/test_run_history.py > /dev/null 2>&1 &
```

```
p3-3.7-red   exit=1 — ruff: six E501s in the new test files.
p3-3.7-red2  exit=1 — ruff format --check: two new files would be reformatted.
p3-3.7-red3  exit=2 — mypy: 14 errors, naming exactly what had to be written —
                       "ReportedSet" has no attribute "error_about" (×4), "ReportedError" has no
                       attribute "sentence" (×2), AttemptOutcome has no "REPORTED_AN_ERROR" (×3),
                       spendle.sync.domain.runs has no "RECENT_RUNS" or "RunInProgress",
                       spendle.sync.application.retrying is missing, and "Unexpected keyword
                       argument "sleeper" for "build"".
p3-3.7-green  exit=1 — ruff: 13 E501s, in the new modules.
p3-3.7-green2 exit=1 — ruff: one E501 and two W292 (no newline at end of file).
p3-3.7-green3 exit=1 — mypy: RowMapping is not a Mapping[str, Any] (the reader's own signature).
p3-3.7-green4 exit=1 — "25 passed, 12 errors": every test that builds a database died on
                       `value too long for type character varying(32)`, which is
                       alembic_version.version_num refusing a 40-character revision id.
p3-3.7-green5 exit=1 — "5 failed, 32 passed": five faults, all five in the tests (below).
p3-3.7-green6 exit=1 — "1 failed, 36 passed": the last of the same kind.
p3-3.7-green7 exit=0 — "37 passed in 18.97s", with ruff, `ruff format --check` and `mypy --strict`
                       clean.
p3-3.7-sync   exit=0 — the whole sync area (unit and integration, plus the layering test):
                       "176 passed in 58.72s".
p3-3.7-full   exit=0 — the full suite: "848 passed in 165.37s" (was 828 at slice 3.6; this slice
                       adds 20 tests).
p3-3.7-final  exit=0 — the whole sync area again on the frozen tree: "176 passed in 58.55s".
p3-3.7-lintall2 exit=0 — the phase gate's own `ruff check .` over the whole backend, migrations
                       included: "All checks passed!".
p3-3.7-gatecheck2 exit=0 — `ruff check .`, `ruff format --check .` and
                       `mypy --strict src tests migrations`: "Success: no issues found in 288 source
                       files".
p3-3.7-final2 exit=0 — the whole sync area once more, after the whitespace-only fix to `0008`:
                       "176 passed in 58.68s".
p3-3.7-full2  exit=0 — the full suite on the frozen tree: "848 passed in 165.60s".
```

The tests came first and failed for the right reason: the modules and the members did not exist, and
`p3-3.7-red3` names each one. `scripts/check-scenarios.sh SYN` reports **3 of the 46 scenarios with
no test yet** — `S20`, `S21` and `S28`, which are the scheduler's and 3.8's, exactly as the plan
says.

**Five faults the runs found, in three kinds, and all five were in the tests rather than in the
code.**

1. **Two runs begun at one instant have no defined order — four tests.** They asserted the order of
   rows `run_rows` sorts by `(started_at, id)`, and every run in them starts at the same fixed
   instant (`clock`), so the order they were written in is not the order they are read in. Two are
   keyed by their connection now, one by the id the answer named, and two read a sorted list of
   outcomes — the same fault slice 3.6 found once, in another place.
2. **A frozen clock makes "later than" equal rather than greater — one test.** `SYN-S34` reads
   `reported_at < last_successful_sync_at`, and with both instants at the same fixed moment the
   account was correctly *not* marked as no longer reported. The test moves the clock on before the
   second sync now, which is what a real pair of calls does.
3. **A disconnected connection has a last successful sync time — one test.** `SYN-S35` asserted that
   only the `ACTIVE` connection had one, but the connection that was later disconnected had been
   validated successfully first — and `SYN-R13` keeps that history, which is the point of keeping
   it. The test now says so, and still holds that the three connections that never succeeded have no
   time to show.

No test was weakened to pass: each was corrected where it was wrong, and each correction is
described here.

**Decisions this slice makes where the spec is silent, all reversible.**

1. **A run is begun before the call and finished after it.** `SYN-R27`'s rule is held by the schema —
   a partial unique index over the runs that have not ended — so the act writes the row and reads the
   refusal rather than checking a lock of its own (`SYN-R47`'s two times are the row's own two writes,
   and `spendle.sync.adapters.tables` has said so since 3.4: "the schema holding the rule slice 3.7's
   sync would otherwise have to check by reading"). The begun row is committed before the bank is
   called, which is what makes a sync in progress something a *second* request can see.
2. **A partial failure is a seventh outcome, not `REFUSED`.** `SYN-R41` names a failure of its own —
   the call worked and the answer named this connection — and folding it into "a status Spendle cannot
   use" would lose the distinction the spec draws. It costs migration
   `0009_a_seventh_attempt_outcome`, which replaces one check constraint, and `REPORTED_AN_ERROR` maps
   to `NEEDS_ATTENTION` and is never retried.
3. **A connection named in the `errlist` stores nothing at all.** The rule says only that the entry
   must not stop the *other* connections and that this one is marked `NEEDS_ATTENTION` with the
   error's code and text; it does not say the named connection still gets its rows. It does not: what a
   source has just said it could not serve is not half a sync, and `SYN-R44`'s promise is easier to
   keep whole than in part. `SYN-S32`'s "the other connection's transactions are stored" is the *other*
   connection's own run, which succeeds and stays `ACTIVE`.
4. **An `errlist` entry that names no connection is this connection's.** A connection is identified by
   the `conn_id`s its reported accounts carry, and an entry the source did not attribute came back from
   this connection's own call, so it is read as being about the call it answered. An entry naming a
   `conn_id` that is not this connection's is another connection's business and is not raised
   (`SYN-R41`'s first half).
5. **The retry budget is the run's, not the validation call's.** `SYN-R42` says "within the same run",
   and `ValidateConnection` is not a run: it makes one call and records its outcome, so a bank that is
   unreachable during a validation fails it at once. The sync is where the three waits are spent, and
   `retrying.py`'s docstring says why the module is not simply part of `connections.py`.
6. **The wait is a seam, like the clock.** `Sleeper` is handed in by the composition root and defaults
   to `retrying.wait_for`; a test hands in a recorder, so `SYN-S31` proves the waits (two for two
   failures, three for three, each longer than the last) instead of spending eleven seconds in them.
   `build(settings, *, clock, sleeper)` is the second parameter of that kind, and `.env.example` gains
   nothing: a wait is code, not configuration.
7. **The history is the runs that ended.** `SYN-R48` asks for "the last 30 runs", and a run that is
   still going has no outcome and no end to show — what an Owner needs to read about *that* is the
   connection's own state, which the connection list already says. The read is ordered by the start time
   and the id, so thirty runs that began at one moment still have an order.
8. **The rule lives in the domain and the loop in the application.** "Which connection is this error
   about, and what does it say" is a fact about what the source reported
   (`ReportedSet.error_about`, `ReportedError.sentence`); "call the bank again, wait, and call it once
   more" needs a clock-like seam and belongs beside the act (`retrying.py`). Neither is in the adapter:
   an `errlist` entry that is not ours is a perfectly good answer, and deciding so is two Spendle
   connections' business rather than the protocol's.
9. **The migration's revision id is 30 characters, and that is not a style choice.**
   `alembic_version.version_num` is `varchar(32)`; the first draft was
   `0009_an_attempt_outcome_is_one_of_seven`, and every test that builds a database failed with
   `value too long for type character varying(32)`. The file says so, so the next slice does not learn
   it the same way.

**The slice gate reaches less far than the phase gate, and this slice found two of 3.4's leftovers
because of it.** `check-slice.sh` lints, format-checks and type-checks `src` and `tests`;
`check.sh` runs `ruff check .`, `ruff format --check .` and `mypy --strict src tests migrations`, so
`migrations/` is checked only by the phase gate. Running the phase gate's three steps here found one
line of `0008_connections_and_sync.py` at 101 characters and three trailing blank lines at its end —
both from slice 3.4, both invisible to every slice gate since, and both of which would have failed
3.9's full gate. They are put right here: the line is wrapped exactly as `ruff format` wraps its
neighbours and the blank lines are gone, so **no statement, column, check or key in that migration
changes** (the diff is three lines of whitespace and one `sa.Column` call split across three lines).
`p3-3.7-lintall2` and `p3-3.7-gatecheck2` are the runs that prove it, and this is recorded rather
than done quietly because a migration is history: this one is edited, and only in its whitespace.


**Stated plainly, with the code.**

- **A run whose transaction fails leaves its row unfinished, and the next sync of that connection is
  refused by it.** The three failure paths the spec names all reach the second transaction and finish
  the run with `FAILED` and a sentence; what would leak is a database error inside that transaction,
  which is a `500` rather than a spec case. Nothing in `003` names a sweeper, so none is invented
  here — slice 3.8's scheduler is the place a stale unfinished run would be noticed, and this is
  recorded so it is not discovered there.
- **`SYN-S26`'s scheduled half and `SYN-S35`'s screen half are not here.** The first is the daily job
  reaching a connection that waits for its Owner (3.8, where there is a daily run to reach it); what
  is held here is the refusal itself, whose message is `SYN-R30`'s own sentence for the state. The
  second is a page; what a server can be held to is what the page prints — five states, five
  sentences and the last successful sync time — which the response already carries.
- **`SYN-R22`'s once-an-hour limit is still absent**, exactly as slice 3.6 recorded: a manual sync may
  be started as often as an Owner clicks until 3.8 lands, and `SYN-S21` is where that is written.
- **The run history still draws nothing about who started a run.** Slice 3.6 recorded that
  `run-history.html` shows "Started by hand by Sam" and that `sync_runs` has no trigger and no member
  column (`SYN-R47` names neither); this slice reads the table as it stands rather than inventing a
  column, and the screen is 3.9's — if that sentence is wanted it is a spec amendment beside the
  screen that draws it.

**Next:** slice 3.8, the scheduler and the worker — `SYN-S20` (the daily job at the household's sync
hour, once per active connection), `SYN-S21` (the once-an-hour limit on a manual sync, refused with
the time of the next one allowed) and `SYN-S28` (a daily run in which one connection fails and
another succeeds, and only the first is marked `NEEDS_ATTENTION`). It is the first slice with a
schedule at all, and the three scenarios it holds are the last three of the 46 without a test.




### Phase 3, slice 3.8 — the scheduler and the worker

**What was built.** `sync/domain/schedule.py` — `SYN-R21`'s day and `SYN-R22`'s hour as rules over
instants (`MANUAL_LIMIT`, `next_sync_allowed_at`, `require_an_hour_has_passed`, `todays_sync_hour`,
`why_not_owed`, and the three records `NotRun`, `PassedOver` and `DailyRun`) — and
`sync/application/scheduling.py` (`RunDailySyncs`: one pass over the instance's connections, each one
synced in its own transaction, and each refusal contained so one connection cannot stop another —
`SYN-R28`), and `entrypoints/worker.py` (`build_daily_syncs`, and the process `docker-compose.yml`
has named since slice 0.1 and nothing had written). The household gains an hour of its own: migration
`0010_a_household_sync_hour` (a `NOT NULL` column with a default of 6 and a rule that it is an hour
of a day), `Household.sync_hour` with `check_sync_hour`, setup seeding it from `DEFAULT_SYNC_HOUR`,
`PATCH /api/household` accepting it as a third optional setting (`SYN-R21`'s "set by an Owner"), and
`HouseholdFacts.sync_hour` — which 3.9's Connections screen reaches through the `GET /api/me` it
already reads, whose household block is these same facts. The sync act is split in two: `__call__` is
the Owner's own act (`SYN-R01`, `SYN-R22`) and `synchronise` is the sync itself, whoever asked for
it — and the day's job is the second caller, which is why the split exists. `SyncTooSoon` is the new
refusal; `SpendleError.details()` is how its `next_allowed_at` reaches a client as an instant rather
than as a number read out of prose; and `as_moment` in `shared/domain/timezone.py` is how the
sentence names a time in the shape the approved mocks draw ("30 Nov 2026, 06:00").

**The failing runs, before the code worked.** Started through the watcher, as the rules require
(`p3-3.8-red3`, whose log is `/tmp/p3-3.8-red3.log`).

**How the RED was taken, said plainly.** The tests and the code were written in the same pass, so the
failing run could not be taken in the ordinary way — `git stash` and `git checkout` are the user's to
ask for, not mine. What was done instead is honest and checkable, and it is written out here so it can
be repeated:

```
git archive HEAD backend | tar -x -C .cache/red38        # the committed tree, without this slice
cp backend/tests/unit/sync/test_schedule.py           .cache/red38/backend/tests/unit/sync/
cp backend/tests/integration/sync/test_scheduling.py  .cache/red38/backend/tests/integration/sync/
cp backend/tests/unit/test_compose.py                 .cache/red38/backend/tests/unit/
cp backend/tests/unit/identity/test_households.py     .cache/red38/backend/tests/unit/identity/
cp backend/tests/support/api.py backend/tests/support/sync.py .cache/red38/backend/tests/support/
git show HEAD:docker-compose.yml > .cache/red38/docker-compose.yml
# then, in the toolchain container, with the scratch tree first on the path:
cd /workspace/.cache/red38/backend
PYTHONPATH=/workspace/.cache/red38/backend/src:/workspace/.cache/red38/backend \
    /cache/venv/bin/python -m pytest -q tests/unit/sync/test_schedule.py \
    tests/unit/identity/test_households.py tests/unit/test_compose.py \
    tests/integration/sync/test_scheduling.py
```

The tests therefore ran exactly as they would have with no new code in the repository, and each of
the three runs failed for the right reason. (The scratch tree was removed afterwards; nothing of it
is committed, and `.cache/` is ignored.)

```
p3-3.8-red   exit=1 — my own reconstruction script: "/usr/local/bin/python: No module named
                       pytest" — the container's python is not the venv's. Fixed by naming
                       /cache/venv/bin/python, which is what the toolchain installs into.
p3-3.8-red2  exit=2 — 3 collection errors, naming exactly what had to be written:
                       "ImportError: cannot import name 'InvalidSyncHour' from
                       'spendle.identity.domain.errors'",
                       "ModuleNotFoundError: No module named 'spendle.sync.domain.schedule'" (x2).
p3-3.8-red3  exit=1 — the compose test, against the committed docker-compose.yml:
                       "AssertionError: api is not given DEFAULT_BACKUP_HOUR, DEFAULT_SYNC_HOUR,
                       DEFAULT_TIME_ZONE".
```

That third run is the finding below, and it is the reason the check exists: the API and worker
services had never been given the three household defaults their own settings reader requires, so
neither container could have started.

**The gates, run and passed.**

```
p3-3.8-gate9   exit=0 — the slice gate over the four new and changed test files: ruff,
                        `ruff format --check` and `mypy --strict` clean, "36 passed in 5.38s".
p3-3.8-sync7   exit=0 — the whole sync area (the two directories the slice gate names, which hold
                        the unit and integration tests): "185 passed in 64.15s" — 17 more than the
                        same selection held at 3.7 (168), which is this slice's ten schedule tests
                        and seven scheduler tests.
p3-3.8-verif2  exit=0 — the phase gate's own steps over everything: `ruff check .` "All checks
                        passed!", `ruff format --check .`, `mypy --strict src tests migrations`
                        ("Success: no issues found in 295 source files"), `docker compose config -q`,
                        `scripts/check-scenarios.sh SYN` (all 46 scenarios named, none missing),
                        and the whole backend suite: "874 passed in 171.26s" (was 848 at 3.7;
                        this slice adds 26).
p3-3.8-frontend exit=0 — `tsc --noEmit` clean and `vitest run`: "Test Files 17 passed (17),
                        Tests 115 passed (115)" — the frontend this slice does not touch, checked
                        because the household's facts gained a field.
```

**The one real regression, and it was the rule's own fault.** The full suite's first run was
`p3-3.8-verif exit=1` — "23 failed, 851 passed" — and every one of the 23 was the same refusal,
`sync_too_soon`, in a test that had done nothing wrong:

```
E   AssertionError: {"error":{"code":"sync_too_soon","message":"A sync runs at most once an hour for
    each connection: the last one was at 28 Nov 2026, 07:00, and the next is allowed at
    28 Nov 2026, 08:00.","next_allowed_at":"2026-11-28T13:00:00+00:00"}}
```

The hour was read from the connection's `last_attempt_at`, and a **validation call writes that
column**: `SYN-R08`'s one call to prove a credential works is an attempt. So every connection was
refused a sync for an hour after being claimed — which is not a rule any scenario has, and it made
the ordinary flow (claim, validate, map, sync) impossible. The measure was moved to the fact that
really says "this connection has been synced": the run's own row, `SYN-R47`'s record, which a sync
writes and nothing else does (`SyncRuns.last_started_at`). A run *still going* is deliberately not
counted either: a second sync of a connection being synced is `SYN-R27`'s refusal, and the first
draft counted it, which turned `SYN-S27`'s "already running" into "too soon" (`p3-3.8-sync3`,
"11 failed, 174 passed" — the eleven were the tests that sync one connection twice, and S27's own).
Both facts are in the rule's own docstring now, so the next slice does not rediscover them.

**Thirteen faults, in three kinds: ten in the tests that already existed, and three of my own in the
new ones.**

1. **A clock moved backwards — two of the new tests** (`p3-3.8-gate6`, "2 failed, 34 passed"). A test
   that set the clock earlier than the instant its session was signed in at met the schema's own
   check, `ck_sessions_a_use_is_not_before_creation`, from the session's `last_seen_at`. Both now
   start at an earlier instant and move forward, which is what the fixture is for: the file's `NOW` is
   05:00 on the 27th, the day before `SYN-S20`'s hour.
2. **A second sync of one connection, at one instant — ten tests that already existed.** `SYN-R22` is
   a real rule, so a test that syncs a connection twice waits the hour an Owner waits.
   `tests/support/sync.py` gained `sync_an_hour_later`, which advances the clock and then syncs — and
   an hour later is the same household day, so the window `SYN-R23` asks for is unchanged. Five tests
   of the sync itself (`S19`, `S36`, `S39`, `S40`, `S41`), three of the failures (`S31`'s
   always-dropping bank, `S33`, `S34` — whose clock now moves an hour rather than a minute) and two
   of the run history (`S43`, and `S45`, whose thirty-one runs are one an hour rather than one a
   minute) are the ten.
3. **A time that followed the sync — one assertion inside one of the ten.** `SYN-S41` asserted the
   balance's `last_synced_at` was the *first* sync's instant. It is the second one's, because the
   second sync is the one that reported the balance; the assertion now says `NOW + MANUAL_LIMIT`,
   which is what the test describes rather than a weaker claim.
4. **My own mistake in a new test — one.** `PATCH /api/household` answers with the household's own
   facts rather than a `{"household": ...}` wrapper, which the run said plainly
   (`KeyError: 'household'`, `p3-3.8-gate8`). Nothing was weakened: the assertion was wrong about a
   shape and is now right about it, and the route it is about is unchanged.

**Decisions this slice makes where the spec is silent, all reversible.**

1. **The sync hour is the household's own column.** `SYN-R21` says the hour "defaults to 06:00 in the
   household's time zone and is set by an Owner", so it cannot be an instance setting alone:
   `households.sync_hour` (migration `0010_a_household_sync_hour`, `NOT NULL DEFAULT 6`, checked
   `BETWEEN 0 AND 23`), seeded by setup from `DEFAULT_SYNC_HOUR`, changed by an Owner through
   `PATCH /api/household` as a third *optional* field — which is what keeps phase 1's own tests, and
   its approved screen, exactly as they were — and read by the day's job through the sync area's
   `Households.sync_hour_of`. Nothing new is needed to read it back: `GET /api/me` already answers
   the household's facts, and `sync_hour` is one of them, so 3.9's Connections screen has its read.
2. **The hour is measured from the last run.** `SYN-R47`'s row, and only that: a validation call
   (`SYN-R08`) is an attempt and not a sync, and a run still going is `SYN-R27`'s refusal rather than
   the hour's. This is the one thing the full suite caught, and it is written into the rule's own
   docstring.
3. **The rate is per connection, so a scheduled run counts.** `SYN-R22` says "at most once per hour
   per connection", and the mock draws "one hour between manual syncs": a connection synced by hand
   twenty minutes before its household's hour is passed over by that pass with `TOO_SOON` and picked
   up by a later one (the worker passes every five minutes), so the day's sync is late rather than
   lost. Reading the limit as a *manual* act's alone would call the bank twice in twenty minutes,
   which is the thing the protocol asks not to do.
4. **A pass contains the refusals it knows and nothing else.** Four are caught per connection —
   `ConnectionWaitsForTheOwner` (`SYN-R26`), `ConnectionIsGone`, `SyncTooSoon` (`SYN-R22`) and
   `SyncAlreadyRunning` (`SYN-R27`) — and anything else is raised, because a pass that swallowed a
   database failure would report a healthy household while nothing was working. A bank failure is not
   among them: the act records it as a failed run and returns.
5. **The day's job is the instance's, and the household comes from the connections.** A pass reads
   `Connections.every_live()` — the sync area's own record, removed connections already gone — and
   takes the household id from the first connection it names, because the instance holds one household
   (`IDN-R04`) and every connection carries its own (`SYN-R07`). No read of "the household there is"
   was invented for it.
6. **"Once a day" is read from the connection's own last attempt.** Before the household's hour it is
   not yet owed; an attempt at or after that hour settles the day. A worker that restarts, or a pass
   that runs every five minutes, therefore starts nothing twice, which is what makes `OPS-R13`'s lock
   something the sync does not need.
7. **The worker is built as far as its sync job, and its other three jobs are 9.3's.** `OPS-R12`
   names four jobs, and three of them have no spec yet; what is here is the process, the two seams
   (`clock`, `sleeper`) and a pass every five minutes (`PASS_SECONDS = 300`, a constant rather than a
   setting, because no requirement names one). The job lock, the missed-run catch-up and the failure
   record (`OPS-R13` to `OPS-R15`) belong to 9.3 — and the sync does not depend on them: a pass is
   idempotent by `SYN-R21`'s own day rule and by the run row that refuses a second sync of one
   connection (`SYN-R27`).
8. **A refused sync is not a run.** The hour is checked before the run is written, so a refusal leaves
   no row — `SYN-S21`'s two syncs leave exactly two, and the history never shows an attempt that did
   not happen.
9. **The refusal names the moment in two ways.** `SpendleError.details()` is new and additive: it lets
   `SyncTooSoon` carry `next_allowed_at` as an instant, so a screen renders it in the household's own
   zone (`SPD-R05`) instead of reading a time out of prose. The sentence names it too, in the mocks'
   own shape ("28 Nov 2026, 10:00"), through `as_moment` in `shared/domain/timezone.py`.
10. **The migration's revision id is 27 characters** (`0010_a_household_sync_hour`), for the reason
    3.7 recorded: `alembic_version.version_num` is `varchar(32)`, and a name longer than that fails
    when Alembic writes the version down.
11. **The compose file was wrong about both application services, and is put right here.** Neither
    `api` nor `worker` declared `DEFAULT_TIME_ZONE`, `DEFAULT_SYNC_HOUR` or `DEFAULT_BACKUP_HOUR`, and
    the worker declared no `SESSION_SECRET` — four settings the reader requires (`OPS-R02`), so
    neither container could have started, and nothing had ever run them. The three household defaults
    are given the values `.env.example` documents (`${VAR:-default}`, as `APP_ENV` has), so a stack
    that was never given one still comes up, and the session secret is `${SESSION_SECRET:?}`, as the
    api service's already was. `tests/unit/test_compose.py` is the test that found it, in its own RED
    run, and it reads the file rather than a list: it holds every service whose command runs
    `spendle.entrypoints.api` or `.worker` to every setting the reader requires.
12. **The read helper gained a sibling, and the eight call sites did not move.** The day's job has no
    viewer to scope its read with, so `sync.application.connections.the_connection` reads by household
    id, and `readable_connection` — used in eight places — now delegates to it.

**Stated plainly, with the code.**

- **The other three jobs of `OPS-R12`, the job lock, the missed-run catch-up and the failure record
  are 9.3's**, exactly as decision 7 says. Until then the worker runs the sync's job every five
  minutes and nothing else.
- **The frontend's `HouseholdFacts` type does not carry `sync_hour` yet.** No frontend code reads it,
  and a field nothing reads is a field that drifts; 3.9's screen is where it arrives, with the
  connections page's own read of it.
- **`SYN-S35`'s screen half is still 3.9's**, as 3.7 recorded. The server's half of the states gains
  nothing here: `SYN-R26`'s two waiting states are reached by the day's job and passed over, and what
  an Owner reads about them is `SYN-R30`'s sentence, which was already there.

**Next:** slice 3.9, the Connections UI — the four approved pages of
`docs/mocks/phase-03-simplefin/`, with the five states' own words (`SYN-S35`), the last successful
sync time, the sync hour and the manual limit drawn from responses this phase already answers — and
then the phase's full gate, a handoff, a stop, and the manual check against the real SimpleFIN Bridge
written into `docs/operations.md`.


### Phase 3, slice 3.9 — the connection screens, and phase 3 closed

**What was built.** The three screens of the approved `docs/mocks/phase-03-simplefin/`, over the
routes slices 3.1 to 3.8 built, and nothing invented: the area's own `routes.tsx`, the list
(`ConnectionsScreen`), the second level under one connection (`ConnectionLayout`), the reported
accounts (`ReportedAccountsScreen`), the runs (`RunHistoryScreen`), the state block every card
carries (`ConnectionStateBlock`, which is `failure-states.html`'s five cards as one component), the
area's `wording.ts`, its calls in `lib/api/connections.ts`, and the pieces Settings gained — the
sub-navigation reordered as the mock draws it, with Connections as its second item for an Owner and
absent for a Member (`SYN-R01`, `SYN-R48`).

**Three things the mocks need and nothing answered.** The slice is not frontend-only, because the
approved screens draw three things this phase's routes did not have:

1. **`PATCH /api/connections/{id}`** — `SYN-R01`. The mock draws a Rename control, and `SYN-R01`
   grants an Owner "create, edit or delete": the first and the last had routes and the middle word
   had nothing. One column, judged by `SYN-R07`'s own name rule (`check_name`), reaching no bank and
   changing no state — the only act on a connection of which that is true.
2. **`RunsFacts.next_manual_sync_allowed_at`** — `SYN-R22`. The run history draws the limit, and
   decision 7 of the mock sheet asks the screen to name it *before* the click. The moment is computed
   by slice 3.8's own `next_sync_allowed_at` and carried in the answer, rather than worked out by the
   screen: `SYN-R46` makes the limit the server's, and a second copy of the rule in TypeScript is a
   copy that drifts.
3. **`ConnectionFacts.created_by_member_id`** — `SYN-R07`, and this one was found by building the
   screen rather than by reading the spec. `SYN-R07` lists "the member who created it" among a
   connection's facts, the column has been stored since 3.4 and the audit record has carried it all
   along, but no response did — so the card's own line ("Created 3 Nov 2026 by Sam") had nothing to
   read. The screen met it as `TypeError: Cannot read properties of undefined (reading 'slice')`, and
   it is held now by an assertion in `test_connections.py` that the answer names the creator.

**The RED runs.** Started through the watcher, as the rules require:

```
p3-3.9-red2    exit=1 — "3 failed, 11 passed in 19.06s": the two routes that did not
                         exist yet ("Method Not Allowed", 405 twice) and the field the
                         run history did not carry (KeyError:
                         'next_manual_sync_allowed_at')
p3-3.9-fe1     exit=1 — the first frontend run, and how `created_by_member_id` was
                         found: "TypeError: Cannot read properties of undefined
                         (reading 'slice')" on every card, because the response carried
                         no creator for the card to name
```

**The order the two halves were written in, said plainly.** The backend was test-first: the two
tests were written and `p3-3.9-red2` is what they answered with before any route existed, each
failing for the reason it names. The frontend was not — the screens and their tests were written in
one pass, and the RED for a frontend file is therefore its *first* run rather than a run against a
missing module: `fe1` for the Connections screen (which failed on a real fault, the missing creator,
rather than on an import), and `fe5` to `fe8` for the two screens under a connection. Each of those
runs failed for a reason worth having, and each is recorded above; none of them was a run I could
have got for free by writing the test first, but the honest description is that the tests came after
the code in the frontend half of this slice.

**The GREEN runs, and what each fault was.** The backend took four runs, and every one was mine:

```
p3-3.9-green    exit=1 — ruff: 2 lines of my own prose over 100 columns
p3-3.9-green2   exit=1 — ruff: 1 left
p3-3.9-green3   exit=1 — ruff: 1 left, a docstring line the em dash made 101 characters
p3-3.9-green4   exit=0 — "All checks passed!", "284 files already formatted", mypy
                         "Success: no issues found in 284 source files",
                         "14 passed in 19.18s"
```

The frontend took nine, and each was a different kind of mistake, so each is recorded:

```
p3-3.9-fe2     exit=1 — "4 tests | 1 failed", and the reason was the file's shape
                         rather than the screen's: an insertion landed inside the last
                         test, so vitest reported "Calling the test function inside
                         another test function is not allowed"
p3-3.9-fe3     exit=1 — "1 failed | 9 passed": "Found multiple elements with the text:
                         this token decodes to an address Spendle will not call" — the
                         refusal was drawn twice, under the field and as a banner. 2.11
                         recorded the same fault; the fix is the same one
p3-3.9-fe4     exit=0 — "Test Files 1 passed (1), Tests 10 passed (10)"
p3-3.9-fe5     exit=1 — two parse errors, again the file's shape: an insertion point
                         between a block and its closing brace
p3-3.9-fe6     exit=1 — one more parse error, and one real disagreement: my test asked
                         the screen to hide the Map control for a currency the household
                         does not keep, and the screen does not do that — `SYN-R17`
                         refuses a mapping *at mapping time*, so the control is offered
                         and the refusal is the server's. The test asserts that now
p3-3.9-fe7     exit=1 — "3 failed | 19 passed", all three "Found multiple elements":
                         the same refusal drawn twice, and a fixture whose newest run
                         shared its instant with the totals above it
p3-3.9-fe8     exit=1 — "1 failed | 21 passed": my fixture's "quiet day" wording, which
                         belongs to a run that stored nothing rather than to the newest
                         one. A third run was added to the fixture rather than the
                         expectation being loosened
p3-3.9-fe9     exit=0 — "Test Files 3 passed (3), Tests 22 passed (22)"
p3-3.9-fe-all  exit=1 — tsc: 7 errors, all narrow and all mine: a tuple list read as
                         `string | undefined`, a `string | null | undefined` into a
                         `string | null`, two imports the file no longer used, and an
                         indexed access the compiler was right to doubt
p3-3.9-fe-all2 exit=0 — tsc clean, vitest "20 passed (20), 137 passed (137)"
```

No test was weakened to make a run green. Two were **tightened**: the currency test now holds the
API's own sentence where it asserted an absence, and the run-history test holds three rows rather
than two.

**The gates.**

```
p3-3.9-gate    exit=1 — `scripts/check.sh` with no `--only`, and every step passed: ruff
                         "All checks passed!", "295 files already formatted", mypy
                         "Success: no issues found in 295 source files", "876 passed in
                         50.79s", the operations tests, tsc, vitest "20 passed (20) /
                         137 passed (137)", and `docker compose config`. It fails on the
                         last step alone, which is the run saying what it should: the
                         specs of phases 4 to 10 have no tests, because those phases are
                         not written yet
p3-3.9-syn     exit=0 — `scripts/check.sh --only SYN`, this phase's own gate: ruff "All
                         checks passed!", "295 files already formatted", mypy "Success:
                         no issues found in 295 source files", "876 passed in 49.40s",
                         the operations tests, tsc, vitest "20 passed (20) / 137 passed
                         (137)", `docker compose config`, and "scenario coverage: 147
                         scenario tests, every spec covered" → GATE PASSED
```

**Decisions this slice makes where the spec is silent, all reversible.**

1. **Everything is under `/settings/connections`,** with the sub-navigation the mock's decisions 1
   and 11 approve: the list at `/settings/connections`, and `/settings/connections/{id}/map-accounts`
   and `/settings/connections/{id}/runs` under it. The subtrees hang off one connection because
   choosing what to track and reading what happened are two jobs (decision 3), and each is mounted by
   `features/identity/routes.tsx`, because `SettingsLayout` is what draws the sub-navigation they sit
   under — the one place the two areas' routes meet.


2. **A connection's own address is its first screen.** `/settings/connections/{id}` redirects to
   `map-accounts` rather than drawing a third page that would say nothing the two beside it do not.
   A connection nobody holds — abandoned rather than removed, which deletes it (`SYN-R08`) — says so
   where the heading would be, in the layout's own words.
3. **The refusal of a mapping is drawn in the row of the account it refuses.** The mock sheet's
   decision 5, kept exactly: what a refused act is remembered with is the reported account's own id,
   and the sentence is the API's rather than one this screen wrote. A refusal that named a field
   (`ACC-R03`'s name) is marked on the form's field instead, and never both (`IDN-S05`).
4. **The screen offers a control and the server refuses it, rather than the screen hiding controls.**
   `SYN-R26` says a sync does not run for a connection waiting for its Owner "and an attempted manual
   sync SHALL say why it is refused", which only means something if the attempt is possible — so
   *Check again now* is drawn on a `PAYMENT_DUE` connection and its refusal is the server's own
   sentence. The same reading is why an account in another currency offers *Map*: `SYN-R17` refuses
   it *at mapping time*. The one place the screen decides is which of the five states gets which
   controls, and that is the mock's design rather than a rule.
5. **A Disconnect is a panel rather than a click that already happened.** `SYN-R12` deletes a
   credential in one step and `SYN-R13` leaves accounts behind, so the control opens a panel that
   says both, with the act and a way back out. Nothing is sent until the panel's own button is
   pressed, which the test holds.
6. **The five states are one component, drawn five times by the mock sheet.** `failure-states.html`
   exists "so they can be compared side by side" (its decision 12), and what an application can hold
   is the block: `SYN-R29`'s name, `SYN-R30`'s sentence — which is the **server's** string, printed
   where it arrived — and `SYN-R31`'s last successful sync. `SYN-S35`'s screen half is a frontend
   test named after it, and the reader can tell the five apart without seeing a colour.
7. **The sync hour is a figure, not a control.** Decision 8 of the mock sheet draws it on the
   Connections screen and says phase 3 changes no phase 1 screen; the value is `GET /api/me`'s
   `household.sync_hour`, set by an Owner through `PATCH /api/household` (slice 3.8), which no screen
   calls yet. `lib/api/identity.ts` gained the field, so the figure reads the fact rather than
   guessing it.
8. **The connections area has its own `moment`,** and borrows the accounts area's words for what an
   account is. The first is phase 2's decision 10 applied again ("an area that borrowed another's
   format would move when that one did"); the second is the opposite call, because a type and a
   visibility are that area's vocabulary and a second copy of six names is a second place to change
   them. `useViewer` is already shared the same way (`features/accounts` imports it).
9. **`SettingsLayout` draws the four items that every role has until the role is known,** then adds
   Connections for an Owner. The alternative — drawing five and removing one — would show a member an
   item they may not have for as long as `/api/me` takes to answer.
10. **A rename is allowed on a removed connection**, and the screen simply draws no control for one.
    The name is a fact of a record that still exists (`SYN-R13` keeps the connection and its
    history), and `SYN-R01`'s "edit" is not restricted to live ones; a refusal for it would be a rule
    `003` does not state.


**What the mocks draw that this slice does not, said plainly.**

- **The "Balance reported" column of `map-accounts.html`.** No reported balance is stored: `SYN-R14`
  names four facts (the source id, the name, the currency and the `conn_id`) and a balance is not
  among them, and nothing at all is stored for an account that has not been mapped. The column is not
  drawn rather than filled from the linked account's balance, which is a different fact about a
  different row (`ACC-R15`).
- **The "Next run" timestamp of `run-history.html`.** The screen shows the household's own sync hour
  ("Syncs every day at 06:00") instead of a time it worked out, because a client-side "tomorrow at
  06:00" is `SYN-R21` written a second time in the browser. The manual limit *is* drawn, because the
  server answers with it (`SYN-R22`, `SYN-R46`).
- **"A run is in progress", and "why a run did not happen" as banners naming other connections.** A
  run in progress is said by `SYN-R27`'s refusal and by nothing else — no response reports one, and
  adding a read for a state that lasts one request is an addition `003` does not name. The run
  history draws the connection's own state in the server's sentence instead, which is what "why a run
  did not happen" means for the connection the screen is about.
- **The pager under the runs.** `SYN-R48` is a bound (the last thirty) rather than a page, and the
  read pages nothing, so every run it answers with is drawn and the caption names the limit. A
  client-side pager over thirty rows would be an invention about a page size nobody chose.
- **The review sheet's standing panels** — the three tries, an answer that cannot be read, what a
  failure never touches, what is never written down, the schedule, and the refusals a token meets.
  These are the spec's prose about behaviour the server holds and its tests already name; the screens
  carry the short rule notes the mocks put under their tables, as phase 2's screens do.

**Phase 3 is done** when `p3-3.9-syn` prints `GATE PASSED`: it is the phase's last slice, and
`specs/003-simplefin.md`'s 46 scenarios are named by tests — `SYN-S35` twice, once for the server's
half and once for the screen's. The phase's manual check against the real SimpleFIN Bridge is written
into `docs/operations.md`, which is where phase 9 grows the runbook from, and it is a check this
repository cannot run: it needs a real bridge account, and no test may reach one (`003` section 4).

**Next:** phase 4, categories and rules — `specs/004-categories.md` and the mocks of
`docs/mocks/phase-04-categories/`, beginning with the mocks-first stop `PLAN.md` section 5 requires.



### Phase 4, slice 4.1 — the category record, the rules that make one, and the fourteen setup creates

**What was built.** A new bounded context, `spendle.categories`, with its domain layer only so far.
`backend/src/spendle/categories/domain/categories.py` holds the `Category` record of `CAT-R01` — its
six facts and, deliberately, no member among them — `CategoryKind` (`CAT-R01`, `CAT-R07`: settled when
a category is made), the eight-slot `CategoryColor` of `CAT-R05`, the `DefaultCategory` table and
`default_categories` that make `CAT-R03`'s set, and the rules of `CAT-R02` to `CAT-R06` as functions:
`require_a_writer`, `require_a_creator`, `parse_category_kind`, `parse_category_color`,
`check_category_name`, `check_room_for_another` and `new_category`. `.../domain/errors.py` holds the
five refusals this slice's rules raise, and the two package docstrings say what the area owns and the
layer it owns it in. Its tests are `backend/tests/unit/categories/test_categories.py`, ten of them.

**The failing run, and the one before it that failed for the wrong reason.** The first attempt:

```
slice-4-1-red:  finished name=slice-4-1-red exit=2 seconds=10
                tests/unit/categories/test_categories.py, line 108
                def test_CAT_S01_setup_creates_two_income_categories_and_the_twelve_expense_ones()
                SyntaxError: invalid syntax
```

That is my fault and not the code's: the test file was written in three appended pieces, and the
second and third were inserted at a line number that landed **inside** the `create_category` helper
rather than after it, so a signature was cut in two. `.clinerules` section 4 says a RED run must fail
for the right reason — a missing module or a wrong answer, never a typo in the test — so the file was
repaired (the helper's tail moved back up, two orphaned fragments removed), checked with `ast.parse`,
and run again:

```
slice-4-1-red2: finished name=slice-4-1-red2 exit=2 seconds=10
                tests/unit/categories/test_categories.py:22: in <module>
                    from spendle.categories.domain.categories import (
                E   ModuleNotFoundError: No module named 'spendle.categories'
```

That is the right reason: the module did not exist yet.

**What the scenario-named tests of this slice hold.** `CAT-S01` to `S04` and `S09` each end in "a row
was stored", "the count is unchanged" or "three members read three responses", and this slice has no
database; what it has is the record and the order of the refusals, so that is what the five tests
assert, and each docstring names the slice that proves its storage half (4.2 for the tables, 4.7 for
the screens). Three of them earn their names at this level rather than borrowing them: `test_CAT_S01…`
pins the fourteen names, kinds and colours `CAT-R03` lists, so a set that drifts from the spec fails
here first; `test_CAT_S03…` sends the Viewer a taken name **and** an unknown kind and gets the role's
refusal, which is what makes "no row stored" an order rather than a coincidence (`IDN-R50`); and
`test_CAT_S09…` states why the rule is true — a category has nothing a member owns, so there is
nothing for a read to filter on — and holds it two ways, as the record's exact field set and as the
read's own signature, which takes the household and no member. The other five tests are
requirement-named and cover the facts the scenarios lean on: the six fields (`CAT-R01`), name length
and case-folding (`CAT-R02`), the palette and sharing a colour (`CAT-R05`), the role refusal
(`CAT-R06`), and that a kind is one of the two and a made record cannot be edited in place
(`CAT-R07`).



**The gates, run and passed.**

```
slice-4-1c:         finished name=slice-4-1c exit=1 seconds=10
                    ruff check ... 15 × E501 Line too long (101 and 102 > 100)
slice-4-1c2:        finished name=slice-4-1c2 exit=0 seconds=10
                    ruff check (src tests) ... All checks passed!
                    ruff format --check (src tests) ... 290 files already formatted
                    mypy --strict (src and tests) ... Success: no issues found in 290 source files
                    pytest (named backend tests) ... 18 passed in 0.13s
slice-4-1-cover:    finished name=slice-4-1-cover exit=1 seconds=10
                    scenario coverage: 25 of `004-categories.md`'s 30 scenarios have no test named
                    after them yet
```

The first run is kept in the record because it is the honest one: fifteen lines ran one or two
characters over the 100-column limit, all of them in the new files, and every one was a wrapped line
of prose rather than code — so the fix was to rewrap them, and the second run is clean. The coverage
run is expected to fail at this point and is quoted for what it proves: the 25 unnamed scenarios are
exactly slices 4.2 to 4.7's, `CAT-S01`, `S02`, `S03`, `S04` and `S09` are all named, and the spec
parses with no gap in its numbering. The slice gate also ran `tests/unit/test_layering.py` beside the
new tests, because a new area is exactly what that test's real-tree case exists to judge: everything
in `spendle/categories/domain` imports the standard library, `shared/domain` and its own package, and
nothing else.

**What this slice found — the mocks were one category out.** Reading `004` word by word against the
folder before writing a line showed the default set is **fourteen**, not the fifteen the pages said:
`CAT-R03` names "Salary" and "Other Income" and then twelve expense names, and `CAT-S01` counts them
("the twelve expense names of `CAT-R03`"). The pages drew fourteen chips, which is why the total was
easy to miss, and stated fifteen in five places — the totals panel, the note under the table, the
empty state and `rules.html`'s "8 of 15". All five are corrected and the folder re-rendered
(`p4-mocks-render3`, `exit=0`, 15 captures), and the test of `CAT-S01` now pins the list so the two
cannot drift again. The same reading pass removed an empty state's "Restore the default set" control,
which no requirement gives a member: `CAT-R03` says *setup* creates the set, and `CAT-R06` to `CAT-R09`
give a member create, rename, recolour and delete and nothing else.

**Decisions this slice took where the spec was silent.** Each is written into the module it belongs to,
and each is reversible:

- **The palette is eight slots**, `chart-1` to `chart-8`, named after the tokens they are drawn with.
  `CAT-R05` says a colour comes from the project's chart palette, and the approved token sheet holds
  two of them (`--color-chart-1`, `--color-chart-2`); the other six are the addition the phase 4 mocks
  propose. Two categories sharing a colour is allowed (`CAT-R05`), so a palette smaller than the set is
  not a problem — but a set of fourteen drawn from two colours is, and this is the decision the mock
  approval covers.
- **The limit is refused before the name is read** (`CAT-R04` before `CAT-R02`). The role comes first
  (`IDN-R50`), and after that the household's own state comes before the request's fields: at a hundred
  categories a complaint about a name is not what a member has to act on first.
- **`CategoryLimitReached` carries no field**, and `DuplicateCategoryName` carries `name`. The second
  marks a value a member typed; the first is about the household, so a form marks the act. The mock's
  decision 11 was reworded to say exactly this rather than claiming both belong at a field.
- **Setup's categories are made from `CAT-R03`'s own table rather than through `new_category`.** At
  setup there is no acting member for `CAT-R06` to read a role from, and the names, kinds and colours
  are the spec's rather than a request's. They are ordinary rows, which is what `CAT-R03`'s
  "renameable, recolorable and deletable like any other" requires.
- **`require_a_writer` does not read whether the member is active**, and `require_a_creator` does.
  `CAT-R06` names an active member, and `IDN-R44` ends a deactivated member's sessions, so no request
  carries one; the creator check is there for the act that makes a row, exactly as `ACC-R05`'s does.

**Next:** slice 4.2 — the migration and the acts on a category: the `categories` table with the unique
name and its key, the foreign keys `transactions.category_id` and `transaction_splits.category_id`
have been waiting for since `0004`, `category_rules` with the unique priority, and rename, recolour
and delete with its required target. `CAT-S05` to `S08`, RED first through the watcher.

### Phase 4, slice 4.2 — the migration, the acts, and the set setup makes

**What was built.** Revision `0011_categories_and_rules` (`categories` and `category_rules`, their
checks and keys, the two keys `0004` deferred, and two triggers), the area's `adapters/` — `tables.py`
(the application's view of both tables and `FOREIGN_KEYS`), `categories.py` (the store),
`database.py` (one transaction, the trail and the accounts writer handed in), `starting.py` (the writer
`CAT-R03`'s set is made by) — `accounts/adapters/categorised.py` (the four rows a delete moves, behind
a port), `categories/domain/acts.py` (`parse_target`, `renamed`, `recolored`, `checked_target`,
`CategoryUsage`), five new refusals in `categories/domain/errors.py`, `categories/application/` (the
five acts, the read, and the trail's four kinds), the setup seam (identity's `StartingCategories` port,
the call in its transaction, and the composition root's two wirings), and three test files with the
support they needed: `tests/integration/categories/test_schema.py`, `test_category_acts.py` and
`test_setup_categories.py`.

**The failing runs, in the order they happened.** Three are genuine REDs, and one is not — it is here
because it is the honest record:

```
slice-4-2-red:    finished name=slice-4-2-red exit=1 seconds=10   13 × E501 in my own new files
slice-4-2-red3:   finished name=slice-4-2-red3 exit=2 seconds=10  ModuleNotFoundError: No module named
                                                                  'spendle.categories.adapters'
slice-4-2b-red:   finished name=slice-4-2b-red exit=2 seconds=10  ImportError: cannot import name
                                                                  'CategoryNotFound' from ...errors
slice-4-2c-red:   finished name=slice-4-2c-red exit=1 seconds=10  AssertionError: setup made 0
                                                                  categories, not fourteen
```

`slice-4-2-red` is mine and not the code's, and `.clinerules` section 4 says a RED must fail for the
right reason, so it was not counted. Worse, by the time the test file was finished the tables metadata
and the migration were already written, so there was no honest RED for the schema half at all. Rather
than claim one, the adapters package was **moved aside** and the file run again — `slice-4-2-red3` —
which is what a missing implementation looks like: `ModuleNotFoundError`, exit 2; the package was moved
back straight after. The note records it this way on purpose: a test whose failure was never watched
is a test nobody has seen fail.

**What the acts tests hold.** `test_category_acts.py` drives the acts themselves, because the routes
that carry them arrive with the screens (4.7): `CAT-S02` (a taken name refused, the count unchanged),
`CAT-S03` (a Viewer creates nothing, a Member's row is stored), `CAT-S04` (a hundred, then the
refusal naming the limit), `CAT-S05` (both changes, three trail records read back with the member
named), `CAT-S06` (a target of the other kind, refused, with a transaction still where it was),
`CAT-S07` (twelve transactions, two split parts and one rule moved, each checked where it landed, and
the target in the trail), `CAT-S08` (uncategorized is a target; saying nothing is refused), `CAT-S09`
(three members, identical reads, and a read whose signature names no member) — with the two refusals
the act itself adds. `test_setup_categories.py` is `CAT-S01`'s storage half: the real setup route, and
the fourteen rows read out of the database.

**The gates, run and passed.**

```
slice-4-2-red2:   finished name=slice-4-2-red2 exit=0 seconds=10  11 passed  (the schema half; run again
                                                                  inside slice-4-2-done below)
slice-4-2b5:      finished name=slice-4-2b5 exit=0 seconds=10     10 passed  (the acts)
slice-4-2c3:      finished name=slice-4-2c3 exit=0 seconds=20     90 passed  (acts, setup, identity setup,
                                                                  schema and sign-in, and the CLI)
slice-4-2-done:   finished name=slice-4-2-done exit=0 seconds=20  69 passed  (all three categories files,
                                                                  accounts' schema, identity setup, layering)
slice-4-2-cov:    finished name=slice-4-2-cov exit=1 seconds=10   S01–S09 named; S10–S30 unnamed
```

One thing about that list is worth writing down, because it is a fault of mine rather than of the code:
the name `slice-4-2c` was used for two different runs — the schema half's green (11 passed) and then
this stage's first attempt — so `/tmp/slice-4-2c.status` now reads `exit=1`, and the schema half's
green is only readable from `slice-4-2-red2` and from `slice-4-2-done`, which runs the same file again.
A run's name is its evidence (`PLAN.md` section 5), so from here each run gets its own.

The coverage run is quoted for what it proves: `CAT-S01` to `CAT-S09` are all named, and the unnamed
twenty are exactly slices 4.3 to 4.6's. `scripts/check.sh` — the phase gate — is 4.7's, as every
phase's last slice is.


**What the migration found in other slices' tests.** The two keys this revision adds stopped four of
`tests/integration/accounts/test_schema.py`'s tests, and rightly so: they wrote a `category_id` of
`new_id()` — an id nothing held — because until this revision there was nothing for it to hold. The
file now makes a real category row through this area's metadata, the same way it already made the
`households` and `members` rows its accounts point at, so what broke was a shortcut the rule no longer
allows rather than the rule. Three identity test files (`test_setup.py`, `test_schema.py`,
`test_sign_in.py`) had to add the two tables to their own `TRUNCATE` lists, because PostgreSQL refuses
to clear a table another one points at; `tests/support/identity.py` and the accounts and sync schema
files already truncate with `CASCADE` or list their neighbours.

**Decisions this slice took where the spec was silent.** Each is written into the module or table it
belongs to, and each is reversible:

- **A target of *uncategorized* is refused while a split part or a rule names the category.** `CAT-R08`
  allows the target and says every split part and every rule that names the category is *moved* — but
  a split part has to carry a category (`ACC-R31`, `ACC-R33`) and a rule has to carry one (`CAT-R12`),
  so there is nothing to move them to. The refusal names both counts (`UncategorizedTargetNotAllowed`),
  and it is the one state phase 4's mocks do not draw: `docs/mocks/phase-04-categories/` shows two
  refusals beside the delete and would need a third banner, which is the user's to approve before 4.7.
- **A delete whose target is the category being deleted is refused** (`TargetIsTheDeletedCategory`),
  in the domain rather than at the database: the key would refuse it too, as a 500 rather than a
  sentence (`SPD-R27`).
- **A rename compares against the household's *other* names.** `CAT-R02` says a name is unique in the
  household; without leaving the category's own name out of the comparison, a member could never fix
  the case of a name — `"groceries"` could not become `"Groceries"`.
- **The read takes a viewer and nothing else.** There is no member to filter by, because a category
  belongs to the household and to nobody inside it; `CAT-S09` compares three members' answers with one
  another rather than each with a list, which is the only way the test can fail when the rule does.
- **`category_rules` carries its conditions in columns, not in a table of their own.** `CAT-R13` names
  four alternatives (a description test, a payee test, an amount range, an account) and `CAT-R12` asks
  for at least one; the checks make an empty rule, a test with no text, a text with no test and a range
  the wrong way round impossible to store. The slice line names two tables, and a rule spanning several
  categories is out of scope by `004` section 1.
- **Three rules are the schema's rather than a rule in Python**: the name's uniqueness over a generated
  `lower(btrim(name))` key (`CAT-R02`), the hundred-category count as a **deferred** constraint trigger
  (`CAT-R04` — deferred so one commit may delete one and make another), and a `BEFORE UPDATE` trigger
  refusing a change of kind (`CAT-R07`). The store has no method that could change a kind, and now the
  schema would refuse one anyway.
- **Setup writes the fourteen categories in its own transaction, and writes no audit record for them.**
  `CAT-R03` says setup creates the set, so the rows commit with the household, its Founder and its
  session (`SPD-R26`) — through a port the identity area declares and this area implements, handed in
  by the composition root. `CAT-R10` records *changes* with the acting member, and at setup there is no
  acting member: setup's own record (`IDN-R51`) is the one the trail keeps, and the fourteen rows are
  ordinary categories from that moment (`CAT-R03`).
- **The acts are not routed yet.** `POST /api/categories` and its neighbours arrive with the screens
  (4.7), which is how phase 3 handled the same gap; what this slice proves is what the acts write, and
  the composition root is already wired for the writer setup needs.


**Next:** slice 4.3 — the rules engine: the conditions of `CAT-R13`, the normalization of `CAT-R14`,
the priority order and first match of `CAT-R15`, and the paused rule that changes what a later rule
matches. `CAT-S10` to `S15` and `S21`, RED first through the watcher. The `category_rules` table is
already there; what 4.3 adds is the domain that reads it and the act that writes one.


### Phase 4, slice 4.3 — the rules engine, and the three moments a rule is applied

**What was built.** The engine (`categories/domain/rules.py`: `RuleTest`, `RuleState`, `normalize`,
`text_matches`, `matches`, `matching_rule`, `paused`, `resumed`, `RuleConditions`, `Rule`,
`Candidate`, `new_rule` and its checks), nine refusals (`RuleNotFound`, `RuleNeedsACondition`,
`UnknownRuleTest`, `RuleTestIsIncomplete`, `RuleTextIsEmpty`, `RuleRangeIsBackwards`,
`RulePriorityTaken`, `UnknownRuleState`, `UnknownRuleAccount`), the acts
(`categories/application/rules.py`: `ReadRules`, `CreateRule`, `SetRuleState`, `DeleteRule` and
`readable_rule`), the store (`categories/adapters/rules.py`), the one chooser both callers are
handed (`categories/adapters/choosing.py`), the read behind a rule's account condition
(`accounts/adapters/known.py`), and the three seams of `CAT-R16`: `CreateTransaction` and the
import's `_the_transaction` in the accounts area, and the row loop of `_record_the_run` in the sync
area. `tests/unit/categories/test_rules.py` is the engine's own file and
`tests/integration/categories/test_rules.py` is the rules in force, over the real routes, a real
import and a real sync against the fake bank.

**The failing runs, in the order they happened.**

```
slice-4-3-red:        finished name=slice-4-3-red exit=1 seconds=10        mypy: no attribute
                                                                          'RuleNeedsACondition'
slice-4-3-red-tests:  finished name=slice-4-3-red-tests exit=2 seconds=10  ImportError: cannot
                                                                          import name
                                                                          'RuleNeedsACondition'
slice-4-3b-red:       finished name=slice-4-3b-red exit=2 seconds=10       ModuleNotFoundError: No
                                                                          module named
                                                                          'spendle.accounts.adapters
                                                                          .known'
```

The first is not a RED of the test but of the type check: the slice gate runs `mypy --strict` before
`pytest`, so it stopped before the test ran. That is the same fault slice 4.2 recorded, so the run was
retaken the way the last one was — the file was run on its own, inside the toolchain, through the
watcher — and `slice-4-3-red-tests` is what failing for the right reason looks like: the module the
test imports does not exist. The third is the second half of the slice, and the same shape.

**The gates, run and passed.**

```
slice-4-3-green3:   finished name=slice-4-3-green3 exit=0 seconds=80   96 passed
slice-4-3-areas2:   finished name=slice-4-3-areas2 exit=0 seconds=190  934 passed
slice-4-3-cov:      finished name=slice-4-3-cov exit=1 seconds=10      14 unnamed: S16–S20,
                                                                       S22–S30
```

`slice-4-3-green3` is the slice gate: lint, format check and `mypy --strict`, then the two rules
files and the seven that a change in these three areas could break — 4.2's three categories files,
the accounts area's entry, CSV-import and OFX-import files, and the sync's own. `slice-4-3-areas2` is
the whole backend suite apart from the frontend — `tests/unit`, and the accounts, sync, categories and
identity integration suites — run one more time once the regression below was dealt with. The
coverage run says what the slice's own set is: `CAT-S10` to `S15` and `S21` are named, and the
fourteen that are not are exactly 4.4's, 4.5's and 4.6's.


**The regression this slice found, and it is slice 4.2's.** Adding the key on `transactions.category_id`
in `0011` made a real category row the only thing that column may hold, and twelve phase-2 tests
across five files carried a category id nothing names — a placeholder from the days when the column
was a `uuid` and no `categories` table existed. 4.2's own gate ran the three categories files,
`accounts/test_schema.py`, identity's setup test and the layering test, so none of the twelve was in
front of it: it was this slice's wider run — `slice-4-3-areas2`, the whole backend suite — that met
them, and the failure was an `IntegrityError` on `fk_transactions_category_id` rather than a failure
anyone could read as a sentence. They were fixed by writing the rows the labels name, through the
categories area's own metadata: `tests/support/categories.add_category` now takes the id a caller
chooses, and `label_categories` writes a set of them for the household the instance holds
(`IDN-R01`). Nothing in the schema changed and no test's assertion was weakened — what changed is
that a test which used to label a row with an id now labels it with a category.

The accounts test files this touched, and what each of them needed:

| file | what was wrong | the fix |
|---|---|---|
| `test_transaction_entry.py` | three tests entered or edited a row with `new_id()` as its category | each writes a real category first |
| `test_csv_import.py` | one test set a hard-coded uuid on an imported row | it writes the category it names |
| `test_split_transactions.py` | seven tests split or categorised a row with `FOOD`/`TRAVEL`, two ids of the file's own | the file's `a_row` helper writes both rows, and the one test that builds its row without it writes them itself |
| `test_transaction_list.py` | the thirty-two-row builder labelled rows `FOOD`/`TRAVEL`/`HOME` | the builder writes the three |
| `test_account_access.py` | one test read a row back carrying a category | it writes that category |

**Faults of mine, and how each was found.**

- **Three inserts landed inside functions** in `tests/integration/categories/test_rules.py` — the same
  fault slice 4.2 recorded, and this time it happened three times in one file. The file stopped
  parsing, so it was rebuilt from its verified head and the rest appended, and the integration RED
  below was taken after that rebuild rather than before it. The lesson is not new and is worth
  writing down again: an insert by line number into a file that is still growing is not safe, and the
  honest repair is to rebuild rather than to patch the seams.
- **A payee test of mine asserted the wrong operator.** The test held that a payee test of `EQUALS`
  matched `"NETFLIX, INC"` against `"Netflix"`, and the run said no. The test was wrong, not the
  engine: `EQUALS` is the whole of the text, which is what `CAT-R13` says, and the case that was
  meant is `CONTAINS`. It was corrected, and it is said out loud here because `.clinerules` section 4
  asks for exactly that.
- **A CSV description with a comma was not quoted**, so the row arrived as four columns and the import
  stored nothing; `CAT-S11`'s own row — "Whole Foods, Mkt" — is the one that needs the quotes.
- **A second household cannot exist** (`IDN-R01`), so the scoping test could not build one. What is
  varied instead is the viewer's own household id: the lookup is what `IDN-R49` is about, and a viewer
  from elsewhere is a value a request carries.
- **`RuleCategories` was inserted into the middle of `SyncedRows`**, which took `record_balance` with
  it and made the chooser look as though it had one. The type check found it in three places at once;
  the protocol was moved to where it belongs.
- **The engine's operator type was called `TestOperator`**, which pytest tried to collect as a test
  class. It is `RuleTest` — which is also what `CAT-R13` calls it.


**Decisions this slice took where the spec was silent.** Each is written into the module it belongs
to, and each is reversible:

- **A rule's own acts are not appended to the audit trail.** `IDN-R51` lists the acts the trail
  records and `CAT-R10` names a category's; neither names a rule's, and `SPD-R28` asks for a record of
  every *monetary* mutation — a rule moves no money, it decides what a later transaction is
  categorized as. `CAT-R20`'s application of a rule to existing rows **is** recorded, and that is
  4.4's. If a household is later found to want who made a rule, this is where the record would go.
- **An amount range includes both of its bounds.** `CAT-R13` asks for "a minimum and a maximum", and a
  figure a member typed is a bound rather than a value to step over: `-5000` and `-1000` are inside
  the range and `-5001` and `-999` are not.
- **A test and its text move together.** A test with no text, or a text with no test, is refused
  (`RuleTestIsIncomplete`, `RuleTextIsEmpty`) rather than read as a condition that matches
  everything or as one that is silently ignored — which is what the schema's own check says as well
  (`(description_test IS NULL) = (description_value IS NULL)`).
- **A text with no operator counts as something said**, so the refusal a member meets is the specific
  one about the pair rather than `CAT-R12`'s "a rule needs a condition".
- **The category and the account a request names are checked before the priority.** The three come
  after the role (`CAT-R19`, `IDN-R50`) and before the refusal that belongs to the whole request:
  what the member typed is read before the household's state, and the priority's own check is
  `new_rule`'s, where the household's set is already in hand.
- **The account a rule names is one the household holds**, checked by the act through a new port
  (`Accounts`, satisfied by `accounts/adapters/known.py`) so the key cannot answer a mistyped id with
  a `500` (`SPD-R27`). An archived account counts: its rows are still there and a transaction of it
  may still be imported or reported.
- **Pausing and resuming are one act with two values** (`SetRuleState`), because `CAT-R19` lists them
  as one permission and the approved `rules.html` draws them as one control.
- **A delete answers with the rule it removed**, the record `SPD-R28` does not ask for, so a screen
  that has just deleted one still holds what it showed.
- **The chooser is one implementation the callers' own ports are handed.** The accounts area and the
  sync area each declare a `RuleCategories` port of their own (`PLAN.md` section 3, and the same
  arrangement `AuditTrail` and `SyncedRows` already use), and the composition root hands both the one
  `SqlRuleCategories` built on the caller's own connection — so a rule's answer commits with the row
  it is about (`SPD-R26`). The two use cases in the accounts area ask **only when a row has no
  category** (`CAT-R16`'s "at that moment"), and the sync asks for **every** row, because a source's
  answer never carries one.

**Next:** slice 4.4 — applying a rule to transactions that already exist, the report before it, the
second confirmation, the skip of a category a member set, the viewer's scope, and the undo that
restores every previous category (`CAT-S16` to `S20`). The engine, the acts and the row-reads are
here; what 4.4 adds is the read over existing rows, the two-step confirmation, and the audit record
`CAT-R20` asks for.


### Phase 4, slice 4.4 — applying a rule to what already exists, and undoing it

**What was built.** An amendment, applied first: `docs/amendments/004-categories-a-member-set-it.md`,
approved by the user, added `CAT-R36` to `004` and clarified `CAT-R16`, `CAT-R17` and `CAT-R22` (and
that one gained the split-row skip its own schema forces). Then revision
`0012_category_source_and_changes`: `transactions.category_source` (`MEMBER` | `RULE` | `REVIEWED`,
nullable, two checks — the three words, and the value travelling with the category it describes) and
`rule_application_changes` (one row per transaction an application changed, with the category it was
given, the category it had, the member, the instant and the undo's). The two tables' metadata, the two
schema tests, and the five `TRUNCATE` lists across the identity and sync support followed.

The engine's half: `shared/domain/categorisation.py` (`CategorySource`, `CategorisableRow` — the two
values two areas both speak, because a domain may not import another area and an adapter may not
either), `categories/domain/applications.py` (`SkipReason`, `PlannedChange`, `Skipped`,
`ApplicationPlan`, `AppliedChange`, `plan_application`), and `prefilled_from` in
`categories/domain/rules.py`. The acts: `ApplyRule` (`confirm=False` reports and changes nothing;
`confirm=True` is the act the report described), `UndoRuleApplication`, and
`CreateRuleFromATransaction`. The ports: `RuleTransactions` (the rows of the accounts the acting member
may read, their count, one row, and the write) and `Applications` (the record of what an application
changed); the adapters: `accounts/adapters/candidates.py` — the accounts area's own reader and writer,
with `ACC-R09`/`ACC-R11`'s scope in it — and `categories/adapters/applications.py`. Three refusals
joined `categories/domain/errors.py`: `UnknownRuleTransaction`, `ApplicationNotFound` and
`RuleApplicationAlreadyUndone`. Two trail kinds: `rule_applied` (`CAT-R20`'s rule and counts) and
`rule_application_undone` (`SPD-R28`).

The column is written wherever a category is: `CreateTransaction` and `EditTransaction` write `MEMBER`
(a member's own act — `_source_of` in the accounts domain), the `CAT-R16` seam writes `RULE` in both
the import and the sync writer, and this slice's application writes `RULE`. Two writers that *clear* a
category clear the source with it, which the new check forced and the whole-suite run found: the row a
member splits (`cleared_of_its_category`, `ACC-R33`) and the move a category's delete makes to
uncategorized (`SqlCategorisedRows.move_transactions`, `CAT-R08`).

**The failing runs, in the order they happened.**

```
slice-4-4-red:        exit=1  16 E501s in my own new test file (lint, not a RED)
slice-4-4-red2:       exit=1  mypy: no module 'categorisation', no module 'applications', no
                              attribute 'prefilled_from'                                     ← RED
slice-4-4-red3:       exit=2  ImportError: cannot import name 'prefilled_from'               ← RED
slice-4-4-green:      exit=1  19 ruff errors (13 E501 in my own prose, 6 real: two import
                              blocks, two orphans of a script, a missing Sequence import)
slice-4-4-green2:     exit=1  mypy: 2 errors (a narrowed assignment; a dict | None indexed)
slice-4-4-green3:     exit=1  the migration would not import: IndentationError from my own
                              prose script
slice-4-4-green4:     exit=1  the migration imported but ran the wrong thing: NameError
                              'categorized'
slice-4-4-green5:     exit=1  19 errors, one cause: value too long for type varchar(32)
slice-4-4-green6:     exit=1  1 failed, 36 passed: KeyError 'csrf_token'
slice-4-4-green7:     exit=0  37 passed
slice-4-4-green8:     exit=1  2 E501s of mine
slice-4-4-green9:     exit=1  1 E501 of mine
slice-4-4-green10:    exit=0  34 passed
slice-4-4-areas:      exit=1  2 failed, 950 passed
```


**What each of those was.** `red2` and `red3` are the two honest REDs: the modules and the function did
not exist yet, and the first is the type check refusing a name the test imports while the second is
pytest's own collection error — the gate runs mypy before pytest, so both were taken by running the
same test file inside the toolchain, as slice 4.3's note explains.

`green` is the one that matters most, and it is mine: **the prose-reflowing script.** Slice 4.4 wrote a
lot of prose and a lot of it came out a few columns over, so a script was written to re-wrap docstring
and comment lines rather than eighty lines being fixed by hand (slice 2.8 recorded the same shortcut).
The script was wrong three times, and each round broke files rather than tidying them:

| round | what it did | how it was found | files |
|---|---|---|---|
| v1 | joined a comment group keeping the `#` markers inside the text, so a marker landed mid-sentence | `ruff`'s `F821`/`B018` on one line, and reading | 5 |
| v2 | wrapped a comment group with plain spaces as the continuation indent, so **every line after the first lost its marker** | `ruff` (`F821`, `invalid-syntax`), then `ast.parse` on every changed file | 8 |
| v2 again | in the migration the same fault left a prose fragment as a *statement* inside an open `sa.Table(` call — which parses, and fails at run time | `slice-4-4-green3`'s `IndentationError` and `green4`'s `NameError` | 1 |

All three rounds were repaired by hand or by a second script, and the repair was verified three ways:
`ast.parse` over every file the slice touched, `ruff check .` over the whole backend (which is what the
full gate runs, migrations included), and reading the diff of every file the script had rewritten. The
lesson, written down here because it has now happened twice in this project: **a script that re-writes
prose is a code change to every line it touches, and it has to be reviewed like one.** The next slice
that finds itself with eighty over-long comments should fix them by hand.

`green2` is two type errors of mine: `chosen, source = category_id, ...` narrowed `chosen` to `str` and
the else-branch then assigned `str | None`; and a test indexed a `dict | None`. `green5` is one cause
behind nineteen failures: **Alembic's own `alembic_version.version_num` is `varchar(32)`**, and the
revision was first named `0012_a_category_remembers_who_set_it` — 35 characters — so *every* test file
failed at its migration step. The revision is now `0012_category_source_and_changes`, 32 characters, and
that is the name the file carries. `green6` is my fixture's second `api.signed_in(app)`: setup happens
once (`IDN-R01`), so a test that needs a signed-in browser on an instance the fixture already set up
uses `api.joined` instead.


**The two regressions the whole-suite run found, and both are the new check doing its job.** 950 tests
passed and 2 failed, each with
`violates check constraint ck_transactions_a_category_source_carries_its_category`: a row left saying
`MEMBER` with no category is not a state `CAT-R36` allows, and two writers clear a category without
having been told to clear the source.

| file | the act | the fix |
|---|---|---|
| `accounts/domain/splits.py` | `ACC-R33`: a member splits a row, so its category goes | `cleared_of_its_category` drops the source with the value it described |
| `accounts/adapters/categorised.py` | `CAT-R08`: a category's delete moves its rows to uncategorized | `move_transactions` drops the source when the target is uncategorized, and carries it when the target is another category |

Neither of those two tests was in the slice's own gate, and neither could have been: they are phase 2's
tests about phase 2's acts, and what found them was the whole backend suite — the same way slice 4.3's
note records the twelve tests slice 4.2's key had broken. Both are fixed in the code rather than in the
test, and the fix is one line each plus the sentence that says why.


**Decisions this slice took where the spec was silent.** Each is written into the module it belongs to:

- **Only the rows this rule is the winner for are planned** (`CAT-R15`): a row a higher-priority rule
  matches is what *that* rule already decided (`CAT-S12`), so applying a later rule to it would leave
  the stored answer disagreeing with the engine's. A row no rule matches is not this rule's business.
- **Applying a paused rule plans nothing and refuses nothing.** `CAT-R15` passes a paused rule over, so
  the honest answer is a report of zero changes — the spec gives a paused rule no refusal, and inventing
  one would be a rule nobody asked for.
- **A row already carrying the rule's category is counted apart from the skips.** `CAT-R22`'s reasons to
  skip are a member's own category and a split; "it already says what you asked for" is neither, and
  `CAT-S18`'s 35 + 5 needs the reasons told apart.
- **A split row is skipped for its own reason** (`ACC-R31`, `ACC-R33`, and the amendment's addition to
  `CAT-R22`), and the report counts it separately — a row whose value is in its parts cannot be given a
  category at all.
- **A transfer row is *not* skipped.** `ACC-R28` takes a transfer out of the figures for income and
  spending, not out of the rows: it is still a row a category may be set on, and nothing in `004` says
  an application should pass one over.
- **The prefill is `CONTAINS` of the whole description, `EQUALS` of the payee when the row has one, and
  the account** (`CAT-R18`). The mock's `rules.html` draws the prefilled rule as `Starts with WHOLE
  FOODS`; that is the mock's own illustrative value, and cutting a description down to its first words
  would be inventing a merchant nobody stated (`ACC-R24`). The mock is corrected in slice 4.7, where the
  screen is built.
- **A rule made from a transaction is an act of its own** (`CreateRuleFromATransaction`), rather than
  `CreateRule` with prefilled conditions handed in: what `CAT-R18` gives a member is the *starting
  point*, and the member who edits it is making an ordinary rule (`CAT-R12`).
- **The undo refuses a second undo** (`RuleApplicationAlreadyUndone`, 409) — slice 4.4's own refusal, in
  the spirit of slice 4.2's `TargetIsTheDeletedCategory`: "one act" is not true of an application a
  member could undo twice, and the rows it would put back have moved on by then.
- **What the undo restores is a category or an absence, and the source follows**: a member's own
  category is never one an application changed (`CAT-R17`, `CAT-R22`), so a row's previous value was
  either nothing at all or a rule's — `AppliedChange.the_source_it_had` is that reading written down
  rather than a second column.
- **The rows a migration meets are treated as a member's.** A category a row already carried was written
  by a member or by slice 4.3's rule, and which one is not recoverable; `MEMBER` is the reading that
  cannot destroy something a member chose (`0012`'s `BACKFILL`).
- **The two acts are recorded in the trail** (`CAT-R20`'s rule and counts, `SPD-R28`'s restore count) and
  the trail is *not* the undo's source: `IDN-R53` lets only an `ACTIVE` Owner read it, and undoing is not
  an Owner's act alone (`CAT-R19`).
- **A Viewer is refused by the role check** (`CAT-R19` with `ACC-R13`): applying a rule writes a category
  on a transaction, which is a member's act on money data — the refusal `apply-to-existing.html` draws.

**Next:** slice 4.5 — the review queue (`CAT-S22` to `S25`): the transactions no rule categorized, the
count, the one act that sets a category, the act that leaves one uncategorized on purpose (`CAT-R27`,
which is what writes `REVIEWED` into the column this slice added), and the Viewer's read.


### Phase 4, slice 4.5 — the review queue, and the act that takes a row out of it

**What was built.** One read and one act, and a scope that moved to where it belongs.

`backend/src/spendle/categories/domain/queue.py` is what the queue *is*: `ReviewQueue`, whose `count`
is the rows it holds rather than a number of its own (`CAT-R26`, so a figure and the list beneath it
cannot drift apart), and `leaving_it_uncategorized`, the one decision the act makes — a row that
carries no category becomes one left alone on purpose (`CAT-R36`), and a row that carries one is
refused, because "leave this uncategorized" is not a way to empty a category this act never named
(`CAT-R17`). `.../application/queue.py` is `ReadReviewQueue`, which asks no role (`CAT-R28`), and
`LeaveUncategorized`, which does (`CAT-R28` with `ACC-R13`) and writes the source and no category on
the caller's own connection (`SPD-R26`).

`backend/src/spendle/accounts/adapters/waiting.py` is the query, and it is the accounts area's for
the reason slice 4.4's reader is: these are that area's rows. Waiting is one absence with one fact —
no category (`CAT-R24`) and no mark saying a member left it uncategorized (`CAT-R27`, `CAT-R36`) —
and a row that carries parts is not waiting, because `ACC-R31` and `ACC-R33` mean its whole can never
carry a category and counting it would keep the count from ever reaching zero. The order is
`posted_date` descending, then when the row was made, then its id, so a queue read twice is the same
list even though one sync stores several rows at one instant.

`backend/src/spendle/accounts/adapters/scope.py` is new, and it is a fault repaired rather than a
feature added: `ACC-R11`'s conditions were written inside slice 4.4's reader, and the queue needs the
same ones. Two copies of a visibility rule are two chances to disagree about who may see what, so the
conditions moved into one module both adapters use, and slice 4.4's own tests pass through it
unchanged.

`shared/domain/categorisation.py` gains `WaitingTransaction` — the queue's row as a record — and it is
there rather than in the categories domain for the reason `CategorisableRow` is: the query is the
accounts area's adapter's, the queue is the categories area's, and neither area may import into the
other's layers (`tests/unit/test_layering.py` says so, and it caught this the first time round).
`WaitingTransactions` is the port, `categories/adapters/database.py` hands `SqlWaitingTransactions` in
the way it hands in the other four, and `categories/domain/errors.py` gains `RowCarriesACategory`.

**What this slice deliberately does not add: an act that sets a category.** `CAT-R25`'s first half is
satisfied by an act that already exists — a member's edit of a transaction (`ACC-R22`) — and `CAT-S23`
is held by proving that act's effect on this queue: after the Save, the row is gone and the count is
one lower. A second writer of `transactions.category_id` in the categories area would be two acts
writing one column with two sets of rules about splits (`ACC-R33`), which is the drift the two copies
of `ACC-R11` above had already warned about. `CAT-R25`'s second half, making a rule from a row, is
slice 4.4's `CreateRuleFromATransaction` and is not rewritten here.

**The failing runs.** Four, and only one of them is the code's.

```
slice-4-5-red:     exit=1  12 errors: no 'RowCarriesACategory', no module domain.queue,
                           'Acts' has no attribute 'read_queue'/'leave_uncategorized'
slice-4-5-red:     (pytest)  ImportError: cannot import name 'RowCarriesACategory'
                            1 error in 0.06s — the collection error, taken inside the toolchain
slice-4-5-green:   exit=1  1 failed, 8 passed: 409 sync_too_soon
slice-4-5-green2:  exit=0  9 passed
slice-4-5-areas:   exit=0  961 passed in 191.79s
slice-4-5-cov:     exit=1  CAT-S26 to S30, which are 4.6's
```

**The one fault is mine, and it is in the test rather than in the code.** `CAT-S24` asks for a second
sync, and `SYN-R22` lets one connection be synced at most once an hour — the test called the route
twice at one fixed instant, so the second answered `409 sync_too_soon` and the run failed. The
schedule's own tests already had the helper for this (`tests/support/sync.sync_an_hour_later`), and
the test now uses it: the hour an Owner waits, and the same window (`SYN-R23`) asked again. Nothing in
the queue's own code was changed to make it pass.

**Decisions this slice took, each written into the module it belongs to.**

- **The queue is the categories area's and the query is the accounts area's.** The plan's area table
  gives the categories area the review queue, and the transactions are the other area's table, so the
  read crosses a port exactly as slice 4.4's reads do — and the record it answers with lives in
  `shared/domain`, because both areas name it.
- **Setting a category from a queue row is not a new act** (`CAT-R25`): it is the transactions
  screen's own edit (`ACC-R22`), and a second writer of `transactions.category_id` in this area would
  be two acts with two sets of rules about splits (`ACC-R33`) — the same fault the shared scope module
  repaired.
- **"Waiting" is read as the requirement states it, not as the schema happens to hold it**: no
  category (`CAT-R24`) and no mark that a member left it uncategorized (`CAT-R27`). Written as
  "the source is not `REVIEWED`" rather than "the source is nothing", a source added later cannot
  quietly join the queue.
- **A row whose value is in its parts is not waiting**, and the argument is `CAT-R26`'s own: its count
  must be able to reach zero, and a split row's whole can never carry a category (`ACC-R33`).
- **A row that carries a category is refused the act** (`RowCarriesACategory`, 409): "leave this
  uncategorized" is not a way to clear a category, which is the same protection `CAT-R17` gives a
  member's own against every rule.
- **A row whose value is in its parts is not refused the act** — but the act is not offered there
  either, because such a row is not in the queue. Refusing it would be a rule nobody asked for; what a
  stale request can do is write the one fact the queue's own read would act on anyway.
- **The act records nothing in the trail.** `CAT-R10` names the category's own acts and `CAT-R20` the
  application of a rule; `SPD-R28` is about what an act replaced, and this act replaces nothing — and
  a member reverses it with the ordinary act that sets a category, exactly as an edit that sets one is
  recorded nowhere either (`ACC-R22`).
- **The count is the rows and not a second query** (`CAT-R26`), which is why the read carries every
  waiting row rather than a page of them: the count is over the whole scope, so a screen that shows
  part of the queue still reports the whole figure.
- **The order is total** — the day, then when the row was made, then its id — because one sync stores
  several rows at one instant, and a queue read twice has to be the same list.
- **The act's read and its write go through slice 4.4's port** rather than a second port declaring the
  same two operations under another name.
- **A row the member may not read is answered as absent** (`UnknownRuleTransaction`, 404), one answer
  for that and for a row that is not there, as everywhere a row is read by its id (`ACC-R11`,
  `ACC-R12`).
- **`LeaveUncategorized` takes no clock**: the act mints no id and writes no record. `CAT-R36` is a
  fact about a row, not an entity.

**Two things for the mocks, both for slice 4.7, where the screen is built.** `review.html`'s
`left-alone` line says "Left uncategorized on purpose, 26 Nov 2026, by Sam": the column records *that*
the row was left alone, not by whom or when, and the trail that could say so is an active Owner's to
read (`IDN-R53`) — which the Viewer this screen is drawn for is not. No requirement asks for the
attribution, so the line drops it in 4.7 rather than two columns being invented for it. And the
totals panel's "Oldest", "Worth" and "Rules that could answer them" are the screen's own arithmetic
over the rows it already has; `CAT-R26`'s count is the one figure the server returns.

**Next:** slice 4.6 — monthly totals (`CAT-S26` to `S30`): the month's spending per category with a
split counted by its parts (`CAT-R29`), transfers and "leave out of reports" excluded (`CAT-R30`),
income kept apart from spending (`CAT-R31`), the month, the zone, the count and the unreadable part of
the scope named in the answer (`CAT-R32`), uncategorized spending reported on its own (`CAT-R33`), and
one computation the endpoint, the dashboard's panel and the forecast all read (`CAT-R34`, `CAT-R35`).


### Phase 4, slice 4.6 — the month's category totals: one arithmetic, and what it cannot read

**What was built.** One arithmetic, one use case, and a query that borrows the accounts area's own
rule about which rows count.

`backend/src/spendle/categories/domain/totals.py` is the arithmetic and the four records it answers
with: `CategoryTotal` (one category's month, its kind, and the figure), `UncategorizedTotal` (the
money no category holds, with how many transactions that is), `MonthlyTotals` (the month, the
household's zone, the count, the categories and the uncategorized figure, and the accounts the figure
could not be made of), and `monthly_totals`, which walks the rows once and adds minor units as
integers. A row with parts contributes each part to its own category and nothing to a whole of its
own; a row without parts contributes its amount; a row with no category contributes to the
uncategorized figure. Either way a row is **one** transaction in `counted`, so `CAT-R32`'s count is a
count of transactions rather than of the sums that make it up.

`.../application/totals.py` is `ReadMonthlyTotals`: one transaction's reads of the set, the rows and
the accounts the figure cannot be made of, composed by `monthly_totals` into the answer. This is the
one computation `CAT-R34` and `SPD-R36` have in mind — `DSH-R20`'s panel reads it "from `CAT-R29`"
and `FCT-R06` reads the month's actual from the same place — so there is nothing for a second reader
to disagree with.

`backend/src/spendle/accounts/adapters/totals.py` is `SqlCountedTransactions`, and it is the accounts
area's for the reason the queue's reader is: these are that area's rows and that area's rules. It
holds to two of them rather than writing new ones. **Which rows count** is `ACC-R20`, `ACC-R23` and
`ACC-R28`, and it is not re-stated in SQL: the month's rows are read through `SqlTransactions` — the
same repository the accounts list's own month figures come from — and filtered by the existing
`counted_in_figures`, so a deleted row, a row marked "leave out of reports" and either half of a
transfer are out of this figure by the same reading that keeps them out of the list's. **Which
accounts a member may read** is `spendle.accounts.adapters.scope`, which every read of a transaction
already uses. What is new in SQL is one thing: the parts of the month's rows (one query, not one per
row), and the accounts a figure cannot be made of.

`shared/domain/categorisation.py` gains `CountedTransaction` and `CountedPart` beside the three
records already there, and `categories/application/ports.py` declares `CountedTransactions` with the
two reads, wired in `categories/adapters/database.py` as the sixth handed-in port. The tests are
`tests/unit/categories/test_totals.py` (the arithmetic, and a guard that the records are built in one
module) and `tests/integration/categories/test_monthly_totals.py` (`CAT-S26` to `S30` over the real
schema, the real set and the real scope).

**The failing runs.** Five, and the three that are not the toolchain's are three faults of my own.

```
slice-4-6-red-pytest: exit=2  ModuleNotFoundError: No module named
                              'spendle.categories.domain.totals' — both files, 2 collection errors
slice-4-6-red:        exit=1  15 ruff E501: my own docstrings, 101 to 104 characters
slice-4-6-red2:       exit=1  2 files would be reformatted: blank lines I left at both ends
slice-4-6-red3:       exit=1  14 mypy errors: no 'spendle.categories.domain.totals', no 'CountedPart'
                              or 'CountedTransaction' in shared, 'Acts' has no attribute 'read_totals'
slice-4-6-green:      exit=1  35 ruff E501, again mine
slice-4-6-green2:     exit=1  format: a Protocol signature ruff wanted on one line
slice-4-6-green4:     exit=1  3 failed, 9 passed
slice-4-6-green6:     exit=0  12 passed
slice-4-6-cov:        exit=0  scenario coverage: 177 scenario tests, every spec covered
slice-4-6-areas:      exit=0  973 passed in 192.90s
```

**The three faults are mine, and two of them are in tests rather than in the code.** The first two
runs were stopped by my own line lengths and my own trailing blank lines — not the RED, which is why
`red3` was taken: it is the run that fails for the right reason, naming the module and the two records
that did not exist yet. Then the first green attempt failed three ways, and each was a test's mistake
rather than the code's:

1. `test_CAT_R32_every_category_is_named_with_its_kind_and_a_zero` asserted that a month whose only
   row was -1200 of Groceries had a spending figure of zero. It does not: -1200 is spending, and the
   assertion was mine to correct. (The zero the test is about is Dining's, which is the entry a
   category with no rows gets, and that assertion was right.)
2. `test_CAT_S30_the_same_access_reads_the_same_figures` compared Alex's figures with Jordan's —
   which the scenario does not say and the answer cannot do, because Alex's own private card is in
   Alex's figures and not in Jordan's. The scenario's two members are members who may read **the same
   accounts**, so the test now pairs Sam with Jordan (the one shared account) and Alex with a fourth
   member, Pat, who was *granted* Alex's private card: same accounts by two different routes, the
   same figures, and the card in neither Sam's nor Jordan's. That is a stronger reading of `ACC-R11`
   than the one I first wrote, and the first version would have passed only if the scope were wrong.
3. The integration file's account helper wrote a linked account with a connection and no source
   account id, which `accounts.a_linked_account_carries_both` refuses — the helper's mistake, and the
   schema caught it, which is what that check is for.

**Decisions this slice took, each written into the module it belongs to.**

- **The arithmetic is this area's and the selection is the accounts area's.** *Which rows a figure is
  made of* is `ACC-R20`, `ACC-R23` and `ACC-R28`, a rule about rows that already exists in
  `spendle.accounts.domain.reporting`, so the query reads the month through that area's own repository
  and filters with that same function. The alternative — the exclusion written as conditions in this
  slice's SQL — was rejected for the reason slice 4.5's shared scope module exists: two readings of
  "which rows count" are two chances for the categories figure and the accounts list's month figure to
  disagree, and `SPD-R36` exists to forbid exactly that.
- **The kind decides which side of the month a figure is on, and the sign is the rows'.**
  `CAT-S28`'s refund lowers what Shopping spent instead of appearing as income, which is `004`'s own
  definition of spending and is *not* how the accounts area's own month figures read the same rows
  (`MonthFigures` splits by the sign of the amount, `ACC-R38`). The two are different figures about
  different things — money in and out, against a category's month — and `FCT-R06` and `DSH-R13` read
  the category one by name from here, so the difference is visible rather than a contradiction.
- **Income and spending are never netted** (`CAT-R31`): two properties over the figures, no field that
  adds them, and `test_CAT_R31_a_refund_reduces_spending_and_the_two_sides_are_never_netted` asserts
  both numbers against one month so the arithmetic cannot start quietly netting.
- **The uncategorized money is not part of `spending`** (`CAT-R33`). The month's spending is the
  expense categories' own; `DSH-R20` draws the uncategorized figure as its own row "rather than folding
  it into a category", and a reader that wants the month's whole spend adds it deliberately. This is
  named here because a forecast reading "spending" might want everything: phases 6 and 8 read both
  figures from this one answer, so the choice is a line in this note rather than a number hidden in a
  sum.
- **Every category is answered for, a zero included, in the household's own order** (`CAT-R32` with
  `CAT-R11`). An entry left out of the answer is a zero the reader supplied for itself (`SPD-R25`), and
  the mock's own table draws a figure — an em dash — against each of the fourteen. The order is the
  store's (the name key, then the id), so a figure read twice names the same categories in the same
  order; a screen that wants the largest first sorts them (`DSH-R20`).
- **`CAT-R32`'s "any part of the viewer's scope it could not read" is a linked account holding no live
  transaction.** The nearest precedent is `ACC-R17`'s: a linked account no sync has reported on "is
  counted while adding nothing to the total", and a figure that is short by it says so rather than
  being a smaller number presented as complete (`SPD-R25`). Two things were deliberately *not* this
  answer's: the source having stopped reporting an account or a sync being stale (`SYN-R45`,
  `DSH-R22`), which is the sync area's own fact and the dashboard's own sentence, and a *manual* account
  with nothing in it, whose month genuinely is a zero because what a member entered is all of it.
- **No role is asked, and the month is named by the caller.** Reading a figure is a Viewer's as much as
  a Member's (`CAT-R11`, `DSH-R11`), and "this month" is a question only a screen can ask, because the
  clock that decides it is `DSH-R01`'s and `SPD-R06`'s. The zone in the answer is the viewer's own,
  which is the household's (`SPD-R07`).
- **The count is a count of transactions.** A split is one transaction and two sums, so
  `MonthlyTotals.counted` counts it once — which is the figure the mock's "214 transactions" draws,
  and what `CAT-R32` means by "the count of transactions it covers".
- **The records are built in one module, and a test says so.** `CAT-R34`'s three readers cannot be
  compared yet — two of them do not exist — so `test_CAT_R34_a_month_is_built_in_one_place` walks the
  package and asserts that `MonthlyTotals`, `CategoryTotal` and `UncategorizedTotal` are constructed
  only in `categories/domain/totals.py`. Its docstring says what it does not prove: a later module
  could re-implement the arithmetic in values of its own, and that is what phases 6 and 8's own tests
  of `CAT-S30` are for.

**For the mocks, one thing to know when 4.7 builds the screen.** `categories.html`'s uncategorized row
draws "5 transactions · 12 to review". The five is this answer's `uncategorized.counted`, which is the
month's; the twelve is the queue's own count (`CAT-R26`), which is every waiting transaction whatever
its date. The screen reads both — this answer does not carry the second, and should not: a month's
figure is a month's. Everything else the panel draws is what the answer now returns: the cover count,
the month and the zone in the hint, and each category's figure with its kind deciding which column it
sits in (an expense category's in "Spent this month", an income category's in "Income this month").

**Next:** slice 4.7 — the categories UI: the five screens of the approved
`docs/mocks/phase-04-categories/` over these routes and acts, the categories endpoint the totals are
read from (`CAT-R34`) among them, the rules and the queue screens, the sub-navigation the mocks decide,
and the palette the token sheet still owes. **Then the full gate, a handoff and a stop.**


### Phase 4, slice 4.7, first half — the categories API, and the four things the screens changed

**The approval first, because it was the gate.** The phase 4 mocks were approved on 2026-12-02 as
drawn — the twelve decisions, Categories as a Settings item, the money area's third sub-navigation
item, and the six chart colours — and the corrections the spec forced were made before any code, each
recorded in `docs/mocks/phase-04-categories/README.md` under "What slice 4.7's review changed". The
palette landed in both token sheets (`--chart-3` to `--chart-8`; `--color-chart-3` to
`--color-chart-8`), with the ratios beside each value as those files' convention requires, and the
phase 0 renders are unchanged: 11 pages, 33 captures over both folders, `p4-mocks-render4 exit=0`, and
`git status` lists no phase 0 PNG.

**What was built.** The categories area's HTTP layer, which is what every screen of this phase reads:
`categories/api/categories.py` (the set, a create, a rename, a recolour, a delete with its required
target, and `CAT-R34`'s month), `categories/api/rules.py` (the four acts on a rule, the rule a
transaction prefills, and `CAT-R20`'s three: the report, the application and the undo),
`categories/api/queue.py` (the read and `CAT-R27`'s explicit act) and `categories/api/facts.py` (the
shapes, in the parents' conventions: minor units, UTC instants, plain dates, and a colour crossing as
the token's own name rather than a hex value). `categories/api/viewer.py` declares this area's own
`RequestViewer`, the third of those in the codebase, because an area does not import another's api
layer. `entrypoints/api.py` builds the categories area's own database — the trail, the rows a delete
moves, the rows a rule's acts read and write, the queue's rows, the account a rule may name and the
rows a month's figures are made of, each handed in from the area that owns it — and disposes it with
the other two engines.

**Four things the screens changed, and each is recorded rather than quietly patched.**

1. **`CAT-R19`'s "change" had nothing behind it.** This area's own role check and its port said
   pausing was the only way a stored rule changed; the approved `rule-editor.html` has drawn an Edit
   control and a Save since its first render. `EditRule` and `rules.edited` are now the act, with the
   same checks a create makes and the rule's own row left out of the priority comparison — so a member
   can save a rule without changing its priority, exactly as a category can be renamed to fix its own
   case.
2. **`CAT-R08`'s counts are read before the delete, from the same route as the category.**
   `GET /api/categories/{id}` answers a category *and* what names it, because the approved
   `categories.html` says "It names 12 transactions, 2 split parts and 1 rule condition today" beside
   the control that deletes it. `ReadOneCategory` is the use case; the alternative — the screen
   reading the category and then three counts — could show a count for a category that had moved.
3. **A per-rule "Matched, 30 days" figure had no requirement and no computation.** Removed from
   `rules.html` and `rule-editor.html`, with the editor's panel re-titled around the fact the API
   does answer (`CAT-R20`'s would-change figure and how many accounts it would read).
4. **The apply report's figures were one row's worth of arithmetic from being right.** The report now
   says how many it skipped *for each* reason (`CAT-R22`), the two split rows say so, and the largest
   figure is 35 — the rows the act would change (`CAT-R20`, `CAT-S18`) — which is what the page's own
   result and undo had said all along.

**The runs, in the order they happened, and the RED is the last one.** That is said plainly rather
than tidied. The tests were written first, but the first *honest* observation of them failing had to
wait until my own lint, format and typing faults had been cleared out of the way and until they were
run against a tree from which the routes had been parked (`entrypoints/api.py` at `HEAD`,
`categories/api/` moved aside) — the eleventh run of the slice. Two of the earlier runs failed on my
own line lengths and one on a test helper's annotation, and `red5` failed with twenty-four errors that
had nothing to do with the routes at all: the tests were async and pytest had no plugin for them,
because the marker this repository's tests carry (`@pytest.mark.anyio`) was missing. **A run that
fails is not a RED unless it fails for the reason the slice is about**, so all of them are here:

```
p4-mocks-render4:   exit=0  11 pages, 33 captures; the phase 0 sheets' PNGs unchanged
slice-4-7-red:      exit=1  ruff: 10 E501 in my new tests — not the RED
slice-4-7-red2:     exit=1  mypy: a test helper typed dict[str, object] and iterated it
slice-4-7-red3:     exit=1  the same class of fault again — still not the RED
slice-4-7-green:    exit=1  ruff: 14 E501 in my new source docstrings
slice-4-7-red4:     exit=1  format: one call the formatter wanted on one line
slice-4-7-red5:     exit=1  24 failed in 0.69s — the wrong reason: no async plugin
slice-4-7-green2:   exit=1  ruff F401: two facts classes imported and unused
slice-4-7-green3:   exit=1  format: a trailing blank line at the end of facts.py
slice-4-7-green4:   exit=1  mypy: Money() with no minor_units — a currency taken wrongly
slice-4-7-green5:   exit=1  ruff F401: Money, now unused
slice-4-7-green6:   exit=1  24 failed in 0.77s — the same missing marker, still not the RED
slice-4-7-green7:   exit=1  20 failed: KeyError 'csrf_token' — a second setup per file is refused
slice-4-7-green8:   exit=0  24 passed in 7.60s               ← the GREEN
slice-4-7-red6:     exit=1  24 failed in 5.33s, every one `assert 404 == 200/409/403`  ← the RED
slice-4-7-areas:    exit=0  997 passed in 202.34s            ← the whole backend, no regression
```

**Three test-harness faults of mine, each worth naming because each hid the truth for a run or two.**
The missing `@pytest.mark.anyio` (six runs) made every test fail for a reason that had nothing to do
with the code. The missing per-test truncation — the `empty_tables` fixture every other integration
file in this repository has — made the *second* test in a file fail with `KeyError: 'csrf_token'`,
because a household is a singleton and setup is closed once one exists (`IDN-R01`). And `Money()` with
no amount was a report naming its currency by building a second amount. All three are the same kind of
mistake: a fact about the harness that I assumed instead of reading.

**Decisions this half takes, each written into the module it belongs to.**

- **The report and the application are one route with two answers** (`POST .../applications` with
  `confirm`), because `CAT-R20` makes the second request a *second confirmation* of the first: what a
  member confirmed is what the act does, and two routes would need a report held between them.
- **The undo answers with what came back** — the application id, the count and the rows — rather than
  a bare `204`, because `CAT-R21` restores a set of categories and a screen that had only a `204`
  could not say which.
- **The delete's target is a query word, and saying nothing is the domain's own refusal.** `target` is
  a category id or `uncategorized`; a request that states none arrives as `None`, and
  `NoDeleteTargetGiven` answers it, so a missing target and an empty one are one refusal rather than a
  framework-shaped `422`.
- **The month is a query word a request must state**, parsed by this area's own `parse_month` in
  `categories/domain/totals.py` — the same rule as the accounts area's, written again rather than
  imported, because an area does not reach into another's layers. It is the third such duplication in
  this codebase and the cheapest of the three.
- **Money's shape here is `spending_minor` and `income_minor` with the currency named once**, never
  netted (`CAT-R31`), and the uncategorized figure is *not* inside `spending_minor` (`CAT-R33`): a
  reader that wants the month's whole spend adds it deliberately, which is what the screen will do.
- **A refusal is the code a form branches on** (`SPD-R27`): kinds, colours and the state cross as
  text and are parsed by the domain, so an unknown kind, an unknown colour, a taken name and a
  malformed month are the same shape as everything else in this application.

**What is left, and it is the larger half.** The five screens of the approved mocks over these routes:
`features/categories/` with its screens and their vitest tests, the Settings sub-navigation item, the
money area's third item (which changes a page phase 2 approved), a `lib/api/categories.ts`, and the
mock's own debts — the queue's `left-alone` line without the attribution, and the editor's panel as
corrected. **No screen and no frontend test is written before that, and none has been.**

**Next:** slice 4.7's second half — the categories screens — and then `scripts/check.sh`, the full
gate. **Then a handoff and a stop.**


### Phase 4, slice 4.7, second half — the five screens, and three figures moved to where their act lives

**What was built.** The five screens of the approved folder, over the routes the first half built.
`features/categories/` holds `CategoriesLayout` (The set | Rules, with the count beside the second),
`CategoriesScreen`, `RulesScreen`, `RuleEditorScreen`, `ApplyScreen` and `ReviewQueueScreen`, with
`wording.ts` for this area's words — the kind, the state, the eight colours, the two skip reasons, and
the two renderings that are rules rather than choices: `normalize`, which *draws* the comparison
`CAT-R14` makes rather than asserting it, and `thisMonth`, because the screen is what reads the clock
(`CAT-R34`). `lib/api/categories.ts` is every call of the area, one function per route, with the five
shapes the first half decided each named where it stands. `features/categories/routes.tsx` gathers the
addresses: four under `/settings/categories`, and the queue as an export the money area nests.

**Five files outside the area changed**, and each says why it did. `SettingsLayout` gains the
Categories item (decision 1). `identity/routes.tsx` nests `categoriesRoutes`. `MoneyLayout` gains the
third item **and reads `CAT-R26`'s count to draw beside it**, because the item is the layout's and a
screen cannot put a figure beside a navigation item it does not draw (decisions 2 and 3).
`accounts/routes.tsx` nests the queue's route. `components/ui/primitives.tsx` gains `NavSection`, so a
sub-navigation item may carry a count as text (`SPD-R34`). And `lib/api/accounts.ts` gains
`setTransactionCategory`: `CAT-R25` says the action in a queue row *is* a transaction's own edit
(`ACC-R22`), so the queue sets one field through that area's call rather than sending an edit that
claimed to know a row's payee, note and report flag — which it was never shown.

**The three mock corrections the build found, and the render.** `docs/mocks/phase-04-categories/`
now records, under "What the build found", three figures a page drew that the screen owning them would
have had to ask for separately: the rules list's inline preview of an application (a report, one
request per rule, for a rule the list is only showing), the editor's copy of the same two figures, and
the uncategorized row's "12 to review", which is the *queue's* count appearing on a screen that reads
the month's. Two of the three are corrected in the HTML and the third's row reads what the month's own
answer carries (`CAT-R33`'s `counted`); `p4-mocks-render5 exit=0` re-rendered all five pages. **Only
two PNGs changed** — `categories.png` and `categories.frame.png` — because the other two corrections
are below the fold of a 1440x900 capture, which is the limitation this folder's own note already
names.

**The runs, and this time the RED is the first one.** The tests were written before any screen, and
the first run failed for exactly the reason it should:

```
slice-4-7-ui-red:    exit=1  7 files failed (7): five screens unresolvable, the api module absent,
                             and the two navigation tests failing on routes that did not exist  ← RED
slice-4-7-ui-green:  exit=1  4 failed, 54 passed — three faults of mine in the tests, each named below
slice-4-7-ui-green2: exit=0  7 files, 58 passed                                     ← the GREEN
slice-4-7-ui-types:  exit=1  13 type faults of mine, every one named by the compiler
slice-4-7-ui-types2: exit=0  tsc --noEmit
slice-4-7-ui-all:    exit=0  27 files, 195 tests (58 of them this slice's), no regression
p4-mocks-render5:    exit=0  5 pages, 15 captures; only the two pages the corrections touched
slice-4-7-gate:      exit=1  my invocation, not a failure: the gate with no option demanded every
                             spec of phases 5 to 10; every earlier step had passed
slice-4-7-gate2:     exit=0  GATE PASSED — ruff, format, mypy --strict, 997 passed in 52.69s, the
                             ops tests, tsc, 195 vitest, the compose check, 177 scenario tests
```

**Four faults of mine, three in the tests and one class across the source**, each named rather than
quietly fixed. `ApplyScreen.test.tsx` asserted one row named "Dining" where the report skips three rows
carrying it; `CategoriesScreen.test.tsx` asserted one "November 2026" where the figure *and* the note
under it say the month — the note being the whole point of `CAT-R32`; `RulesScreen.test.tsx` read
priorities with a `.money` selector that also matched the totals panel's three figures, and the
conditions test queried the DOM before the read resolved. The compiler then found thirteen faults of
one kind in my source: under this TypeScript, `useQuery`'s `data` is `T | undefined` even after an
`isPending` guard, so every list in this area is read with a fallback — `?? []` — which is how the
accounts screen has read its own since phase 2.

**Decisions this half takes, each written into the module it belongs to.**

- **The report is read, not fired.** `ApplyScreen` reads `CAT-R20`'s report through `useQuery`, because
  the same call without `confirm` changes nothing: it is a read with a body, the cache is what stops it
  being asked twice, and a member who comes back to the sheet sees the same figures rather than a
  second request. The confirmation is the mutation, and only it changes anything.
- **The counts a delete would move are read when the delete panel opens**, from the one route that
  answers a category and what names it together (`CAT-R08`), which is where the mock's decision 6 puts
  them. The set's "Named by rules" column is counted from the rules themselves — one read — rather than
  from a per-row usage read for every category on the page.
- **A rule's fields are built from the rule once.** The editor derives its conditions from the answer
  the first time it has one (`conditions === null`), so an answer arriving late or again cannot
  overwrite what a member is typing, and a rule's own id and priority are what they start on.
- **One refusal is the screen's own**, and it is the only one: amount text that is not an amount.
  `RuleSubmission` carries minor units as integers (`SPD-R01`), so there is nothing to send and no
  request for the API to refuse — every other refusal in this area is the API's own words.
- **The cross-area reads, named.** `money`, `monthWords`, `moment` and `postedWords` come from the
  accounts area's `wording.ts`, because `SPD-R08` is one rule and a third copy of it could drift;
  `setTransactionCategory` comes from that area's calls, because `CAT-R25` makes the act that edit;
  a rule's account condition is named by reading the accounts the viewer may see and falls back to the
  id, which is what phase 2's decision 9 settled for an id a screen does not know (`CAT-R13`); and the
  queue's count is read by the layout that draws the item it sits on (`CAT-R26`).
- **The rows a report skipped are named by the ids it returns.** `CAT-R22` asks the report to say how
  many it skipped for each reason, and the report holds a transaction id, a reason and the category the
  row carries; a description and a date are facts that answer does not have, so the screen draws what
  is there rather than asking for more.

**One thing the note above says is superseded, and it is said here rather than left to be found.**
Slice 4.6's note closes with "the screen reads both" — the month's cover count and the queue's own count
(`CAT-R26`) — for `categories.html`'s uncategorized row. It does not, and it should not: the queue's
count is the *queue's* answer, read from its own route, and a screen about a month's figures reports what
that answer carries. The row names `CAT-R33`'s `counted` instead, and the mock was corrected with it
("What the build found" in the folder's README).

**Next:** the phase is complete and the gate is green. **A commit and a push await the user's word**
(section 12), and the working tree holds this slice's changes until then.


### Phase 5, slice 5.1 — what repeats, and what does not

**What was built.** A new bounded context, `spendle.bills`, with its domain layer only so far.
`backend/src/spendle/bills/domain/detection.py` holds `Cadence` (`BIL-R02`'s five), `Spacing` with
`SPACING` — each cadence's months or days, the room a date may drift, and the least occurrences that
may make a candidate (`BIL-R02`, `BIL-R04`) — the `Candidate` record, `takes_part_in_detection`, and
`detect_candidates` with the steps it is made of: the groups, the cadence each group matches, the day
a monthly family keeps (`BIL-R03`), and the amounts (`BIL-R05`, `BIL-R06`).
`backend/src/spendle/shared/domain/recurrence.py` holds `RecurringRow`, the record that crosses the
area boundary — it is here rather than in either area for the reason
`spendle.shared.domain.categorisation` is: the bills area groups by it and the accounts area's read
builds it, and no area reaches into another's layers (`PLAN.md` section 3). Its tests are
`backend/tests/unit/bills/test_detection.py`, fifteen of them: nine named after `BIL-S01` to `S09` and
six requirement-named for the facts the scenarios lean on.

**The failing run, and the exit that proves the reason.** Started through the watcher as the rules
require, against the rows the accounts area's read will hand over and nothing else:

```
slice-5-1-red:  finished name=slice-5-1-red exit=2 seconds=10
                tests/unit/bills/test_detection.py:22: in <module>
                    from spendle.bills.domain.detection import Cadence, Candidate, detect_candidates
                E   ModuleNotFoundError: No module named 'spendle.bills'
```

That is the right reason: the area did not exist. Detection is a computation and a proposal
(`BIL-R09`), so the whole slice is a function of rows to candidates and the tests need no database:
what they assert is the answer.

**What the scenario-named tests hold at this level, and where the storage half lives.** `BIL-S01` to
`S09` each end in a stored candidate, a bill or a due date, and this slice has none of those three
tables, so every test names its own half in its docstring and asserts what the layer can: 5.2 is the
five tables, the dismissal and the one row a repeated run must leave (`BIL-R07`); 5.3 is the
occurrences a confirmed bill computes; 5.4 and 5.6 are the scope a read selects in. Three of them earn
their names here rather than borrowing them. `test_BIL_S04…` holds `BIL-R05`'s price step from the
outside — the fourth payment is half again as large as the three before it and the candidate keeps all
four rows, with the most recent amount on it, which is what `BIL-R14` prefills. `test_BIL_S05…` holds
the refusal and the cadence refusal together. And `test_BIL_S07…` holds its two exclusions *against
their own controls*: the same pair unlinked **is** a quarterly candidate and the same pair without the
flag **is** an annual one, so the test fails if the exclusion goes back to passing a group on — a test
that only asserted "no candidate" would pass for the wrong reason, because a pair is refused by the
occurrence count as well. The three requirement-named tests cover the two behaviours no scenario names:
a group whose rows a member has categorised as income (`BIL-R06`) and the fifth's own boundary
(`BIL-R05`).

**The gates, run and passed.**

```
slice-5-1-green:   finished name=slice-5-1-green exit=1 seconds=10
                   ruff check ... Found 52 errors, every one E501 Line too long (101 to 103 > 100)
slice-5-1-green2:  finished name=slice-5-1-green2 exit=0 seconds=10
                   ruff check (src tests) ... All checks passed!
                   ruff format --check ... already formatted
                   mypy --strict (src and tests) ... Success: no issues found in 346 source files
                   pytest (named backend tests) ... 15 passed in 0.03s
slice-5-1-cover:   finished name=slice-5-1-cover exit=1 seconds=10
                   scenario coverage: BIL-S10 to BIL-S37 have no test named after them
```

The first run is kept because it is the honest one, and it is a bigger one than any earlier slice's:
52 lines ran one to three characters past the hundred-column limit — 44 lines of prose inside
docstrings, 3 `#:` comments, 3 single-line docstrings and 2 lines of code (two asserts in the tests,
which were split over two lines each by hand; the other six lines the script could not rewrap were the
three single-line docstrings and the same two asserts, and two of the docstrings lost a word or two to
fit). The prose was rewrapped by a throwaway script written for the job (`/tmp/reflow.py`, **not**
committed — it is a one-off, and `PLAN.md` section 3 names no prose-wrapping tool): it reflows the
paragraphs of every docstring and comment block, and it **refuses to write a file whose words changed**,
comparing every word before and after, so what moved is line breaks and nothing else.

The coverage run is expected to fail and is quoted for what it proves: the 28 unnamed scenarios are
exactly slices 5.2 to 5.7's, `BIL-S01` to `S09` are all named, no test names a scenario that does not
exist, and the spec parses with no gap in its numbering.

A new area is exactly what the real-tree case of `tests/unit/test_layering.py` exists to judge, so it
was named beside the new tests rather than assumed:

```
slice-5-1-layers:  finished name=slice-5-1-layers exit=0 seconds=10
                   ruff check ... All checks passed!
                   ruff format --check ... already formatted
                   mypy --strict (src and tests) ... Success: no issues found in 346 source files
                   pytest (named backend tests) ... 23 passed in 0.13s
```

The 23 are the 15 detection tests and the 8 layering ones, the last of which walks `backend/src` with
`ast`: everything in `spendle/bills/domain` imports the standard library, `shared/domain` and its own
package and nothing else, and the new record in `shared/domain` is what keeps the accounts area's read
from importing the bills area's domain to build one.

**What this slice found in the spec, and what it did about it.** Reading `005` word by word against its
own requirements before writing a test found two defects, neither of them a change of intent and
neither of them touched in `specs/`: the proposal is `docs/amendments/005-bills-s08-and-s18.md`, and it
waits for the user's decision.

1. **`BIL-S08` cannot be reached as written.** Its `THEN` is *two candidates exist, one per account*,
   and its `GIVEN` is two "NETFLIX" transactions on two different accounts — one row each. `BIL-R04`
   requires three occurrences for a monthly candidate, so one row per account is no group at all and
   the consequence cannot follow. The point the scenario makes is `BIL-R01`'s and it is right: grouping
   is by merchant **and** account. The amendment proposes the three rows per account that make the same
   point reachable. The test named after it holds the proposed wording — three rows on each of two
   accounts — and its docstring says so, so the day the user decides otherwise the scenario's words and
   the test are corrected together rather than the test being quietly reinterpreted.
2. **`BIL-S18`'s last two words are stranded at the end of the file.** The scenario ends "WHEN it is
   resumed, THEN it is", and `counted again.` sits after `BIL-S37`, below section 4.4 — its tail came
   away when that section was inserted between them. Nothing about `BIL-R21` changes; the repair is to
   move those two words back. Slice 5.3 is where the scenario is tested, so no test of this slice
   depends on it either way.

Reading it also settled one thing that looked like a defect and is not: `BIL-S07`'s "monthly pair" is
exact rather than loose, because a transfer link joins exactly two rows (`ACC-R27`, `ACC-R28`), so the
only cadences such a pair could ever satisfy are the two that need two occurrences — which is where
the test's controls come from.

**Decisions this slice took where the spec was silent**, each written into `detection.py`'s own
docstring so a wrong one is visible rather than buried, and each reversible:

- **A step is between two levels that each hold.** `BIL-R05` says "one steady jump from one amount to
  another", so the rows are read in date order and a step is a split into a before and an after where
  *each* side is within a fifth of its own median. Two levels is the most a group may hold: 100, 160,
  260 is refused rather than read as one step of many. This is what makes `BIL-S04`'s jump a step and
  `BIL-S05`'s four different amounts no candidate.
- **The income exclusion is the group's, not the row's.** `BIL-R06` excludes "a group of transactions
  that a member has explicitly categorized as one of the `INCOME` categories": a group whose rows are
  income, not a group that holds one income row. Detection proposes and a member decides (`SPD-R21`),
  so the smaller refusal is the right one — and the test holds both halves of that reading.
- **A group matches at most one cadence**, tried from the tightest spacing outwards, so a group that
  could be read two ways cannot answer two candidates for one merchant and account (`BIL-R07`).
- **A monthly family keeps the largest day its rows show.** February the 28th after January the 31st is
  a month clamping a day rather than a bill moving its date, which is why `BIL-S02`'s candidate is the
  31st — and the same clamp `BIL-R17` will do for a due date in slice 5.3.
- **Absolute amounts are what the fifth is measured on.** `BIL-R01` looks at expenses only, so the sign
  is the same on every row of a group and carries nothing of its own; the room is compared as a ratio
  of integers in minor units, so no cent is rounded twice (`SPD-R01`).

**Next:** slice 5.2 — the five tables, the acts on a bill, and the repeatability that stores one
candidate however often detection runs. **A commit waits for the user's word** (section 12); the working
tree holds this slice's changes and the amendment proposal until then.


### Phase 5, slice 5.2 — the five tables, and the one row a repeated run leaves

**What was built.** The bills area's other three layers, and half a table's worth of another area's.
`migrations/versions/0013_bills.py` is the five tables of `005` with their checks, keys and two indexes,
and `backend/src/spendle/bills/adapters/tables.py` is the same schema as the application sees it, with
`FOREIGN_KEYS` as the list of keys a migration has to write because an area's metadata may not name
another area's table. The domain gains `bills.py` (`BIL-R10`'s record, `BIL-R14`'s prefills, `BIL-R13`'s
one-off, `BIL-R19`'s change, the next date a cadence expects, and the checks that shape a bill),
`candidates.py` (`BIL-R07`'s row, the group detection found) and `dismissals.py` (a member's no, the six
calendar months it holds for, and the two halves of a restore), and `detection.py` gains
`with_the_income_mark`. The application layer is `ports.py` (three of this area's repositories, two
adapters of other areas and the trail), `detection.py` (`RunDetection`) and `bills.py`
(`ConfirmCandidate`, `AddBill`, `ChangeBill`, `DismissCandidate`, `RestoreCandidate`, `ReadBills`). The
adapters are one module per port plus `database.py`, and two reads cross areas:
`accounts/adapters/recurring.py` is the household's live expense rows as `RecurringRow`s, and
`categories/adapters/income.py` is the ids of the income categories `BIL-R06` needs.

**The failing run, and the three before it that did not count.** The tests came first, and the honest
RED is the fourth attempt:

```
slice-5-2-red:      finished name=slice-5-2-red exit=1 seconds=10
                    ruff check ... Found 53 errors: 48 E501 of my own prose, 2 F401, 3 PT018  ← not a RED
slice-5-2-red2:     finished name=slice-5-2-red2 exit=1 seconds=10
                    ruff format --check ... 3 files would be reformatted                          ← not a RED
slice-5-2-red3:     finished name=slice-5-2-red3 exit=1 seconds=10
                    mypy --strict ... 17 errors, 16 of them the missing modules and one test of mine
slice-5-2-redtests: finished name=slice-5-2-redtests exit=2 seconds=10
                    tests/unit/bills/test_bills.py:21: in <module>
                        from spendle.bills.domain.bills import ...
                    E   ModuleNotFoundError: No module named 'spendle.bills.domain.bills'
                    ERROR tests/unit/bills/test_bills.py
                    ERROR tests/integration/bills/test_bills.py
                    ERROR tests/integration/bills/test_detection.py
                    ERROR tests/integration/bills/test_schema.py
                    !!! Interrupted: 4 errors during collection !!!
```

The first three are lint, format and type faults of mine — 53 over-long lines, three files ruff would
have reformatted, and one test reading `StoredCandidate.count` where the field is `occurrences` — each
fixed before the run after it, so the RED that stands names the missing code and nothing of mine. That is
the discipline slice 2.5's note argues for, and it cost three extra runs this time because the prose was
written in one pass; the reflow script of slice 5.1's note (`/tmp/reflow.py`, still not committed) did
the prose, and `ruff format` the code.

**The gates, run and passed.**

```
slice-5-2-green10: finished name=slice-5-2-green10 exit=0 seconds=20
                   ruff check (src tests) ... All checks passed!
                   ruff format --check ... 366 files already formatted
                   mypy --strict (src and tests) ... Success: no issues found in 366 source files
                   pytest (named backend tests) ... 36 passed in 5.24s
slice-5-2-suite:   finished name=slice-5-2-suite exit=0 seconds=60
                   pytest -q -n auto tests ... 1048 passed in 53.50s
slice-5-2-cover:   finished name=slice-5-2-cover exit=1 seconds=10
                   scenario coverage: 005-bills.md: BIL-S15 has no test named after it ...
                   ... to BIL-S37, which is slices 5.3 to 5.6's work
```

The whole suite is here because this slice changed code outside its own area, and that is exactly what a
slice gate cannot see: the identity test support's `truncate` — and the three identity test files that
keep their own copy of its list — had to learn the five new tables, or twenty-odd existing test files
would have failed with `cannot truncate a table referenced in a foreign key constraint`; and
`accounts/domain/transactions.py` gained `merchant_of`, with `fingerprint_of` calling it, so that
`ACC-R24`'s normalization is one reading rather than two now that detection groups by it.

**Four faults of my own, three in the tests and one in a shared helper**, each found by a run rather
than by reading:

- `test_BIL_R38` dismissed the candidate it had just confirmed, which the slice's own refusal
  (`CandidateIsAlreadyABill`) prevents — correctly, since `BIL-R11`'s two answers are alternatives. The
  test now arranges a second group to dismiss, which is what a member would do.
- `test_BIL_R06` put the income rows and the expense rows of one merchant on one account, and they were
  therefore **one group** of six rows with two rows on each date — refused for its shape rather than for
  the income mark, so the test would have passed for the wrong reason. It now uses two accounts, and the
  only difference between the refused group and the proposed one is the category, which is what the
  requirement is about.
- `test_BIL_S13`'s two bills were made at the same instant of the fixed clock, so the list's order was
  the id's rather than creation's and the assertion read a tie. The two acts are a day apart now, and the
  test also reads the list twice and asserts the two answers are the same order.
- `candidate_values` in the schema test was missing `last_posted_date`, which the migration refuses as
  null — a helper of mine that had drifted from the table it writes, which is what that test exists to
  catch.

**Decisions this slice took where the spec is silent**, each written where it is decided rather than
only here:

- **A dismissal takes the proposal away, and the dismissal row is the record of it.** `BIL-R11` records a
  dismissal "against that merchant, account and cadence", which is exactly a candidate's identity, and
  `BIL-R12` says the group is not proposed again for six months. So the candidates table holds proposals
  and nothing else, and "is this group away?" is one dismissal row's answer. Restoring by hand marks that
  row restored rather than deleting it, because a member's restore and a window that ran out are
  different facts about one record and the trail cannot tell them apart afterwards otherwise.
- **Detection is the household's, not a member's.** `RunDetection` takes a household and a clock and no
  viewer: `BIL-R07` asks for one candidate per merchant, account and cadence however often detection
  runs, and two members' runs answering differently would break exactly that. The scope a *read* is
  limited to is `BIL-R36`, and `ReadBills` says in its own docstring that slice 5.6 is where it applies.
- **The income mark is made here, from the categories area's own answer.** `BIL-R06`'s "one of the
  `INCOME` categories" needs a kind that lives in another area's table, so a port answers with the ids
  and `with_the_income_mark` marks the rows — rather than a join written into the accounts area's read,
  which would be a second reading of what income means.
- **A candidate's next due date is the date its cadence expects after the group's last row**, which is
  why `StoredCandidate` carries `last_posted_date` at all: a run's instant cannot stand in for it. The
  clamp of `BIL-R17` is the same arithmetic, written once in `bills.py` and read by slice 5.3.
- **A candidate a bill came from is neither confirmed again nor dismissed** (`CandidateIsAlreadyABill`),
  and **a dismissal that has been restored is not restored again** (`DismissalAlreadyRestored`). Both are
  this slice's own refusals, in the shape phase 4 settled for its two (`CAT-R08`, `CAT-R21`), and both
  keep the schema's keys from arriving as a `500`.
- **A bill's two texts and its amount are checked as `ACC-R19` checks them**: 1 to 200 characters, an
  amount that is not nought, and a tolerance of 0 to 100 per cent where 0 is `BIL-R23`'s exact match.

**The spec question this slice found, and what it did about it.** `CAT-R08` moves the transactions, the
split parts and the rules that name a category — the three kinds of row that existed when `004` was
written. `BIL-R10` adds a fourth: a bill may name a category. Nothing in either spec says what a
category's delete does with one, and the categories area counts what names a category through a port the
accounts area satisfies, which knows nothing of this area's tables. So `bills.category_id` is
`ON DELETE SET NULL`: a category that goes leaves the bill in place, uncategorized, which `BIL-R10`
allows and which cannot fail the delete. The question is put to the user as
`docs/amendments/005-bills-and-a-category-delete.md`, with the two readings and what each would change;
`RESTRICT`, which is every other key in this area, would have turned the category screen's own delete
into a key violation, and moving the bills instead needs an amendment to a phase that is already built
and approved screen by screen.

**Next:** slice 5.3 — the occurrences a confirmed bill computes, `BIL-R16` to `BIL-R21` and `BIL-S15` to
`S18`, including `BIL-R17`'s clamp counting forward from the next due date this slice stores.
**A commit waits for the user's word** (section 12); the working tree holds this slice's changes and the
two amendment proposals until then.


### Phase 5, slice 5.3 — the twelve months, and the day February cannot take away

**What was built.** The dates a confirmed bill falls due on, and the two acts that move them.
`bills/domain/occurrences.py` is new: `Occurrence` (the row `bill_occurrences` holds, with
`is_paid`/`is_skipped`/`is_settled`), `Window`, `the_dates_of`, `an_occurrence_of`, `the_window_of`,
`is_in_the_past`, `the_day_to_count_from`, `the_open_ones` and `the_settled_ones`. `bills/domain/bills.py`
gains `counts_as_committed` (`BIL-R21`, `FCT-R08`) and the two state moves `paused` and `resumed`;
`errors.py` gains their pair of refusals. The application gains `ReadOccurrences`, `PauseBill` and
`ResumeBill`, the helpers `the_fresh_occurrences`, `the_day_a_bill_keeps`, `give_the_bill_its_dates` and
`recompute_the_occurrences`, and the three acts that already existed now write the schedule inside
themselves: `ConfirmCandidate` and `AddBill` give a new bill its dates, `ChangeBill` recomputes them
(`BIL-R19`, `BIL-R20`). The adapter is `bills/adapters/occurrences.py` (`write`, `all_of_bill`,
`replace_the_open`), built in `SqlRepositories` like the other three. Tests are
`tests/unit/bills/test_occurrences.py` (12 rules) and `tests/integration/bills/test_due_dates.py` (10
scenarios, `BIL-S15` to `S18` named), with the three deferred clauses of `S10`, `S12` and `S14` now
asserted where they said they would be.

**The failing run, and the one before it that did not count.**

```
slice-5-3-red:      exit=1  mypy --strict: 91 errors — "await" outside coroutine (70-odd), then the
                            missing module. My own fault: the ten new integration tests were written
                            `def` where they needed `@pytest.mark.anyio async def`.        ← not a RED
slice-5-3-red2:     exit=1  ruff and format clean; mypy --strict: 13 errors, every one of them the
                            code this slice was about to write — `spendle.bills.domain.occurrences`
                            (2×), `paused`, `resumed`, `BillAlreadyPaused`, `BillNotPaused`,
                            `counts_as_committed`, `PauseBill`, `ReadOccurrences`, `ResumeBill`, and
                            the one `no-untyped-call` that followed from `ReadOccurrences` not being
                            there.
```

**The gates, run and passed.**

```
slice-5-3-green3:   exit=0  ruff All checks passed!; format 370 files already formatted;
                            mypy --strict Success: no issues found in 370 source files;
                            pytest (five bills test files) 44 passed in 6.91s
slice-5-3-suite:    exit=0  pytest -q -n auto tests: 1068 passed in 52.81s   (the whole suite)
slice-5-3-cover:    exit=1  expected: BIL-S19 … BIL-S37, 19 scenarios, are 5.4's, 5.5's and 5.6's
```

The whole suite was run because a fifth repository joined `Repositories` and a third table joined the
acts' transactions. Every one of the five bills test files is in the slice gate because `S15`'s
arithmetic touches what `S10`, `S12` and `S14` defer, and because the detection and schema tests hold
the same rows from the other side.

**Three faults of my own, all in the tests, each found by the run after it rather than by reading.**
The ten new integration tests were written `def` with `await` inside them, so the gate's first RED did
not report the missing code at all: 91 mypy errors, seventy-odd of them `"await" outside coroutine`,
which named the marker I had forgotten instead of the module I had not written. That is the run that
does not count, and the RED that stands is the one after it. Then the refusals of `BIL-R21`: the test
resumed the bill it had *just paused* and expected `BillNotPaused` — a bill it had paused is exactly
the one that resumes, so the assertion called a working act broken. And its last assertion read the
trail's order between two acts of one fixed instant, which is the id's order and not the acts': two
kinds, one of each, compared sorted now, with a comment saying why.

**The readings this slice took where the spec is silent**, each written where it is decided rather
than only here:

- **Twelve months is a window, and the date twelve months on is the first not written.** A monthly
  bill therefore holds twelve dates rather than thirteen, a quarterly four and an annual one; a count
  of dates or an inclusive end would both read "forward for 12 months" as something it does not say.
  `BIL-R13`'s one-off is the exception whose whole schedule is the single date it falls due on.
- **Nothing trims the dates already past.** "SHALL mark the ones already past" is the date itself
  (`is_in_the_past`): `FCT-R11` counts an overdue occurrence until it is paid or skipped and `BIL-R29`
  derives `OVERDUE` from the same date, so the schedule holds the months behind as well as the twelve
  ahead, and a member entering a bill they have had for a year sees that year.
- **The day a bill keeps rides on the candidate, not on a date.** `BIL-R17`'s clamp makes a 31st
  bill's February date the 28th, and a schedule that read the day back off a date would keep the 28th
  for ever after — the drift `BIL-R03` exists to prevent. So the day is carried at confirmation from
  the group (which is what 5.2 stored `day` on a candidate for), and a bill a member made by hand, or
  one whose next due date a change named, keeps the day of the date it states — which is what makes
  `BIL-R19`'s recomputation follow the date the member chose.
- **A skipped occurrence is settled, like a paid one.** `BIL-R20` names only the paid half of what a
  recomputation leaves alone; a skip is `BIL-R29`'s other state a member has dealt with, and a fact
  they gave that the row holds (`BIL-R30`). `the_settled_ones` is both, so moving a date does not
  quietly undo a member's skip.
- **A one-off's window is the wider seven days.** `BIL-R18` sets the window by cadence and a one-off
  has none; seven days is the room a single payment gets, where no window at all would leave it
  unmatchable.
- **Pause and resume are each one act, and pausing recomputes nothing.** A second pause and a resume
  of a bill that is not paused are refused with a code in the shape `DismissalAlreadyRestored` has, so
  the trail holds one record of each act and not two of one (`BIL-R38`); and no date moves when a bill
  stops being counted, because `FCT-R09` reads the state rather than the rows.

**The question this slice leaves open, and why.** Nothing in `005` moves a bill's next due date as
time passes: the schedule is the twelve months from the first due date, and only a member's own change
(`BIL-R19`, `BIL-R20`) recomputes it. A bill confirmed thirteen months ago therefore holds twelve
dates that are all past, and its committed contribution to the months ahead — which `FCT-R08` sums
from the stored occurrences — would be nothing. `FCT-R04` says the forecast recomputes its whole
horizon rather than keeping stored rows, which suggests phase 6 may work those dates out again itself;
`BIL-R33`'s upcoming list in slice 5.6 cannot, because it reads the rows. The reading taken here is
the literal one — `BIL-R16`'s twelve months from the first due date, with nothing rolling them
forward — and `recompute_the_occurrences` is the single function any later slice would call to roll
them, so taking the decision when the slice that needs it arrives is a small change and not a rewrite.
It is recorded here rather than invented quietly in 5.6, and it is put to the user with this handoff.

**Next:** slice 5.4 — matching a payment to a due date, `BIL-S19` to `S26` and `BIL-R22` to `R28`,
which reads `the_window_of` and `amount_tolerance_percent` as this slice and 5.2 left them. **The
mocks of phase 5 do not exist yet** (`docs/mocks/phase-05-bills/`, the four screens `PLAN.md` lists):
they are a prerequisite of slice 5.7 under `.clinerules` section 7, not of the slices before it, so
they are due before the screens and not now. **A commit waits for the user's word** (section 12).


### Phase 5, slice 5.4 — which payment paid the date

**What was built.** The rule that decides a match, the two ways it is run, and the member's own
answer to it. `bills/domain/matching.py` is new: `the_merchant_form` (`ACC-R24`'s form, read on both
sides of the comparison), `the_room_in_minor_units` and `is_within_the_tolerance` (`BIL-R23`),
`pays` (the six conditions of `BIL-R22`), `the_days_a_payment_may_fall_in`, and `the_payments_of`
(`BIL-R24`: rows in date order, each taking the nearest open date). `bills/domain/unmatches.py` is
new too — the pair a member's unlink is about (`BIL-R26`, `BIL-R27`) — and `domain/occurrences.py`
gains the two writes a member's acts make, `paid_by` and `opened_again`. The application gains
`bills/application/matching.py`: `match_the_payments` (rows handed over), `match_the_household` (the
household's rows read in the span of its windows), `match_the_dates_written` (what the three acts
that write dates call) and `UnlinkTransaction`. The three acts of 5.2 and 5.3 now match as soon as
their dates exist, which is `BIL-R25`'s second half. The adapter is `bills/adapters/matching.py`
(`SqlBillMatching`, built on the caller's own connection), and the other direction is a new bills
port, `MatchableTransactions`, satisfied by `accounts/adapters/matchable.py`.

**The crossing is one record, and it carries the row's own text.** `shared/domain/matching.py` is new:
`MatchableRow` — the account, the day, the amount, the description and `ACC-R23`'s flag — which is
what the accounts area hands over when a member's own entry or an import stores a row, and what the
sync area hands over when a source's answer stores one. The record was first written carrying
`ACC-R24`'s *merchant* rather than the description; it was changed while wiring the sync, because the
sync area may not read `ACC-R24` and a second reading of it written there would be the drift that
form exists to prevent. The form is now applied by the rule that compares, to both sides, so a bill
confirmed from a candidate meets the rows it was found among and a member's own text meets a bank's
wording.

**The sixth table, and the only one this slice adds.** `bill_unmatches` (`0014_bill_unmatches`):
household, bill, transaction, the member, the instant, and a unique key over the bill and the
transaction — so "is this pair refused?" is one row's answer, and unlinking a pair, linking it again
in 5.6 and unlinking it once more moves that row rather than adding a second. Every key is
`ON DELETE RESTRICT`, and `ACC-R20`'s delete being a marker is what keeps that from mattering.

**The failing run.** The first RED the gate produced was not the code's: it was 8 ruff errors, seven
of them my own prose running past 100 columns and one an unsorted import block. The RED that counts
is the run after those were fixed:

```
slice-5-4-red2:  exit=1  ruff and format clean; mypy --strict: 11 errors, every one naming code
                         this slice was about to write — `spendle.bills.domain.matching` (2×),
                         `spendle.shared.domain.matching`, `spendle.bills.adapters.matching`,
                         `spendle.accounts.adapters.matchable`, `spendle.bills.application.matching`,
                         `spendle.bills.adapters.tables.bill_unmatches` (2×),
                         `OccurrenceNotFound`, `OccurrenceIsNotPaid`, and the two `create_database`
                         calls that did not yet take the reader and the matcher they now take.
```

**The gates, run and passed.**

```
slice-5-4-green5:  exit=0  ruff All checks passed!; format 379 files already formatted;
                           mypy --strict Success: no issues found in 379 source files;
                           pytest (four bills test files) 39 passed in 6.75s
slice-5-4-suite2:  exit=0  pytest -q -n auto tests: 1088 passed in 53.57s   (the whole suite)
slice-5-4-cover2:  exit=1  expected: BIL-S27 … BIL-S37, 11 scenarios, are 5.5's and 5.6's
```

The whole suite is run rather than the slice gate alone because this slice reaches into two other
areas: a member's own entry and an import now match inside the accounts area's acts, and a sync
matches inside the sync area's — so every test that creates a transaction or syncs one goes through
the new code, and the sixth table is in every `TRUNCATE` list.

**Six faults of my own, each found by a run rather than by reading.** The first three are the
checks catching a mistake as it was made: the sync hook landed inside the account loop, which ruff
refused as a syntax error, six prose lines ran past 100 columns, and a `date` import was missing.
Then ten tests passed and nineteen errored because the sixth table was in seven `TRUNCATE`
lists — `identity.truncate` and four test files' own copies — that did not name it. Then two failed
for reasons about the tests themselves: `BIL-S19`'s bill expected -4999 where the scenario says
-1599, so the tolerance being tested was not the one the scenario names, and `BIL-S24` handed the
database a made-up id where the column is a UUID. The commit that carries this slice says the same
things rather than leaving them to a later reader.

**Decisions this slice took where the spec is silent**, each written where it is decided:

- **A date a member skipped is not paid.** `BIL-R22` names the date that is "not yet paid" and says
  nothing about a skipped one; `BIL-R20` calls the skipped row settled exactly as it calls the paid
  one, and `the_open_ones` has excluded both since slice 5.3, so the rule reads the same list.
- **A paused bill's dates are still paid.** `BIL-R22` names six conditions and no state of the
  bill, and `BIL-R21`'s pause is about the committed figure (`FCT-R09`) rather than about matching.
- **The tolerance's room is whole minor units.** `BIL-R23`'s ten per cent of an amount in minor
  units is a whole number of them, rounded half away from zero, and `BIL-R22`'s "within ... of the
  occurrence's expected amount" is that room either side of it.
- **The payee is not consulted.** `BIL-R22` names "the transaction's merchant or description", and
  `ACC-R24` defines a transaction's merchant as the form the description gives it — so the rule
  compares the one text the bill stores against the row's own description, and no area reads
  another area's normalisation.
- **A bill with no account pays nothing.** The first condition is the same account, and a bill
  `BIL-R10` allows to have none has no account for a row to be on.
- **The refusal is per pair.** `BIL-R27` says "that bill", so an unlink stops that bill and that
  transaction and leaves the same transaction free to pay another bill.

**Next:** slice 5.5 — the state of a date, the skip a member makes and the thirty days they read
next, `BIL-R29` to `R33` and `BIL-S27` to `S32`.
**A commit waits for the user's word** (section 12).


### Phase 5, slice 5.5 — the state a date is shown as, and the skip a member makes

**What was built.** The state, the words it is read as, the one act a member takes on a date, and
the list they read next. `bills/domain/states.py` is new: `State` (the five of `BIL-R29` and
`BIL-R32`'s paused), `ShownOccurrence` (a date with its state and its text), `UpcomingEntry` (the
five facts `BIL-R33` asks an entry to name), `the_state_of`, `the_state_text`, `the_days_until_due`,
`as_shown`, `counted_as_committed` and `the_upcoming_list`, with the two numbers `R29`'s seven days
and `R33`'s thirty. `bills/application/states.py` is new: `ReadOccurrenceStates` (one bill's dates,
each as it is shown today), `ReadUpcoming` (the household's next thirty days) and `SkipOccurrence`
(`R30`), with `the_day_it_is` reading the instant the member is in and `the_date_and_its_bill` the
lookup both the read and the act make. `bills/domain/occurrences.py` gains `skipped_by`, the write
`the_settled_ones` has been reading since 5.3, and `errors.py` the pair that write refuses:
`OccurrenceAlreadyPaid` and `OccurrenceAlreadySkipped`.

**Nothing else moved.** No table is added and no column is: every state is derived, so both reads
write nothing at all, and a skip is one row's two columns. No port is added either — the day is the
member's own (`IDN-R13`), which the viewer already carries, exactly as
`accounts/application/listing.py` reads "this month" — and the routes that carry these acts arrive
with the screens in slice 5.7, as the routes of 5.2 to 5.6 do.

**The failing run.** The first RED never reached a test: ruff format refused two lines I had
wrapped by hand that fit on one, which cost one run and no information — my fault, and the second
of the two cheap mistakes this slice made. The RED that counts is the run after it:

```
slice-5-5-red2:  exit=1  ruff and format clean; mypy --strict: 6 errors, every one naming code
                         this slice was about to write — `spendle.bills.domain.states` (2×),
                         `spendle.bills.application.states`, `OccurrenceAlreadyPaid`,
                         `OccurrenceAlreadySkipped`, and the `Returning Any` that follows from a
                         read whose record did not exist yet.
```

**The gates, run and passed.**

```
slice-5-5-green6:  exit=0  ruff All checks passed!; format 383 files already formatted;
                           mypy --strict Success: no issues found in 383 source files;
                           pytest (the two states test files) 21 passed in 2.41s
slice-5-5-suite:   exit=0  pytest -n auto -q: 1109 passed in 53.25s   (the whole suite)
slice-5-5-cover:   exit=1  expected: BIL-S33 … BIL-S37, the five scenarios 5.6 owns
```

The whole suite is run although this slice adds no port and changes no other area's code: it
touches `tests/support/bills.py`, which every other bills test builds its acts from, and the suite
is the only check that would notice a helper broken for a file this slice did not open.

**Four faults of my own, found by runs, and the checks caught each one as it was made.** Two of the
five runs between the RED and green were the same habit twice — lines wrapped by hand that fit on
one, first in the tests and then again in the domain — and two new files arrived without a trailing
newline, then with one blank line too many at the end. The last run failed for a real reason: the
two tests that arrange a paid date handed `mark_paid` an id this file made up, and the
`paid_transaction_id` column of `bill_occurrences` is a key, so the database refused it with a
foreign-key violation. Both now
write the transaction row through the accounts area's own support first and then the column that
names it, which is the shape slice 5.3's own test uses; the docstring of `mark_paid` says so.

**Decisions this slice took where the spec is silent**, each written where it is decided:

- **A date just behind is due soon until its window closes.** `BIL-R29` calls a date overdue only
  once "it is past, its window has closed", and due soon when it is "within 7 days ahead", so a
  date two days behind a monthly bill — whose window a payment may still fall in (`BIL-R18`) —
  is neither by the letter of the rule. Calling it upcoming would say the opposite of the truth
  about a bill that has gone by, and calling it overdue would nag about one that can still be paid,
  so it is due soon until the window shuts. A weekly bill's date three days behind *is* overdue on
  the same day, which is what makes the reading the cadence's room rather than a number chosen
  here — and `test_BIL_R29_a_date_a_payment_may_still_pay_is_due_soon_and_not_upcoming` holds both
  halves.
- **The pause is a sixth state, not a mark beside one.** `R29` names five states and `R32` says a
  paused bill's date "SHALL be shown as paused and SHALL NOT be `OVERDUE`" — a different state
  rather than the same one with a note, so `State` holds six and an API carries one value.
- **A pause overrides what is read off a date and not what a member gave.** A paid or skipped date
  of a paused bill keeps `PAID` or `SKIPPED`: `R32` is about how a bill that contributes nothing to
  the forecast displays, and drawing a payment as a pause would hide a fact the member made.
- **The list holds what nobody has dealt with.** `R33` covers "the next 30 days ordered by date",
  and a date a member has paid or skipped is not next: it needs nothing from them, and naming it as
  coming would be the one thing that list is not for. A paused bill's dates stay in it (`R32`).
- **A date that has gone by is not "next".** The list starts at the day it is read on, which is
  what makes it the same set for two members reading it on the same day.
- **The day is the member's own.** `SPD-R06` reads "this month" where the household is, and `IDN-R13`
  lets a member set a display zone of their own; `accounts/application/listing.py` reads its month
  that way, so the states do too. The sync area's use of the *household's* zone is about the dates
  it stores (`SYN-R35`) — a state is read for the member asking for it.
- **Two bills due on one day are ordered by description and then by id.** `R33` says "ordered by
  date" and a tie is not its business; an order with a tie-break is one the same data gives twice.
- **The skip is recorded in the trail, though `BIL-R38`'s list does not name it.** `R38` enumerates
  the acts on a *bill*; a skip is an act on one of its dates, and the trail is where this area keeps
  its acts (`IDN-R51`), with the date, the bill and the day in the record. It is the first act of
  this area whose record comes from that reading rather than from `R38`'s list, and the test for it
  says so.
- **Nothing takes a skip back.** `R30` names one act — "mark an occurrence `SKIPPED`" — and no
  un-skip, so this slice adds none: a skip settles a date the way a payment does (`BIL-R20`), and a
  member who mis-clicks has no way back through the application. The row keeps who skipped it and
  when, so an amendment could add one, and the question is put to the user with this handoff
  alongside the two proposals already open.

**Next:** slice 5.6 — the price history and the scope a read selects in, `BIL-R34` to `R37` and
`BIL-S33` to `S37`, including `BIL-R26`'s hand-link, which the link act of 5.4 deliberately left
here because what it records is `BIL-R34`'s entry. It is also the slice that runs into 5.3's open
question about nothing rolling a bill's dates forward, and the two amendment proposals the user has
not answered.
**A commit waits for the user's word** (section 12).


### Phase 5, slice 5.6 — the price a bill moved to, and the scope a bill is read in

**What was built.** The entry a hand link leaves behind, the acceptance that makes it the bill's
expectation, and the one line that says which bills a member may read. `bills/domain/prices.py` is
new: `PriceChange` (the four facts `BIL-R34` names and the two `BIL-R35` fills in), `a_price_change_of`,
`an_accepted_price`, `the_bill_priced_at` and `priced_at`. `bills/domain/visibility.py` is new:
`is_readable` and `the_bills_a_member_may_read`, which is `BIL-R36` and `BIL-R37` as one line.
`bills/application/prices.py` is new: `LinkTransaction` (`BIL-R26`'s other half, and the moment an
entry is written), `AcceptPriceChange` (`BIL-R35`) and `ReadPriceHistory`, with
`price_change_details` for the trail. `bills/application/readable.py` is new: `readable_bill`,
`the_date_and_its_bill` and `the_accounts_the_member_may_read`, the lookups every read and every act
of this area begins with, gathered from the two modules that each had a copy of one.

**Two ports, and one of them answers another area's rule.** `PriceHistory` is this area's fifth store.
`ReadableAccounts` asks the accounts area which accounts a member may read, because that is `ACC-R09`
with `ACC-R11`, a rule about its own table — so `spendle.accounts.adapters.scope` gains
`SqlReadableAccounts` and `SqlMatchableTransactions` gains `find_readable_by_id`, which is the row a
hand link names, read in the member's own scope (`ACC-R12`). `Occurrences` gains
`write_what_they_expect` (`BIL-R35`'s one write to a schedule), and `errors.py` the four refusals this
slice takes: `OccurrenceIsSkipped`, `TransactionNotFound`, `PriceChangeNotFound` and
`PriceAlreadyAccepted`.

**No table, no column, no route.** `bill_price_history` was written by the migration in 5.2, so this
slice fills a table rather than adding one; the routes arrive with the screens in 5.7. The one thing
that moved in code this slice did not write is `UnlinkTransaction`, which now uses the shared
`the_date_and_its_bill` instead of its own copy of that lookup — which is also how an unlink comes to
be scoped by `BIL-R36` at the same time as the link it mirrors.

**The failing runs.** Four runs before the RED that counts, and the first three are my own mistakes
found by the checks rather than by me — the same habit that cost 5.4 and 5.5 a run each, in a bigger
dose: 23 ruff errors in the first run, six of them long prose lines in two new test files and one
import block out of order, and then two more prose lines in the support module. The second run also
caught a slip of the edit tool's: an `insert_line` that was meant to replace a line added a second
copy and left a function's closing bracket inside its own signature, which ruff read as four syntax
errors. The third was one line the formatter wanted joined. **The RED that counts is the fourth**,
and it is the one worth keeping: ruff and format clean, and ten `mypy --strict` errors in four files,
every one naming code this slice was about to write —

```
slice-5-6-red4:   exit=1  ruff and format clean; mypy --strict: 10 errors, naming
                          spendle.bills.domain.prices, spendle.bills.domain.visibility,
                          spendle.bills.application.prices, SqlReadableAccounts,
                          create_database(readable_accounts=...), and four refusals —
                          OccurrenceIsSkipped, TransactionNotFound, PriceChangeNotFound,
                          PriceAlreadyAccepted
```

**The gates, run and passed.**

```
slice-5-6-green2:  exit=0  ruff All checks passed!; format 392 files already formatted;
                           mypy --strict Success: no issues found in 392 source files;
                           pytest (the four new test files) 18 passed in 3.20s
slice-5-6-suite:   exit=1  pytest -n auto -q: 1127 passed in 54.82s   (the whole suite)
                           ops tests, tsc --noEmit, vitest 195 passed, docker compose config:
                           all green
                           scenario coverage: the only failing step, and it names 006 to 010
                           only — every scenario of 005-bills.md now has a test
```

The whole battery is run rather than the slice gate alone because this slice reaches into shared
code: `SqlMatchableTransactions` is handed to the accounts and sync areas as well, the
`Occurrences` port gained a method, `UnlinkTransaction` was refactored, and 5.2's `Repositories`
gained two members — so every test that writes a transaction, syncs one or unlinks a payment goes
through what this slice moved. The suite's 18 new passes are exactly this slice's tests (1109 →
1127), and the coverage step's failure is the state of the project rather than a fault: `check.sh`'s
own usage text says the full coverage requirement is the phase-end one, and 005 is now complete.

**Decisions this slice took where the spec is silent**, each written where it is decided:

- **The entry's old amount is the bill's, and the room the payment missed is the date's.** `BIL-R23`
  gives a tolerance "of the occurrence's expected amount" and `BIL-R35` makes an accepted entry the
  bill's new *expected* amount, so the comparison the link makes is the occurrence's and the record
  it writes is the bill's. The two agree for every date a link can reach — a recomputation writes the
  open rows with the bill's own amount (`BIL-R19`) — and a settled row, which may still hold an older
  amount, is not one a link touches.
- **The entry is written only when the amount is outside the room**, and the room is judged by
  `is_within_the_tolerance` of `spendle.bills.domain.matching` — the same function the rule reads —
  so "outside the tolerance" cannot mean one thing to the rule and another to the record. `BIL-R34`'s
  "only when" is held by a test of its own: a link of -1600 against -1599 pays the date and writes no
  entry.
- **`BIL-R34`'s "a member accepts a suggested match that the tolerance refused" has no act of its own
  in `005`.** The requirement names two ways an out-of-tolerance amount gets tied to a bill, and only
  one of them is an act any requirement of this spec states: `BIL-R26`'s hand link. A "suggested
  match" is a screen's presentation of a row that did not pay a date — 5.7's, when there are screens
  — and accepting it is that same link, so the entry is written by the act that ties the amount and
  never by a read. A second act, if the user wants one, needs a requirement of its own; that is put
  to them with this handoff.
- **"The occurrences that are not yet paid" is the open ones.** `BIL-R35` names the paid half, and
  `BIL-S34` calls the rows that move "the bill's open occurrences" — the word slice 5.3's
  `the_open_ones` has carried since: so a paid date keeps what it was expected to be paid, and a
  skipped one is settled the same way (slice 5.5's reading of `BIL-R20`). `S34`'s test holds all
  three at once: the paid row, the skipped row and the open ones.
- **Accepting a price moves amounts and no dates.** `BIL-R25` matches when a transaction arrives or
  when a bill's dates are recomputed, and `BIL-R35` does neither — so the acceptance runs no match,
  and the dates the bill holds are the ones it held before it. The test holds that too, because the
  tempting wrong implementation is a recomputation.
- **A link asks what the row is, and nothing the rule would ask.** `BIL-R22`'s account, amount, text
  and window are the rule's six conditions, and a hand link is the exception the same requirement
  names; what it asks is that the date is one nobody has settled and that the transaction is one the
  member may read.
- **A skipped date is refused, not cleared.** A link to a date a member has skipped raises
  `OccurrenceIsSkipped` rather than quietly dropping their skip: a skip settles a date the way a
  payment does (`BIL-R20`), `BIL-R29` has no state for a row that is both, and slice 5.5 refused the
  mirrored act for the same reason. The way back from a skip is still nothing, which is 5.5's open
  question and not one this slice answers by overwriting what a member said.
- **The transaction a link names is read in the member's own scope.** `ACC-R12` makes a row as
  visible as the account it sits in, so an id nobody holds, an id of another household's row and a
  row on a private account the member may not read are one refusal (`TransactionNotFound`) — asked of
  the accounts area through the port, because `ACC-R11` makes no exception for an Owner.
- **A bill with no account is every member's.** `BIL-R10` makes the account optional and `BIL-R36`
  scopes a bill *whose account is `PRIVATE`*: a bill that sits in no account sits in no private one
  to be kept from anybody.
- **`BIL-R36`'s "every bill list, count and total" has no count or total to scope yet.** This area
  serves one list (`ReadBills`), the upcoming list, the one-bill reads and the price history, and
  every one of them — and every act on a bill or on one of its dates — is scoped; the counts and
  totals of committed money are the forecast's (`FCT-R08`, phase 6), and `ReadBills`' own docstring
  records that a count this area grows later is scoped by the same ids.
- **A candidate read is still 5.7's.** `BIL-R36` names bills, and this area serves no read of a
  candidate to a member yet; `CandidateNotFound`'s docstring names the scope such a read will apply
  when the screens bring it. Nothing in this slice invents it.

**Next:** slice 5.7 — the routes and the screens, over the acts of 5.2 to 5.6, with the phase's
mocks approved first (section 7) and the full gate, a handoff and a stop at the end.
**A commit waits for the user's word** (section 12).


### Phase 5, slice 5.7 — the routes, which the screens will reach

**What was built, and what is still to come.** This slice is one UI phase in two halves, and the
first is done: **every act and read of slices 5.2 to 5.6 now has a route**, with the three reads the
approved pages needed that the acts did not have. What is *not* done is the screens themselves —
`frontend/` is untouched by this slice so far, and it is the next piece of work, with the mock folder
already approved.

**Twenty routes over the real acts, and new code only where a screen needed something.** Five routers
in `backend/src/spendle/bills/api/`: `bills` (`GET/POST /api/bills`, `/api/bills/upcoming`,
`/api/bills/{id}` read and changed, `/pause`, `/resume`, `/occurrences`, `/prices`), `candidates`
(the findings, the confirm and the dismiss), `dismissals` (the groups answered "no", and the
restore), `occurrences` (the rows near a date, the link, the unlink and the skip) and `prices` (the
acceptance). `api/facts.py` holds the shapes, `api/viewer.py` this area's own `RequestViewer`, and
`entrypoints/api.py` builds the area's database — its trail and four of another area's readers, each
over one transaction's connection — and all five routers.

**The three reads the pages asked for**, each named in the mock folder's README:

1. **The state of a bill's next date, for the list.** `ReadBillsWithNextDates` (`application/states.py`)
   over `the_bills_and_their_next_dates` and `the_next_date_of` (`domain/states.py`): the earliest date
   nobody has paid or skipped, which may be *behind* the day it is read on, and nothing at all for a
   bill whose every date has been answered. The list comes due soonest first with the tie-break the
   upcoming list already uses, so a screen draws an order rather than choosing one.
2. **The payments near a date that did not pay it.** `ReadLinkCandidates` (`application/matching.py`)
   over `the_rows_that_failed_to_pay` and `the_conditions_a_row_failed` (`domain/matching.py`). The
   six conditions are now read **by name**, in the order `BIL-R22` lists them, and `pays` is the
   emptiness of that answer — one implementation where there were two readings of one rule. The rows
   are the date's own window (`BIL-R18`), so what the read can say about one is the account, the
   amount, the text or the "leave out of reports" mark: **exactly the four reasons the approved
   `link.html` draws** (its own note says so), and the window and "not yet paid" are why the read
   looked there rather than reasons it reports.
3. **The findings nobody has answered.** `ReadCandidates` (new `application/candidates.py`): the
   proposals a bill has not come from yet — a confirmed finding keeps its row, and the bill names it —
   filtered by `BIL-R36`'s scope, which is the same ids a list of bills is filtered by
   (`domain/visibility.py` gains `is_candidate_readable` and `is_dismissal_readable`).

**Two more reads and one act of plumbing.** `ReadOneBill` (the bill's own screen begins with it) and
`ReadDismissals` (`BIL-R12`'s window, as `ShownDismissal` — away until when, and whether it still is)
in `application/bills.py`; and `parse_next_due_date` in `domain/bills.py`, which reads a date the way
`parse_posted_date` reads a transaction's: a date that is not one is a `code` a form branches on.

**Three decisions this half of the slice took, each reversible.**

- **The upcoming list is a static segment registered before `/{bill_id}`**, so it is never read as a
  bill's id; and it is `BIL-R33`'s list rather than a filter of the bill list, because it holds dates
  rather than bills, stops at thirty days and leaves out what a member has answered.
- **A shown date is flat, not nested.** `ShownOccurrenceFacts` is the row's own facts at one level
  with the state and its text beside them, so the list, a bill's dates and the upcoming entries all
  answer a date the same way and a client never reads `occurrence.occurrence.due_date`.
- **The amount is the one field whose name differs between the wire and the record.** A request sends
  `expected_amount` as the member typed it — parsed by `Money.parse`, as the accounts area parses its
  own — and a bill stores `expected_amount_minor`; `THE_DOMAINS_NAME_OF` in `api/bills.py` is the one
  place the name is translated, so a change that named the amount is a field the bill's rule moves. A
  refusal for an amount still names the domain's own field (`invalid_bill_amount`, field
  `expected_amount_minor`), which is the one place a screen shows a refusal as a banner rather than
  against the input it came from.

**The red before the green.** Six test files were written first and run: every one failed at
collection, `ImportError: cannot import name 'Condition' from 'spendle.bills.domain.matching'` and
`... 'BillWithItsNextDate' from 'spendle.bills.domain.states'` among them — the right reason, a name
that did not exist yet. Then the domain, the use cases, the routes and the wiring, and the slice gate:
`ruff check` clean, `ruff format --check` clean, `mypy --strict` "Success: no issues found in 404
source files", and **45 passed** for the six changed test files, with `tests/unit/bills` and
`tests/integration/bills` as a whole at **151 passed**.

**Six assertions of mine were wrong and were corrected before the green**, each said out loud here
because a test edited for the wrong reason is the one thing this file is against: the four
link-candidate reasons (I had written a row outside the date's window, which the read cannot answer at
all, because it looks only inside that window); a due date four days off read as `UPCOMING` where it
is `DUE_SOON`; a skipped date's neighbour read as a state it is not; an assertion that a second
sign-in could set the instance up again, which `IDN-R01` refuses; a nested `["occurrence"]["…"]` path
the flattened shape replaced; and an order assertion over rows sharing a day, which the sort leaves to
their ids rather than to the order they were written in. Each correction is a fact about the API's own
answer, and the requirements those tests hold are unchanged.

**And a mistake of mine in this turn, recorded because it cost real time.** A helper script I wrote to
re-wrap long docstring lines was wrong twice over: it dropped the blank line that ended a paragraph
and, where a docstring's opening and closing quotes sat on one line, it desynchronised and swallowed
the code lines after it — five files stopped parsing. It was repaired by hand; the two files whose
edits had landed mid-statement (`tests/support/bills.py`, `tests/unit/bills/test_visibility.py`) were
rebuilt from `HEAD` with the same edits re-applied as anchored replacements rather than by line
number; and `ruff format` is now the only thing that formats anything here.

**One question this half puts to the user, and it is the phase's own.** Nothing runs detection
(`BIL-R07`): `RunDetection` exists, is tested, and has no caller — no route, no worker job, no sync
hook — so in the running application a findings list would always be empty. `005` says only "when
detection runs", so the trigger is a rule this phase must decide: the daily pass of `OPS-R12`'s worker
is the natural home, and a member pressing "look for findings" is the other. The read is here either
way; what is missing is what fills it.

**Next in 5.7:** `frontend/src/lib/api/bills.ts` (one function per route above), `features/bills/` —
the list, the next thirty days, the findings, the confirm sheet, the dismissals, one bill with its
dates and price history, the link sheet, the form, the six states and a Viewer's view, as
`docs/mocks/phase-05-bills/` draws them — the route table wired into `app/routes.tsx`, the vitest
files, and then `scripts/check.sh` with zero failures, a handoff and a stop.
**A commit waits for the user's word** (section 12).


### Phase 5, the mocks — approved on 2026-12-02

*(The prerequisite of the note above, written first and kept in the order it happened: the folder was
approved, and slice 5.7's routes were built after it.)*

**Eleven pages, thirty-three images, and the build has not started.** `docs/mocks/phase-05-bills/`
holds `bills.html` (the list), `upcoming.html` (the next thirty days), `candidates.html` (the
findings), `confirm.html` (the sheet a finding is confirmed in), `dismissed.html` (the groups answered
with "no"), `bill.html` (one bill and its twelve dates), `prices.html` (the price history and the
acceptance), `link.html` (a payment tied to a date by hand), `bill-form.html` (adding and changing),
`states.html` (the six states together, and a paused bill) and `viewer.html` (a Viewer's view, two
members' scopes, and the three states a read can be in), with `bills.css` and a `README.md` that lists
each page against the requirements and scenarios it answers to and the fifteen decisions to approve.
`scripts/render-mocks.sh docs/mocks/phase-05-bills` was run three times, each through the watcher with
`exit=0` — the second and third after a layout fault and a wording fault the render itself showed.

**The capture is 1440x900, and that is why there are eleven pages.** A panel below the fold is simply
not in the PNG, so each screen gets a page of its own and each is drawn to be read whole in one
capture. That is also what found the one real fault: the twelve dates of `bill.html` had been drawn in
the two-thirds column of a split layout, where `Link a payment` and `Skip` together were wider than
their cell, so every row wrapped onto two lines and half the schedule fell below the capture. The
table is now the page's full width with the bill's own facts below it, and all twelve rows read at
once. Nothing about the fault is visible in the HTML, which is the whole reason the folder is rendered
before it is approved.

**Three reads the pages need and the API does not answer yet**, named in the README so 5.7 writes
them deliberately: the state of a bill's next date, for the list (`ReadBills` answers bills and
`ReadOccurrenceStates` answers one bill's dates); the transactions near a date that did not pay it
with the condition of `BIL-R22` each failed, which is `BIL-R34`'s "suggested match" drawn rather than
described; and the findings nobody has answered, since a confirmed finding keeps its row and the bill
names it, so "To confirm" must exclude the ones a bill came from.

**Four questions are put to the user with the folder**, all of them the mocks making an existing
silence visible: whether a skipped date can be taken back at all (`BIL-R30` names no un-skip, and a
link to a skipped date is refused); whether `BIL-R34`'s "accept a suggested match" is the hand link or
an act of its own needing its own requirement; whether a closed-and-unpaid date keeps the bill's own
"next due date" behind it, which the list now shows as PHONE with 22 November where its schedule
already holds 22 December (slice 5.3's question, visible for the first time); and the two amendment
proposals still open from slices 5.2 and 5.4.

**The user approved the whole folder on 2026-12-02**, and nothing in `frontend/` was written before
that: approval of the pages is the gate for both the screens and their tests (`.clinerules` section
7). The four questions above were put with the folder and are answered in section 6's manner as they
are settled — the build does not need them settled to start, because each of them is a question about
a *rule* and every page that raises one draws the reading the code already takes.

**Next in 5.7:** the three reads the pages need, then the routes over the acts of 5.2 to 5.6, then the
screens the approved pages describe, then the full battery, a handoff and a stop.
**A commit waits for the user's word** (section 12).


### Phase 5, slice 5.7 — the eight Bills screens, and the phase's gate

**What was built.** The second half of 5.7, over the routes the note above records:
`frontend/src/lib/api/bills.ts` (one function per route, the shapes named once) and
`frontend/src/features/bills/` — `wording.ts` (a cadence, a kind, a bill's own state, the four reasons
a row failed a date, the tolerance drawn as its two amounts), `names.ts` (the account and category a
bill draws), `cadences.ts`, `StatePill.tsx`, `BillsLayout.tsx` (the destination's own sub-navigation,
decision 1) and `routes.tsx` (the list, the findings and their answers, the dismissals, the next thirty
days, one bill, its price history and the form). Eight screens, each with a vitest file: `BillsScreen`
(`/bills`), `UpcomingScreen` (`/bills/upcoming`), `CandidatesScreen` (`/bills/candidates`),
`ConfirmScreen` (`/bills/candidates/:candidateId`), `DismissedScreen` (`/bills/dismissed`), `BillScreen`
(`/bills/:billId`, its dates and the link sheet within it), `PricesScreen` (`/bills/:billId/prices`) and
`BillFormScreen` (`/bills/new`, `/bills/:billId/edit`). `frontend/src/app/routes.tsx` now mounts
`billsRoutes` where the phase 0 placeholder stood.

**The failing runs, and one existing test corrected.** The first slice-gate run (`p5-5.7-slice`, exit=1)
failed five assertions of my own tests, every one a query that matched more than one node or a lookup
blind to the HTTP method — not one a fault in the code: a list draws the same account under two bills,
"Add a bill by hand" is both the header control and the empty state's way in, and "Subscription",
"5 Dec 2026" and "Paused" each appear twice; and `callsTo(api.calls, path)` returned the `GET` where the
assertion meant the `PATCH`. Each was corrected to name the node it meant; the second run
(`p5-5.7-slice2`) found two more of the same, and the third (`p5-5.7-slice3`) reported **8 files, 22
tests, all passing**. **One existing test was corrected because the behaviour genuinely changed:**
`frontend/src/app/AppShell.test.tsx` pointed at `/bills` and asserted "This screen is not built yet" — a
phase 0 fact this slice makes false — so it now points at `/forecast`, still unbuilt. The correction is
the spec's and the phase plan's, not a green run's, and it is said out loud here.

**The gate, run and passed.** `scripts/check.sh --only BIL` (`p5-5.7-gate`, exit=0):

```
p5-5.7-gate:  exit=0  ruff All checks passed!; format 419 files already formatted;
                      mypy --strict Success: no issues found in 419 source files;
                      pytest -n auto -q 1148 passed in 54.04s; the operations tests, tsc --noEmit
                      and vitest 217 passed (35 files) all green; docker compose config clean;
                      scenario coverage 214 scenario tests, every spec covered; GATE PASSED
```


**Where a screen had to differ from the approved mock, and why — said out loud, not hidden.**

- **The confirm sheet sends exactly the four prefills `BIL-R14` names.** The confirm route refuses any
  other field (`spendle.bills.api.candidates.CandidateConfirmation`), so kind, category, match text and
  tolerance are changed afterwards on the bill's own form (`BIL-R19`) rather than drawn as inputs that
  would go nowhere. The first due date is worked out by the server from the finding's last payment
  (`BIL-R16`) and is not a request field, so the mock's editable date is drawn as a derived, read-only
  line. Both are the mock meeting the API, and the spec wins (`.clinerules` section 7).
- **A paid date names the transaction the occurrence holds.** `BIL-R16`'s occurrence carries the
  transaction's id and nothing else, so `PaidCell` reads `GET /api/transactions/{id}` — the accounts
  area's own read — for the description, the amount and the date, rather than the mock's fuller line.
- **The reasons a row did not pay a date are the condition names the read sends**, written once each in
  `wording.ts`. The mock's "12.6 per cent outside the tolerance" would need arithmetic the read does not
  send, so the sentence is "outside the amount's tolerance".

**The decisions this half takes are the mocks' own**, approved on 2026-12-02: the sub-navigation
(decision 1), the next-date cell carrying the state in words (decision 4), the account and category under
the name (5), a paused bill kept in the list (6), the six states by word and shape (7), a price drawn as
recorded (8), a finding drawn as its evidence (9), linking as suggestions with reasons (10), the tolerance
as its two amounts (11), the empty state's two ways in (12), a Viewer offered no control at all (13), and
scope drawn as nothing rather than as an explanation (14). Nothing here invents a figure: no count or money
total of committed bills is drawn, because `FCT-R08` is phase 6's.

**The one question the routes' note left open stands.** `RunDetection` (`BIL-R07`) still has no caller in
the running application, so a findings list is filled only by whatever runs it — the daily pass of
`OPS-R12`'s worker, or a member pressing "look for findings". `005` says only "when detection runs", so
the trigger is a rule this phase must decide, and it is put to the user with this handoff.

**Next:** Phase 6 — Forecast — which begins with its mocks and a stop for approval (`.clinerules`
section 7). **A commit waits for the user's word** (section 12).


### Phase 6, the mocks — drawn, rendered and approved

**Nine pages and twenty-seven images, and the phase's build has not started.**
`docs/mocks/phase-06-forecast/` holds `forecast.html` (the Spends & Forecast chart), `periods.html`
(the four periods and every figure), `committed.html` (November's committed figure taken apart),
`excluded.html` (the four ways an occurrence is not counted), `projected.html` (December's projected
spending, category by category), `income.html` (income projected the same way), `basis.html` (the
basis statement and what the forecast says about itself), `states.html` (loading, no history, a stale
sync) and `viewer.html` (two members' scopes and the guarantees), with `forecast.css` and a
`README.md` that lists each page against the requirements and scenarios it answers to and the
thirteen decisions to approve. The folder was built with the spec-driven-dev skill, from `006` and
`PLAN.md` alone.

**The render ran twice, both through the watcher with `exit=0`** (`p6-mocks` at
`10:00:10`, `p6-mocks2` at `10:02:31`). The first run showed four faults that only the PNG
could show: `committed.html` and `projected.html` each had a second panel below the fold, so "the
four ways an occurrence is not counted" and "income, projected the same way" moved to pages of their
own (`excluded.html`, `income.html`); and `states.html` and `viewer.html` overflowed by about a line,
so a skeleton is shorter and two captions were tightened. This is exactly the fault phase 4's review
found, and it is the reason this folder is rendered before it is approved.

**Every figure is internally consistent and the basis statement is generated from them**
(`FCT-R29`): a fixed clock of 15 November 2026 and zone America/New_York; four periods, November 2026
to February 2027; three complete months behind them, August to October 2026; 6 confirmed bills and one
paused; 11 categories with variable spending; committed &minus;$1,968.49 in November, projected
&minus;$2,160.00 for a whole month and &minus;$1,152.00 (16 days of 30) for the month still running;
and 3,932.96 / 4,090.49 / 4,224.49 / 4,150.49 as the four bar totals.

**Three open questions are put with the folder**: whether the Forecast page should draw past months
as the supplied mock's chart does (`FCT-R05` says no, and the dashboard owns history); whether the
running month's projected income is meant to be scaled the way `FCT-R16` and `R19` describe, which
makes it read oddly beside a whole month's actual income; and whether the basis statement belongs on
every screen or only its own. **The four questions still open from phase 5** are repeated with them.

**The user approved the whole folder on 2026-12-03**, the date this note carries, and no UI test
names a screen before it: approval of the pages is the gate for both the screens and their tests
(`.clinerules` section 7). The three questions above were put with the folder and are answered in
section 6's manner as they are settled; the build does not need them settled to start.
**A commit waits for the user's word** (section 12).

**Next in phase 6:** the horizon and the clock (`FCT-S01` to `S04`), then actual, committed and
projected with the guarantees, then the Forecast UI over the approved pages, then the full battery, a
handoff and a stop.

### Phase 6, slice 6.1 — the horizon and the clock

**What was built.** A new bounded context, `spendle.forecast`, with its domain layer only so far.
`backend/src/spendle/forecast/domain/horizon.py` holds `MONTHS_A_FORECAST_COVERS` (`FCT-R01`'s
three), `Period` — one month with its place in the household's calendar, its `is_in_progress` flag
and its days elapsed and remaining (`FCT-R02`) — `Horizon` (`FCT-R01`), which carries the four periods
in order, the reference month and `covers` (`FCT-R05`), and the two functions that build them,
`the_horizon_for` and `the_period_for`. Its tests are
`backend/tests/unit/forecast/test_horizon.py`: four named after `FCT-S01` to `S04` and eight
requirement-named for the facts those scenarios lean on. The month in progress and its days are read
through the phase 0 helpers (`current_year_month`, `days_elapsed`, `days_remaining`), which slice 0.3
had already written against `FCT-R02`.

**The failing run, and the exit that proves the reason.**

```
slice-6-1-red:   finished name=slice-6-1-red exit=1 seconds=10
                 ruff check ... Found 5 errors, every one E501 Line too long (101 to 102 > 100)
slice-6-1-red2:  finished name=slice-6-1-red2 exit=1 seconds=10
                 tests/unit/forecast/test_horizon.py:20: error: Skipping analyzing
                 "spendle.forecast.domain.horizon": module is installed, but missing library stubs or
                 py.typed marker  [import-untyped]
```

The first run is kept because it is the honest one: five lines of prose ran one or two characters past
the hundred-column limit. After they were rewrapped the run failed for the right reason — the area did
not exist (`ls backend/src/spendle` shows no `forecast/`, and the module the test imports is missing).
The gate stops at mypy, as it did in slice 1.1, so the pytest half of the RED is not reached; that is
said here rather than papered over.

**The gate, run and passed.**

```
slice-6-1-green2:  finished name=slice-6-1-green2 exit=0 seconds=10
                   ruff check (src tests) ... All checks passed!
                   ruff format --check (src tests) ... 409 files already formatted
                   mypy --strict (src and tests) ... Success: no issues found in 409 source files
                   pytest (named backend tests) ... 12 passed in 0.03s
slice-6-1-layers:  finished name=slice-6-1-layers exit=0 seconds=10 ... 22 passed in 0.31s
slice-6-1-cover:   finished name=slice-6-1-cover exit=1 seconds=10
                   scenario coverage: 006-forecast.md: FCT-S05 has no test named after it
                   ... FCT-S28 has no test named after it
```

The coverage run is expected to fail and is quoted for what it proves: the 24 unnamed scenarios are
exactly slices 6.2 to 6.6's, `FCT-S01` to `S04` are all named, no test names a scenario that no spec
defines, and the spec parses with no gap in its numbering. The layering run is the proof that the new
package points its arrows the right way, `domain` importing the standard library and `shared/domain`
and nothing else.

**The one thing that had to be settled, and how.** `FCT-S02` reads a forecast at the clock of
`FCT-S01` in `America/New_York` and expects **14** days elapsed and 16 remaining, and November has 30
days — so the household's own date is the 14th rather than the 15th. The shared helper answers with the
day of the month, so the phase's fixed clock is the instant that makes both true: **midnight UTC on 15
November 2026**, which is 19:00 on the 14th in New York (EST, UTC-5, the clocks having gone back on the
1st). No spec and no test was altered for this; it is the choice of reference instant, and it is
exactly the case `FCT-R02` and `SPD-R06` exist for. The approved mocks already draw 14 and 16, so the
pages, the spec and the code now agree.

**Decided here, and why.**
- **A future month carries zero elapsed days and all of its remaining ones.** `FCT-R16` scales the
  month in progress by the share of its days left and leaves a future month whole, so a period has to
  be able to say that none of it has gone. Slice 0.3's clamp already gave this, and a test holds it.
- **The periods are a tuple rather than a list.** Ordering is part of what `FCT-S04` asserts, and a
  frozen record holding a tuple can be compared and hashed — which is what "identical in every part"
  comes to.
- **`the_horizon_for` takes a clock and a zone and nothing else.** `FCT-R04` is about there being no
  stored forecast point, and the honest way to hold that is a test that reads the function's own
  signature: there is no repository argument for a stale row to arrive through.
- **`the_period_for` is public and takes the reference month.** `FCT-S02` reads "the current period",
  and a period read on its own has to answer exactly as it does inside a horizon; a test asserts the
  two are equal.
- **No `errors.py` yet.** Nothing in `FCT-R01` to `R05` refuses anything, so there is no refusal to
  define; the first one arrives with the slice that has one.

**Not done yet, and expected.** Only the horizon exists, so `check-scenarios.sh FCT` is red on the
other 24 scenarios by design. Nothing is in `application/`, `adapters/` or `api/` yet, and no route
serves a forecast.

**Next in phase 6:** slice 6.2, the actual figures of a month (`FCT-S05`, `S06`).

### Phase 6, slice 6.2 — the actual figures, which the forecast reads rather than computes

**What was built.** The forecast's first read, and the boundary it crosses. `FCT-R06` makes a
forecast's actual spending and income *the category totals* of `CAT-R29` and `CAT-R31` for the month,
and `CAT-R34` and `SPD-R36` make those the same figures the categories endpoint and the dashboard's
panel return — so **this slice writes no arithmetic**, and that is the interesting thing about it. It
joins one area's answer to the other's question:

- `backend/src/spendle/shared/domain/totals.py` is `MonthTotals`, the record that crosses: a month,
  its spending and its income, in minor units. It is a shared record for the reason
  `spendle.shared.domain.recurrence` and `spendle.shared.domain.categorisation` are — no area may
  reach into another's layers, so a record two areas both speak lives where both can name it.
- `backend/src/spendle/categories/domain/totals.py` gains `MonthlyTotals.as_month_totals()`, the one
  place that record is built, read off the one answer a month's screen is drawn from (`CAT-R34`).
- `backend/src/spendle/categories/adapters/forecast.py` is `MonthTotalsForTheForecast`, the port's
  implementation: this area owns the arithmetic, so this area hands it over, exactly as
  `spendle.accounts.adapters.totals` hands the accounts area's rows over for the categories area's own
  port.
- `backend/src/spendle/forecast/application/` is new: `ports.py` declares `MonthTotalsReader`, and
  `actual.py` is `ReadActualFigures`, which decides the one thing left over — *which month an actual is
  about*. It is the horizon's current period from slice 6.1 (`the_horizon_for(clock, viewer.time_zone)
  .reference_month`), not a month of its own, so the month a forecast calls current and the month its
  period table marks in progress agree by construction.

Its tests are `backend/tests/integration/forecast/test_actual.py` — `FCT-S05`, `FCT-S06` and
`FCT-R06`'s own month rule over the real schema, the real set and the real scope — and
`backend/tests/support/forecast.py`, the acts harness, which assembles the forecast's read the way the
composition root will (`PLAN.md` section 4: the real database, nothing of ours doubled).

**The failing runs, and the exit that proves the reason.** Four, and the first three are mine.

```
slice-6-2-red:   finished name=slice-6-2-red exit=1 seconds=10
                 ruff check ... Found 6 errors, every one E501 Line too long (101 to 102 > 100)
slice-6-2-red2:  finished name=slice-6-2-red2 exit=1 seconds=10
                 ruff check ... Found 1 error, E501 Line too long (102 > 100)
slice-6-2-red3:  finished name=slice-6-2-red3 exit=1 seconds=10
                 All checks passed! / 412 files already formatted
                 mypy --strict ... tests/support/forecast.py:18: error: Skipping analyzing
                 "spendle.categories.adapters.forecast": module is installed, but missing library
                 stubs or py.typed marker  [import-untyped]
                 tests/support/forecast.py:19: error: Skipping analyzing
                 "spendle.forecast.application.actual": module is installed, but missing library
                 stubs or py.typed marker  [import-untyped]
                 Found 2 errors in 1 file (checked 412 source files)
```

`red3` is the RED, and it fails for exactly the right reason: the two modules the test imports did not
exist. The two before it were my own prose running one character past the hundred-column limit, which
is the same class of fault slices 5.1 and 5.2 spent three runs on. As in slice 6.1 the gate stops at
mypy, so the pytest half of the RED is not reached — said here rather than papered over. The green run
took two attempts for the same reason: `green` found 7 more E501s of mine (all at 101 characters,
which is what writing prose to the limit produces), and `green2` is the one that counts.

**The gate, run and passed.**

```
slice-6-2-green2: finished name=slice-6-2-green2 exit=0 seconds=10
                  ruff check (src tests) ... All checks passed!
                  ruff format --check (src tests) ... 417 files already formatted
                  mypy --strict (src and tests) ... Success: no issues found in 417 source files
                  pytest (named backend tests) ... 3 passed in 1.13s
slice-6-2-areas:  finished name=slice-6-2-areas exit=0 seconds=10 ... 34 passed in 2.67s
slice-6-2-cover:  finished name=slice-6-2-cover exit=1 seconds=10
                  scenario coverage: 006-forecast.md: FCT-S07 has no test named after it
                  ... through FCT-S28, 22 in all
```

The collateral run is the layering walk, the clock test and both categories totals files, because this
slice is the first to add an import that crosses an area boundary: `categories/adapters/forecast.py`
imports `categories/application/totals` (its own area's application layer, which the rule allows) and
nothing of the forecast's, and the forecast imports `shared/domain` and its own package and nothing of
the categories'. `test_layering.py` passes unchanged. The coverage run is expected to fail and is
quoted for what it proves: the 22 unnamed scenarios are exactly slices 6.3 to 6.6's, `FCT-S01` to
`S06` are all named, no test names a scenario that does not exist, and the spec parses with no gap.

**Decided here, and why.**
- **The port is a Protocol and the record is a shared dataclass — two things, for two reasons.** The
  Protocol is how this area asks for a month's figures without naming the categories area's types
  (`PLAN.md` section 3), as every area here does. The dataclass is what actually crosses, and it is
  shared because a record two areas both speak cannot live in either's layers. The alternative —
  declaring the record as a `Protocol` too, so that the categories area's own `MonthlyTotals` satisfied
  it structurally and no adapter were needed — was rejected: this codebase's crossing records are plain
  frozen dataclasses with the reason written beside them (`recurrence.py`, `matching.py`,
  `categorisation.py`), and a structural record would make "these are the same figures" an accident of
  attribute names rather than a thing built in one place.
- **`MonthTotals` is narrow on purpose, and the narrowness is said where it is made.** It carries the
  three facts `FCT-R06` names — the month, its spending, its income — and not the per-category figures,
  the uncategorized money (`CAT-R33`) or the accounts a figure could not be made of (`CAT-R32`), which
  the categories area's own `MonthlyTotals` holds for the screen that needs them. A record carrying
  everything would be a second copy of one answer; this is a view of it, and `as_month_totals` is the
  only place the view is taken.
- **The port's implementation is the categories area's, not the forecast's.** The area that owns the
  arithmetic is where the two are joined — the same arrangement as `accounts/adapters/totals.py`, the
  accounts area's file serving the *categories* area's port. The forecast cannot reach the categories
  area's use case and the categories area cannot name this area's port, so the join has to sit in one of
  the two, and the data owner is the right one. It is built once, around a database, rather than handed
  in per connection: there is no statement inside it to run.
- **The month is not an argument of the read.** `FCT-R06` is about *the current month's* figures and
  `FCT-R02` is what says which month that is, so `ReadActualFigures` reads the clock and takes the
  horizon's current period rather than accepting a month — which makes `FCT-R05`'s rule (a forecast is
  about now and the three months after it) true by construction rather than by a caller's restraint. One
  test moves the clock to hold it, the instant that is 30 November in New York and 1 December in UTC
  included (`SPD-R06`).
- **`FCT-R06`'s "the same figures" is asserted as an identity, not as an equality that happens to
  hold.** `FCT-S05` reads the forecast and then reads the categories endpoint and compares the two
  figures, so a later slice that quietly gave the forecast an arithmetic of its own would fail that test
  rather than agree with it by luck.
- **No `forecast/domain/actual.py`, and the two docstrings that promised one are corrected.** Slice 6.1's
  `forecast/__init__.py` and `forecast/domain/__init__.py` both said 6.2 would add `actual.py` to the
  domain layer. It does not, and it should not: `FCT-R06` and `FCT-R07` hold no arithmetic — they say
  whose arithmetic the figures are — so a domain module would hold either nothing or a second sum. Both
  docstrings say so now, in the place a reader meets the question.
- **Nothing is wired into `entrypoints/api.py` yet.** No forecast route exists until slice 6.6, so the
  composition root has nothing to build; the arrangement is written once, in
  `tests/support/forecast.py`, and 6.6 adds the production wiring of the same shape rather than
  inventing a second one.

**One thing in the checklist is wrong, and it is noted rather than acted on.** Phase 6's slice list
gives 6.3 the range `FCT-S07` to `S15` — but `FCT-S15` is `FCT-R15`'s, the first *projected* scenario —
and 6.5's range ends at `FCT-S29`, a scenario `006` does not have: the spec's last is `FCT-S28`. The
spec is not touched for it, because `006` is the authority and its numbering is sound; the ranges in the
checklist are off by a scenario at the seams. Slice 6.4 takes `S15`, and the coverage run will show it
plainly when 6.3 is written. Nothing here is blocked by it.

**Not done yet, and expected.** Only the actual figures are read: nothing adds a committed or a
projected one yet, no record holds the three kinds side by side for a period, and no route serves a
forecast. The 22 scenarios of slices 6.3 to 6.6 are unnamed by design, and `check-scenarios.sh FCT` is
red on them alone.

**Next in phase 6:** slice 6.3, the committed part — the bills falling due in a period, with the
overdue rule of `FCT-R11` and the paused rule of `FCT-R09` among them (`FCT-S07` to `S14`).

### Phase 6, slice 6.3 — the committed part, and the two halves of one rule

**What was built.** `FCT-R08` to `FCT-R14`. The committed part of a period is the money the household
already owes in it, and this slice is the boundary between the two rulebooks that make it: *which
dates count* is the bills area's (`BIL-R20`, `BIL-R21`, `BIL-R30`), and *which period each date falls
in* — the overdue rule of `FCT-R11` among them — is the forecast's.

- `backend/src/spendle/shared/domain/commitments.py` is `CommittedOccurrence`, the record that
  crosses: the bill, the date, and the amount the date expects. Shared for the reason
  `spendle.shared.domain.totals` is — no area reaches into another's layers for a record both name.
- `backend/src/spendle/bills/application/forecast.py` is `ReadCommittedOccurrences`, the bills area's
  own read: the household's bills, filtered to the ones the viewer may read (`BIL-R36`) and to the
  dates nobody has settled, mapped to the record that crosses. The predicate is
  `spendle.bills.domain.states.counted_as_committed`, whose docstring has named `FCT-R08` since slice
  5.5 wrote it — it was written for this slice a phase early, and is read rather than written again.
- `backend/src/spendle/bills/adapters/forecast.py` is `CommittedOccurrencesForTheForecast`, the
  adapter that joins that read to this area's port: the same arrangement as
  `spendle.categories.adapters.forecast`, in the area that owns the rows.
- `backend/src/spendle/forecast/domain/committed.py` is the arithmetic: which period a date counts in
  (`FCT-R08`, `FCT-R11`), one record per period of the horizon carrying the figure and the dates
  behind it (`FCT-R13`), and the order those dates are read in (`FCT-R22`).
- `backend/src/spendle/forecast/domain/figures.py` is `Kind` — actual, committed and projected — the
  three the spec's section 2 names and `FCT-R13` and `R20` label (`SPD-R22`).
- `backend/src/spendle/forecast/application/committed.py` is `ReadCommittedAmounts`: the horizon and
  the day, both from the clock in the household's zone (`FCT-R02`, `FCT-R03`, `SPD-R06`), and the
  call to the bills area.
- `backend/src/spendle/forecast/application/ports.py` gains `CommittedOccurrencesReader`.

Its tests are `backend/tests/integration/forecast/test_committed.py`, one test per scenario and each
one named after it: `FCT-S07` to `FCT-S14`. They are driven over a real database with the *bills*
area's own acts (`tests/support/bills`) arranging the state — a bill a member adds by hand, a date
they skip, a payment they tie to a date, a price they accept — and `tests/support/forecast.py` now
wires both of this area's ports the way the composition root will.

**The failing runs, and the exit that proves the reason.** Seven, and six of them are mine.

```
slice-6-3-red:    finished name=slice-6-3-red exit=1 seconds=10
                  ruff check ... I001 un-sorted imports, E501 (101 > 100), RUF015 single-element slice
slice-6-3-red2:   finished name=slice-6-3-red2 exit=1 seconds=10
                  ruff format --check ... 1 file would be reformatted (two blocks I had wrapped
                  where ruff would not)
slice-6-3-red3:   finished name=slice-6-3-red3 exit=1 seconds=10
                  All checks passed! / 418 files already formatted
                  mypy --strict ... tests/integration/forecast/test_committed.py:39: error: Skipping
                  analyzing "spendle.forecast.domain.committed": module is installed, but missing
                  library stubs or py.typed marker  [import-untyped]
                  ... the same for "spendle.forecast.domain.figures"
                  tests/integration/forecast/test_committed.py:211: error: "Acts" has no attribute
                  "read_committed"  [attr-defined]
                  Found 4 errors in 1 file (checked 418 source files)
```

`red3` is the RED and it fails for exactly the right reason: the two domain modules the test imports
did not exist and the act it drives had not been written. The two runs before it were my own lint and
formatting faults — the same class of fault slices 5.1, 5.2, 6.1 and 6.2 each spent runs on. As in
6.1 and 6.2 the gate stops at mypy, so the pytest half of the RED is not reached — said here rather
than papered over. The green run then took four attempts for the same reason: `green` found **twelve**
`E501`s of mine, all at 101 characters; `green2` found the twelfth again after I had rewrapped the
other eleven; `green3` found one trailing blank line in `tests/support/forecast.py`; and `green4` is
the one that counts.

**The gate, run and passed.**

```
slice-6-3-green4: finished name=slice-6-3-green4 exit=0 seconds=10
                  ruff check (src tests) ... All checks passed!
                  ruff format --check (src tests) ... 424 files already formatted
                  mypy --strict (src and tests) ... Success: no issues found in 424 source files
                  pytest (named backend tests) ... 8 passed in 2.27s
slice-6-3-areas:  finished name=slice-6-3-areas exit=0 seconds=10 ... 132 passed in 3.52s
slice-6-3-cover:  finished name=slice-6-3-cover exit=1 seconds=10
                  scenario coverage: 006-forecast.md: FCT-S15 has no test named after it
                  ... through FCT-S28, 14 in all
```

The collateral run is the layering walk, the shared and time tests, and the whole of the bills area's
unit tests beside both forecast files, because this slice is the phase's first to cross an area
boundary *in both directions*: the bills area's application imports its own domain and its own
adapters only, the forecast's imports `shared/domain` and its own package only, and the two are
joined in the bills area's adapters, which is where `PLAN.md` section 3 puts a crossing.
`test_layering.py` passes unchanged. The coverage run is expected to fail and is quoted for what it
proves: the 14 unnamed scenarios are exactly slices 6.4 to 6.6's, `FCT-S01` to `S14` are all named,
no test names a scenario that does not exist, and the spec parses with no gap.

**Decided here, and why.**
- **The predicate the forecast needs already existed, and it is read rather than re-derived.**
  `spendle.bills.domain.states.counted_as_committed` was written in slice 5.5 with `FCT-R08` in its
  own docstring — "whether the forecast counts this date's amount as committed money" — so this slice
  asks the bills area for the dates rather than handing over bills and occurrences and re-deciding
  which of them count. The alternative was a port returning rows with a forecast applying "confirmed,
  and nobody has settled it" itself, which would be a third copy of a rule `BIL-R20`, `BIL-R21` and
  `BIL-R30` already state and `the_upcoming_list` already reads.
- **The port is answered with dates, not with a total.** A port that answered "committed money for a
  month" would have to be asked month by month, and the overdue rule would then have to be decided in
  the bills area — where `FCT-R11` does not belong. Answering with the dates leaves one decision on
  each side of the boundary, and it makes `FCT-R13`'s "the answer SHALL carry the bills and
  occurrences that produced it" free: the evidence is the input.
- **The crossing record is narrow, and grows by one field in 6.4.** `CommittedOccurrence` carries the
  bill, its description, the date and the amount, and no category — no rule of 6.3 reads one, while
  `FCT-R15`'s subtraction is per category, so slice 6.4 adds `category_id` with the rule that needs
  it rather than carrying a fact nothing looks at (`PLAN.md` section 2).
- **`FCT-R12` needs no code at all, and that is what the test holds.** The amount a date counts at is
  the date's own (`Occurrence.expected_amount_minor`), not a fresh reading of the bill: `BIL-R35`
  writes the amount an accepted price moves onto the open rows and leaves the settled ones as they
  were. So an unaccepted change moves nothing and an accepted one moves it, because the write is the
  bills area's — and `FCT-S12` holds the whole of it end to end, through the real link and the real
  acceptance, including that the tied date is paid and so is counted in neither read.
- **The overdue rule is stated where it can be read as what it is.** `FCT-R11` is one comparison — a
  date before the household's today counts in the current month — and that month is the horizon's
  reference month rather than a month worked out again, so a forecast cannot disagree with itself
  about which month is in progress (`FCT-R02`). It is also the only way a date *before* the horizon
  can appear in one at all, which `FCT-S11` asserts with a one-off dated a month earlier than the
  clock.
- **A date after the horizon is counted in no period.** `FCT-R01` covers four months and says no
  more, so `the_committed_amounts` keeps one record per period and leaves out what falls outside
  them, rather than quietly extending the horizon for it. The line is written in that function's
  docstring, because it is a decision rather than an accident of a loop.
- **`Kind` is an enum of three because the spec's list is three.** `FCT-R13` and `FCT-R20` label a
  committed and a projected part, `FCT-R26` returns all five figures per period, and section 2 names
  the three kinds — so the enum is the spec's whole set, the way `Role`'s three and `BillKind`'s two
  are, and 6.4 and 6.5 read the same one rather than inventing a second way to say "projected".
- **The bills database is built in the test harness exactly as the composition root will build it.**
  The forecast's read needs the bills area's own `Database`, because it carries the `ReadableAccounts`
  port, so `tests/support/forecast.py` builds it over the same five readers `tests/support/bills.py`
  hands in. That is one more database per test than 6.2 needed, and it is what makes the port's
  answer the real one rather than a double.

**One thing in the checklist was wrong, and is fixed here.** As the 6.2 note said it would be, the
seam was off: phase 6's slice list gave 6.3 the range `FCT-S07` to `S15` and 6.5 the range `FCT-S22`
to `S29`, but `FCT-S15` is `FCT-R15`'s — the first *projected* scenario — and `006` has no `FCT-S29`.
The ranges now say what the spec holds: 6.3 is `S07` to `S14`, 6.4 is `S15` to `S20`, and 6.5 is
`S21` to `S28`, which is the guarantees and the basis statement together. Three `__init__.py`
docstrings in the forecast package said 6.3 ran to `R15`; they now say `R08` to `R14`, which is what
the slice implemented.

**Not done yet, and expected.** A forecast is still not one answer: the actual figures and the
committed figures are two reads, and nothing yet returns a period's income, spending, actual,
committed and projected figures together (`FCT-R26`, slice 6.5), carries a basis statement (`FCT-R28`,
`R29`, 6.5) or reaches a route (6.6). `entrypoints/api.py` is untouched, for the reason 6.2's note
gives; `tests/support/forecast.py` is where the wiring is written once.

**Next in phase 6:** slice 6.4, the projected part — each category's last three complete months
averaged, less that category's committed amount, scaled by the days the running month has left and
never negative, with the months it used named (`FCT-R15` to `R21`, `FCT-S15` to `S20`).

### Phase 6, slice 6.4 — the projected part, and two roundings that had to be decided

**What was built.** `FCT-R15` to `FCT-R23`. A projection is the household's own history read
forward: each category's last three complete months, averaged, less what that category's bills cost
in those same months, scaled for the days the period has left and never carried across to the other
side of the month.

- `backend/src/spendle/forecast/domain/projected.py` is the arithmetic: which months a projection is
  modelled from (`FCT-R15`), a month's amount as its days with the leftover on the last (`FCT-R23`),
  the share of a month the days to come carry (`FCT-R16`), the nought a subtraction that leaves
  nothing projects (`FCT-R17`), and `the_projections`, which is every period's figure per category
  and the two sides summed from them (`FCT-R19`, `R21`).
- `backend/src/spendle/forecast/application/projected.py` is `ReadProjectedAmounts`: the horizon and
  the three months behind it from the clock in the household's zone (`FCT-R02`, `R15`), the figures
  from the categories area, and the dates from the bills area.
- `backend/src/spendle/forecast/application/ports.py` gains `CategoryMonthTotalsReader` and
  `ExpectedOccurrencesReader`, and `spendle/shared/domain/totals.py` gains `CategoryAmount` and
  `MonthCategories` — a month taken apart, with the count of the rows behind it, which is what
  `FCT-R18` reads a month of history by.
- `spendle/categories/domain/totals.py` gains `as_month_categories` — the second view of the one
  computation (`CAT-R34`) — and `spendle/categories/adapters/forecast.py` gains
  `CategoryMonthTotalsForTheForecast`.
- `spendle/shared/domain/commitments.py`'s `CommittedOccurrence` gains `category_id`, exactly as
  slice 6.3's note promised it would when a rule needed one; and `spendle/bills/domain/states.py`
  gains `expected_by_the_bill`, the second reading of one date beside `counted_as_committed`, with
  `spendle/bills/application/forecast.py` growing `ReadExpectedOccurrences` — the two readings now
  share one private read of the household's bills and dates, since they differ by one condition —
  and `spendle/bills/adapters/forecast.py` growing `ExpectedOccurrencesForTheForecast`.

Its tests are `backend/tests/unit/forecast/test_projected.py` (the arithmetic, at its edges) and
`backend/tests/integration/forecast/test_projected.py`, one test per scenario and each named after
it: `FCT-S15` to `FCT-S20`, over a real database, with the months' rows written straight to the
schema and the bills made by the bills area's own acts and matched to the payments that paid them.

**The failing runs, and the exit that proves the reason.** Five, and four of them are mine.

```
slice-6-4-red:    finished name=slice-6-4-red exit=1 seconds=10
                  ruff check ... 2 x E501 (docstring lines of mine, 101 and 102 characters) and
                  28 x RUF002 "Docstring contains ambiguous `-` (MINUS SIGN)" — every one of them a
                  real minus sign (U+2212) I had typed into prose, which no source file here holds
slice-6-4-red2:   finished name=slice-6-4-red2 exit=1 seconds=10
                  ruff check ... All checks passed!
                  ruff format --check ... 2 files would be reformatted (the spacing ruff wants in a
                  slice expression, and two files ending in blank lines of mine)
slice-6-4-red3:   finished name=slice-6-4-red3 exit=1 seconds=10
                  All checks passed! / 426 files already formatted
                  mypy --strict ... 10 errors in 3 files, each for the right reason:
                  Skipping analyzing "spendle.forecast.domain.projected": module is installed, but
                  missing library stubs or py.typed marker  [import-untyped]  (and the same for
                  "spendle.forecast.application.projected")
                  Module "spendle.shared.domain.totals" has no attribute "CategoryAmount" / "MonthCategories"
                  Unexpected keyword argument "category_id" for "CommittedOccurrence"  [call-arg]
                  Module "spendle.bills.adapters.forecast" has no attribute
                  "ExpectedOccurrencesForTheForecast"; maybe "CommittedOccurrencesForTheForecast"?
                  Module "spendle.bills.application.forecast" has no attribute "ReadExpectedOccurrences"
                  Module "spendle.categories.adapters.forecast" has no attribute
                  "CategoryMonthTotalsForTheForecast"
slice-6-4-green:  finished name=slice-6-4-green exit=1 seconds=10 ... 3 failed, 17 passed in 2.40s
```

`red3` is the RED and it fails for exactly the right reason: the two modules the tests import did not
exist, the record the tests build had no category on it, and the act they drive had not been written.
The two runs before it were my own lint and formatting faults — and two of `red`'s findings are worth
naming: I had written a real minus sign into docstring prose, which `RUF002` reads as an ambiguity.
No module under `backend/src` contains one, and none does now.

**What `green` found: one bug in the code, two mistakes in my tests.** The code bug was the divisor
of the committed side. `FCT-R15` subtracts "the average monthly committed amount of the same category
over those months", and the first implementation averaged the *dates* rather than the months: a
quarterly bill holding one date among the three months came out as a whole month's commitment
instead of a third of one, which is the very case the phrase exists to fix. It is `_the_average_over(
amounts, months=...)` now, whose docstring says the divisor is the months and never the figures. The
two test faults were mine and are said out loud here: a unit test built each month with only the
categories it named, where a real read answers every month for the household's whole set (`CAT-R29`,
`CAT-R11`), and an integration test expected fourteen expense categories where `CAT-R03`'s set holds
twelve expense and two income ones. The unit tests also read "a monthly commitment" as a single date
rather than three, which `a_monthly_bill` now makes explicit; the quarterly case keeps its single
date, and it is the test that pins the divisor.

**The gate, run and passed.**

```
slice-6-4-green2: finished name=slice-6-4-green2 exit=0 seconds=10
                  ruff check (src tests) ... All checks passed!
                  ruff format --check (src tests) ... 428 files already formatted
                  mypy --strict (src and tests) ... Success: no issues found in 428 source files
                  pytest (named backend tests) ... 20 passed in 2.28s
slice-6-4-areas:  finished name=slice-6-4-areas exit=0 seconds=60 ... 339 passed in 53.63s
slice-6-4-cover:  finished name=slice-6-4-cover exit=1 seconds=10
                  scenario coverage: 006-forecast.md: FCT-S21 has no test named after it
                  ... through FCT-S28, 8 in all
```

The collateral run is the layering walk, the shared and time tests, and every bills and categories
test beside this area's own three files, because this slice moves a record two areas share, adds a
reading to the bills area and a view to the categories area. `test_layering.py` passes unchanged. The
coverage run is expected to fail and is quoted for what it proves: the eight unnamed scenarios are
exactly slices 6.5 and 6.6's, `FCT-S15` to `S20` are all named, no test names a scenario that does
not exist, and the spec parses with no gap.

**One more fault of mine, in the tidying rather than in the slice.** Several docstring lines came out
a character or two over the hundred the linter allows, and rather than edit each by hand I wrote a
throwaway script to move each line's last word down. Run carelessly it joined a docstring's closing
quotes to the statement below it in two files — `from.""" return not self.months_used` — which is a
syntax error. `ruff check` found it before any test ran, both files were repaired by hand, and the
script is not part of the repository. It is the fault `.clinerules` section 9 warns about: small
surgical edits, not bulk rewrites of prose.

**Decided here, and why.**
- **`FCT-R15`'s committed side is what a bill cost a month, not what is owed for it.** The rule's own
  reason — "so a bill already counted as committed is never counted twice" — holds only if the
  subtraction takes out the money the bill actually cost, and a bill the household has been paying
  for is already inside that category's average. So the average is of the bill's expectations for
  those months whether or not each date was paid, which is why the bills area grew a second reading
  (`expected_by_the_bill`) one condition apart from `FCT-R08`'s. Read the other way, `FCT-R10` would
  make the subtraction a nought for every subscription a household has, and the approved
  `projected.html` draws exactly this arithmetic (a -95.99 average less a -15.99 commitment projects
  -80.00). **It is the one reading of `006` I am not certain of, and it is put to you below.**
- **The divisor is the months, not the dates.** A quarterly bill that falls due once in three months
  is a third of a month's commitment; nothing about the sum says how many dates made it, so the
  number of months is the only honest bottom of the division. This is the bug `green` found.
- **An average rounds half away from zero; the days are spread with the leftover on the last day.**
  The first is the project's own rule for an amount that must land on a whole minor unit (`SPD-R02`,
  `ACC-R42`). The second is `FCT-R23`'s own mechanism, and the only place the spec says how the
  scaling follows: November's -31000 over a 30-day month with 14 days gone is 15 days of 1033 and a
  30th of 1043, so the 16 days left carry -16538 rather than the -16533 one multiplication gives —
  and what has gone and what is to come always come to exactly the month (`FCT-S17`).
- **`FCT-R17` is about a side, not a sign.** A spending projection is never positive and an income
  one never negative, so "never negative" cannot mean "clamp at nought" — that would zero every
  spending figure in the answer. It means a difference that comes out the other way round is nought
  (`kept_on_its_own_side`), which is what the approved mock's Housing row projects.
- **A month of history is a month something was counted in.** `FCT-R18` reads it from `CAT-R29`'s own
  count rather than from a row of noughts, because averaging an empty month in drags a projection
  towards nothing. The months used are named (`FCT-R20`) and counted (`R18`); no months at all is
  `has_no_history_to_work_from`, every category carried with a nought and the words left to 6.5's
  basis statement (`R25`, `R28`) rather than invented here.
- **The figures are always added up from their parts.** A period's projected spending is the sum of
  the per-category amounts and its income the sum of the income categories' — as integers, never
  re-rounded (`FCT-R21`, `SPD-R01`) — so a total can be taken apart and put back together exactly.
- **One read, two readings, one shared private function in the bills area.** The two date readings
  differ by a single condition, so the scope, the query and the mapping are written once and the two
  predicates are named (`spendle.bills.domain.states`), which is what keeps a screen and a forecast
  from coming to two answers about one date.

**Open, and put to you rather than settled silently.** `FCT-R15`'s committed side has two readings
and the spec does not decide between them in words: what a bill *cost* those months (this slice, and
the arithmetic the approved mocks draw) or what is still *owed* for them (`FCT-R08`'s own reading,
which a paid date is not part of — `FCT-R10`). The first makes the rule's stated reason true and the
second makes `R10` true of the history as well as of the horizon. It is written up with the other
open questions in `docs/mocks/phase-06-forecast/README.md`, and if you read it the other way the
change is one predicate, one call site and one test: say the word and it is a ten-minute slice.

**Not done yet, and expected.** A forecast is still three reads rather than one answer: nothing
returns a period's income, spending, actual, committed and projected figures together (`FCT-R26`),
carries a basis statement (`R28`, `R29`), states how fresh the synced input is (`R30`) or reaches a
route (6.6). `entrypoints/api.py` is untouched, for the reason 6.2's note gives, and
`tests/support/forecast.py` is where the wiring of all four ports is written once.

**Next in phase 6:** slice 6.5, the guarantees and the basis statement — the period record carrying
all five figures (`FCT-R26`), the statement generated from the figures it describes (`R28`, `R29`),
the freshness of the synced input (`R30`), and the determinism, read-only, scope and
one-computation guarantees (`R22` to `R27`, `R31`), which is `FCT-S21` to `S28`.

### Phase 6, slice 6.5 — the guarantees and the basis statement

**What was built.** `FCT-R22` to `R31`, as four pieces and three crossings.

`spendle/forecast/domain/forecast.py` is the whole answer: `PeriodFigures`, one period with its own
part of each read — the period itself with its days (`FCT-R02`), the month's actual figures
(`FCT-R06`), what its bills commit (`FCT-R08`) and what its history projects (`FCT-R15`) — and the
five figures `FCT-R26` names read off them as labelled amounts; and `Forecast`, the four periods plus
the statement and the freshness, assembled by `the_forecast` from the records the three reads
returned.

`spendle/forecast/domain/basis.py` is `BasisStatement` and `the_basis_statement`: the counts, the two
totals and the months, generated from the two records they describe (`FCT-R28`, `R29`) and rendered by
`as_words`, with `the_months_in_words` naming a range as a member writes it.

`spendle/forecast/domain/freshness.py` is `Freshness` and `the_freshness_of`: the last successful sync
and its age (`FCT-R30`), with "nothing has ever synced" as an answer of its own (`FCT-R25`).
`spendle/forecast/application/forecast.py` is `ReadForecast`, the one act every caller is handed
(`FCT-R31`), composing the three acts beside it and the sync area's read.

`spendle/forecast/domain/figures.py` gains `LabelledAmount` beside `Kind` (`SPD-R22`), and
`spendle/forecast/application/ports.py` gains `SyncedDataReader`. `spendle/shared/domain/syncing.py`
is the freshness fact both areas name; `spendle/sync/application/forecast.py` and
`spendle/sync/adapters/forecast.py` are the read that answers it, `ReadTheLastSuccessfulSync` and
`LastSyncForTheForecast`. `tests/support/forecast.py` builds the sync area's database the way the
composition root builds it — cipher, trail and all four writers — and carries `Acts.read_forecast`.

**The failing run, and the exit that proves the reason.**

```
slice-6-5-red:    finished name=slice-6-5-red exit=1 seconds=10
                  ruff check ... All checks passed!     ruff format --check ... 432 files already
                  mypy --strict ... 11 errors in 4 files, each for the right reason:
                  Skipping analyzing "spendle.forecast.domain.basis" / ".freshness" / ".forecast" /
                  "spendle.shared.domain.syncing": module is installed, but missing library stubs or
                  py.typed marker  [import-untyped]
                  Module "spendle.forecast.domain.figures" has no attribute "LabelledAmount"
                  "Acts" has no attribute "read_forecast"
                  Module "tests.support.identity" does not explicitly export attribute "tables"
```

The two modules the tests import did not exist, the record had no labelled amount, the act was not
wired and `tests/support/forecast.py` carried no `read_forecast` — which is the RED failing for
exactly the right reason. The last line was a fault of mine: the test read `identity.tables.members`
through a re-export mypy's `--strict` will not follow, so it imports
`spendle.identity.adapters.tables` directly now.

**The gate, run and passed.**

```
slice-6-5-green:  finished name=slice-6-5-green exit=1 seconds=10
                  mypy ... 1 error: Item "None" of "LabelledAmount | None" has no attribute "amount"
                  (my test's, and it was right — see below)
slice-6-5-green2: finished name=slice-6-5-green2 exit=1 seconds=20 ... 6 failed, 11 passed in 5.19s
slice-6-5-green3: finished name=slice-6-5-green3 exit=0 seconds=20
                  ruff check ... All checks passed!     ruff format --check ... 439 files formatted
                  mypy --strict ... Success: no issues found in 439 source files
                  pytest ... 17 passed in 5.18s
slice-6-5-areas:  finished name=slice-6-5-areas exit=0 seconds=90 ... 271 passed in 77.05s
slice-6-5-cover:  finished name=slice-6-5-cover exit=0 seconds=10
                  scenario coverage: 242 scenario tests, every spec covered
```

The collateral run is the layering walk, every test of this area, every test of the sync area — whose
`application/` and `adapters/` gained a module each, and whose rows the new port reads — and the
shared ones. `test_layering.py` passes unchanged. The coverage run is the whole of `FCT` for the first
time: all 28 scenarios are named by a test, none names a scenario that does not exist, and the spec
parses with no gap.

**What the runs found: one bug in the code and three mistakes of mine.**

1. **The plural (code, fixed).** `_a_count` appended an `s` to whatever noun it was given, so the
   statement read "across 11 categorys" — and `FCT-R28` asks for a sentence a member reads. It now
   takes the plural where it is not the singular plus an `s`, and says "no bills" rather than
   "0 bills" for a count of nought.
2. **A unit test built figures a projection cannot produce (fixed).** The no-history test passed
   `months_used=()` *and* eleven categories with non-zero averages, and the statement — rightly —
   summed the figures it was given. A household with no history has nought averages, not absent
   categories (`FCT-R18`, `CAT-R29`), so the test builds those, and asserts the statement counts no
   category and totals nought.
3. **`test_FCT_S28` set the instance up twice (fixed).** The file's autouse fixture already makes the
   household, so calling `api.signed_in` inside the test met a `GET /api/setup` that answers no token
   for an instance already set up. It signs in with `api.joined` instead, which is what a later
   browser does.
4. **A `None` dereference in `test_FCT_S21` (fixed).** mypy caught `spending_actual.amount`: a period
   that has not begun has no actual at all, and reading `.amount` through the optional was my test
   being sloppier than the answer. It compares the whole labelled amount now, which is a stronger
   claim than the one it made before.

None of the four was a test made to pass: three were wrong expectations or wrong arrangements, and one
was a real defect in the sentence the rule asks for.

**Decided here, and why.**
- **The statement is about the month the forecast is read in.** The approved `basis.html` draws a
  2,293.49 commitment beside a 1,100.00 average, and both are the period in progress's own figures:
  the bills falling due in it, and the categories' monthly amounts. Its variable total is a *month's*
  worth rather than the period's scaled figure, because `FCT-R28`'s own example says "your 3-month
  average of variable spending" — so it is the sum of the figures the record carries, before the days
  remaining are taken out (`FCT-R16`), and a category that projects nothing is not counted
  (`FCT-R17`). Read the other way the sentence would describe a part-month, which is not what a
  "3-month average" is.
- **The five figures of `FCT-R26` are labelled amounts, and a period that has not begun has no
  actual.** `SPD-R22` requires a figure to be shown as what it is, so `LabelledAmount` carries the
  kind with the amount and no caller can show one without the other. `FCT-R06` makes the actual figure
  the current month's, so the other three periods carry `None` rather than a nought — the approved
  `periods.html`'s own em dash, and `SPD-R25`'s preference for a stated absence over a zero a reader
  cannot tell from a month that really spent nothing.
- **"Nothing has ever synced" is an answer of its own.** `Freshness.age` is `None` exactly when
  `has_never_succeeded` is true, and an age of nought is the *opposite* answer — a sync that has just
  succeeded (`FCT-R25`). The two are one subtraction apart and read alike, which is why the record
  carries the instant rather than a duration.
- **The freshness read asks no role, and the port says so.** The connection *resource* is an Owner's
  (`SYN-R01`, `SYN-S01`), but `SPD-R24` gives the freshness of synced data to every member, and
  `FCT-R27` makes a forecast a Viewer's read — so `ReadTheLastSuccessfulSync` answers with one instant
  and never with a connection. This is the first crossing out of the sync area, and the only fact of
  it the forecast may see.
- **No staleness threshold is invented.** `FCT-R30` requires the sync and its age; the rule that calls
  48 hours stale is `DSH-R22`, which is the dashboard's and arrives in phase 8. A forecast states the
  fact, and a screen may judge it.
- **The answer *is* the three records rather than a fourth arithmetic.** `the_forecast` zips the
  records the three reads returned into four periods and never adds a figure up again, which is what
  makes "one computation" (`FCT-R31`) a property of the code. The one figure worked out is the
  statement's variable total, and it is the sum of the per-category figures the answer carries rather
  than a second reading of anything (`FCT-R29`).
- **One act, and the routes will be a thin skin over it.** `ReadForecast` is the only class that
  assembles an answer; slice 6.6's route and phase 8's panels will both call it, so the Forecast page
  and the dashboard cannot show different figures.

**Open, and unchanged.** Question 5 of the phase 6 mocks — what `FCT-R15`'s committed side means — is
still the one reading of `006` I am not certain of, and this slice does not touch it. The four phase-5
questions and the other three phase-6 questions stand as they were.

**Not done yet, and expected.** `entrypoints/api.py` does not build `ReadForecast` yet: the forecast
has no route until the screens arrive (slice 6.6), which is also where the pages are written against
the approved mocks. The frontend has no forecast code at all, and `docs/mocks/phase-06-forecast/` is
its reference.

**Next in phase 6:** slice 6.6 — the routes in `entrypoints/api.py` and the Forecast page over the
approved mocks — and then the phase's full `scripts/check.sh` battery, a handoff and a stop.

### Phase 6, slice 6.6, first half — the forecast route

**What was built.** `GET /api/forecast`: the one answer of `FCT-R26`, at the one address every caller
reads (`FCT-R31`), and the first time this area has a route at all.

`spendle/forecast/api/forecast.py` is the router — one route, no parameter to it: the month is the
clock's (`FCT-R03`), the horizon is the household's (`FCT-R05`) and the accounts a figure covers are
the viewer's (`FCT-R14`), so there is nothing left for a request to name. It asks no role, because
reading a forecast is a Viewer's as much as an Owner's (`FCT-R27`), and it never passes `writes=True`,
because a forecast changes nothing (`FCT-R24`). `spendle/forecast/api/facts.py` is the shape a client
is told: each period's five figures as `{kind, amount_minor}` pairs (`SPD-R22`), the dates a committed
figure is the sum of and the per-category figures a projected total was built from, carried *inside*
the period they belong to (`FCT-R13`, `FCT-R21`), the statement as the answer generated it with the
five figures it names (`FCT-R28`, `FCT-R29`), and the freshness as two instants and the age between
them (`FCT-R30`). `spendle/forecast/api/viewer.py` is this area's own `RequestViewer`, for the reason
every other area declares one.

**The composition root, where "one computation" becomes one object.** `entrypoints/api.py` now builds
`ReadMonthlyTotals` **once** and hands it to the categories endpoint *and* to both of the forecast's
crossings, so `CAT-R34`'s arithmetic is one object rather than three that agree — which is what makes
`SPD-R36` a fact about this file. The other three crossings are the bills area's two reads and the
sync area's one, and `ReadForecast` is assembled from the three acts beside it. This area owns no
table of its own, so it adds no database and nothing to the lifespan.

**The failing runs, and the faults of mine they found.**

```
slice-6-6-red:    finished name=slice-6-6-red exit=1 seconds=10 ... 8 E501 line-too-long, all in my
                  own docstrings
slice-6-6-red2:   finished name=slice-6-6-red2 exit=1 ... 2 more of the same
slice-6-6-red3:   finished name=slice-6-6-red3 exit=1 ... ruff format wanted one blank line
slice-6-6-red4:   finished name=slice-6-6-red4 exit=1 ... 5 failed: four `assert 404 == 200` and one
                  `address_not_public`, because the app fixture had not turned on `SYN-R03`'s
                  test-only setting and the fake bank refused the claim
slice-6-6-red5:   finished name=slice-6-6-red5 exit=1 ... 5 failed, every one `assert 404 == 200` or
                  `assert 404 == 401`: the route did not exist
slice-6-6-green3: finished name=slice-6-6-green3 exit=0 ... ruff All checks passed!; 444 files
                  formatted; mypy --strict Success: no issues found in 444 source files;
                  pytest 5 passed in 2.71s
slice-6-6-areas:  finished name=slice-6-6-areas exit=0 ... 268 passed in 122.20s
slice-6-6-cover:  finished name=slice-6-6-cover exit=0 ... 242 scenario tests, every spec covered
```

The RED is quoted at `red5`, because the four runs before it stopped on faults of mine rather than on
the missing route, and a RED that fails for the wrong reason proves nothing.

**Two expectations of mine were wrong, and the route was right.** `test_FCT_S23` asserted that
December commits nought, but the bill in the fixture is monthly and falls due again in December — the
answer was right and my expectation was not. And the refusal a request with no session gets is the
identity area's own `session_expired`, not `unauthenticated`: the test now says what the API says
rather than what I guessed. Neither changed a line of the implementation.

**Decided here, and why.**
- **One route and no parameter.** A month in the query would be a second way of saying what the clock
  says (`FCT-R02`, `FCT-R03`), and a scope in the query would be a scope a member could widen
  (`FCT-R14`) — so every screen reads one address and the answer is always about now.
- **The evidence travels inside the period.** `FCT-R13` and `FCT-R21` ask the *answer* to carry the
  dates behind a committed figure and the per-category figures behind a projection, so both are
  fields of a period rather than second routes. A screen that had to ask twice could show a total and
  a breakdown that disagree.
- **The income side carries no committed figure.** Nothing commits money *into* an account —
  `FCT-R08`'s committed part is a confirmed bill falling due — so income crosses as `ACTUAL` and
  `PROJECTED` alone, which is what the approved `periods.html` draws.
- **The age crosses as a number of seconds beside the two instants** it is the distance between, so a
  screen says "20 hours" in the member's own words (`SPD-R05`) and a caller that wants the
  subtraction does not have to make it from a clock that has moved since.

**Next in 6.6:** `frontend/src/lib/api/forecast.ts`, the six screens over the approved mocks and their
vitest files, and then the phase's full battery.

### Phase 6, slice 6.6, second half — the six screens, and the phase's gate

**What was built.** `frontend/src/lib/api/forecast.ts` (one function, one address, the whole answer's
shape named once), `frontend/src/test/forecast.ts` (a household's answer built once for the five test
files that read it, internally consistent, so a committed figure really is the sum of the rows it
carries and a projected total really is the sum of its categories), and
`frontend/src/features/forecast/`:

- `ForecastScreen` (`/forecast`) — the three sections decision 1 names: the chart across the horizon
  with its legend, the four periods as a strip and as the table of every figure, and the basis
  statement with its five parts beside the freshness and the four absences an answer may name.
- `CommittedScreen` (`/forecast/committed/:month`) — one period's committed figure taken apart, with
  the total as a row of the same table and every row saying in words why it counts (`FCT-R13`,
  `FCT-R11`).
- `ProjectedScreen` (`/forecast/projected/:month`) and `IncomeScreen` (`/forecast/income/:month`) —
  the same table over the two sides of the month, each row the months' average, the committed part
  and what is left (`FCT-R15`, `FCT-R16`, `FCT-R19`, `FCT-R21`).
- `ExcludedScreen` (`/forecast/excluded`) — the four ways an occurrence is not counted, read from the
  **bills area's own answers** (`BIL-R10`, `BIL-R29`) because a forecast carries what it counts and
  says nothing about what it leaves out (`FCT-R13`) — the fourth way drawn as a silence (`FCT-R14`,
  `SPD-R12`) and the overdue rule drawn apart from them, because it *counts* (`FCT-R11`).
- `SpendingChart.tsx`, `wording.ts`, `monthly.tsx` and `routes.tsx` — the chart with its hatch and its
  dashed outline for the month in progress, the words (a month, a kind, an age, the months averaged),
  and the two things the detail screens share: which period an address names, and what a screen says
  when it names one outside the horizon (`FCT-R05`).

`app/routes.tsx` mounts `forecastRoutes` where the phase 0 placeholder stood, and `AppShell.test.tsx`
was corrected for the second time: its not-built placeholder pointed at `/forecast` — a fact this
slice makes false — so it now points at `/insights`.

**The failing runs, and the eleven faults of mine they found.**

```
slice-6-6-ui:     finished name=slice-6-6-ui exit=1 seconds=10 ... 6 suites failed to load, because
                  ExcludedScreen did not exist yet
slice-6-6-ui2:    finished name=slice-6-6-ui2 exit=1 ... 17 failed | 9 passed: every screen threw
                  `Currency code is required with currency style`, because I re-exported the accounts
                  area's two-argument `money` and every new screen called it with one argument
slice-6-6-ui3:    finished name=slice-6-6-ui3 exit=1 ... 13 failed | 13 passed
slice-6-6-ui4:    finished name=slice-6-6-ui4 exit=1 ... 1 failed | 25 passed: the chart's accessible
                  name built from short month words, a heading drawn twice, and two regexes of mine
                  that did not match the words the screens actually write
slice-6-6-ui5:    finished name=slice-6-6-ui5 exit=0 seconds=10 ... Test Files 6 passed (6),
                  Tests 26 passed (26)
p6-gate:          finished name=p6-gate exit=1 seconds=70 ... tsc --noEmit: three errors of mine in
                  the new files — an unused `JSX` import and two month-name reads possibly undefined
p6-gate-fct:      finished name=p6-gate-fct exit=0 seconds=70 ... ruff All checks passed!; format 459
                  files; mypy --strict Success: no issues found in 459 source files;
                  pytest 1213 passed in 55.72s; the operations tests, tsc --noEmit and vitest 234
                  passed (40 files) all green; docker compose config clean; scenario coverage 242
                  scenario tests, every spec covered; GATE PASSED
```

Every one of those eleven was mine — a missing file, a wrong arity, a heading drawn twice, four
assertions that did not match the words the screens write, and three type errors — and not one was a
test weakened to pass. Where a test changed, it changed *to what the code answers* and is said out
loud here; the single existing test corrected is `AppShell.test.tsx`, because the behaviour genuinely
changed. The unrestricted `scripts/check.sh` fails on the *later* phases' uncovered specs by design,
which is why the phase gate is `scripts/check.sh --only FCT`.

**Where the build differs from the approved mocks, said out loud.**
- **Nine mock pages became six screens.** This is the reading of decision 1 the user chose when it was
  put to them: `forecast.html`, `periods.html` and `basis.html` are the three sections of one page,
  and `committed.html`, `projected.html`, `income.html` and `excluded.html` are screens of their own,
  reached from the figure each explains, with **no sub-navigation bar**. `states.html`'s three states
  are the screens' own loading, empty and stale states, and `viewer.html`'s guarantees are prose in
  the sections they belong to — no control exists anywhere in this area, for any role, which is what
  that page draws.
- **`Housing` is named, not silently omitted.** Decision 10 says a category whose whole average is a
  committed bill is left out rather than drawn as noughts; the note under the table names each
  category it left out and says which rule that is (`FCT-R17`, `FCT-R18`), which is stronger than the
  mock's single sentence.
- **The chart is drawn from markup rather than from a library.** `recharts` is in `package.json` and
  used nowhere in `src/`, and decision 3 requires the projected part to be *hatched* — a shape as well
  as a colour — which a repeating gradient draws and a charting library fights. The library is left
  for the dashboard's own chart (phase 8).
- **The statement is drawn whole, then taken apart.** The sentence is one paragraph exactly as the
  answer generated it (`FCT-R29`), with the five figures it names in a list beneath it; the mock's
  inline emphasis of its two amounts is not repeated, because splitting the sentence to emphasise a
  figure is the first step towards a sentence and a total that can disagree.

**The phase is done.** `FCT-S01` to `S28` are each named by a test, `scripts/check-scenarios.sh FCT`
reports "242 scenario tests, every spec covered", and the phase's own gate prints `GATE PASSED`.

**Next:** phase 7 — Insights — whose mocks are a stop point before any of it is built. The questions
still open are the four from phase 5 and the five in `docs/mocks/phase-06-forecast/README.md`.




### Phase 7 — the mocks, before any of it is built

**What was drawn.** `docs/mocks/phase-07-insights/`: seven pages, twenty-one images, `insights.css` and
the folder's `README.md`, all rendered by `scripts/render-mocks.sh docs/mocks/phase-07-insights` — each
page alone at 1440x900, inside a browser-window frame, and at 390x844.

| Page | What it is |
|---|---|
| `insights.html` | the list: the four-way state filter with the totals, the six cards in severity order, the paging order, each rule's counts |
| `rules.html` | one card per rule in rule order: its threshold, what it found, its confidence measure, its estimate, its counts |
| `insight.html` | one finding taken apart: its fields, its identity, its estimate as the subtraction it is, and the two acts |
| `evidence.html` | the rows behind that finding: three transactions with their ids and their sum, and the three months read the 1st to the 16th with their average |
| `dismissed.html` | the two hidden from Sam, with act, member, time and reason, and one state each side by side |
| `states.html` | loading, nothing to say, a rule that failed and is recorded, and a withdrawal recorded |
| `viewer.html` | two members' lists, the private-account finding in one and not the other, what a Viewer may do, and the guarantees |

**The scene is phases 5 and 6's household at a later clock**, so every figure traces back to a page
already approved: **Wednesday 16 December 2026, 08:00**, `America/New_York`, last successful sync
**06:00** two hours before. Six rules fired once each, and each card's estimate is the arithmetic of the
rows its own page lists: Shopping $400.00 against a $300.00 baseline ($100.00 a month); BROADBAND paid
twice, $64.50 + $64.50 ($64.50 once); NETFLIX $18.00 against DISNEY PLUS $13.99 ($13.99 a month, the
smaller); CLEANPRO four rows of $95.00 ($95.00 a month); NETFLIX $15.99 &rarr; $18.00 ($2.01 a month);
fees $90.00 over 90 days ($30.00 a month). Sam's four open findings are **$146.00** a month with two
hidden and the count said; all six are $241.00 a month plus the one-off $64.50; Robin's six open ones
plus his own private THERAPY finding are **$301.51** a month.

**Six faults, all found by looking at the PNG and not by reading the source** — which is why the folder
is rendered before it is put to you, and a seventh was found by your review of the phone capture:

```
insights.png   first render: the fourth card cut in half, the fifth and sixth below the fold
insight.png    first render: a clipped fields table drawing a horizontal scrollbar, and two panels that
               could not both fit
dismissed.png  first render: the note under the two cards past the fold
states.png     first render: the last row of each table and the withdrawal's note past the fold
viewer.png     first render: the last guarantee row past the fold
viewer.phone   first render: a long rule name pushing the state pill out of the panel's right edge
insights.phone found by the review: the four state chips running off the panel, `Snoozed 1` clipped and
               `All 6` gone, because the row of choices could not wrap
```

Each was fixed by tightening rather than by dropping: the cards are as tall as one sentence and one line
of facts with the acts at the end of it, the fields table wraps and sits full width, the evidence became
a page of its own, the skeletons are shorter, two three-row tables became two rows, the member lines
shrink so their pills stay inside the panel, and the state chips wrap at a phone width. No figure,
requirement reference or sentence was removed to make a page fit, and the plain capture of every page
now reads whole.

**The stop.** This folder is the phase's gate: nothing in `frontend/` is written from it and no UI test
names a screen until it is wholly approved (`.clinerules` section 7). **Approved on 2026-12-03 with one
exception**: the state chips ran off the panel on `insights.phone.png`, found by the review rather than
by the render, and that one image is fixed and awaits a second look; the wide captures did not move and
are unchanged byte for byte. Seven questions are put to you in
`docs/mocks/phase-07-insights/README.md`, and two of them decide pixels: **four of the six rules are
given no severity by `007`** (only `INS-R16` and `INS-R20` name one) and this folder proposes the other
four; and **`INS-R16`'s "within 25 per cent of each other" does not say of which base**, which is what
decides whether the NETFLIX and DISNEY PLUS pair is a duplicate at all. Those two want an answer before
slice 7.3 is written, whether it comes as a spec amendment or as "the folder's reading stands".

**Nothing else in phase 7 has started**: slices 7.1 to 7.5 are untouched, and `docs/mocks/phase-05-bills`
and `-06-forecast`'s open questions are unchanged by this folder.





### Phase 7, slice 7.1 — the engine

**What was built.** A new bounded context, `spendle.insights`, with its domain layer only so far.
`backend/src/spendle/insights/domain/insight.py` holds the vocabulary: `RuleName` (the six rules of
`007` section 3.3), `Severity` with the rank `INS-R27` sorts by, `Confidence` with the rank `INS-S05`
reads, `Evidence` with its three kinds and the three constructors a rule cites rows with, `Figure` with
the three arithmetic constructors a sentence is built from (`total_of`, `average_of`, `the_excess_of`),
`Sentence` with the pieces it holds and the two questions the engine asks it (`figures`, `rests_on`),
`Estimate` with the period it is for (`INS-R04`, `INS-R18`), `Finding`, `Insight` with the two
properties a state read needs (`is_open`, `is_withdrawn`), and the two functions identity rests on
(`the_dedup_key`, `the_evidence_fingerprint`).
`backend/src/spendle/insights/domain/engine.py` holds the run: the generic `Rule` port (`INS-R06`,
`INS-R07`), `RuleFailure` and `RuleReport` (`INS-R10`), `RunOutcome` (`INS-R07`, `INS-R11`, `INS-R12`),
`run_the_rules`, `the_engine_run` and `run_the_engine` — the last being the two halves in the order a
slice 7.2 adapter will call them.

**Two things are structural rather than promised, and that is the point of the shape.** `INS-R03`
says an explanation and its evidence can never disagree: a `Finding` carries a `Sentence` of pieces
rather than a finished string, every figure in it is built from rows, and the engine asks
`rests_on()` and refuses the whole of a rule's answer when a sentence names a row its finding does
not carry. `INS-R08` says the same data at the same instant answers the same: the engine takes one
instant from the `Clock`, settles the rules in the order it was given, and keys every row on the
deduplication key rather than on whatever order the store happened to hold.

**The failing run, and the exit that proves the reason.** Written first, from `007` section 4's
scenarios, and run through the watcher against code that did not exist:

```
slice-7-1-red:        finished name=slice-7-1-red exit=1 seconds=10
                      ruff check ... All checks passed!
                      ruff format --check ... 446 files already formatted
                      mypy --strict ... tests/unit/insights/test_engine.py:39: error: Skipping
                        analyzing "spendle.insights.domain.engine": module is installed, but
                        missing library stubs or py.typed marker
slice-7-1-red-pytest: finished name=slice-7-1-red-pytest exit=2 seconds=10
                      tests/unit/insights/test_engine.py:39: in <module>
                          from spendle.insights.domain.engine import (
                      E   ModuleNotFoundError: No module named 'spendle.insights'
```

The gate stops at the first failure, so mypy's unreadable module came first and the pytest run was
started as well to record the plain reason: the area did not exist yet. The engine is a function of
records, so this whole slice needs no database and the tests assert answers rather than rows.

**The bug the tests caught, and it is the cycle working.** The first green run was 15 passed and 1
failed: `INS-R12`'s revival test, `ValueError: not enough values to unpack (expected 1, got 0)`. A
withdrawn insight whose finding is found again was left withdrawn, because the engine only compared
evidence fingerprints and a finding that came back unchanged looked like one that never moved. The
fix is in the engine and not in the test: a row whose key is reached this run is compared for
`is_open` as well, so a finding that is found again is one a member reads again — and `SPD-R19`
forbids the alternative, which would be a second row under one key. `INS-R11`'s update path already
cleared the withdrawal, so the change is one clause and its docstring.

**What each scenario holds at this level, and where the other half lives.** `INS-S01` to `S08` and
`S10` to `S12` are named by tests here, and each asserts the engine's own answer: the fields of an
insight and its version 7 id (`S01`), silence below a threshold and references that resolve to the
survey's own ids (`S02`), a sentence whose figures are its evidence's figures and which moves when a
row moves (`S03`), an estimate in whole minor units labelled a month's (`S04`), confidence that is the
rule's own answer (`S05`), one report per rule with a finding without evidence refused (`S06`), three
runs leaving two insights and no third (`S07`), two runs that are identical row for row (`S08`), a
failing rule that leaves the others and is recorded (`S10`), changed evidence that updates one row and
keeps its identity (`S11`), and a finding that stopped being true withdrawn with its row kept (`S12`).
Three scenarios are later slices' on purpose and their docstrings say so: `INS-S14`'s "no transaction,
bill, category or balance was changed" is a fact about a database and belongs to 7.2, and `INS-S13`'s
viewer scope and `INS-S09`'s three triggers are the read's and the wiring's, which are 7.4's. Seven
requirement-named tests hold the rest of `INS-R01` to `R05`: the key's order-independence, the one
insight two computations reaching one finding leave, the average's rounding half away from zero, and
the refusal of a finding citing a row outside its evidence.

**The gates, run and passed.**

```
slice-7-1-green:   finished name=slice-7-1-green exit=1 seconds=10
                   ruff check (src tests) ... All checks passed!
                   ruff format --check (src tests) ... 450 files already formatted
                   mypy --strict (src and tests) ... Success: no issues found in 450 source files
                   pytest (named backend tests) ... 1 failed, 15 passed in 0.08s
slice-7-1-green2:  finished name=slice-7-1-green2 exit=0 seconds=10
                   ruff check (src tests) ... All checks passed!
                   ruff format --check (src tests) ... 450 files already formatted
                   mypy --strict (src and tests) ... Success: no issues found in 450 source files
                   pytest (named backend tests) ... 16 passed in 0.03s
slice-7-1-guards:  finished name=slice-7-1-guards exit=1 seconds=10
                   the slice gate again over the new tests plus tests/unit/test_layering.py and
                   tests/unit/test_time.py ... 38 passed in 0.34s, with ruff, format and mypy clean
                   exit=1 is the coverage run below and nothing else
```

The lane guards were re-run with the slice for two reasons: the walk that reads imports is the thing
that would catch a new area reaching into another's layers, and the walk that reads `Clock` is the
thing that would catch a rule reading the system time. Both pass with the new package in the tree.

**The coverage run, quoted for what it proves.** Still expected to fail while the rest of the phase is
unwritten, and it names exactly what is missing:

```
scenario coverage: 007-insights.md: INS-S09, INS-S13 and INS-S14 have no test named after them
scenario coverage: 007-insights.md: INS-S15 to INS-S34 have no test named after them
```

The three named are this slice's declared deferrals; the twenty are the six rules (7.3), the states
and the list (7.4) and the screens (7.5). No test names a scenario that does not exist, and no
scenario this slice claims is unnamed.

**Two things this slice did not decide, and one it took from the approved folder.** The two open
questions of the mock folder are still open and still want an answer before 7.3 is written: four of the
six rules have no severity in `007`, and `INS-R16`'s "within 25 per cent of each other" does not say of
which base, which decides whether the NETFLIX and DISNEY PLUS pair is a duplicate at all. This slice's
own rules live in its test file and carry both readings rather than a decision: the duplicate test's
pair is 22 per cent apart, which both readings call a duplicate, so nothing here pins the open
question. What was taken from the folder, because it is approved and reversible, is `INS-R18`'s
one-off: an `Estimate` carries the period it is for, so a second payment is kept out of `INS-R29`'s
monthly total — the folder's own decision, drawn as it asked.

**The prose was rewrapped by a throwaway, not by hand and not committed.** `/tmp/reflow.py` walks the
docstrings with `ast`, reflows each paragraph to the hundredth column and **refuses to write a file
whose words changed**; it caught itself breaking `one-sentence` at its hyphen on the first pass, which
is the whole reason for the check. `PLAN.md` section 3 names no prose-wrapping tool, so it is a
one-off like slice 5.1's.

### Phase 7, slice 7.2 — the three tables

**What was built.** `backend/migrations/versions/0015_insights.py`, the schema's history one revision
after `0014_bill_unmatches`, and `backend/src/spendle/insights/adapters/tables.py`, the application's
view of the same three tables. `insights` is a finding (`INS-R01`): its rule, its severity and
confidence with the measure each came from, its sentence, its estimate with the period it is for, the
deduplication key that is its identity and the fingerprint of the evidence it was raised against, and
the three instants a read and a later run lean on. `insight_evidence` is one row it rests on
(`INS-R02`): a kind, a reference a read resolves, a label a member reads, the amount signed as it is
stored, and the date a transaction's row carries. `insight_states` is one member's act on one insight
(`INS-R22`): the state, the reason where there is one, the time it was set, the window a snooze hides
it for, and the evidence fingerprint the member acted against, which is what `INS-R23` compares to
bring a finding back.

**Five of `007`'s rules are held by the schema rather than by a function**, and every one of them is
something a constraint can say: `INS-R01` with `SPD-R19`, one insight per household per deduplication
key; `INS-R02`, three kinds with a reference and a label that resolve and a date exactly when the row
names a transaction; `INS-R04`, an estimate that is a positive figure with its period, never one
without the other, never nought and never a cost; `INS-R22` with `INS-R24`, one state per member per
insight with its time, and a snooze's window after the moment it was set and at most ninety days
later; and `INS-R12`, the withdrawal being a time on the row, which the evidence's and the states' own
keys insist on by refusing a delete.

**Three decisions this slice took, each named where it is made.** *Open is the absence of a state
row*: `INS-R22`'s two acts are the two words `insight_states` holds, and an insight nobody has acted
on is open, which is what `INS-R23` and `INS-R24` return one to and what the mock's four-way filter
counts. *The reason is optional and not blank when there is one*: whether a dismissal must carry one
is the act's rule rather than the schema's, so 7.4 decides it. *A snooze's cap is measured in
seconds*, so the check is the same whatever the zone does to a day's length.

**The failing run, and the two faults the green runs found.** Written first, from the spec's own
requirements, and run through the watcher against code that did not exist:

```
slice-7-2-red:        finished name=slice-7-2-red exit=1 seconds=10
                      ruff check … All checks passed!  format … 452 files already formatted
                      mypy --strict … tests/integration/insights/test_schema.py:46: error: Skipping
                        analyzing "spendle.insights.adapters": module is installed, but missing
                        library stubs or py.typed marker
slice-7-2-red-pytest: finished name=slice-7-2-red-pytest exit=2 seconds=10
                      E   ModuleNotFoundError: No module named 'spendle.insights.adapters'
```

The gate stops at the first failure, so mypy could not read the area first and the pytest run was
started on its own to record the plain reason. The first green run then failed all sixteen tests with
`You need to install a suitable plugin for your async framework`: the tests are `async def` and this
suite marks each one `@pytest.mark.anyio`, which every other integration file here does and this new
one did not. The fix is the sixteen decorations and no change to a test's meaning. The second green
run was 15 passed and 1 failed, and that one was a real bug in the new file's own helper: it reads
PostgreSQL's keys back with `JOIN pg_attribute f ON f.confrelid = c.confrelid`, where the column is
`f.attrelid`. The helper was copied from `tests/integration/bills/test_schema.py` and the copy was
improved rather than trusted.

**The gates, run and passed.**

```
slice-7-2-green3:  finished name=slice-7-2-green3 exit=0 seconds=10
                   ruff check (src tests) … All checks passed!  format … clean
                   mypy --strict (src and tests) … Success: no issues found in 453 source files
                   pytest (named backend tests) … 16 passed in 1.94s
slice-7-2-guards:  finished name=slice-7-2-guards exit=1 seconds=10
                   the slice gate again over the schema tests, the engine's own tests,
                   tests/unit/test_layering.py, tests/unit/test_time.py and the identity area's
                   migration test — 59 passed in 2.52s, with ruff, format and mypy clean
                   exit=1 is the coverage run below and nothing else
```

The identity area's `test_migration.py` was run with the slice because this is the first revision
since `0014` and that file holds the database's recorded revision against Alembic's own head, so a
second head or an unreachable one fails there rather than in a deploy. The lane guards were run again
with the new `adapters` layer in the tree, which is what the import walk is for.

**The coverage run, quoted for what it proves.** Unchanged from 7.1's, and still expected to fail
while the rest of the phase is unwritten:

```
scenario coverage: 007-insights.md: INS-S09 has no test named after it
scenario coverage: 007-insights.md: INS-S13 has no test named after it
scenario coverage: 007-insights.md: INS-S14 has no test named after it
scenario coverage: 007-insights.md: INS-S15 to INS-S34 have no test named after them
```

`INS-S14`'s "no transaction, bill, category or balance was changed" is still unnamed on purpose: it
is a fact about a database that only a store can show, and the store is the next sub-task.

**What this slice did not build, and it is next.** The three tables have no repository yet: nothing
reads the household's insights into the `known` list the engine takes, and nothing persists a
`RunOutcome`. That is what turns `INS-S07` and `INS-S14` from facts about records into facts about a
database, and it is the half of this slice that `PLAN.md`'s own 7.2 line — "Migration" — does not
name. So it is written next, as 7.2's continuation, before the rules of 7.3 that will use it. The two
open questions of the mock folder (the four rules' severities, and `INS-R16`'s base) are still open
and still want an answer before 7.3, as 7.1's note says.

### Phase 7, slice 7.2 continued — the store

**What was built.** `backend/src/spendle/insights/adapters/store.py` — `SqlInsights`, the repository
the three tables of `0015_insights.py` had been left without — and
`backend/tests/integration/insights/test_store.py`, its tests. `known_of_household` is the read
`INS-R11`'s `known` list is made of: every insight the household holds, the withdrawn ones carrying
the instant they were withdrawn, each with the rows it rests on, in one read for the insights and one
for all of their evidence. `save` writes one run's answer: a `raised` insight is an insert with its
evidence, an `updated` one an update by id that leaves the id, the key and the instant it was raised
alone and replaces what it rests on (`INS-R11`), and a `withdrawn` one the instant written on the row
that stays where it is (`INS-R12`). Nothing is written for `unchanged`, and every statement runs on
the connection the caller handed over, so a run's writes commit together or not at all (`SPD-R26`).

**Three decisions, each named where it is made.** *An update clears `withdrawn_at`*: a row that was
withdrawn and whose finding is back is open again rather than withdrawn with fresh figures in it
(`INS-R23`). *The read settles the evidence's order, by kind and then by reference*, because the
schema gives an evidence row no position of its own: the sentence the rule wrote carries the order a
member reads, and `INS-R08`'s one-order-for-one-set-of-rows is about a read. *The ids a write mints
come from the clock the adapter is built with*, exactly as `spendle.categories.adapters.starting`
mints setup's category ids (`SPD-R05`).

**Five scenarios become facts about the database.** `INS-S07`: three runs leave two rows and never a
third. `INS-S11`: a pair still matching at a moved amount is one row with its identity kept and its
evidence replaced. `INS-S12`: a pair that stops matching is withdrawn, with the row still there, its
evidence kept, and the instant not restamped by a third run. `INS-S01`: the round trip, field for
field. And `INS-S14` — the one that had been waiting since 7.1 — a household holding an account, a
balance, two transactions, three categories and five subscriptions, read before the run and after it
and compared row for row, with the run's two raised insights asserted first so the comparison cannot
pass over a run that did nothing. The rule the file drives is `INS-R16`'s pair rule with `007`'s own
threshold, over the bills the household really holds; its amounts are duplicates under *either*
reading of the 25 per cent, so neither of the two open questions above is decided here.

**RED first, then GREEN, then the fault the guards caught.**

```
slice-7-2b-red2:        finished name=slice-7-2b-red2 exit=1 seconds=10
                        ruff … All checks passed!  format … 454 files already formatted
                        mypy --strict … tests/integration/insights/test_store.py:50: error: Skipping
                          analyzing "spendle.insights.adapters.store": module is installed, but
                          missing library stubs or py.typed marker
slice-7-2b-red2-pytest: finished name=slice-7-2b-red2-pytest exit=2 seconds=10
                        E   ModuleNotFoundError: No module named 'spendle.insights.adapters.store'
slice-7-2b-green5:      finished name=slice-7-2b-green5 exit=0 seconds=10
                        ruff check … All checks passed!  format … clean
                        mypy --strict … Success: no issues found in 455 source files
                        pytest … 5 passed in 1.48s
slice-7-2b-guards3:     finished name=slice-7-2b-guards3 exit=1 seconds=10
                        the slice gate again over the store's tests, the schema's and the engine's,
                        tests/unit/test_layering.py and tests/unit/test_time.py — 59 passed in 3.52s,
                        with ruff, format and mypy clean
                        exit=1 is the coverage run below and nothing else
```

**One fault in the tests, and one in how they were run.** The slice gate's own first passes found
long lines and a compound assertion, and the guard run then failed one test with
`assert [-1599, -1699] == [-1699, -1599]`. That was a wrong expectation in the test rather than a
wrong store: `INS-S01`'s test says in as many words that the read settles evidence by kind and then by
reference, not in the order the rule handed it over, and the assertion was corrected to compare the
amounts as a set. It is recorded here rather than folded away. The second fault was mine and not the
code's: two watcher runs **of the same test file** — the slice gate and the guards — were started at
once, and a test file's database is named after the file *and its `pytest-xdist` worker*
(`tests/support/database.py`), so both jobs built and dropped `spendle_test_03fa92a4…` and one read a
table the other had just taken away (`relation "insights" does not exist`; one log reporting 1 failed
with 1 error, the other 5 errors). Both were rerun one at a time and both passed, and the runs quoted
above are those reruns.

**The coverage run, quoted for what it proves.**

```
scenario coverage: 007-insights.md: INS-S09 has no test named after it
scenario coverage: 007-insights.md: INS-S13 has no test named after it
scenario coverage: 007-insights.md: INS-S15 to INS-S34 have no test named after them
```

`INS-S14` is no longer in that list: it is proved, against the household's own rows. `INS-S09` (the
sync, the import and the new day) and `INS-S13` (a viewer's scope) are 7.4's, and the six rules of
section 3.3 are 7.3's.

**What is not here yet.** The store has no port and no use case: the adapter is what
`spendle.insights.application.ports.Insights` will name and what a run of the engine will be called
from, and that arrives with the rules of 7.3 rather than being invented before something reads it.
Nothing else is missing from 7.2. **7.3 is the next slice, and it is blocked only on the two answers
the mock folder recorded** — the four rules' severities, and `INS-R16`'s base for the 25 per cent —
and the tests written here are such that neither answer changes a line of them.

### Phase 7, slice 7.3 first — `PRICE_INCREASED`, and the two questions answered as the folder reads them

**The two open questions are settled by the approved folder, and this is the resolution `PLAN.md`
names.** The phase's own note said slice 7.3 could be written "whether it comes as a spec amendment
or as *the folder's reading stands*", and the folder was approved on 2026-12-03 with decision 13 and
its page for the NETFLIX pair in it. So the four rules the spec leaves silent on severity are drawn
as the folder draws them (a price rise and a repeating charge are warnings; spending above the
household's own usual and a bill paid twice are alerts; fees are info, as `INS-R20` requires), and
`INS-R16`'s 25 per cent is read against the larger of the two amounts, which is what makes the
folder's own pair a duplicate. **Neither is a spec amendment**, and both remain the user's to fix:
if `007` is amended, the severity is one constant in the rule that answers with it
(`Severity.WARNING` in `price_increased`) and the base is one comparison in `INS-R16`'s rule, which
7.3 has not reached yet. Nothing in `specs/` was changed.

**What was built.** `spendle.insights.domain.survey`, the rows a run reads once for every rule
(`INS-R07`, `INS-R14`) — a bill as the rules see it (its label, whether it is confirmed, how many
times a year its cadence falls due, its category), one recorded price (`BIL-R34`), and one payment
of a bill. `spendle.insights.domain.rates` holds the one arithmetic three of the six rules share: an
amount at a cadence as a month's (`the_monthly_amount`, `INS-R04`'s whole minor units with
`SPD-R02`'s rounding). `spendle.insights.domain.rules` is the package the six rules live in, one
module each so a rule's thresholds are read where it is written. And
`spendle.insights.domain.rules.price_increased` is `INS-R15`.

**`INS-R15` read as four decisions.** *Which rise* — a price change is eligible when its bill is
confirmed, when the bill has a cadence to scale from, and when the new amount is more spent than the
old; a bill that got cheaper says nothing. *Which of several* — of two recorded rises on one bill the
latest is the finding, ordered by the day and then the transaction's id, because the earlier rise is
in the later one's baseline and `SPD-R19` allows one row per key. *Both amounts are the finding's own
rows* — the old as the bill (`BIL-R34`'s previous amount, which is what the bill expected) and the
new as the transaction that paid it, with the money a month costs more a `Figure` built from those
two rows, so the sentence's figures are its evidence's figures by construction (`INS-R03`).
*Confidence is the two things `INS-R15` names* — a change of at least ten per cent is worth noting
and three payments at the old amount are a pattern; both are `HIGH`, either alone `MEDIUM`, neither
`LOW`; the measure printed beside it is the distance moved and the occurrences seen, which is
`INS-R05`'s reading for this rule and what `INS-S05` compares.

**The cadence is a number, not another area's vocabulary.** The layering rule forbids a domain module
naming another area's, so what crosses into the survey is *how many times a year a cadence falls
due* — 12, 4, 26, 52 — and the adapter that reads a bill turns the bills area's own `Cadence` into
it. `tests/unit/test_layering.py` checks the real source tree, and it passed.

**RED, then GREEN, then the guards.**

```
slice-7-3a-red:        finished name=slice-7-3a-red exit=1 seconds=10
                       ruff … All checks passed!  format … 456 files already formatted
                       mypy --strict … test_price_increased.py:38: error: Skipping analyzing
                         "spendle.insights.domain.rules.price_increased": module is installed, but
                         missing library stubs or py.typed marker  [import-untyped]
slice-7-3a-red-pytest: finished name=slice-7-3a-red-pytest exit=2 seconds=10
                       1 error during collection: ImportError while importing test module
                       E   ModuleNotFoundError: No module named 'spendle.insights.domain.rules'
slice-7-3a-green:      finished name=slice-7-3a-green exit=0 seconds=10
                       ruff check … All checks passed!  format … 460 files already formatted
                       mypy --strict … Success: no issues found in 460 source files
                       pytest … 9 passed in 0.02s
slice-7-3a-guards:     finished name=slice-7-3a-guards exit=1 seconds=10
                       the slice gate again over the whole insights area, test_layering and
                       test_time — 68 passed in 3.76s, ruff, format and mypy clean
                       exit=1 is the coverage run below and nothing else
```

**The coverage run, quoted.** `INS-S05` and `INS-S15` are no longer in it:

```
scenario coverage: 007-insights.md: INS-S09 has no test named after it
scenario coverage: 007-insights.md: INS-S13 has no test named after it
scenario coverage: 007-insights.md: INS-S16 has no test named after it
… INS-S17 to INS-S24, INS-S25 to INS-S34 …
```

`INS-S09` (the sync, the import and the new day) and `INS-S13` (a viewer's scope) are 7.4's; `S16` to
`S24` are the five rules this slice leaves, and `S25` to `S34` are the states and the list. The rest
of the list is phases 8, 9 and 10's and is unchanged by this slice.

**The one fault, and it was mine in the writing rather than in the test.** The first draft of the
rule's imports named `PaymentRow` in `spendle.insights.domain.insight`, where it does not live: it is
a survey record. `ruff` and the formatter were clean on it and `mypy --strict` refused it, so the
import moved to `survey.py` before any run was recorded. Nothing else in the slice failed, and no
test was changed to make anything pass.

**What is not here yet.** The rule has no answered survey and no use case: the read that builds a
`Survey` out of the household's own tables, the port a run goes through, and the four moments
`INS-R09` names (after a sync, after an import, once a day, on demand) are the rest of 7.3 and 7.4.
The five remaining rules are 7.3's own next slices, each with its scenarios named as this one's are —
and `INS-S06`, which asks that every rule have a named test of its own, holds for the two rules that
exist and will hold for the other four as they arrive.

### Phase 7, slice 7.3 second — `DUPLICATE_SUBSCRIPTION`, and the 25 per cent pinned

**What was built.** `spendle.insights.domain.rules.duplicate_subscription` is `INS-R16`, and the
survey grew the two facts it was missing: `BillRow.is_a_subscription` (the bills area's own answer
about its own kind column, as `is_confirmed` is) and `BillRow.expected_amount_minor` (`BIL-R10`),
which `INS-R16` compares the pair's amounts by.

**Five decisions.** *A pair, not a group* — "two confirmed bills" is the requirement's own unit, so a
household with three subscriptions in one category has as many findings as it has matching pairs,
each under its own key (the rule's name and the two ids, sorted) so a pair whose amounts move keeps
its identity (`INS-S11`) and a pair that stops matching is withdrawn (`INS-S12`). *Both sides are
confirmed subscriptions with a cadence and a category* — the kind, the confirmation and the category
are the requirement's words, and the cadence is what makes the estimate a month's, so `BIL-R13`'s
one-off has none to compare. *The 25 per cent is taken against the larger amount* — question 4 of the
approved folder, pinned by `test_the_approved_folders_pair_is_a_duplicate_with_the_larger_amount_as_the_base`,
which is the NETFLIX $18.00 and DISNEY PLUS $13.99 pair that is a duplicate at 22.3 per cent against
the larger and is not one at 28.7 against the smaller. *The estimate is the smaller of the two
monthly amounts*, each scaled from its own cadence (`the_monthly_amount`), and the severity is
`WARNING` rather than `ALERT` — which `INS-R16` says itself. *The confidence measure is this rule's
own reading and is said so*: `INS-R05` names no measure for this rule (question 2 of the same
folder), so what is printed is how close the two amounts are — within five per cent is `HIGH`,
within fifteen `MEDIUM`, further `LOW` — because closeness is what makes two subscriptions likely to
be one arrangement.

**RED, then GREEN, then the guards.**

```
slice-7-3b-red:        finished name=slice-7-3b-red exit=0 seconds=10
                       ruff … Found 5 errors (E501, the test's own long lines)
                       pytest … ModuleNotFoundError: No module named
                         'spendle.insights.domain.rules.duplicate_subscription'
slice-7-3b-green:      finished name=slice-7-3b-green exit=1 seconds=10
                       ruff … Found 3 errors (E501 in the rule's own prose)
slice-7-3b-green2:     finished name=slice-7-3b-green2 exit=1 seconds=10
                       ruff … All checks passed!  format … 462 files already formatted
                       mypy --strict … 3 errors: "BillRow" has no attribute "expected_amount_minor"
slice-7-3b-green3:     finished name=slice-7-3b-green3 exit=0 seconds=10
                       ruff … All checks passed!  format … clean
                       mypy --strict … Success: no issues found in 462 source files
                       pytest … 12 passed in 0.03s
slice-7-3b-guards:     finished name=slice-7-3b-guards exit=0 seconds=10
                       the whole insights area, test_layering and test_time — 80 passed in 3.27s,
                       with ruff, format and mypy clean
```

**The coverage run, quoted.** `INS-S16` and `INS-S17` are gone from it:

```
scenario coverage: 007-insights.md: INS-S09 has no test named after it
scenario coverage: 007-insights.md: INS-S13 has no test named after it
scenario coverage: 007-insights.md: INS-S18 has no test named after it
… INS-S19 to INS-S24, INS-S25 to INS-S34 …
```

**Three faults, all mine, and two of them were worth having.** The first was prose: seven lines over
the hundred-character limit, five in the test and two in the rule's own docstring, which the gate
found at RED and at the first GREEN — a run that is not green says so and is not quoted as one. The
second was `mypy --strict`: `BillRow` had no `expected_amount_minor`, because the survey was written
for the price rule, which reads a price entry's own two amounts and never the bill's. Adding the fact
to the survey then showed a third: the duplicate test's own helper took an
`expected_amount_minor` argument and did not pass it to the record, so every pair in the file would
have been built of bills expecting nothing. `mypy` cannot see that one — it is a helper quietly
dropping a value — and reading the helper back after the mypy error is what caught it. The price
test's helper gained the field too, with its docstring saying why it passes a figure `INS-R15` does
not read; **no assertion in either file was changed**, and no test was weakened.

**A fourth fault in the running, not in the code.** The first coverage check was started as
`scripts/check-scenarios.sh 007 | tail -25`, and both parts of that were wrong: the prefix form wants
a spec *code* (`INS`, `ACC`), and the pipe made the run's exit code the exit code of `tail`, so the
run reported success while the check had printed `prefix '007' matches no spec`. Both were corrected
— the check was rerun as `scripts/check-scenarios.sh INS`, with no pipe — and the coverage list above
is that rerun's.

**What is not here yet.** The same as after the first rule: no answered survey, no port and no use
case, and the four moments `INS-R09` names are still to come, with the two rules now written read
from records that a real read does not yet build. The four remaining rules are `CATEGORY_ABOVE_USUAL`
(`INS-S18`, `S19`), `BILL_EARLIER_OR_EXTRA` (`S20`), `NEW_REPEATING_CHARGE` (`S21`, `S22`) and
`BANK_FEES` (`S23`, `S24`) — `BANK_FEES` being the one whose severity and threshold `INS-R20` names
itself, so it needs no reading of the folder's.

### Phase 7, slice 7.3 third — `CATEGORY_ABOVE_USUAL`, and both thresholds

**What was built.** `spendle.insights.domain.rules.category_above_usual` is `INS-R17`, and the survey
grew the three records it needs: `SpendingRow` (one transaction of the month), `MonthOfSpending` (one
complete month's slice, as `YearMonth` and an amount) and `CategoryRow` (a category's month and the
months behind it), with `Survey.categories` to carry them.

**Five decisions.** *Two thresholds, both required* — at least 25 per cent **and** at least 5000
minor units above the baseline, so a month well above a small baseline (`INS-S19`) and a month barely
above a large one both say nothing; each has a test of its own here. *The baseline is an average of
three complete months read to the same day*, and the survey carries each month's slice already read,
because which days February has is a calendar's business and not a rule's; `average_of` does the
averaging with `SPD-R02`'s rounding. *The estimate is the difference so far*, by `the_excess_of`:
spending is negative in the value itself, so "above its usual" is "more spent than usual" and the
figure is the positive money a member would not have spent. *The evidence is the month's transactions
and the three months behind them* — `INS-R17` names the month's rows, `INS-R03` allows a sentence no
figure without a row, and the sentence names the baseline, which is exactly what the approved
folder's `evidence.html` draws: the month's transactions with their sum, then the three months with
their average. *The confidence is this rule's own measure*, which `INS-R05` does name for it (the
months averaged): half again as far above the usual as the rule asks, with three months behind the
average, is `HIGH`; either alone `MEDIUM`; neither `LOW`. The severity is the approved folder's
`ALERT` (decision 13), and a baseline of nothing reads as the largest percentage rather than a
division by nought, exactly as the price rule reads a bill that expected nothing.

**RED, then GREEN, then the guards.**

```
slice-7-3c-red:        finished name=slice-7-3c-red exit=0 seconds=10
                       ruff … Found 6 errors (E501, the test's own long lines)
                       pytest … ModuleNotFoundError: No module named
                         'spendle.insights.domain.rules.category_above_usual'
slice-7-3c-green:      finished name=slice-7-3c-green exit=1  (ruff: 8 long lines in the rule)
slice-7-3c-green2:     finished name=slice-7-3c-green2 exit=1  (ruff: 2 long lines in the survey)
slice-7-3c-green3:     finished name=slice-7-3c-green3 exit=1
                       ruff … All checks passed!  format … 464 files already formatted
                       mypy --strict … Success: no issues found in 464 source files
                       pytest … 1 failed, 12 passed — my own dollar strings, below
slice-7-3c-green4:     finished name=slice-7-3c-green4 exit=0 seconds=10
                       ruff … All checks passed!  format … clean  mypy … Success, 464 files
                       pytest … 13 passed in 0.03s
slice-7-3c-guards:     finished name=slice-7-3c-guards exit=1 seconds=10
                       the whole insights area, test_layering and test_time — 93 passed in 3.45s,
                       ruff, format and mypy clean
                       exit=1 is the coverage run below and nothing else
```

**The coverage run, quoted.** `INS-S18` and `INS-S19` are gone from it:

```
scenario coverage: 007-insights.md: INS-S09 has no test named after it
scenario coverage: 007-insights.md: INS-S13 has no test named after it
scenario coverage: 007-insights.md: INS-S20 has no test named after it
… INS-S21 to INS-S24, INS-S25 to INS-S34 …
```

**Two faults, one of them mine in the test and one mine in the prose.** The prose fault is the same
one as the last two slices: fourteen lines over the hundred-character limit, six in the test, eight in
the rule and two in the survey. Four runs were needed to be rid of them — `green`, `green2` and
`green3` are quoted above as the non-green runs they were, and none of them is reported as a pass.

The other fault was a genuine mistake in my own test, caught by `green3`'s single failure:

```
E   AssertionError: assert '30.00' in 'Dining is $300.00 so far this month, $60.00 above its usual
    $240.00 a month (the average of 3 complete months)'
```

The rule was right and the test's strings were wrong: 30000 minor units is **$300.00**, not 30.00, and
the same for 6000 and 24000. The three assertions were corrected to the dollars a member reads — and
the assertion that matters, the estimate of **6000 minor units**, was already asserting the right
thing and was not touched. This is a mistake in the test corrected, said out loud here, and no
assertion was weakened to get a green run.

**What is not here yet.** The three remaining rules of 7.3 are `BILL_EARLIER_OR_EXTRA` (`INS-S20`),
`NEW_REPEATING_CHARGE` (`INS-S21`, `S22`) and `BANK_FEES` (`INS-S23`, `S24`); and the standing gap is
unchanged: no answered survey, no port and no use case, so the three rules written so far read
records that a real read does not yet build. The read that gathers a `Survey` — the month's rows, the
three months' slices capped at each month's length, the price entries, the payments — is 7.3's last
slice and its largest.

### Phase 7, slice 7.3 fourth — `BILL_EARLIER_OR_EXTRA`, and a bill paid twice in one window

**What was built.** `spendle.insights.domain.rules.bill_earlier_or_extra` is `INS-R18`, and the
survey grew `WindowOfPayments`: one date a bill falls due on, the two ends of `BIL-R18`'s window
around it, and the payments inside it, with `Survey.windows` to carry them.

**Five decisions.** *A window is the finding, not a pair of rows* — so three payments in one window
are one finding whose evidence is all three (which is what lets `INS-R11` move it when a fourth
arrives), and two windows of one bill each raise their own, the key being the bill and the date the
window is around (`SPD-R19`). *The expected payment is the earlier one*, ordered by day and then by
transaction id, so one set of rows answers in one order whoever reads it (`INS-R08`, `SPD-R36`).
*Only the payments inside the window count*: the survey crosses `BIL-R18`'s two ends as plain dates
because the arithmetic is the bills area's own, and the rule keeps the payments whose day falls
inside them, so a payment outside the window is not one of the two the requirement names. *The
estimate is the amount of the second payment*, in `INS-R18`'s own words and not necessarily the
larger of the two, and it is a `ONE_PAYMENT` estimate rather than a month's — the approved folder's
reading of `007`'s open question 3, which keeps a one-off out of the monthly total. *The confidence
measure is this rule's own reading and is said so*: `INS-R05` names no measure for this rule, so what
is printed is how the second payment stands against the first — the same amount is `HIGH` (a
probable double charge), within ten per cent `MEDIUM`, further `LOW`. The severity is the approved
folder's `ALERT` for a bill paid twice (decision 13).

**RED, then GREEN, then the guards.**

```
slice-7-3d-red:        finished name=slice-7-3d-red exit=0
                       ruff … Found 6 errors (E501, the test's own long lines)
                       pytest … 9 passed — see the fault below: this was not a RED run
slice-7-3d-red2:       finished name=slice-7-3d-red2 exit=2 seconds=10
                       the rule module moved aside so the test failed for the right reason
                       E   ModuleNotFoundError: No module named
                         'spendle.insights.domain.rules.bill_earlier_or_extra'
slice-7-3d-green:      finished name=slice-7-3d-green exit=1   (ruff: unsorted imports)
slice-7-3d-green2:     finished name=slice-7-3d-green2 exit=1  (ruff: 1 long test line)
slice-7-3d-green3:     finished name=slice-7-3d-green3 exit=0 seconds=10
                       ruff … All checks passed!  format … 466 files already formatted
                       mypy --strict … Success: no issues found in 466 source files
                       pytest … 9 passed in 0.03s
slice-7-3d-guards:     finished name=slice-7-3d-guards exit=1 seconds=10
                       the whole insights area, test_layering and test_time — 102 passed in 3.42s,
                       ruff, format and mypy clean
                       exit=1 is the coverage run below and nothing else
```

**The coverage run, quoted.** `INS-S20` is gone from it:

```
scenario coverage: 007-insights.md: INS-S09 has no test named after it
scenario coverage: 007-insights.md: INS-S13 has no test named after it
scenario coverage: 007-insights.md: INS-S21 has no test named after it
… INS-S22, INS-S23, INS-S24, INS-S25 to INS-S34 …
```

**The fault that matters here is one of order, and it is not the prose.** For the first time in this
phase I wrote the rule module *before* running the test, so `slice-7-3d-red` reported "9 passed" and
was not a RED run at all. The protocol's first step had been skipped, and a slice cannot claim a
red-green record it did not take. Rather than describe the earlier runs as if they had been the
record, the RED was taken again honestly: the module was moved to `/tmp`, the test was run and failed
in the way it should (`ModuleNotFoundError: No module named
'spendle.insights.domain.rules.bill_earlier_or_extra'`, exit=2, `slice-7-3d-red2`), and the module was
put back byte for byte before the green run. The lesson is written here because it is the rule's own
subject: a test that has never failed has not been shown to test anything, and the order is what
makes that true.

The smaller faults are the familiar ones: six long lines in the new test, one long line left after
the first fix, and an unsorted import block (`Sentence` after `Severity`), each caught by a run quoted
above as the non-green run it was.

**What is not here yet.** The two remaining rules of 7.3 are `NEW_REPEATING_CHARGE` (`INS-S21`,
`S22`) and `BANK_FEES` (`INS-S23`, `S24`); and the standing gap is unchanged — no answered survey, no
port and no use case, so the four rules written so far read records a real read does not yet build.
The read that gathers a `Survey` is 7.3's last slice and its largest: it is now the consumer of five
record types — bills, prices, payments, categories and windows — each of which was added by the rule
that needed it.

### Phase 7, slice 7.3 fifth — `NEW_REPEATING_CHARGE`, and who has answered a proposal

**What was built.** `spendle.insights.domain.rules.new_repeating_charge` is `INS-R19`. The survey grew
`CandidateRow` (the group's merchant, its most recent amount, how many times a year its cadence falls
due, the day it was detected, whether a bill came from it, and its own rows) and `Survey.read_on`, the
day a run reads — the first fact in the survey that is about the run rather than about a row. A third
module joined the two rules: `rules/wording.py`, holding the counts and the month names a sentence
needs, which `BILL_EARLIER_OR_EXTRA`'s private helper was replaced by this slice.

**Five decisions.** *The charge has to be new*: 60 days back from `Survey.read_on`, the sixtieth day
in. *Nobody may have answered it*, and the two answers are different shapes in the data — a dismissal
*removes* the proposal (`BIL-R12`), so there is no row to read, while a confirmation *keeps* it and
puts the candidate on the bill it made (`BIL-R11`), so that half crosses as `is_confirmed` and is
checked in the rule. *The estimate is the candidate's monthly amount*, scaled from its own amount and
its cadence by `the_monthly_amount` and positive as a saving. *The evidence is the group's rows* in
day-and-id order (`INS-R08`), and a proposal with no rows is no finding rather than one `INS-R02`
would have the engine refuse. *The confidence is the folder's drawn measure* — "four occurrences, all
one amount" beside its `MEDIUM` (question 2, approved 2026-12-03) — read as the rows the group has
shown and whether they are all one amount: six or more of one amount `HIGH`, one amount `MEDIUM`,
amounts that moved about `LOW`. Severity is the folder's `WARNING` (decision 13).

**A "now" crosses in the survey, and a survey without one refuses.** `INS-R19` counts days back from
today and every other rule is a function of its rows alone, so the run's day is read once into
`Survey.read_on` and the rule raises `ValueError` when it is absent, which the engine records as that
rule's failure (`INS-R10`) rather than letting a missing day read as nothing found. `read_on` carries
a default of `None` so that the five test files that read surveys for other rules did not have to
change; the cost is that the default is a shape only that one rule can be given, and the rule says so.

**RED, then GREEN, then the guards.** This slice took its RED in the right order, before any
implementation was written.

```
slice-7-3e-red:        finished name=slice-7-3e-red exit=2 seconds=10
                       E   ModuleNotFoundError: No module named
                         'spendle.insights.domain.rules.new_repeating_charge'
slice-7-3e-green:      finished name=slice-7-3e-green exit=1
                       11 ruff faults: 8 long prose lines (E501), PT011 on a broad
                       pytest.raises, RUF005 on a tuple concatenation
slice-7-3e-green2:     finished name=slice-7-3e-green2 exit=1
                       2 files would be reformatted (reflow's own blank lines)
slice-7-3e-green3:     finished name=slice-7-3e-green3 exit=0 seconds=10
                       ruff … All checks passed!  format … 469 files already formatted
                       mypy --strict … Success: no issues found in 469 source files
                       pytest … 20 passed in 0.04s   (11 new + 9 of BILL_EARLIER_OR_EXTRA)
slice-7-3e-guards:     finished name=slice-7-3e-guards exit=1 seconds=10
                       the whole insights area, test_layering and test_time — 113 passed in
                       3.42s, ruff/format/mypy clean; exit=1 is the coverage run and nothing else
```

**One helper was shared, and one rule's wording changed with it.** `BILL_EARLIER_OR_EXTRA` had a
private `_in_words` answering "twice" for two; `wording.py` now holds both the cardinal counts ("four
occurrences") and the adverbial ones ("twice", "four times"), so the two rules agree on how a sentence
counts. Its own nine tests still pass unchanged; its sentence is the same string it was.

**`INS-S22` is only half-covered by the rule's own test, and this is said out loud.** The rule-level
test named after `INS-S22` is the confirmed half (a bill came from the proposal). The dismissed half
cannot be a rule test at all, because a dismissal leaves no candidate row to hand a rule; it belongs
to the read's own test in 7.3's last slice, where a dismissal is a real row in a real table. If that
half is not tested there, `INS-S22` is not covered, and the read's slice owns saying so.

**What is not here yet.** One rule of 7.3 is left, `BANK_FEES` (`INS-S23`, `S24`), and then the slice
that gathers a `Survey` — now the consumer of eight record types and of the run's own day.

### Phase 7, slice 7.3 sixth — `BANK_FEES`, and the six rules of `INS-R06` complete

**What was built.** `spendle.insights.domain.rules.bank_fees` is `INS-R20`, and the survey grew
`FeeRow`: the category's own id, its current name, and the charges read over the window. That is the
sixth and last rule of `007` section 3.3, so `spendle.insights.domain.rules` now holds one module per
rule `INS-R06` names, plus the `wording.py` two of them share.

**Five decisions.** *The rule is tracked by an id, not a name*: `CAT-R03` makes every category name
renameable, so the key is built from the id and the name is read only to name the category in a
sentence — a rename keeps the insight and changes the sentence. *A deleted category is not a rule that
looks and finds nothing*: `Survey.fees` is nothing at all then, so `INS-R20`'s silence needs no
condition to test and none to get wrong. *The 90 days are a quarter*, so a month is a twelfth of four
of them — `the_monthly_amount` with a count of four, the rounding `SPD-R02` gives a quarterly bill,
which is what makes `INS-S23`'s 9000 over 90 days read as 3000 a month. *The severity is the
requirement's, and its one open step is this slice's reading*: `INS-R20` names `INFO` up to 5000 minor
units a month and nothing above it, so the rule answers `WARNING`, the one step up — a spec amendment
naming `ALERT` instead is one line in `_the_severity_of`. *The confidence is the folder's drawn
measure* — "three months of one fee, under $50.00 a month" beside its `HIGH` (question 2, approved
2026-12-03) — read as the months the fees reach and whether they are all one amount: both `HIGH`,
either alone `MEDIUM`, neither `LOW`.

**What the rule answers for the folder's own household**, printed from the code:

```
BANK_FEES INFO HIGH
Fees & charges has cost $90.00 over 90 days — $30.00 a month in fees.
three months of one fee, under $50.00 a month
$30.00 a month, an estimate
BANK_FEES:category-fees
```

**One word of the folder's sentence is not reproduced, and why.** Its card reads "…$30.00 a month in
maintenance fees"; this sentence reads "…a month in fees". "Maintenance" is a fact of that
household's merchant text and of nothing in the rule's own rows in a form a sentence can carry —
`INS-R03` lets a sentence print only its own evidence's figures, and a rule that pasted a merchant's
words lowercased into prose would be writing a sentence out of a vocabulary it does not have. The
category's name is what a sentence calls the category, and the charges are fees.

**RED, then GREEN, then the guards.** The RED came first, before any implementation was written.

```
slice-7-3f-red:        finished name=slice-7-3f-red exit=2 seconds=10
                       E   ModuleNotFoundError: No module named 'spendle.insights.domain.rules.bank_fees'
slice-7-3f-green:      finished name=slice-7-3f-green exit=1
                       19 ruff faults, all E501 on prose lines
slice-7-3f-green2:     finished name=slice-7-3f-green2 exit=1
                       ruff and format clean; mypy: bank_fees.py:42 error: Module
                       "spendle.insights.domain.insight" has no attribute "the_count_in_words"
                       — the shared helper imported from the wrong module
slice-7-3f-green3:     finished name=slice-7-3f-green3 exit=0 seconds=10
                       ruff … All checks passed!  format … 471 files already formatted
                       mypy --strict … Success: no issues found in 471 source files
                       pytest … 10 passed in 0.03s
slice-7-3f-guards:     finished name=slice-7-3f-guards exit=1 seconds=10
                       the whole insights area, test_layering and test_time — 123 passed in
                       3.36s, ruff/format/mypy clean; exit=1 is the coverage run and nothing else
slice-7-3f-guards2:    finished name=slice-7-3f-guards2 exit=1
                       the rules package docstring written to say the six are complete had two
                       E501 lines of its own (__init__.py:15, :16)
slice-7-3f-guards3:    finished name=slice-7-3f-guards3 exit=0 seconds=10
                       ruff … All checks passed!  format … 471 files already formatted
                       mypy --strict … Success: no issues found in 471 source files
                       pytest … 123 passed in 3.52s
```

**The coverage run after this slice.** `INS-S23` is gone from it; thirteen scenarios of `007` remain
unnamed, and each one's home is known:

```
INS-S09, INS-S13  the first is 7.4's own shopping-list item, the second the household's
                  own; both 7.4
INS-S24 (R21)     the read's exclusions — a candidate whose rows are marked "leave out
                  of reports" and a bill whose only occurrence is skipped — so its home
                  is the read's test in 7.3's last slice, where such rows are real rows
                  in real tables, the same shape as INS-S22's dismissed half
INS-S25 to S34    the four-way state filter, the list's order, its paging and its
                  totals, all 7.4
```

**Where the whole of 7.3 stands: six rules, and no engine that has ever run them for real.** The six
rules of `007` section 3.3 are written — 80 unit tests under `tests/unit/insights`, 64 of them across
the six rules' own files and 16 over the engine — and every one of them reads records that no read yet
builds: `run_the_rules` and `the_engine_run` are in place from 7.1, the three tables from 7.2, and the
survey's eight record types were each added by the rule that needed them. What is left in 7.3 is the
one slice that makes any of it real: the read that answers a `Survey` out of the household's own
tables — the exclusions `INS-R21` names included — the `Insights` port, and the four triggers of
`INS-R09` that run the engine after a sync.

### Phase 7, slice 7.3 seventh — the amendment `INS-R20`'s read needs: `CAT-R37` and revision `0016`

**The question, and the answer.** `INS-R20` reads spending in "the "Fees" category that setup created
(`CAT-R03`), tracked by that category's id so renaming it keeps the rule working", and this slice found
that nothing recorded which id setup made as "Fees": the fourteen rows are ordinary, their ids are
minted from the clock, and setup's own audit record names only the household name and the time zone.
Four places might have held it and none did — `categories` has no marker column, the ids are random,
setup's act records no ids, and the bills area's precedent (`SqlIncomeCategories`) finds its categories
by a *column* rather than a name. Slice 7.3 therefore stopped and put the choice to the user, who chose
the amendment: a marker setup writes, over the cheaper name lookup (which a rename breaks — the one
thing `INS-R20` asks be safe) and over inferring the set from the household's creation instant (a
coincidence of timestamps rather than a column).

**What was built.** `docs/amendments/004-the-name-setup-recorded.md` is the proposal as approved, and
`specs/004-categories.md` now carries it: **`CAT-R37`** — a category setup creates records the name
`CAT-R03` gave it, which a rename does not move, and every other category records nothing — and
**`CAT-S31`**. Revision `0016_the_name_setup_recorded` adds `categories.default_name`, a check that it
is a name when it is there, and the partial unique index `uq_categories_the_name_setup_recorded` over
`(household_id, default_name)` where it is not null. `SqlStartingCategories` writes it and nothing else
does; `tests/integration/categories/test_schema.py` holds its shape and its key the way `CAT-R36` is
held; and `spendle.categories.adapters.defaults.SqlSetupCategories.find_by_default_name` is the read
the insights area will be handed, answering `(the id, the name it has now)` as two plain strings,
because a record of the categories area's own would be a type the insights area may not name.

**RED, then GREEN, then the gate.**

```
slice-7-3g-red:        finished name=slice-7-3g-red exit=0 … but the log beside it shows the
                       collection error; my `| tail -20` made the status file's code tail's, so
                       the RED was taken again rather than quoted from a masked run
slice-7-3g-red2:       finished name=slice-7-3g-red2 exit=2 seconds=10
                       E   ModuleNotFoundError: No module named 'spendle.categories.adapters.defaults'
slice-7-3g-green:      finished name=slice-7-3g-green exit=0 … the same masking fault again: ruff
                       had found 1 E501, and the chained `check-scenarios.sh` decided the code
                       (it reported "264 scenario tests, every spec covered", so `CAT-S31` is named)
slice-7-3g-green2:     finished name=slice-7-3g-green2 exit=1   (format: one file to reformat)
slice-7-3g-green3:     finished name=slice-7-3g-green3 exit=1   (the reformat run's own chain)
slice-7-3g-green4:     finished name=slice-7-3g-green4 exit=1   1 failed, 13 passed, 3 errors —
                       see the two faults below
slice-7-3g-green5:     finished name=slice-7-3g-green5 exit=1   (imports unsorted)
slice-7-3g-green6:     finished name=slice-7-3g-green6 exit=1   (the same import, duplicated)
slice-7-3g-green7:     finished name=slice-7-3g-green7 exit=1   34 failed, 29 passed, 17 errors —
                       the check rejected ordinary names; see the escaping fault below
slice-7-3g-green8:     finished name=slice-7-3g-green8 exit=1   1 failed, 79 passed — the test called
                       setup twice
slice-7-3g-green9:     finished name=slice-7-3g-green9 exit=0 seconds=40
                       ruff … All checks passed!  format … 489 files already formatted
                       mypy --strict … Success: no issues found in 489 source files
                       pytest … 80 passed in 27.62s   (the whole categories integration suite)
slice-7-3g-gate:       finished name=slice-7-3g-gate exit=1     (one E501 in the new migration)
slice-7-3g-gate2:      finished name=slice-7-3g-gate2 exit=1    1 failed, 1240 passed, 75 errors
slice-7-3g-gate3:      finished name=slice-7-3g-gate3 exit=1    (three unsorted import blocks)
slice-7-3g-gate4:      finished name=slice-7-3g-gate4 exit=1    lint, format, mypy clean; pytest
                       1316 passed in 56.26s; vitest 40 files, 234 tests passed; compose config
                       quiet; the coverage step failed because a bare `scripts/check.sh` requires
                       every spec, which is Phase 10's end state
slice-7-3g-gate5:      finished name=slice-7-3g-gate5 exit=1    the phase gate as it should be run,
                       `scripts/check.sh --only INS CAT`: ruff, format and mypy clean; pytest 1316
                       passed in 56.26s; the ops tests; tsc; vitest 40 files / 234 tests; compose
                       config quiet; and the coverage step naming INS-S09, INS-S13, INS-S24 and
                       INS-S25 to INS-S34 — every one of them a later slice's, so mid-phase this
                       step cannot pass and this slice does not pretend it does
```

**Three faults, two of them older than this slice.**

- **`0015`'s keys had broken the identity area's truncate helper since slice 7.2.** The insights
  tables point at `households`, and `tests/support/identity.py` plus three identity integration files
  truncate every table without `CASCADE`, which PostgreSQL refuses; that is 75 errors the moment any
  test using that helper runs. Neither slice 7.1 nor 7.2 ran the identity area's tests, so nothing
  said so until this slice ran the phase gate. Fixed in four places — the support helper and
  `test_setup.py`, `test_schema.py` and `test_sign_in.py` — and it is the reason this slice ran the
  *whole* battery rather than a slice gate.
- **A scenario count pin had to move with the amendment.** `tests/unit/test_scripts.py` fixes each
  spec's scenario count so a lost scenario is caught the day it is lost; `CAT-S31` makes it 31 and the
  total 354. Changed deliberately, with the amendment named in the comment.
- **My own migration was over-escaped.** A `WHITESPACE` written with four backslashes in the source
  reaches PostgreSQL as literal backslashes, so the check trimmed `n`, `r`, `f` and `t` off names and
  refused "Transportation" — 34 failed and 17 errors in the categories suite. The fix was to write it
  exactly as `0011` and `tables.py` do. The metadata's copy was right and the migration's was wrong,
  which is precisely the drift the column and behaviour tests exist to catch.

**One test's assertion changed on purpose, and it is said out loud.**
`test_CAT_R01_a_category_row_holds_exactly_the_facts_the_requirement_names` enumerates the columns of
`categories`; the approved amendment adds one, so the assertion gains `default_name` and states that a
member-made row records nothing. No assertion was weakened, and no other test's expectation moved
except the two counts the amendment moves.

**What is left of 7.3.** The read itself: answering a `Survey` out of the household's own tables —
bills, prices, payments, categories, windows, candidates, the fees row through this new read, the run's
own day, and the exclusions `INS-R21` names — then the `Insights` port and the four `INS-R09` triggers.
`INS-S24` lands there, with `INS-S22`'s dismissed half.

### Phase 7, slice 7.3 eighth — the read's accounts crossing: `INS-R17`, `INS-R21`

**Why the read is being built crossing by crossing.** The survey is built from six other areas' rows —
the accounts area's transactions, the bills area's bills, prices, occurrences, windows and candidates,
the categories area's fees-category record, and the household's own day — so `INS-R07`'s read is seven
crossings, each an insights port declared in `spendle.insights.application.ports` and satisfied by an
adapter in the area that owns the rows (`PLAN.md` section 3, and the arrangement `SqlIncomeCategories`
and the forecast's four ports already use). Each one is verifiable on its own against the real
database, so each is its own slice and this is the first.

**What was built.** `spendle.shared.domain.categorisation.SiftedTransaction` — the row the categories
area's own totals are made of (`CountedTransaction`) with the three facts a finding needs: its id, the
day it was posted and its description, plus its category and its split parts. The accounts area's use
case `spendle.accounts.application.insights.ReadSiftedTransactions` reads them over a span of two days
through its own repository, and `spendle.accounts.adapters.insights.SiftedTransactionsForTheInsights`
is the adapter the composition root will hand the insights read. Three small additions went in beside
it: `Transactions.live_rows_between` on the accounts port (the adapter already had the method),
`Splits.all_for_many` with its implementation and its own order, and `SiftedTransaction` itself.

**Three decisions.** *Which rows count is read where the rule lives*: `INS-R21`'s three exclusions are
`ACC-R20`, `ACC-R23` and `ACC-R28`, so the use case filters with `counted_in_figures` — the one reading
the month's figures are made of — rather than writing a second clause in SQL, and a rule receives rows
it may count with nothing left to decide. *The span is the caller's*: `INS-R17` reads this month up to
a day and three complete months read the 1st to the same day, each capped at its own length, so what
crosses is rows between two days, either end in, and the slicing stays `007`'s. *A split row's parts
come with it*, because a split row carries no category of its own (`ACC-R33`) and `INS-R17` counts a
part in the category the part names — carried as the categories area's own `CountedPart`, so the two
areas name one shape for a part.

**RED, then GREEN, then the guards.**

```
slice-7-3h-red:        finished name=slice-7-3h-red exit=2 seconds=10
                       the two new accounts modules moved aside so the test failed for the right
                       reason: ModuleNotFoundError: No module named
                       'spendle.accounts.application.insights'
slice-7-3h-green:      finished name=slice-7-3h-green exit=1    (30 ruff E501s on prose)
slice-7-3h-green2:     finished name=slice-7-3h-green2 exit=1   (8 more, in the shared record)
slice-7-3h-green3:     finished name=slice-7-3h-green3 exit=1   (1 in SqlSplits)
slice-7-3h-green4:     finished name=slice-7-3h-green4 exit=1   mypy: three real faults — the port
                       lacked live_rows_between, SqlRuleCategories is in adapters.choosing and not
                       adapters.rules, and the categories table is not the accounts area's
slice-7-3h-green5:     finished name=slice-7-3h-green5 exit=1   (a missing `date` import)
slice-7-3h-green6:     finished name=slice-7-3h-green6 exit=0 seconds=10
                       ruff … All checks passed!  format … 476 files already formatted
                       mypy --strict … Success: no issues found in 476 source files
                       pytest … 7 passed in 0.75s
slice-7-3h-guards:     finished name=slice-7-3h-guards exit=0 seconds=90
                       the insights and accounts integration suites, test_layering and test_time —
                       173 passed in 79.00s, ruff, format and mypy clean
```

**The order fault happened again, and it was resolved the same way.** The use case and the adapter were
written before the test — I was reading the accounts area's API shapes while designing them — so the
RED was not the first run. Rather than describe the implementation runs as if they were the record, the
two new accounts modules were moved to `/tmp`, the test was run and failed with the missing module
(`exit=2`), and the modules were put back byte for byte before the green run. That is twice in two
slices; the fix is to write the test's imports and helpers against the *intended* names before opening
the area I am crossing into, which is what the next crossing will do.

### Phase 7, slice 7.3 ninth — the read's bills crossing, begun: `INS-R07`, `INS-R15`, `INS-R21`

**Bills and their prices, which are the first of this area's five kinds of row.** The survey holds
eight record types and five of them are bills rows — a bill, a price it moved to, the dates it falls
due on with the payments inside them, and the proposals nobody has answered — so the bills crossing is
the largest of the read's seven, and it is being taken in parts: this part answers the bills and their
price history, which `PRICE_INCREASED` and `DUPLICATE_SUBSCRIPTION` are the two rules to read.

**What was built.** `spendle.shared.domain.billing` — `BillAsRead` (the description, the expected
amount, and the three facts about cadence, kind and state), `PriceAsRecorded` (the two amounts, the
day, the transaction, whether a member accepted it, and the merchant of the paying row) and
`BillsAsRead`, the one answer a read gives of both. The bills area's use case
`spendle.bills.application.insights.ReadTheBillsForTheInsights` reads them through its own
repositories, `spendle.bills.adapters.insights.BillsForTheInsights` is the adapter the composition root
will hand the insights read, and the port is `spendle.insights.application.ports.BillsReader`. Beside
them: `TIMES_A_YEAR` and `times_a_year_of` in `spendle.bills.domain.detection`, which is where the
cadence vocabulary lives.

**Four decisions.** *No cadence and no kind crosses*: `BIL-R02` names five cadences, `BIL-R10` two
kinds and `BIL-R21` three states, and `007` names none of them, so a bill arrives as a count of a
year, a yes-or-no about the kind and a yes-or-no about the state — converted once, in the use case,
which is the one place the two vocabularies meet (`times_a_year_of` is the calendar's own counts, 52,
26, 12, 4 and 1, so two runs cannot report different monthly amounts for one weekly bill). *A paused
bill is left out, with the prices of it*: `INS-R21` excludes it from all six rules and `BIL-R21` owns
the state, so a rule has nothing left to decide — while a price of a bill the answer does not hold is
a row no rule could name. A `DISMISSED` bill is *not* left out: nothing in `005` moves a bill to that
state, and the rules that refuse an unconfirmed bill do so from `is_confirmed`. *The merchant is read
from the adapter detection reads the same rows through* (`spendle.accounts.adapters.recurring`), so
`ACC-R24`'s normalization has one implementation and this module holds no second copy of it; a paying
row deleted after the entry was recorded (`ACC-R20`) leaves the entry with nothing to be called, which
is a fact about the evidence rather than a failure. *Bills and prices arrive as one answer*, because a
read that fetched them apart could answer with a price for a bill it left out.

**RED, then GREEN, then the guards.**

```
slice-7-3i-red:       finished name=slice-7-3i-red exit=1   the formatter, before pytest ran: the
                      reflow left a stray blank line (three where two belong)
slice-7-3i-red2:      finished name=slice-7-3i-red2 exit=1  mypy --strict: the test imports two
                      modules that do not exist yet —
                      "spendle.bills.application.insights" and "spendle.shared.domain.billing"
                      (Skipping analyzing … missing library stubs or py.typed marker), 2 errors
slice-7-3i-green:     finished name=slice-7-3i-green exit=1  the formatter again, on one
                      comprehension the reflow had split across three lines
slice-7-3i-green2:    finished name=slice-7-3i-green2 exit=0 seconds=10
                      ruff … All checks passed!  format … 480 files already formatted
                      mypy --strict … Success: no issues found in 480 source files
                      pytest … 7 passed in 0.76s
slice-7-3i-guards:    finished name=slice-7-3i-guards exit=0 seconds=40
                      the bills and insights integration and unit suites, test_layering and
                      test_time — 288 passed in 26.31s, ruff, format and mypy clean
```

**The order fault did not happen this time.** The test was written first, against names that did not
exist yet, so the RED was the first run and it failed for the right reason — the two missing modules,
named by `mypy --strict` because the slice gate checks types before it runs the tests. That is the
first time in four slices, and it is the discipline the note after the eighth slice asked for.

### Phase 7, slice 7.3 tenth — the read's due dates: `INS-R07`, `INS-R18`, `INS-R21`

**The dates, which are the third of the bills area's five kinds of row.** `BILL_EARLIER_OR_EXTRA` is
the one rule that reads them, and it counts two payments of one bill inside a single `BIL-R18` window
— so what has to cross is each date, the two ends of its window and every payment of that bill inside
them.

**What was built.** `spendle.shared.domain.billing` grew `PaymentAsRead` (the amount and day of the
paying row, and the merchant `ACC-R24` gives it) and `DueDateAsRead` (the bill, its description, the
date, the window's two ends and the payments inside), and `BillsAsRead.due_dates` carries them
beside the bills and the prices. The read itself is `_the_due_dates_of` in
`spendle.bills.application.insights`, and five tests were added to
`tests/integration/bills/test_insights.py`, which now holds 12.

**Four decisions.** *The window is not re-derived*: `BIL-R18`'s arithmetic is `the_window_of` in the
bills area, so the two ends cross as plain dates and `007` holds no second copy of the seven days
(and no second copy of the two the fast cadences get, which one of the tests pins). *A skipped date is
left out*: `INS-R21` excludes it and `BIL-R30` is the member's own answer about that row, the same
reading the paused bill gets one level up. *Every payment of the bill inside the window is attached,
not only the one the date names*: `INS-R18` counts two payments in one window, and a read that
attached just the named one would leave the rule with a single payment to see — the test that proves
it uses a weekly bill whose first window holds two. *A payment outside the window is not attached*: a
member may tie a payment to a date by hand (`BIL-R26`) and a hand link can sit outside the window the
rule reads, so the read attaches what falls inside and the rule counts what it is given.

**The order fault did not happen again.** The five tests were written first, against a `BillsAsRead`
with no `due_dates` at all, so the RED was the first real run:

```
slice-7-3j-red:      finished name=slice-7-3j-red exit=1    ruff, on a 100-character docstring line
                     of the new test — before mypy ran, so not yet the right reason
slice-7-3j-red2:     finished name=slice-7-3j-red2 exit=1   mypy --strict: 9 errors, every one of
                     them "\"BillsAsRead\" has no attribute \"due_dates\"" or a name that does not
                     exist yet — the right reason
slice-7-3j-green:    finished name=slice-7-3j-green exit=1  four E501s at 101 characters: the
                     formatter's limit is 100, not 99, and my reflow helper wraps at 99
slice-7-3j-green2:   finished name=slice-7-3j-green2 exit=1  mypy: index type "str | None" for a
                     mapping keyed by str — a membership test mypy cannot narrow through
slice-7-3j-green3:   finished name=slice-7-3j-green3 exit=0 seconds=10
                     ruff … All checks passed!  format … 480 files already formatted
                     mypy --strict … Success: no issues found in 480 source files
                     pytest … 12 passed in 0.98s
slice-7-3j-guards:   finished name=slice-7-3j-guards exit=0 seconds=40
                     bills + insights integration and unit suites, test_layering, test_time —
                     293 passed in 26.46s, ruff, format and mypy clean
slice-7-3j-guards3:  finished name=slice-7-3j-guards3 exit=0 seconds=40
                     the same set, after `detection.py` was rebuilt as its old self plus the one
                     addition — the reflow step had re-wrapped 50 lines of prose it had no business
                     touching, so the churn was removed and the whole battery run again:
                     293 passed in 26.39s, ruff, format and mypy clean
```

### Phase 7, slice 7.3 eleventh — the read's candidates: `INS-R19`, `INS-S22`

**The proposals, which finish the bills crossing.** `NEW_REPEATING_CHARGE` is the rule that reads
them: a candidate detected in the last 60 days that nobody has confirmed or dismissed, so what has to
cross is each proposal, the rows `BIL-R01` grouped under it, and the day the first run saw it.

**What was built.** `spendle.shared.domain.billing` grew `SpendingAsRead` (a group row: its id, the
merchant the group is named by, the day and the amount) and `CandidateAsRead` (the merchant, the
group's most recent amount, `times_a_year`, `detected_on`, `is_confirmed` and the group's rows), and
`BillsAsRead.candidates` carries them beside the bills, prices and dates. The read gained three small
pieces: `_answered` (a confirmation is the bill `BIL-R11` made from the candidate, read through this
area's own lookup), `_the_group_of` (the candidate's merchant and account, filtered by
`takes_part_in_detection`, so the evidence is the rows detection found the candidate among), and
`_as_a_group_row`. The port and the adapter gained the household's `zone`, because a detection
instant has to cross as a day.

**Four decisions.** *An instant crosses as a day in the household's own zone* (`SPD-R05`): `INS-R19`
counts 60 days back from a day, so `detected_on` is `to_local(first_seen_at, zone).date()` — a test
pins both answers, New York's day and UTC's, for a run at 03:00 UTC. The zone is the caller's, because
the household is the identity area's row. *A confirmation is read from the bill it made*: `BIL-R11`
creates a bill naming the candidate rather than removing the proposal, so `is_confirmed` is that
bill's own existence. *A group row is a row detection would group*: `takes_part_in_detection` is
applied as detection applies it, so a transfer's end or a row marked "leave out of reports"
(`BIL-R08`) is not evidence a finding is built on. *A dismissed candidate is simply absent*: `BIL-R12`
removes the proposal, so `INS-S22`'s dismissed half is a row that is not there — named by a test, and
nothing for the read to flag.

**The order fault happened again — and the first RED was not even a valid one.** The tests were
written first, but not run before the implementation; then the RED taken in arrears reported three
`F821 Undefined name` errors which *would have fired with the implementation present too*, because the
test's own import list was missing the two new names. So it failed for the wrong reason twice over:
wrong order, and a wrong reason. The RED was taken again, properly, with the test's imports fixed and
the implementation moved aside and the committed versions restored in its place:

```
slice-7-3k-red:     finished name=slice-7-3k-red exit=1   not valid: three F821s for the two new
                    names, which the test's own missing import caused
slice-7-3k-red2:    finished name=slice-7-3k-red2 exit=1  still not valid, same three F821s
slice-7-3k-red3:    finished name=slice-7-3k-red3 exit=1  the right reason: the implementation
                    reverted to the tenth slice, "Module \"spendle.shared.domain.billing\" has no
                    attribute \"CandidateAsRead\"" and \"SpendingAsRead\", "Unexpected keyword
                    argument \"zone\"", and nine "\"BillsAsRead\" has no attribute \"candidates\""
slice-7-3k-green:   exit=1  seven E501s in the new tests
slice-7-3k-green2:  exit=1  the test still lacked the two imports the RED had revealed
slice-7-3k-green3:  exit=1  three E501s at 101 characters in the new prose
slice-7-3k-green4:  exit=1  one more E501
slice-7-3k-green5:  exit=1  mypy: an async-generator comprehension, because one field is awaited —
                    the loop is written out instead
slice-7-3k-green6:  finished name=slice-7-3k-green6 exit=0 seconds=10
                    ruff … All checks passed!  format … 480 files already formatted
                    mypy --strict … Success: no issues found in 480 source files
                    pytest … 19 passed in 1.28s
slice-7-3k-guards:  finished name=slice-7-3k-guards exit=0 seconds=40
                    bills + insights integration and unit suites, test_layering, test_time —
                    300 passed in 27.16s, ruff, format and mypy clean
```

### Phase 7, slice 7.3 twelfth — the fees category crossing: `INS-R20`, `CAT-R37`

**A slice with no production code, said plainly.** `TheFeesCategory` was declared and
`spendle.categories.adapters.defaults.SqlSetupCategories` written in the earlier work of 7.3, and its
rename case was already proven through the real API in
`tests/integration/categories/test_setup_categories.py`. What was left of this crossing was the rest of
what `INS-R20` rests on, and that is a test file:
`backend/tests/integration/insights/test_fees_category.py`, five tests against the real schema and the
real adapter, with no fake standing in for either.

**What the five prove.** The answer crosses as `(the id, the name it has now)`; a rename (`CAT-R02`)
keeps the id and changes the name; a deleted category (`CAT-R08`) answers nothing, which *is*
`INS-R20`'s "the rule SHALL stay silent" — there is no flag for a rule to read; the lookup is by the
name **setup recorded** (`CAT-R37`) and not by the name the row has now, proven by renaming the setup
category to "Bank charges" and then creating a new category *named* "Fees", where the wrong answer is a
plausible pair of strings rather than a failure; and the household is part of the query (`CAT-R11`).

**These tests could not be given an ordinary RED, so their teeth were shown by mutation instead.** The
code under test was written first, in an earlier slice, so the first run was green — `5 passed`, exit=0,
`slice-7-3l-first7`. A green first run proves less than a seen failure, so the adapter was broken twice
and the tests watched to fail, each time with the read restored afterwards:

```
slice-7-3l-mutation-a:  finished name=slice-7-3l-mutation-a exit=1  the lookup made to match the
                        current name (`c.name`) instead of the recorded one (`c.default_name`):
                        2 failed, 3 passed — exactly the two recorded-name tests
slice-7-3l-mutation-b:  finished name=slice-7-3l-mutation-b exit=1  the household filter dropped:
                        1 failed, 4 passed — exactly the household test
slice-7-3l-final:       finished name=slice-7-3l-final exit=0 seconds=10
                        ruff … All checks passed!  format … 480 files already formatted
                        mypy --strict … Success: no issues found in 480 source files
                        pytest … 16 passed in 1.51s
                        (the new file, test_setup_categories.py and test_layering.py)
% after the mutations: `git diff` on `categories/adapters/defaults.py` empty, so the adapter is back
% exactly as it was
```

### Phase 7, slice 7.3 thirteenth — the run's own household: `INS-R07`, `SPD-R05`

**Who a run is for.** Every other crossing is asked for *one household*, and until now nothing said
which: `INS-R07` has the engine compute the rules over "the household's stored data", `IDN-R01` makes
the household the one row an instance may hold, and `SPD-R05` makes its days the household's own. So
the last crossing carries `(the household's id, the zone its days are its own)` — the id so the run
knows which household it reads, the zone so `INS-R19`'s 60 days and `INS-R20`'s 90 are counted back
from a day of that household's rather than from an instant (a run that assumed UTC would show a finding
a day early west of Greenwich).

**What was built.** `spendle.insights.application.ports.TheHouseholdOfTheRun` (a `Protocol` answering
`the_one() -> tuple[str, Zone] | None`, two things both areas already name) and
`spendle.identity.adapters.insights.TheHouseholdForTheInsights`, the small adapter in the area that owns
the row, taking that area's own `Database` exactly as `spendle.accounts.adapters.insights` takes its
area's read. The day itself is *not* this crossing's: `to_local(run instant, zone).date()` belongs to
the read that assembles the survey, where `Survey.read_on` lives.

**An unset-up instance answers nothing.** `IDN-R10` has the application answer with setup rather than
with findings, and a read that invented a household would read another area's rows for one that does
not exist — so `None`, and a test named for it.

**The RED was the first run this time, and it named the missing module.**

```
slice-7-3m-red:     finished name=slice-7-3m-red exit=1  mypy with the port and the adapter absent:
                    "Skipping analyzing \"spendle.identity.adapters.insights\": module is installed,
                    but missing library stubs or py.typed marker" and an `arg-type` on the test's own
                    `starting=` guess, which the test corrected before the implementation
slice-7-3m-green:   finished name=slice-7-3m-green exit=0 seconds=10
                    ruff … All checks passed!  format … 483 files already formatted… mypy --strict …
                    Success: no issues found in 483 source files   pytest … 2 passed in 0.52s
slice-7-3m-guards:  finished name=slice-7-3m-guards exit=0 seconds=40
                    test_layering, the insights suites and the identity suite —
                    175 passed in 31.76s, ruff, format and mypy clean
```

### Phase 7, slice 7.3 fourteenth — the household's categories: `INS-R17`

**The last crossing the assembly waits for.** `INS-R17` measures a category's month against its own
baseline and calls it by name, but the rows that spending is made of are the accounts area's and carry
only a `category_id` (`CAT-R33`). So the insights area gained
`TheCategoriesOfTheHousehold` (`all_of_household(*, household_id) -> tuple[tuple[str, str], ...]`) and
the categories area gained `spendle.categories.adapters.insights.TheCategoriesForTheInsights`, the
small adapter over its own `Database`, mirroring `spendle.accounts.adapters.insights`.

**Four decisions.** *Two plain strings cross* — the id a finding is keyed by and the name a sentence
reads — so nothing hands the insights area a record of the categories area's domain. *The household's
whole list crosses*, not only the categories that turn out to have spending, because which categories
have rows is the accounts area's answer about its own rows. *A rename needs no special answer*: the
pairs are read when a run runs. *A deleted category is not a pair* (`CAT-R08`): what the rows that
carried it then say is the accounts area's accounting, and this read's part is that a deleted category
is no longer one the household holds.

**A third order fault, of a smaller kind: the RED took three runs, all of them lint.** The test was
written first, correctly this time, but `slice-7-3n-red` and `red`/`red2` failed on E501s in my own new
prose (lines landing at 101 characters) before mypy ever reached the missing module — so the recorded
RED is the third run, `slice-7-3n-red2`, which names what it should:

```
slice-7-3n-red2:    finished name=slice-7-3n-red2 exit=1  "Skipping analyzing
                    \"spendle.categories.adapters.insights\": module is installed, but missing library
                    stubs or py.typed marker", with the port absent too
slice-7-3n-green:   exit=1  eight E501s in the new docstrings — mine, not the code's
slice-7-3n-green2:  finished name=slice-7-3n-green2 exit=0 seconds=10  ruff … All checks passed!
                    format … 484 files already formatted   mypy --strict … Success: no issues found in
                    484 source files   pytest … 4 passed in 0.60s
slice-7-3n-guards:  finished name=slice-7-3n-guards exit=0 seconds=40  test_layering, the insights
                    suites and the categories suite — 127 passed in 32.64s, ruff/format/mypy clean
```

### Phase 7, slice 7.3 fifteenth — the assembly attempted, stopped at a wiring decision

**The assembly was started and not finished, and what I did is recorded rather than hidden.** I wrote
`backend/tests/integration/insights/test_the_survey.py` — a test file for
`spendle.insights.application.survey.ReadTheSurvey` — before writing the read, which is the order this
project asks for. It was wrong in two ways I can name exactly: three of the categories Database's
factory arguments were guessed (`SiftedTransactionsForTheInsights` where `SqlCategorisedRows` belongs,
and so on), and it passed `fees=SqlSetupCategories` to the read as a bare class, which cannot work —
`SqlSetupCategories` is built from a connection, and the read owns no connection.

I deleted the file rather than leave it in the tree. It was untracked, so nothing else referred to it,
and the tree is exactly the state `slice-7-3n-guards` verified — re-verified after the deletion as
`slice-7-3n-stand`: `47 passed in 4.37s`, exit=0, ruff, format and mypy clean.

**The decision the assembly waits on.** How the fees port reaches the read. `INS-R20`'s answer is
`SqlSetupCategories`, built from a connection (`CAT-R37`), and the read opens no connection of its own
because every crossing owns its transaction. So the mechanism has to be the one the bills area already
uses for the income categories: **a database of the asking area's own, which takes the other area's
adapter as a constructor argument and builds it per transaction** — `create_database(url,
fees_categories=SqlSetupCategories)`, whose `repositories()` yields the reader for that transaction's
connection. `TheFeesCategory`'s own docstring already says the composition root hands the read this
adapter "exactly as `SqlIncomeCategories` is handed to the bills and forecast areas", so this is the
arrangement it describes, not a new one. The other four crossings need no database: they are already
answered by adapters built over their own areas' databases.

That is the first task of the next slice, and it is small: `spendle.insights.adapters.database` with
`SqlRepositories`/`SqlDatabase`/`create_database` over a `fees_categories` factory, a `Database` and
`Repositories` protocol in this area's ports, and a test that the reader is the one the connection
makes. The read itself follows immediately: five crossings asked, `read_on` as
`to_local(clock.now(), zone).date()`, the rows turned into the survey's own, the `Insights` port, the
four `INS-R09` triggers, the composition root, and `scripts/check.sh`.

**Built, and verified.** That task is done: `backend/src/spendle/insights/adapters/database.py` (this
area's own database, poolless, taking `fees_categories: Callable[[AsyncConnection], TheFeesCategory]`
and building it per transaction), the `Repositories`/`Database` protocols beside the other ports in
`spendle.insights.application.ports`, and
`backend/tests/integration/insights/test_the_fees_database.py` — two tests over the real migrations,
one that the reader a connection makes answers the household's fees pair and one that another
household's is not loaded.

```
slice-7-3o-red:     finished name=slice-7-3o-red exit=1  the missing module, plus lint on my new test
slice-7-3o-green:   exit=1  eight ruff errors, all mine: E501s in a new docstring and an unused
                    `Database` import
slice-7-3o-green2:  exit=1  SIM117, the nested `async with` statements combined
slice-7-3o-green3:  exit=1  format only — 1 file would be reformatted
slice-7-3o-green4:  finished name=slice-7-3o-green4 exit=0 seconds=10  ruff … All checks passed!
                    format … 487 files already formatted   mypy --strict … Success   pytest … 2 passed
slice-7-3o-guards:  finished name=slice-7-3o-guards exit=0 seconds=40  the insights suites,
                    test_layering and the categories suite — 129 passed in 32.58s, all clean
```

The read may now take this database and ask `repositories.fees_categories` inside its own transaction.
What remains is unchanged from the paragraph above, minus that one task.

**What is left: the assembly and the run.** `spendle.insights.application` gains the read that asks all
five crossings (`SiftedTransactionsReader`, `BillsReader`, `TheFeesCategory`, `TheHouseholdOfTheRun`,
`TheCategoriesOfTheHousehold`), computes `read_on` as `to_local(clock.now(), zone).date()`, and turns
their records into the survey's own — the bills, prices, payments and windows as they stand, the
categories grouped by id with their three baseline months (a month with nothing counting as nought, so
the baseline is an average of three), the candidates, and the fees row over the 90 days `BANK_FEES`
recomputes. Then the `Insights` port with its SQL adapter, the four `INS-R09` triggers, the composition
root wiring, and the full `scripts/check.sh` gate.


### Phase 8 mocks — the dashboard, drawn, rendered, and its third panel sent back

Drawn on 2026-12-04 and rendered through the watcher, never by hand:

```
setsid nohup scripts/watched-run.sh p8-mocks -- scripts/render-mocks.sh docs/mocks/phase-08-dashboard > /dev/null 2>&1 &
```

whose verdict in `/tmp/p8-mocks.status` was
`finished name=p8-mocks exit=0 seconds=20 lines=160 bytes=16757`, and whose log holds twenty-one
`Screenshot saved to:` lines: seven pages, each as the page at 1440x900, inside a browser-window frame
and at a phone width. All seven pages were also parsed for well-formedness before the render, and each
reported no unbalanced or mismatched tag.

**Seven faults were found by looking at the PNGs rather than by reading the source**, which is the whole
reason this folder is rendered before it is approved, and which is why it took five renders: the chart
below the fold on the dashboard page; every bill's amount drawn on the left of its name; the past-month
page's month control pushing the tiles and the chart off the page; `states.html`, `empty.html` and
`stale.html` each overflowing by a panel or a line; the chart's legend wrapping onto a second line; two
panel headings wrapping for the same reason; and two literal `**Spend**` and `**Net**` marker pairs that
had found their way into rendered prose. Each fix is recorded in the folder's README under "What the
renders changed".

**Reviewed the same day and approved except for its third panel.** The user's answer to the folder's
first question is a change of intent rather than a drawing fault — the shortfall should align to **pay
periods** rather than full months, and the app should show when spending takes too much out of the bank
before the income arrives. That answer produced the amendment below; the user approved it the same day,
the folder was redrawn and re-rendered, and the next note is where that is recorded.

### Phase 8, the amendment of 2026-12-04 — the pay-period cash flow, landed in `006`, `008` and the plan

**What was decided.** The user's answer to the mock folder's first question was "yes to
recommendations" on `docs/amendments/008-dashboard-pay-period-cash-flow.md`, so its seven
recommendations stand: the pay schedule is **read from the household's own income history** and shown,
never configured, with a correction left to phase 9's settings; the running balance covers **one account
at a time**; "too much out of the bank" is **the line crossing zero**, with no floor, because a floor is
a spending target (`000` section 5, D9); the third panel **replaces** *Potential Savings*; the balance
gets **its own panel and its own axis**; **phase 8 builds it**; and a household with **no regular income
is told so** rather than shown an invented period.

**What was written.**

- `specs/006-forecast.md` — a new **section 3.7** (`FCT-R32` to `R38`) and **section 4.7** (`FCT-S29`
  to `S34`), three definitions (pay schedule, pay period, running balance), the header's amendment line,
  and the "Owns" line extended. R34 now says the month in progress contributes the amount `FCT-R16`
  scales to the days that remain, spread over those days, with `R23`'s leftover rule applied a day at a
  time; R35 says a period in progress is read over the days that remain.
- `specs/008-dashboard.md` — `DSH-R15` and `DSH-R23` **withdrawn in place** with their old words quoted
  and the reason beside them; `DSH-R24` to `R28` added; `DSH-S16` **rewritten** to the new panel (its old
  wording quoted in the note); `DSH-S25` to `S28` added; and `R02`, `R11` and `S12` moved from six panels
  to seven. No scenario was renumbered, which the coverage check's gap rule would have caught.
- `PLAN.md` — **D11** rewritten as the pay-period low point, **D17** made seven routes with their names,
  and **D18** (schedule read, not configured) and **D19** (one account, zero is the signal, no floor)
  added. Phase 8's spec line now reads 28 `DSH` scenarios plus the seven `FCT` ones, the slices were
  renamed (the projection became **8.1**, the routes moved to **8.2**, each later slice with them), and
  section 5's deferral list gained the six `FCT` scenarios pointed at `DSH`.
- Two cross-references that pointed at the withdrawn `DSH-R15` were corrected: phase 6's mock README,
  and `docs/research/discovery.md`, which now carries the 2026-12-04 decision above its 2026-11-28 one.

**Three corrections to my own amendment, said out loud.** The amendment was a proposal, and three of its
figures did not survive being written into the spec: with an anchor of Friday 13 November 2026 read at a
clock of 15 November, the period in progress is **13 to 26 November**, not one opening on the 20th; a low
point **keeps falling after a bill lands**, because the month's spending goes on being spread, so it falls
on the period's last day rather than on the bill's date; and the amount spread is the one `FCT-R16` scales
to the days that remain, **over those days** — so `FCT-S31`'s figures are 23.00 a day over 16 days rather
than a monthly average over a month already part spent. `FCT-S31`, `FCT-S32` and `DSH-S16` carry the
corrected arithmetic, and section 4.7's own note records all three.

**The verification, both runs through the watcher.**

```
setsid nohup scripts/watched-run.sh p8-scen-fct -- scripts/check-scenarios.sh FCT > /dev/null 2>&1 &
setsid nohup scripts/watched-run.sh p8-scen-dsh -- scripts/check-scenarios.sh DSH > /dev/null 2>&1 &
```

`/tmp/p8-scen-fct.status` is `finished name=p8-scen-fct exit=0 seconds=10 lines=8 bytes=580`, whose last
line is:

```
scenario coverage: 277 scenario tests, every spec covered; 6 deferred (FCT-S29 is deferred to DSH;
FCT-S30 is deferred to DSH; FCT-S31 is deferred to DSH; FCT-S32 is deferred to DSH; FCT-S33 is
deferred to DSH; FCT-S34 is deferred to DSH)
```

That run passing is the proof that the new numbering is contiguous in both specs and that the deferral
list points at something real. The second run, `finished name=p8-scen-dsh exit=1 seconds=10 lines=35`,
names exactly **28** scenarios — `DSH-S01` to `DSH-S28`, every one of them — with no numbering gap, no
"named by a test but not defined" and no mention left dangling. That failure is the phase's work list, not
a fault: phase 8 has not started, and the unrestricted `check.sh` is expected to fail on the later phases'
uncovered specs by design.

**The mocks, redrawn and re-rendered.** The amendment predicted three pages would carry the old panel;
five did (`dashboard.html`, `shortfall.html`, `empty.html`, `viewer.html`, `past-month.html`) and a sixth
named it in prose (`stale.html`). All were brought to the new panel: the third tile is *Cash Flow* with its
low point, its period, the next pay day and its account; the running balance is drawn under the chart as
its own panel with its own axis, its own legend entry, its pay-day marks and nought dashed; `viewer.html`
now says seven panels; `stale.html`'s list of what a stale sync touches names the balance line. Five
renders were needed (`p8-mocks2` to `p8-mocks6`) for four faults — the new legend below the fold three
times, the balance chart's axis labels clipped, its text too small to read at the panel's width, and the
leftover "six panels" wording — and the final render is
`finished name=p8-mocks7 exit=0 seconds=30 lines=182 bytes=18517`, twenty-one screenshots, with all seven
pages parsed for well-formedness and every one reporting no unbalanced or mismatched tag.

**Next: slice 8.1 — the pay-period projection — starting from its failing test.** The folder is approved
and redrawn, so the build can begin: the RED run first, for `FCT-S29` to `S34`, recorded here before any
code is written.



### Phase 8, slice 8.1 — the pay-period projection, and its RED run

**The work list is `FCT-S29` to `S34`**, the six scenarios the amendment of 2026-12-04 deferred to
this phase. **RED, recorded before a line of code was written** — the run, quoted from the watcher's
status file and the log it left behind:

```
p8-8.1-red   finished name=p8-8.1-red exit=2 seconds=10 lines=26 bytes=1585
             ModuleNotFoundError: No module named 'spendle.forecast.domain.cashflow'
             ERROR tests/integration/forecast/test_cashflow.py
             !!! Interrupted: 1 error during collection !!!
```

That is the right reason to fail: the module the six tests are about does not exist yet, so nothing
about the answer was asserted. The tests are
`backend/tests/integration/forecast/test_cashflow.py`, over the real database, with the bills made by
the bills area's own acts and the balances the accounts area's own `ACC-R14`/`ACC-R15` arithmetic —
and the support wiring they need is `tests/support/forecast.py`'s new `read_cash_flow`.

**GREEN, and the slice is done.** The six scenarios arrived home, and two unit files cover the
readings they do not reach (`tests/unit/forecast/test_schedule.py`,
`tests/unit/forecast/test_cashflow.py`). The runs, quoted from the watcher's status files:

```
p8-8.1-green13  finished exit=0   ruff clean, 533 files formatted, mypy --strict clean,
                                  "15 passed in 2.41s" — the six scenarios and the nine unit tests
p8-8.1-areas    finished exit=1   1131 passed, 3 failed — all three in tests/unit/test_scripts.py,
                                  and none of them about this slice: see the note below
```

**Two things the wider run found, both older than this slice, both fixed here.** The scenario counts
`tests/unit/test_scripts.py` holds were left at 354 by the amendment of 2026-12-04, which grew the
specs by ten scenarios (FCT 28 to 34, DSH 24 to 28) — the counts are updated and the reason is
written in the test. And the amendment's six deferrals in section 5's list outlived their reason the
moment slice 8.1 named all six, which the coverage check refuses: **the block is empty again**, as
phase 1's four left it. That is a gap in the previous turn's handoff — the amendment changed `/specs`
without running the suite that guards them — and it is recorded rather than quietly repaired.

**What the code is, in one line each.** `spendle.forecast.domain.schedule` reads the anchor and the
cadence off the household's own income rows (`R32`) and lays out the periods (`R33`);
`spendle.forecast.domain.cashflow` carries each account's balance day by day and takes each period's
low point (`R34`, `R35`); `spendle.forecast.application.cashflow.ReadCashFlow` composes them from the
very acts `ReadForecast` already calls, so a panel's line and the Forecast page's figures are one
computation (`R31`); and four crossings are new — the rows a schedule is read from
(`DepositRowsReader`), the income categories that mark one (`IncomeCategoriesReader`, the categories
area), and the balance each line starts from (`StartingBalancesReader`, the accounts area), with
`CommittedOccurrence` grown by the account a bill leaves (`R34`, `R36`).

**The readings this slice took, all four written into
`spendle.forecast.domain.cashflow`'s own docstring and all four covered by the unit tests:** the days
are the ones that remain, so today's movements are not counted twice; an overdue unpaid bill comes
off the first day the line has, because `FCT-R11` counts it in the current month; a month the
schedule holds no income date in carries its projected income forward to the next date the line
covers; and a period that holds no day of the horizon has no low point. Five more are in
`spendle.forecast.domain.schedule`: the group key, which group is the household's, where the anchor
falls, that the five cadences are `BIL-R02`'s written out here rather than imported, and that a
monthly family keeps the largest day its rows show.

**The mocks are unchanged by this slice.** The third panel and the running-balance panel of
`docs/mocks/phase-08-dashboard/` were drawn from the amendment, and the figures this slice computes
are the ones they draw: the *shape* is `DSH-R24` to `R28`'s, which is slice 8.5's work. One figure
in the folder does not come out of this arithmetic and is named here rather than left to be found:
its running-balance panel shows the household going under by $64.20, $335.70, $503.60 and $671.50
across four months, which is a hand-drawn sequence — a household spending $4,090 a month against
$2,800 of income falls by about $1,290 a month, not $167 — so that panel's later months are the
folder's illustration rather than this read's answer, and the folder is corrected when 8.5 draws it.

**8.2 — the seven panel routes, and the wrapper they all answer in (`DSH-S04`, `S13`, `S23`, `S24`).**
Decision **D17**'s seven addresses exist: `/api/dashboard/panels/{income, spend, cashflow, balance,
chart, bills, categories}`, each answering the same wrapper — the panel's figures, the endpoint they
came from, the freshness of the synced input, whether it is stale and, when it is, why it is partial.

**A new area, and no figure of its own.** `spendle/dashboard` is the tenth area of `PLAN.md` section 3
and it owns exactly two things: the panels' names with the endpoints their figures come from
(`domain/panels.py`) and the rule that calls a panel's synced input stale (`domain/freshness.py`). Every
figure arrives over one of seven ports (`application/ports.py`), each satisfied by the area that owns
the read — the **forecast** area's two acts through a new `adapters/` package of its own
(`TheForecastForTheDashboard`, the first adapter that area has ever needed, because until now it owned
no table and served nobody), the **bills** area's own `ReadUpcoming`, the **sync** area's own read of
the household's synced data, and the two **categories** adapters the forecast route is already handed —
the *same objects*, which is what makes a panel's month and `GET /api/categories/totals`'s month one
computation (`CAT-R34`, `SPD-R36`). `application/panels.py`'s `ReadPanel` is the one act: it asks the
area that owns each panel's figures, adds the freshness and the reason a projection is short of
history, and never adds a figure up.

**Four readings this slice took, each written where it is decided.** The staleness threshold is
**48 hours**, and it is the dashboard's own invention — `FCT-R30` only makes a forecast *state* its
sync and its age; a panel is stale when nothing will refresh it (a connection in `NEEDS_REATTACH` or
`PAYMENT_DUE`, which is `SYN-R26`'s own rule read through `may_run`), when the last success is older
than 48 hours, or when there has never been one — and the three are ordered so the age a reader can act
on wins. A panel that draws the household's **own dates** rather than synced data cannot be stale, which
is why the bills panel is the one of the seven with nothing to say. A month a request does not name is
the one the household is in, read where the household is (`DSH-R01`, `SPD-R06`); and a month *behind*
the horizon is answered with the categories area's actuals, never with a projection into a month already
lived (`DSH-R02`, `SPD-R22`).

**`GET /api/forecast` grew its section 3.7 half, and it had to.** `DSH-R04` makes a panel's figure equal
what the endpoint that owns it returns, and `FCT-R31` returns a forecast to the dashboard, the Forecast
page and any API caller *from one computation* — so the pay schedule, the periods and every account's
running balance now cross in that same answer, read by the same two acts the root builds once. Without
it the Cash Flow and Running Balance panels would have named a source that serves nothing. Three records
grew a field for the same reason, all of them additively and all of them used by that answer too:
`CashFlow.months_averaged` and `AccountCashFlow.starts_from` in the forecast area, and in the categories
area `MonthCategories.uncategorized` (`CAT-R33`), because `DSH-R20` draws the money no category holds as
a row of its own. `SyncedData` gained `states_that_cannot_refresh` (`SYN-R26`) for `DSH-S24`'s case: the
test syncs successfully and *then* makes the bank answer `402` through the real validation flow, so the
figures are recent and stale at once and every synced panel says WAITING_FOR_THE_OWNER with
`PAYMENT_DUE` named.

**One requirement is partly built, and it is named rather than left to be found.** `DSH-R12`'s third
reason — a panel whose figures are incomplete because a source stopped reporting an account (`SYN-R45`)
— is **not** decided here. The mark is the sync area's, computed against the last successful answer and
read today only by the Owner's connections screen (`SYN-R01`); reading it in the *viewer's* scope is a
crossing of its own and belongs to slice 8.5, which draws the four reasons of the approved `stale.html`.
The wrapper's `partial` carries `TOO_LITTLE_HISTORY`, proven by the tests, and nothing claims the other.

**A mistake of mine, said out loud, and a limit of the order this slice was built in.** The domain and
application modules were written before the scenario tests, against `.clinerules` section 4's
tests-first rule; what the RED run proves is the **routes'** absence (six failures, each
`income answered 404: {"detail":"Not Found"}`) rather than a missing module, and the seven unit tests of
the rules passed on their first run — so this slice's RED is weaker than 8.1's and I am not presenting
it as the same thing. The rewrap I then used to bring long prose lines under the 100-character limit
dropped the `#:` marker from wrapped comment continuations, leaving one bare `model` line in
`forecast_figures.py`; `ruff` found it (F821, B018) and a second script, driven by the parser, repaired
it. Four of my own test expectations were wrong and were corrected — not weakened: a household with one
month of history *does* say `TOO_LITTLE_HISTORY`; a category set carries all fourteen of its categories,
nought and all; a household with no connection is stale with `NEVER_SYNCED` rather than saying nothing;
and the fake bank has to be the one the test opened, not one a helper made inside itself.

Runs, in order, quoted from the watcher's status files:

```
p8-8.2-red      finished exit=1   imports all resolve; 6 failed, 7 passed — every failure the routes'
                                  absence, "income answered 404: {"detail":"Not Found"}", and the seven
                                  unit tests of the rules green on their first run
p8-8.2-green1   finished exit=1   175 E501, one RUF009, one F841, one F401 — all of them mine
p8-8.2-green2   finished exit=1   11 left: the marker a wrapped comment lost, one line inside a
                                  three-line `#:` note, and six over-long lines
p8-8.2-green3   finished exit=1   lint, format and mypy clean; 11 passed, 2 failed — both my own
                                  expectations, corrected in the test rather than in the code
p8-8.2-green4   finished exit=1   "All checks passed!"; one signature `ruff format` wanted on one line
p8-8.2-green5   finished exit=1   12 passed, 1 failed — the last of my own expectations
p8-8.2-green6   finished exit=1   12 passed, 1 failed — a category set carries its whole fourteen
p8-8.2-green7   finished exit=0   ruff clean, "555 files already formatted", mypy --strict "Success:
                                  no issues found in 555 source files", "13 passed in 6.85s"
p8-8.2-suite    finished exit=0   the whole backend suite: "1441 passed in 269.92s (0:04:29)"
p8-8.2-scen     finished exit=1   every spec at once, which fails on every phase not yet built
                                  (phase 10's 22 among them) — not this slice's check
p8-8.2-scen-dsh finished exit=1   DSH and FCT together: FCT reports nothing, so it is fully covered;
                                  DSH reports exactly 24 unnamed — S01-S03, S05-S12, S14-S22, S25-S28
                                  — which is this phase's remaining work list, with no numbering gap
                                  and no dangling mention
```

**Next: slice 8.3, the month control and past months** (`DSH-S01`, `S02`, `S03`). The default the routes
already take is `DSH-R01`'s; what is left is the thirteen months the control offers and what a past
month does to the first three panels.

---

### Phase 8, slice 8.3 — the month control, and what a past month does to the three tiles

The month a screen opens on was already the household's own month — slice 8.2 took `DSH-R01`'s default
when it wrote the read — so this slice is the two facts around it: the thirteen months a control offers
and the actuals a past month puts on the three tiles.

**`DSH-S01`'s test passed the first time it ran, and that is said here rather than dressed up.** The
default was built a slice early; what the test adds is the reading that it is the *zone's* month and not
UTC's — half past midnight on 1 December in UTC is still November for a household in
`America/New_York` — and a test that could only fail by asserting a wrong answer is a weak test, so the
weakness is written down here instead of hidden. Every other test in this slice failed first for a
missing module (`p8-8.3-red-pytest`).

**Readings this slice took, each written where it is decided.**

- **The control is an address of its own** — `GET /api/dashboard/months` — rather than a thirteenth
  field on seven wrappers. `DSH-R01`'s selected month and `DSH-R02`'s thirteen months are facts about
  the household's calendar and no panel owns them, so the control answers `{selected, current,
  offered}` and the seven wrappers keep to panels' figures.
- **The window is the current month's, not the shown month's** (`DSH-R02`, `DSH-S02`). A control whose
  twelve months followed the shown month would offer November 2024 the moment a member stepped back to
  November 2025, and the chips would walk backwards for ever; `DSH-S02`'s second half — select November
  2025 and it is the oldest month offered — is only true this way.
- **A month outside the window is still the month shown.** `DSH-R02` constrains what the control
  *offers*, so a request that names a month the chips do not hold is answered with that month as
  `selected` and the thirteen chips unchanged. Nothing refuses and nothing invents a month; this is a
  reading rather than a requirement, and it is named so the user can overturn it.
- **A past month's third tile is the month's net, and the net is the record's own figure.** `DSH-R02`
  asks for "actual income less actual spending" under the heading Net, so the cash-flow panel answers a
  month already lived with the categories area's own month — the very record the two tiles beside it
  read, so the three tiles cannot disagree (`SPD-R36`) — and `MonthTotals.net` adds the two sides once.
  The accounts area already reads a net that way (`ACC-R38`,
  `spendle.accounts.domain.reporting.MonthFigures.net`), and the figure crosses as `net_minor` exactly
  as it does there.
- **A tile says what kind of figure it is, and the words are the screen's.** `DSH-S03`'s "each labelled
  as an actual figure" crosses as `kind` — `ACTUAL`, `ACTUAL_COMMITTED_PROJECTED`, `PROJECTION` — and
  the four panels that are no tile carry nothing, which is the approved `dashboard.html`'s own tagging
  (decision 4 of its README: each *tile* carries the kind of figure it is). The headings the folder
  draws — Income, Spend, Net, Forecasted Spend, Cash Flow — are the screen's, for the reason `stale`
  and `partial` are words and the sentences are the screen's.
- **A month a request does not name is the household's month, read once.** `ReadPanel` now takes it
  from `spendle.shared.domain.timezone.current_year_month` rather than from a private method of its
  own, so a panel's default and the control's `current` are one computation and cannot drift.

**Two slice-8.2 tests changed, and it was the shape rather than the behaviour.** `DSH-S04`'s
`test_every_panel_answers_the_one_wrapper_and_names_the_endpoint_it_read` asserted the wrapper's exact
field set and one panel's exact figures; the spec now needs two more fields, so those two assertions
grew with them. They were extended, not weakened, and no other test was touched. Beside them
`PanelName.is_about_a_month` became `takes_a_month`, because the cash-flow route takes `?month=` as of
this slice: the five panels that can be about a month are the month's two figures, the chart, the
categories and the cash flow — and the wrapper's month is now read off whichever record the figures
are, so a past month's cash-flow answer is about its month without a second list saying so.

Runs, in order, quoted from the watcher's status files:

```
p8-8.3-red3       finished exit=1   ruff and format clean; mypy --strict naming the seven things the
                                    tests want and the tree has not got — `domain.months` absent,
                                    `FigureKind` absent, `PanelName.takes_a_month` absent,
                                    `the_kind_of_figure_it_shows` absent, `MonthTotals.net` absent
p8-8.3-red-pytest finished exit=2   "2 errors during collection", both "ModuleNotFoundError: No module
                                    named 'spendle.dashboard.domain.months'" — a missing module, never
                                    a typo in a test
p8-8.3-green1     finished exit=1   nine lint errors of mine: six E501s and three F821s from an
                                    `isinstance` naming three records the module had not imported
p8-8.3-green2     finished exit=1   one E501 left, in the new class's docstring
p8-8.3-green3     finished exit=1   ruff and mypy clean; `ruff format` wanted one signature back on
                                    one line (97 characters, so it fits and E501 never complained)
p8-8.3-green4     finished exit=0   ruff "All checks passed!", mypy --strict "Success: no issues found
                                    in 560 source files", "21 passed in 8.62s"
p8-8.3-scen       finished exit=1   DSH and FCT together: FCT reports nothing; DSH reports 21 unnamed —
                                    S05-S12, S14-S22, S25-S28 — so `S01`, `S02` and `S03` are named
                                    and no other scenario moved
p8-8.3-structural finished exit=0   the four tests that see the whole tree — the layering rule, the
                                    entrypoint's routes, the skeleton and the scripts: "56 passed in
                                    11.17s", because a new area module and a new route are things those
                                    tests can break from a distance
```

**Next: slice 8.4, panel independence, timeouts and performance** (`DSH-S05` to `S08`) — whose note is
the one below, and which proved two of its four scenarios here and moved `S06` and `S07` to 8.6 by the
user's decision rather than arranging a fourth fake.

### Phase 8, slice 8.4 — the figures that come from somewhere else, and the year they arrive in

**The slice's own plan line named `DSH-S05` to `S08`; two of the four went to 8.6, and that was the
user's decision, asked for rather than taken.** `DSH-S06` ("one panel whose endpoint fails") and
`DSH-S07` ("a panel whose endpoint answers after 11 seconds") both need a broken or late panel, and
`PLAN.md` section 4 allows exactly three fakes — the bank, the model provider and the clock — with any
other needing the user's approval first. There is no fake-free way to break one panel: every table one
panel reads is read by others (the bills table is read by the bills panel *and* by the forecast behind
Spend, Cash Flow, Running Balance and the chart), so no table lock, no revoked privilege and no
`ALTER TABLE` can fail exactly one route. Section 2's own dependency table had already answered the
question, though: `@tanstack/react-query` is listed for "per-panel loading and error states
(`DSH-R05`)" — so `DSH-R06`'s ten seconds and both error states are the *screen's*, and the frontend
already has the way to arrange a failing route (`frontend/src/test/apiFake.ts`, which
`TransactionsScreen.test.tsx` uses for `SPD-R27` at `status: 500`). The user chose that reading: 8.4
proves `S05` and `S08` with real, fake-free tests, and `S06` and `S07` are proven in 8.6 with
`apiFake`. **The backend needs nothing for them**: one route per panel (decision **D17**, slice 8.2) is
what makes a panel load, fail and be read on its own, and a request that fails is a failure of that
request alone.

**`DSH-S05` is held as equality, panel by panel.** A household with both sides of a month, a row no
category holds, a bill due in the next thirty days, four pays a fortnight apart, a starting balance and
a real sync: then each of the seven panels is read on its own route and the endpoint its own `sources`
name is read beside it, and every figure the panel carries is asserted *equal* to that endpoint's
answer for the same month — the month's two sides and the net over them, the month taken apart category
by category with the money no category holds beside it, the five figures of the month's spend, the
chart's six history months and its forecast months, the period in progress with its low point and the
account it is drawn on, the running balance day by day, and the next thirty days each with its bill and
its state. Nothing is added up in the test except the net, which `DSH-R02` defines as income less
spending. The second half runs the whole comparison again for a **second viewer**: "the same month and
the same viewer" is the requirement's phrase, so robin's figures are compared with the endpoints read
by robin, and the private account's November spending is in sam's month and in nothing robin was
answered (`DSH-R11`, `ACC-R09`).

**A cross-area difference the equality test surfaced, named here rather than left for a member to
find.** `CAT-R33` leaves the money no category holds out of both sides of the categories area's month,
while the accounts area's own month (`ACC-R23`, `GET /api/months/{month}`) sums every counted negative
row whatever category it holds — so for a household with uncategorized spending the dashboard's Spend
and Net tiles are the categorised month's figures and the Transactions screen's month is the whole
month's. Both are deliberate readings of their own specs (`CAT-R33` says a reader who wants the month's
whole spend adds it deliberately; `ACC-R23` counts the rows a list holds), and neither is a mistake in
this slice's work — but they are two numbers for one household and one month, and an amendment may be
wanted. **Nothing was changed here**: `DSH-R04` compares a panel with the endpoint that *owns* it, and
that is what the test holds.

**`DSH-S08` is measured at the size the scenario names.** Twelve months of rows and twenty thousand
transactions are written straight into the accounts area's own table in batches of two thousand — two
pays a month on the household's income category, which is the shape `FCT-R32` reads a schedule from,
and charges on an expense category filling the rest — because `DSH-R07` is about how long a *read*
takes over a household of that size, and twenty thousand requests would measure the filling instead.
The seven routes are then gathered in one go, which is what a browser's seven fetches are, and the
budget is asserted over their togetherness: a screen that renders in two seconds by waiting for one
panel at a time has not rendered in two seconds. The assertion passed. **What is not on record is the
number itself**: a passing assertion prints nothing, so all the run shows is `p8-8.4-green4 exit=0` with
"8 passed in 11.57s" for the whole file — migrations, setup, the twenty-thousand-row seed and both
scenarios included — and a diagnostic run can produce the figure if it is wanted. What proves the
budget was not met hollowly is asserted after it in the same test: six history months each carrying
spending and a pay, a running balance with days to draw, a month taken apart, and the rows counted in
the table by the database rather than taken from what the seed said it wrote.

**The RED, and the one test of mine that was wrong — both said out loud.** This slice's production code
was written in 8.2, so its first run could not fail for a missing module: the failures were (1)
twenty-six `E501`s and two `ruff format` rewrites in my own new tests and support, (2) one mypy
`no-any-return` from a list I had not annotated, and (3) **a wrong assertion of mine** — the chart's
history months are the *reduced* `MonthTotals` (`{month, spending_minor, income_minor, net_minor}`) and
carry no `counted`, so `assert all(one["counted"] > 0 ...)` raised `KeyError`, a failure about my
expectation rather than about the application. The fix asserts the two sides that record does carry; no
assertion about the code was weakened, and the budget assertion in that same run had already passed.
The seed support was written in the same turn as the test, so there is no recorded "the seed does not
exist" RED either — this slice's RED is weaker than 8.1's and 8.3's and I am not presenting it as the
same thing.

**One count in the spec is stale, and it is the user's to amend.** `DSH-S06` says the other *five*
panels keep their figures; decision **D17** made seven panels when the running balance gained one of
its own, so six others do. What the scenario means — every panel that did not fail — is unchanged, and
`DSH-R05` is what it is derived from, but the word "five" is 8.2's count and not this slice's to edit.

Runs, in order, quoted from the watcher's status files:

```
p8-8.4-red        finished exit=1   ruff check: 26 E501s of mine, every one a line 101 or 102
                                    characters long, in the two test files and the two support modules
p8-8.4-green1     finished exit=1   ruff clean; `ruff format` wanted four rewrites — two lines that
                                    fit on one line, and one trailing blank line
p8-8.4-green2     finished exit=1   ruff and format clean; mypy --strict: one error, "Returning Any
                                    from function declared to return dict[str, Any] | None"
p8-8.4-green3     finished exit=1   the gate green through mypy in 561 files; "1 failed, 7 passed in
                                    11.57s" — the failure my own KeyError above, the seven passing
                                    tests including `DSH-S05` complete
p8-8.4-green4     finished exit=0   ruff "All checks passed!", mypy --strict "Success: no issues found
                                    in 561 source files", "8 passed in 11.57s"
p8-8.4-scen       finished exit=1   DSH and FCT together: FCT reports nothing; DSH reports 19 unnamed —
                                    S06, S07, S09-S12, S14-S22, S25-S28 — so `S05` and `S08` are named
                                    and no other scenario moved
p8-8.4-structural finished exit=0   the four tests that see the whole tree: "56 passed in 11.11s"
```

### Phase 8, slice 8.5 — the panels, the two facts they were missing, and one nobody had noticed

**The slice's line named `DSH-S09` to `S28`; six of the nineteen went to 8.6, and that was the user's
own decision, asked for rather than taken a second time.** Four of them are not holdable from an API at
all: `DSH-S09` is two viewports 1280 and 390 pixels wide, `DSH-S10` is a figure *rendered* with its
symbol, its separators, its two decimals and its tabular digits, `DSH-S11` is a state carrying text as
well as colour, and `DSH-S18` is the chart's legend, its axis unit and range and the projection's
pattern. No route can answer any of the four, and 8.6 is the Dashboard UI. The other two are *claims
about the drawing*: `DSH-S22`'s "each panel says what to do next … rather than showing a zero" and
`DSH-S26`'s "no panel shows a calendar month's net beside it". The `R26` half of `S26` that *is* an
API's — that the third panel is the only place a shortfall appears on the wire — is held here in a test
that does not name the scenario, because a test that claimed `S26` would be claiming the drawing too.
Everything else the slice's line named is named by a test here: `S12`, `S14` to `S17`, `S19` to `S21`,
`S25`, `S27` and `S28`.

**What the panels were missing, found by writing the scenarios down rather than by reading the code.**
Three things, and the third was in no note before this slice. **`DSH-R13`'s comparison** did not exist
anywhere: the mock's income tile draws one line ("Comparison: Oct 2026 +$4,200.00, change −$4,200.00
(−100.0%)") and no endpoint carried a change. **`DSH-R12`'s third reason** was deferred here by 8.2's
own note: a panel saying its figures are missing an account a source stopped naming (`SYN-R45`),
decided inside the *viewer's* scope so the mark can never be about an account the reader may not read.
And **`DSH-R20`'s "ordered largest first"** was implemented nowhere: the categories area answers a
month's rows in the category set's own order (`CAT-R31`) and the panel drew them that way — the first
`DSH-S21` test written here failed on exactly that, with Dining ahead of Groceries, which is how the gap
was found rather than guessed.

**The comparison is the panel's own, and a screen could not have made it.** A month's totals are two
figures and a net over them, with no count of the rows behind them, so a reader holding only those
cannot tell a month that really came to nothing from a month nothing happened in — `SPD-R25`'s own
distinction, and the reason this application sends an absent figure rather than a nought everywhere
else. So the change crosses as `PanelFacts.comparison`: the month compared with, its income, the signed
change and the percentage — and *nothing* on the six panels `DSH-R13` asks no comparison of, which is
the shape `kind` already had, carried by three tiles and by no other panel. Two readings are recorded in
`spendle.dashboard.domain.comparison`: the comparison exists when the month before *held rows* (`CAT-R29`'s
count) and not otherwise, so "no previous month" is a fact rather than a nought read as one; and the
percentage crosses in **tenths of one per cent**, as an integer, truncated towards zero — the one decimal
the approved line draws, kept whole as `SPD-R01` keeps every figure. A month before that held rows and
earned nothing has a change and **no** percentage, because there is no figure for it to be a share of.

**`MonthTotals` grew the count, and `CAT-R32` is why it may.** The comparison's one read is the
categories area's own month, one month back — and `CAT-R32` already makes that answer *name the count of
transactions it covers*, the fact that tells an empty month from a month that came to nothing. The
narrowed record every reader crosses carries it now (`spendle.shared.domain.totals`, filled in the one
place `CAT-R34` narrows, `as_month_totals`), which is what lets `DSH-R13` decide whether to compare at
all, and what will let `DSH-R21` decide in 8.6 whether to draw a nought or tell a reader to add an
account. It is not a second sum: it is the count the categories area already computed, read off that one
answer.

**The third reason is the sync area's, made inside the viewer's scope, and it needed one new crossing.**
`SyncedData` grew `stopped_reporting` — the accounts this viewer may read that a later successful answer
left out, each with the instant the source last named it — and `ReadTheLastSuccessfulSync` computes it
with `spendle.sync.domain.mapping`'s own `is_no_longer_reported` over the reported accounts and the
latest success. Which accounts a member may read is `ACC-R09`'s rule and the accounts area's table, so the
sync area declares a port for it (`ReadableAccountIds`, the same shape as the bills area's own
`ReadableAccounts`) and the composition root hands in `SqlReadableAccounts` over the same transaction —
so the mark is *made* inside the scope rather than narrowed after it, and an account the reader may not
see cannot leak through a count, an id or an instant. A panel says it with a word
(`PartialReason.A_SOURCE_STOPPED_REPORTING`) and carries the facts the `stale.html` sentence is written
from (`PanelFacts.stopped_reporting`), which is how `stale` already travels beside `Freshness`. The bills
panel says neither: it draws the household's own dates, which a sync cannot age (`DSH-R22`).

**And `DSH-R20`'s order is the panel's, decided where its rows are assembled.** The categories area's
rows cross unchanged — one for one and figure for figure — and only their order is the dashboard's
(`with_the_spending_largest_first`, a stable sort by magnitude, so two categories that spent the same
keep the set's own order between them). The income rows are left exactly as the area answered them:
`DSH-R20` is about the month's *spending*, and a panel that ordered a side nobody draws would be
arranging a figure for no reader.

**The mock folder's running balance is corrected, and it was the last thing 8.1 left owed.** That note
recorded the fault precisely: the panel drew a household going under by $64.20, $335.70, $503.60 and
$671.50 across four months — about $167 a month — where a household spending $4,090 against $2,800 of
income falls about $1,290 a month, and it left the correction to this slice. The panel now falls about
$1,290 a period, which needed a deeper axis (−$4,000 rather than −$1,600) and pay-day marks that march
down the plot rather than sitting level with one another, because each pay lifts the line less far back
than the one before. `p8-8.5-mocks exit=0` re-rendered the folder, twenty-one screenshots as before, and
its `README.md` carries the correction under "What the renders changed" — as the one entry there that was
not a render fault but arithmetic the drawing disagreed with.

**Five existing tests were obliged to change by the shapes this slice grew, and each one is a
strengthening rather than a weakening, said out loud.** The wrapper now has two more fields, so 8.2's
test that holds its exact key set names them; `MonthTotalsFacts` and the shared record now carry
`counted`, so 8.2's `DSH-S13` income expectation and 8.3's past-month tiles state it; the unit test that
builds a month record passes the count; and 8.4's equality helper no longer asserts that the categories
panel's rows come back in the endpoint's order — they cannot, `DSH-R20` orders them — so it holds the two
things that are still true and stronger together: the *rows* are the endpoint's own, keyed by their
category so an invented, dropped or changed one shows, and their *magnitudes run largest first*. No
assertion was dropped and none was loosened.

**Four mistakes of mine, and one of my tools, all said out loud.** Three were arithmetic in my own new
tests: `DSH-S15`'s three months were a hundred times too big and then ten times, which the run told me
with "assert -400000 == -4000"; `DSH-S16`'s months were ten times too big, which showed as a low point of
−2,652.10 instead of −60.10; and the stopped-reporting test called `api.signed_in` on a household a
fixture had already set up, so it failed on a missing `csrf_token` rather than on anything about the
code. Four expectations of mine about other areas' routes were simply wrong and were corrected against
the code: the map route answers **200**, the bank's own fixture is in EUR as well as USD so the test had
to bring its own two-account bank, a mapping answers `{"reported_account": …}` rather than
`{"account": …}`, and a projecting panel says `TOO_LITTLE_HISTORY` *as well as* the new reason. **The
tool is the one worth remembering:** to bring my own over-long prose lines under the 100-character limit
I wrote a rewrap script — the same thing 8.2 did, and the same class of mistake — and its prefix rule
treated *code* as prose, so it fused three paragraphs of `test_panel_figures.py` into nonsense
(`figures = dashboard.the_figures(panel) assert panel["kind"] == …`). The run caught it as
`invalid-syntax` at four lines, and I repaired the three regions by hand. The script is not in the
repository, and the fix for that class of change is smaller anchors by hand.

Runs, in order, quoted from the watcher's status files:

```
p8-8.5-red        finished exit=2   imports all resolve; the unit module will not collect —
                                    ModuleNotFoundError: No module named
                                    'spendle.dashboard.domain.comparison', which stopped the whole
                                    run at 0.46s, so the integration half needed its own RED below
p8-8.5-red2       finished exit=1   the integration module alone: "6 failed, 8 passed in 7.88s" —
                                    two KeyError 'comparison' (the field DSH-R13 never had), my own
                                    S15 arithmetic (-400000 == -4000), my own S16 low point
                                    (-265210 == -6010), the categories order Dining-before-Groceries
                                    (DSH-R20, found here), and my csrf_token mistake
p8-8.5-green1     finished exit=1   26 ruff errors, all mine: 13 E501s at 101 or 102 characters,
                                    one F821 (`replace` not imported), three F401s and eight PT018s
p8-8.5-green2     finished exit=1   the rewrap's four invalid-syntax lines repaired by hand;
                                    two E501s left, both introduced by the repairs
p8-8.5-green3     finished exit=1   ruff "All checks passed!"; `ruff format` wanted two signatures
                                    back on one line
p8-8.5-green4     finished exit=1   format clean; three more single-line fits wanted
p8-8.5-green5     finished exit=1   ruff, format and mypy reached; mypy: one arg-type, my own a_row
                                    helper typed `category_id: str` and called with None
p8-8.5-green6     finished exit=1   ruff "All checks passed!", mypy --strict "Success: no issues
                                    found in 564 source files", "5 failed, 59 passed in 35.72s" —
                                    every failure a shape expectation my grown records obliged
p8-8.5-green7..12 finished exit=1   six runs of the last expectations and of my own test's figures,
                                    one at a time: the basis statement's total, the fixture bank in
                                    EUR, the map route's 200 and its `reported_account` key, and the
                                    projecting panels' second partial reason
p8-8.5-green13    finished exit=0   ruff "All checks passed!", mypy --strict "Success: no issues found
                                    in 564 source files", "64 passed in 35.40s"
p8-8.5-scen       finished exit=1   DSH and FCT together: FCT reports nothing; DSH reports eight
                                    unnamed — S06, S07, S09, S10, S11, S18, S22, S26 — the six this
                                    slice's own line left to 8.6 and the two whose claim is the
                                    drawing, with no numbering gap and no dangling mention
p8-8.5-structural finished exit=0   the four tests that see the whole tree: "56 passed in 11.14s"
p8-8.5-mocks      finished exit=0   the folder re-rendered: twenty-one `Screenshot saved to:` lines,
                                    as before, with the running balance's corrected figures
p8-8.5-suite      finished exit=0   the whole backend suite, because this slice grew a record four
                                    areas read and changed the sync database's own factory:
                                    "1470 passed in 274.41s (0:04:34)"
```

**Next: slice 8.6, the Dashboard UI — and then the full gate, a handoff and a stop.** The screen itself,
drawn from `docs/mocks/phase-08-dashboard/` and answering the eight scenarios still unnamed: `S09`
(1280 and 390 pixels wide), `S10` (a figure rendered, `-$34.50`, tabular and signed), `S11` (a shortfall,
a due-soon date and an above-usual category each carrying text), `S12`'s second half (a Viewer sees no
control that changes anything — its seven-panel half is held here), `S18` (the chart's axis, legend and
pattern), `S22` (each panel saying what to do next, which the `counted` this slice added now lets it tell
from a nought), `S26` (what the drawing shows) and `S06` and `S07` (a panel whose endpoint fails, and one
that answers after eleven seconds) — through the per-panel loading and error states
`@tanstack/react-query` is already in the plan for, with `frontend/src/test/apiFake.ts` arranging the
failing and late routes. The four `stale.html` sentences are the screen's to write from the words and
facts the panels now carry.


---

### Phase 8, slice 8.6 — the screen, and the one fact a panel had to be told

**What was asked, and the one decision it needed.** The slice's line was `S06`, `S07`, `S09`, `S10`,
`S11`, `S18`, `S22` and `S26` — everything 8.4 and 8.5 left here — and the first thing it found was
that one of them could not be built as drawn: **`S11`'s third state, a category above its own usual**,
which the approved `shortfall.html` marks against a Categorized Spending row. The fact is `INS-R17`'s,
it lives in the insights area, and the categories area's own month carries no baseline at all (I
checked: `MonthCategories` is `spending`, `income` and `uncategorized`, and the panel's `counted` is
`CAT-R32`'s). So the mark could not be drawn from any of the seven answers, and rather than choose, the
user was asked, with four options. They chose the first: **the fact joins the categories panel's own
answer**, computed by `INS-R17`'s own rule in the insights area behind a new port. That is the shape
8.5 used for `stopped_reporting` — a fact another area owns, crossing to the panel that draws it, with
the scope made where the scope's rule lives.

**The fact, and the four things it took to carry it.** `PastTheUsual` and `the_above_usual_of` are now
the rule's own decision, made public so a second reader calls it rather than writing a second copy of
its two thresholds; `spendle.shared.domain.above_usual`'s `AboveItsUsual` is the record both areas
name; `spendle.insights.application.above_usual` is the read, taking the day from the clock in the
household's zone exactly as `ReadTheSurvey` does and grouping rows with the survey's own
`the_category_rows`; and `AboveUsualForTheDashboard` is the adapter the composition root hands in. Two
things about it are worth naming. **The month is the one in progress**, because `INS-R17` reads *this
month to the day* and nothing else — so the panel is asked only when the month it is about is that one,
and a month already lived is left to the rule's silence rather than given a reading it does not make.
And **the rows are read in the viewer's scope**: the insights area's own port
(`SiftedTransactionsReader`) gained an optional `member_id`, applied inside the accounts area's own use
case through `visible_accounts`, the function that area's other reads already apply it with. So a
baseline built from an account a member may not read is not built at all — `DSH-R11`'s rule, made where
it lives rather than narrowed after the fact.

**The screen.** One route (the shell's index, which the dashboard has had since phase 0), reading ten
things: the seven panels, the month control, the household's accounts — for the names a bill and a
stopped source cross as ids, and for whether there is anything to show at all — and the viewer, for the
zone an instant is written in. Every panel has its own query and its own frame, so one endpoint being
down leaves the other six drawing (`DSH-R05`); the frame owns the four states, and `readPanel` owns
`DSH-R06`'s ten-second bound, a `setTimeout` race that throws `PanelGaveUp`, which the panel says in its
own words rather than drawing a nought. The month control is the folder's row of chips, with the month
the household is in carrying its word; a past month renames the second and third tiles **Spend** and
**Net** and turns all three into that month's actuals (`DSH-R02`). And **what phase 6 drew for the same
chart and phase 8 draws are now one component**: `components/ui/chart` holds the scale, the axis, the
legend and the hatch, which is what the folder's README said the application would have.

**The folder was corrected in two places, and re-rendered.** One is a consequence of the wire: **the
running balance's pay-day marks are gone, and so is the legend entry that explained them** — the panel's
own answer carries the days (`FCT-R34`) and a flag saying whether a schedule was read at all, while the
schedule itself is the forecast area's reading (`FCT-R32`) that no panel hands over; a screen that
marked the days it guessed from the line's own rises would be computing a pay schedule, which decision
**D18** says this phase reads rather than configures. The plot's two ends are named instead, which is
what `DSH-R25` asks a panel to say. The other is the same kind of thing seen from the drawing's side:
**three panel heads no longer print the address they read** — the source of a figure is the answer's own
`sources` field, and a panel's head says what the panel is. Both are recorded under the folder's "What
the renders changed", and the render that reflects them is `p8-8.6-mocks`, `exit=0`, twenty-one
screenshots.

**One existing test was obliged to change, and it grew rather than shrank.** `DSH-R10`'s mark made the
categories panel name a second source, so the dashboard's own unit test of the seven panels' routes and
sources now expects `(CATEGORY_TOTALS_PATH, INSIGHTS_PATH)`, with the reason written beside it — the
same class of change as the five 8.5's grown records obliged. The frontend's shell test changed for the
other reason: its placeholder named `/` as the last destination still answering "not built yet", and
8.6 was built from that folder, so the claim is corrected rather than hidden (`NotBuiltYet` itself is
still the answer at `/settings/household`, and the settings screens' own test holds that). And
`test/apiFake.ts` gained a rule rather than a stub: a reply may be `{afterMs, then}`, so a panel's
ten-second bound is proved by a test driving a fake clock and a genuinely late answer.

**Six mistakes of mine, each found by a run rather than by reading.** `postedWords` was imported from
the dashboard's wording module but never re-exported, which every cash-flow tile failed on. Three
assertions were double-escaped (`/-\\$64\\.20 shortfall/` is a regex for a literal backslash), so they
read as "the text is not there". The chart drew its magnitudes with `money`, whose explicit sign puts a
plus on every bar and on the axis, and the fix — a magnitude renderer, because a chart's scale is a size
and not money that moved — was found by a failing assertion, not by looking; the balance panel's axis
mixed the two the same way. I wrote a `theY` for that scale inside a helper that also computed an unused
index and added `0 * at` to the result, and replaced it before it ran. And one `describe` block's closing
`});` went missing when I appended the last test, which stopped the whole file with `Expected } but
found EOF`.

**What 8.6 could not do, said with what it did.** The pay-day marks above are the one thing the approved
folder draws that the built screen does not, and the reason is the wire rather than the screen.
Everything else the folder draws is drawn: the seven panels and their states, the thirteen months, the
comparison, the shortfall with its day and its period and its account, the category rows largest first
with the mark on the one past the household's usual, the sentences a panel says when it is stale or
incomplete, the "what to do next" of a household with nothing in it, and the four states a read can be
in — loading in its own size, failed, given up after ten seconds, and fine.

Runs, in order, quoted from the watcher's status files:

```
p8-8.6-red        finished exit=4   "file or directory not found:
                                    tests/integration/dashboard/test_panels.py" - the toolchain
                                    works from backend/, and my path was repository-relative
p8-8.6-red2       finished exit=2   ImportError: cannot import name 'INSIGHTS_PATH' from
                                    'spendle.dashboard.domain.panels' - the RED for the right
                                    reason, which stopped the whole module
p8-8.6-green1     finished exit=1   21 ruff errors: E501s across my new prose, one un-sorted
                                    import block
p8-8.6-green2     finished exit=1   three mypy errors: an un-annotated tuple in panels.py, and
                                    two doubles of SiftedTransactionsReader that had not grown the
                                    member their port now names
p8-8.6-green3     finished exit=0   ruff "All checks passed!", mypy --strict "Success: no issues
                                    found in 567 source files", "188 passed in 25.13s" - the
                                    backend half, RED to GREEN
p8-8.6-front1     finished exit=1   the test file would not parse: "Expected } but found EOF",
                                    from the describe I had not closed
p8-8.6-front2     finished exit=1   "(0 , __vite_ssr_import_2__.postedWords) is not a function" -
                                    imported from the wording module and never re-exported
p8-8.6-front3     finished exit=1   8 tests, 5 failed: three double-escaped regexes, a chart
                                    signing its own magnitudes, and two readings that were not the
                                    requirement's
p8-8.6-front4     finished exit=1   3 failed, all mine: the fourth double escape, a stale
                                    expectation, and "Netflix" matching a query for a net
p8-8.6-front5     finished exit=1   2 failed: the usual drawn with a sign, and a month control
                                    whose stub answered November whatever it was asked
p8-8.6-front6     finished exit=0   "Tests 8 passed (8)" - the eight scenarios of this slice,
                                    through the real screen
p8-8.6-front-all  finished exit=1   tsc: five errors of mine (an unused helper, an unused fixture
                                    and three null-versus-undefined slips)
p8-8.6-front-all4 finished exit=0   tsc clean, "Test Files 45 passed (45)", "Tests 261 passed
                                    (261)" over the whole frontend
p8-8.6-scen       finished exit=1   the whole-spec run names phase 10's `LLM-S18` to `S22` as
                                    unnamed, which is correct: that phase is not built
p8-8.6-scen-dsh   finished exit=0   "311 scenario tests, every spec covered" for `DSH`, which is
                                    how the eight unnamed scenarios of 8.5 became named
p8-8.6-mocks      finished exit=0   the folder re-rendered: twenty-one screenshots, with the
                                    balance line's marks gone and its two ends named
p8-8.6-phase      finished exit=1   one test failed: the dashboard's own unit test of the seven
                                    panels' sources, which 8.6's grown shape obliged
p8-8.6-phase2     finished exit=1   ruff: three E501s in the note I had just written beside that
                                    assertion
p8-8.6-phase3     finished exit=0   the full phase gate, `scripts/check.sh --only DSH FCT`: ruff
                                    "All checks passed!", "Success: no issues found in 585 source
                                    files", "1472 passed in 61.55s", the operations tests, tsc,
                                    "Test Files 45 passed (45)" and "Tests 261 passed (261)", the
                                    compose config, "311 scenario tests, every spec covered", and
                                    "GATE PASSED"
```

**Next: phase 9, operations** — `009-operations.md`'s 31 scenarios, whose mocks come first and stop for
the user's approval. Version 1's last screens are that phase's and phase 10's.

**Approved the same day**, and then slice 9.1 — see the note below.

---

### Phase 9, slice 9.1 — the one command, and the two roles behind it

**What the slice is.** `OPS-S01` to `S05`: the five scenarios about bringing an instance up and
configuring it. Four of the five are about facts the repository already had (the setting rules of
slice 0.4, the cookie of phase 1) and one is about a fact it did not: **a clean checkout could not come
up at all**. `docker-compose.yml`'s `migrate` service ran `spendle migrate`, which no command line
defined, and `DATABASE_URL` named the application role `spendle_app`, which nothing created, granted or
even mentioned outside `.env` — so the API would have refused every connection. That is what this slice
closes, and it is why `OPS-S01`'s test is a real stack rather than a configuration check.

**The decision the user made for this slice.** The operations tests run in the `ops-tools` container
with the host's Docker socket mounted, and `scripts/test-ops.sh` had always said they "need the Docker
client and the host's socket" — but the image had neither the client nor the Python SDK, so no test
could start a stack. Asked with three options, the user chose **a pinned Docker CLI in a built
`ops-tools` image** over adding the SDK: **D22**, and `docker/ops.Dockerfile`. The client and its
Compose plugin are copied from `docker:29.10.1-cli`; the **buildx** plugin is copied with them because
Compose needs it to use BuildKit, and the backend image's `RUN --mount=type=cache` cannot be built
without BuildKit. That last sentence was learned from a run, not from reading (see below).

**What was built.**

- **`spendle migrate`** (`entrypoints/cli.py`), the command Compose already called: the schema and the
  role, in the one order that works — role, migrations, grants. The role has to exist before anything
  connects; the grants have to come after the migrations, because `GRANT ... ON ALL TABLES` is a
  statement about what exists when it runs.
- **The step's own settings reader** (`MigrationSettings`, `read_migration_settings`): two connections
  and nothing else. The whole surface would have put the session secret and the encryption key into the
  migration container for a step that signs nobody in and reads nothing encrypted; a new
  `test_compose.py` test reads the required names out of that model and holds the `migrate` service to
  them, so a setting added to the command cannot be forgotten by the file.
- **The decision, the port and the adapter** — `operations/domain/roles.py` (which role, if any, is a
  pure function of the two addresses), `operations/application/migrating.py` (the order, over a port),
  `operations/adapters/migrating.py` (PostgreSQL and Alembic). **The server quotes, not Python**: the
  name and the password are handed over with `set_config` and the statements are built inside a `DO`
  block with `format('%I')` and `format('%L')`, so no statement in this slice is an f-string and a
  password with a quote in it is a password. The grants end with `REVOKE UPDATE, DELETE ON
  audit_events`, because `IDN-R52` makes the trail append-only and a blanket `GRANT` would otherwise
  let the application rewrite it.
- **`docs/operations.md`** grew the three sections the requirements ask for: the one command
  (`OPS-R01`), the reverse-proxy setup with the `X-Forwarded-Proto` explanation (`OPS-R04`), and the
  statement that an internet-reachable deployment needs HTTPS (`OPS-R05`). The SimpleFIN manual check
  became section 4, and its first step now names the profile.
- **`docker/backend.Dockerfile`** copies `alembic.ini`, which the migration step reads for the
  migration folder's location and which the image had never needed before.

**RED.** Four runs, and the first of them was my own faults caught by the gate before any test ran.

```
p9-9.1-red    (slice gate) exit=1 — ruff: six of my own faults (a 103-character comment, an unused
                              unpacked name, an assertion the linter wants broken up, two long lines,
                              and a precedence warning in a helper)
p9-9.1-red3   (slice gate) exit=1 — mypy: "Module spendle.operations.adapters.environment has no
                              attribute MigrationSettings" — THE RED that counts: the module the
                              slice writes
p9-9.1-red-docs (the tests) exit=1 — three failures, each the missing documentation:
                              "docs/operations.md does not name `docker compose --profile app up -d`"
                              "the runbook does not describe the reverse-proxy setup"
                              "the runbook does not say what an internet-reachable deployment needs"
p9-9.1-red-ops (the stack)  exit=1 — "FileNotFoundError: [Errno 2] No such file or directory:
                              'docker'", both S01 tests, which is the missing client the user's
                              answer then supplied
```

**GREEN.**

```
p9-9.1-green9 (slice gate) exit=0 — ruff "All checks passed!", "574 files already formatted",
                              mypy --strict "Success: no issues found in 574 source files",
                              "93 passed in 11.65s"
p9-9.1-cli    (slice gate) exit=0 — the CLI's own tests with the new dispatcher: "11 passed in 0.27s"
p9-9.1-ops5   (the stack)  exit=0 — "2 passed in 30.15s"
p9-9.1-scen   (coverage)   exit=1 — "OPS-S06 … OPS-S31 has no test named after it", 26 of them,
                              which is exactly what slices 9.2 to 9.8 are for; S01 to S05 are covered
```

**Three of the five scenario tests name behaviour an earlier slice built, and that is said here rather
than dressed up.** `OPS-S02`'s refusal of a bad setting is slice 0.4's reader and its rules — what the
scenario test adds is that the API *and* the worker are both driven, where the old test drove one of
them; `OPS-S03`'s "every setting is declared with a dummy and a description" is `test_OPS_R03_...`'s,
and the scenario test adds the other half of the requirement, the search of the tree for a credential;
`OPS-S05`'s cookie is `IDN-S36`'s and `test_IDN_R39_...`'s already, twice over, so this slice writes
**no** third test for it and its `OPS-S05` test is the runbook's sentence. The first slice of a phase
is where the scenarios earlier phases happen to have satisfied land, and 8.3's note set the precedent
for saying so.

**The new search in `OPS-S03` found two things, and both are exceptions with reasons rather than
bugs.** The walk reported `docker-compose.yml: POSTGRES_PASSWORD=spendle_test` (the throwaway test
database, which publishes no port and keeps its data in memory) and a dummy `SESSION_SECRET` in
`tests/unit/test_logging.py` (a value a test *must* hold to prove the log scrubs it). Rather than
loosen the rule, both are named in that test's `NOT_CREDENTIALS` table, keyed by file *and* setting, so
a third is a visible act with a sentence beside it. The test says in its own docstring what it is not:
a search for assignments of a known name in files it can decode, not a proof.

**My own mistakes, each found by a run.**

- **Six lint faults** in the first RED run, listed above. The `E501`s are the cost of writing prose in
  a repository that holds every line to 100 characters; the ruff rules (`PT018`, `RUF021`, `RUF059`)
  are the ones that make an assertion a set of assertions and a precedence explicit.
- **The ops image carried only the Compose plugin**, so Compose fell back to the classic builder and
  the backend image would not build: *"buildx Docker CLI plugin not found"*, then *"the --mount option
  requires BuildKit"*. The buildx plugin is copied too now, and both messages are quoted in the
  Dockerfile beside the line that copies it.
- **`test-ops.sh` reused an image built before that fix**, which made the next failure look like a
  missing plugin when it was a stale image. `run` now takes `--build`, so the ops image can no longer
  lag its Dockerfile, and the comment says why.
- **The stack test reached for `127.0.0.1` from inside a container.** The published port is on the
  *host's* loopback, which is the whole of `OPS-R04`, so the request is now made by a throwaway
  container on the host's network — the same request a browser on that machine makes, through the
  published port, nginx and the API in turn, using the image the stack has just built.
- **Three more of mine in the assertion that reads the published ports**: `config` was asked without
  `--profile app`, so the `web` service was not in the answer at all and "nothing is published" was
  reported for a stack that publishes; and then a `KeyError: 'ports'` from the four services that
  publish nothing, which is the common case. Both fixed, with the reasons beside them.
- **`S105`/`S106` on a constant's name.** A variable called `..._PASSWORD` or `..._SECRET` is read as a
  credential written into the source — even when its value is the *name of a PostgreSQL setting* that
  holds one, which is all those constants ever hold. They are named for where the value is parked
  rather than for what it is, with the reason written beside them, and the test's dummy is a module
  constant rather than a literal in a keyword argument.

**Readings taken, and why.**

- **The role's password is set on every run, not only on creation.** `CREATE ROLE` would fail the
  second time an operator ran `migrate`; `ALTER ROLE ... WITH LOGIN PASSWORD` keeps the stored role in
  step with `.env`, and the `IF EXISTS` decides which of the two runs. Re-running the step is
  something the runbook tells an operator they may do.
- **The step reads two settings, and the compose file gives it exactly those two.** `DATABASE_URL` was
  added to the `migrate` service in the same change: the step creates that role, so it has to know its
  name and password, and the alternative — passing the session secret and the key along as well —
  would widen a container's environment for no use at all.
- **The Alembic configuration is found, not configured.** `alembic.ini` is read from the working
  directory (the image's `/app`, where the backend Dockerfile now copies it) or from the source tree,
  so an operator's run and a test's run take the same path.
- **The audit trail's grant is taken back explicitly** rather than left to the trigger revision 0001
  puts on the table. `IDN-R52` is a rule about the application's own role as much as about a route, and
  the two guards are independent: the trigger catches a statement, the revoke catches the grant.
- **The three documentation facts are tested by reading the file**, as `test_headers.py` reads
  `nginx.conf` and `test_compose.py` reads `docker-compose.yml`. Each assertion is the smallest thing
  that would make the requirement true — the command quoted exactly, the words "reverse proxy",
  `X-Forwarded-Proto` and `nginx`, and one of the three ways of saying "needs HTTPS" — so improving the
  prose does not fail the test.

**Next:** slice 9.2 — the migration as a step of its own with the revision it applied recorded, an
application that refuses to start on a revision it does not expect, and the readiness check's schema
probe (`OPS-S06` to `S09`).

### Phase 9, slice 9.2 — the record of a migration, and the two processes' refusal

**What was built.** `OPS-S06` to `S09`, and the documentation half of `OPS-R08`.

- **`0018_migration_records`** (new revision): the ledger `OPS-R07` asks for — `revision` (the primary
  key, 1 to 32 characters, which is the bound Alembic's own `version_num` has and which this
  repository has hit twice), and `applied_at` (`timestamptz`, not null). Nothing keyed to a
  household: a schema's revision is the instance's fact, as `alembic_version` is.
- **`operations/domain/migrations.py`**: `the_refusal_for(applied, expected)`, which answers `None`
  when the two match and otherwise the sentence naming both and the one command that settles it —
  with a sentence of its own for a database whose revision is `None` because the migrations have
  never run there.
- **`operations/adapters/schema.py`**: `read_revision(url)` for a start (one connection, no pool) and
  `SchemaProbe` for readiness (name `schema`, an engine it disposes), both over the same query, plus
  `revision_on(engine)`. A revision that cannot be read is `None` and a failing probe, never a raise.
- **`adapters/migrating.py`**: `configuration()` — one Alembic configuration for the two things this
  module does with Alembic, the upgrade and the head it reads, so the file and the folder can never
  be found two different ways — and `expected_revision()` (the head of the chain the image ships,
  read rather than pinned), `record_the_revision(applied_at)` (the row, `ON CONFLICT DO NOTHING`, the
  revision read back out of `alembic_version` after the upgrade rather than assumed), and the grant
  block's second revoke: the application may read the ledger and may not write it.
- **The port and the use case**: `MigratingDatabase.record_the_revision` is the fourth call, and
  `RunTheMigrationStep` takes a `Clock` and records between the migrations and the grants;
  `MigrationReport` gained the revision, which `spendle migrate` prints.
- **`entrypoints/starting.py`**: `refusal_to_start_over_the_schema(database_url)`, the one question
  both roots ask. `api.main` asks it before `uvicorn.run`, `worker.main` before `configure_logging`,
  and each prints it the way it prints a bad setting, straight to stderr with a non-zero status.
  `api.build` now hands readiness `[probe, schema]`, and the lifespan disposes both.
- **`docs/operations.md` section 2, "Upgrading it"** — the three steps `OPS-R08` names (pull, the
  migration step, start), what to read afterwards (`/readyz`, and that its `schema` part is the
  migration's own result), the paragraph that a downgrade is not supported and what the way back is,
  and where the time of each migration is recorded. The three sections after it were renumbered
  rather than the upgrade being bolted on at the end.
- **Tests.** `tests/unit/test_schema_revision.py` (the rule, the expected revision against Alembic's
  own head, and an unreadable revision as `None`); `tests/integration/operations/` with `S06` (both
  processes refuse over a database one revision behind, each naming both, with serving and the
  worker's pass replaced by calls that fail the test), the other half of that (a database at the
  expected revision does serve), `S07` (the command run twice at two pinned instants, one row, the
  first run's time), `S08` (a real instance with a real member and account, both checks ok, and a
  search of both bodies for the household's name, the member's login name, the account's name and
  three settings' values), `R11` (a pending migration names the schema), `S09` (a database really
  dropped under a running instance: 503 naming the database, liveness still 200); `test_operations_docs.py`
  gained `OPS-R08`'s half; and `tests/support/database.py` gained `revision=` and `suffix=` so one
  file can have a second database of its own, genuinely out of date.

**The decision, and it was the user's (D23).** `OPS-R07` wants a migration recorded with its revision
*and the time it was applied*, and `alembic_version` holds the revision only — a gap slice 1.2's note
named in 1.2's own words ("the rest of `OPS-R06`/`R07` is Phase 9.2's") and slice 0.5's before it.
Asked with three options, the user chose a **revision of its own** over DDL the step runs outside the
chain, so that every table in this database still arrives by a revision, as the rule of this project
says; the cost, stated when the choice was put and paid here, is that the application role is granted
the ledger like any other table, which the grant block now takes back with a second `REVOKE` beside
`audit_events`'. The row is one per revision the database is brought to rather than one per run,
because that is what makes `OPS-S07`'s "one migration record exists" true and keeps a second run from
adding anything — the time kept is the time of the run that first arrived there.

**RED.** Two runs, because the first found only my own mistakes.

```
p9-9.2-red1  (slice gate) exit=1 — ruff: six E501s of mine in the new test files, so no test ran
p9-9.2-red2  (slice gate) exit=1 — mypy: 8 errors, and these name what the slice is for:
                                 "Module spendle.operations.adapters.migrating has no attribute
                                 expected_revision" (in both test files), "Skipping analyzing
                                 spendle.operations.adapters.schema: module is installed, but missing
                                 library stubs or py.typed marker" and the same for
                                 spendle.operations.domain.migrations — the two modules that did not
                                 exist yet.
```

**My own mistakes, each found by a run rather than by reading.**

- Six `E501`s in the first RED (101 and 102 characters, all of them prose I had just written), and
  three more in the first GREEN: a 102-character signature in `schema.py`, the same in a use case's
  docstring, and an `import os` left unused in `test_entrypoint.py` once the constant that used it
  went away.
- **`monkeypatch.setattr(api.uvicorn, "run", ...)`** — mypy: "Module spendle.entrypoints.api does not
  explicitly export attribute uvicorn". The patch is now on the `uvicorn` module itself, imported by
  the test, which is where `api.main` looks for `run` anyway.
- **`anyio.to_thread.run_sync(migrate, clock=first)`** — `run_sync` takes no keyword arguments, which
  mypy said plainly. It is `functools.partial` of a partial now.
- **Two async tests with no `@pytest.mark.anyio`** — pytest answered "async def functions are not
  natively supported", which is what a repository that marks every async test should hear.
- **`drop_test_database` called from inside a running loop** — the support helper is synchronous and
  starts an event loop of its own, so `OPS-S09`'s test now drops the database through a worker thread
  (`RuntimeError: asyncio.run() cannot be called from a running event loop`).
- **The name `refusal` reused for a second thing in `main`** — mypy: "Assignment to variable
  `refusal` outside except: block" and the unreachable statement after it, because Python deletes the
  exception name at the end of its handler. The variable is `wrong_schema` now.
- **An assertion in the docs test compared the wrong two paragraphs.** It held the first `"pull"` to
  come before the first `"migration step"`, and section 1 has said "the migration step" since 9.1 —
  so the test would have failed over a runbook that was correct. It compares the two facts inside the
  text from where the runbook's own words about upgrading begin, with the reason written beside it.
  Found by reading my own assertion again, not by a run, and said here rather than quietly fixed.

**The one test that had to change, and why it is not a test bent to pass.** `test_entrypoint.py`'s
`test_OPS_R09_the_process_serves_the_health_routes_from_its_settings` built the process's app over the
throwaway test service's own database — which no migration has ever touched. That was a true test
until this slice: readiness now confirms the schema as well (`OPS-R09`), so the honest answer over an
unmigrated database is a `503` naming the schema, and the test's claim ("the routes answer on what
this process builds") needs a database the migrations made. It now takes the `database` fixture and
asserts `{"database": "ok", "schema": "ok"}`; its sibling `test_OPS_R11_the_process_reports_a_database_it_cannot_reach`
asserted the whole body was `{"database": "failed"}` and now asserts that the database **is** named,
plus that the schema is named too — an unreadable revision is not one the check can vouch for. Both
say in their docstrings what changed and why. No assertion was weakened: each still holds what it
always held about the thing it is about.

**Readings taken, and why.**

- **The expected revision is read from the chain, not pinned as a constant.** "The one it expects"
  is the head of the migrations the image ships, and `ScriptDirectory` is what knows that. A
  constant would be a second copy to keep in step, and the failure mode is the worst kind: an
  application that insists on yesterday's schema and refuses to start after a correct upgrade.
- **Readiness got a second probe rather than a second branch.** Slice 0.4 said it would ("the check
  is a list of named probes so the schema probe is an added element rather than a rewrite"), and the
  body grew one key: `schema`. The `Readiness` value and the route did not change at all.
- **The schema probe fails when it cannot read the revision, and `OPS-S09`'s body therefore names two
  parts.** That is deliberate and it is written in both the adapter's docstring and the test: a
  revision nobody can read is not one the check can vouch for, and answering `ok` there would be a
  claim about a schema nobody looked at. `OPS-R11` asks that the failing part be named, and the
  database is named; what a body may carry is still only the verdicts (`OPS-R10`), and *why* stays in
  the log, where the redactor of `OPS-R37` can scrub it.
- **Both processes ask the refusal question, and each asks it where it already refuses.** A worker is
  a long-running process of the same application (`OPS-R01`), and one that started over a stale
  schema would fail every pass it ran rather than say what was wrong once. The question is asked in
  `main` rather than in `build`, because `build` is the composition root the tests and the stack both
  use for an *app* — and because a bad setting already refuses there, so the two refusals print the
  same sentence to the same place and answer the same status.
- **The ledger's row is per revision, not per run.** `OPS-S07` says "one migration record exists"
  after a second run; a row per run would make that false, and a row per revision makes "applying the
  same migration twice changes nothing" a fact of the primary key rather than a discipline.
- **The record is written between the migrations and the grants, and the revision is read back out of
  `alembic_version`.** Between, because the record belongs to the migration and the grants belong to
  the application's role; read back, because the ledger should say what the database *is* rather than
  what this build hoped it would become (a `stamp` or a partial chain would show the difference).
- **The runbook's upgrade section is section 2, not an appendix.** A runbook is read in the order an
  operator acts, and "start it", "upgrade it", "put it behind a proxy" is that order. The three
  sections after it were renumbered, and the file's own promise ("four of the sections below are
  required by a requirement") was updated with them.
- **`tests/support/database.py` gained two keywords rather than a second harness.** An out-of-date
  database is one the same migrations stopped short of the head, and a stopped one is a database
  really dropped: both need a database of the file's own, which `suffix=` names and `revision=`
  builds. Two extra databases per run of that file is the cost, and it is the price of testing
  `OPS-S06` and `OPS-S09` against real states rather than a port that refuses.
- **`0018`'s check bound is 32 characters** because that is Alembic's own `varchar(32)` on
  `version_num`, which this repository has now hit twice; a longer revision is one Alembic could
  never have written down, so it is not one this table should hold either.

**Runs, in order, quoted from the watcher's status files.**

```
p9-9.2-red1    exit=1  ruff: six E501s of mine in the new test files, so no test ran at all
p9-9.2-red2    exit=1  mypy: "Found 8 errors in 2 files" — four naming what does not exist yet
                       (`expected_revision` twice, and the two missing modules), four of mine
                       (the `uvicorn` patch twice, and `run_sync`'s keyword twice)
p9-9.2-green1  exit=1  ruff: "Found 3 errors" — a 102-character signature, a 102-character
                       docstring, and an import left unused by the change above it
p9-9.2-green2  exit=1  ruff clean; mypy: "Found 4 errors in 2 files" — the exception name reused in
                       both roots, and the unreachable statements after it
p9-9.2-green3  exit=1  ruff and mypy clean; "3 failed, 19 passed, 1 warning in 1.49s" — two async
                       tests with no anyio marker, and a synchronous support helper called inside a
                       running loop
p9-9.2-green4  exit=0  "All checks passed!", "580 files already formatted", "Success: no issues
                       found in 580 source files", "22 passed in 1.42s"
p9-9.2-green5  exit=0  "45 passed in 1.04s" — every file the shared changes reach
p9-9.2-green6  exit=0  "21 passed in 2.26s" — the two other files that read a health route, so that
                       nothing which asks the process about its health was left unchecked
p9-9.2-ops1    exit=0  "2 passed in 34.94s" — the real stack, whose instance now refuses to start
                       against a schema it does not expect
p9-9.2-green7  exit=0  "22 passed in 1.44s" — again after the last change to the migration adapter,
                       which is the file the step and the start both run through
p9-9.2-ops2    exit=0  "2 passed in 33.41s" — the stack again, which is the only place the grant
                       block (and so the ledger's revoke) really runs
p9-9.2-scen    exit=1  "OPS-S10" … "OPS-S31 has no test named after it", 22 of them: S01 to S09 are
                       covered, and the rest are slices 9.3 to 9.7's, exactly as the slice list says
```

**Next:** slice 9.3 — the four jobs, the one-at-a-time lock across two workers, the missed run caught
up once, and the failure record (`OPS-S10` to `S13`).


### Phase 9, slice 9.3 — the worker's jobs, and the machinery around them

**The decision that shaped this slice (D24), and it was the user's.** Slice 9.3 is "the worker's four
jobs" (`OPS-R12`), and two of the four are the backup and the retention pass — whose *work* is
`OPS-R17` to `R22`, which the plan gives to 9.4. Asked which way to resolve that, the user chose: the
machinery over the two jobs that exist (the daily sync and the insights run), with the backup and the
retention entries joining the schedule in 9.4 beside the dump and the retention policy they call, and
`OPS-S10`'s backup half tested there. So `OPS-S11` to `S13` are covered whole by this slice, `OPS-S10`
by its sync half, and `OPS-R12`'s four jobs are complete when 9.4 lands.

The alternative the user did not take was to build the four-job worker now with the two missing jobs'
work declared as ports 9.4 implements, which would have meant a pass that recorded runs of jobs it
could not run. The schedule is a list for exactly this reason: `build_the_days_work` hands
`RunTheScheduledJobs` two `ScheduledJob`s today, and 9.4 hands it four.

**What was built.**

- **`0019_job_runs`** — the record `OPS-R15` asks for: `id`, `job` (one of `OPS-R12`'s four names, and
  nothing else), `started_at`, `finished_at`, and `failure` (nullable, and never blank), with
  `finished_at >= started_at` and an index over `(job, started_at)` for the one read a pass makes.
  Nothing is keyed to a household: a job is the instance's. The migration's docstring says why the
  four names are written out here rather than imported — a migration is a snapshot — and nothing is
  keyed to a household.
- **`operations/domain/jobs.py`** — the four rules that need no database: `JobName` (the four names),
  `NotRun` (the three reasons a job was not run), `JobRun` and `JobOutcome` (the record, and what a
  pass came to), `the_reason_it_is_not_owed` (`OPS-R14`), `advisory_key_for` (`OPS-R13`),
  `the_words_of_a_failure` (`OPS-R15`) and `THE_CATCH_UP_WINDOW` (the fifteen minutes `OPS-R14`
  names).
- **`operations/adapters/job_runs.py`** — `SqlJobRuns` (`record` and `the_last_run_at`, the two halves
  of one fact, as the sync's and insights areas' run repositories have) over a poolless engine, and
  the area's first database of its own (`SqlJobsDatabase`, `create_jobs_database`).
- **`operations/adapters/locks.py`** — `PostgresJobLock`: `pg_try_advisory_lock` on a dedicated
  poolless connection, held for as long as the job runs and released both explicitly and by the
  connection going. `false` is an ordinary answer, because `OPS-R13` asks the second attempt to do
  nothing rather than wait.
- **`operations/adapters/tables.py`** — the area's tables as the application sees them: `job_runs`,
  and `migration_records`, which slice 9.2 built and nothing declared (`tests/integration/operations/
  test_schema.py` is where the two are held against the migrations that made them).
- **`operations/application/jobs.py`** — `ScheduledJob` and `RunTheScheduledJobs`: one pass over the
  jobs it is handed, in order, doing four things around each — the owed check (`OPS-R14`), the lock
  (`OPS-R13`), the work (`OPS-R12`) and the record (`OPS-R15`).
- **`operations/application/ports.py`** — five new ports: `JobWork`, `JobRuns`, `JobLock`,
  `TheHouseholdToScheduleFor`, and the `Repositories`/`JobsDatabase` pair this area's transaction
  shape needs.
- **`identity/adapters/schedule.py`** — `TheHouseholdToScheduleFor`: the zone the jobs' times are
  computed in and the hour they are computed from (`OPS-R16`), read from the household's own row
  (`SPD-R06`, `SYN-R21`).
- **`spendle/operations/adapters/migrating.py`** — a third right taken back: `REVOKE UPDATE, DELETE ON
  job_runs`, beside the trail (`IDN-R52`) and the ledger (`OPS-R07`), because a record of what a
  worker did is the instance's history and not the application's to edit.
- **`entrypoints/worker.py`** — `TheDaysWork` gained `scheduled: RunTheScheduledJobs` and its `__call__`
  is the pass; `build_the_days_work` builds the two entries, the jobs' database, the lock and the
  household crossing; `PASS_SECONDS`'s comment now names `OPS-R14`'s window and why five minutes is
  inside it.
- **`docs/operations.md` section 3, "What runs by itself"** — the jobs, the hour they run at and in
  whose zone, the lock, the catch-up, the record, the query an operator runs to read it, and that the
  application may not delete those rows. Sections 4 to 6 renumbered.
- **Tests**: `tests/unit/test_jobs.py` (the four rules, including the four lock keys written out as
  golden values and the pass interval held against the window); `tests/integration/operations/
  test_the_days_jobs.py` (the four scenarios over the real database and the fake bank);
  `tests/integration/operations/test_schema.py` (the area's two tables); and
  `tests/support/jobs.py` (the worker's own composition, a pass, and the rows it leaves).

**RED, and it took five runs because the first four found only my own mistakes.**

```
p9-9.3-red1  exit=1  ruff: 32 E501s of mine across the three new test files, so no test ran at all
p9-9.3-red2  exit=1  twelve more: E501s my rewrapping had itself introduced, three PT018s
                     (assertions with `and` in them), and one line in the support module
p9-9.3-red3  exit=1  two E501s left
p9-9.3-red4  exit=1  one E501 left
p9-9.3-red5  exit=1  ruff "All checks passed!", "584 files already formatted", and mypy: "Found 12
                     errors in 4 files" — `spendle.operations.adapters.tables` and
                     `spendle.operations.domain.jobs` do not exist, and `TheDaysWork.__call__`
                     answers nothing, so a pass's outcomes have no type yet. This is the RED.
```

**My own mistakes, each found by a run rather than by reading.**

- **32 E501s in the first RED and twelve more in the second, all of them prose I had just written** —
  this repository wraps prose by hand, and `ruff format` does not.
- Three assertions of the form `assert x is not None and y is None`, which `PT018` reads as two claims
  in one: split into two.
- In the third and fourth RED runs, my *fixes* were themselves over 100 characters, twice.
- **50 E501s in the first GREEN**, across the seven new source files, plus one `I001` (the import block
  of `application/jobs.py`).
- One file `ruff format` wanted reformatted: a `CheckConstraint` call split over three lines that fits
  on one.
- **I made the same mistake again in this very note, and a run caught it.** The fenced block that
  quotes the offending line began with the setting's name, and the search reads `PLAN.md` too
  (`p9-9.3-green7`: "1 failed, 1013 passed in 101.59s", the one failure the same `OPS-S03` test). The
  line is quoted with its file name in front of it now, exactly as the failure message prints it, so
  no line of this file begins with a credential setting's name.
- **Two assertions of mine were wrong, and a run found them.** `job_run_rows` orders by
  `(started_at, job)`, and both jobs of one pass run at the *same* pinned instant, so the two rows come
  back INSIGHTS-then-SYNC — alphabetically — while my assertions expected the order the schedule runs
  them in. They are mappings now, with a comment saying that the order within one instant is not
  something either scenario claims. (`p9-9.3-green3`: "2 failed, 13 passed in 5.11s".)

**One failure that was not this slice's, found by running wide.** `p9-9.3-green5` ran the whole unit
suite and three integration directories ("1 failed, 1013 passed in 102.27s"), and the failure was
`tests/unit/test_settings.py::test_OPS_S03_no_committed_file_holds_a_credential_of_its_own`: the
credential search of `OPS-S03` walks every file it can read, and it found this in the file slice 9.2
wrote —

```
backend/tests/integration/operations/test_migration_and_health.py: DATABASE_OWNER_URL=database.url, DATABASE_URL=database.url
```

A line that *begins* with a setting's name is what that search reads as somebody having written a
value down, and 9.2's `environment_with(DATABASE_OWNER_URL=…, DATABASE_URL=…)` call wraps exactly
that way. No 9.2 run reached that file — its slice runs named only the files its changes touched — so
it was found here, by the wide run, and repaired here rather than left: the two addresses are now one
named mapping handed to the reader, with the reason written beside it. The search's assertion was not
touched, and nothing was added to its exception table, which its own docstring says is meant to stay
short.

**Readings taken, and why.**

- **The lock is PostgreSQL's advisory lock rather than a row, because a row would need a rule for the
  worker that died holding it.** A timeout, or a column of who is holding what for a later worker to
  judge, is a rule no requirement gives this application; an advisory lock is held by a *session*, so
  the server releases it when the connection goes — whether the worker released it or the process was
  killed — and the next pass takes the job as if the crash had never happened. The key is derived from
  the job's name (hashed with this application's own prefix, first eight bytes, signed) rather than
  kept in a table, because two processes have to compute the same number with nothing passed between
  them; the four keys are pinned as golden values in the unit test, so a worker that computed a
  different one fails a test rather than double-running a household's jobs.
- **The day rule is stated a third time rather than shared.** The sync's and the insights rules are
  about their own records — a connection's last attempt, the engine's runs — and this one is about the
  *invocation*, which is the machinery's own fact. The machinery may not reach into another area's
  domain (`PLAN.md` section 3), and what the three genuinely share is already shared: `today_at`.
- **A job's own answer is ignored by the pass.** The sync's answer is the run it made (`SYN-R47`) and
  the engine's is what its day came to (`INS-R09`), and each belongs to the area that made it. What
  the record holds is that the job was invoked, when, and how it went — which is what keeps
  `application/jobs.py` free of every job's domain, and the reason a third job costs an entry rather
  than a change here.
- **A failure is caught here, though the sync's own pass deliberately re-raises what it does not
  know.** `SYN-R28` wants a pass that does not describe a broken household as healthy, and `OPS-R15`
  wants the opposite for a job: recorded, and no stop. Both are quoted in the module, because a
  reader who knows one will wonder about the other.
- **One row per run, written when the run has ended, with both of its instants from the clock.** A job
  running right now is a job with no row — `OPS-R13`'s lock is what says a run is in flight — and a
  run that failed is still a run, so the row is written outside the `try`. A failure in *that* write
  is not caught: a pass that cannot record what it did has nothing left to say.
- **The record is the application's to read and not to change.** `UPDATE` and `DELETE` are taken back
  from the application's role beside the trail (`IDN-R52`) and the ledger (`OPS-R07`), which is why
  the runbook can tell an operator that nothing deletes these rows.
- **`job_runs` holds `OPS-R12`'s four names from the migration, and its declaration is what the schema
  test holds against it.** A migration is a snapshot, so the four are written out there rather than
  imported; the table's SQLAlchemy declaration in `adapters/tables.py` is the application's view, and
  the schema test is what keeps the two from drifting.
- **`migration_records` gained its declaration here, a slice after it was built.** 9.2 made the table
  in a migration and declared it nowhere, so nothing held its checks; the schema test is where an
  area's tables are held against its migrations, and an undeclared table is one nothing checks.
- **`OPS-S11`'s test holds the first worker's run inside its own retry wait.** The bank's dropped call
  is `SYN-R42`'s and the wait is the sleeper seam, so the second pass really arrives while the first
  is running: a test that let the first pass finish would pass with the lock deleted, which is the one
  thing a test of a lock must not do.
- **`OPS-S13`'s failing job is a real failure of real code**, not a job injected for the test: the
  worker is run with a key that is not the one the connection was stored with, which is `SYN-R33`'s
  re-attach state, and the sync job raises `CredentialUnreadable` out of its own read — before the
  bank is called and before any run is written, which the test asserts by finding the run history
  empty.
- **The runbook gained a section with no requirement behind it, and its own introduction says so.**
  `OPS-R12` to `R16` have no documentation half; what an operator reads about the worker is worth
  having anyway, and the file's promise ("four of the sections below are required by a requirement")
  is now true by its own words rather than by implication.
- **`PASS_SECONDS` is held against `THE_CATCH_UP_WINDOW` by a unit test.** "Within fifteen minutes of
  the next start" is a property of the code — a pass every five minutes, and the first pass at once —
  rather than a sentence in a comment somebody can later make false.

**Stated plainly, with the code.**

- **Two of `OPS-R12`'s four jobs run under the machinery, and the other two are 9.4's** (D24). The
  backup and the retention pass are `OPS-R17` to `R22`, which is 9.4's work; their entries join the
  schedule there, beside the dump and the retention policy they call. `OPS-S10` is covered by its sync
  half here, and by its backup half in 9.4.
- **The household has one schedule hour today, and the schedule reads it for both jobs.** A backup
  hour is not a column of the household's row yet: it arrives with the jobs that are timed by it
  (9.4), and 9.7 is where `OPS-R32`'s settings expose it. Until then `TheHouseholdToScheduleFor`
  answers the zone and the sync hour, and both entries are owed at it.
- **Nothing serves `job_runs` over HTTP.** No requirement asks for a screen or a route of it — 9.8's
  approved mocks have no jobs page — so an operator reads the row through the query in the runbook and
  the failure through the worker's log, which is what `OPS-S13`'s "when the worker is read" means
  here.

**Runs, in order, quoted from the watcher's status files.**

```
p9-9.3-red1    exit=1  ruff: 32 E501s of mine, so no test ran at all
p9-9.3-red2    exit=1  twelve more: E501s, three PT018s, one line in the support module
p9-9.3-red3    exit=1  two E501s left
p9-9.3-red4    exit=1  one E501 left
p9-9.3-red5    exit=1  ruff clean; mypy: "Found 12 errors in 4 files" — the table and the domain
                       module do not exist, and the pass answers nothing. The RED.
p9-9.3-green1  exit=1  ruff: "Found 50 errors" — E501s across the new source files, one I001
p9-9.3-green2  exit=1  ruff clean; ruff format --check: one CheckConstraint call that fits on one line
p9-9.3-green3  exit=1  ruff, format and mypy clean; "2 failed, 13 passed in 5.11s" — two assertions
                       of mine that assumed the schedule's order rather than the reader's
p9-9.3-green4  exit=0  "All checks passed!", "590 files already formatted", "Success: no issues found
                       in 590 source files", "15 passed in 5.12s"
p9-9.3-green5  exit=1  "1 failed, 1013 passed in 102.27s" — the whole unit suite and three integration
                       directories, and the one failure was 9.2's (the credential search above)
p9-9.3-green6  exit=0  "56 passed in 6.49s" — the settings search, the operations directory and the
                       new unit file, with that repaired and nothing weakened
p9-9.3-ops1    exit=0  "2 passed in 36.09s" — the real stack, whose worker now runs its jobs under
                       the lock and records them in the table the migration added
p9-9.3-green7  exit=1  "1 failed, 1013 passed in 101.59s" — the wide run again, and the failure was
                       mine: this note quoted the offending line so that it began with the setting's
                       name, and `OPS-S03`'s search reads `PLAN.md` too
p9-9.3-green8  exit=0  "60 passed in 6.56s" — the search, the docs tests, the operations directory and
                       the new unit file, after that line was quoted with its file name in front
p9-9.3-scen    exit=1  "OPS-S14" … "OPS-S31 has no test named after it", 18 of them: S01 to S13 are
                       covered, and the rest are slices 9.4 to 9.7's, exactly as the slice list says
p9-9.3-green9  exit=0  "35 passed in 0.71s" — the credential search once more, after this note's own
                       runs block was written into it, since that search reads `PLAN.md` too
```

**Next:** slice 9.4, the backup and the retention pass — `OPS-S14` to `S17`: the dump and the manifest
with the version, the revision, the time and the SHA-256; on demand by a command and daily at the
household's backup hour; the last fourteen kept and older ones deleted, never the newest; the
credential only in its encrypted form and the key nowhere in the backup, with the documentation
saying where the key is kept; and a backup that cannot be written recorded as a failure that deletes
nothing. It also adds the two remaining entries of `OPS-R12`'s schedule and the household's backup
hour that times them, which is where `OPS-S10`'s backup half is tested (D24).


### Phase 9, slice 9.4 — the backup, the retention pass, and where a backup lands

**The two decisions this slice turned on.** `OPS-R17` says a backup holds "a full database dump", and
D20 had already settled *how* one is taken (`pg_dump`, from a pinned `postgresql-client-16` in the
backend image) — but not where the tool has to be for a test to run it, and not where a backup lands.

- **D25, and it was the user's.** The pinned client also goes into the **test toolchain image** (a new
  `docker/backend-tools.Dockerfile`, the same base, the same apt repository), so the scenarios that
  need a real dump are ordinary integration tests. The three options put to the user were: give the
  integration toolchain the client; put those scenarios in the ops group against the real
  `postgres-test`, leaving the integration suite driving a two-of-four schedule that the process does
  not build; or ship the machinery now and let 9.5's round trip prove the dump, which would leave
  `OPS-S14` and `OPS-S16` without a test until then. The user chose the first. Two consequences are
  written down where they bite: `scripts/tool.sh` now passes `--build` for every backend command (the
  image is built rather than pulled, and a `run` would reuse a stale one — the trap `scripts/test-ops.sh`
  had already recorded for its own image), and `tests/unit/test_compose.py` holds *both* Dockerfiles to
  installing the pinned client, so the two cannot drift apart silently.
- **D26, which is mine and is stated here as such.** A backup lands in the Compose **named volume**
  `backups`, mounted at `/backups` in the worker, named by a new `BACKUP_DIR` setting (default
  `/backups`, declared in `.env.example` as `OPS-R03` requires). A named volume rather than a bind
  mount for a reason that is about ownership: the backend image runs as uid 10001, and Docker gives a
  *fresh* named volume the ownership of the image's directory — so the image's `mkdir -p /backups &&
  chown spendle:spendle /backups` is what makes the destination writable, and an operator does not have
  to `chown` a host directory to a uid they have never met. The files outlive the container and the
  runbook tells an operator how to copy one off the machine (`docker compose cp`).

**What was built.**

- **`operations/domain/backups.py`** — `TheManifest` (`OPS-R17`: version, revision, time, SHA-256, as
  JSON), `Backup`, `the_checksum_of`, `the_name_of_a_backup`, `the_ones_to_delete` (`OPS-R19`),
  `the_address_a_tool_is_given` (`OPS-R37`), and `KEEPING = 14`.
- **`operations/domain/errors.py`** (new module) — `TheDumpCouldNotBeTaken`,
  `TheBackupCouldNotBeWritten` (`OPS-R22`), `TheRevisionCouldNotBeRead`. None is a browser's refusal:
  the two surfaces that meet them are the command line (which prints the sentence and exits non-zero)
  and the worker's record of a failed run (`OPS-R15`), which is what "recorded as a failure" means.
- **`operations/adapters/backups.py`** — `TheBackupsInADirectory`: the pair of files one backup is,
  written dump-first and manifest-last, so a manifest on disk is the marker that says a backup
  finished.
- **`operations/adapters/dumping.py`** — `PgDump` and `the_command_for`: a subprocess, plain SQL, no
  owner, no ACLs, `--no-password`, and the password in the child's environment rather than in an
  argument.
- **`operations/adapters/version.py`** — `the_version_of_spendle`, which is the installed
  distribution's version rather than a string in a module.
- **`operations/adapters/schema.py`** — `TheRecordedRevision`, the third reader of the one query that
  module is about: a manifest has nowhere to report a revision it could not read, so this one refuses.
- **`operations/application/backups.py`** — `TakeABackup` and `KeepTheLastFourteen`, each the whole of
  one of `OPS-R12`'s jobs.
- **`entrypoints/the_backups.py`** — the assembly both roots use, so the command's backup and the
  worker's job are the same backup.
- **`entrypoints/worker.py`** — the schedule's four jobs, `TheDaysWork` unchanged in shape.
- **`entrypoints/cli.py`** — `spendle backup` (`OPS-R18`).
- **`identity/`** — `backup_hour` on the household (domain, errors, tables, adapter, setup), and
  `TheHouseholdToScheduleFor` now answers three plain values.
- **`operations/domain/jobs.py`** — `TheHouseholdsHours`, which is where "which hour times which job"
  lives.
- **`0020_a_household_backup_hour.py`**, `.env.example`, `docs/operations.md` (a new section 4, with
  the sections after it renumbered), `docker/backend.Dockerfile`, `docker/backend-tools.Dockerfile`,
  `docker-compose.yml`, `scripts/tool.sh`, `scripts/check.sh`, and the tests.

**The RED, and it took three runs because the first two found only my own work.**

```
p9-9.4-red   exit=1  15 ruff errors, all mine: twelve E501s of prose I had just written, plus an
                     unused import in tests/unit/test_backups.py
p9-9.4-red2  exit=1  ruff "All checks passed!" and 13 E501s under `ruff format --check`: six of my
                     files ended with the wrong number of blank lines, which the formatter fixed
p9-9.4-red3  exit=1  ruff "All checks passed!", "593 files already formatted", and mypy: "Found 13
                     errors in 5 files" — `spendle.operations.domain.backups`,
                     `operations/adapters/backups`, `adapters.dumping`, `adapters.version` and
                     `operations/domain.errors` do not exist, `Settings` has no `backup_dir` and
                     `spendle.operations.domain.jobs` has no `TheHouseholdsHours`. This is the RED.
```

**My own mistakes, each found by a run rather than by reading.**

- The 15 lint findings and the 13 formatter findings above, all in test files I had just written: this
  repository wraps prose by hand at 100 columns and `ruff format` decides blank lines, and I got both
  wrong. `ruff format` then rewrote six files, which is the only thing that formats anything here.
- **13 more E501s in the source files** in the first GREEN run (`p9-9.4-green1 exit=1`), across
  `the_backups.py`, `worker.py`, `schedule.py`, `adapters/backups.py`, `dumping.py`, `schema.py`,
  `application/jobs.py` and `domain/backups.py` — every one of them a line of prose I had written a
  character or two too long, in a file I was writing *because* the documentation of a decision is part
  of the change.
- **Two test faults of mine, and each was a test that could not have passed.** `p9-9.4-green2 exit=1`
  ("2 failed, 119 passed"): the compose test asserting the `backups` volume used a regex that matched
  nothing (`^volumes:\s*$` with `\s*` able to swallow the newline), so it claimed the file declared no
  volume at all; and `OPS-S17`'s test passed `BACKUP_DIR` where the support helper already sets it, so
  the call died with "got multiple values for keyword argument". `p9-9.4-green3 exit=1` ("1 failed, 120
  passed"): with that fixed, `OPS-S17`'s pass answered nothing at all — the test had never set the
  household up, and a pass with no household has nothing to schedule. Both are mine; neither was a
  defect of the application, and the assertions were not weakened to get past them.
- The first `.status` and `ruff format` invocation I made was **stopped by the shell** (`[1]+ Stopped`),
  so the formatter never ran and the next check still said "4 files would be reformatted". I read the
  check's output rather than the run's exit and re-ran it in a form that reported its own exit status.

**A gap in the gate itself, found by running the gate's own pytest step, and repaired here.**
`p9-9.4-wide exit=1` ran the whole suite the way `scripts/check.sh` runs it ("1 failed, 1531 passed, 2
errors in 61.60s"), and the two errors were at the *setup* of both tests in
`tests/docker_stack/test_the_instance_comes_up.py`: their module fixture reaches for a Docker daemon,
and the toolchain container the gate runs pytest in has no socket. `tests/docker_stack/__init__.py`
says in as many words that "the plain pytest run of the gate leaves that marker out" — and
`scripts/check.sh` never passed `-m "not docker_stack"`, so it did not. No slice's targeted runs had
ever collected those files, so nothing had noticed since the group arrived in 9.1, and the phase gate
at 9.8 would have failed on it. The step now carries the filter and
`tests/unit/test_scripts.py::test_check_shs_pytest_step_leaves_the_docker_stack_tests_out` holds the
file to it (and holds `scripts/test-ops.sh` to running the marker). The one *failure* in that same run
was `test_DSH_S08_the_dashboard_answers_a_year_of_history_inside_the_budget` — "the screen's seven
panels took 3.29 seconds" against a two-second budget, under thirty parallel workers and a Docker
build. It is a timing claim, so it was re-run on its own (`p9-9.4-perf exit=0`: "1 passed in 2.44s")
and again in the whole suite with the marker filter in place (`p9-9.4-wide2 exit=0`: "1533 passed in
61.24s"). It is recorded here rather than hidden: a budget asserted under a loaded machine flakes, and
nothing about this slice made it slower.

**Readings taken, and why.**

- **The manifest is the marker that a backup finished.** `OPS-R22` says a backup that cannot be written
  "SHALL NOT delete an older backup as if it had succeeded". Rather than a flag or a rule somebody has
  to remember, the dump is written first and the manifest second, and *a backup is a dump with a
  manifest*: a half-written pair is not counted by the retention rule, so the count is what it was and
  nothing is deleted. `OPS-S17`'s test arranges exactly this — fourteen backups and a destination that
  cannot be written, one short of the fifteen that would have pruned the oldest — so a rule that
  deleted anything would be caught.
- **The newest is excluded by construction, not by a check.** `the_ones_to_delete` sorts newest-first
  and answers from the fourteenth position on, so the newest is not in the answer however many backups
  there are; the test reads the newest's bytes back rather than counting files, because a rule that
  deleted the wrong end of the list would leave fourteen files behind just as happily.
- **`--format=plain`, `--no-owner`, `--no-acl`.** `OPS-R17` asks for a dump an operator could restore
  by hand, and the restore of `OPS-R25` runs the migration step afterwards, which is what creates the
  roles and the grants again — so an owner or a grant naming `spendle_app` in the dump would be a
  statement about a role that may not exist yet. Being plain text is also what makes `OPS-S16`'s
  inspection possible at all: the test reads the dump and looks for the Access URL and for the key.
- **The password is not an argument.** The application's address carries the asyncpg driver (libpq
  refuses it) and a password (which `ps` would show to every process on the machine). Both come off in
  `the_address_a_tool_is_given`; `pg_dump` gets a libpq address on its command line and `PGPASSWORD` in
  its environment, and `--no-password` means it never stops to ask a question no container could answer.
- **A revision a manifest cannot read is a backup not taken.** The readiness probe *reports* a revision
  it could not read (`OPS-R11`) and a start refuses; a manifest has nowhere to report to, so
  `TheRecordedRevision` refuses, and the failure is the job's (`OPS-R15`) or the command's sentence.
  The revision is read *before* the dump and the write after it, for the same reason: the cheap facts
  first, the expensive one once they are in hand.
- **Which hour times which job is a rule of the operations area.** `OPS-R32` names two hours, not four,
  so `TheHouseholdsHours.hour_of` is where they are mapped onto the four jobs — the insights run keeps
  the sync hour (`PLAN.md` section 7, 7.4g3's decision) and the backup and the retention pass take the
  backup hour. The household crossing answers three plain values instead, the shape every crossing here
  has (`TheHouseholdOfTheDay`, `TheHouseholdForTheInsights`): no area hands another a record of its own
  domain. `tests/unit/test_jobs.py` asks every name in `JobName`, so a fifth job added without a
  decision about its hour fails a test rather than quietly running at the backup's.
- **The unit test counts backups; only the integration file reads a dump.** Retention needs backups that
  *exist* and nothing more, so `tests/support/backups.py` writes real pairs through the real writer with
  a tiny payload — and says so — while `OPS-S14` and `OPS-S16` take real dumps of a real database,
  through the command an operator runs.
- **`OPS-S16` asserts the credential is there, not only that the URL is not.** The ciphertext is read
  out of the connection's row and found in the dump, the Access URL is not in it, the key is not in it,
  and the connection's own id is — so the test cannot pass by dumping nothing at all.
- **The command takes a backup; the pass prunes.** `OPS-R19` names the retention *pass*, which is one of
  `OPS-R12`'s four jobs and runs daily at the household's backup hour. An operator who takes several
  backups by hand in one afternoon is pruned at the next backup hour rather than by the command —
  stated because it is a real behaviour somebody could be surprised by.
- **`test_settings.py` gained the one rule `BACKUP_DIR` has** — an absolute path, because a relative one
  is a different place for every process — and `.env.example` declares it, which the existing "every
  setting consumed is declared" test holds.

**Stated plainly, with the code.**

- **The tests that take a real dump need the client in the image they run in** (D25). In a checkout that
  has never built `docker/backend-tools.Dockerfile`, or on a machine whose build cannot reach
  PostgreSQL's apt repository, those tests fail on the tool rather than on the code — which is why
  `scripts/tool.sh` builds that image and why `tests/unit/test_compose.py` holds both Dockerfiles to
  installing it.
- **`OPS-S10`'s two halves are tested in two places, and the file says which is which.** The three
  tests about the lock, the catch-up and the failure record give the household one hour — 06:00 for
  both of `OPS-R32`'s settings — so that the rule is what they are about; the backup test builds an app
  with `DEFAULT_BACKUP_HOUR` untouched, so 03:00 answers against the sync's 06:00. And `jobs.a_pass`
  puts a pass's backups in a directory of the test's own (`/tmp`, since no test process has the
  container's `/backups`), which is what lets those tests run a pass that includes the backup at all.
- **Nothing prunes by hand and nothing restores yet.** The restore is 9.5's (`OPS-R23` to `R26`), with
  the manifest's checksum and revision as its first two checks — which is why the manifest carries
  exactly those facts and why the dump is text. `spendle backup` has no flag that prunes or verifies
  beyond printing the checksum.

Runs, in order, quoted from the watcher's status files:

  p9-9.4-build   exit=0  the test toolchain image, built from the new Dockerfile: 20 seconds
  p9-9.4-red     exit=1  ruff: 15 findings, all mine (twelve E501s and an unused import)
  p9-9.4-red2    exit=1  ruff clean; `ruff format --check`: 6 files of mine to reformat
  p9-9.4-red3    exit=1  ruff and format clean; mypy: "Found 13 errors in 5 files" naming the five
                         missing modules, `Settings.backup_dir` and `TheHouseholdsHours`. The RED.
  p9-9.4-green1  exit=1  ruff: "Found 13 errors" - E501s across the new source files
  p9-9.4-green2  exit=1  ruff, format and mypy clean; "2 failed, 119 passed in 9.76s" - two tests of
                         mine that could not have passed (the compose regex; BACKUP_DIR twice)
  p9-9.4-green3  exit=1  "1 failed, 120 passed in 9.67s" - OPS-S17's pass answered nothing, because
                         that test never set the household up
  p9-9.4-green4  exit=0  "All checks passed!", "600 files already formatted", "Success: no issues found
                         in 600 source files", "121 passed in 9.75s"
  p9-9.4-wide    exit=1  "1 failed, 1531 passed, 2 errors in 61.60s" - the 2 errors were the
                         docker_stack tests the gate's step never excluded, and the failure was the
                         dashboard budget under load
  p9-9.4-perf    exit=0  "1 passed in 2.44s" - that budget, on its own
  p9-9.4-wide2   exit=0  "1533 passed in 61.24s" - the whole suite, with the gate's own marker filter
  p9-9.4-ops1    exit=0  "2 passed in 49.65s" - the real stack, whose backend image was rebuilt with the
                         client: `pg_dump` 16.16 and `/backups` owned by uid 10001, read back from the
                         image after the run
  p9-9.4-scen    exit=1  "009-operations.md: OPS-S18 has no test named after it" and thirteen more:
                         S01 to S17 are covered, and the rest are slices 9.5 to 9.7's

Next is slice 9.5: the restore (`OPS-S18` to `S20`) — the manifest's checksum and the schema revision
checked before anything is written, a database that already holds rows refused unless it is told to
replace them with the member and transaction counts named, the migration step run afterwards with the
counts reported, and the round trip exercised against the real Docker setup (`OPS-R26`), comparing the
restored data with the original row for row.

### Phase 9, slice 9.5 — the restore, and the round trip against the real stack

`OPS-S18` to `S20`, `OPS-R23` to `OPS-R26`.

**The decision this slice turned on was the user's, and it amended D20.** D20 (the user's, of
2026-12-05) said a dump "is made with `pg_dump` and restored with `pg_restore`", but 9.4 shipped
`--format=plain` — a text dump, which `pg_restore` *refuses*: it takes the custom and tar formats and
answers a text one with "input file appears to be a text format dump. Please use psql." The tool for
a text dump is `psql`, and it is in the very same pinned `postgresql-client-16` D20 installs. So the
fork was put to the user, with three options: replay the text dump with `psql` and amend D20's second
half; take custom-format dumps so `pg_restore` is what D20's words say, which would reopen 9.4's
`OPS-S16` test (it reads the dump as *text* and looks for the encrypted credential in it), the
runbook's read-it-and-`sha256sum`-it text and the committed dump artifacts; or keep the text dump and
add `--clean --if-exists` to `pg_dump` so the dump drops what it replaces itself — still `psql`, but a
dump that deletes things when replayed, and 9.4's artifacts changed again. **The user chose `psql`**,
which is recorded as **D27** with those three options and the reason each other one was not taken.

**But before the question, the fact was measured rather than assumed.** A plain PG16 dump was taken
in the throwaway test database and read: it opens with `\restrict <token>` and closes with
`\unrestrict` — psql's own meta-commands — it carries no `CREATE SCHEMA public`, and replaying it over
a database that already has its tables fails on the first `CREATE TABLE` (`relation "t" already
exists`, exit 3). And `psql -1` with a `DROP SCHEMA public CASCADE; CREATE SCHEMA public;` preamble
followed by the same dump on stdin, with `ON_ERROR_STOP=1` and the password in `PGPASSWORD`, loaded it
and answered `count(*) from t` = 2. That is why the restore empties the schema and replays the dump in
one transaction, and why `--single-transaction`, `--set=ON_ERROR_STOP=on` and `PGPASSWORD` are three
of the command's own facts rather than choices made in the abstract.

**What was built.**

- **`operations/domain/restoring.py`** (new) — `WhatADatabaseHolds` (the two counts, and whether it
  holds nothing at all), `the_refusal_for_a_dump` (`OPS-R23`: the checksum, then the revision, each
  answering a sentence or nothing), `the_refusal_for_a_database_that_holds` (`OPS-R24`) and
  `the_count_of`, which the refusal and the report both use so the number an operator refused on and
  the number they read afterwards are the same words.
- **`operations/domain/errors.py`** — `TheBackupCannotBeRead` (the path is not one backup's two
  files), `TheRestoreWasRefused` (the checks, before anything is written) and `TheDumpCouldNotBeLoaded`
  (what `psql` said).
- **`operations/application/restoring.py`** (new) — `RestoreABackup` and `RestoreReport`: read, check,
  count unless told to replace, load, run the migration step, count again. It *calls*
  `RunTheMigrationStep` rather than reimplementing the step's order: `OPS-R25` says a restore "SHALL
  run the migration step afterwards", and that step is 9.2's, whose four calls (role, migrations,
  record, grants) a second copy here could only drift from.
- **`operations/application/ports.py`** — `TheBackupOnDisk` (`read`), `TheDatabaseToLoad` (`loaded`)
  and `TheCountsInTheDatabase` (`counted`).
- **`operations/adapters/backups.py`** — `TheBackupAtAPath`: one backup read from the path an operator
  typed, with the manifest looked for beside it, and a path that is not a `.dump` refused by name.
- **`operations/adapters/loading.py`** (new) — `Psql` and `the_command_for(url)`: a subprocess, the
  dump on its *input* (so nothing is written to a temporary file and no password is in an argument),
  `--single-transaction`, `ON_ERROR_STOP=on`, and the schema emptied first.
- **`operations/adapters/counts.py`** (new) — `TheCountsInTheDatabase`: `members` and `transactions`,
  counted by the database, with `to_regclass` asked first so a database the migrations have never
  touched answers zero rather than failing.
- **`operations/adapters/migrating.py`** — `known_revisions()`, the head *and* its ancestors, read
  from the chain rather than written down, which is what makes `OPS-R23`'s revision check meaningful:
  a revision this image cannot reach from is one from another version of spendle.
- **`entrypoints/the_restore.py`** (new) — the assembly, reading `MigrationSettings` (the same two
  addresses the migration step reads) rather than the application's whole surface.
- **`entrypoints/cli.py`** — `spendle restore <dump file> [--replace]`, printing the file, the counts
  restored and the revision now reached; and the module's own account of which command reads which
  settings surface, now four commands rather than three.
- **`docker-compose.yml`** — the `backups` volume mounted read-only in `migrate` (where the owner's
  address is), so a dump can be named by its path; and `api` and `worker` now wait for the migration
  step to *complete* (`service_completed_successfully`) rather than for PostgreSQL alone, which is the
  order the runbook had been claiming in prose.
- **`docker/backend.Dockerfile`**, **`docs/operations.md`** (a new section 5, "Restoring it", with
  sections 5 to 7 renumbered), **`.env.example`** (untouched: a restore reads no new setting, because
  the dump is a *path* rather than a directory) and the tests.

**The RED, and it took four runs because the first three found only my own work.**

```
p9-9.5-red    exit=1  21 E501s of prose I had just written, across the three new test files
p9-9.5-red2   exit=1  1 E501 left; ruff otherwise clean
p9-9.5-red3   exit=1  ruff "All checks passed!", and "4 files would be reformatted, 599 files already
                      formatted" - the blank lines and line breaks `ruff format` decides
p9-9.5-format exit=0  "4 files reformatted, 599 files left unchanged"
p9-9.5-red4   exit=1  ruff, format and mypy clean of prose; mypy: "Found 6 errors in 3 files",
                      naming `TheBackupAtAPath`, `adapters.loading`, `TheBackupCannotBeRead` and
                      `domain.restoring` as missing, plus two faults of mine in the test files.
                      This is the RED.
```

**My own mistakes, each found by a run rather than by reading.**

- The 21 + 1 lint findings above, and then 22 more in the new *source* files (`p9-9.5-green1`) and 2
  after that (`p9-9.5-green2`, in `counts.py` and `errors.py`): this repository wraps prose by hand at
  100 columns, and I did not.
- **Two formatter runs** (`p9-9.5-red3`, `p9-9.5-green3`): each time `ruff format --check` said "4
  files would be reformatted", and each time the formatter's answer was the right one.
- **Two faults of my own in the tests, which mypy found.** `json.loads(...)`'s `Any` returned from a
  function declared `dict[str, str]`, and `tests.support.accounts.tables` — which that module imports
  but does not re-export — reached for as though it were part of that module's surface.
- **The `OPS-R25` test read a table the older database does not have** (`p9-9.5-green4`: "1 failed, 25
  passed": `column households.backup_hour does not exist`). The dump has to come from a database one
  revision back — that is what gives the migration step something to do — and a test that then reads
  `households` through *this checkout's* tables asks that database for a column the head revision
  adds. The fix was to write that database's rows directly, naming only columns the older revision
  has, and to assert the restored household by the values the test itself wrote.
- **The repository's own credential search caught my helper's shape** (`p9-9.5-wide`: `OPS-S03`
  flagged `DATABASE_URL=database.url,` and `DATABASE_OWNER_URL=(owner or database).url,` as values
  written into a file). The search reads an assignment at the *start of a line* as a pasted secret,
  which is exactly what those two lines looked like. They are now passed as a mapping, which is honest
  about what they are — a test's own two addresses handed to the reader — and the sentence is in the
  helper's docstring.
- **The stack's own script sent the wrong enum** (`p9-9.5-ops1`: "the account was not made", the API
  answering `422 Unprocessable Content`): `AccountType`'s values are uppercase (`CHECKING`), and I
  wrote `checking`.
- **A global flag in the wrong place** (`p9-9.5-ops3`: `unknown flag: --profile`). `--profile` belongs
  to `docker compose`, not to its `run` subcommand, so it has to come *before* `run`, and I had put it
  after.
- **One run named a test path the wrong way round** (`p9-9.5-perf`: "no tests ran in 0.01s", exit 4):
  the toolchain container works from `backend/`, so a path handed to pytest there is `tests/...`, not
  `backend/tests/...`.

**A defect in the stack that this slice's own test surfaced, and repaired here.** `OPS-S20`'s fixture
brings the instance up with `up -d --build --wait`, and one run failed it with "container
spendle-ops-the-round-trip-api-1 is unhealthy" while `migrate`, `worker` and `web` were all healthy.
Bringing the same stack up by hand and reading the API's log said why: the API **refuses to start**
over a schema that is not the one its image expects (`OPS-R06`) — it logged `spendle refuses to start:
the database records no schema revision, and this version expects 0020_a_household_backup_hour: run
the migration step`, and `restart: unless-stopped` then brought it up again once the migration step
had finished. So the order the runbook has claimed since 9.1 — "`postgres` becomes healthy, then
`migrate` runs, then `api` and `worker` start" — was not enforced anywhere: both processes depended on
PostgreSQL alone and raced the migration step, leaning on the restart policy. They now wait for it
(`depends_on: migrate: condition: service_completed_successfully`), which is what the runbook says and
what the round trip needs, and `docs/operations.md` section 1 says the order is enforced. Found by a
run, not by reading, and it is the same class of finding as 9.4's excluded-marker gap in `check.sh`.

**The one thing that failed twice and is not this slice's.** `test_DSH_S08` — the dashboard's seven
panels inside a two-second budget — took 2.45 s and then 2.73 s under `-n auto` and thirty workers
(3.29 s in 9.4's own run), and 2.21 s again on the finished tree; it passes alone
(`p9-9.5-perf2 exit=0`: "1 passed in 3.02s"). One `pytest-xdist` worker also *crashed* while running
an OFX import test (`worker 'gw4' crashed`), which passes alone (`p9-9.5-ofx exit=0`: "11 passed in
51.50s"). Both are recorded rather than hidden: a budget asserted under a loaded machine flakes, a
worker under thirty parallel processes can die, and nothing in this slice touches either area. Every
other test in the suite passed on the finished tree (`p9-9.5-wide3`: "1 failed, 1544 passed").

**Readings taken, and why.**

- **Both checks run before the database is touched, and the checksum comes first.** The checksum is a
  question about the *file* — a file whose bytes are not what its manifest says is not that backup at
  all — and the revision is a question about *this image*: `known_revisions()` is the head and its
  ancestors read from the chain, so a dump from a later spendle is refused rather than written and
  left at a schema nothing here can read. Neither check needs a connection, which is the whole of
  "before writing anything" (`OPS-R23`).
- **The schema is emptied and the dump replayed in one transaction.** A plain dump carries no `DROP`
  of its own, so replaying it over a schema with the same tables fails on the first `CREATE TABLE`
  (measured: exit 3, `relation "t" already exists`), and a `public` schema the dump does not make has
  to be made for it. `psql --single-transaction` is what makes the emptying and the load one act, so a
  dump that fails half way leaves the database exactly as it was — the promise `OPS-R23` makes about
  the checks, kept by the tool rather than by a rule in Python.
- **The dump goes in on the tool's input, not through a file.** No temporary dump is written anywhere,
  the argument list stays short enough to read, and the password travels in `PGPASSWORD` rather than in
  an argument every process on the machine can see (`OPS-R37`).
- **The counts are read after the migration step, not before the load.** `OPS-R25` says a restore
  "SHALL report the counts it restored", and the counts that matter are the ones the restored database
  holds when the command is done — read through the same adapter that answered the refusal, so the two
  sentences are about the same two numbers.
- **A database whose tables are not there holds nothing.** `OPS-R24` refuses a restore over *data*, so
  a database the migrations have never touched is one a restore may write. `to_regclass` is asked
  first, so that is an answer rather than an exception caught and decoded.
- **What an operator names is the dump.** The manifest is looked for beside it (`OPS-R17`), so a path
  that does not end in `.dump` is refused *by name*: a manifest read as though it were a dump would
  fail the checksum check afterwards with a sentence about a file nobody chose.
- **The step is called, not reimplemented.** `RunTheMigrationStep` is the four calls of 9.2 in their
  order — role, migrations, record, grants — and a second copy here could only drift from it. The R25
  test is built so this is visible: its dump comes from a database one revision *back*, so the
  restored one reaches the head only because the step ran, and the head's `backup_hour` column is the
  proof (reading it at all would fail without the step).
- **The restore reads the migration step's two addresses, not the application's surface.** It runs in
  the container given `DATABASE_OWNER_URL` because emptying a schema and replaying a dump are DDL, and
  it is given no session secret and no key for the same reason `spendle migrate` is not.

**Stated plainly, with the code.**

- **A restore replaces.** It empties `public` before the dump is replayed, so anything in the target
  database that the dump does not hold is gone. That is what `--replace` says, and what the counts
  refusal warns an operator about; there is no merge and no partial restore.
- **The instance must be restarted afterwards, and the runbook says so.** The restore empties the
  schema under a running API whose pooled connections are holding tables that were dropped and made
  again. `OPS-S20`'s round trip does the restart, and section 5 tells an operator to.
- **The restore is a command, not a route.** There is no screen: an operator runs it in the migration
  step's container, and the operations UI is 9.8's.
- **The revision a dump is at is the one its *manifest* names**, checked against the chain this image
  ships. A dump the image can reach the head from is accepted and brought forward; one it cannot (a
  later spendle's) is refused.
- **`.env.example` gained nothing this slice**, because the dump is a path rather than a directory: a
  restore reads the migration step's two addresses and an argument, and no new setting.
- **The frontend steps were not run.** Nothing under `frontend/` changed; the phase gate at 9.8 runs
  `tsc` and `vitest` again.

Runs, in order, quoted from the watcher's status files:

  p9-9.5-red      exit=1  21 E501s, all mine, in the three new test files
  p9-9.5-red2     exit=1  ruff clean; 1 E501 left
  p9-9.5-red3     exit=1  ruff "All checks passed!"; "4 files would be reformatted"
  p9-9.5-format   exit=0  "4 files reformatted, 599 files left unchanged"
  p9-9.5-red4     exit=1  mypy: "Found 6 errors in 3 files", naming the four things that do not exist
                          and two faults of mine in the tests. The RED.
  p9-9.5-green1   exit=1  ruff: 22 E501s across the new source files
  p9-9.5-green2   exit=1  ruff: 2 E501s left, in `counts.py` and `errors.py`
  p9-9.5-green3   exit=1  ruff clean; "4 files would be reformatted"
  p9-9.5-format2  exit=0  "4 files reformatted, 604 files left unchanged"
  p9-9.5-green4   exit=1  "1 failed, 25 passed in 2.02s" - my R25 test read `households` through this
                          checkout's tables from a database at the previous revision
  p9-9.5-green5   exit=0  "All checks passed!", "608 files already formatted", "Success: no issues
                          found in 608 source files", "26 passed in 2.26s" - the slice gate
  p9-9.5-wide     exit=1  "2 failed, 1543 passed in 65.48s" - one mine (the credential search on my
                          helper's lines) and the dashboard budget
  p9-9.5-wide2    exit=1  "2 failed, 1543 passed in 72.01s" - the dashboard budget and an xdist worker
                          crash
  p9-9.5-perf     exit=4  "no tests ran" - a path named from the repository rather than from `backend/`
  p9-9.5-perf2    exit=0  "1 passed in 3.02s" - that budget, on its own
  p9-9.5-ofx      exit=0  "11 passed in 51.50s" - the OFX file the crashed worker was running
  p9-9.5-scen     exit=1  every spec, unprefixed: OPS-S21 to S31 and phase 10's LLM scenarios - which
                          says S18 to S20 are covered, and that phase 10's spec is deferred nowhere
  p9-9.5-scen-ops exit=1  "009-operations.md: OPS-S21 has no test named after it" and ten more: S01 to
                          S20 are covered, and the rest are 9.6's and 9.7's
  p9-9.5-ops1     exit=1  "1 failed, 2 passed in 46.87s" - the stack came up and the household was
                          made; the account was refused `422` because I wrote `checking` for `CHECKING`
  p9-9.5-ops2     exit=1  "2 passed, 1 error in 37.74s" - the API unhealthy at `up --wait`, which is the
                          race recorded above
  p9-9.5-ops3     exit=1  "1 failed, 2 passed in 38.86s" - the stack came up, the worker took the
                          backup, and the restore refused the command line: `unknown flag: --profile`
  p9-9.5-ops4     exit=0  "3 passed in 51.93s" - the real stack, the round trip among them: the
                          household made through the published port, the worker's backup, the restore
                          over the same database, every row of the six tables digest-equal, and
                          `readyz` ok afterwards
  p9-9.5-green6   exit=0  "All checks passed!", "608 files already formatted", "Success: no issues
                          found in 608 source files", "110 passed in 13.86s" - the slice gate again on
                          the finished tree, the credential search of `OPS-S03` among the files, since
                          it reads PLAN.md and this note is in it
  p9-9.5-wide3    exit=1  "1 failed, 1544 passed in 73.42s" - the whole suite on the finished tree: the
                          only failure is that same dashboard budget, "the screen's seven panels took
                          2.21 seconds" against two seconds under thirty parallel workers, which is
                          green on its own either side of these runs

Next is slice 9.6: the export (`OPS-S21` to `S24`) — the ZIP of ten CSVs a member may download for
everything they may read, holding no row of an account they may not; an Owner's export additionally
holding the member list without hashes or tokens, the settings and the audit trail; a README
describing each file's columns; and the same rows in the same order twice over.









