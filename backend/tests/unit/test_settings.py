"""The settings reader: `OPS-R02`, `OPS-R03` and `OPS-R04` (`PLAN.md` slice 0.4).

Every setting is read from the environment and validated before the instance starts, and a value
that is missing or wrong stops startup with a message naming the setting and what is wrong with it
(`OPS-R02`). The example file is the other half of that promise: every setting the reader consumes
is declared there with a dummy value and a description, and the dummies it holds are themselves
valid, so a clean checkout boots (`OPS-R03`, `OPS-S01`).
"""

from __future__ import annotations

import base64
import re

import pytest

from spendle.operations.adapters.environment import Settings, read_settings
from spendle.shared.domain.errors import InvalidSetting
from tests.support.environment import (
    EXAMPLE_ENV,
    REPO_ROOT,
    environment_with,
    example_environment,
)

WRONG_VALUES: list[tuple[str, str | None, str]] = [
    # The setting, what it is set to (None removes it), and what the refusal must say.
    ("ENCRYPTION_KEY", None, "required"),
    ("ENCRYPTION_KEY", "not-base64-at-all!!", "Base64"),
    ("ENCRYPTION_KEY", base64.b64encode(b"a-short-key").decode(), "32 bytes"),
    ("SESSION_SECRET", "too-short", "at least 32 bytes"),
    ("DATABASE_URL", None, "required"),
    ("DATABASE_URL", "postgresql+asyncpg://spendle@postgres:5432/spendle", "password"),
    ("DATABASE_URL", "postgresql://spendle:pass@postgres:5432/spendle", "asyncpg"),
    ("DATABASE_URL", "sqlite:///spendle.db", "asyncpg"),
    ("DATABASE_URL", "postgresql+asyncpg://spendle:pass@postgres:5432/", "database"),
    ("APP_ENV", "staging", "development or production"),
    ("APP_BASE_URL", None, "required"),
    ("APP_BASE_URL", "spendle.example", "http://"),
    ("APP_BASE_URL", "https://spendle.example/household", "no path"),
    ("LOG_LEVEL", "verbose", "debug, info, warning or error"),
    ("API_BIND", "localhost", "address"),
    ("APP_PORT", "70000", "65535"),
    ("DEFAULT_TIME_ZONE", "Mars/Olympus", "time zone"),
    ("DEFAULT_SYNC_HOUR", "24", "0 to 23"),
    ("DEFAULT_SYNC_HOUR", "six", "whole number"),
    ("DEFAULT_BACKUP_HOUR", None, "required"),
    ("SIMPLEFIN_ALLOW_LOCAL_ADDRESSES", "maybe", "1 or 0"),
    ("PAYPAL_ALLOW_LOCAL_ADDRESSES", "maybe", "1 or 0"),
    ("PLAID_ALLOW_LOCAL_ADDRESSES", "maybe", "1 or 0"),
    ("LLM_DAILY_LIMIT", "0", "at least 1"),
]


def test_settings_the_example_environment_passes_the_same_validation() -> None:
    """`OPS-S01`: the dummies in `.env.example` are valid, so a clean checkout can start."""
    settings = read_settings(example_environment())
    assert settings.database_url.startswith("postgresql+asyncpg://")
    assert len(settings.encryption_key) == 32
    assert settings.app_base_url == "http://localhost:8080"
    assert settings.default_time_zone == "America/Chicago"
    assert settings.default_sync_hour == 6
    assert settings.default_backup_hour == 3
    assert settings.llm_daily_limit == 20


