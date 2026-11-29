#!/usr/bin/env bash
# Run a command inside the pinned toolchain container, as the current user.
# Nothing is installed on the host: Python 3.13 and uv, or Node 22 and pnpm, live in the images
# named in docker-compose.yml (OPS-R01, PLAN.md section 5).
#
# Usage: scripts/tool.sh backend|frontend <command> [args...]
# Examples:
#   scripts/tool.sh backend  uv run pytest
#   scripts/tool.sh frontend pnpm vitest run
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

if [[ $# -lt 2 ]]; then
  echo "usage: scripts/tool.sh backend|frontend <command> [args...]" >&2
  exit 2
fi

target="$1"
shift
case "$target" in
  backend | frontend) ;;
  *)
    echo "unknown target '$target': use backend or frontend" >&2
    exit 2
    ;;
esac

prepare_cache
# Keep the shared toolchain environment in step with the lock file, so a dependency change is
# picked up on the next command and a missing tool is never a mystery (PLAN.md section 5).
dc run --rm --no-deps -T "${target}-tools" uv sync --frozen --quiet
dc run --rm --no-deps -T "${target}-tools" "$@"
