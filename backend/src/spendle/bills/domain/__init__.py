"""The bills rules: finding a repeating payment, the bill a member confirms, what its due dates are,
and which payment paid one.

Nothing here reads a database, a clock or a setting. The rows detection runs over are passed in
(`BIL-R01`), the transaction a match is judged by is passed in (`BIL-R22`), the instants an act
happened at are passed in, and the date a state is read against will be too — which is what makes
every rule in this package testable at its edges (`PLAN.md` sections 3 and 4).

Slice 5.1 is `detection.py`: the groups, the cadences, the amounts and the exclusions. Slice 5.2
adds the rest of what a proposal leaves behind — `candidates.py` (the row a run writes, `BIL-R07`)
and `dismissals.py` (a member's no, and the six months it holds for, `BIL-R12`) — and `bills.py`,
which is `BIL-R10`'s record, `BIL-R14`'s prefills, `BIL-R13`'s one-off and `BIL-R19`'s change.
Slice 5.3 adds `occurrences.py` — the dates a bill falls due on, the window a payment has and
which of them are already past (`BIL-R16` to `R20`) — and `bills.py` gains the two state moves of
`BIL-R21`, `paused` and `resumed`. Slice 5.4 adds `matching.py` — the six conditions of a match,
the room around an amount and which of two dates or two transactions wins (`BIL-R22` to `R24`) —
and `unmatches.py`, which is the pair a member's own unlink keeps the rule away from (`BIL-R26`,
`R27`). Slice 5.5 adds `states.py` — the state a date is shown as, the text every state is read as
and the thirty days a member reads next (`BIL-R29` to `R33`). Slice 5.6 adds `prices.py` — the
entry a member's own link of an out-of-tolerance payment records, and the acceptance that makes it
the bill's expectation (`BIL-R34`, `BIL-R35`) — and `visibility.py`, which is the one line
`BIL-R36` and `BIL-R37` come to here: a bill whose account a member may not read is not a bill they
may see.
"""
