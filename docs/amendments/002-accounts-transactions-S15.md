# An amendment to `ACC-S15`

**Status: applied on 2026-11-29, by the user's instruction, to `specs/002-accounts-transactions.md`.**
The proposal below was written by slice 2.1, which found the scenario in no slice of `PLAN.md` section 6
and its two figures unreachable from one another; the user approved the smallest wording, and it is now
the scenario's wording. What changed, exactly:

```
- **ACC-S15** *(R15)* GIVEN a manual account with an opening balance of 10000 minor units (100.00) and
-  transactions of -2500, -1500 and 3000, WHEN its balance is read, THEN it is 9000 minor units, and WHEN
-  a transaction is deleted, THEN it is 5500.
+ **ACC-S15** *(R15)* GIVEN a manual account with an opening balance of 10000 minor units (100.00) and
+  transactions of -2500, -1500 and 3000, WHEN its balance is read, THEN it is 9000 minor units, and WHEN
+  the 3000 transaction is deleted, THEN it is 6000.
```

`ACC-R15` itself is unchanged, no other scenario was touched, and the two alternatives recorded below
were **not** taken: all three keep this scenario's account, its opening balance and its three
transactions, and differ only in the row that is deleted and the figure that is left.

## What the spec said before

> **ACC-S15** *(R15)* GIVEN a manual account with an opening balance of 10000 minor units (100.00) and
> transactions of -2500, -1500 and 3000, WHEN its balance is read, THEN it is 9000 minor units, and WHEN
> a transaction is deleted, THEN it is 5500.

## Why the two halves cannot both be true

The GIVEN's own rows give the first figure, and it is right: `10000 - 2500 - 1500 + 3000 = 9000` minor
units, which is what `ACC-R15` computes and what `test_ACC_R15_a_manual_balance_is_its_opening_balance_plus_the_rows_it_holds`
asserts today.

The second figure cannot be reached by deleting any one of those three rows. From 9000:

| The transaction deleted | The balance that leaves |
| --- | --- |
| `-2500` | 11500 |
| `-1500` | 10500 |
| `3000` | 6000 |

5500 needs a row of `+3500` to be the one that goes, and the GIVEN holds no such row. The two readings
do not rescue each other either: had the rows been `-2500`, `-5000` and `3000`, the first figure would
be 5500 and the second could not be 9000 for the same reason. One of the scenario's two numbers has to
change, and the spec does not say which, so this is a question for the user and not a thing for a test
to settle quietly.

`ACC-R15` itself is not in doubt and is not unenforced: the rule — an opening balance plus the rows the
account still holds, recomputed rather than kept — is asserted in
`backend/tests/unit/accounts/test_balances.py`, including that a row no longer among them leaves the
balance (`rows` of `-2500`, `-1500`, `3000` give 9000; the same account without the `3000` row gives
6000; without the `-1500` row gives 10500). What cannot be done today is writing a test for the figure
5500 that does not disagree with the scenario's own GIVEN.

## The wording that was applied

The smallest change: keep the GIVEN exactly as it stands, and name the transaction that is deleted, so
the arithmetic is the one the GIVEN's rows give.

> **ACC-S15** *(R15)* GIVEN a manual account with an opening balance of 10000 minor units (100.00) and
> transactions of -2500, -1500 and 3000, WHEN its balance is read, THEN it is 9000 minor units, and WHEN
> the 3000 transaction is deleted, THEN it is 6000.

```diff
 - **ACC-S15** *(R15)* GIVEN a manual account with an opening balance of 10000 minor units (100.00) and
-  transactions of -2500, -1500 and 3000, WHEN its balance is read, THEN it is 9000 minor units, and WHEN
-  a transaction is deleted, THEN it is 5500.
+  transactions of -2500, -1500 and 3000, WHEN its balance is read, THEN it is 9000 minor units, and WHEN
+  the 3000 transaction is deleted, THEN it is 6000.
```

Two alternatives are equally consistent with the GIVEN, if 5500 is the figure that was meant to be kept:

- delete the `-1500` row and assert 10500; or
- delete the `-2500` row and assert 11500.

Each of the three keeps this scenario's account, its opening balance and its three transactions, and
only the deleted row and the resulting figure change.

## Where the scenario goes

`ACC-S15` is named by no test today. It was in no slice of `PLAN.md` section 6 either: slices 2.1 to 2.10
accounted for 51 of the spec's 52 scenarios, so the gap and the arithmetic are the same discovery. With
the wording applied it stays in slice 2.4 (manual transactions), which is where a real deletion exists to
assert: the test named after it will delete a stored row through the route and read the balance back, and
`test_ACC_R15_a_manual_balance_is_its_opening_balance_plus_the_rows_it_holds` in
`backend/tests/unit/accounts/test_balances.py` already holds the rule it serves.
