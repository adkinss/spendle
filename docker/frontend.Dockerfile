# The frontend image (PLAN.md section 3): the built single-page application behind Nginx, which also
# proxies /api to the backend so the application and its API share one origin (OPS-R04).
# Build from the repository root: docker build -f docker/frontend.Dockerfile .

# Same pinned Node and pnpm as the toolchain container, so the build matches what the tests ran on.
FROM node:22.23.3-bookworm-slim AS build

ENV COREPACK_ENABLE_DOWNLOAD_PROMPT=0 \
    CI=true

RUN corepack enable
WORKDIR /app

# Dependencies first, so this layer is cached until a package manifest or the lock file changes.
COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
RUN --mount=type=cache,target=/cache/pnpm-store \
    pnpm install --frozen-lockfile

COPY frontend/ ./
RUN pnpm build

# The final image runs as a user that is not root, and listens on 8080 (OPS-R04).
FROM nginxinc/nginx-unprivileged:1.30.5-alpine

# PLD-R05, OPS-R39: the policy names the Plaid host of PLAID_ENV, so the configuration is a
# template that the image fills in at start, and 05-plaid-host.envsh turns the setting into the host.
ENV NGINX_ENVSUBST_FILTER=^PLAID_API_HOST$
COPY --chmod=755 docker/05-plaid-host.envsh /docker-entrypoint.d/05-plaid-host.envsh
COPY docker/nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
