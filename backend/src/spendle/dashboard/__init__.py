"""The dashboard: the panels of `specs/008-dashboard.md`, read from the areas that own their
figures.

This package is where `DSH-R04` is made true — every figure a panel shows comes from the endpoint
that
owns it — and where `DSH-R12`'s two states a panel can be in are decided: the figures are stale, or
they
are incomplete for a reason the panel says out loud. It owns no figure of its own: the layers below
read
the areas' own acts through ports (`PLAN.md` section 3) and this area adds the provenance, the
freshness
and the state, never a second computation of anything (`SPD-R36`).
"""
