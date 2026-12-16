"""The household's Plaid keys, as the schema holds them (`PLD-R01`, `PLD-R02`, `PLD-R21`).

This is the only place the keys are ever seen. `save` is handed the keys and stores
`cipher.encrypt(...)` of their text (`SYN-R09`); `find` decrypts them back for a call. The row
is the household's, so a replacement is one upsert, and no connection is touched by it. Nothing
here returns a ciphertext, so a use case cannot write one down by accident (`SYN-R11`).
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.shared.application.ports import CredentialCipher
from spendle.sync.adapters import tables
from spendle.sync.domain.plaid import HeldKeys, PlaidKeys


class SqlPlaidKeys:
    """The `plaid_keys` table, with the cipher that guards the one secret in it."""

    def __init__(self, connection: AsyncConnection, *, cipher: CredentialCipher) -> None:
        self._connection = connection
        self._cipher = cipher

    async def find(self, household_id: str) -> HeldKeys | None:
        """`PLD-R21`: the household's keys and the facts of their check, or nothing."""
        found = await self._connection.execute(
            sa.select(tables.plaid_keys).where(tables.plaid_keys.c.household_id == household_id)
        )
        row = found.mappings().one_or_none()
        if row is None:
            return None
        return HeldKeys(
            keys=PlaidKeys.from_text(self._cipher.decrypt(str(row["encrypted_keys"]))),
            checked_at=row["checked_at"],
            checked_by_member_id=str(row["checked_by_member_id"]),
        )

    async def save(
        self, household_id: str, *, keys: PlaidKeys, checked_at: datetime, checked_by: str
    ) -> None:
        """`PLD-R01`, `PLD-R02`: written or replaced, encrypted here and never by the caller."""
        values = {
            "encrypted_keys": self._cipher.encrypt(keys.as_text()),
            "checked_at": checked_at,
            "checked_by_member_id": checked_by,
        }
        await self._connection.execute(
            insert(tables.plaid_keys)
            .values(household_id=household_id, **values)
            .on_conflict_do_update(index_elements=[tables.plaid_keys.c.household_id], set_=values)
        )
