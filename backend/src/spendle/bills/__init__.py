"""The bills and subscriptions area: everything `specs/005-bills.md` owns.

The rules live in `domain/`, the use cases in `application/`, the database in `adapters/` and the
routes in `api/` (`PLAN.md` section 3). `tests/unit/test_layering.py` fails the build when an arrow
between those layers points the wrong way. Slice 5.1 is the first layer alone: finding a repeating
payment among transactions, which is a computation and proposes nothing else (`BIL-R09`).
"""
