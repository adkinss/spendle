"""The bills rules: finding a repeating payment, and what its due dates are.

Nothing here reads a database, a clock or a setting. The rows detection runs over are passed in
(`BIL-R01`), and the date a state is read against will be passed in too, which is what makes every
rule in this package testable at its edges (`PLAN.md` sections 3 and 4). Slice 5.1 is detection
alone; the due dates of `BIL-R16` to `BIL-R21` arrive in 5.3.
"""
