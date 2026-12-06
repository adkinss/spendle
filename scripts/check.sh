#!/usr/bin/env bash
# The phase gate of PLAN.md section 5. Runs every step in order and stops at the first failure.
# Everything runs in the pinned toolchain containers; nothing is installed on the host.
#
# Usage: scripts/check.sh [--no-specs | --only SPEC_CODE ...] [--steps]
#   With no option, the scenario-coverage step requires every spec to be covered, which is the
#   end state of Phase 10.
#   With `--only`, it requires coverage only for the named specs, so a phase gate passes while the
#   later phases' own tests do not exist yet. Example, the gate of Phase 1:
#       scripts/check.sh --only IDN
#   A prefix no spec defines fails the gate, so a typo is never a pass.
#   With `--no-specs`, the gate is run for a phase that implements no spec at all (Phase 0): no
#   scenario needs a test yet, while every other check of that step still runs. `--no-specs` with
#   `--only` is refused, because they are two different answers to one question.
#   With `--steps`, it prints the steps it would run, in order, and stops, so the gate can be read
#   without running it.
#   With `-h` or `--help`, it prints this text.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

usage() {
  sed -n '2,17p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

coverage=()
no_specs=0
only_seen=0
list_steps=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --only)
      only_seen=1
      shift
      # Spec codes follow, until an option begins.
      while [[ $# -gt 0 && "$1" != -* ]]; do
        coverage+=("$1")
        shift
      done
      ;;
    --no-specs)
      no_specs=1
      shift
      ;;
    --steps)
      list_steps=1
      shift
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    *)
      echo "check: unknown option '$1'" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ "$only_seen" == 1 && ${#coverage[@]} -eq 0 ]]; then
  echo "check: --only needs at least one spec code" >&2
  exit 2
fi

if [[ "$no_specs" == 1 && ${#coverage[@]} -gt 0 ]]; then
  echo "check: --no-specs and --only are two different answers; use one" >&2
  exit 2
fi

tool() { "$ROOT/scripts/tool.sh" "$@"; }

# The steps of the gate, in the order of PLAN.md section 5. `--steps` prints exactly this list, and
# tests/unit/test_scripts.py holds it against the plan.
#
# `dashboard budget (serial)` is a step of its own rather than part of `pytest` because `DSH-S08` is a
# measurement of cost: seven panel reads over twenty thousand transactions, against a two-second
# budget. Measured beside the workers `-n auto` starts it reads their load as much as the
# application's speed — 2.3 to 2.5 seconds on this machine — so the parallel step leaves the file out
# (`--ignore=`) and this one runs it alone, which is the only way its number means what `DSH-R07` says
# it means (**D29**).
step_names=(
  "ruff check"
  "ruff format --check"
  "mypy --strict"
  "test database up"
  "pytest"
  "dashboard budget (serial)"
  "ops tests (Docker)"
  "tsc --noEmit"
  "vitest"
  "docker compose config"
  "scenario coverage"
)

# Type-check what exists. `migrations` arrives with its slice; until then there is nothing there to
# check, and the run names the directories it did check.
mypy_targets=(src tests)
if [[ -d "$ROOT/backend/migrations" ]]; then
  mypy_targets+=(migrations)
fi

run_step() {
  case "$1" in
    "ruff check") tool backend uv run ruff check . ;;
    "ruff format --check") tool backend uv run ruff format --check . ;;
    "mypy --strict") tool backend uv run mypy --strict "${mypy_targets[@]}" ;;
    "test database up") ensure_test_database ;;
    "pytest")
      # The timing test is left out here and run on its own by the next step (**D29**).
      tool backend uv run pytest -n auto -q -m "not docker_stack" \
        --ignore=tests/integration/dashboard/test_performance.py
      ;;
    "dashboard budget (serial)")
      # `DSH-R07`'s budget, measured with no other worker running: `-n0` is xdist switched off
      # outright, so an `addopts` added later cannot quietly parallelise this one.
      tool backend uv run pytest -q -n0 -m "not docker_stack" \
        tests/integration/dashboard/test_performance.py
      ;;
    "ops tests (Docker)") "$ROOT/scripts/test-ops.sh" ;;
    "tsc --noEmit") tool frontend pnpm tsc --noEmit ;;
    "vitest") tool frontend pnpm vitest run ;;
    "docker compose config") dc config -q ;;
    "scenario coverage")
      if [[ "$no_specs" == 1 ]]; then
        "$ROOT/scripts/check-scenarios.sh" --no-specs
      else
        "$ROOT/scripts/check-scenarios.sh" ${coverage[@]+"${coverage[@]}"}
      fi
      ;;
    *)
      echo "check: no such step '$1'" >&2
      exit 2
      ;;
  esac
}

if [[ "$list_steps" == 1 ]]; then
  printf '%s\n' "${step_names[@]}"
  exit 0
fi

for name in "${step_names[@]}"; do
  printf '\n==> %s\n' "$name"
  run_step "$name"
done

printf '\nGATE PASSED\n'
