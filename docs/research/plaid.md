# Plaid: what its API gives Spendle, what it costs, and what it asks of a desktop install

Research for phase 27 of `PLAN.md` (D73), gathered on 2026-12-15 from Plaid's own pages. Every fact below
names where it was read, so the review can check it and the end-of-phase manual check knows what to
confirm against a real Trial team. `docs/research/discovery.md` section 3 (SimpleFIN Bridge),
`docs/research/paypal.md` and `docs/research/venmo.md` are the same kind of note.

The user's answers of 2026-12-15, in their own words where they gave them:

1. **Why Plaid:** *"SimpleFEN doesn't have the coverage that I want. I want to add Plaid support now. It
   should provide parity with what SimpleFEN does, including pulling in transactions through regular
   syncs and allowing me to link transfers between accounts."*
2. **Both services at once, with no transaction counted twice:** option A of the planning answer, *one
   feed per account, with a switch-over*. An account is fed by one connection at a time, and an Owner
   can move an account's feed from SimpleFIN to Plaid (or back) without losing its history.
3. **HTTPS:** *"The app only runs on HTTP today and will need to have HTTPS support added. It only runs
   inside the household on my desktop, and I have no intention of running it on an Internet connect
   host. I also want this to be easy for other people to set up on their desktops in their homes
   without overly complicating the initial setup."* That is phase 26 (D72), and it is not a
   precondition of Plaid (section 5 below).
4. **Who links banks:** *"Need to support multiple members within the household having Plaid accounts
   ... We have shared bank accounts (which I can choose which Plaid account to use for syncing) and we
   have bank accounts that only one of us can access ... Store the credentials within the app in the
   same way that SimpleFEN does it."* And, on the follow-up question: **one set of Plaid keys for the
   household, entered in the app by an Owner and stored encrypted; both spouses are Owners and each
   links their own banks; no role change.**
5. **The number:** *"Make Plaid use 10 connections."*

---

## 1. What Plaid costs, and how a household starts

Sources: `https://plaid.com/pricing/` and `https://plaid.com/docs/account/billing/` (its Markdown form,
`.../billing/index.html.md`), read 2026-12-15.

- **Four plans.** "**Trial** – Best for exploring Plaid or building a hobby project. Free access, with a
  limit of 10 Production Items." "**Pay-as-you-go** – Best for individuals and solo developers. No
  minimum spend, commitment, or usage cap." Growth and Custom are annual business contracts.
- **Who can have a Trial.** "Free Trial plans are available to new Plaid teams (US/Canada only) created
  on or after April 15, 2026. Using a Trial plan, you can use Plaid with real production data for
  free." The pricing page adds: "Only available in US & Canada."
- **What an Item is.** "An `access_token` corresponds to an _Item_, which is a login at a financial
  institution" (`https://plaid.com/docs/api/items/`). One Item is one sign-in at one bank, and it can
  carry several accounts. **Consequence:** one Spendle connection is one Item, so the household's limit
  of 10 (the user's answer 5) is exactly the Trial's 10 Items. The 10 are the **household's**, shared by
  every Owner, because the keys are the household's (answer 4).
- **How Transactions is billed after the Trial.** "Transactions and the optional Recurring Transactions
  add-on are billed on a subscription model. The optional Transactions Refresh add-on is billed on a
  per-request model" (`https://plaid.com/docs/transactions/`). The price is not published: "To view
  pricing, apply for Production access. Detailed pricing for Pay-as-you-go and Growth plans appears
  before you submit your request." **Consequence:** Spendle never calls `/transactions/refresh` and
  never calls the paid real-time `/accounts/balance/get`.
- **Sandbox** "is always free" and holds test data only.
- **Getting started**, from `https://plaid.com/docs/quickstart/`: make a Dashboard account
  (`https://dashboard.plaid.com/signup`); the API keys are "under Build in the Plaid Dashboard" — a
  `client_id` ("Private identifier for your team") and a `secret` ("Private key, one for each of the two
  environments"); apply for the Trial from the Dashboard, or with Plaid's CLI (`plaid register`,
  `plaid login`, `plaid trial`), where "Approval usually takes under a minute". Plaid's Transactions
  guide adds: "You will also need to complete your application profile and company profile on the
  Dashboard ... Your application profile and company profile must be completed before connecting to
  certain institutions in Production" (`https://plaid.com/docs/transactions/add-to-app/`).
- **Not every bank at once.** "A few institutions, such as Chase, Fidelity, and Schwab, may not be
  immediately available after you get Production access. You can check your status for each
  institution on the OAuth institutions page" (`https://github.com/plaid/quickstart`, README,
  *Troubleshooting*). **Consequence:** the runbook says so, so a household that cannot pick its bank
  in Link on day one knows where to look.

