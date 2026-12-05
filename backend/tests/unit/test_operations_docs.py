"""The documentation an operator is owed: `OPS-R04`, `OPS-R05` and `OPS-R01` (slice 9.1).

Three requirements in `009-operations.md` have a documentation half — "the documentation SHALL
explain how to put it behind a reverse proxy that terminates HTTPS" (`OPS-R04`), "the documentation
SHALL state that a deployment reachable from the internet needs HTTPS" (`OPS-R05`), and the one
command a clean checkout starts with (`OPS-R01`, `OPS-S01`). Phase 0 recorded them as this phase's
to write (`PLAN.md` section 7, slice 0.4's note: "`OPS-R04`, `R05` and `R08` each have a
documentation half ... which belongs with `docs/operations.md` in the operations phase, not here").

A requirement about a document can only be held against the document, exactly as `test_headers.py`
holds `docker/nginx.conf` to the headers the application sets and `test_compose.py` holds
`docker-compose.yml` to the settings a service needs. What is asserted below is deliberately the
smallest set of facts that would make the requirement true: the section exists, and the sentences
carry the thing the requirement names. Prose is not paraphrased, because a test that quoted the
document would fail every time the document was improved.
"""

from __future__ import annotations

from spendle.operations.adapters.environment import read_settings
from tests.support.environment import REPO_ROOT, environment_with

OPERATIONS = REPO_ROOT / "docs" / "operations.md"

#: `OPS-R01`: the one command a clean checkout starts with (`docker-compose.yml`'s `app` profile).
THE_ONE_COMMAND = "docker compose --profile app up -d"


def test_OPS_S01_the_documented_start_is_one_command_and_installs_nothing_on_the_host() -> None:
    """`OPS-S01`: the runbook names the one command, and says the host stays clean.

    The command is quoted exactly, because it is the thing an operator types: the `app` profile is
    what brings the instance up (`docker-compose.yml` starts nothing but the test database without
    it), and nothing of the toolchain is installed on the host (`SPD-R32`, `OPS-R01`).
    """
    written = OPERATIONS.read_text(encoding="utf-8")

    assert THE_ONE_COMMAND in written, f"docs/operations.md does not name `{THE_ONE_COMMAND}`"
    assert "nothing is installed on the host" in written.lower()


def test_OPS_S04_the_proxy_setup_is_documented_and_the_default_is_the_loopback_address() -> None:
    """`OPS-S04`: the default bind is the loopback address, and the reverse proxy is explained.

    `API_BIND` unset is `127.0.0.1` (`OPS-R04`), so an instance is reachable from its own machine
    until somebody says otherwise; the documentation is what tells an operator how to put a proxy in
    front of it and how the application learns that the request was secure (`X-Forwarded-Proto`).
    """
    assert read_settings(environment_with(API_BIND=None)).api_bind == "127.0.0.1"

    written = OPERATIONS.read_text(encoding="utf-8")
    lowered = written.lower()
    assert "reverse proxy" in lowered, "the runbook does not describe the reverse-proxy setup"
    assert "X-Forwarded-Proto" in written, "the runbook does not name X-Forwarded-Proto"
    assert "nginx" in lowered, "the runbook does not name the proxy it ships"


def test_OPS_S05_the_runbook_says_an_internet_reachable_instance_needs_https() -> None:
    """`OPS-S05`: the sentence an operator needs before exposing the instance (`OPS-R05`).

    The session cookie is `Secure` only when the request arrived over HTTPS (`IDN-R39`), so an
    instance reached over plain HTTP is one whose cookie a network could read; the runbook says so
    rather than leaving it to be discovered.
    """
    lowered = OPERATIONS.read_text(encoding="utf-8").lower()

    assert "https" in lowered, "the runbook does not mention HTTPS at all"
    assert "reachable from the internet" in lowered or "from the internet" in lowered, (
        "the runbook does not say what an internet-reachable deployment needs"
    )
    assert "needs https" in lowered or "use https" in lowered or "requires https" in lowered
