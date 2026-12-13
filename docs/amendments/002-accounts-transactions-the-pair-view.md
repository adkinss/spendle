# An amendment to `002-accounts-transactions.md`: the pair, read on its own

**Status: drafted on 2026-12-13 for phase 22 of `PLAN.md`, and awaiting the user's approval.** Nothing in
`specs/` changes until it is approved. The drawing of it is `docs/mocks/phase-22-paid-through/pair.html`,
in the folder of the phase's other pages, and the decision it carries is **D68** of `PLAN.md` section 1.
It amends `002` alone: no other specification names a link, a row's marks or a screen of the money area.

---

## 1. The request, and the answer behind it

The phase's own amendment
(`docs/amendments/002-accounts-transactions-paid-through-and-wallet.md`, approved 2026-12-12) settled what
a paid-through link is and how it is made, answered and read into the figures. Its section 3 says of the
transaction list: *"The transaction list marks the two ends of a link and offers **Open pair** and
**Unlink** on each, as it does for a transfer."* The four pages drawn with it carry that as a fact of the
drawing: `transactions.html` draws *Open pair* and *Unlink* on both ends of a paid-through pair and on a
transfer's row.

**Nothing named where *Open pair* lands.** `002` named no read of a link. `/api/paid-through` has five
routes and none of them reads one back: the link, the bulk answer, the suggestions, a dismissal and the
unlink. A row's answer named the link it is an end of, for a transfer, and nothing for a paid-through
pair. And phase 2 had already met this and said so in `PLAN.md` (slice 2.7's note): *"the row's **Open
pair** icon stands in `transactions.html` … and the screen does not draw them … the pair's other leg is
not a fact a row carries: `transfer_link_id` names the link rather than the other transaction, so opening
the pair needs a read that this no-backend-change slice does not add … the pair one as an amendment,
because it reads a link."*

**The user's answer of 2026-12-13**, asked which way to settle it: *"Build a pair view: a small screen at
`/transactions/pair/{link_id}` showing both ends (the purchase and the funding) with the unlink — drawn
first as a new mock in `docs/mocks/phase-22-paid-through/` for your approval, plus the read of a link the
drawing implies."* So the press opens **a page of the pair's own**, the read it needs is this amendment's,
and the drawing comes before the screen (`.clinerules` section 7).

## 2. What the page is, and what it is not

**It is a read and one press.** The page names the two rows the link joins, each with the facts a row
already has, and it offers the unlink the row offers. It writes nothing else: no category, no amount and
no date is changed from here, and a member who wants to change a row goes to the row's own editor, which
the list already links to (`ACC-R21`, `ACC-R22`).

**It is not a second place a pair is answered.** The suggestions are read and answered at
`/accounts/review` (`ACC-R76`, `ACC-R77`), and a member who has two rows they want joined still has no
screen that picks them by hand — that is unchanged, and this amendment adds none. The pair page is only
ever about a link that already stands.

**It is not a second way to a row's acts.** A row that is an end of a link may not be deleted while the
link stands (`ACC-R75`), and the page keeps that promise by offering no delete at all rather than by
offering one that the API refuses.

---

## 3. The behaviour

**A row's own answer names the link.** A transaction read by any route that answers transactions — the
list, one account's rows, a single row, the two ends of a suggestion — SHALL name the paid-through link
the row is an end of, and which end it is, exactly as it already names a transfer link (`ACC-R27`). The
end matters and is not decoration: `ACC-R74` leaves one of the two out of every figure, so a screen that
knew only the link's id could not say which row it is looking at.

**The list marks both ends.** Each end carries a **Paid through** mark, and each names the account at the
other end: the purchase reads *Paid with* the funding's account, the funding reads *Paid through* the
wallet. Both offer *Open pair* and *Unlink*, and neither offers a delete while the link stands
(`ACC-R75`). The words of the two sub lines are the phase amendment's own decision 4; what is new here is
that they are a requirement rather than a drawing note, and that the row's answer has to carry enough for
a screen to write them.

**Where the words come from, and the one read they cost.** The row's own answer names the link and the
end. The account at the other end, and the other row's date and amount, come from the pair's own read,
which the screen makes once for each row it has marked — bounded by the page size, and the same shape the
list already uses for a split row's count (`ACC-R18` says nothing about splits, so the list reads them
for the rows that need them). The alternative, one answer carrying the other end's account, date and
amount, was rejected because it puts another row's facts inside this row's answer, where nothing else of
a transaction's read does that.

