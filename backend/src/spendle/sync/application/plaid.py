"""The household's Plaid keys, and the first step of making a connection (`PLD-R01` to `R05`).

Three acts, and each is one thing the Plaid page draws. **Entering the keys** (`PLD-R01`) is a
check of exactly one call, and only after it succeeds is a row written, so a refusal leaves the
table exactly as it was; replacing them is the same act, and no connection is read or written by it.
**Reading the keys' facts** (`PLD-R21`) says whether keys are held, how their client ID ends, when
they were checked and by whom, and never the keys. **Asking for a link token** (`PLD-R05`) is the
first step of *Connect a bank*: the household's room is read first (`SYN-R06`, `PLD-R04`), then the
keys, and only then is Plaid asked, so a refusal never reaches Plaid.

Every act is an Owner's (`SYN-R01`). The link token is returned and kept nowhere: it is in the one
answer of the act that made it, which is the exception the amended `PLD-R02` names, and in no log
line, no audit record and no row.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime

from spendle.shared.domain.clock import Clock
from spendle.shared.domain.viewer import Viewer
from spendle.sync.application.ports import Database, Plaid
from spendle.sync.domain.connections import require_an_owner, require_room_for_another
from spendle.sync.domain.errors import PlaidKeysMissing, PlaidKeysRefused, PlaidRefused
from spendle.sync.domain.plaid import PlaidKeys
from spendle.sync.domain.services import Service

#: `SYN-R11`, `OPS-R37`: the logger these acts write their one line to, named once so a test can
#: read it back rather than guess it. The line names the household's act and never a value of the
#: keys.
PLAID_KEYS_LOGGER = "spendle.sync.application.plaid"

#: `SYN-R53`: the service every connection this module makes room for is of.
PLAID = Service.PLAID

logger = logging.getLogger(PLAID_KEYS_LOGGER)


@dataclass(frozen=True)
class KeysFacts:
    """`PLD-R21`: what Spendle holds about the household's keys, and nothing more.

    `held` is the whole answer for a household with none. The rest is the last four characters of
    the client ID, the time of the check and the name of the Owner who made it: the secret and the
    rest of the client ID are not here, so no response can carry them.
    """

    held: bool
    client_id_ends_in: str | None = None
    checked_at: datetime | None = None
    checked_by: str | None = None


async def check_the_keys(plaid: Plaid, keys: PlaidKeys) -> None:
    """`PLD-R01`: one call, and Plaid's refusal of the keys in this area's own words.

    Every other way the call can fail \u2014 a Plaid that does not answer, an answer that cannot be
    read, an address the rule refuses \u2014 is left as it is, because each is its own failure with
    its own sentence and none of them is the household's mistake. What is turned into this area's
    refusal is the one that *is* about the two values: Plaid would not accept them.
    """
    try:
        await plaid.check_keys(keys)
    except PlaidRefused as refused:
        if refused.error_code in KEYS_REFUSED_CODES:
            raise PlaidKeysRefused() from refused
        raise


#: `PLD-R01`, `PLD-R18`: the `error_code`s that mean the two values are wrong. Plaid answers
#: `INVALID_API_KEYS` for a wrong secret and `INVALID_CLIENT_ID` for a wrong client ID, and the
#: household's mistake is the same in both: copy the values again.
KEYS_REFUSED_CODES = frozenset(
    {"INVALID_API_KEYS", "INVALID_CLIENT_ID", "UNAUTHORIZED_ENVIRONMENT"}
)


class EnterPlaidKeys:
    """`PLD-R01`, `PLD-S01`, `PLD-S02`: keys checked once, then stored, replacing any held."""

    def __init__(self, *, database: Database, plaid: Plaid, clock: Clock) -> None:
        self._database = database
        self._plaid = plaid
        self._clock = clock

    async def __call__(self, *, viewer: Viewer, client_id: str, secret: str) -> KeysFacts:
        """The facts of the keys now held, or the refusal of a viewer or of the keys."""
        require_an_owner(viewer)
        keys = PlaidKeys(client_id=client_id.strip(), secret=secret.strip())
        await check_the_keys(self._plaid, keys)
        now = self._clock.now()
        async with self._database.repositories() as repositories:
            # `PLD-R01`: one row for the household, replaced in one statement. A connection is
            # not read here and not written, so none changes when the keys do.
            await repositories.plaid_keys.save(
                viewer.household_id, keys=keys, checked_at=now, checked_by=viewer.member_id
            )
            name = await repositories.members.display_name_of(viewer.member_id)
        logger.info("stored the household's Plaid keys", extra={"fields": {"service": PLAID.value}})
        return KeysFacts(
            held=True, client_id_ends_in=keys.ending(), checked_at=now, checked_by=name
        )


class ReadPlaidKeys:
    """`PLD-R21`, `PLD-S25`: what Spendle holds about the keys, and never the keys."""

    def __init__(self, *, database: Database) -> None:
        self._database = database

    async def __call__(self, *, viewer: Viewer) -> KeysFacts:
        """The facts of the keys held, or the one fact that none are."""
        require_an_owner(viewer)
        async with self._database.repositories() as repositories:
            held = await repositories.plaid_keys.find(viewer.household_id)
            if held is None:
                return KeysFacts(held=False)
            name = await repositories.members.display_name_of(held.checked_by_member_id)
        return KeysFacts(
            held=True,
            client_id_ends_in=held.keys.ending(),
            checked_at=held.checked_at,
            checked_by=name,
        )


class AskForALinkToken:
    """`PLD-R04`, `PLD-R05`, `PLD-S05`: the first step of *Connect a bank*."""

    def __init__(self, *, database: Database, plaid: Plaid) -> None:
        self._database = database
        self._plaid = plaid

    async def __call__(self, *, viewer: Viewer) -> str:
        """One link token, or the refusal of a viewer, of a full service or of missing keys."""
        require_an_owner(viewer)
        async with self._database.repositories() as repositories:
            # `SYN-R06`: the room is read first, so a full service never reaches Plaid.
            require_room_for_another(
                await repositories.connections.count_live(viewer.household_id, service=PLAID),
                service=PLAID,
            )
            held = await repositories.plaid_keys.find(viewer.household_id)
        if held is None:
            raise PlaidKeysMissing()
        return await self._plaid.link_token(held.keys, household_id=viewer.household_id)
