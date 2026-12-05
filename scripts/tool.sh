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
# Keep the shared toolchain environment in step with its lock file, so a dependency change is picked
# up on the next command and a missing tool is never a mystery (PLAN.md section 5). Each toolchain
# has its own package manager: the backend is a uv project, the frontend a pnpm one. Until slice 0.5
# this ran `uv sync` for both, which the Node image answers with `exec: uv: not found`, so no
# frontend command could run at all.
#
# The backend image is built rather than pulled since slice 9.4 (`docker/backend-tools.Dockerfile`,
# D25), so every backend command builds it first: `run` would otherwise reuse an image built before a
# change to that file, which is the stale-image trap `scripts/test-ops.sh` records for its own image.
builds=()
case "$target" in
  backend)
    builds=(--build)
    dc run --rm --no-deps -T "${builds[@]}" backend-tools uv sync --frozen --quiet
    ;;
  frontend)
    dc run --rm --no-deps -T frontend-tools pnpm install --frozen-lockfile >/dev/null
    ;;
esac
dc run --rm --no-deps -T ${builds[@]+"${builds[@]}"} "${target}-tools" "$@"
