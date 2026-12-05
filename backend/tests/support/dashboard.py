"""Support for the dashboard's tests: the seven panel routes of decision **D17**.

A panel is read the way a screen reads it — its own route, with `?month=` when the panel is about a
month — and what a test asserts on is the wrapper `DSH-R04` asks for: the panel's figures, the
endpoint
they came from, the freshness of the synced input, whether it is stale and, when it is, why it is
partial. The routes are named from `spendle.dashboard.domain.panels`, so a test says the panel and
nothing else and a renamed path cannot leave a test pointing at an address nothing answers.
"""

from __future__ import annotations

from typing import Any

import httpx

from spendle.dashboard.domain.months import MONTH_CONTROL_PATH
from spendle.dashboard.domain.panels import PanelName

#: `D17`: the seven panels, in the order the approved screen draws them.
THE_SEVEN_PANELS = tuple(PanelName)


async def read_the_month_control(
    client: httpx.AsyncClient, *, month: str | None = None
) -> httpx.Response:
    """`DSH-R02`, `DSH-S02`: the control's own read — the month shown, and the months offered."""
    if month is None:
        return await client.get(MONTH_CONTROL_PATH)
    return await client.get(MONTH_CONTROL_PATH, params={"month": month})


async def read_panel(
    client: httpx.AsyncClient, name: PanelName, *, month: str | None = None
) -> httpx.Response:
    """`DSH-R04`: one panel, through its own route, naming the month only if it takes one."""
    if month is None:
        return await client.get(name.path)
    return await client.get(name.path, params={"month": month})


async def read_every_panel(
    client: httpx.AsyncClient, *, month: str | None = None
) -> dict[PanelName, dict[str, Any]]:
    """`DSH-R11`: all seven panels, each on its own route, as one member's screen reads them.

    Every one of them is asserted to have answered, because a test about what a panel shows is worth
    nothing if the panel answered with a refusal.
    """
    held: dict[PanelName, dict[str, Any]] = {}
    for name in THE_SEVEN_PANELS:
        answered = await read_panel(client, name, month=month)
        assert answered.status_code == 200, (
            f"{name.value} answered {answered.status_code}: {answered.text}"
        )
        held[name] = answered.json()
    return held


def the_figures(panel: dict[str, Any]) -> dict[str, Any]:
    """`DSH-R04`: the figures one panel answered with, whichever shape they are in."""
    figures = panel["figures"]
    assert isinstance(figures, dict)
    return figures
