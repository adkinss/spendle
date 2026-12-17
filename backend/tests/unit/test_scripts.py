"""The scripts of Phase 0 (PLAN.md sections 4, 5 and 6, slice 0.2).

These run the real scripts with the real interpreter and read the real files they leave behind: the
watcher against jobs that really run, the mock renderer against a real page, the gates against their
own arguments, and the scenario checker against fixture specs. Nothing of ours is doubled. The one
thing behind a seam is the browser, because the gate runs inside the toolchain container, which has
neither a browser nor a Docker socket; `tests/support/render_fixture.py` writes a real PNG in its
place (see the progress note for slice 0.2).
"""

from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

import pytest

from tests.support.render_fixture import png_size
from tests.support.scenarios import main

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "scripts"
TESTS = REPO_ROOT / "backend" / "tests"
SUPPORT = REPO_ROOT / "backend" / "tests" / "support"
FIXTURE_RENDERER = SUPPORT / "render_fixture.py"
# Where the watcher writes a run's files: one directory per project, so two projects being tested at
# the same time never read each other's verdicts or overwrite each other's files (PLAN.md section 5,
# D28). Nothing of ours is written straight into /tmp.
RUNS_DIR = Path("/tmp/Spendle")

# The gate's steps, exactly as PLAN.md section 5 lists them and as `check.sh --steps` prints them.
GATE_STEPS = [
    "ruff check",
    "ruff format --check",
    "mypy --strict",
    "test database up",
    "pytest",
    "dashboard budget (serial)",
    "ops tests (Docker)",
    "tsc --noEmit",
    "vitest",
    "docker compose config",
    "scenario coverage",
]


def run(
    *args: str, timeout: int = 60, env: dict[str, str] | None = None, cwd: Path | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(SCRIPTS / args[0]), *args[1:]],
        cwd=cwd or REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
        env={**os.environ, **(env or {})},
    )


# A test marked not to run, written by joining the parts so that this file does not itself contain
# the text the skip check looks for: the check scans the real tree, and a marker in this file would
# be a marker in the real tree.
SKIPPED_PYTHON = "@pytest.mark." + "skip\ndef test_something() -> None:\n    assert True\n"
FOCUSED_FRONTEND = "it." + 'only("only this one", () => {});\n'
SKIPPED_FRONTEND = "describe." + 'skip("later", () => {});\n'


# --- the watcher and the waiter (PLAN.md section 5) -----------------------------------------------


def test_watched_run_finishes_a_job_and_records_its_exit_code() -> None:
    """A job that prints and exits leaves `finished … exit=0` and the job's own code."""
    name = f"watched-finish-{time.time_ns()}"
    started = run(
        "watched-run.sh", name, "--poll", "1", "--idle", "30", "--", "echo", "hello there"
    )
    assert started.returncode == 0, started.stderr
    status = (RUNS_DIR / f"{name}.status").read_text()
    assert status.startswith("finished "), status
    assert "exit=0" in status
    log = (RUNS_DIR / f"{name}.log").read_text()
    assert "hello there" in log
    assert log.rstrip().endswith("exit=0")
    # The project's own directory, not /tmp itself: another project's run must not be able to read
    # this one's verdict, and this one must not be able to overwrite another's (D28).
    assert not Path(f"/tmp/{name}.status").exists(), "the run wrote into /tmp itself"


def test_watched_run_stops_a_silent_job_and_says_so() -> None:
    """A job that stops writing is stopped, the verdict is `stalled`, and the code is 3."""
    name = f"watched-stall-{time.time_ns()}"
    started = run(
        "watched-run.sh", name, "--poll", "1", "--idle", "2", "--", "sleep", "30", timeout=60
    )
    assert started.returncode == 3, started.stderr
    status = (RUNS_DIR / f"{name}.status").read_text()
    assert status.startswith("stalled "), status
    assert "no output" in (RUNS_DIR / f"{name}.log").read_text()


def test_watched_run_reports_a_failing_job_honestly() -> None:
    """A job that fails keeps the job's code, so the gate reports a failure and not a pass."""
    name = f"watched-fail-{time.time_ns()}"
    started = run("watched-run.sh", name, "--poll", "1", "--idle", "30", "--", "false")
    assert started.returncode == 1
    assert "exit=1" in (RUNS_DIR / f"{name}.status").read_text()


def test_watched_run_documents_the_poll_and_idle_defaults() -> None:
    """The watcher's usage names the plan's numbers, and both scripts name the run's directory."""
    help_text = run("watched-run.sh", "--help")
    assert help_text.returncode == 0
    assert "default 10" in help_text.stdout
    assert "default 300" in help_text.stdout
    assert "/tmp/Spendle" in help_text.stdout
    awaited = run("await-run.sh", "--help")
    assert awaited.returncode == 0
    assert "/tmp/Spendle" in awaited.stdout


def test_the_scratch_of_a_run_is_the_projects_own_directory() -> None:
    """A run's files and the suite's throwaway backups live under the project's own directory.

    One directory per project (PLAN.md section 5, D28), so two projects being tested at once never
    read each other's verdict files and never overwrite each other's files. The watcher tests here
    hold the first half by reading the run's files from there; this one holds the second.
    """
    from tests.support.jobs import A_TEST_BACKUP_DIRECTORY

    assert A_TEST_BACKUP_DIRECTORY.is_relative_to(RUNS_DIR), (
        f"the suite's backups go to {A_TEST_BACKUP_DIRECTORY}, outside {RUNS_DIR}"
    )


def test_await_run_follows_to_the_jobs_own_exit_code() -> None:
    """The waiter waits for the status file and exits with the job's code."""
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


