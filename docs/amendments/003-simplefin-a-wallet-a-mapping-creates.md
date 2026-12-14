# A mapping that creates a wallet — the account a payment service's balance becomes

**Drafted on 2026-12-14, awaiting the user's approval.** `SYN-R15` restated for a service whose one reported
account is the household's balance at that service, and the account Spendle creates for it typed `WALLET`
with no other type accepted. Read with `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`
(the `WALLET` type and the paid-through pair), `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md`
and `docs/amendments/015-venmo-the-statement-file-and-the-wallet.md`.

---

## 1. The finding, and the answers behind it

The household imported **one real Venmo statement** on 2026-12-14 — the payment *Lessons for Ruth Guin*, to
Kendra Clarke, dated 15 September 2025, USD 576.00 out — over the bank's own row for the same money, the ACH
debit *Transfer to Venmo*, dated 16 September 2025, USD 576.00 out of Scott's Checking, which the SimpleFIN
connection had already synced. The transactions list showed the two rows side by side and unlinked, and the
member asked: *shouldn't those be linked?*

They are a pair by every condition phase 22 wrote but one. `ACC-R72` links **one purchase paid through a
wallet** when the two rows are in two accounts, **exactly one of the two accounts is of type `WALLET`**, and
the two amounts are equal with the sign included — and the household's two rows meet the accounts, the equal
amounts and `ACC-R76`'s three-day window (one day apart), and neither is linked. What they fail is the wallet:
the account the mapping made for the Venmo connection, *Venmo balance*, was created typed **`CHECKING`**, and
so was *PayPal*. With no wallet among them, the pair finder offers nothing, the review page is empty for
these two rows, and the $576 counts twice — once as the bank's spending and once as the Venmo payment.

**The user's answers of 2026-12-14, on being shown the finding.** 1) The mapping form's type for such a
connection starts at **Wallet**. 2) The act itself **refuses any other type**, so the rule holds whatever a
client sends. 3) The two accounts already in their instance are retyped by hand, which is section 5 below.

---

## 2. What the rule already says, and what the built app does instead

The requirement is not new. `VNM-R02` says *"The account Spendle creates for it SHALL be typed `WALLET`
(`ACC-R02`)"*, and `VNM-S03` says the same of the act: *"GIVEN a Venmo connection whose one reported account
is mapped, THEN the account is in the household's currency and typed `WALLET`; and GIVEN a purchase in it and
the card's own row that funded it, THEN phase 22's rules offer the pair."* PayPal's amendment says it in its
own words — *"A new linked account is offered the type `WALLET` first (`ACC-R02`)"* — and both services'
approved drawings show it: `docs/mocks/phase-24-venmo/edit-venmo.html` draws the mapped row as *Alex's Venmo
— **Wallet** · shared · Alex*, and `docs/mocks/phase-23-paypal/edit-paypal.html` draws *Shop PayPal — Wallet ·
shared · Sam*.

Three things in the built app do not follow it, and this draft is about those three:

- **The form.** `frontend/src/features/connections/ReportedAccountsPanel.tsx` starts every mapping from
  `A_MAPPING = { …, type: "CHECKING" }`, and the panel reads the connection's `way` (for the unmap word) and
  never its `service`, so a member who maps a Venmo or PayPal account and leaves the type alone sends
  *Checking*.
- **The act.** `spendle.sync.application.mapping.MapReportedAccount` takes `type` from the form and creates
  the account with it; nothing asks whether the service's account can be any type at all.
- **The test.** `backend/tests/integration/sync/test_venmo_connections.py` maps with `type="WALLET"` by hand
  and then asserts the account is a wallet: it proves the rules *given* a wallet, and never proves the app's
  own path makes one. `VNM-S03`'s green rests on that, and `docs/research/venmo.md` section 5's first item —
  whether a transfer is a row and what `ACC-R72` to `ACC-R77` has to pair — is the same question the manual
  check was written to settle.

---

## 3. The behaviour

For a connection whose service reports only the household's balance at that service — **`VENMO`** and
**`PAYPAL`** today, the two services of `SYN-R53`'s list that keep a balance for their holder:

