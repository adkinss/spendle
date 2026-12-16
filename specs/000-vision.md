# Parent Specification: Spendle Vision & Architecture Foundation

> Discovery rationale lives in `docs/research/discovery.md` (non-normative). Where that document and
> any file under `/specs/` differ, the spec wins.

- **Status:** draft for the user's approval, 2026-11-28.
- **Scope of this file:** it defines what Spendle is, the words it uses, the rules that hold
  everywhere, and the child specifications it owns. It is the parent of every other spec; a child
  may add requirements but may not contradict one written here.

---

## 1. Purpose

Spendle is a self-hosted household money tracker. It exists to answer three questions and nothing
else:

1. **Where did our money go?** Every account, every transaction, by month, category and member.
2. **Where is it going?** A forecast of the rest of the month and the months ahead, built from what
   has already happened and what is already committed.
3. **What could we save?** Specific, explainable savings opportunities, each with the evidence that
   produced it.

Spendle (`SPD`) runs on hardware the household owns. Financial data leaves the machine only when a
member explicitly connects a service that is read by sync — SimpleFIN Bridge or PayPal (section 4) —
and never for any other reason. *(Amended on 2026-12-13 by
`docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`, which named the second service.)*

**This product SHALL NOT:** move money, place trades, provide tax or investment advice, send data to
a third party for analytics, or require an account with any Spendle-operated service.

---

## 2. Vocabulary

Terms are used with exactly these meanings throughout every spec, the code and the UI.

- **Household** — the single tenant of one Spendle instance: the set of members, accounts, categories,
  rules and settings that belong together. An instance serves exactly one household.
- **Member** — a person with a login in the household. A member has exactly one role (section 3.2).
- **Session** — a signed-in member's authenticated period, held server-side and tied to a cookie.
- **Account** — one financial account at an institution, such as a checking account or a credit card,
  with a name, a type, an optional institution, a currency and a **visibility** (shared or private).
  An account holds transactions and balance snapshots; it is never edited by a sync.
- **Connection** — the link between the household and one service that holds its accounts. A connection
  is read **by sync**, with a credential that is stored encrypted, or **by file**, with no credential at
  all. It has a state (active, needs attention, removed) and the time of its last successful sync or
  import. One connection may feed many accounts. *(Amended on 2026-12-13 by
  `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`, which added the second service
  and the way a connection reads.)*
- **Balance snapshot** — an account's balance at a point in time, as reported by a source. Balances
  are history, not a single mutable number.
- **Transaction** — one money movement on one account: a posted calendar **date**, a signed integer
  **amount** in minor units, a raw description from the source, an optional payee, an optional note,
  a category, and an origin (synced from a connection, imported from a file, or entered by hand;
  `SPD-R16`).
- **Category** — a named bucket a transaction belongs to, either income or expense, with a color.
- **Tag** — a household's own word, with a color, that a member may put on a transaction. A tag is
  either **global**, and so may go on a transaction whatever category it carries, or tied to one
  **category**, and then it may go on a transaction only while that transaction's own category is that
  category. A transaction carries any number of tags, and no figure is built from one. *(Added on
  2026-12-10 by the user's approval of `docs/amendments/000-vision-the-word-tag.md`, which the tags of
  `specs/013-tags.md` needed.)*
- **Split** — a transaction divided across more than one category so the parts sum to its amount.
- **Category rule** — a saved condition (match on description, payee, amount range or account) that
  assigns a category and a priority, applied to transactions as they are created.
- **Bill** — a recurring or one-off committed payment: a description, an expected amount, a cadence,
  a next due date, an account, and a state (detected, confirmed, dismissed, or paid). A bill is
  *committed*: it is expected whether or not it has happened yet.
- **Bill occurrence** — one expected or actual instalment of a bill. Matching a transaction to an
  occurrence is how a bill becomes paid.
- **Forecast** — a computed projection of income and spend over a horizon, made of a committed part
  (from bills) and a variable part (from history). A forecast point is either **actual** (it
  happened), **committed** (a known bill) or **projected** (modelled). The three are never mixed
  silently, in the data or in the UI.
