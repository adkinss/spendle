"""The insights rules: what a finding is, and what one run makes of what the rules found.

Nothing here reads a database, a clock of its own or a setting. The rows a rule is handed are
gathered by the application layer and passed in, and the instant a run happens at comes from
the `Clock` the caller hands over (`SPD-R05`), which is what makes the whole engine testable
at its edges (`PLAN.md` sections 3 and 4).

Slice 7.1 is two modules. `insight.py` is the vocabulary: the six rules' names, the three
severities, confidence with the measure it came from, the three kinds of evidence row, the
figures a sentence is built from, an estimate with the period it is for, a `Finding`, and the
`Insight` it becomes. `engine.py` is the run: asking the rules (`INS-R07`, `INS-R10`) and
settling their findings against what is already stored (`INS-R11`, `INS-R12`). The six rules
of `007` section 3.3 are slice 7.3's, and the survey they read arrives with them.
"""