1. **The account the mapping creates is typed `WALLET`**, whatever the form sends. The type is a fact about
   the service and not the member's choice: a bank reports accounts of many kinds and only its holder knows
   which is which (`SYN-R15`), while a payment service reports one balance, and that balance is a wallet by
   `ACC-R02`'s own definition — *an account at a payment service that holds a balance and pays for
   purchases*.
2. **A mapping that names another type is refused**, and the refusal names the rule it fails, the way
   `SYN-R17`'s currency refusal does. Nothing is created, the reported account stays unmapped, and the
   refusal is a validation failure on the field `type`, so the sentence is drawn under the form's own field.
   The sentence: ***"This is the balance you keep at Venmo, and a balance at a payment service is always a
   wallet. Spendle adds it as a wallet account."*** — with PayPal's own word in PayPal's own case.
3. **The form draws that account's type as Wallet and offers no other.** For these connections the form's
   *Type* is not a select: it is the word **Wallet** with the reason beneath it, so a screen never offers an
   answer the API refuses.
4. **Everything else of `SYN-R15` is unchanged.** The name, the visibility and the owning member stay the
   form's; the currency refusal (`SYN-R17`), the double mapping (`SYN-R18`) and the duplicate
   (`SYN-R19`) are untouched and are asked before this one, in the order a member meets them.
5. **SimpleFIN is untouched**, and so is a manual account. A bank's account type is the member's answer
   (`ACC-R02`), and this draft only takes that answer away where the service has already given it.

---

## 4. The requirements, as they would read in the specs

### 4.1 `specs/003-simplefin.md`

- **SYN-R15** *(restated)* Only reported accounts the Owner has mapped SHALL be synced. An Owner SHALL map a
  reported account to a new linked account with a name, a type, a visibility and an owning member (002), or
  mark it ignored. For a service whose one reported account is the household's balance at that service, the
  account SHALL be typed `WALLET` and SHALL NOT be another, and a mapping that names another type SHALL be
  refused naming that rule (`VNM-R02`, `PPL-R04`); the form SHALL offer no other type for such an account.
  *(restated on 2026-12-14 by `docs/amendments/003-simplefin-a-wallet-a-mapping-creates.md`.)*

### 4.2 `specs/014-paypal.md`

- **PPL-R04** *("and the account Spendle creates for it SHALL be typed `WALLET`" added)* A connection by file
  SHALL be made from a name alone. It SHALL make no outbound request, now or later, and SHALL report one
  account at once: the PayPal balance in the household's currency, which the Owner maps or ignores as any
  reported account (`SYN-R15`). The account Spendle creates for it SHALL be typed `WALLET` (`ACC-R02`), so a
  purchase in the balance and the row that funded it are offered the pair of phase 22 (`ACC-R72` to
  `ACC-R77`). *(restated on 2026-12-14 by the same amendment.)*
- **PPL-S26** *(R04)* GIVEN a PayPal connection whose one reported account is mapped, THEN the account is in
  the household's currency and typed `WALLET`; and GIVEN the same mapping naming the type `CHECKING`, THEN it
  is refused naming `PPL-R04` and no account is created.

### 4.3 `specs/015-venmo.md`

- **VNM-R02** is unchanged: its words already say the account is typed `WALLET`, and the refusal is how they
  hold.
- **VNM-S17** *(R02)* GIVEN a Venmo connection whose one reported account is mapped naming the type
  `CHECKING`, WHEN the mapping is asked for, THEN it is refused naming `VNM-R02`, no account is created and
  the reported account is still unmapped; and GIVEN the same mapping naming `WALLET`, THEN the account is a
  wallet and the pair of `VNM-S03` is offered on the review page.

### 4.4 The pins

`backend/tests/unit/test_scripts.py` holds the scenario count and the per-code map. Two scenarios arrive
(`VNM-S17`, `PPL-S26`) and no requirement number moves, so **545 → 547**, `VNM` **16 → 17** and `PPL`
**25 → 26**.

---

## 5. The choices this draft makes, each one the review may move

1. **Both services, not Venmo alone.** PayPal's balance is a wallet by `ACC-R02`'s definition, its amendment
   already says the form offers `WALLET` first, and its approved drawing shows a wallet. The rule is one rule
   for both.
