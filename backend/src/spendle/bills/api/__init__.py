"""The bills area's HTTP layer: the list, one bill, its dates, a finding and a price.

The five routers are `bills` (the list, one bill, adding and changing, and the two state moves),
`candidates` (the findings and the two answers a member can give one), `dismissals` (the groups
answered "no", and the restore), `occurrences` (the acts on one date, and the rows near it that did
not pay it) and `prices` (the acceptance). `viewer.py` declares this area's own `RequestViewer` and
`facts.py` holds the shapes a client is told them in; the composition root in
`spendle.entrypoints.api` builds all five (`PLAN.md` section 3).
"""
