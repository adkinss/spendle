#!/usr/bin/env bash
# The phase gate of PLAN.md section 5. Runs every step in order and stops at the first failure.
# Everything runs in the pinned toolchain containers; nothing is installed on the host.
#
# Usage: scripts/check.sh [--only SPEC_CODE ...]
#   With no option, the scenario-coverage step requires every spec to be covered, which is the
#   end state of Phase 10.
#   With `--only`, it requires coverage only for the named specs, so a phase gate passes while the
#   later phases' own tests do not exist yet. Example, the gate of Phase 1:
#       scripts/check.sh --only IDN
#   A prefix no spec defines fails the gate, so a typo is never a pass.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

coverage=()
if [[ "${1:-}" == "--only" ]]; then
  shift
  coverage=("$@")
fi

step() {
  printf '\n==> %s\n' "$1"
  shift
  "$@"
}

tool() { "$ROOT/scripts/tool.sh" "$@"; }

step "ruff check" tool backend uv run ruff check .
step "ruff format --check" tool backend uv run ruff format --check .
# Type-check what exists. `migrations` arrives with its slice; until then there is nothing there to
# check, and the run names the directories it did check.
mypy_targets=(src tests)
if [[ -d "$ROOT/backend/migrations" ]]; then
  mypy_targets+=(migrations)
fi
step "mypy --strict" tool backend uv run mypy --strict "${mypy_targets[@]}"
step "test database up" ensure_test_database
step "pytest" tool backend uv run pytest -n auto -q
step "ops tests (Docker)" "$ROOT/scripts/test-ops.sh"
step "tsc --noEmit" tool frontend pnpm tsc --noEmit
step "vitest" tool frontend pnpm vitest run
step "docker compose config" dc config -q
step "scenario coverage" "$ROOT/scripts/check-scenarios.sh" "${coverage[@]}"

printf '\nGATE PASSED\n'