## 2. The two environments and the one address

- Plaid's two environments are **Sandbox** and **Production** (quickstart). The API hosts are
  `https://sandbox.plaid.com` and `https://production.plaid.com`: Plaid's own CSP advice for Link names
  `connect-src https://production.plaid.com/` and says "If using Sandbox instead of Production, make
  sure to update the connect-src directive to point to the appropriate server
  (`https://sandbox.plaid.com`)" (`https://plaid.com/docs/link/web/`).
- Every call is a `POST` with a JSON body; "The `client_id` is required and may be provided either in
  the `PLAID-CLIENT-ID` header or as part of a request body", and the same for `secret` /
  `PLAID-SECRET` (`https://plaid.com/docs/api/link/`). **Consequence:** as with PayPal (`PPL-R03`), the
  address is a deployment setting with two allowed values, and nothing a member enters changes it.

## 3. Making a connection: Link, the public token and the access token

Sources: `https://plaid.com/docs/api/items/` ("Token exchange flow"), `https://plaid.com/docs/api/link/`,
`https://plaid.com/docs/link/web/`.

- **The flow, in Plaid's own three steps.** "1. Obtain a `link_token` by calling `/link/token/create`.
  2. Initialize Link by passing in the `link_token`. When your user completes the Link flow, Link will
  pass back a `public_token` via the onSuccess callback ... 3. Exchange the `public_token` for an
  `access_token` by calling `/item/public_token/exchange`." The exchange answers an `access_token` and an
  `item_id`; Plaid's guide says "These values should be saved to a persistent database".
- **`/link/token/create`** requires `client_name` ("Maximum length of 30 characters") and `language`,
  plus a `user.client_user_id`, the products (`transactions`) and the country codes. Its
  `transactions.days_requested` "controls how many days of history Plaid requests from the financial
  institution in the initial pull. The default is 90 days and the maximum is 730 days"
  (`https://plaid.com/docs/transactions/`). **Consequence:** Spendle asks for 90, which matches `SYN-R23`'s
  first sync. An Item's history grows afterwards because "Plaid retains every new transaction it sees".
- **Link is Plaid's own page in the member's browser.** "Include the Plaid Link initialize script on each
  page of your site. It must always be loaded directly from `https://cdn.plaid.com`, rather than included
  in a bundle or hosted yourself." Plaid's CSP advice for it: `script-src
  https://cdn.plaid.com/link/v2/stable/link-initialize.js`, `frame-src https://cdn.plaid.com/`, and
  `connect-src` to the environment's host. **Consequences:** (a) Spendle's CSP (`OPS-R39`, today
  `script-src 'self'`) gains those three sources and nothing else; (b) the browser, not the server, talks
  to `cdn.plaid.com`, so the vision's egress rule (`SPD-R29`) must name it; (c) **no npm package is
  needed** (`react-plaid-link` is optional, and Plaid requires the script tag anyway).
- **Update mode** repairs a broken login: "The Link update mode flow allows you to update an
  `access_token` that has stopped working." It is `/link/token/create` with the Item's `access_token`,
  and the `access_token` stays the same. **Consequence:** *Reconnect* on Edit opens Link in update mode,
  nothing new is stored, and the accounts keep their history.
- **The access token is the whole secret of a connection**, as the Access URL is for SimpleFIN. Spendle
  stores it encrypted by `SYN-R09` and never logs it (`SYN-R11`).


## 4. Reading: `/transactions/sync`, `/accounts/get`, and the pending rows

Sources: `https://plaid.com/docs/api/products/transactions/` (its Markdown form),
`https://plaid.com/docs/transactions/transactions-data/`, `https://plaid.com/docs/errors/transactions/`,
`https://plaid.com/docs/api/accounts/`.

- **A cursor, not a window.** "The `/transactions/sync` endpoint retrieves transactions associated with an
  Item and can fetch updates using a cursor to track which updates have already been seen." An answer
  carries `added`, `modified`, `removed`, `next_cursor` and `has_more`. "When retrieving paginated
  updates, track both the `next_cursor` from the latest response and the original cursor from the first
  call in which `has_more` was `true`." **Consequence:** `SYN-R23`'s dated window does not apply to Plaid.
  A run reads pages until `has_more` is false, stores nothing until the last page is read, and stores the
  rows **and** the new cursor in one transaction (`SPD-R26`). A failed run keeps the old cursor, so the
  next run reads the same changes again, and `SYN-R38` makes that safe.
