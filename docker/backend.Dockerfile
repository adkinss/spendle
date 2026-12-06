# The backend image, used by the API, the migrations step and the worker (PLAN.md section 3).
# The base is the same pinned image as the toolchain container, so the runtime matches what the
# tests ran on (D5, OPS-R01).
FROM ghcr.io/astral-sh/uv:0.9.30-python3.13-bookworm-slim

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1

WORKDIR /app

# The PostgreSQL client a backup's dump is taken with and a restore is replayed by (`OPS-R17`,
# `OPS-R23`, **D20**, **D27**): `pg_dump` and `psql`, at the server's own major version, from
# PostgreSQL's own repository — Debian bookworm carries client 15 and the server is 16, and a client
# older than the server cannot dump it. `psql` rather than `pg_restore` because the dump is plain SQL
# (D27): `pg_restore` refuses a text dump, and the same package's `psql` reads it — and can read it
# by hand, which is what `OPS-R17` asks a backup to be good for. `docker/backend-tools.Dockerfile`
# installs the same package the same way, so the tests take a dump with the tool the worker uses.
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

# Dependencies first, so this layer is cached until the lock file changes.
COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

COPY backend/src ./src
COPY backend/migrations ./migrations
# Alembic's own configuration, which the migration step reads for the migration folder's location
# (`OPS-R06`, `operations/adapters/migrating.py`). It names no database: the address comes from the
# step's own setting, so a password is never in a committed file.
COPY backend/alembic.ini ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

# Run as an unprivileged user, with a fixed id so the operator scripts can reason about the files
# the container writes (OPS-R17).
RUN groupadd --system --gid 10001 spendle
RUN useradd --system --uid 10001 --gid 10001 --no-create-home spendle

# Where a backup lands (`OPS-R17`, **D26**). `docker-compose.yml` mounts the `backups` volume at this
# path, and Docker gives a fresh named volume the ownership of the directory it covers — so making
# the directory belong to the unprivileged user above is what lets the worker write into a volume
# nobody had to chown on the host.
RUN mkdir -p /backups && chown --recursive spendle:spendle /backups

USER spendle

ENV PATH="/app/.venv/bin:${PATH}"
