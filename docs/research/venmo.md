# Venmo: what its account statement gives Spendle

Research for phase 24 of `PLAN.md` (D70), gathered on 2026-12-13 from Venmo's own help centre and legal
pages. Every fact below names where it was read, so the review can check it. Section 3 is read from a real
statement the user supplied the same day, because Venmo documents its statement's format and never its
columns. `docs/research/discovery.md` section 3 and `docs/research/paypal.md` are the same kind of note
for SimpleFIN Bridge and PayPal.

The user's answer of 2026-12-12 (recorded in
`docs/amendments/003-simplefin-connections-table-and-services.md`): **Venmo is read from its statement
file.** The drawing that phase 21 approved carries the consequence: the box holds a tile whose own words
are *Venmo statement* — *Imports the statement file that you download from Venmo* — and a Venmo row's
third act is **Import statement** rather than Sync now, because a Venmo connection reads files and syncs
nothing.

---

## 1. There is no way to read a Venmo account but the statement

- **Venmo publishes no API for a consumer account.** `https://developer.venmo.com/` answers **`404`**:
  the portal that once served the retired Venmo API is gone. What PayPal's own developer site offers for
  Venmo is a merchant button — `https://developer.paypal.com/docs/checkout/pay-with-venmo/` (last updated
  14 October 2026): "Add Venmo as a payment button to an existing Checkout integration to allow payers to
  checkout with Venmo." Its eligibility is "US-based merchants and US-based consumers only", and it reads
  nothing about a payer's history: it *takes* a payment rather than reporting one.
- **A search of Venmo's help centre for `API` returns no developer article at all**; the ten answers are
  about crypto, shopping, error messages and the open-source attribution page.
- **Consequence:** unlike PayPal, Venmo has no second way. A Venmo connection can only read **by file**
  (`SYN-R58`), holds no credential, makes no outbound request, and is never scheduled (`SPD-R29`).
  Nothing here is Spendle's choice; it is what Venmo offers.

---

## 2. The account statement: one calendar month, one CSV

Source: the help article *Transaction History*,
`https://help.venmo.com/cs/articles/transaction-history-vhel281` (the old address
`https://help.venmo.com/hc/en-us/articles/360016096974-Transaction-History` redirects to it). The quoted
lines are its own.

- **What it is.** "Account statements allow you to view a detailed history of your Venmo transactions in
  a downloadable CSV file." Venmo is a service of PayPal, Inc. (the help centre's own footer).
- **Who may take one.** "You can access statements for personal accounts, Teen Accounts, business
  profiles, and charity profiles both in the Venmo app and on the web." A Teen Account's statement is
  "only available to the parent or guardian account holder".
- **In the app:** Settings → **Statements** → "Use the dropdown menu to select the year and month you
  want to view" → "Choose your delivery method: download to your device or send the file to your email
  address".
- **On the web:** sign in, click **Statements** in the sidebar, "Use the dropdown menu to select which
  month and year you want to view or download", then **Download CSV**.
- **One file is one calendar month.** The dropdown chooses a *year and a month*, so a statement is a
  month's rows and not a range the holder picks. **Consequence:** a connection's history is built one
  month at a time, by importing one file a month; there is no window and no 31-day piece to cut, which is
  PayPal's `PPL-R08` and not this service's.
