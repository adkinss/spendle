"""The scripts of Phase 0, slice 0.1 (PLAN.md sections 5 and 6).

These run the real scripts with the real interpreter and read the real files they leave in /tmp.
Nothing is doubled: `scripts/tool.sh` is exercised in the slice gate itself, and the watcher and the
waiter are exercised here against jobs that really run.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "scripts"


def run(*args: str, timeout: int = 60) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(SCRIPTS / args[0]), *args[1:]],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def test_watched_run_finishes_a_job_and_records_its_exit_code() -> None:
    """A job that prints and exits leaves `finished … exit=0` and the job's own code (section 5)."""
    name = f"watched-finish-{time.time_ns()}"
    started = run(
        "watched-run.sh", name, "--poll", "1", "--idle", "30", "--", "echo", "hello there"
    )
    assert started.returncode == 0, started.stderr
    status = Path(f"/tmp/{name}.status").read_text()
    assert status.startswith("finished "), status
    assert "exit=0" in status
    log = Path(f"/tmp/{name}.log").read_text()
    assert "hello there" in log
    assert log.rstrip().endswith("exit=0")


def test_watched_run_stops_a_silent_job_and_says_so() -> None:
    """A job that stops writing is stopped, the verdict is `stalled`, and the code is 3."""
    name = f"watched-stall-{time.time_ns()}"
    started = run(
        "watched-run.sh", name, "--poll", "1", "--idle", "2", "--", "sleep", "30", timeout=60
    )
    assert started.returncode == 3, started.stderr
    status = Path(f"/tmp/{name}.status").read_text()
    assert status.startswith("stalled "), status
    assert "no output" in Path(f"/tmp/{name}.log").read_text()


def test_watched_run_reports_a_failing_job_honestly() -> None:
    """A job that fails keeps the job's code, so the gate reports a failure and not a pass."""
    name = f"watched-fail-{time.time_ns()}"
    started = run("watched-run.sh", name, "--poll", "1", "--idle", "30", "--", "false")
    assert started.returncode == 1
    assert "exit=1" in Path(f"/tmp/{name}.status").read_text()


def test_await_run_follows_to_the_jobs_own_exit_code() -> None:
    """The waiter waits for the status file and exits with the job's code (section 5)."""
    name = f"await-ok-{time.time_ns()}"
    run(
        "watched-run.sh",
        name,
        "--poll",
        "1",
        "--idle",
        "30",
        "--",
        "sh",
        "-c",
        "sleep 2; echo done",
    )
    waited = run("await-run.sh", name, "--poll", "1", "--timeout", "62")
    assert waited.returncode == 0, waited.stdout + waited.stderr
    assert "finished with exit=0" in waited.stdout


def test_await_run_rejects_a_name_that_is_not_a_verdict_file() -> None:
    """A bad name is a usage error (2), so a typo is never read as a result."""
    waited = run("await-run.sh", "no/such::name")
    assert waited.returncode == 2


def test_scripts_are_documented_and_executable() -> None:
    """Every script of PLAN.md section 3 exists, is executable, and explains what it does."""
    for script in (
        "tool.sh",
        "check.sh",
        "check-slice.sh",
        "test-ops.sh",
        "check-scenarios.sh",
        "render-mocks.sh",
        "watched-run.sh",
        "await-run.sh",
    ):
        path = SCRIPTS / script
        assert path.is_file(), f"missing {script}"
        assert path.stat().st_mode & 0o111, f"{script} is not executable"
        text = path.read_text()
        assert text.startswith("#!"), f"{script} has no interpreter line"
        assert "# Usage" in text or "Usage:" in text, f"{script} has no usage line"
    # lib.sh is sourced rather than run, so it has an interpreter line and no usage of its own.
    shared = SCRIPTS / "lib.sh"
    assert shared.is_file()
    assert shared.read_text().startswith("#!")


def test_check_scenarios_reads_every_spec_and_counts_its_scenarios() -> None:
    """The coverage checker sees each real spec and every scenario it defines."""
    from support.scenarios import read_specs

    specs = read_specs()
    by_code = {spec.code for spec in specs}
    assert {"IDN", "ACC", "SYN", "CAT", "BIL", "FCT", "INS", "DSH", "OPS", "LLM"} <= by_code
    total = sum(len(spec.scenarios) for spec in specs)
    assert total == 353, f"the specs define 353 scenarios; the checker counted {total}"
    # Each child spec's count is fixed here, so a lost scenario is caught the day it is lost.
    expected = {
        "IDN": 49,
        "ACC": 52,
        "SYN": 46,
        "CAT": 30,
        "BIL": 37,
        "FCT": 28,
        "INS": 34,
        "DSH": 24,
        "OPS": 31,
        "LLM": 22,
    }
    assert {spec.code: len(spec.scenarios) for spec in specs if spec.code in expected} == expected


def test_check_scenarios_rejects_a_prefix_no_spec_defines() -> None:
    """A typo in a prefix fails the check, so a misspelled spec is never a pass."""
    from support.scenarios import main

    assert main(["NOPE"]) == 1
