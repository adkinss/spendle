# An amendment to `002-accounts-transactions.md`: a stored row can carry the bank's later word about it

**Status: drafted on 2026-12-16 for slice 27.5 of `PLAN.md` (D73), and approved by the user on 2026-12-16.**
It is applied to `specs/` by slice 27.5, with the tests that prove it. The user chose this home for the mark on 2026-12-16
when asked where `PLD-R16`'s mark should live: a nullable column on `transactions`, with this amendment
first.

---

## 1. Why

`PLD-R16` says a Plaid `modified` or `removed` entry that names a row Spendle holds SHALL NOT change or
delete it (`SYN-R40`, `SYN-R44`), and that the row's page SHALL say that the bank changed it or withdrew
it after Spendle stored it. `ACC-R18` lists the facts of a transaction and has no place for that word. A
row that says nothing would hide the one fact a member needs to decide whether to trust their own copy.

## 2. The behaviour proposed

- **ACC-R18 (restated).** A transaction SHALL also have an optional **bank mark**: `CHANGED` or
  `WITHDRAWN`, and the time a sync saw it. A row has no mark until a sync sets one.
- **ACC-R80 (new).** A sync SHALL set the bank mark of a row of origin `SYNC`, and SHALL set nothing else
  on that row (`SPD-R18`, `ACC-R21`, `ACC-R22`). `WITHDRAWN` SHALL win over `CHANGED`: a row marked
  `WITHDRAWN` SHALL NOT go back to `CHANGED`, and a second mark of the same word SHALL keep the first
  time. No member and no import SHALL be able to set, change or clear the mark. A read of a row SHALL
  carry the mark and its time, and a row with none SHALL carry none.
- **The words.** The row's page SHALL say, for `CHANGED`: *The bank changed this transaction after
  Spendle stored it. Spendle kept your version. Your category, payee and note stay as they are.* and for
  `WITHDRAWN`: *The bank withdrew this transaction after Spendle stored it. Spendle kept it. Delete it
  yourself if it is wrong.* These are the approved drawing's words
  (`docs/mocks/phase-27-plaid/states.html`). The page itself is slice 27.8's.
- **ACC-S85 (new)** *(R18, R80)* GIVEN a stored row of origin `SYNC` whose category, payee and note a
  member set, WHEN a sync marks it `CHANGED` and later `WITHDRAWN`, THEN its date, amount, description,
  category, payee and note are unchanged and its read carries `WITHDRAWN` and the time of that mark; and
  WHEN a later sync names it as `CHANGED` again, THEN the mark stays `WITHDRAWN`; and GIVEN a member's
  own edit of the row, THEN the mark is not among the fields it may change.

## 3. What this does not do

It does not apply a bank's change, and it does not delete a withdrawn row (`SYN-R40`, `SYN-R44`). It
adds no screen: the sentence is drawn by slice 27.8 from the mock the user approved. It marks no row of
origin `MANUAL` or `IMPORT`.

## 4. The effect on the pins

One scenario is added, so the scenario pin moves **578 → 579** with the spec edit, and the `ACC` count
rises by one. Phase 26's later move is then **579 → 584**.