def test_await_run_reports_a_stalled_job_with_code_three() -> None:
    """A job the watcher stops for silence is reported as stalled, with code 3."""
    name = f"await-stall-{time.time_ns()}"
    watcher = subprocess.Popen(
        [str(SCRIPTS / "watched-run.sh"), name, "--poll", "1", "--idle", "2", "--", "sleep", "30"],
        cwd=REPO_ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        waited = run("await-run.sh", name, "--poll", "1", "--timeout", "30")
    finally:
        watcher.wait(timeout=30)
    assert waited.returncode == 3, waited.stdout + waited.stderr
    assert "stopped for silence" in waited.stderr


def test_await_run_gives_up_after_its_timeout() -> None:
    """A job that never starts leaves the waiter waiting only until its timeout, then code 4."""
    waited = run("await-run.sh", f"await-none-{time.time_ns()}", "--poll", "1", "--timeout", "1")
    assert waited.returncode == 4, waited.stdout + waited.stderr


def test_await_run_rejects_a_name_that_is_not_a_verdict_file() -> None:
    """A bad name is a usage error (2), so a typo is never read as a result."""
    assert run("await-run.sh", "no/such::name").returncode == 2


# --- the two gates (PLAN.md section 5) ---


def test_check_sh_lists_the_gates_steps_in_plan_order() -> None:
    """`check.sh --steps` prints exactly the steps of PLAN.md section 5, in order."""
    listed = run("check.sh", "--steps")
    assert listed.returncode == 0, listed.stderr
    assert listed.stdout.splitlines() == GATE_STEPS


def test_check_sh_needs_a_spec_code_after_only() -> None:
    """`--only` with nothing after it is a usage error, never a silent "every spec"."""
    assert run("check.sh", "--only").returncode == 2


def test_check_shs_pytest_step_leaves_the_docker_stack_tests_out() -> None:
    """`PLAN.md` section 4: the plain run leaves the marker out, and `test-ops.sh` is what runs it.

    The tests of `tests/docker_stack` start a real Compose stack and need the host's Docker socket,
    which the toolchain container the gate runs in does not have — so the gate's own pytest step has
    to say `not docker_stack`, and the step that *does* run them (`scripts/test-ops.sh`) runs in the
    one container that is given the socket. Until slice 9.4 the step did not say it, and a full run
    of the gate's pytest step errored at the setup of both of `OPS-S01`'s tests: the module's
    fixture reached for a Docker daemon that is not there. `tests/docker_stack/__init__.py` promised
    the marker was left out, so this holds the promise to the file that has to keep it.
    """
    written = (SCRIPTS / "check.sh").read_text(encoding="utf-8")

    assert 'pytest -n auto -q -m "not docker_stack"' in written, (
        "the gate's pytest step does not leave the docker_stack marker out"
    )
    ops = (SCRIPTS / "test-ops.sh").read_text(encoding="utf-8")
    assert "docker_stack" in ops, "nothing runs the tests only a real stack can witness"


def test_check_sh_runs_the_timing_test_on_its_own_and_only_there() -> None:
    """`DSH-S08` is a timing measurement, and one taken beside eight workers is not one.

    Everything else in the suite is a question about behaviour, and behaviour does not change when
    another test is running. This one is a question about *cost*: seven panel reads over twenty
    thousand transactions, gathered the way a browser gathers them, against `DSH-R07`'s two seconds.
    Run under `pytest -n auto` it measures the machine's load as much as the application — it read
    2.3 to 2.5 seconds from a loaded gate and passes on its own — so phase 9's gate was red for four
    slices on a test whose code was never wrong (the flake 9.4, 9.5, 9.6 and 9.7's notes each
    record, and **D29** of 2026-12-05 chose this way out of it).

    So the gate's parallel step leaves the file out, and a step of its own runs it with no other
    worker — which is the only way its number means what `DSH-R07` says it means. Two halves, both
    checked here: the parallel step must not run it, and something must.
    """
    written = (SCRIPTS / "check.sh").read_text(encoding="utf-8")
    # A command broken across lines with `\` is one command written with its whitespace flattened,
    # so it is read that way: what is checked is the command, not how it is laid out.
    flattened = re.sub(r"\s+", " ", written.replace("\\\n", " "))
    alone = 'pytest -q -n0 -m "not docker_stack" tests/integration/dashboard/test_performance.py'

    assert "--ignore=tests/integration/dashboard/test_performance.py" in flattened, (
        "the parallel step still runs the timing test, where its number counts the other workers"
    )
    assert alone in flattened, (
        "no step runs the timing test on its own, so the gate would stop testing it"
    )
    # A step that names a file which moved would pass by running nothing, so the file is read too.
    assert (TESTS / "integration" / "dashboard" / "test_performance.py").is_file()


def test_check_sh_rejects_no_specs_together_with_only() -> None:
    """A phase that implements no spec and a list of specs are two answers to one question."""
    assert run("check.sh", "--no-specs", "--only", "IDN").returncode == 2
    assert run("check.sh", "--only", "IDN", "--no-specs").returncode == 2


def test_check_sh_rejects_an_unknown_option() -> None:
    """An option the gate does not know is refused with its usage, not ignored."""
    result = run("check.sh", "--nope")
    assert result.returncode == 2
    assert "--only" in result.stderr


def test_check_sh_help_prints_its_usage() -> None:
    """`-h` prints the usage and changes nothing else."""
    result = run("check.sh", "--help")
    assert result.returncode == 0
    assert "--steps" in result.stdout


def test_check_slice_needs_a_test_path() -> None:
    """The slice gate refuses to run over a guess: with no path it is a usage error."""
    assert run("check-slice.sh").returncode == 2


def test_check_slice_rejects_a_path_that_is_neither_backend_nor_frontend() -> None:
    """A path outside the two trees is refused, so a typo names itself and runs nothing."""
    result = run("check-slice.sh", "scripts/check.sh")
    assert result.returncode == 2
    assert "backend/" in result.stderr


# --- the mock renderer (PLAN.md section 7) ---


def test_render_mocks_rejects_a_folder_that_does_not_exist() -> None:
    """A folder that is not there is a usage error, not an empty render."""
    assert run("render-mocks.sh", "/no/such/mocks/folder").returncode == 2


def test_render_mocks_renders_nothing_from_an_empty_folder(tmp_path: Path) -> None:
    """A phase folder with no page yet renders nothing and succeeds."""
    empty = tmp_path / "phase-00-foundation"
    empty.mkdir()
    result = run("render-mocks.sh", str(empty))
    assert result.returncode == 0, result.stderr


def test_render_mocks_renders_each_page_at_the_plans_sizes(tmp_path: Path) -> None:
    """Every page becomes a plain capture, a framed capture and a narrow one, at the right sizes."""
    folder = tmp_path / "phase-00-foundation"
    folder.mkdir()
    (folder / "sign-in.html").write_text("<!doctype html><title>Sign in</title>")
    result = run("render-mocks.sh", str(folder), env={"MOCK_RENDERER": str(FIXTURE_RENDERER)})
    assert result.returncode == 0, result.stderr
    assert png_size(folder / "sign-in.png") == (1440, 900)
    assert png_size(folder / "sign-in.frame.png") == (1440, 900)
    assert png_size(folder / "sign-in.phone.png") == (390, 844)
    # The browser-window wrapper was written, rendered and removed again.
    assert list(folder.glob(".*.frame.html")) == []


def test_render_mocks_fails_when_the_renderer_fails(tmp_path: Path) -> None:
    """A renderer that fails fails the render, so a missing PNG is never mistaken for a good run."""
    folder = tmp_path / "phase-00-foundation"
    folder.mkdir()
    (folder / "sign-in.html").write_text("<!doctype html><title>Sign in</title>")
    result = run("render-mocks.sh", str(folder), env={"MOCK_RENDERER": "/bin/false"})
    assert result.returncode != 0


def test_render_mocks_accepts_a_relative_folder(tmp_path: Path) -> None:
    """A folder named relative to the working directory is rendered, not refused as outside it.

    The renderer seam's contract is `--input ABS --output ABS`, and `render_fixture.py` holds to it,
    so a folder the script hands over unnormalised is refused by the renderer instead.
    """
    folder = tmp_path / "phase-00-foundation"
    folder.mkdir()
    (folder / "sign-in.html").write_text("<!doctype html><title>Sign in</title>")
    relative = os.path.relpath(folder, REPO_ROOT)
    result = run("render-mocks.sh", relative, env={"MOCK_RENDERER": str(FIXTURE_RENDERER)})
    assert result.returncode == 0, result.stdout + result.stderr
    assert png_size(folder / "sign-in.png") == (1440, 900)
    assert png_size(folder / "sign-in.frame.png") == (1440, 900)
    assert png_size(folder / "sign-in.phone.png") == (390, 844)


def test_render_mocks_pins_its_renderer_by_digest() -> None:
    """The renderer image is named by digest, so a moved release cannot change what a mock shows."""
    text = (SCRIPTS / "render-mocks.sh").read_text()
    named = re.search(r'^FIREFOX_IMAGE="([^"]+)"', text, re.MULTILINE)
    assert named is not None, "render-mocks.sh names no renderer image"
    image = named.group(1)
    assert re.fullmatch(r"ghcr\.io/browserless/firefox@sha256:[0-9a-f]{64}", image), image


# --- the scenario checker (PLAN.md section 4) ---


FIXTURE_SPEC = """
# Fixture spec

- **FIX-S01** the first thing
  GIVEN a thing
  WHEN it happens
  THEN it works

- **FIX-S02** the second thing
  GIVEN a thing
  WHEN it happens
  THEN it works
"""


def _write_fixture(root: Path, *, spec: str, tested: tuple[int, ...]) -> tuple[Path, Path, Path]:
    """A tiny specs/, tests/ and frontend/ tree, so the checker can be pointed at known input."""
    specs = root / "specs"
    tests = root / "tests"
    frontend = root / "frontend"
    for folder in (specs, tests, frontend):
        folder.mkdir(parents=True)
    (specs / "900-fixture.md").write_text(spec)
    body = ["from __future__ import annotations", ""]
    for number in tested:
        body += ["", f"def test_FIX_S{number:02d}_case() -> None:", "    assert True"]
    (tests / "test_fixture_cases.py").write_text("\n".join(body) + "\n")
    return specs, tests, frontend


def _check(
    specs: Path,
    tests: Path,
    frontend: Path,
    *codes: str,
    skips: bool = False,
    plan: Path | None = None,
) -> int:
    return main(
        list(codes),
        specs_dir=specs,
        tests_dir=tests,
        frontend_dir=frontend,
        skips=skips,
        plan_path=plan,
    )


def test_check_scenarios_names_a_scenario_with_no_test(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A scenario defined with no test named after it is reported, and the check fails."""
    specs, tests, frontend = _write_fixture(tmp_path, spec=FIXTURE_SPEC, tested=(2,))
    assert _check(specs, tests, frontend) == 1
    assert "FIX-S01 has no test named after it" in capsys.readouterr().err


def test_check_scenarios_names_a_test_with_no_scenario(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A test naming a scenario no spec defines is reported, and the check fails."""
    specs, tests, frontend = _write_fixture(tmp_path, spec=FIXTURE_SPEC, tested=(1, 2, 9))
    assert _check(specs, tests, frontend) == 1
    assert "FIX-S09 named by a test does not exist in any spec" in capsys.readouterr().err


def test_check_scenarios_names_a_gap_in_numbering(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A jump in a spec's numbering is reported, so a lost scenario cannot pass unnoticed."""
    spec = FIXTURE_SPEC.replace("FIX-S02", "FIX-S03")
    specs, tests, frontend = _write_fixture(tmp_path, spec=spec, tested=(1, 3))
    assert _check(specs, tests, frontend) == 1
    assert "numbering jumps" in capsys.readouterr().err


def test_check_scenarios_names_a_prefix_no_spec_defines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A prefix that matches no spec is reported, so a typo is never a pass."""
    specs, tests, frontend = _write_fixture(tmp_path, spec=FIXTURE_SPEC, tested=(1, 2))
    assert _check(specs, tests, frontend, "NOPE") == 1
    assert "prefix 'NOPE' matches no spec" in capsys.readouterr().err


def test_check_scenarios_passes_when_every_scenario_has_a_test(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A spec whose every scenario has a test passes, and says what it covered."""
    specs, tests, frontend = _write_fixture(tmp_path, spec=FIXTURE_SPEC, tested=(1, 2))
    assert _check(specs, tests, frontend) == 0
    assert "every spec covered" in capsys.readouterr().out


def test_check_scenarios_reads_every_spec_and_counts_its_scenarios() -> None:
    """The coverage checker sees each real spec and every scenario it defines."""
    from tests.support.scenarios import read_specs

    specs = read_specs()
    by_code = {spec.code for spec in specs}
    assert {"IDN", "ACC", "SYN", "CAT", "BIL", "FCT", "INS", "DSH", "OPS", "LLM", "PPL"} <= by_code
    total = sum(len(spec.scenarios) for spec in specs)
    # 580 after the user's approval of 2026-12-16,
    # `docs/amendments/016-plaid-the-account-names-its-feed.md` (D73): `SYN-S65`, the feed an
    # account's page names, with `SYN-R63` added. This is slice 27.8d's amendment applied to the
    # specs.
    # 579 after the user's approval of 2026-12-16,
    # `docs/amendments/002-accounts-transactions-a-row-the-bank-changed-or-withdrew.md` (D73):
    # `ACC-S85`, the bank's mark on a stored row, with `ACC-R18` restated and `ACC-R80` added.
    # 578 after the user's approval of 2026-12-15,
    # `docs/amendments/016-plaid-keys-and-the-link-token-in-an-answer.md` (D73): `PLD-S25`,
    # the keys' facts the Plaid page reads, with `PLD-R02` and `PLD-S03` restated and `PLD-R21`
    # added. This is slice 27.3's amendment applied to the specs.
    # 577 after the user's approval of 2026-12-15,
    # `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md` (D73):
    # `specs/016-plaid.md` (code `PLD`, 24 scenarios, `PLD-S01` to `PLD-S24`), and `SYN-S59` to
    # `SYN-S64`, one feed for one account, the existing account, Move feed, the switch-over date,
    # the twin, and an account freed by a disconnect. `SPD-R29`, `SPD-R30`, `OPS-R20` and `OPS-R39`
    # and seven `SYN` requirements are restated, and `SYN-R59` to `SYN-R62` are added, so the tree
    # gains exactly thirty. This is the phase 27 amendment applied to the specs in slice 27.1.
    # 547 after the user's approval of 2026-12-14,
    # `docs/amendments/003-simplefin-a-wallet-a-mapping-creates.md` (D71): `VNM-S17`, `PPL-S26`.
    # A balance mapped as anything but a wallet is refused, and the same mapping as `WALLET` is
    # accepted, for Venmo and for PayPal. `SYN-R15` and `PPL-R04` are restated, `VNM-R02` keeps its
    # words, and no requirement number moves, so the tree gains exactly two. This is the phase 25
    # amendment applied to the specs in slice 25.1.
    # 545 after the user's approval of 2026-12-13,
    # `docs/amendments/015-venmo-the-statement-file-and-the-wallet.md` (D70):
    # `specs/015-venmo.md` (code `VNM`, 16 scenarios, `VNM-S01` to `VNM-S16`). `SYN-R06` and
    # `SYN-R53` to `SYN-R56` are restated, the vision's child-spec table gains one row, and nothing
    # in `OPS` or `GST` moves, so the tree gains exactly sixteen. This is the phase 24 amendment
    # applied to the specs in slice 24.1.
    # 529 after the user's approval of 2026-12-13,
    # `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md` (D69):
    # `specs/014-paypal.md` (code `PPL`, 25 scenarios, `PPL-S01` to `PPL-S25`), `SYN-S57` and
    # `SYN-S58`, and `GST-S15`. The vision, `OPS` and the rest of `SYN` are restated and gain no
    # scenario, so the tree gains exactly twenty-eight. This is the phase 23 amendment applied
    # to the specs in slice 23.1.
    # 501 after the user's approval of 2026-12-13,
    # `docs/amendments/002-accounts-transactions-the-pair-view.md` (D68): `ACC-S83` (the two ends of
    # a link marked in the list, each naming the account at the other end and offering to open the
    # pair and to unlink it, and neither offering its delete) and `ACC-S84` (a link read by its id,
    # refused as if it did not exist when no link has that id or the viewer may not read either
    # account). `ACC` gains both, so the tree gains exactly two.
    # 499 after the user's approval of 2026-12-12,
    # `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md` (D67): `ACC-S75` to
    # `ACC-S82` (the `WALLET` type, and one purchase paid through a wallet — the pair's three
    # conditions and its refusals, the one link a row takes, what counts and what is left out, the
    # unlink's confirmation, the delete and the archive refused, the suggestion and its window, and
    # the paging and the bulk answers), `CAT-S42`, `BIL-S40`, `FCT-S39`, `INS-S40`, `NAV-S14` and
    # `GST-S14`. `OPS` is restated and gains no scenario, and the vision does not move: a wallet is
    # an *account* in its own words, and this phase makes no request to anyone. The specs gain
    # exactly fourteen.
    # 485 after the user's approval of 2026-12-12,
    # `docs/amendments/003-simplefin-connections-table-and-services.md` (D66): `SYN-S51` to
    # `SYN-S56`, the service a connection records, the connections table and its three acts, the
    # Add connection box and its SimpleFIN page, a connection's View page, and its Edit page.
    # `SYN-S07` is corrected rather than added, so the tree gains exactly six.
    # 479 after the user's approval of 2026-12-12,
    # `docs/amendments/000-vision-an-act-that-removes-asks-first.md` (D65): `CAT-S41` (the rule
    # delete confirmed from the table and from the rule's own page), `ACC-S72` to `ACC-S74` (the
    # archive from the accounts list, the access taken back, the transfer unlinked), `BIL-S38`
    # and `BIL-S39` (the payment unlinked, the candidate dismissed), `INS-S39` (the finding
    # dismissed), `IDN-S59` (the deactivation and the revocation, and a session signed out with
    # no confirmation) and `SYN-S50` (the connection removed). The specs gain exactly nine.
    # 470 after the user's approval of 2026-12-12,
    # `docs/amendments/004-categories-the-bar-carries-tags-and-uncategorized.md` (D64): `CAT-S40`
    # (the leaving chosen in the bar's picker) and `TAG-S26` to `TAG-S28` (the tags the queue's
    # press adds, the tags its picker offers, and the row a tag refuses whole). The specs gain
    # exactly four.
    # 466 after the user's approval of 2026-12-12,
    # `docs/amendments/002-accounts-transactions-a-tag-in-the-filter.md` (D62): `TAG-S25`, the
    # transaction list narrowed by a tag. `ACC-R36`, `ACC-R60` and `ACC-S33` are re-worded and
    # `ACC` gains no scenario, so the tree gains exactly one.
    # 465 after the user's approval of 2026-12-10,
    # `docs/amendments/013-tags-a-transaction-may-carry-tags.md` (D58) and the four
    # amendments that landed with it: `specs/013-tags.md` (code `TAG`, 24 scenarios,
    # `TAG-S01` to `TAG-S24`), `ACC-S67` to `ACC-S71`, `CAT-S38` and `CAT-S39`, and
    # `OPS-S32`. 433 after the user's approval of 2026-12-09,
    # `docs/amendments/002-accounts-transactions-rename-an-account.md` (D57): `ACC-S63` to
    # `ACC-S66`, the rename and its refusals, an archived account's refusal, the name a
    # connection reported on an account's page, and a rename that survives the next sync.
    # 429 after the user's amendment of 2026-12-08,
    # `docs/amendments/003-simplefin-redirects-and-what-a-failure-said.md` (D54):
    # `SYN-S47` to `SYN-S49`, the one redirect a read follows, the target the address
    # rule refuses, and a failure's sentence that names its kind. 426 after the
    # user's decision of 2026-12-08, Reading A of
    # `docs/amendments/005-bills-and-a-category-delete.md`: `CAT-S37`, the bill
    # that names a deleted category and moves with it. 425 after the amendment of
    # 2026-12-08 to the guide,
    # `docs/amendments/012-getting-started-the-count-the-hiding-and-no-connection.md`
    # (`GST-S13`, D51). 424 before it, after the two child specifications of
    # 2026-12-08: `NAV` (13, `specs/011-accounts-destination.md`, D50) and `GST`
    # (12, `specs/012-getting-started.md`, approved with it). The number is the
    # whole tree's, so a scenario lost from any spec is caught here.
    assert total == 580, f"the specs define 580 scenarios; the checker counted {total}"
    # Each child spec's count is fixed here, so a lost scenario is caught the day it is lost.
    expected = {
        # 59 after the user's approval of 2026-12-12,
        # `docs/amendments/000-vision-an-act-that-removes-asks-first.md` (D65): `IDN-S59` is the
        # member deactivated and the invitation revoked, each asking first, and a session signed
        # out with no confirmation, because that act removes nothing from the household.
        # 58 after the user's amendment of 2026-12-08,
        # `docs/amendments/001-household-identity-a-member-who-is-not-signed-in.md` (D49):
        # `IDN-S50` to `IDN-S58`: the gate in front of the shell, the page a member is returned
        # to, the retries across a restart, and the two ways to sign out. It drafted a tenth,
        # `IDN-S59`, which was folded into `IDN-S58` because it said the same thing.
        "IDN": 59,
        # 62 after the user's amendments of 2026-12-06 and 2026-12-07: `ACC-S53` added by
        # `docs/amendments/002-accounts-transactions-deleted-and-duplicates.md` (D35),
        # `ACC-S54` to `ACC-S56` by
        # `docs/amendments/002-accounts-transactions-transfer-suggestions-at-scale.md` (D36),
        # `ACC-S57` by `docs/amendments/002-accounts-transactions-list-page-size.md` (D37),
        # `ACC-S58` by
        # `docs/amendments/002-accounts-transactions-transfer-suggestions-page-size-20.md`
        # (D38), and `ACC-S59` to `ACC-S61` by
        # `docs/amendments/002-accounts-transactions-confirmed-acts-a-paged-account-and-edit.md`
        # (D41), and `ACC-S62` by
        # `docs/amendments/002-accounts-transactions-money-headings-over-figures.md` (D44), and
        # `ACC-S63` to `ACC-S66` by
        # `docs/amendments/002-accounts-transactions-rename-an-account.md` (D57): the rename and
        # its refusals, an archived account's refusal, the name a connection reported on an
        # account's page, and a rename that survives the next sync.
        # 84 after the user's approval of 2026-12-13,
        # `docs/amendments/002-accounts-transactions-the-pair-view.md` (D68): `ACC-S83`, both ends
        # of a link marked in the list; and `ACC-S84`, a link read by its id.
        # 82 after the user's approval of 2026-12-12,
        # `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md` (D67): `ACC-S75`
        # to `ACC-S82`, the `WALLET` type and one purchase paid through a wallet. `ACC-S75` is the
        # type; `ACC-S76` what counts and what is left out; `ACC-S77` and `ACC-S78` the refusals, of
        # a pair that does not meet the three conditions and of a row that already takes a link;
        # `ACC-S79` the unlink, its confirmation and its audit record; `ACC-S80` the delete and the
        # archive refused while a link stands; `ACC-S81` the suggestion and its 3-day window; and
        # `ACC-S82` the bulk answer, the dismissal and a Viewer's refusal.
        # 74 after the user's approval of 2026-12-12,
        # `docs/amendments/000-vision-an-act-that-removes-asks-first.md` (D65): `ACC-S72` is the
        # archive pressed in the accounts list, which opens the account's own confirmation with
        # the act's own word typed; `ACC-S73` the access taken back from one member; and
        # `ACC-S74` the transfer unlinked.
        # 71 after the user's approval of 2026-12-10,
        # `docs/amendments/002-accounts-transactions-a-transaction-may-carry-tags.md` (D58):
        # `ACC-S67` to `ACC-S71`, the tags a transaction carries, the category change that
        # removes what the new category does not tie, the read that names them first, the
        # split that does the same, and a Viewer's refusals. 66 after
        "ACC": 85,
        # 58 after the user's approval of 2026-12-13,
        # `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md` (D69): `SYN-S57`, a
        # connection stored before the way was recorded reads by `SYNC`, and a connection by `FILE`
        # holds no credential; and `SYN-S58`, the two tiles and the third act of each row. Eleven
        # `SYN` requirements are restated and `SYN-R58` is added, so `SYN` gains exactly two.
        # 56 after the user's approval of 2026-12-12,
        # `docs/amendments/003-simplefin-connections-table-and-services.md` (D66): `SYN-S51` to
        # `SYN-S56`, the service a connection records, the connections table and its three acts, the
        # Add connection box and its SimpleFIN page, a connection's View page, and its Edit page.
        # 50 after the user's approval of 2026-12-12,
        # `docs/amendments/000-vision-an-act-that-removes-asks-first.md` (D65): `SYN-S50` is the
        # connection that never validated removed, which asks first and names the connection.
        # 49 after the user's amendment of 2026-12-08,
        # `docs/amendments/003-simplefin-redirects-and-what-a-failure-said.md` (D54):
        # `SYN-S47` is the one redirect a read follows, `SYN-S48` the target the address
        # rule refuses, and `SYN-S49` the sentence that names the kind of failure.
        # 64 after the user's approval of 2026-12-15,
        # `docs/amendments/016-plaid-a-fourth-service-and-one-feed-per-account.md` (D73): `SYN-S59`
        # to `SYN-S64`, six scenarios, and `SYN-R59` to `SYN-R62` added; `SYN-S65` and `SYN-R63`
        # on 2026-12-16 (D73), slice 27.8d.
        "SYN": 65,
        # 42 after the user's approval of 2026-12-12,
        # `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md` (D67): `CAT-S42`,
        # a category's monthly spending with a purchase and its funding linked as paid through.
        # 39 after the user's approval of 2026-12-10,
        # `docs/amendments/004-categories-tags-and-a-category-delete.md` (D58): `CAT-S38` is
        # the category delete that moves the tags tied to it, and `CAT-S39` the queue row's
        # Edit control. 37 after the user's decision of 2026-12-08, Reading A of
        # `docs/amendments/005-bills-and-a-category-delete.md`: `CAT-S37` is the
        # bill that names a deleted category, which moves with it now that
        # `CAT-R08` names bills as well. 36 after the user's amendment of 2026-12-07,
        # `docs/amendments/008-dashboard-plain-words-signs-and-uncategorized.md` (D46): `CAT-S36`
        # is money in with no category, kept apart from uncategorized spending. 35 after
        # `docs/amendments/004-categories-the-review-queue-table-columns.md` (D43): `CAT-S35` is
        # the queue's fixed columns. The one of 2026-12-06,
        # `docs/amendments/004-categories-the-review-queue-at-scale.md`, added `CAT-S32` to
        # `CAT-S34`, the queue's paging, its narrowing and its plural acts; the one before it added
        # `CAT-S31` (`docs/amendments/004-the-name-setup-recorded.md`, 2026-12-03). 40 after the
        # user's approval of 2026-12-12,
        # `docs/amendments/004-categories-the-bar-carries-tags-and-uncategorized.md` (D64):
        # `CAT-S40` is the leaving chosen in the bar's picker, which the press records.
        # 41 after the user's approval of 2026-12-12,
        # `docs/amendments/000-vision-an-act-that-removes-asks-first.md` (D65): `CAT-S41` is a
        # rule's delete confirmed, from the rules table and from the rule's own page alike.
        "CAT": 42,
        # 40 after the user's approval of 2026-12-12,
        # `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md` (D67): `BIL-S40`,
        # three monthly fundings linked as paid through, whose purchases are the candidate and
        # whose fundings are not.
        # 39 after the user's approval of 2026-12-12,
        # `docs/amendments/000-vision-an-act-that-removes-asks-first.md` (D65): `BIL-S38` is the
        # payment unlinked from an occurrence, and `BIL-S39` the candidate dismissed.
        "BIL": 40,
        # 39 after the user's approval of 2026-12-12,
        # `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md` (D67): `FCT-S39`,
        # the forecast's actual figure holding a linked purchase once and its funding not at all.
        # 34 and 28 after the user's amendment of 2026-12-04 grew section 3.7 of `006` by six
        # scenarios and the dashboard by four
        # (`docs/amendments/008-dashboard-pay-period-cash-flow.md`). 38 after the user's amendment
        # of 2026-12-07, `docs/amendments/006-forecast-plain-words-and-next-sync.md` (D45):
        # `FCT-S35` to `FCT-S38`: the next sync, the plain statement and the right-justified
        # headings.
        "FCT": 39,
        # 40 after the user's approval of 2026-12-12,
        # `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md` (D67): `INS-S40`,
        # a household whose spending this month is made of linked fundings, about which no rule
        # raises a finding.
        # 39 after the user's approval of 2026-12-12,
        # `docs/amendments/000-vision-an-act-that-removes-asks-first.md` (D65): `INS-S39` is a
        # finding dismissed from its card, which asks first and names the finding.
        # 38 after the user's amendment of 2026-12-07,
        # `docs/amendments/007-insights-plain-words-and-a-readable-card.md` (D47): `INS-S35` to
        # `INS-S38`, the plain type names, the labelled rows and the sync named once.
        "INS": 40,
        # 31 after the user's amendment of 2026-12-07,
        # `docs/amendments/008-dashboard-plain-words-signs-and-uncategorized.md` (D46): `DSH-S29`
        # to `DSH-S31`, spending without its minus, the over-usual mark and money with no category.
        "DSH": 31,
        # 32 after the user's approval of 2026-12-10,
        # `docs/amendments/009-operations-the-tags-in-an-export.md` (D58): `OPS-S32` is the
        # two tag files in a member's export and the README's description of both.
        "OPS": 32,
        "LLM": 22,
        # 14 after the user's approval of 2026-12-12,
        # `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md` (D67): `NAV-S14`,
        # the item's count over both kinds of pair and the review's two tables.
        # 13 after the user's approval of 2026-12-08:
        # `specs/011-accounts-destination.md` (code `NAV`, D50): the destinations,
        # the two areas, the two queue titles, the count and the addresses. The
        # change that builds it is the frontend's alone, so its thirteen
        # scenarios are covered by frontend tests.
        "NAV": 14,
        # 15 after the user's approval of 2026-12-13,
        # `docs/amendments/014-paypal-the-api-the-file-and-the-egress-rule.md` (D69): `GST-S15`, a
        # household whose one connection is a PayPal connection by file that has imported a file,
        # whose step 3 reads **Done**. `GST-R01` step 3 is restated, so `GST` gains exactly one.
        # 14 after the user's approval of 2026-12-12,
        # `docs/amendments/002-accounts-transactions-paid-through-and-wallet.md` (D67): `GST-S14`,
        # a household with no suggested transfer and three suggested paid-through pairs, whose step
        # 5 reads **To do** with 3 named and **Done** once the three are answered.
        # 13 after the amendment of 2026-12-08
        # (`docs/amendments/012-getting-started-the-count-the-hiding-and-no-connection.md`,
        # D51): `GST-S13`, a household with no connection, whose steps 2 and 3
        # read Optional and are not counted. 12 after the approval of
        # 2026-12-08: `specs/012-getting-started.md` (code `GST`), the guide a
        # household follows while its data is still thin. Drawn and approved
        # with `NAV` and built after it, so its own gate names `GST` when that
        # change lands.
        "GST": 15,
        # 28 with the user's approval of 2026-12-12,
        # `docs/amendments/004-categories-the-bar-carries-tags-and-uncategorized.md` (D64):
        # `TAG-S26` to `TAG-S28`, the tags the queue's press adds, the tags its picker offers,
        # and the row a tag refuses whole. 25 with the user's approval of 2026-12-12,
        # `docs/amendments/002-accounts-transactions-a-tag-in-the-filter.md` (D62): `TAG-S25`,
        # the transaction list narrowed by a tag. 24 with the user's approval of 2026-12-10:
        # `specs/013-tags.md` (code `TAG`, D58), the tag set, its names, colours and scopes,
        # the acts on a tag, and the rules that hold a transaction's tags to its category.
        # The request was the user's of that day; the spec, the four amendments and this
        # phase's plan were approved together, and Phase 16 builds it.
        "TAG": 28,
        # 26 with the user's approval of 2026-12-14:
        # `docs/amendments/003-simplefin-a-wallet-a-mapping-creates.md` (D71): `PPL-S26`, the
        # balance a PayPal connection reports is a wallet, and a mapping naming another type is
        # refused.
        # 25 with the user's approval of 2026-12-13:
        # `specs/014-paypal.md` (code `PPL`, D69), the PayPal service: its two ways of reading, its
        # credential and its one address, how a sync reads PayPal and what it stores, the fee row,
        # the funding flag, the states, and the PayPal activity file. `PPL-S01` to `PPL-S25`. The
        # phase 23 slices build it; the whole battery at 23.9 names every one.
        "PPL": 26,
        # 17 with the user's approval of 2026-12-14:
        # `docs/amendments/003-simplefin-a-wallet-a-mapping-creates.md` (D71): `VNM-S17`, a
        # balance mapped as anything but a wallet is refused, and the same mapping as `WALLET` is
        # accepted.
        # 16 with the user's approval of 2026-12-13:
        # `specs/015-venmo.md` (code `VNM`, D70), the Venmo service: the account statement a member
        # downloads, how it is read, how a Venmo row and its fee are stored, and the wallet account
        # the connection feeds. `VNM-S01` to `VNM-S16` — fifteen with the spec's first draft, and
        # `VNM-S16` added by the review of the same day, the state sentence of a connection by file.
        # The phase 24 slices build it; the whole battery at 24.6 names every one.
        "VNM": 17,
        # 25 on 2026-12-15, `specs/016-plaid.md` (D73): `PLD-S01` to `PLD-S25`, the last one added
        # by the amendment of slice 27.3. It was 24 when the spec was placed in slice 27.1.
        "PLD": 25,
    }
    assert {spec.code: len(spec.scenarios) for spec in specs if spec.code in expected} == expected


def test_check_scenarios_rejects_a_prefix_no_spec_defines() -> None:
    """A typo in a prefix fails the real check, so a misspelled spec is never a pass."""
    assert main(["NOPE"], skips=False) == 1


# --- a phase that implements no spec (`check.sh --no-specs`) ---


def test_check_scenarios_no_specs_needs_no_coverage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Phase 0 implements no spec, so a spec with no test yet is not a failure."""
    specs, tests, frontend = _write_fixture(tmp_path, spec=FIXTURE_SPEC, tested=())
    assert _check(specs, tests, frontend, "--no-specs") == 0
    assert "no spec required" in capsys.readouterr().out


def test_check_scenarios_no_specs_still_names_a_test_with_no_scenario(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The flag drops the coverage requirement, not the checks that catch a test naming nothing."""
    specs, tests, frontend = _write_fixture(tmp_path, spec=FIXTURE_SPEC, tested=(1, 2, 9))
    assert _check(specs, tests, frontend, "--no-specs") == 1
    assert "FIX-S09 named by a test does not exist in any spec" in capsys.readouterr().err


def test_check_scenarios_no_specs_still_names_a_numbering_gap(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A lost scenario is a lost scenario whether or not the phase implements the spec."""
    spec = FIXTURE_SPEC.replace("FIX-S02", "FIX-S03")
    specs, tests, frontend = _write_fixture(tmp_path, spec=spec, tested=(1, 3))
    assert _check(specs, tests, frontend, "--no-specs") == 1
    assert "numbering jumps" in capsys.readouterr().err


def test_check_scenarios_no_specs_still_reports_a_skipped_test(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A test marked not to run is a hole in the suite, flag or no flag."""
    specs, tests, frontend = _write_fixture(tmp_path, spec=FIXTURE_SPEC, tested=(1, 2))
    (tests / "test_a_skipped_case.py").write_text(SKIPPED_PYTHON)
    assert _check(specs, tests, frontend, "--no-specs", skips=True) == 1
    assert "test_a_skipped_case.py" in capsys.readouterr().err


def test_check_scenarios_reports_a_focused_frontend_test(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A frontend test focused with `only`, or skipped, is reported with its file."""
    specs, tests, frontend = _write_fixture(tmp_path, spec=FIXTURE_SPEC, tested=())
    (frontend / "Dashboard.only.test.tsx").write_text(FOCUSED_FRONTEND)
    (frontend / "Bills.test.tsx").write_text(SKIPPED_FRONTEND)
    assert _check(specs, tests, frontend, "--no-specs", skips=True) == 1
    reported = capsys.readouterr().err
    assert "Dashboard.only.test.tsx" in reported
    assert "Bills.test.tsx" in reported


def test_check_scenarios_finds_no_skipped_test_in_this_tree(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The real suite holds to the rule: nothing is skipped, focused or expected to fail."""
    assert main(["--no-specs"]) == 0
    output = capsys.readouterr().out
    assert "no skipped test" in output


# --- scenarios deferred to a later phase (PLAN.md section 5) ---


SECOND_SPEC = """
# Second fixture spec

- **SEC-S01** the later thing
  GIVEN a thing
  WHEN it happens
  THEN it works
"""


def _write_deferral_fixture(root: Path, block: str) -> tuple[Path, Path, Path, Path]:
    """A fixture tree with two specs, and a PLAN.md deferring one scenario to the other spec.

    `FIX-S02` has a test and `SEC-S01` has one; `FIX-S01` is the scenario a phase cannot test yet.
    """
    specs, tests, frontend = _write_fixture(root, spec=FIXTURE_SPEC, tested=(2,))
    (specs / "901-second.md").write_text(SECOND_SPEC)
    # The name is joined, as `_write_fixture` builds its own, so this file does not contain the text
    # the checker looks for: it scans the real tree, and a literal name here would be found in it.
    (tests / "test_second_cases.py").write_text(
        "\n".join(
            [
                "from __future__ import annotations",
                "",
                f"def test_SEC_S{1:02d}_case() -> None:",
                "    assert True",
            ]
        )
        + "\n"
    )
    plan = root / "PLAN.md"
    plan.write_text(
        "\n".join(
            [
                "# PLAN.md",
                "",
                "**Scenarios deferred to a later phase.**",
                "",
                "```",
                block,
                "```",
                "",
            ]
        )
    )
    return specs, tests, frontend, plan


def test_check_scenarios_defers_a_scenario_to_a_spec_outside_the_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A scenario whose covering spec is not in this run is not required, and the run says so."""
    specs, tests, frontend, plan = _write_deferral_fixture(tmp_path, "FIX-S01 SEC")
    assert _check(specs, tests, frontend, "FIX", plan=plan) == 0
    assert "FIX-S01 is deferred to SEC" in capsys.readouterr().out


def test_check_scenarios_requires_a_deferred_scenario_once_its_spec_is_in_the_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The covering spec's own gate requires it, so a deferral cannot drop a scenario for good."""
    specs, tests, frontend, plan = _write_deferral_fixture(tmp_path, "FIX-S01 SEC")
    assert _check(specs, tests, frontend, "FIX", "SEC", plan=plan) == 1
    assert "FIX-S01 has no test named after it" in capsys.readouterr().err


def test_check_scenarios_names_a_deferral_for_a_scenario_no_spec_defines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A deferral naming a scenario no spec defines is reported, so a typo is not an exemption."""
    specs, tests, frontend, plan = _write_deferral_fixture(tmp_path, "FIX-S99 SEC")
    assert _check(specs, tests, frontend, plan=plan) == 1
    assert "FIX-S99 is deferred to SEC but no spec defines it" in capsys.readouterr().err


def test_check_scenarios_names_a_deferral_to_a_spec_no_spec_defines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A deferral to a code no spec defines is reported: an exemption must end somewhere."""
    specs, tests, frontend, plan = _write_deferral_fixture(tmp_path, "FIX-S01 NOPE")
    assert _check(specs, tests, frontend, plan=plan) == 1
    assert "FIX-S01 is deferred to NOPE, which matches no spec" in capsys.readouterr().err


def test_check_scenarios_names_a_deferral_that_a_test_already_covers(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A deferral whose scenario has a test is reported, so the list cannot outlive its reason."""
    specs, tests, frontend, plan = _write_deferral_fixture(tmp_path, "FIX-S02 SEC")
    assert _check(specs, tests, frontend, plan=plan) == 1
    assert "FIX-S02 is deferred to SEC but a test already names it" in capsys.readouterr().err


def test_check_scenarios_reads_the_real_deferrals_from_the_plan() -> None:
    """PLAN.md states which scenarios a phase cannot test yet, and the spec that will cover them.

    Phase 1 deferred `IDN-S12`, `S42`, `S44` and `S45` to phase 2, and phase 2 named all four —
    which is what emptied the block, because the check fails while a deferral outlives its reason.
    What this holds is that the *real* plan is the file that is read: a missing block and an empty
    one would answer the same mapping, so the heading is read as well.
    """
    from tests.support.scenarios import DEFERRAL_HEADING, PLAN_PATH, read_deferrals

    assert read_deferrals() == {}
    assert DEFERRAL_HEADING in PLAN_PATH.read_text(encoding="utf-8")


# --- the scripts themselves (PLAN.md section 3) ---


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
    # The renderer the tests drive render-mocks.sh through is a program too, so it must be runnable.
    assert FIXTURE_RENDERER.stat().st_mode & 0o111, "render_fixture.py is not executable"