- **A change mid-read.** `TRANSACTIONS_SYNC_MUTATION_DURING_PAGINATION` (HTTP 400): "Underlying
  transaction data changed since last page was fetched. Please restart pagination from last update."
  **Consequence:** the run discards the pages it holds and starts again from its first cursor, a bounded
  number of times.
- **An Item too big to start.** `TRANSACTIONS_SYNC_ITEM_LIMIT_EXCEEDED`: "Do not retry or restart
  pagination for this Item." **Consequence:** the run fails with a sentence that says so and is not
  retried. `/transactions/get` for such an Item is out of scope for this version.
- **Pending and posted are two transactions.** "When a transaction posts, the transition from a pending to
  posted transaction will be represented through the `/transactions/sync` endpoint with the pending
  transaction's `transaction_id` in the `removed` field of the response and the new posted transaction in
  the `added` section." "The pending and posted versions of a transaction may not necessarily share the
  same details: their name and amount may change." **Consequence:** Spendle stores **posted rows only**
  (`SYN-R25`). A pending row is never stored, and its removal means nothing to Spendle. The posted row's
  `transaction_id` is its source id (`SYN-R34`).
- **Posted rows can still change.** "While transactions will rarely change once they have posted, a posted
  transaction cannot necessarily be considered immutable." **Consequence:** a `modified` or `removed`
  entry that names a posted row Spendle holds changes **nothing** (`SYN-R40`, `SYN-R44`). The run counts
  it, and the account's page says the bank changed or withdrew a row, so a member can act.
- **The amount's sign.** In Plaid's convention a positive amount is money that leaves the account. This is
  read from the field descriptions and the quickstart's example, and **the end-of-phase check confirms
  it** (section 7). **Consequence:** Spendle stores the negated amount, so money out is negative
  (`SPD-R03`).
- **Dates.** A transaction carries `date` ("For posted transactions, the date field will indicate the
  posted date") and an optional `authorized_date`. **Consequence:** the stored date is `date` as written.
  It is already a calendar date, so `SYN-R35`'s time-zone conversion does not apply.
- **Description and payee.** `name` is the bank's text. `merchant_name` is "The merchant name, as enriched
  by Plaid from the `name` field ... For some bank transactions (such as checks or account transfers)
  where there is no meaningful merchant name, this value will be `null`." **Consequence:** the description
  is `name` as reported, and the payee is `merchant_name` when there is one (`SYN-R37`).
- **Currency.** A row and a balance carry `iso_currency_code`, or an `unofficial_currency_code` with the ISO
  code null. **Consequence:** a row not in the household's currency is rejected and counted (as
  `PPL-R16`), and an account not in it cannot be mapped (`SYN-R17`).
- **Balances.** "`/accounts/get` is free to use and retrieves cached information ... If the Item is enabled
  for a regularly updating product, such as Transactions ... the balance will typically update about once
  a day." An account carries `account_id`, `name`, `official_name`, `mask`, `type`, `subtype` and
  `balances` (`current`, `available`, `iso_currency_code`). **Consequence:** a run reads `/accounts/get`
  once and records one snapshot per mapped account (`SYN-R24`), and Plaid's daily refresh fits
  `SYN-R21`'s daily sync. **The end-of-phase check confirms** the sign of `current` for a credit card and a
  loan, which Spendle stores as money owed, negative (`ACC-R02`, `SPD-R03`).
