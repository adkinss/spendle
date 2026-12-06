"""The gate's own promise about a real provider: `LLM-S22` (slice 10.5).

Two halves, and both are about something outside this repository. The first is that the automated
gate reaches no real provider (`LLM-R26`): every narration address written in the tree is one
nothing can call — the fake's loopback address (`LLM-R27`), a private-network address a household's
own model sits on, a reserved example name that resolves to nothing, or an address the shape rule
refuses before anything is sent. The second is that the step a fake cannot prove — a real call
against a real service (`LLM-R29`) — is described in `docs/operations.md` instead, where an operator
reads it.

**The search is a search, not a proof**, and it says so in the same words `OPS-S03`'s does: it
reads the addresses written as literals under a key a provider's address is written under, so one
assembled at run time is outside it. What it catches is the way a suite really starts calling a
service — somebody pasting one into a test — and the fixture tree in the middle of this file is what
shows it reporting one, because a checker that reports nothing proves nothing.
"""

from __future__ import annotations

import ipaddress
import re
from pathlib import Path
from urllib.parse import urlsplit

from tests.support.environment import REPO_ROOT
from tests.support.llm_fake import FakeModel

#: The gate's own tests, which is the tree `LLM-S22` is about.
TESTS = REPO_ROOT / "backend" / "tests"
#: `LLM-R29`: the runbook, where the manual step lives.
OPERATIONS = REPO_ROOT / "docs" / "operations.md"
#: The names that resolve to nothing at all, which is why `LLM-S06` may write one down: RFC 2606's
#: three second-level names and the `.test`, `.invalid` and `.localhost` top-level ones. A name
#: under one of them — `api.example.com` — is reserved too, which is what the first failing run of
#: this slice's own checker got wrong.
RESERVED_NAMES = (
    "example.com",
    "example.net",
    "example.org",
    "example",
    "invalid",
    "test",
    "localhost",
)
#: The two names a narration provider's address is written under: the setting of `LLM-R03` and the
#: client's own argument. The lookbehind keeps `APP_BASE_URL` and `app_base_url` out of it, which
#: are this application's own address rather than a provider's, and the value has to be a quoted
#: literal with a scheme — so a name handed on (`base_url=provider.base_url`) is not an address.
_ADDRESS_RE = re.compile(
    r"(?<![\w])(?P<key>LLM_BASE_URL|base_url)[\"']?\s*[=:]\s*"
    r"[\"'](?P<address>[a-z][a-z0-9+.\-]*://[^\"']+)[\"']"
)
#: `LLM-S22`: the addresses a suite writes down that this search would otherwise report, keyed by
#: the file and the address, and holding the reason each one is not a call. The key is the pair
#: rather than the address alone, so an exception cannot be borrowed by a file it was not written
#: for, and this table is meant to stay short: adding to it is a visible act with a sentence to
#: justify it.
NOT_A_CALL: dict[tuple[str, str], str] = {
    # `LLM-S06`, `LLM-R07`: the public address the scheme rule refuses. The test that names it
    # asserts the refusal, so nothing is ever called — the address is what proves a plain `http`
    # address to a public service cannot be saved at all.
    (
        "backend/tests/integration/narration/test_the_settings.py",
        "http://8.8.8.8/v1",
    ): "the address `LLM-R07` refuses, which the test naming it asserts the refusal of",
    # The fixture tree below, which is the one address this checker has to be shown reporting: it is
    # written inside a test of this file, so the walk of the tree finds it like any other address.
    (
        "backend/tests/unit/narration/test_the_manual_check.py",
        "https://api.openai.com/v1",
    ): "the address the fixture tree in this file is made of, which the search must report",
}


def _is_reserved(host: str) -> bool:
    """Whether a host is one that resolves to nothing at all: a reserved name, or one under it."""
    return any(host == name or host.endswith(f".{name}") for name in RESERVED_NAMES)


def _could_reach_a_provider(address: str) -> bool:
    """Whether an address written in the tree could reach a service outside the household.

    Four kinds cannot, and each is a fact about the address rather than a promise about the test
    that writes it: a loopback host reaches this machine, a private-network address reaches the
    household's own network (`LLM-R07` accepts one for a local model), a reserved example name
    resolves to nothing at all, and a scheme that is neither `http` nor `https` is refused by the
    shape rule of `LLM-R03` before anything is sent. Anything else is an address a suite could
    really call.
    """
    parsed = urlsplit(address)
    if parsed.scheme not in ("http", "https"):
        return False
    host = parsed.hostname or ""
    if _is_reserved(host):
        return False
    try:
        found = ipaddress.ip_address(host)
    except ValueError:
        # A name that is neither reserved nor local is a name that resolves somewhere.
        return True
    return not (found.is_loopback or found.is_private)


