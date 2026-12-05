"""The dashboard's rules: the freshness of the synced input and the wrapper every panel answers in.

Nothing here reads a database, a route or another area's record: the two modules below are the rule
`DSH-R22` states about a sync older than 48 hours, the seven panels of `DSH-R13` to `DSH-R20` as
names
with the sources their figures come from, and the state every panel's refusal to look complete is
carried in (`DSH-R12`). The figures themselves are other areas' and are crossed as records both
areas
can name (`spendle.shared.domain.forecast_figures`).
"""
