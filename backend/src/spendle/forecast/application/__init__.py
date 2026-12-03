"""The forecast area's use cases: what a read of a forecast is made of (`PLAN.md` section 3).

Slice 6.2 is `actual.py`: the current month's actual figures, taken from the categories area's one
computation rather than added up again (`FCT-R06`, `R07`). Slice 6.3 adds `committed.py`, the part
made of the bills falling due in a period (`FCT-R08` to `R14`) — the dates come from the bills area
through the port, and which period each falls in is `spendle.forecast.domain.committed`; slice 6.4
adds the projected part, modelled from the household's own history (`FCT-R15` to `R21`); and slice
6.5 adds `forecast.py`, the whole answer as one read — the three parts above, the statement about
itself (`FCT-R28`, `R29`) and the freshness of the synced input (`FCT-R30`) — which is what `R31`
means by one computation shared with the dashboard. `ports.py` declares what each read needs from
the areas that own it. The routes and the Forecast page arrive with the screens in slice 6.6.
"""
