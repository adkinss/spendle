"""Readiness: ask every part, then say which one failed (`OPS-R09` to `OPS-R11`)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from spendle.operations.application.ports import ReadinessProbe

Verdict = Literal["ok", "failed"]


@dataclass(frozen=True)
class Readiness:
    """The answer to a readiness check: ready or not, and a verdict for each part."""

    ready: bool
    checks: dict[str, Verdict]

    def as_body(self) -> dict[str, object]:
        """`OPS-R10`: the verdicts and nothing else — no household data and no setting value."""
        checks: dict[str, str] = dict(self.checks)
        return {"status": "ok" if self.ready else "unavailable", "checks": checks}


async def check_readiness(probes: Sequence[ReadinessProbe]) -> Readiness:
    """Run every probe and collect its verdict, in the order the probes were given."""
    checks: dict[str, Verdict] = {}
    for probe in probes:
        checks[probe.name] = "ok" if await probe.healthy() else "failed"
    return Readiness(ready=all(verdict == "ok" for verdict in checks.values()), checks=checks)
