"""The forecast area: everything `specs/006-forecast.md` owns.

The rules live in `domain/`, the use cases in `application/`, the database in `adapters/` and the
routes in `api/` (`PLAN.md` section 3). `tests/unit/test_layering.py` fails the build when an arrow
between those layers points the wrong way. Slice 6.1 is the horizon and the clock: the current month
and the three after it, the days elapsed and remaining in the month in progress, the reference date
read from the clock, and the rules that nothing is stored and no past month appears (`FCT-R01` to
`R05`). Slice 6.2 is the actual figures of a month (`FCT-R06`, `R07`), read from the categories
area's one computation rather than added up again; slice 6.3 is the committed
part, which is the bills falling due in a period (`FCT-R08` to `R14`); slice 6.4 is the projected
part, modelled from the household's own history (`FCT-R15` to `R21`); and slice 6.5 is the whole
answer as one read — the three parts above, the statement it carries about itself (`FCT-R28`, `R29`)
and the freshness of its synced input (`FCT-R30`) — which is what `FCT-R22` to `R31` come to. The
routes and the Forecast page arrive with the screens in slice 6.6.
"""
