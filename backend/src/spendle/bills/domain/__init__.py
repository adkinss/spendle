"""The bills rules: finding a repeating payment, the bill a member confirms, and what its due dates
are.

Nothing here reads a database, a clock or a setting. The rows detection runs over are passed in
(`BIL-R01`), the instants an act happened at are passed in, and the date a state is read against
will be too — which is what makes every rule in this package testable at its edges (`PLAN.md`
sections 3 and 4).

Slice 5.1 is `detection.py`: the groups, the cadences, the amounts and the exclusions. Slice 5.2
adds the rest of what a proposal leaves behind — `candidates.py` (the row a run writes, `BIL-R07`)
and `dismissals.py` (a member's no, and the six months it holds for, `BIL-R12`) — and `bills.py`,
which is `BIL-R10`'s record, `BIL-R14`'s prefills, `BIL-R13`'s one-off and `BIL-R19`'s change. The
due dates of `BIL-R16` to `BIL-R21` arrive in 5.3, and the states of `BIL-R29` to `R33` in 5.5.
"""
