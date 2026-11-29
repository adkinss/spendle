"""The identity rules: login names, passwords, members, roles, links, sessions and tokens.

Nothing here reads a database, a clock or a setting. The clock, the token key and the household as
it stands are all passed in, which is what makes every rule in this package testable at its edges
(`PLAN.md` sections 3 and 4).
"""
