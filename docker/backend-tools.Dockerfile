# The backend toolchain image: the pinned base of `docker/backend.Dockerfile`, plus the PostgreSQL
# client that a backup's dump is taken with (`OPS-R17`, **D20**, **D25**).
#
# The slice gate and the phase gate run ruff, `mypy --strict` and pytest in this container, and from
# slice 9.4 the tests of `OPS-S14` to `S17` take a real backup — which is `pg_dump`'s own output, so
# there is nothing here to double: the tests need the tool. It is installed from the same apt
# repository, at the same major version, as in `docker/backend.Dockerfile` (a client older than the
# server cannot dump it; the database is PostgreSQL 16).
#
# The service this image belongs to was a plain `image:` line until slice 9.4, so `scripts/tool.sh`
# passes `--build`: a `run` would otherwise reuse an image built before a change to this file, which
# is the stale-image trap `scripts/test-ops.sh` records for its own image.
FROM ghcr.io/astral-sh/uv:0.9.30-python3.13-bookworm-slim

# PostgreSQL's own repository, because Debian bookworm carries client 15 and the server is 16. The
# key is fetched once and pinned into the sources list, so nothing is trusted for being recent.
RUN apt-get update \
    && apt-get install --yes --no-install-recommends ca-certificates curl gnupg \
    && install -d /usr/share/postgresql-common/pgdg \
    && curl -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc -fsSL \
        https://www.postgresql.org/media/keys/ACCC4CF8.asc \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc]" \
        "https://apt.postgresql.org/pub/repos/apt bookworm-pgdg main" \
        > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install --yes --no-install-recommends postgresql-client-16 \
    && rm -rf /var/lib/apt/lists/*
