# PayPal: what its official API and its activity file give Spendle

Research for phase 23 of `PLAN.md` (D69), gathered on 2026-12-13 from PayPal's own developer pages. Every
fact below names where it was read, so the review can check it and the end-of-phase manual check knows
what to confirm against a real account. `docs/research/discovery.md` section 3 is the same kind of note for
SimpleFIN Bridge.

The user's answers of 2026-12-12 and 2026-12-13: PayPal is read **through its official API for a PayPal
Business account** (the holder pastes in a client ID and secret), **and** a PayPal activity file can be
imported for any PayPal account. The file is read by **a connection that reads files**, a row of its own
in Settings → Connections, which phase 24 reuses for Venmo.

---

## 1. The official API: Transaction Search

Sources: the Transaction Search v1 reference, `https://developer.paypal.com/docs/api/transaction-search/v1/`,
and its OpenAPI document (`API Spec (YAML)` on that page); the quoted lines are its own.

- **Who can use it.** The API is called with the holder's own REST app, which PayPal gives only to a
  **Business** account in live mode. A Personal account has no such app; reading one would need
  PayPal's partner programme, which a self-hosted household application cannot join. **Consequence:**
  the API path is for Business accounts, and the file path is the one every holder can use.
- **Sign-in.** OAuth 2.0 *client credentials*: `POST /v1/oauth2/token` with HTTP Basic auth of the
  client ID and secret and the body `grant_type=client_credentials`. The answer carries an
  `access_token` and its `expires_in` (about nine hours). The token is a bearer secret, as the Access
  URL is for SimpleFIN.
- **Hosts.** Live `https://api-m.paypal.com`, sandbox `https://api-m.sandbox.paypal.com`. Both are fixed
  by PayPal; the holder supplies no address. **Consequence:** unlike a SimpleFIN setup token, nothing a
  member pastes can make the server call an address of their choosing.
- **Scopes.** The OpenAPI document names one scope per call:
  `https://uri.paypal.com/services/reporting/search/read` for transactions and
  `https://uri.paypal.com/services/reporting/balances/read` for balances. The app must have
  **Transaction search** turned on in the developer dashboard. Whether the balances scope comes with that
  setting is **not stated** in what was read; the manual check confirms it (section 4).
