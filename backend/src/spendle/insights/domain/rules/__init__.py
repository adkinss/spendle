"""`007` section 3.3: the six rules of version 1, one module each (`INS-R06`).

A rule is one named, separately tested computation over the survey (`INS-R07`,
`spendle.insights.domain.survey`) that answers with zero or more `Finding`s and with nothing at all
when its own thresholds are not met. `spendle.insights.domain.engine.Rule` is the port each of them
satisfies, and `INS-S06` asks for each to have a named test of its own, so the scenarios a rule
answers to (`INS-S15` to `INS-S24`) are named by the test file beside it.

The rules arrive one slice at a time, and each is a module of its own rather than a sixth of one
file, so a rule's thresholds, its confidence and its own wording are read where it is written:
`price_increased`, `duplicate_subscription`, `category_above_usual`, `bill_earlier_or_extra`,
`new_repeating_charge` and `bank_fees` — the six `INS-R06` names, one each — and `wording.py`, the
counts and month names two of them share rather than each writing its own.

**No rule reads another area's vocabulary.** A bill's cadence crosses as `times_a_year`, its kind
as a yes or a no, and a window as two dates, so every rule here is a function of
`spendle.insights.domain` and of `spendle.shared.domain` and of nothing else (`PLAN.md` section 3).
"""
