"""The tags use cases: the set, a create, and the acts on one tag.

Everything here is written over the ports of `ports.py`, so a use case names no repository, no SQL
and no library, and the store's only job is to have read honestly (`PLAN.md` section 3). What a use
case decides is the order of the checks, what is read once, and which writes are one transaction.
"""