**A pair is readable on its own.** The read names the link's id, the instant it was made, and its two
ends, the purchase and the funding, each with the facts `ACC-R18` gives a transaction. It is refused as if
it did not exist when no link has that id, and — the same refusal, the same words — when the viewer may
not read either of the two accounts (`ACC-R11`, `ACC-R37`). One refusal for both, as `AccountNotFound` and
`TransferLinkNotFound` are, so no answer says whether the other link exists. The refusal is the domain's
own `PaidThroughLinkNotFound`, which the unlink already raises: the read adds no second refusal for the
same situation.

**A Viewer reads it and changes nothing.** The page is a read and one act, and the act is the unlink:
a `VIEWER` reads the pair and both rows and is offered no press (`ACC-R13`).

**Where the page is, and what it does after the unlink.** The address is `/transactions/pair/{link_id}`,
under the transaction list's own area, because a pair is read from a row of that list. After the unlink
the pair no longer exists, so the page returns to the list rather than drawing an empty pair: both rows
are ordinary rows there, and the list is where both of them are read.

---

## 4. The requirements, as they would read in `002`

**Added, in §3.5a *Purchases paid through a wallet*, after `ACC-R77`**

- **ACC-R78** A transaction read by any route that answers transactions SHALL name the paid-through link
  it is an end of, and which end it is, as a transfer's read names its link (`ACC-R27`). The transaction
  list SHALL mark both ends of a paid-through link: each SHALL name the account at the other end — the
  purchase *Paid with* the funding's account, the funding *Paid through* the wallet — and each SHALL offer
  to open the pair (`ACC-R79`) and to unlink it (`ACC-R75`). A row that is an end of a paid-through link
  SHALL NOT offer its delete while the link stands (`ACC-R75`). *(Added on 2026-12-13 by
  `docs/amendments/002-accounts-transactions-the-pair-view.md`.)*
- **ACC-R79** A paid-through link SHALL be readable on its own: the read SHALL name the link's id, the
  instant it was made, and its two ends — the purchase and the funding — each with the facts `ACC-R18`
  gives a transaction. The read SHALL be refused as if the link did not exist when no link has that id, and
  the same way when the viewer may not read either of the two accounts (`ACC-R11`, `ACC-R37`).
  *(Added on 2026-12-13 by the same amendment.)*

**Added scenarios, in §4.5**

- **ACC-S83** *(R78)* GIVEN a purchase of −2500 in the wallet "PayPal" and its funding of −2500 in
  "Everyday Checking", WHEN the transaction list is read, THEN each of the two rows names the link it is
  an end of and which end it is, each names the account at the other end, each offers to open the pair and
  to unlink it, and neither offers its delete; and WHEN the funding's own delete is requested, THEN it is
  refused and the row is unchanged. *(Added on 2026-12-13 by the same amendment.)*
- **ACC-S84** *(R79)* GIVEN a linked paid-through pair, WHEN the link is read by its id, THEN the answer
  names the link, the instant it was made and its two ends, the purchase and the funding, each with its
  row's own date, description, account, category and amount; and WHEN the link is read by an id no link
  holds, THEN the read is refused as if it did not exist; and WHEN a member who may not read one of the
  two accounts reads it, THEN it is refused the same way and nothing of the pair is named. *(Added on
  2026-12-13 by the same amendment.)*

---

## 5. The choices this draft makes, each one the review may move

1. **The press opens a page of the pair's own**, at `/transactions/pair/{link_id}`, rather than opening
   the other row's editor or leaving the icon drawn and unbuilt. The user chose this on 2026-12-13 among
   the three, and the drawing is `docs/mocks/phase-22-paid-through/pair.html`.
2. **The page names the two ends by their role** — *The purchase* and *The funding* — and each carries the
   other's name in a sub line, which is the phase amendment's decision 4 said in the same words the list's
   row says them.
3. **The page draws what the figures do**, because `ACC-R74` is the one rule a member cannot see from the
   two rows: the funding is in the account's list and out of every figure.
4. **The page returns to the list after the unlink.** An empty pair page would have to invent a state for
   a link that no longer exists; the list already draws both rows as ordinary rows.
5. **The row's answer carries the link and the end, and nothing of the other row.** The other end's
   account, date and amount come from the pair's own read, one for each marked row. **If the review would
   rather have one read per page**, the alternative is the other end's account, date and amount inside the
   row's own answer, and it is this one clause that changes.
6. **The mark is a word, not a colour** (`SPD-R34`): *Paid through* is a pill on the row, and the wallet's
   account carries the drawn wallet in front of its name, as the list already draws it.
7. **A Viewer's refusal is the read's own.** A `VIEWER` may read money data, so a Viewer reads the pair;
   what they are not offered is the press (`ACC-R13`). The refusal of `ACC-R79` is about the *accounts* a
   link touches, not about the role.

---

