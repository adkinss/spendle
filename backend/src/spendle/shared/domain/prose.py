"""Prose a member reads: the small joins that turn a list of facts into one sentence.

`SPD-R27` puts the words a member reads in the sentence the server writes, and two places write
one out of a list: the currencies a PayPal sync passed over (`PPL-R16`) and the reasons an import
refused its rows (`SYN-R49`). The join is one join, so it is written once, here, rather than twice:
a second copy would be a second answer to how this project lists things.
"""

from __future__ import annotations

from collections.abc import Sequence


def and_listed(items: Sequence[str]) -> str:
    """The items, each once and in the order they arrived, as English lists them.

    *a*, *a and b*, *a, b and c* — no comma before the last, which is this project's own English:
    the approved pages list their columns that way, and a sentence of `PPL-R16` lists currencies so.
    An empty list has nothing to say, which is the empty string rather than a word this module made
    up: every caller has a sentence around this one.
    """
    seen: list[str] = []
    for item in items:
        if item not in seen:
            seen.append(item)
    if len(seen) < 2:
        return seen[0] if seen else ""
    return f"{', '.join(seen[:-1])} and {seen[-1]}"