- **Two logins can see one account.** A joint account appears under each spouse's own Item with a
  **different `account_id`**, because the id belongs to the Item. Both Items share the institution and the
  `mask` (the last digits). **Consequence:** `SYN-R19`'s twin check cannot match on the id for Plaid. It
  warns on the same institution, mask and type, and the Owner chooses which login feeds the account (the
  user's answer 4).

## 5. HTTPS, the redirect URI and a desktop install

Sources: `https://plaid.com/docs/link/oauth/`, `https://github.com/plaid/quickstart` (README, *Testing
OAuth with a redirect URI*).

- **OAuth is how many large US banks connect.** "OAuth support is required in all Plaid integrations that
  connect to financial institutions in the US, EU, and UK. Without OAuth support, your end users will not
  be able to connect accounts from institutions that require OAuth, which includes many of the largest
  banks in the US."
- **A desktop browser needs no redirect URI.** "It is not required to configure a redirect URI in the .env
  file to use OAuth with the Quickstart, since redirect URIs are only needed for mobile clients
  (recommended for best conversion on mobile web, and required when using a Plaid mobile SDK)."
- **When a redirect URI is used, Production asks for `https`.** "If you want to test OAuth in Production
  with a redirect URI, you need to use https and set `PLAID_REDIRECT_URI=https://localhost:3000/`". The URI
  is registered "in the Plaid dashboard under Build > API > Allowed redirect URIs". Sandbox accepts
  `http://localhost:3000/`.
- **Consequences for Spendle.** (a) Desktop use works over today's `http://localhost:8080` with **no**
  redirect URI, so Plaid does not wait for phase 26. (b) Spendle sends **no** `redirect_uri` by default.
  `PLAID_REDIRECT_URI` is an optional setting for a household that opens Spendle on a phone, and Spendle
  refuses to start when that setting holds an address that is not `https` in Production. (c) The HTTPS
  that the user asked for is phase 26 in its own right.

## 6. Errors and what they mean for a connection's state

Sources: `https://plaid.com/docs/errors/item/`, `https://plaid.com/docs/api/items/`,
`https://plaid.com/docs/errors/transactions/`. Plaid answers an error with an HTTP status and a body of
`error_type`, `error_code`, `error_message` and `display_message`. "`error_message` ... may change over
time and is not safe for programmatic use", but `error_code` is "Safe for programmatic use". So
**Spendle chooses the state by `error_code` alone.**

| Plaid's `error_code` | What it means | Spendle's state (`SYN-R29`) |
|---|---|---|
| `ITEM_LOGIN_REQUIRED` | "the login details of this item have changed ... use Link's update mode" | `NEEDS_REATTACH`, not retried |
| `ACCESS_NOT_GRANTED` | "The user did not grant necessary permissions for their account" | `NEEDS_REATTACH`, not retried |
| `ITEM_NOT_FOUND`, `INVALID_ACCESS_TOKEN` | Plaid does not know the Item or the token | `NEEDS_REATTACH`, not retried |
| `INVALID_API_KEYS` | Plaid refuses the household's client ID or secret | `NEEDS_ATTENTION` for **every** Plaid connection, not retried |
| `PRODUCT_NOT_READY` | the first pull is not finished | no failure: the run succeeds with nothing new |
| `TRANSACTIONS_SYNC_MUTATION_DURING_PAGINATION` | the data changed during the read | start again from the run's first cursor, at most 3 times |
| `TRANSACTIONS_SYNC_ITEM_LIMIT_EXCEEDED` | the Item is too big for sync | `NEEDS_ATTENTION`, not retried |
| `RATE_LIMIT_EXCEEDED`, `INSTITUTION_DOWN`, `INSTITUTION_NOT_RESPONDING`, a `5xx`, a transport failure | a passing failure | retried as `SYN-R42`, then `NEEDS_ATTENTION` |

`error_code_reason` adds `OAUTH_CONSENT_EXPIRED` ("The user's access consent for this OAuth connection to
this institution has expired") and `OAUTH_USER_REVOKED` to `ITEM_LOGIN_REQUIRED`, and the state sentence
can name them. **No Plaid answer sets `PAYMENT_DUE`**, which stays SimpleFIN's alone.

- **Removing an Item.** `/item/remove` removes the Item at Plaid, and the subscription bills the Items a
  team holds. So **Disconnect calls `/item/remove`** before Spendle deletes the token, which frees one of
  the household's 10 Trial Items. A failed `/item/remove` does not stop the disconnect (`SYN-R12`), and the
  page says that the Item can still show in Plaid's Dashboard.


## 7. What the end-of-phase manual check confirms

Against the household's own Trial team, as `docs/research/paypal.md` section 4 does for PayPal:

1. The sign of a purchase's `amount` (positive) and of a deposit's (negative).
2. The sign of `balances.current` for a credit card and a loan.
3. That a joint account that both spouses link shows two different `account_id`s with the same `mask`.
4. That the first sync after Link answers `PRODUCT_NOT_READY` or an empty first page, and fills in later.
5. That an OAuth bank connects over `http://localhost:8080` with no redirect URI, and over phase 26's
   `https://localhost:8443`.
6. That Disconnect's `/item/remove` lowers the Item count on the Dashboard.
