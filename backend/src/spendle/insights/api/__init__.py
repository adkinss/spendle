"""The insights area's HTTP layer: the list, one finding, and the two acts under it.

One router, `insights`, holds all four routes, because `INS-R27` and `INS-R28` make the list one
address with a window and two filters rather than four answers, and both acts belong to a finding
the list and the single read already carry. `viewer.py` declares this area's own `RequestViewer`
and `facts.py` holds the shapes a client is told them in; the composition root in
`spendle.entrypoints.api` builds the router and the area's database (`PLAN.md` section 3).
"""
