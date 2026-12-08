# Spendle — Discovery

> Non-normative. This is the research behind `specs/000-vision.md` and `PLAN.md`: what the product
> is for, how other tools solve it, what the bank link has to be, what the design looks like, and
> what could go wrong. Where this document and a file under `/specs/` differ, the spec wins.

- **Status:** draft for review, 2026-11-28.
- **Inputs:** `docs/mocks/mock.jpg` (the dashboard mock and palette), `docs/mocks/logo.jpg` (the
  logo), the user's answers of 2026-11-28 on ingestion, bank linking, household size and stack, and
  the sibling project `Wishful` on this machine, which supplies the proven tooling pattern.

---

## 1. What Spendle is

Spendle ("Spend" + "Handle") is a self-hosted household money tracker. It answers three questions on
one screen:

1. **Where did the money go?** Income and spending, by month, account and category.
2. **Where is it going?** A rolling forecast that projects the rest of the month and the months
   ahead from what has already happened plus what is already committed — bills and subscriptions.
3. **What could I save?** Named, specific, explainable findings: a subscription whose price crept
   up, two subscriptions doing the same job, a category running well above its own history, a bill
   paid more often than expected.

The supplied mock puts these three questions in one row of tiles — *Monthly Income*,
*Forecasted Spend*, *Potential Savings* — above a chart of actual spend against forecast, with the
month's commitments down the right-hand side. That is the product in one picture, and it is the
build target.

**What Spendle is not:** not a payments app, not an investment tracker, not a tax tool, not
multi-currency, and not a service that sends your data anywhere by default.

---

## 2. How comparable tools solve this

| Tool | Model | What it does well | What Spendle takes | What Spendle leaves |
|---|---|---|---|---|
| **YNAB** | Envelope budgeting, paid, cloud | Discipline: every unit of currency gets a job; strong habits and education | The idea that a category carries a plan and the remainder is visible at all times | Envelope-only rigidity; monthly rollover arithmetic that confuses as much as it helps |
| **Monarch Money** | Aggregated net worth and budget, subscription | One dashboard for accounts, budgets, goals, recurring items; strong recurring detection | Dashboard composition; recurring charges as a first-class feature | Cloud-only, per-month cost, data off-box |
| **Copilot Money** | Aggregation and review queue, subscription, Apple-first | Excellent categorization review loop; fast correction of miscategorized items | A review queue where a new transaction's category is accepted or corrected in one action | Platform lock-in |
| **Actual Budget** | Local-first, open source, envelope budgeting | Local ownership; a rules engine keyed on payee and notes | Local ownership and rules keyed on payee, amount and description | Its budgeting model: Spendle forecasts, and a budget is one input to that forecast |
| **Firefly III** | Self-hosted, open source, double-entry | Import formats (CSV, OFX, QFX), rules, budgets, reports; runs beside your data | File import as a permanent fallback beside bank linking | Its breadth: double-entry bookkeeping is a different product |
| **Rocket Money** | Cancellation and bill negotiation, subscription | Turns recurring-charge detection into a list with prices and renewal dates | Bills and subscriptions as a list with amount, cadence, next date and a due-soon state | Its business model: Spendle never talks to a provider on the user's behalf |
| **PocketSmith** | Calendar-based forecasting, paid tiers | Forecasts cash flow far ahead from recurring items plus variable spending | The forecast itself: committed items plus a variable-spend model, drawn over the actual bars | Its complexity; Spendle shows one horizon and explains every number |
| **Tiller / spreadsheets** | Bank feed into a spreadsheet | Total transparency and control | Nothing technical | Spreadsheets are what this replaces |

**The pattern that matters:** every serious tool separates *what was committed* (bills,
subscriptions, planned amounts) from *what actually happened* (transactions), and derives its
forecast from both. Spendle does the same and keeps the two visibly distinct: the mock's chart legend
already draws the line between *Actual Spend*, *Virtual* (not yet real) and *Forecasts*.

**Recurring-charge detection** is the common technique we implement ourselves: group transactions by
normalized merchant, look for a stable cadence (weekly, fortnightly, monthly, quarterly, annually)
with an amount that is stable or slowly drifting, and require enough occurrences to trust it. A price
step between two occurrences of the same cadence is what feeds the insight "this subscription went
up".


