# Two corrections to `005-bills.md`: a pair that cannot be three, and a severed sentence

**Status: proposed on 2026-12-03 by slice 5.1, awaiting the user's decision.** Nothing in
`specs/005-bills.md` has been changed. Both are defects found while reading the spec against its own
requirements before writing the detection tests; neither is a change of intent, and the first needs a
wording the user chooses.

## 1. `BIL-S08` cannot hold as written

```
- **BIL-S08** *(R01, R02)* GIVEN two "NETFLIX" transactions on two different accounts, WHEN detection
  runs, THEN two candidates exist, one per account.
```

`BIL-R04` requires **3 occurrences** for a weekly, fortnightly or monthly candidate, and 2 for a
quarterly or annual one. Two rows, one on each account, are one row per account: no group reaches a
candidate's least number of occurrences under any cadence, so the scenario's `THEN` — *two candidates
exist* — is unreachable, however right its point is. The point it is making is sound and is
`BIL-R01`'s: grouping is by merchant **and account**, so the same merchant on two accounts is two
repeating payments and not one of six occurrences.

**The wording proposed**, which keeps the point and states the rows:

```diff
- - **BIL-S08** *(R01, R02)* GIVEN two "NETFLIX" transactions on two different accounts, WHEN detection
-   runs, THEN two candidates exist, one per account.
+ - **BIL-S08** *(R01, R02)* GIVEN three "NETFLIX" transactions dated the same three months on each of
+   two accounts, WHEN detection runs, THEN two candidates exist, one per account, each of three
+   occurrences and naming its own account.
```

The alternative is to leave the words and read them as "two *repeating payments*, one per account",
which is a reading no requirement supports and which a test cannot be written from without inventing
the three rows anyway — so the amendment is the honest of the two.

What slice 5.1 asserts until this is decided: the test named `test_BIL_S08_…` holds the proposed
wording (three rows on each of two accounts), and its docstring says so, so the day the user decides
the other way the test is corrected rather than quietly reinterpreted.

## 2. `BIL-S18`'s last two words are in the wrong place

```
- **BIL-S18** *(R21)* GIVEN a confirmed bill, WHEN it is paused, THEN its occurrences are still
  readable in its history and it is no longer counted as committed; WHEN it is resumed, THEN it is

### 4.4 Matching a payment to a due date
```

and, at the very end of section 4, after `BIL-S37`:

```
  counted again.
```

The sentence's tail was left behind when section 4.4 was inserted between them, so `BIL-S18` ends
mid-clause and the file's last line belongs to nothing. No requirement, no scenario and no intent
changes: the repair is to move those two words back where they were read.

```diff
   readable in its history and it is no longer counted as committed; WHEN it is resumed, THEN it is
+  counted again.
```

Two smaller observations from the same reading, neither of which needs a wording change and both worth
recording: `BIL-S18` is the one scenario of section 4 without a full stop, which is the seam the tail
came away from; and `BIL-S07`'s "monthly pair" is exact rather than loose — a transfer link joins
**two** rows (`ACC-R27`, `ACC-R28`), so the only cadences a linked pair could ever satisfy are the two
that need two occurrences, and that is where its exclusion does its work (slice 5.1's test takes the
contrast: the same pair, unlinked, *is* a candidate).
