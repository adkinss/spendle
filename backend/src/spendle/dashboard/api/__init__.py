"""The dashboard's routes and the shapes they answer in (`DSH-R04`, `D17`).

`spendle.dashboard.api.panels` holds the seven addresses of decision **D17** — one route per panel,
so
that a panel really loads, fails and times out on its own (`DSH-S06`, `DSH-S07`) — and
`spendle.dashboard.api.facts` is the one wrapper they all answer in: the panel's figures, the
endpoint
they came from, the freshness of the synced input, whether it is stale and why it is partial.
"""