#: `OPS-R03`, `SYN-R10`: the settings whose value is a credential. A committed file may pass one
#: through from the environment or take it from a command, and may not hold a value of its own.
CREDENTIAL_SETTINGS = (
    "SESSION_SECRET",
    "ENCRYPTION_KEY",
    "POSTGRES_PASSWORD",
    "DATABASE_URL",
    "DATABASE_OWNER_URL",
)
#: A local environment file (ignored by `.gitignore`) and the directories that hold no source.
_NOT_COMMITTED = {".git", ".cache", ".venv", "node_modules", ".pnpm-store", "dist", "__pycache__"}
#: The values this repository commits on purpose, keyed by the file and the setting they are in and
#: holding the reason each one is not a credential. The key is the pair rather than the value alone,
#: so an exception cannot be borrowed by a file it was not written for, and adding one is a visible
#: act with a sentence to justify it — which is the point: this table is the whole list, and it is
#: meant to stay short.
NOT_CREDENTIALS: dict[tuple[str, str], str] = {
    # The throwaway test database of `docker-compose.yml`: it publishes no port, keeps its data in
    # memory and is the one service the phase gate starts (`PLAN.md` section 4).
    ("docker-compose.yml", "POSTGRES_PASSWORD"): "spendle_test",
    # A test's own dummy, long enough to pass `IDN-R40`, which the log must scrub (`OPS-R37`).
    ("backend/tests/unit/test_logging.py", "SESSION_SECRET"): (
        "a-dummy-session-secret-that-is-long-enough-to-pass"
    ),
}
_ASSIGNED = {
    name: re.compile(rf"^\s*{name}\s*[=:]\s*(?P<value>.+?)\s*$", re.MULTILINE)
    for name in CREDENTIAL_SETTINGS
}


def test_OPS_S03_no_committed_file_holds_a_credential_of_its_own() -> None:
    """`OPS-S03`, `SYN-S12`: a search of the tree finds the example's dummies and nothing real.

    `OPS-R03` says no secret is committed, and the only honest way to hold that is to look: every
    file the repository would commit is walked, and a line that assigns one of the credential
    settings must carry one of the three things that are not a secret — the dummy `.env.example`
    declares, an interpolation from the environment (`${VAR}`), or a command that makes one
    (`$(openssl ...)`). Anything else is a value somebody pasted in, and it fails here rather than
    in a backup somebody else reads (`OPS-R20`) — unless it is one of the two the table above names
    and justifies.

    **What this is not.** It is a search, not a proof: it reads assignments of a known name in files
    it can decode as text, so a secret spliced into a longer string, or one held in a file that is
    not text, is outside it. What it does catch is the way a secret actually gets committed — pasted
    into a configuration file — and `docs/operations.md`, which tells an operator how to make each
    one, is the file most likely to be written with a real value by accident.
    """
    example = example_environment()
    offenders: list[str] = []
    for path in sorted(REPO_ROOT.rglob("*")):
        if not path.is_file() or _NOT_COMMITTED & set(path.parts):
            continue
        if path.name.startswith(".env") and path.name != ".env.example":
            continue
        try:
            written = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            # A PNG, or another file that is not text: it cannot declare a setting.
            continue
        relative = str(path.relative_to(REPO_ROOT))
        for name, pattern in _ASSIGNED.items():
            for found in pattern.finditer(written):
                value = found.group("value").strip().strip("\"'")
                if value in ("", example[name]) or _is_passed_through(value):
                    continue
                if NOT_CREDENTIALS.get((relative, name)) == value:
                    continue
                offenders.append(f"{relative}: {name}={value}")

    assert not offenders, "a credential is written down in the tree:\n" + "\n".join(offenders)


def _is_passed_through(value: str) -> bool:
    """Whether a value is taken from the environment or made by a command, rather than written."""
    return (value.startswith("${") and value.endswith("}")) or "$(" in value


def test_OPS_R03_every_setting_consumed_is_declared_in_the_example_with_a_description() -> None:
    """A setting the reader consumes is in `.env.example`, with a dummy and a short description."""
    lines = EXAMPLE_ENV.read_text(encoding="utf-8").splitlines()
    for name in Settings.setting_names():
        found = [index for index, line in enumerate(lines) if line.startswith(f"{name}=")]
        assert found, f"{name} is read by the application but not declared in .env.example"
        above = [line for line in lines[: found[0]] if line.strip()]
        assert above, f"{name} has no description above it"
        assert above[-1].startswith("#"), f"{name} has no description above it"


def test_OPS_R03_every_required_setting_is_derived_from_the_model() -> None:
    """The reader knows which settings are required from the model itself, not a second list."""
    assert set(Settings.required_setting_names()) < set(Settings.setting_names())
    assert "ENCRYPTION_KEY" in Settings.required_setting_names()
    assert "LOG_LEVEL" not in Settings.required_setting_names()