- **Insight** — a finding about the household's money, with a rule name, a severity, a confidence, a
  human-readable explanation, and the **evidence** (the concrete transactions, bills or averages)
  that produced it.
- **Savings opportunity** — an insight of the kind that names money the household could keep, with
  an estimated amount and the period it applies to.
- **Month** — a calendar month in the household's time zone, the unit every report and the dashboard
  are built from.

---

## 3. The rules that hold everywhere

These are requirements of the parent specification. Every child spec and every line of code is
subject to them, and each one is directly testable.

### 3.1 Money and time

- **SPD-R01** Money SHALL be stored and computed as a signed integer number of minor units (cents for
  USD). A monetary value SHALL NOT be held, stored, serialized or compared as a floating-point number.
- **SPD-R02** A value parsed from an external source SHALL be converted to minor units exactly once,
  at the boundary where it enters the system, and the conversion SHALL round half away from zero.
- **SPD-R03** Every monetary amount SHALL carry its sign: expenses are negative and income is
  positive, in the database, the API and the domain. The sign SHALL NOT be a presentational choice.
- **SPD-R04** A transaction's date SHALL be a calendar date with no time and no zone, taken from the
  source's posting date.
- **SPD-R05** Every instant (created-at, synced-at, session expiry) SHALL be stored in UTC and
  rendered in the household's time zone.
- **SPD-R06** A transaction SHALL belong to the month of its posted date. "This month", any date range
  and every period boundary SHALL be computed in the household's time zone, so a transaction the
  source reported late on the last day of a month stays in that month.
- **SPD-R07** A household SHALL have exactly one display time zone and exactly one currency, both
  set at setup. Multi-currency and cross-currency totals are out of scope for the vision.
- **SPD-R08** Money SHALL be rendered with a currency symbol, thousands separators, two decimals, and
  an explicit sign for negative values and deltas, in tabular figures so columns align. Where a
  heading already says the amounts under it are money going out (a spending total, a category's
  spending, a bill), money out SHALL be drawn without its minus and money in SHALL keep its plus. The
  stored value keeps its sign everywhere (`SPD-R03`). Income, a net, a change and a balance always
  show their sign. *(Amended on 2026-12-07 by
  `docs/amendments/008-dashboard-plain-words-signs-and-uncategorized.md`, which added the sentences
  after the first.)*

### 3.2 People and access

- **SPD-R09** An instance SHALL serve exactly one household, created by a first-run setup.
- **SPD-R10** Every member SHALL have exactly one role: **Owner** (everything, including members and
  settings), **Member** (all shared money data; may manage their own private accounts), or **Viewer**
  (read-only over shared data).
- **SPD-R11** A user SHALL have no access to another household's data, and every query that reads
  money data SHALL be scoped to the viewer's household.
- **SPD-R12** An account marked private SHALL be visible only to its owner and to no other member,
  including an Owner of the household, except where the owner grants access explicitly.
- **SPD-R13** A member SHALL authenticate with a password stored only as a salted hash, and sessions
  SHALL be server-side, revocable, expiring, and carried in a cookie that JavaScript cannot read.
- **SPD-R14** Any change to membership — inviting, removing, changing a role, transferring ownership
  — SHALL be recorded in an audit trail with the acting member and the time.
- **SPD-R15** Deactivating a member SHALL immediately invalidate their sessions without deleting the
  money data they recorded.

### 3.3 Where data comes from

- **SPD-R16** Every transaction SHALL record its origin — synced from a connection, imported from a
  file, or entered by hand — and its source identifier when one exists.
- **SPD-R17** A transaction SHALL be identified by its connection and source id when the source
  provides one, and otherwise by a fingerprint of account, date, amount and normalized description. A
  repeated import of the same transaction SHALL NOT create a second row.
- **SPD-R18** A sync SHALL NEVER modify or delete a value a member has set by hand (category,
  payee, note, or an explicit inclusion in or exclusion from a report).
- **SPD-R19** Re-running any import or sync SHALL be safe: the same input applied twice SHALL leave
  the data identical to applying it once.