## 6. What the change touches, and the tests that move with it

**Specs.** `002` alone: `ACC-R78` and `ACC-R79` added to §3.5a, and `ACC-S83` and `ACC-S84` to §4.5. The
scenario total `backend/tests/unit/test_scripts.py` pins moves from 499 to 501, and `ACC` from 82 to 84.
No other specification moves: a link, a row's marks and a screen of the money area are `002`'s, and the
seven child specs the phase's own amendment touched name the *figures* a funding is left out of, which
this amendment does not change.

**Backend.**

- `spendle/accounts/api/facts.py`: `TransactionFacts` gains `paid_through` — the link's id and which end
  the row is — and `transaction_facts` hands over the `PaidThroughEnd` the read already put on the row
  (`spendle/accounts/adapters/transactions.py`, built in 22.2). Nothing else of a row's answer moves, and
  the two facts travel together because `ACC-R74` cannot be read from the link's id alone.
- `spendle/accounts/application/paid_through.py`: `ReadPaidThroughLink`, over the `PaidThrough.find` the
  port already has (`accounts/application/ports.py`), reading both rows through the transactions port and
  refusing `PaidThroughLinkNotFound` (`accounts/domain/errors.py`) when the link is not there **or** when
  the viewer may not read either of its two accounts. That refusal exists and already cites `ACC-R75` with
  `ACC-R11`, so the read adds none.
- `spendle/accounts/api/paid_through.py`: `GET /api/paid-through/{link_id}`, answering
  `PaidThroughPairFacts` — the link, the instant and the two rows as `TransactionFacts`.
- The composition root wires the new use case, as it wires the five acts already there.

**Frontend.**

- `frontend/src/lib/api/accounts.ts`: `TransactionFacts.paid_through`, the pair's facts, and
  `readPaidThroughLink(linkId)`.
- `frontend/src/features/accounts/TransactionsScreen.tsx`: the **Paid through** pill, the two sub lines
  (from one read of the pair for each marked row), *Open pair* as an `IconLink` to the pair, *Unlink* as
  the alert icon it already is for a transfer (`ACC-R71`), and no *Delete* on either end while the link
  stands (`ACC-R75`).
- `frontend/src/features/accounts/PaidThroughPairScreen.tsx` (new) and its route, `transactions/pair/:linkId`
  in `features/accounts/routes.tsx`, drawn by `docs/mocks/phase-22-paid-through/pair.html`.
- The `WALLET` half of 22.5, which is this amendment's neighbour rather than its subject: `AccountType` in
  `lib/api/accounts.ts`, `TYPE_WORDS` in `features/accounts/wording.ts`, and the account form's list and
  its hint, all of `ACC-R02` as the phase's own amendment restated it.

**Tests that move, named now because each is an existing test being edited** (`.clinerules` section 4, an
approved change to the spec):

- `backend/tests/support/accounts.py`: the row helper gains a `paid_through` argument, because a row a
  test builds is a row a read hands over. It is a keyword with a default, so every existing caller keeps
  its meaning and no assertion moves.
- `backend/tests/unit/test_scripts.py`: the two pins of the paragraph above.
- `frontend/src/features/accounts/TransactionsScreen.test.tsx`: the `SPD-R37` case's list of acts gives
  the linked row *Open pair* beside *Unlink*, because the row now offers both. Every other assertion in
  that file is kept, and the row fixtures gain the new fact only where a test is about it.
- `frontend/src/features/accounts/wording.test.ts` and `AccountsScreen.test.tsx`: the seventh type's word
  and the form's list, which `ACC-S75`'s own test names.

**Not in this change, and named so it is not discovered later.** A transfer's row keeps *Open pair* drawn
and unbuilt, as phase 2 recorded and as `docs/mocks/phase-22-paid-through/transactions.html` draws it: the
press would need a page of a *transfer* pair and a read of a transfer link, and no requirement names
either — `ACC-R29` gives the removal of a transfer link and nothing reads one back. `ACC-R78` is about a
paid-through link and says nothing of a transfer's row. **If the review wants the two kinds to answer
alike**, that is a third amendment: a read of a transfer link, and what a page of an opposite-amount pair
draws.

---

## 7. The slices this lands in, once approved

**22.5a the read and the row's fact**: this amendment applied to `002` with the scenario pins moved, then
the read of a link, the fact a row carries, and their tests — `ACC-S83` and `ACC-S84` through the real HTTP
layer. **22.5b the frontend**: the row's marks, the pair page, the unlink's confirmation and the `WALLET`
type, each a RED run of its own tests and then the least code that passes them. Both halves are 22.5 of
`PLAN.md`'s phase 22, which the drawing's arrival split in two.



