"""`SYN-R42`: a run's retries, and the waits between them.

One rule, one module: a transport failure or a `5xx` answer is tried **three** times more, with
increasing waits, all inside the one run — so a run is one row whatever number of calls it made, and
only a bank that did not *answer* is called again. A `402`, a `403`, an `errlist` entry that names
this connection, and a body that cannot be read are all answers
(`sync.domain.states.may_be_retried`), and repeating any of them would send the same request to the
same refusal.

**The wait is a seam, like the clock.** `Sleeper` is handed in by the composition root and defaults
to `asyncio.sleep`, so a deployment waits for real (one, two and four seconds: a bank having a
moment is not hammered, and a person watching a manual sync is not left waiting eleven) while a test
records the waits instead of spending them. `Sleeper`'s default is the reason this module is not
part of `connections.py`: the retry belongs to the sync's own act, not to a single call to the bank,
and the validation call of `SYN-R08` is deliberately *not* retried — `SYN-R42`'s budget is "within
the same run", and a validation is not a run.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime

from spendle.sync.application.connections import Attempt, attempt_at_the_bank
from spendle.sync.application.ports import BankProvider
from spendle.sync.domain.states import may_be_retried

#: `SYN-R42`: three retries after the first attempt, each waiting longer than the last.
RETRY_WAITS: tuple[float, ...] = (1.0, 2.0, 4.0)

#: How a wait is spent: `asyncio.sleep` in the application, a recorder in a test (`SYN-R42`).
type Sleeper = Callable[[float], Awaitable[None]]


async def wait_for(seconds: float) -> None:
    """The real wait, which is what a deployment gets and what no test spends (`SYN-R42`)."""
    await asyncio.sleep(seconds)


async def attempt_with_retries(
    attempt_once: Callable[[], Awaitable[Attempt]],
    *,
    sleeper: Sleeper = wait_for,
    waits: tuple[float, ...] = RETRY_WAITS,
) -> Attempt:
    """`SYN-R42`: the answer one run ends with, whatever it took to get it.

    The first attempt is made at once, and each retry waits longer than the one before it. What is
    returned is the last attempt — the success, or the failure the run is recorded as — so a caller
    reads one answer and never a list of them: `SYN-R47` gives a run one outcome and one sentence,
    and how many calls it took is not among the counts a screen shows.

    The *call* is handed in rather than the provider, because which provider a connection's own
    service calls for is `sync.application.connections`'s decision (`SYN-R53`) and not this
    module's: what is here is the retry, once, for whichever read the caller makes.
    """
    attempt = await attempt_once()
    for wait in waits:
        if not may_be_retried(attempt.outcome):
            return attempt
        await sleeper(wait)
        attempt = await attempt_once()
    return attempt


async def attempt_at_the_bank_with_retries(
    provider: BankProvider,
    access_url: str,
    *,
    since: datetime,
    until: datetime,
    sleeper: Sleeper = wait_for,
    waits: tuple[float, ...] = RETRY_WAITS,
) -> Attempt:
    """`SYN-R42`: `attempt_with_retries` over one SimpleFIN call, for the callers that make one."""
    return await attempt_with_retries(
        lambda: attempt_at_the_bank(provider, access_url, since=since, until=until),
        sleeper=sleeper,
        waits=waits,
    )
