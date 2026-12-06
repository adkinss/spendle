"""`OPS-R38`: the switch that decides whether a log line carries the household's own figures.

`OPS-R37` says a log line carries no transaction description, no amount, no account name and no
institution name **at its normal level**; `OPS-R38` says an Owner may raise that level for
debugging. The two together need one thing the logging adapter cannot own by itself: a value that
says which level is in force *now*, that a use case can move and the adapter can read as it writes
each line.

It lives in `shared/domain` rather than beside the adapter because two layers hold the same one: the
operations adapter reads it as it formats a line, and the identity area's settings use case turns it
when an Owner changes the setting — and an application layer may not reach into another area's
adapters (`PLAN.md` section 3). One holder, handed to both by the composition root, is what keeps
the switch and the setting from drifting apart.
"""

from __future__ import annotations


class LogDetail:
    """`OPS-R38`: whether a line carries household figures, as the household's own setting decides.

    A holder rather than a plain `bool`, because the switch is the *household's* and may be turned
    while a process runs: the redactor asks it as it writes each line, so a raise takes effect on
    the next line rather than at the next restart. It starts at `OPS-R37`'s normal level — what a
    household has until an Owner says otherwise — and a plain `False` is that same thing for a
    caller that is only writing one line.
    """

    def __init__(self, *, detailed: bool = False) -> None:
        self._detailed = detailed

    @property
    def detailed(self) -> bool:
        """Whether the extra detail is written now."""
        return self._detailed

    def follow(self, *, detailed: bool) -> None:
        """`OPS-R38`: follow the household's setting, which a use case has just written."""
        self._detailed = detailed
