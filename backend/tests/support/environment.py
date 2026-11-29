"""The example environment of `.env.example`, as a mapping, for the settings tests of slice 0.4.

The example file is the promise of `OPS-R03`: every setting the application reads is declared there
with a dummy value and a description. Reading it as data is how a test holds the reader to that.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
EXAMPLE_ENV = REPO_ROOT / ".env.example"


def example_environment() -> dict[str, str]:
    """`.env.example` as a mapping, with its comments and blank lines left out."""
    values: dict[str, str] = {}
    for line in EXAMPLE_ENV.read_text(encoding="utf-8").splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#") or "=" not in entry:
            continue
        name, _, value = entry.partition("=")
        values[name.strip()] = value
    return values


def environment_with(**overrides: str | None) -> dict[str, str]:
    """The example environment with settings changed, or removed when the value is None."""
    values = example_environment()
    for name, value in overrides.items():
        if value is None:
            values.pop(name, None)
        else:
            values[name] = value
    return values
