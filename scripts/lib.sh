#!/usr/bin/env bash
# Shared helpers for the scripts in this folder. Source this file; do not run it.
# Nothing here installs anything on the host: every command runs inside a pinned container
# (OPS-R01, PLAN.md section 5).

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Compose needs POSTGRES_PASSWORD and the other variables to interpolate the file. Use the real
# .env when it exists, and the committed dummy values otherwise, so the gate also runs on a fresh
# checkout (OPS-R03).
if [[ -f "$ROOT/.env" ]]; then
  ENV_FILE="$ROOT/.env"
else
  ENV_FILE="$ROOT/.env.example"
fi

# The toolchain containers run as the current user, so files they create belong to you.
HOST_UID="$(id -u)"
HOST_GID="$(id -g)"
# The operator tests (scripts/test-ops.sh) drive the host's Docker through its socket: the container
# joins the group of that socket, and tells the stacks it starts where the cache is on the host.
DOCKER_GID="$(stat -c %g /var/run/docker.sock 2>/dev/null || echo 999)"
HOST_CACHE_DIR="$ROOT/.cache"
export HOST_UID HOST_GID DOCKER_GID HOST_CACHE_DIR

dc() {
  docker compose --project-directory "$ROOT" --env-file "$ENV_FILE" \
    -f "$ROOT/docker-compose.yml" "$@"
}

# Directories that the toolchain containers write to. They must exist before Docker mounts them,
# or Docker would create them owned by root.
prepare_cache() {
  mkdir -p "$ROOT/.cache/home" "$ROOT/.cache/uv" "$ROOT/.cache/venv" \
    "$ROOT/.cache/pnpm-store" "$ROOT/.cache/corepack" "$ROOT/.cache/bin" \
    "$ROOT/.cache/pycache" "$ROOT/.cache/mypy" "$ROOT/.cache/ruff" "$ROOT/.cache/pytest"
}

# Start the throwaway test database and wait for it to answer, so a test run always has one.
ensure_test_database() {
  prepare_cache
  dc up -d --wait postgres-test >/dev/null
}