2. **The account already in an instance is retyped, for now, by hand.** No act changes an account's type:
   `RenameAccount` changes the name and nothing else, and `ACC-R04` fixes the visibility at creation. On
   2026-12-14 the two accounts in the development instance were retyped by their owner with one statement
   (`update accounts set type = 'WALLET'` for *Venmo balance* and *PayPal*, two rows). **An act that lets a
   member change a type afterwards is an amendment of its own** and this draft does not write it.
3. **The form draws the type as a word, not a select.** A select that starts at Wallet but accepts another
   type would offer an answer the API refuses. If the review would rather keep the select, the refusal stays
   and the trap is the review's to accept.
4. **The refusal is a validation failure on `type`,** not a conflict: there is nothing wrong with the request
   except one field, and `SYN-R17`'s currency refusal is the shape it follows.
5. **The service list says which services these are, in one place.** `spendle.sync.domain.services` gains the
   fact that a service's one reported account is its balance — `the_type_the_account_of(a_service)` answering
   `WALLET` for `VENMO` and `PAYPAL` and nothing for `SIMPLEFIN` — so a third such service is one line and no
   screen or act learns its name.

---

## 6. What this change does not do

- **No act changes an account's type after it is made.** See choice 2. The two accounts in the development
  instance were retyped by hand; another instance that mapped a wallet service before this amendment lands
  would need the same, and that is the honest limit of what is written here.
- **Phase 22's link rules do not move.** `ACC-R72` to `ACC-R79` keep their words: this amendment makes the
  pair finder work for these services rather than changing what it asks.
- **Nothing changes for SimpleFIN or a manual account**, and no `SYN-R15` refusal already written moves: the
  new one is asked after the currency, the double-mapping and the duplicate refusals.
- **The statement reader does not move.** `VNM-R04` to `VNM-R14` and the import are untouched.

---

## 7. What the change touches, and the tests that move with it

- **Specs**: `specs/003-simplefin.md` (`SYN-R15` restated), `specs/014-paypal.md` (`PPL-R04` restated,
  `PPL-S26` added), `specs/015-venmo.md` (`VNM-S17` added). `VNM-R02` keeps its words.
- **Backend**: `spendle/sync/domain/services.py` — the services whose one reported account is their balance;
  `spendle/sync/domain/errors.py` — one new refusal with the sentence of section 3, on the field `type`;
  `spendle/sync/application/mapping.py` — `MapReportedAccount` creates the account typed `WALLET` for such a
  service and refuses another type, after the three refusals already there.
- **Frontend**: `features/connections/services.ts` — the service's own fact; `features/connections/ReportedAccountsPanel.tsx`
  — the form's *Type* drawn as the word Wallet for such a connection, and the mapping sent with `type: "WALLET"`.
- **Tests**: `backend/tests/integration/sync/test_venmo_connections.py` and `test_paypal_connections.py` — the
  two new scenarios through the real HTTP layer, the refusal and the account that is a wallet (RED before the
  code); `backend/tests/unit/sync/test_venmo.py` and the PayPal column's file — the service fact;
  `frontend/src/features/connections/ConnectionEditScreen.test.tsx` — the mapping a Venmo connection sends
  carries `WALLET`, and the form offers no other type; `backend/tests/unit/test_scripts.py` — the pins
  (545 → 547, `VNM` 17, `PPL` 26).
- **Docs**: `docs/research/venmo.md` section 5 — the item this finding answers, with what the check found and
  what it settles; `docs/operations.md` section 13 — the step that says the account becomes a wallet;
  `PLAN.md` — D71, the phase's checklist and its notes.
- **Mocks**: `docs/mocks/phase-25-wallet-mapping/` — the Edit page of a wallet connection with the mapping
  form open, its type drawn as Wallet. Drawn and approved before a line of the frontend is written
  (`.clinerules` section 7).

---

## 8. The slices this lands in, once approved

1. **25.1** this amendment applied to `003`, `014` and `015`, with the pins moved (545 → 547).
2. **25.2** the mock folder drawn, rendered and approved.
3. **25.3** the rule and the refusal: the service fact, the new refusal, and `MapReportedAccount` — RED first,
   through both services' HTTP layers.
4. **25.4** the form: the type drawn as Wallet and the mapping sent as `WALLET` — RED first.
5. **25.5** the finding written into `docs/research/venmo.md` section 5 and the runbook's section 13, and the
   whole battery (`scripts/check.sh`).

Each slice is a RED run of its own tests and then the least code that passes them, as every slice before it.


