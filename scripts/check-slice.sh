#!/usr/bin/env bash
# The slice gate of PLAN.md section 5. Lints, format-checks and type-checks the changed files, then
# runs only the named test files, so a slice is quick while the rest of its phase is unwritten.
#
# Usage: scripts/check-slice.sh <test path...>
#   A backend path is a file under backend/tests; a frontend path is a file under frontend/src.
# Examples:
#   scripts/check-slice.sh backend/tests/unit/test_scripts.py
#   scripts/check-slice.sh frontend/src/app/app.test.tsx
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

if [[ $# -lt 1 ]]; then
  echo "usage: scripts/check-slice.sh <test path...>" >&2
  exit 2
fi

tool() { "$ROOT/scripts/tool.sh" "$@"; }

backend=()
frontend=()
for path in "$@"; do
  case "$path" in
    frontend/*) frontend+=("$path") ;;
    backend/*) backend+=("$path") ;;
    *)
      echo "unknown path '$path': use backend/... or frontend/..." >&2
      exit 2
      ;;
  esac
done

if [[ ${#backend[@]} -gt 0 ]]; then
  # The toolchain containers work from backend/, so the commands take paths relative to it.
  # Every source and test file is checked, not only the named ones: `src` and the shared `tests`
  # modules (the fakes, the support code) are part of the change and must pass the same checks.
  backend_paths=("${backend[@]/#backend\//}")
  lint_targets=(tests)
  if [[ -d "$ROOT/backend/src" ]]; then
    lint_targets=(src tests)
  fi
  echo "==> ruff check (${lint_targets[*]})"
  tool backend uv run ruff check "${lint_targets[@]}"
  echo "==> ruff format --check (${lint_targets[*]})"
  tool backend uv run ruff format --check "${lint_targets[@]}"
  if [[ -d "$ROOT/backend/src" ]]; then
    echo "==> mypy --strict (src and tests)"
    tool backend uv run mypy --strict src tests
  else
    echo "==> mypy --strict skipped: backend/src exists from slice 0.3"
  fi
  echo "==> pytest (named backend tests)"
  ensure_test_database
  tool backend uv run pytest -q "${backend_paths[@]}"
fi

if [[ ${#frontend[@]} -gt 0 ]]; then
  # As for the backend, the toolchain container works from frontend/, so the named tests are given
  # relative to it. This branch passed repository-relative paths until slice 0.5, which vitest
  # answered with `No test files found`, so no frontend slice could be gated at all.
  frontend_paths=("${frontend[@]/#frontend\//}")
  echo "==> vitest (named frontend tests)"
  tool frontend pnpm vitest run "${frontend_paths[@]}"
fi