---

## 3. The bank link: SimpleFIN Bridge

The user chose SimpleFIN Bridge as the only provider for now, behind a provider interface so others
can be added later. Facts gathered from `https://www.simplefin.org/protocol.html` and
`https://beta-bridge.simplefin.org/` on 2026-11-28 (protocol version 2.0.0):

- **What it is.** A read-only protocol for sharing financial data, "like RSS for financial data". It
  is bank-independent; where a bank does not run its own SimpleFIN server, the SimpleFIN Bridge
  stands in for it.
- **Cost.** Bridge is $15 per year, covering up to 25 institutions and 25 applications.
- **Setup, in four steps.**
  1. The user makes a **setup token**: they are sent to the Bridge's `/create` page, and it puts a
     Base64-encoded token on their clipboard.
  2. They paste the token into the application.
  3. The application Base64-decodes it to a claim URL and **POSTs** to it, receiving an **Access
     URL** with Basic-Auth credentials embedded in it, for example
     `https://user:pass@bridge.simplefin.org/simplefin`. Claim tokens are one time: a second claim
     is answered `403`, and that is treated as a security event, not a retryable error.
  4. Thereafter the application does **`GET <Access URL>/accounts`** with HTTP Basic auth.
- **Request parameters:** `start-date` (inclusive Unix epoch), `end-date` (exclusive), `pending=1` to
  include pending transactions (excluded by default), `account` (repeatable) to filter, and
  `balances-only=1` to fetch balances without transactions.
- **Answer shape.** A JSON *Account Set*: an `errlist` of structured errors (each with `code`, `msg`,
  `conn_id`), a `connections` list (`conn_id`, name, `org_id`, `org_name`, `org_url`, `sfin_url`),
  and an `accounts` list. Each account has `id`, `name`, `conn_id`, `currency`, a decimal-string
  `balance`, an optional `available-balance`, a `balance-date` epoch, and a `transactions` list. A
  transaction carries an `id`, a `posted` epoch, an `amount` as a decimal string, and a
  `description`; the protocol also defines optional fields such as `transacted_at`, `pending`,
  `payee`, `memo` and `category` that a given bank may or may not supply.
- **Errors to handle.** `402 Payment required` (the Bridge subscription has lapsed, so a bad month is
  a billing state, not a bug), `403` (authentication failed, or access was revoked), and 5xx or
  network failures. Per-connection errors arrive inside a `200` response in `errlist`, so a partial
  failure is normal and must not abort the whole sync.
- **Rate limits.** The protocol asks applications to poll no more than once a day per connection, and
  to leave at least an hour between requests. **Consequence for Spendle:** a sync is a background job
  on a daily schedule, never a per-page-load fetch, and the UI shows data freshness rather than
  implying live data.
- **Amounts are decimal strings** such as `"100.23"` and can be negative. **Consequence:** parse to
  integer minor units (cents) with an explicit rounding rule, and never to a float.
- **Balances are separate from transactions** and carry their own `balance-date`. **Consequence:**
  balance and transaction history are stored as two things, and a balance-only refresh is allowed.
- **What SimpleFIN is not.** No payment initiation, no write access at all, and no institution
  webhook: freshness comes from polling, and the account list quality depends on Bridge's upstream
  feeds.

### Why this fits
- No public URL, no webhook and no OAuth callback are needed, which suits a self-hosted household app.
- One pasted token is a workflow a household member can complete without any developer involvement.
- Read-only, so even a compromised instance cannot move money.
- One provider behind a port keeps the decision reversible; Plaid can be added later without touching
  the domain.


### Risks this creates
| Risk | Response |
|---|---|
| Coverage is weaker than Plaid's at some institutions | Manual entry and file import stay first-class, so the app is useful without the link |
| The Access URL is a bearer secret in a URL | Store it encrypted at rest with a key held in the environment, never log it, and support revocation and re-claim |
| A lapsed Bridge subscription answers `402` | Model billing as a first-class state on the connection, and tell the user plainly |
| Daily polling means data is up to a day old | Show "last synced" everywhere balances appear, and provide a manual refresh that respects the limit |
| Decimal strings and epoch dates | One parsing module with tests for negatives, zero, rounding, malformed values and duplicate ids |

