"""The forecast area's HTTP layer: the one answer, at the one address every caller reads.

`forecast.py` holds the route (`GET /api/forecast`, `FCT-R31`), `facts.py` holds the shape a client
is told it in — the five figures of `FCT-R26` with the evidence behind each of them, the statement
of `FCT-R28` and the freshness of `FCT-R30` — and `viewer.py` declares this area's own
`RequestViewer`, for the reason every other area does: a bounded context resolves a request to a
viewer through the identity area's rules and never through that area's modules (`PLAN.md` section
3). The composition root in `spendle.entrypoints.api` builds it.
"""
