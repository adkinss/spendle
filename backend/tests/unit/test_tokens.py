"""The application's design tokens and the approved mock's: one in step, in both themes.

The mock under `docs/mocks/phase-00-foundation/` is what the user approved (`.clinerules`
section 7), and the application's Tailwind theme is its port. Nothing keeps two stylesheets in step
by itself, so this test reads both and holds them together -- the same way `test_headers.py` holds
`docker/nginx.conf` against the headers the API sets in code.

It lives in the Python suite rather than in `vitest` because a test cannot read a stylesheet there:
an imported CSS module hands a test no text, and `?raw` answers with an empty string. Python reads
both files as files.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests.support.environment import REPO_ROOT

APP_TOKENS = REPO_ROOT / "frontend" / "src" / "app" / "tokens.css"
MOCK_TOKENS = REPO_ROOT / "docs" / "mocks" / "phase-00-foundation" / "tokens.css"

BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}", re.DOTALL)
DECLARATION = re.compile(r"(--[a-z0-9-]+)\s*:\s*([^;]+);")
COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)

# The mock's names that are not colours: a size, a radius, a shadow, a layer, a duration and so on.
NOT_A_COLOUR = {
    "--font-sans",
    "--weight-regular",
    "--weight-semibold",
    "--text-xs",
    "--text-sm",
    "--text-base",
    "--text-lg",
    "--text-xl",
    "--text-2xl",
    "--text-3xl",
    "--text-4xl",
    "--space-1",
    "--space-2",
    "--space-3",
    "--space-4",
    "--space-6",
    "--space-8",
    "--space-12",
    "--radius-sm",
    "--radius-md",
    "--radius-lg",
    "--radius-full",
    "--shadow-sm",
    "--shadow-md",
    "--shadow-lg",
    "--rail-width",
    "--header-height",
    "--width-content",
    "--z-header",
    "--z-menu",
    "--z-dialog",
    "--z-toast",
    "--duration-fast",
    "--duration-base",
    "--duration-slow",
    "--ease-out",
    "--ease-in",
}


def declared(path: Path, *, matches: str) -> dict[str, str]:
    """The custom properties of the first block of ``path`` whose selector contains ``matches``."""
    source = COMMENT.sub("", path.read_text(encoding="utf-8"))
    for match in BLOCK.finditer(source):
        selector, body = match.group(1).strip(), match.group(2)
        if matches not in selector:
            continue
        found = {
            name: re.sub(r"\s+", " ", value).strip().lower()
            for name, value in DECLARATION.findall(body)
        }
        if found:
            return found
    raise AssertionError(f"{path} has no block matching {matches!r} that declares a token")


# The application declares its colours in Tailwind's namespace, `--color-bg` for the mock's `--bg`.
# Its source says `@theme static`, which Tailwind turns into `:root` in the built stylesheet; the
# mock says `:root` itself. Each file is read by the heading it actually uses.
app_dark = declared(APP_TOKENS, matches="@theme")
app_light = declared(APP_TOKENS, matches='[data-theme="light"]')
mock_dark = declared(MOCK_TOKENS, matches=":root")
mock_light = declared(MOCK_TOKENS, matches='[data-theme="light"]')

if not app_dark:
    raise AssertionError("the application's tokens declare nothing")


def tailwind(name: str) -> str:
    return f"--color-{name[2:]}"


def mock_colours() -> list[str]:
    return [name for name in mock_dark if name not in NOT_A_COLOUR]


def test_app_declares_every_colour_the_mock_declares() -> None:
    colours = mock_colours()
    assert len(colours) > 15, "the mock's token sheet is the approved palette"
    for name in colours:
        assert tailwind(name) in app_dark, f"{tailwind(name)} is missing from the application"
        assert tailwind(name) in app_light, f"{tailwind(name)} is missing from the light theme"


def test_every_colour_has_the_same_value_as_the_mock() -> None:
    for name in mock_colours():
        mine = tailwind(name)
        assert app_dark[mine] == mock_dark[name], f"{mine} differs in the dark theme"
        assert app_light[mine] == mock_light[name], f"{mine} differs in the light theme"


def test_app_declares_no_colour_the_mock_does_not_have() -> None:
    approved = {tailwind(name) for name in mock_colours()}
    for name in app_dark:
        if name.startswith("--color-"):
            assert name in approved, f"{name} is not in the approved mock"


def test_the_other_tokens_it_also_names_agree() -> None:
    compared = 0
    for name, value in mock_dark.items():
        if name in NOT_A_COLOUR and name in app_dark:
            assert app_dark[name] == value, f"{name} disagrees with the mock"
            compared += 1
    assert compared > 20, "the comparison must have teeth"
    for size in ("--text-sm", "--text-base", "--text-2xl", "--text-3xl"):
        assert size in app_dark


def test_the_spacing_scale_is_built_from_the_mock_step() -> None:
    """Tailwind derives every `p-`, `m-` and `gap-` utility from one base; it must be the mock's."""
    assert app_dark["--spacing"] == mock_dark["--space-1"]


def test_the_two_themes_are_genuinely_different() -> None:
    assert app_dark["--color-bg"] != app_light["--color-bg"]
    assert set(app_light) >= {"--color-bg", "--color-surface", "--color-text"}