def _relative(path: Path) -> str:
    """A path as the reader sees it: relative to the repository when it is inside it."""
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _narration_addresses_written_in(root: Path) -> list[tuple[str, str, str]]:
    """Every narration address written as a literal under `root`, with its key and its file."""
    found: list[tuple[str, str, str]] = []
    for path in sorted(root.rglob("*.py")):
        written = path.read_text(encoding="utf-8")
        for match in _ADDRESS_RE.finditer(written):
            found.append((_relative(path), match.group("key"), match.group("address")))
    return found


def _addresses_that_could_reach_a_provider(root: Path) -> list[str]:
    """Every narration address written under `root` that a suite could really call.

    Read from the source text, so a key held in a variable and an address assembled at run time are
    outside it; what it reads is the way an address really arrives in a test — pasted in beside the
    key it is written under — and the fixture tree below is what shows it reporting one.
    """
    return [
        f"{where}: {key}={address}"
        for where, key, address in _narration_addresses_written_in(root)
        if _could_reach_a_provider(address) and (where, address) not in NOT_A_CALL
    ]


def test_LLM_S22_the_gate_reaches_no_real_provider() -> None:
    """`LLM-S22`, `LLM-R26`, `LLM-R29`: every narration address in the tree is one nothing can call.

    The suite answers over the fake's loopback address (`LLM-R27`), which is the first thing held
    here; the rest is the search of the tree the gate runs. The count is asserted as well, because a
    search that found nothing to judge would pass this test while proving nothing at all.
    """
    with FakeModel() as fake:
        assert urlsplit(fake.base_url).hostname == "127.0.0.1", "the fake is not a local address"

    written = _narration_addresses_written_in(TESTS)
    assert len(written) >= 4, f"only {len(written)} narration addresses were found to judge"
    assert _addresses_that_could_reach_a_provider(TESTS) == []


def test_LLM_S22_the_search_reports_an_address_a_suite_could_really_call(tmp_path: Path) -> None:
    """A checker that reports nothing proves nothing unless it is shown to report something.

    The same honesty `tests/unit/test_layering.py` holds its own checker to: a small tree is written
    to disk holding one address that could reach a service beside five that could not, and the
    search is pointed at it.
    """
    tree = tmp_path / "tests"
    tree.mkdir()
    (tree / "test_something.py").write_text(
        'first = {"base_url": "https://api.openai.com/v1"}\n'
        'second = {"LLM_BASE_URL": "http://127.0.0.1:11434/v1"}\n'
        'third = {"base_url": "http://192.168.1.50:11434/v1"}\n'
        'fourth = {"base_url": "https://api.example.com/v1"}\n'
        'fifth = {"base_url": "http://spendle.test"}\n'
        'sixth = {"base_url": "ftp://provider.example/v1"}\n',
        encoding="utf-8",
    )

    reported = _addresses_that_could_reach_a_provider(tree)

    assert len(reported) == 1, f"the search reported {reported}"
    assert "api.openai.com" in reported[0]


def test_LLM_S22_the_manual_step_is_described_in_the_documentation() -> None:
    """`LLM-S22`, `LLM-R29`: what a fake cannot prove is written down where an operator reads it.

    A real call against a configured provider is a manual step, and the runbook is where it lives:
    the section names the requirement, says the step is never part of the automated gate, and says
    what the tests reach instead of a service — which is what makes the gate's own promise above
    honest rather than merely convenient. Each assertion is the smallest fact that would make that
    true of the file rather than a quotation of it.
    """
    written = OPERATIONS.read_text(encoding="utf-8")
    lowered = written.lower()

    assert "manual check against a real" in lowered, "the runbook has no manual provider check"
    assert "LLM-R29" in written, "the runbook does not name the requirement it answers"
    assert "never part of the automated gate" in lowered, (
        "the runbook does not say the step is outside the gate"
    )
    assert "tests/support/llm_fake" in written, (
        "the runbook does not say what the tests reach instead of a service"
    )
