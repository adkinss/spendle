"""The insights area: everything `specs/007-insights.md` owns.

The rules live in `domain/`, the use cases in `application/`, the database in `adapters/` and
the routes in `api/` (`PLAN.md` section 3). `tests/unit/test_layering.py` fails the build when
an arrow between those layers points the wrong way.

Slice 7.1 is the engine, and it is the whole of this area so far: the vocabulary of a finding
and of the insight it becomes (`INS-R01` to `R05`), asking every rule over the rows read once
for the run and recording a rule that failed rather than letting its silence pass (`INS-R07`,
`INS-R10`), and settling what the rules found against what the household already holds — a
repeat raising nothing new, moved evidence updating a row rather than raising a second, and a
finding that stopped being true withdrawn and kept (`INS-R11`, `INS-R12`). Slice 7.2 is the
three tables and the adapter that gathers the survey and writes that answer; 7.3 is the six
rules of `007` section 3.3; 7.4 is the per-member states, the filters and the list; and 7.5 is
the Insights screens.
"""
