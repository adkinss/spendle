"""The forecast rules: how far ahead a forecast looks, and what it is made of.

Nothing here reads a database, a clock of its own or a setting. The rows a projection averages are
passed in, the bills the committed part is summed from are passed in, and the instant every figure
is read at comes from the `Clock` the caller hands over (`FCT-R03`) — which is what makes every
rule in this package testable at its edges (`PLAN.md` sections 3 and 4).

Slice 6.1 is `horizon.py`: the current month and the three after it, the month in progress with its
days elapsed and remaining, and the two rules that nothing is stored and no past month appears
(`FCT-R01` to `R05`). Slice 6.2 adds **no module here**, and that is the slice's own point:
`FCT-R06` makes a month's actual figures the category totals the categories area computes, so there
is no arithmetic for this package to hold — the read is `application/actual.py` over a record both
areas can name (`spendle.shared.domain.totals`). Slice 6.3 adds `committed.py`, the bills falling
due in a period (`FCT-R08` to `R14`), and `figures.py`, the three kinds a forecast's amounts come in
(`FCT-R13`, `R20`, `R26`); slice 6.4 adds `projected.py`, the part modelled from the household's own
history (`FCT-R15` to `R21`); and slice 6.5 adds three: `basis.py`, the statement a forecast carries
about itself (`FCT-R28`, `R29`), `freshness.py`, the age of its synced input (`FCT-R30`), and
`forecast.py`, the whole answer as one record (`FCT-R26`, `R31`). `LabelledAmount` joins
`figures.py`, because `FCT-R26` returns five figures each labelled with its kind (`SPD-R22`).
"""