- **A large file arrives by email.** "Some files may be too large to download to your device. In this
  case, we'll send the statement to your email address instead." The member hands Spendle the same CSV
  either way, so the way it arrived changes nothing (`PPL-R20`'s *Import file*).
- **It is also the record Venmo itself points at.** The Tax FAQ (`.../venmo-tax-faq-vhel137`) tells a
  holder below the 1099-K threshold to "download your Venmo account statements" for "any other reporting
  obligations", and names the web address `https://venmo.com/account/statement`.
- **Venmo reminds the holder to read it, and cannot be asked to stop.** *Transaction History
  Notifications* (`.../transaction-history-notifications-vhel273`): "Federal financial regulations
  require Venmo to send you account transaction history notices on a regular basis, so you cannot
  unsubscribe." A holder active in a month is emailed at the start of the next; otherwise at least
  quarterly.
- **Two details the business-profile article adds** (`.../business-profiles-basic-functions-vhel280`):
  tips "will be shown when you download an account statement from the web", and a refund "will also
  appear as a new line item in your Transactions and on your statement". So a refund is a row of its
  own rather than a change to the row it refunds — the shape a PayPal reversal has (`PPL-R12`).

---

## 3. The file's own shape, read from a real statement

**The user supplied a statement on 2026-12-13** — one month of a personal account, six records and one
activity row — and section 3 is read from it rather than from a document, because Venmo documents none.
**The file itself is not copied into this repository**: it is the household's own financial record, so
what is written down here is the layout, the column names and the formats, with every personal value
left out. **Where a value is quoted to show a format, the value is made up and the format is the
file's**: the amount `- $48.00` and the time `2025-09-12T23:10:08` are written the way the real row
wrote them, and they are not that row's own numbers. A statement's own header row, its first field
empty, is:

```
,ID,Datetime,Type,Status,Note,From,To,Amount (total),Amount (tip),Amount (tax),Amount (fee),
Tax Rate,Tax Exempt,Funding Source,Destination,Beginning Balance,Ending Balance,
Statement Period Venmo Fees,Terminal Location,Year to Date Venmo Fees,Disclaimer
```

- **Twenty-two fields a record, and the first one has no name.** Every record — the preamble's included
  — carries exactly 22 fields, and the header's first field is empty, so the 21 named columns begin at
  the second field. **Consequence:** the reader cannot take the first record for the header.
- **The file opens with two records before the header.** The first is the statement's title,
  `Account Statement - (@<the account's own username>) `, with its trailing space; the second is the
  section's own word, `Account Activity`. The header is the record whose fields carry the column names,
  which is the third here. **Consequence:** the reader finds the header rather than assuming its line,
  which is what `PPL-R21`'s "read by its header row" has to mean for this file.
- **The rows sit between two balance rows.** After the header comes a record whose **Beginning Balance**
  field holds `$0.00`, then the month's activity rows, then a last record whose **Ending Balance** field
  holds `$0.00` beside the period's Venmo fees (`$0.00`), the year's Venmo fees (`$0.00`) and the
  disclaimer text. **Consequence:** the file does carry the month's opening and closing balance, so a
  connection by file can store a balance snapshot per import — the ending one — which is item 3 of the
  settled list in section 5. The two balance records are not activity: they name no id, no date and no
  type.
- **The columns, and what a row put in them.** The one activity row read is a payment out, and the
  columns it filled are the ones below. The words in angle brackets are the *shape* of the value; the
  file's own values are left out.

| Column | What the row held | What it means for the reader |
|---|---|---|
| `ID` | a 19-digit number | The row's source id, as `PPL-R13` takes PayPal's `transaction_id` |
| `Datetime` | `2025-09-12T23:10:08` | ISO 8601, local, **no zone and no offset** |
| `Type` | `Payment` | Venmo's own word for the kind of row |
| `Status` | `Complete` | **`Complete`, not PayPal's `Completed`** |
| `Note` | a quoted value with a newline in it | Free text the member wrote; may wrap |
| `From`, `To` | the two parties' names | One of them is the account holder, so the sign says which |
| `Amount (total)` | `- $48.00` | **Minus, a space, then `$`**; thousands separator and two decimals |
| `Amount (tax)` | `0` | A plain `0`, not `$0.00` |
| `Tax Rate` | `0` | A rate, not money |
| `Amount (fee)` | empty | **A fee is a column of its own row**, never a row (section 5, item 4) |
| `Funding Source` | a bank's name and its last four digits | **A bank-funded payment does name its funder** (section 5, item 6) |
| `Terminal Location` | `Venmo` | The word for a payment between two people |

- **The sign says which side the holder is on.** The statement names the account in its first record, and
  a payment out carries a negative amount with the holder in `From` and the other party in `To`.
  **Consequence:** the other party — the payee or the payer — is the one the sign does not put the holder
  on, so the reader needs no list of names to choose it.
- **`Amount (tip)`, `Tax Exempt` and `Destination` were empty**, and so were `Beginning Balance` and
  `Ending Balance` on the activity row itself. So a blank field is a fact about the row, not a fault.
- **The file is ASCII, with no byte-order mark** — `utf-8-sig` reads it and PayPal's alike, so one
  decoding serves both services.
- **A real statement's own words, and nothing else, reach the code.** The words above are what `015` may
  name: `Complete`, `Payment`, `Venmo`, and the 21 column names.

---

## 4. The Venmo balance, and how money moves through it

Source: the help articles *Money in Your Venmo Account and Venmo Balance*
(`.../money-in-your-venmo-account-and-venmo-balance-vhel311`), *Payments & Requests FAQ*
(`.../payments-requests-faq-vhel149`), *Standard Bank Transfers FAQ*
(`.../standard-bank-transfers-faq-vhel299`), *Instant Bank Transfer FAQ*
(`.../instant-bank-transfer-faq-vhel302`) and *How to Transfer Money to a Bank Account*
(`.../how-to-transfer-money-to-a-bank-account-vhel293`). The quoted lines are theirs.

- **The balance is money the holder keeps at Venmo.** "Money you receive from other people or merchants
  on Venmo will remain in your Venmo account until you transfer or spend it." The app shows it as
  **Venmo balance** beside the money in the account. **Consequence:** a Venmo connection's one reported
  account is this balance, in the household's currency, mapped or ignored as any reported account
  (`SYN-R15`), which is exactly the shape `PPL-R04` gave a PayPal connection by file.
- **Identity verification decides what the balance may be used for**, not whether it exists: without it a
  holder "can still receive payments on Venmo and transfer the money to a bank account", but cannot spend
  the balance. Nothing about this reaches the statement's arithmetic.
- **A payment is funded by one thing, never by two.** "We never split payments between your balance and
  preferred payment methods. When you make a payment, if you have access to a balance and it covers the
  entire payment, the payment amount will be pulled from your balance. Otherwise, the payment will be
  funded by your preferred payment method." **Consequence:** because a statement is the Venmo account's
  own ledger, a card- or bank-funded payment should arrive as **one** row — not as PayPal's pair of a
  purchase and a funding credit (`PPL-R15`). Whether the row names the card or bank that funded it is
  unconfirmed (section 5, item 6) — the one real statement read names it, and whether every funded row
  does is what is left.
- **The payment method cannot be changed afterwards** ("You can't change your payment method after a
  payment has been sent"), so a stored row's funding fact never moves.
- **A bank-funded payment can be pending.** "For certain bank-funded transactions, the sender's bank may
  need up to 5 business days to process the payment … the payment will be marked as **Pending** in your
  Venmo transaction history." So a status word exists, as PayPal's `P`/`D`/`S` do, and a statement
  should carry it. The one real statement read writes `Complete` (section 3); the other words are
  unconfirmed (section 5, item 3).
- **Money leaves the balance two ways, and only one of them is free.** A **standard transfer** goes
  "through the Automated Clearing House, or ACH", is "free and typically arrives within 1-3 business
  days", and is limited per rolling week ($999.99 unverified, $19,999.99 verified, $5000 a transfer). An
  **instant transfer** reaches an "eligible bank account, Visa, Mastercard, or Discover, debit card"
  "typically within 30 minutes" and carries "a 1.75% fee (with a minimum fee of $0.25 and a maximum fee
  of $25) … deducted from the transfer amount for each transfer". The web's own word for the act is
  **Transfer balance**.
- **The bank sees the pair.** An instant transfer shows on the holder's bank statement "as an original
  credit transaction (OCT) or a real-time payment, not a missing ACH/direct deposit". A standard transfer
  is an ACH. **Consequence:** a transfer between the Venmo balance and a bank is the same shape phase 22
  already pairs — the wallet's own row and the bank's row — so a Venmo account is typed `WALLET`
  (`ACC-R02`) and the existing link rules (`ACC-R72` to `ACC-R77`) are what relate the two, with no new
  rule of this service's own.
- **A Venmo account is one holder's.** "You're also only allowed to have one personal Venmo account at a
  time", and Venmo may not be used to "move money between two of your own payment methods". A household
  with two Venmo holders therefore has two connections, which is what the limit per service is for.

---

## 5. What is not confirmed, and is checked against a real statement

**Venmo documents the statement's format and never its columns.** The help centre names a CSV, a month
and a download button, and no page read here lists one column name. Unlike PayPal, whose
activity-download reference prints its fifty-nine fields (section 3 of `docs/research/paypal.md`), there
is no column list to build a reader from. **The user answered that with a real statement**, read in
section 3, which settled the header row and four of the questions the reader had. Each item below is
confirmed, corrected or struck out here as it is checked, and a correction that changes what `015` asks
for is an amendment under `docs/amendments/` rather than a quiet change to the code.

**Settled by the statement read on 2026-12-13:**

1. ~~A real statement's header row~~ — read: the 21 names of section 3, behind two preamble records and
   an unnamed first field.
2. ~~The date column's format~~ — `Datetime` is ISO 8601, local, with no zone and no offset.
3. ~~Whether the file carries the month's beginning and ending balance~~ — it does, in the two records
   that stand around the activity, so an import stores the ending balance as a snapshot.
4. ~~Whether an instant transfer's fee is a column or a row of its own~~ — a column, `Amount (fee)`,
   blank on a row with no fee.
5. ~~How the other party is named~~ — `From` and `To` carry both names, and the amount's sign says which
   of them the holder is.
6. ~~Whether a card- or bank-funded payment names its funding source~~ — it does: `Funding Source` held
   a bank's name and the last four digits of its account.

**Still open, and settled by later statements — a month with a received payment, a transfer, a refund
and a purchase, which is what the check in `docs/operations.md` asks the household to gather:**

7. **The credit's amount form.** The row read was a payment out and read `- $48.00`. Whether money in
   reads `$48.00` or `+ $48.00` decides whether a bare value is a credit, and the reader must not
   guess a sign.
8. **The time zone `Datetime` is written in.** The row read was `2025-09-12T23:10:08` — a value that
   falls on 12 September in one US zone and 13 September in another, so the household's own zone
   (`SPD-R06`) cannot be applied until the file's is known.
9. **The other status words** — `Complete` was read; what a pending, reversed or failed row is called is
   not known, and `PPL-R12`'s rule (store `S` and `V`, skip `P` and `D`) has to be restated in Venmo's
   words.
10. **The other type words.** `Payment` was read; the words for a purchase, a refund and a transfer to a
    bank are not known, and they are what tells a transfer from a purchase without reading English.
11. ~~**Whether a statement's rows include the transfers to and from the balance**, or only the payments~~ —
    struck out on 2026-12-14 by the household's own import, and see below: the transfer to the bank is the
    bank's own row, and the wallet's payment is the purchase that row paid for, which is what phase 22
    pairs. A transfer pair has both sides without the statement carrying one.
12. **Whether `Amount (total)` includes the tip, tax and fee** on a row that has them, which decides
    whether the stored amount is the net money moved.
13. **Whether a business profile's or a Teen Account's statement carries the same columns**, since Venmo
    says statements exist for both and this one is a personal account's.

**Found by the first real import, on 2026-12-14 — a defect, and it struck item 11 out.** The household
imported **one real statement** over the bank's own row for the same money: the payment *Lessons for Ruth
Guin*, to Kendra Clarke, dated 15 September 2025, USD 576.00 out, and the ACH debit *Transfer to Venmo*,
dated 16 September 2025, USD 576.00 out of the household's checking account, which the SimpleFIN connection
had already synced. The transactions list showed the two rows side by side and **unlinked**, and the member
asked why. They meet every condition `ACC-R72` asks but one — two accounts, equal amounts with the sign, one
day apart inside `ACC-R76`'s window, neither linked — and what they failed was the wallet: the account the
mapping made for the Venmo balance, *Venmo balance*, was typed **`CHECKING`**, and so was *PayPal*. So item
11 is answered in the way that matters: **the transfer to the bank is the bank's own row, and the statement's
payment is the purchase it paid for**, so a pair has both sides; and what failed was not the reader and not
the pair finder but the type of the account Spendle had made.

**The rule was never in doubt, and the app did not follow it.** `VNM-R02` has always said the account is
typed `WALLET` (`ACC-R02`), `VNM-S03` says the same of the act, and phase 24's approved drawing
(`docs/mocks/phase-24-venmo/edit-venmo.html`) shows the mapped row as *Alex's Venmo — **Wallet** · shared ·
Alex*. What the built app did was start every mapping at *Checking* and create the account with the form's
word. **The answers are approved as
`docs/amendments/003-simplefin-a-wallet-a-mapping-creates.md`** (2026-12-14): the act creates a wallet for a
service that reports one balance and refuses any other type naming that rule, the form draws the type as the
word rather than offering one, and the two accounts an instance already holds are retyped by hand, because
no act changes a type afterwards. The drawing of the form is
`docs/mocks/phase-25-wallet-mapping/`, and the runbook's step is `docs/operations.md` section 13.

**The check itself is `docs/operations.md` section 13**, *The manual check against a real Venmo
statement*, beside the SimpleFIN and PayPal checks and the provider one: the statement to download, the
month to choose, the columns to look at, and the items above. It is a step for a person — there is no
fake to build, because a statement is a file a member already holds, and no outbound request is made at
all. Each item is struck out above as the household answers it, and a correction that changes what `015`
asks for is an amendment under `docs/amendments/` rather than a quiet change to the code.

