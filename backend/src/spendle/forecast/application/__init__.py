"""The forecast area's use cases: what a read of a forecast is made of (`PLAN.md` section 3).

Slice 6.2 is `actual.py`: the current month's actual figures, taken from the categories area's one
computation rather than added up again (`FCT-R06`, `R07`). Slice 6.3 adds the committed part, which
is the bills falling due in a period (`FCT-R08` to `R15`); slice 6.4 adds the projected part,
modelled from the household's own history (`FCT-R16` to `R21`); and slice 6.5 adds the guarantees
and the basis statement a forecast carries about itself (`FCT-R22` to `R31`). `ports.py` declares
what each of those reads needs from the areas that own it. The routes and the Forecast page arrive
with the screens in slice 6.6.
"""
