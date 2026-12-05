"""The dashboard's rules: freshness, the panels' wrapper, and the month control's window.

Nothing here reads a database, a route or another area's record. The three modules below are the
rule `DSH-R22` states about a sync older than 48 hours, the seven panels of `DSH-R13` to `DSH-R20`
as names with the sources their figures come from and the kind of figure each tile carries
(`DSH-R02`), and the thirteen months `DSH-R02` lets a control offer and the month `DSH-R01` opens
the screen on.
The figures themselves are other areas' and are crossed as records both areas can name
(`spendle.shared.domain.forecast_figures`).
"""