- **SPD-R20** Data the household entered SHALL be exportable in full, in a documented format, without
  any dependency on Spendle being reachable.

### 3.4 Honesty of what is shown

- **SPD-R21** A number shown as fact SHALL be derived from stored data: no figure on a screen may be
  invented, estimated without a label, or carried over from an earlier period.
- **SPD-R22** A forecast SHALL distinguish actual, committed and projected amounts everywhere it shows
  them, and SHALL be able to state its own basis in plain words ("6 bills plus your 3-month average
  of variable spending").
- **SPD-R23** An insight SHALL NOT be shown without its rule, its evidence, and a confidence the user
  can act on; a rule that cannot support its claim SHALL stay silent.
- **SPD-R24** Every screen that shows synced data SHALL show when that data was last synced, because
  a bank connection is polled and never live.
- **SPD-R25** When data is missing, stale or partial, the screen SHALL say so rather than show a
  smaller number as if it were complete.

### 3.5 Dependability

- **SPD-R26** A write SHALL either complete fully or change nothing: no partial import, partial split,
  or half-applied sync may remain.
- **SPD-R27** An external failure (a provider outage, a bad token, a malformed body) SHALL be
  contained: it may mark a connection as needing attention, but it SHALL NOT lose stored data,
  corrupt a total, or take down the application.
- **SPD-R28** Every monetary mutation SHALL be undoable by a member, or recorded in the audit trail
  with enough detail to reconstruct what it replaced.

---

# 4. Data egress (the only one)

- **SPD-R29** The only outbound requests Spendle makes on its own initiative SHALL be to the services
  of the connections the household made that are read by sync — SimpleFIN Bridge at the address its
  credential names (`SYN-R03`), PayPal's API at the one address the deployment's setting names
  (`PPL-R03`), and Plaid's API at the one address the deployment's setting names (`PLD-R03`) — and to
  any provider the household explicitly configured for optional insight narration. A connection read by
  file SHALL make no outbound request. The member's browser SHALL load one script from outside Spendle,
  Plaid Link from `https://cdn.plaid.com`, and only on the page that links or repairs a Plaid connection
  (`PLD-R05`). *(Amended on 2026-12-13 by
  `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`, which named the second
  service, and on 2026-12-15 by
  `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md`, which named the fourth and
  the one script.)*
- **SPD-R30** A connection's credential, and a service's household keys (`PLD-R01`), SHALL be stored
  encrypted at rest with a key held outside the database, SHALL never be written to a log or an error
  message, and SHALL be revocable from the UI, which also deletes the stored credential. *(Amended on
  2026-12-13 by `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`, which generalised
  *bank* to any connection, and on 2026-12-15 by
  `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md`, which added the household's
  keys.)*
- **SPD-R31** Spendle SHALL NOT send transaction-level data to any analytics, telemetry, crash
  reporting or advertising service.

---

# 5. Out of scope for the vision

The following are deliberately not part of Spendle, and a later request for one of them is a change to
this parent spec, not an implementation detail:

- Multi-currency accounts, exchange rates, and cross-currency net worth.
- Payments, transfers, or any write access to a financial institution.
- Investment portfolio tracking, tax preparation, and invoicing.
- Multiple households per instance, and any hosted multi-tenant service.
- Imports from a file format other than the CSV and OFX/QFX forms the child spec names.
- Budgets, envelopes and spending targets of any kind: version 1 has no planned amounts per category.
  Spending is measured against the household's own history and its forecast (006). The mock's *Monthly
  Progress* and *Progress to Plan* panels depend on a budget and are therefore not built; the
  dashboard (008) names them as excluded.
- Mobile-native applications; the responsive web UI is the product.

---

# 6. Child specifications

Each child owns its own requirement and scenario numbers (`XXX-Rnn`, `XXX-Snn`) and may refine the
parent but never contradict it.

| File | Code | Owns |
|---|---|---|
| `001-household-identity.md` | `IDN` | Household setup, members, roles, invitations, sign-in, sessions, audit trail |
| `002-accounts-transactions.md` | `ACC` | Accounts, balance snapshots, transactions, splits, transfers, manual entry, CSV/OFX import, CSV export |
| `003-simplefin.md` | `SYN` | The connections and their services, the SimpleFIN claim, the stored credential, the scheduled sync, deduplication, connection states |
| `004-categories.md` | `CAT` | Categories, category rules, the review queue, category totals by month |
| `005-bills.md` | `BIL` | Bill detection, confirmation, occurrences, matching, due-soon states |
| `006-forecast.md` | `FCT` | Committed and variable forecast, horizons, month projections, basis statement |
| `007-insights.md` | `INS` | The rule engine, each rule's evidence, savings opportunities, dismiss and snooze |
| `008-dashboard.md` | `DSH` | The dashboard composition the mock shows, and each panel's data contract |
| `009-operations.md` | `OPS` | Backup, restore, upgrades, health, settings, the audit view |
| `010-ai-insights.md` | `LLM` | The optional narrated summary, its provider, its redaction and its off-by-default state |
| `011-accounts-destination.md` | `NAV` | The header's six destinations and their order, the Accounts area and its two items, the two queue titles, and which address each screen is reached by |
| `012-getting-started.md` | `GST` | The getting-started guide: its nine steps and their order, the stored fact that decides each one, who may do it, where the card, the page and the hints are drawn, and how it is hidden |
| `013-tags.md` | `TAG` | The tag set, its names, colours and scopes, the acts on a tag, and the rules that hold a transaction's tags to its category |
| `014-paypal.md` | `PPL` | The PayPal service: its two ways of reading, its credential and its one address, how a sync reads PayPal, how a PayPal row and its fee are stored, and the PayPal activity file |
| `015-venmo.md` | `VNM` | The Venmo service: the account statement a member downloads, how it is read, how a Venmo row and its fee are stored, and the wallet account the connection feeds |
| `016-plaid.md` | `PLD` | The Plaid service: the household's Plaid keys, Link and the access token, how a sync reads Plaid with its cursor, how a Plaid row and balance are stored, and what Plaid's errors do to a connection |

---

# 7. Non-functional requirements

- **SPD-R32** The application SHALL run with one command from a clean checkout, on PostgreSQL 16 and
  current Docker, with no dependency installed on the host.
- **SPD-R33** A month dashboard SHALL render in under two seconds with twelve months of history and
  20,000 transactions in the database.
- **SPD-R34** The UI SHALL be usable at 1280 pixels wide and at a narrow phone width, at or above WCAG
  AA contrast for text, and SHALL never encode a state in color alone.
- **SPD-R35** The UI SHALL ship dark first, with the tokens of `docs/research/discovery.md`, and
  SHALL support a light theme from the same tokens without redesigning a screen.
- **SPD-R36** Every figure the UI shows SHALL be reproducible from the API, and every API response
  SHALL be documented by the tests that exercise it.
- **SPD-R37** A control drawn as an icon alone SHALL carry the words that name it, both as its
  accessible name and as a tooltip, so that no control in the application is named by its drawing alone
  and none is named only by a tooltip. A control whose label is a sentence, a count or a state SHALL
  keep its words (`SPD-R34`, added 2026-12-07).
- **SPD-R38** An act that removes a record, a link or an access SHALL ask before it is sent: the control
  that offers the act SHALL send nothing itself and SHALL open a confirmation that names what would go,
  and the act SHALL be sent only by the confirmation's own control. An act that cannot be undone SHALL
  require the act's own word to be typed before its control is available; an act that can be undone
  SHALL require one press. A cancelled confirmation SHALL leave everything exactly as it was. *(Added on
  2026-12-12 by `docs/amendments/000-vision-an-act-that-removes-asks-first.md`.)*

Concrete thresholds — session lifetimes, password rules, sync intervals, forecast horizons, the
numbers behind each insight rule and each import limit — are owned by the child specification named
in section 6, which sets them as its own numbered requirements. Until a child sets one, no
implementation may choose it silently.