@pytest.mark.parametrize(("name", "value", "fragment"), WRONG_VALUES)
def test_OPS_R02_a_wrong_setting_stops_startup_naming_it(
    name: str, value: str | None, fragment: str
) -> None:
    """The refusal names the setting and what is wrong with it (`OPS-S02`)."""
    with pytest.raises(InvalidSetting, match=re.escape(fragment)) as refusal:
        read_settings(environment_with(**{name: value}))
    assert refusal.value.setting == name
    assert fragment in refusal.value.message


def test_OPS_R02_every_missing_setting_is_named_in_one_refusal() -> None:
    """One start is one refusal: a run that lacks several settings hears about all of them."""
    values = environment_with(ENCRYPTION_KEY=None, DEFAULT_BACKUP_HOUR=None)
    with pytest.raises(InvalidSetting) as refusal:
        read_settings(values)
    assert "ENCRYPTION_KEY" in refusal.value.message
    assert "DEFAULT_BACKUP_HOUR" in refusal.value.message


def test_OPS_R04_the_default_bind_address_is_the_loopback_address() -> None:
    """`OPS-R04`: with nothing set, the instance listens on the loopback address only."""
    assert read_settings(environment_with(API_BIND=None)).api_bind == "127.0.0.1"
    assert read_settings(environment_with(API_BIND="0.0.0.0")).api_bind == "0.0.0.0"


def test_settings_an_unset_mode_is_production() -> None:
    """.env.example: anything other than `development`, an unset value included, is production."""
    assert read_settings(environment_with(APP_ENV=None)).app_env == "production"
    assert read_settings(environment_with(APP_ENV="development")).app_env == "development"


def test_settings_the_base_url_is_normalized_without_a_trailing_slash() -> None:
    """Links are built by joining onto it, so it carries one form and no trailing slash."""
    settings = read_settings(environment_with(APP_BASE_URL="https://spendle.example/"))
    assert settings.app_base_url == "https://spendle.example"


def test_settings_the_secrets_are_the_values_the_log_must_scrub() -> None:
    """`OPS-R37`: the reader hands the log the values that must never appear in a line."""
    settings = read_settings(example_environment())
    secrets = settings.secrets()
    assert settings.session_secret in secrets
    assert settings.encryption_key_text in secrets
    assert "change-me-dummy-app-password" in " ".join(secrets)
    assert "" not in secrets


def test_settings_an_empty_optional_setting_means_off() -> None:
    """`.env.example` declares the optional settings empty, and empty narration is narration off."""
    settings = read_settings(environment_with(LLM_BASE_URL="", LLM_MODEL=""))
    assert settings.llm_base_url is None
    assert settings.llm_model is None


def test_settings_narration_with_an_address_must_be_http() -> None:
    """A narration provider is reached over HTTP, so another scheme is refused by name."""
    with pytest.raises(InvalidSetting) as refusal:
        read_settings(environment_with(LLM_BASE_URL="ftp://provider.example/v1"))
    assert refusal.value.setting == "LLM_BASE_URL"


def test_settings_the_time_zone_is_read_back_as_the_canonical_name() -> None:
    """`SPD-R07`: the zone is kept by name, and that is the form the reader answers with."""
    settings = read_settings(environment_with(DEFAULT_TIME_ZONE="US/Central"))
    assert settings.default_time_zone == "US/Central"
    assert read_settings(example_environment()).default_time_zone == "America/Chicago"


def test_settings_an_hour_is_a_whole_number_from_a_padded_string() -> None:
    """`.env.example` writes the hours zero-padded, which is still the hour it means."""
    settings = read_settings(environment_with(DEFAULT_SYNC_HOUR="06", DEFAULT_BACKUP_HOUR="3"))
    assert settings.default_sync_hour == 6
    assert settings.default_backup_hour == 3


def test_settings_the_backup_directory_is_where_the_process_writes() -> None:
    """`OPS-R17`: an absolute path, because a relative one is a different place per process.

    A backup that landed relative to whatever directory a process happened to start in would be a
    backup nobody could find afterwards, so the reader refuses the shape rather than resolving it.
    """
    assert read_settings(example_environment()).backup_dir == "/backups"
    assert read_settings(environment_with(BACKUP_DIR="/mnt/backups")).backup_dir == "/mnt/backups"

    with pytest.raises(InvalidSetting) as refusal:
        read_settings(environment_with(BACKUP_DIR="backups"))

    assert refusal.value.setting == "BACKUP_DIR"
    assert "absolute" in refusal.value.problem
