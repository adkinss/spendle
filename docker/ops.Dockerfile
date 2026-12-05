# The operations image: the toolchain, plus the Docker client (`OPS-R26`, `OPS-S01`).
#
# `scripts/test-ops.sh` runs the tests a real stack is the only witness to — the one command that
# brings a clean checkout up (`OPS-S01`), the job lock (`OPS-R13`) and the backup and restore round
# trip (`OPS-R26`). Those tests drive Compose the way an operator does, so they need the Docker
# client and the host's socket. The socket is mounted by `docker-compose.yml`; the client is here.
#
# The client is copied from Docker's own CLI image, pinned by its version tag rather than installed
# over the network at build time: the binary is static, so it runs on this base unchanged, and a tag
# that names a version is a tag that cannot move under the tests (the rule `test_compose.py` holds
# every other image in the stack to). Docker 29.10.1 is the engine this repository's Compose file is
# developed against, and the client's major version is deliberately the engine's own.
FROM docker:29.10.1-cli AS docker

FROM ghcr.io/astral-sh/uv:0.9.30-python3.13-bookworm-slim

# The client, and both plugins it finds under the path it looks in. `docker-buildx` is not optional:
# without it Compose falls back to the classic builder, and the backend image cannot be built that
# way — `docker/backend.Dockerfile` uses `RUN --mount=type=cache`, which is a BuildKit feature. The
# first run of this image, with only the Compose plugin in it, said exactly that:
#
#   buildx Docker CLI plugin not found: falling back to the classic builder
#   the --mount option requires BuildKit
COPY --from=docker /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker /usr/local/libexec/docker/cli-plugins/docker-compose \
  /usr/local/libexec/docker/cli-plugins/docker-compose
COPY --from=docker /usr/local/libexec/docker/cli-plugins/docker-buildx \
  /usr/local/libexec/docker/cli-plugins/docker-buildx
