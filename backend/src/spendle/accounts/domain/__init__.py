"""The accounts rules: the accounts themselves, their types, their visibility and their balances.

Nothing here reads a database, a clock or a setting. The acting member, the household's active
account names and the amounts a balance is computed from are all passed in, which is what makes
every rule in this package testable at its edges (`PLAN.md` sections 3 and 4).
"""
