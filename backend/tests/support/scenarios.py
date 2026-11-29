"""Scenario coverage (PLAN.md section 4), run by scripts/check-scenarios.sh as the gate's last step.

It fails for what could make a scenario look covered when it is not:

- a scenario defined in a spec with no test named after it;
- a test naming a scenario that no spec defines;
- a skipped or xfailed test, which is not a passing one;
- a gap in a spec's numbering, which usually means a scenario was renumbered or lost;
- a scenario id mentioned in prose but never defined.

Every ``specs/*.md`` is read, so a new spec is required to be covered the day it is written; there
is no list of specs here to keep in step.
"""

from __future__ import annotations

import itertools
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SPECS_DIR = REPO_ROOT / "specs"
TESTS_DIR = REPO_ROOT / "backend" / "tests"
FRONTEND_TESTS_DIR = REPO_ROOT / "frontend" / "src"

DEFINITION_RE = re.compile(r"^- \*\*([A-Z]{3})-S(\d{2})\*\*", re.MULTILINE)
MENTION_RE = re.compile(r"\b([A-Z]{3})-S\d{2}\b")
TEST_NAME_RE = re.compile(r"\btest_([A-Z]{3})_S(\d{2})")
FRONTEND_TEST_RE = re.compile(r"\b(?:it|test)\(\s*[\"'`]([A-Z]{3})-S(\d{2})")


@dataclass(frozen=True)
class Scenario:
    code: str
    number: int

    @property
    def identifier(self) -> str:
        return f"{self.code}-S{self.number:02d}"


@dataclass(frozen=True)
class Spec:
    """One spec file: its code, the scenarios it defines, and every id it mentions anywhere."""

    filename: str
    code: str
    scenarios: dict[str, Scenario]
    mentioned: frozenset[str]


def read_specs(specs_dir: Path = SPECS_DIR) -> list[Spec]:
    """Each spec's code, its defined scenarios and every scenario id it mentions anywhere.

    The directory is a parameter so the checker can be pointed at fixture specs in a test; the real
    run reads ``specs/``, the default.
    """
    specs: list[Spec] = []
    for path in sorted(specs_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        definitions = [
            Scenario(code=code, number=int(number)) for code, number in DEFINITION_RE.findall(text)
        ]
        mentioned = frozenset(MENTION_RE.findall(text))
        codes = {scenario.code for scenario in definitions}
        if not codes and not mentioned:
            continue
        code = next(iter(codes)) if codes else next(iter(mentioned))[:3]
        specs.append(
            Spec(
                filename=path.name,
                code=code,
                scenarios={scenario.identifier: scenario for scenario in definitions},
                mentioned=mentioned,
            )
        )
    return specs


def named_scenarios(
    tests_dir: Path = TESTS_DIR, frontend_dir: Path = FRONTEND_TESTS_DIR
) -> dict[str, list[str]]:
    """Every scenario a test is named after, and the file it lives in."""
    found: dict[str, list[str]] = {}
    for pattern, path_pattern in (
        (TEST_NAME_RE, "test_*.py"),
        (FRONTEND_TEST_RE, "*.test.ts*"),
    ):
        for path in sorted(tests_dir.rglob(path_pattern)) + sorted(
            frontend_dir.rglob(path_pattern)
        ):
            text = path.read_text(encoding="utf-8")
            for code, number in pattern.findall(text):
                found.setdefault(f"{code}-S{int(number):02d}", []).append(_relative(path))
    return found


def _relative(path: Path) -> str:
    """A path as the reader sees it: relative to the repository when it is inside it."""
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def skipped_tests(tests_dir: Path = TESTS_DIR) -> list[str]:
    """Tests pytest would not run because they are skipped or expected to fail."""
    result = subprocess.run(
        [
            "python",
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "-p",
            "no:cacheprovider",
            str(tests_dir),
        ],
        cwd=REPO_ROOT / "backend",
        capture_output=True,
        text=True,
        check=False,
    )
    return [line for line in result.stdout.splitlines() if "SKIPPED" in line or "XFAIL" in line]


def main(
    argv: list[str],
    *,
    specs_dir: Path = SPECS_DIR,
    tests_dir: Path = TESTS_DIR,
    frontend_dir: Path = FRONTEND_TESTS_DIR,
    collect: bool = True,
) -> int:
    """Run the check.

    The directories and the pytest collection are parameters so a test can point the checker at
    fixture specs; ``scripts/check-scenarios.sh`` calls it with the real ones.
    """
    specs = read_specs(specs_dir)
    names = named_scenarios(tests_dir, frontend_dir)
    problems: list[str] = []

    wanted = [spec for spec in specs if not argv or spec.code in argv]
    for spec in wanted:
        numbers = sorted(scenario.number for scenario in spec.scenarios.values())
        for previous, current in itertools.pairwise(numbers):
            if current != previous + 1:
                problems.append(
                    f"{spec.filename}: scenario numbering jumps "
                    f"from S{previous:02d} to S{current:02d}"
                )
        for scenario in sorted(spec.scenarios.values(), key=lambda item: item.number):
            if scenario.identifier not in names:
                problems.append(
                    f"{spec.filename}: {scenario.identifier} has no test named after it"
                )

    known = {identifier for spec in specs for identifier in spec.scenarios}
    for identifier, where in sorted(names.items()):
        if identifier not in known:
            problems.append(
                f"{identifier} named by a test does not exist in any spec: {', '.join(where)}"
            )
    for spec in specs:
        for identifier in sorted(spec.mentioned & set(names)):
            if identifier not in spec.scenarios:
                problems.append(
                    f"{spec.filename}: the test for {identifier} has no scenario definition"
                )

    for prefix in argv:
        if not any(spec.code == prefix for spec in specs):
            problems.append(f"prefix '{prefix}' matches no spec")

    if collect:
        problems.extend(skipped_tests(tests_dir))

    if problems:
        for problem in problems:
            print(f"scenario coverage: {problem}", file=sys.stderr)
        return 1
    covered = len(names)
    print(f"scenario coverage: {covered} scenario tests, every spec covered")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