---

## 4. Design language, from the supplied mock

> **Later decision, 2026-12-04:** that third tile became the current pay period's *Cash Flow* — the
> low point of the running balance before the next pay lands — by the user's approval of
> `docs/amendments/008-dashboard-pay-period-cash-flow.md`. A calendar month's net cannot show a
> household running short before a pay arrives inside the month: it can close 640 up and still be 1,600
> overdrawn on the 20th (`DSH-R24`, `FCT-R32` to `FCT-R38`).
>
> **Later decisions, 2026-11-28:** version 1 builds **no** *Progress to Plan* panel (the 70% ring and
> the `-$34.50 Over Budget` alert) and **no** *Monthly Progress* tile, because version 1 has no
> budgets; `specs/008-dashboard.md` lists both, and budgets, as out of scope. The subscription alert
> that the *Progress to Plan* panel carried is covered by the bills and insights specs instead. This
> section keeps the mock's full
> palette and anatomy as the design reference.

`docs/mocks/mock.jpg` is both the dashboard target and a palette sheet. Tokens, taken from it:

| Token | Value | Use |
|---|---|---|
| `--bg` | `#0F172A` | App background |
| `--surface` | `#1E293B` | Cards and panels |
| `--text` | `#F1F5F9` | Primary text |
| `--primary` | `#0284C7` | Primary actions, brand, active navigation |
| `--positive` | `#059669` | Savings, income, positive trend |
| `--alert` | `#F97316` (the orange of the mock's `-$34.50 Over Budget`) | Overspend and due-soon |
| `--chart-1` | `#8B5CF6` (violet) | Chart series |
| `--chart-2` | `#06B6D4` (cyan) | Chart series |
| Logo gradient | green to cyan (`#34D399` to `#06B6D4`) | Logo and accents only |

Also from the mock:

- **Navigation:** Dashboard, Transactions, Bills, Forecast and Insights in the header. The mock also
  draws a narrow left icon rail for the same destinations plus a settings entry — **withdrawn on
  2026-12-08** (`docs/amendments/000-vision-shell-header-and-user-menu.md`): the header is now the
  whole navigation, and Settings sits in the member's own menu beside the theme control, as
  `docs/mocks/phase-11-shell-header/` draws it.
- **Dashboard anatomy:** a month filter and a refresh control; tiles for Monthly Income, Forecasted
  Spend, Potential Savings and Monthly Progress (a slider from 50% to High); a **Spends & Forecast**
  panel carrying a twelve-month stacked bar chart of actual spend with a forecast line and a hatched
  forecast region; **Upcoming Bills** with per-bill status pills; **Progress to Plan** with a
  percentage ring and a subscription alert; and **Categorized Spending** with a per-category total
  and a colored legend.
- **Typography:** a geometric humanist sans in the body, matching the logo wordmark. Spendle uses one
  self-hosted family at two weights, with tabular figures for money.
- **Money formatting:** currency symbol, thousands separators, two decimals, and an explicit sign for
  negative and delta values (`+$340.00`, `-$34.50`).
- **Accessibility:** the mock is dark-only. Spendle ships dark first, keeps contrast at or above
  WCAG AA for text on both `--bg` and `--surface`, never encodes a state in color alone (the alert
  pill carries text as well as orange), and honors `prefers-reduced-motion`.

**The mock's text is partly garbled** (it shows "Monthly Bepend", "Vitorial", "Wobkb Forecast", and
axis labels such as "6600" and "2200" that are not a coherent scale). We treat those as generated
noise and design from what the panels clearly intend: a real axis, real category names, real labels.
This is recorded so that no one later mistakes a typo in the mock for a requirement.

**Logo.** `docs/mocks/logo.jpg` is a rounded, ribbon-like "S" in a green-to-cyan gradient with the
wordmark *Spendle* and the tagline *spend & handle* on a dark ground. It will be redrawn as an SVG
for the UI (favicon, sign-in, header) rather than shipped as a JPEG, so it stays crisp and themeable;
that redraw is part of Phase 0's mock review.


