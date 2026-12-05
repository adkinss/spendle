"""The forecast area's crossings to other areas: what this area hands a neighbour that asks it.

`spendle/forecast/adapters/dashboard.py` is the first: the dashboard's panels read this area's
answer
(the whole forecast and the running balance) through ports the dashboard declares, and no area
reaches
into another's layers to get it (`PLAN.md` section 3). This area owns no table of its own
(`FCT-R04`),
so every crossing here stands in front of a use case of `spendle.forecast.application` rather than
in
front of a connection — which is why this package arrived with slice 8.2 rather than with phase 6.
"""
