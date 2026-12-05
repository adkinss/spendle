#!/usr/bin/env bash
# Run the operator tests that start a real throwaway stack (OPS-R26, PLAN.md section 4). They need
# the Docker client and the host's socket, so they run in the `ops-tools` container, and only they
# do: the plain pytest run of the gate leaves the marker `docker_stack` out.
#
# Usage: scripts/test-ops.sh [pytest arguments]
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

prepare_cache
if [[ -d "$ROOT/backend/tests/docker_stack" ]]; then
  # The modules are independent: each starts a stack of its own, under a project name of its own,
  # and publishes no port. So they run across processes, one file to a process, which keeps the
  # stack fixture built once per file (PLAN.md section 4).
  # `--build` is not decoration: this service's image carries the Docker client the tests drive
  # Compose with (docker/ops.Dockerfile), and `run` would otherwise reuse an image built before a
  # change to that file — which happened once, and the failure it caused looked like a missing
  # plugin rather than a stale image. BuildKit caches the copy, so this costs a second when nothing
  # has changed.
  dc --profile tools run --rm --no-deps -T --build ops-tools \
    uv run pytest -n 4 --dist loadfile --max-worker-restart 0 -m docker_stack \
    tests/docker_stack "$@"
else
  echo "no docker_stack tests yet: backend/tests/docker_stack arrives with slice 9.5"
fi
