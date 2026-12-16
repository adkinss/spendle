"""Reading every setting from the environment and validating it (`OPS-R02`, `OPS-R03`).

The model below is the whole configuration surface of the application. A field's environment name is
its own name in capitals, so the two cannot drift, and a startup that refuses names the setting
(`InvalidSetting`) rather than raising a validation stack nobody can act on.
"""

from __future__ import annotations

import base64
from collections.abc import Mapping, Sequence
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from spendle.operations.domain import settings as rules
from spendle.shared.domain.errors import InvalidSetting


class Settings(BaseModel):
    """Every setting the application reads, as `.env.example` declares it (`OPS-R03`)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # The settings an instance cannot run without. Their absence is the first thing a start reports.
    database_url: str
    app_base_url: str
    session_secret: str
    encryption_key: bytes
    default_time_zone: str
    default_sync_hour: int
    default_backup_hour: int

    # The rest, each with the default `.env.example` documents beside it.
    app_env: Literal["development", "production"] = "production"
    log_level: str = "info"
    api_bind: str = "127.0.0.1"
    app_port: int = 8080
    simplefin_allow_local_addresses: bool = False
    #: `PPL-R03`: PayPal's base address, which is one of its two hosts or nothing at all (nothing
    #: means the live host). The value is judged by `sync.domain.paypal.base_address` at the
    #: composition root rather than here, because the rule it is judged by belongs to the sync area
    #: and an area's reader may not reach into another's domain (`tests/unit/test_layering.py`). A
    #: value that is not one of the two refuses the start, naming the setting.
    paypal_api_base: str | None = None
    #: `PPL-R03`: the same exception `SIMPLEFIN_ALLOW_LOCAL_ADDRESSES` is, for the PayPal fake of
    #: `specs/014-paypal.md` section 4. Off in every deployment and on only in the tests that
    #: reach a loopback server, so the two addresses above are the only ones a household calls.
    paypal_allow_local_addresses: bool = False
    #: `PLD-R03`: which of Plaid's two environments is called, `production` or `sandbox`, or
    #: nothing at all (nothing means production). Judged by `sync.domain.plaid.base_address` at
    #: the composition root for the reason `paypal_api_base` is: the rule belongs to the sync
    #: area, and an area's reader may not reach into another's domain. A value that is neither
    #: refuses the start.
    plaid_env: str | None = None
    #: `PLD-R03`: the test-only exception, for the Plaid fake of `specs/016-plaid.md` section 4.
    #: Off in every deployment; with it on, `PLAID_ENV` may hold the fake's loopback address.
    plaid_allow_local_addresses: bool = False
    #: `PLD-R06`: where Plaid sends the member back after a bank's own sign-in, or nothing at all
    #: (nothing means the link token carries none, which a desktop browser needs not). Whether it
    #: may be `http` depends on `PLAID_ENV`, so the composition root judges that half.
    plaid_redirect_uri: str | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None
    llm_daily_limit: int = 20
    #: `OPS-R17`, D26: where a backup is written. The default is the path the worker's volume is
    #: mounted at, so a container that is given nothing still writes its backup somewhere real.
    backup_dir: str = "/backups"

    @classmethod
    def setting_names(cls) -> tuple[str, ...]:
        """Every setting this reader consumes, named as the environment declares it."""
        return tuple(name.upper() for name in cls.model_fields)

    @classmethod
    def required_setting_names(cls) -> tuple[str, ...]:
        """The settings with no default, which a start cannot do without (`OPS-R02`)."""
        return tuple(
            name.upper() for name, field in cls.model_fields.items() if field.is_required()
        )

    @property
    def encryption_key_text(self) -> str:
        """The key as the environment holds it, for the log to scrub (`OPS-R37`)."""
        return base64.b64encode(self.encryption_key).decode("ascii")

    def secrets(self) -> tuple[str, ...]:
        """The values that must never appear in a log line (`SYN-R11`, `OPS-R37`)."""
        password = urlsplit(self.database_url).password or ""
        held = (self.session_secret, self.encryption_key_text, password)
        return tuple(value for value in held if value)

    @field_validator("database_url", mode="before")
    @classmethod
    def _database_url(cls, value: str) -> str:
        return rules.check_database_url(value, setting="DATABASE_URL")

    @field_validator("app_base_url", mode="before")
    @classmethod
    def _app_base_url(cls, value: str) -> str:
        return rules.check_base_url(value, setting="APP_BASE_URL")

    @field_validator("session_secret", mode="before")
    @classmethod
    def _session_secret(cls, value: str) -> str:
        return rules.check_secret(value, setting="SESSION_SECRET")

    @field_validator("encryption_key", mode="before")
    @classmethod
    def _encryption_key(cls, value: str) -> bytes:
        return rules.check_encryption_key(value, setting="ENCRYPTION_KEY")

    @field_validator("default_time_zone", mode="before")
    @classmethod
    def _default_time_zone(cls, value: str) -> str:
        return rules.check_time_zone(value, setting="DEFAULT_TIME_ZONE")

    @field_validator("default_sync_hour", mode="before")
    @classmethod
    def _default_sync_hour(cls, value: str) -> int:
        return rules.check_hour(value, setting="DEFAULT_SYNC_HOUR")

    @field_validator("default_backup_hour", mode="before")
    @classmethod
    def _default_backup_hour(cls, value: str) -> int:
        return rules.check_hour(value, setting="DEFAULT_BACKUP_HOUR")

    @field_validator("app_env", mode="before")
    @classmethod
    def _app_env(cls, value: str) -> str:
        return rules.check_mode(value, setting="APP_ENV")

    @field_validator("log_level", mode="before")
    @classmethod
    def _log_level(cls, value: str) -> str:
        return rules.check_log_level(value, setting="LOG_LEVEL")

    @field_validator("api_bind", mode="before")
    @classmethod
    def _api_bind(cls, value: str) -> str:
        return rules.check_bind_address(value, setting="API_BIND")

    @field_validator("backup_dir", mode="before")
    @classmethod
    def _backup_dir(cls, value: str) -> str:
        return rules.check_directory(value, setting="BACKUP_DIR")

    @field_validator("app_port", mode="before")
    @classmethod
    def _app_port(cls, value: str) -> int:
        return rules.check_port(value, setting="APP_PORT")

    @field_validator("simplefin_allow_local_addresses", mode="before")
    @classmethod
    def _simplefin_allow_local_addresses(cls, value: str) -> bool:
        return rules.check_flag(value, setting="SIMPLEFIN_ALLOW_LOCAL_ADDRESSES")

    @field_validator("paypal_allow_local_addresses", mode="before")
    @classmethod
    def _paypal_allow_local_addresses(cls, value: str) -> bool:
        return rules.check_flag(value, setting="PAYPAL_ALLOW_LOCAL_ADDRESSES")

    @field_validator("plaid_allow_local_addresses", mode="before")
    @classmethod
    def _plaid_allow_local_addresses(cls, value: str) -> bool:
        return rules.check_flag(value, setting="PLAID_ALLOW_LOCAL_ADDRESSES")

    @field_validator("plaid_redirect_uri", mode="before")
    @classmethod
    def _plaid_redirect_uri(cls, value: str | None) -> str | None:
        return rules.check_optional_url(value, setting="PLAID_REDIRECT_URI")

    @field_validator("llm_base_url", mode="before")
    @classmethod
    def _llm_base_url(cls, value: str | None) -> str | None:
        return rules.check_optional_url(value, setting="LLM_BASE_URL")

    @field_validator("llm_daily_limit", mode="before")
    @classmethod
    def _llm_daily_limit(cls, value: str) -> int:
        return rules.check_at_least(value, setting="LLM_DAILY_LIMIT", minimum=1)


def read_settings(env: Mapping[str, str]) -> Settings:
    """Every setting `env` holds, validated, or a refusal naming what is wrong (`OPS-R02`).

    An empty value is the same as an unset one, which is how `.env.example` declares the optional
    settings. Every setting that is missing is named in the one refusal, so a first start does not
    have to be repeated to discover the second problem.
    """
    given = {field: value for field in Settings.model_fields if (value := env.get(field.upper()))}
    missing = [
        field.upper()
        for field, details in Settings.model_fields.items()
        if details.is_required() and field not in given
    ]
    if missing:
        raise InvalidSetting(_named(missing), _problem(missing))
    try:
        return Settings.model_validate(given)
    except ValidationError as refusal:
        # A rule raises InvalidSetting itself, so this is the net under a validator that answered
        # with something the model cannot hold. Startup still names a setting instead of a stack.
        setting = str(refusal.errors()[0]["loc"][0]).upper()
        raise InvalidSetting(setting, "did not pass validation") from refusal


class MigrationSettings(BaseModel):
    """The settings the migration step reads, which is a smaller surface than the application's.

    `OPS-R06` runs the step as the owner role, before the application starts, and it needs exactly
    two things: the connection to migrate with, and the application's own address, whose role and
    password the step creates and grants (`operations/domain/roles.py`). Reading the whole surface
    would put the session secret and the encryption key into the migration container for nothing —
    the step signs nothing in and reads nothing encrypted — so it reads what it uses and is given
    what it reads (`tests/unit/test_compose.py` holds the two files to that).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    database_owner_url: str
    database_url: str

    @classmethod
    def setting_names(cls) -> tuple[str, ...]:
        """Every setting this reader consumes, named as the environment declares it."""
        return tuple(name.upper() for name in cls.model_fields)

    @classmethod
    def required_setting_names(cls) -> tuple[str, ...]:
        """The settings with no default, which the step cannot do without (`OPS-R02`)."""
        return tuple(
            name.upper() for name, field in cls.model_fields.items() if field.is_required()
        )

    @field_validator("database_owner_url", mode="before")
    @classmethod
    def _database_owner_url(cls, value: str) -> str:
        return rules.check_database_url(value, setting="DATABASE_OWNER_URL")

    @field_validator("database_url", mode="before")
    @classmethod
    def _database_url_for_the_step(cls, value: str) -> str:
        return rules.check_database_url(value, setting="DATABASE_URL")


def read_migration_settings(env: Mapping[str, str]) -> MigrationSettings:
    """The two settings the migration step reads, validated (`OPS-R02`, `OPS-R06`).

    The same shape as `read_settings`, for the same reason: a missing or unusable setting stops the
    step with a sentence naming it, rather than a connection error an operator has to interpret.
    """
    given = {
        field: text for field in MigrationSettings.model_fields if (text := env.get(field.upper()))
    }
    missing = [
        field.upper()
        for field, details in MigrationSettings.model_fields.items()
        if details.is_required() and field not in given
    ]
    if missing:
        raise InvalidSetting(_named(missing), _problem(missing))
    try:
        return MigrationSettings.model_validate(given)
    except ValidationError as refusal:
        setting = str(refusal.errors()[0]["loc"][0]).upper()
        raise InvalidSetting(setting, "did not pass validation") from refusal


def _named(missing: Sequence[str]) -> str:
    if len(missing) == 1:
        return missing[0]
    return ", ".join(missing[:-1]) + f" and {missing[-1]}"


def _problem(missing: Sequence[str]) -> str:
    if len(missing) == 1:
        return "is required and was not set"
    return "are required and were not set"
