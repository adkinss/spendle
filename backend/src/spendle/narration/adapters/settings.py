"""The narration's settings, as the schema holds them (`LLM-R01` to `LLM-R05`).

This is the only place the key is ever seen. `save` is handed the key a form carried and stores
`cipher.encrypt(...)` of it (`LLM-R08`); `key_for` decrypts one back for the call that is about to
be made; and nothing here returns a ciphertext, so a use case cannot write one down by accident
(`LLM-R05`). Whether a key is stored is a fact `find` answers with — a boolean and never the value —
because the settings screen draws *saved* where the key is and a response may not carry it.

The cipher arrives as a port rather than as a class, for the reason `PLAN.md` section 3 records:
adapters implement ports, and the composition root is the only layer that knows which class that is.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from spendle.narration.adapters import tables
from spendle.narration.domain.settings import NarrationSettings
from spendle.shared.application.ports import CredentialCipher


class SqlNarrationSettings:
    """The settings table, with the cipher that guards the one secret in it."""

    def __init__(self, connection: AsyncConnection, *, cipher: CredentialCipher) -> None:
        self._connection = connection
        self._cipher = cipher

    async def find(self, household_id: str) -> NarrationSettings | None:
        """The household's row, or nothing when no change has written one yet (`D31`)."""
        found = await self._connection.execute(
            sa.select(tables.narration_settings).where(
                tables.narration_settings.c.household_id == household_id
            )
        )
        row = found.mappings().one_or_none()
        return None if row is None else _settings(row)

    async def save(self, settings: NarrationSettings, *, api_key: str | None) -> None:
        """`LLM-R03`, `LLM-R08`: the row, and the key's ciphertext when a key was given.

        One statement, whether the row is new or already there: a household's settings are one row
        (`LLM-R01`'s switch lives only here, `D31`), so the write is an insert that becomes an
        update on the household's own key rather than a read followed by a choice. The key is
        encrypted here rather than by the caller, so the plaintext never leaves this method, and a
        `None` key leaves whatever is stored alone — the form that carried no key is not a form
        that cleared one.
        """
        values: dict[str, object] = {
            "household_id": settings.household_id,
            "enabled": settings.enabled,
            "base_url": settings.base_url,
            "model": settings.model,
            "daily_limit": settings.daily_limit,
        }
        if api_key is not None:
            values["api_key_encrypted"] = self._cipher.encrypt(api_key)
        statement = pg_insert(tables.narration_settings).values(**values)
        await self._connection.execute(
            statement.on_conflict_do_update(
                index_elements=[tables.narration_settings.c.household_id],
                set_={name: value for name, value in values.items() if name != "household_id"},
            )
        )

    async def key_for(self, household_id: str) -> str | None:
        """`LLM-R08`: the key, decrypted, or nothing when the household has stored none."""
        found = await self._connection.execute(
            sa.select(tables.narration_settings.c.api_key_encrypted).where(
                tables.narration_settings.c.household_id == household_id
            )
        )
        row = found.first()
        if row is None or row[0] is None:
            return None
        return self._cipher.decrypt(str(row[0]))


def _settings(row: RowMapping) -> NarrationSettings:
    """One stored row as the record the rules read, which never holds the key."""
    return NarrationSettings(
        household_id=str(row["household_id"]),
        enabled=bool(row["enabled"]),
        base_url=str(row["base_url"]),
        model=str(row["model"]),
        daily_limit=int(row["daily_limit"]),
        api_key_saved=row["api_key_encrypted"] is not None,
    )