- **`GET /v1/reporting/transactions`.**
  - `start_date` and `end_date` are required, RFC 3339 with seconds. "The maximum supported range is 31
    days."
  - "It takes a maximum of three hours for executed transactions to appear in the list transactions
    call", and "This call lists transaction for the previous three years."
  - `page_size`: minimum 1, **maximum 500**, default 100. `page` starts at 1. The answer carries
    `total_items` and `total_pages`.
  - `fields`: default `transaction_info`; `payer_info` adds the counterparty, `all` adds everything.
  - `balance_affecting_records_only`: `Y` (the default) answers only the rows that move the balance.
  - `transaction_status`: `D` "PayPal or merchant rules denied the transaction", `P` pending ("waits for
    another payment process to complete, such as an ACH transaction, before the status changes to `S`"),
    `S` "successfully completed without a denial and after any pending statuses", `V` "A successful
    transaction was fully reversed and funds were refunded to the original sender."
  - A result set that is too big is refused with `RESULTSET_TOO_LARGE`: "Result set size is greater than
    the maximum limit. Change the filter criteria and try again." The limit itself is not given.
- **A transaction (`transaction_info`).** `transaction_id`, `transaction_event_code` (five characters,
  below), `transaction_initiation_date`, `transaction_updated_date`, `transaction_amount` (a currency
  code and a decimal string, "the all-inclusive gross transaction amount"), `fee_amount`,
  `transaction_status`, `transaction_subject`, `transaction_note`, `paypal_reference_id`, and an
  `ending_balance` that is empty whenever an optional filter is sent. `payer_info` carries
  `payer_name`, `email_address` and `account_id` of the other party.
- **`GET /v1/reporting/balances`.** Optional `as_of_time` and `currency_code`. The answer is a list of
  balances, one per currency, each with `currency`, `primary`, `total_balance`, `available_balance` and
  `withheld_balance`, and the `as_of_time` it reports. The same three-hour delay applies.
- **Errors.** `401 AUTHENTICATION_FAILURE` ("missing authorization header, or invalid authentication
  credentials"), `403 NOT_AUTHORIZED` ("Authorization failed due to insufficient permissions"), `400`
  with a named reason such as `RESULTSET_TOO_LARGE`, and `5xx`. A `429` rate limit is PayPal's general
  REST behaviour and is not listed in this document.

## 2. Transaction event codes (T-codes)

Source: `https://developer.paypal.com/reports/reference/t-codes` (last updated 5 November 2026). A code is
`T` + a two-digit **event group** + a two-digit type. "The event group portion of the T-code is sufficient
for data reconciliation and report parsing." A code is a credit or a debit by the direction of the money,
so the sign of the amount, not the code, says which way it moved.

| Group | PayPal's name | What it means for a household |
|---|---|---|
| `T00` | Payments received and sent | A purchase or a payment, for example `T0006` Express Checkout, `T0007` web checkout, `T0013` donation |
| `T01` | Fees | A PayPal fee that is its own row, for example `T0107` payment fee |
| `T02` | Transfers (currency conversion) | One currency balance moved to another |
| `T03` | Deposits: bank funding | `T0300` "Bank deposit to PayPal account", `T0303` electronic funds transfer funding |
| `T04` | Withdrawals | `T0400` "General withdrawal — bank account", `T0403` manual withdrawal |
| `T05` | PayPal debit card | `T0500` "General PayPal debit card transaction" |
| `T06` | Credit card withdrawal | "Reversal of purchase with a credit card" |
| `T07` | Credit card deposit | `T0700` "General credit card deposit", described as "Purchase with a credit card" |
| `T08`, `T09` | Bonuses and redemptions | Cash back, gift certificate and coupon redemptions |
| `T11` | Reversals | `T1106` payment reversal, `T1107` payment refund, `T1108` fee reversal |
| `T12` | Chargebacks | `T1201` chargeback, `T1202` chargeback reversal |
| `T13` | Authorizations | `T1300` general authorization, `T1302` void of authorizations |
| `T15`, `T21` | Holds and releases | Account holds, payment review holds, reserve holds and their releases |
| `T97` | Payables and receivables | Money PayPal provided and its repayment |
| `T98` | Other, not balance-impacting | `T9800` "Display-only transaction row" |
| `T99` | Other | `T9900` |

**What this means for the paid-through pairs of phase 22.** When a holder pays a merchant from a linked
card or bank, the wallet's ledger shows the purchase as a debit (`T00xx`) **and** a funding credit
(`T07xx` from a card, `T03xx` from a bank) for the same amount, so the wallet's balance does not move. The
card or the bank shows the matching debit. A funding credit that counted would show every purchase made
through PayPal as income of the same size, so the draft leaves those rows out of the figures (the
amendment's choice 1). This is read from the codes' own descriptions and is confirmed against a real
account at the end of the phase (section 4).


## 3. The activity file (Activity Download)

Source: `https://developer.paypal.com/reports/activity-download` (last updated 13 October 2026). The help
article on paypal.com refused the fetch (`403`), so the developer reference is the one source.

- **Who can download it:** the reference calls it a report "available at the account level through the
  reporting portal". Formats: CSV, TAB, PDF, IIF and QIF. UTF-8.
- **Range:** any period in the last **7 years**, at most **12 months** in one file. CSV and TAB are
  limited to **50,000 records**; a bigger one arrives as a ZIP of several files. Spendle's own limit is
  20,000 rows and 5 MB a file (`ACC-R44`), so a busy year is downloaded in shorter ranges.
- **File name:** `Download.CSV`.
- **Columns.** The position is the order when every field is chosen; a field the holder leaves out moves
  the rest up, so **a reader goes by the header, not by the position**. *Mandatory* fields are always in
  the file.

| # | Column | State | Note |
|---|---|---|---|
| 1 | Date | Mandatory | "The localized completion date … For US accounts, it uses this format: MM/DD/YYYY." |
| 2 | Time | Mandatory | `HH:MM:SS`, local |
| 3 | TimeZone | Mandatory | The time zone of the date and time |
| 4 | Name | Mandatory | The other party's name |
| 5 | Type | Mandatory | "The transaction event code T-code description" in words |
| 6 | Status | Mandatory | `Completed`, `Denied`, `Reversed`, `Pending` and others |
| 7 | Currency | Mandatory | ISO 4217, never blank |
| 8 | Gross | Mandatory | "The localized gross amount of the transaction, including fees." Never blank |
| 9 | Fee | Mandatory | The fee of the transaction |
| 10 | Net | Mandatory | |
| 11, 12 | From Email Address, To Email Address | Mandatory | |
| 13 | Transaction ID | Mandatory | "The unique 17-character encrypted transaction ID that PayPal generates." |
| 31 | Reference Txn ID | Mandatory | The parent transaction's ID |
| 35 | Receipt ID | Mandatory | |
| 36 | Balance | Selected | |
| 44, 45 | Subject, Note | Selected | |
| 48 | Transaction Event Code | **Unselected** | The T-code, only when the holder adds the field |
| 59 | Balance Impact | Selected | `Debit`, `Credit` or `Memo` |

**The Transaction ID in the file and `transaction_id` in the API are both PayPal's own id of the event.**
A row a file brought in and the same row a sync brings in therefore carry one source id, and the identity
rule that exists today (`uq_transactions_a_source_id_in_its_account`, `ACC-R25`) holds them as one row.
That is what lets a file reach back seven years while the API keeps the last weeks current on the same
account. That the two ids are equal is read from the two references, not yet seen in a real pair of
answers; it is item 3 of section 4.

## 4. What is not confirmed, and is checked against a real account at the end of the phase

1. That the balances scope comes with *Transaction search*, or which dashboard setting grants it.
2. The sign PayPal gives `fee_amount` and the file's `Fee` on a debit.
3. That one event's `transaction_id` in the API equals its `Transaction ID` in the file.
4. Whether holds (`T15`, `T21`) arrive when `balance_affecting_records_only=Y`, and how they read.
5. A real `Download.CSV`'s header row. **The user is asked for it** (only the header, no rows); until it
   arrives, the reader is built from the documented column names above.
6. The thousands separator and decimal mark of a non-US account's file, which the reference calls
   "localized" without naming them.

**The check itself is written down in `docs/operations.md` section 12**, as the step that settles the
six facts above: it names the PayPal app to make, the one setting that points Spendle at PayPal's live
host or its sandbox (`PPL-R03`), the sync to read, and the activity file to import. Each fact above is
confirmed, corrected or struck out here as it is checked, and a correction that changes what `014`
asks for is an amendment under `docs/amendments/` rather than a quiet change to the code.

