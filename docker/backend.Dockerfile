# The backend image, used by the API, the migrations step and the worker (PLAN.md section 3).
# The base is the same pinned image as the toolchain container, so the runtime matches what the
# tests ran on (D5, OPS-R01).
FROM ghcr.io/astral-sh/uv:0.9.30-python3.13-bookworm-slim

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1

WORKDIR /app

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
USER spendle

ENV PATH="/app/.venv/bin:${PATH}"
