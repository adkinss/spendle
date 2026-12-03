"""The bills and subscriptions area: everything `specs/005-bills.md` owns.

The rules live in `domain/`, the use cases in `application/`, the database in `adapters/` and the
routes in `api/` (`PLAN.md` section 3). `tests/unit/test_layering.py` fails the build when an
arrow between those layers points the wrong way. Slice 5.1 is finding a repeating payment among
transactions, which is a computation and proposes nothing else (`BIL-R09`); slice 5.2 is the five
tables that computation is stored in, the acts on what it finds and on a bill, and the six months
a dismissal holds (`BIL-R07`, `BIL-R10` to `R14`); slice 5.3 is the due dates of a confirmed bill
— the twelve months it falls due in, the clamp a short month takes, the window a payment may fall
in, and pausing and resuming (`BIL-R16` to `R21`); and slice 5.4 is which payment paid one of
those dates: the six conditions of a match, the three ways a transaction arrives, and the member's
own unlink, with the pairs a member has unmatched as the area's sixth table (`BIL-R22` to `R28`);
slice 5.5 is the state a date is shown as, the text it is read as and the skip a member makes; and
slice 5.6 is the price history a hand link records and an acceptance makes the bill's expectation,
with the scope every bill read is answered in (`BIL-R34` to `R37`). The routes arrive with the
screens in slice 5.7.
"""