---

## 5. Architecture decisions

| Decision | Choice | Why |
|---|---|---|
| Deployment | Self-hosted household instance, Docker Compose | The user's answer; keeps financial data at home |
| Users | A household: several people, with roles | The user's answer; needs invitations, roles and per-item sharing |
| Ingestion | SimpleFIN Bridge from the start, plus manual entry | The user's answers; read-only and self-hostable |
| Stack | FastAPI + SQLAlchemy + PostgreSQL 16 (Python 3.13, `uv`); React 19 + Vite + Tailwind 4 + TanStack Query + Recharts (`pnpm`) | The user approved reusing the pattern proven in the sibling project on this machine; container-only toolchain |
| Money | Integer minor units (cents), one currency per household (USD) | No float arithmetic and no rounding drift; multi-currency is out of scope |
| Time | All timestamps stored in UTC; one display time zone per household; posting dates kept as calendar dates | A transaction's date is the bank's calendar date, not an instant; showing it shifted by an hour is a bug |
| Insights | Deterministic rules, each explainable with its own evidence | The user's answer; testable, and nothing leaves the house |
| Forecast | Committed items plus a variable-spend model, drawn over actuals | The pattern every comparable tool uses, and what the mock's chart shows |
| Budgets | Not in version 1 (decided 2026-11-28) | The household measures spending against its own history and the forecast instead; a planned amount per category is a later amendment |
| Auth | Local accounts, password hashing, server-side sessions, roles | Household, self-hosted, no third party; an internet-reachable deployment gets TOTP as a later option |

### Boundaries
Domain rules are pure and hold no framework, database or HTTP knowledge. Adapters hold SQL, HTTP
clients and file parsing. Application services compose domain rules with ports. The API is a thin
translation layer. This is the same Clean/Hexagonal split the sibling project uses, and the one
`.clinerules` section 3 requires.

### Candidate data model (to be confirmed by the specs)
Household, Member (role), Session, Account, Connection (the SimpleFIN link), BalanceSnapshot,
Transaction, TransactionSplit, TransferLink, Category, CategoryRule, Bill (detected or declared),
BillOccurrence, ForecastPoint, Insight, InsightState, AuditEvent.

---

## 6. Risks and mitigations

| # | Risk | Mitigation |
|---|---|---|
| R1 | SimpleFIN coverage gaps at some banks | Manual entry and file import are first-class, so nothing blocks on the link |
| R2 | Duplicate transactions, since the provider may resend ranges | Identity is the provider transaction id when present, plus a fingerprint of account, date, amount and normalized description; a unique key on that pair makes repeats impossible |
| R3 | Amount parsing from decimal strings | Integer minor units everywhere, one parser, and tests for negative, zero, rounding, malformed and very large values |
| R4 | Secrets: the Access URL and the database password | Encrypted at rest with a key from the environment, redacted from logs and errors, revocable from the UI, and never returned by the API once stored |
| R5 | Daily polling freshness | A daily scheduled sync, a visible "last synced" time, and a manual refresh that respects the protocol's limit |
| R6 | A forecast that looks more certain than it is | Committed and projected amounts are drawn and labeled differently, and every forecast states its basis |
| R7 | Insight noise, which kills trust | Each insight cites its evidence, carries a confidence, and can be dismissed or snoozed |
| R8 | A household member seeing another's private account | Every read is scoped to the viewer's household and to their access on that account, enforced in the repository layer and proven by tests |
| R9 | Time-zone bugs around posting dates and "this month" | One household time zone, calendar-date storage for posting dates, and boundary tests at month ends and year ends |
| R10 | Scope creep from a very rich mock | `PLAN.md` builds the mock's panels only when the data behind them exists, in the order income and spend, forecast, savings |
| R11 | Testing a bank we do not control | A local fake SimpleFIN server drives every branch of the client (claim, partial `errlist`, `402`, `403`, malformed body, timeouts); a real connection is a manual check |
| R12 | A rule-based insight engine becoming a black box | Every rule is a named, separately tested function with an evidence record; no rule may fire without evidence a user can read |
