# Makefile — the runbook of docs/operations.md, wrapped so an operator types less.
#
# Every target is a thin wrapper over a command the runbook names: starting and stopping the
# instance, rebuilding its containers, taking and restoring a backup, recovering a locked-out Owner,
# and reading what the worker did. The development targets wrap the scripts in scripts/ the same way.
#
# Nothing here installs anything on the host: every command runs inside a pinned container
# (OPS-R01). Docker and Docker Compose are all a machine needs.
#
#   make            # the list of targets, with a one-line description each
#   make setup      # the first run: create .env, ask a couple of questions, build, start
#   make up         # start the whole instance (open its address with `make open`)
#
# Run make from the project root. Variables are passed on the command line, as in
# `make recover OWNER=you` or `make gate ARGS="--only IDN"`.

# The directory this Makefile lives in, so the targets work whatever directory you call make from.
ROOT := $(patsubst %/,%,$(dir $(realpath $(lastword $(MAKEFILE_LIST)))))

# Compose reads .env when it exists and the committed dummies otherwise, exactly as scripts/lib.sh
# does, so a target also works on a fresh checkout (OPS-R03).
ENV_FILE := $(if $(wildcard $(ROOT)/.env),$(ROOT)/.env,$(ROOT)/.env.example)

DC := docker compose --project-directory $(ROOT) --env-file $(ENV_FILE) -f $(ROOT)/docker-compose.yml
APP := $(DC) --profile app

# The values below are read from the same file Compose interpolates, so `make url`, `make health` and
# the psql helpers never disagree with the instance that is actually running.
PORT := $(or $(shell grep -E '^APP_PORT=' $(ENV_FILE) 2>/dev/null | tail -1 | cut -d= -f2),8080)
BASE_URL := $(or $(shell grep -E '^APP_BASE_URL=' $(ENV_FILE) 2>/dev/null | tail -1 | cut -d= -f2),http://localhost:8080)
PG_USER := $(or $(shell grep -E '^POSTGRES_USER=' $(ENV_FILE) 2>/dev/null | tail -1 | cut -d= -f2),spendle)
PG_DB := $(or $(shell grep -E '^POSTGRES_DB=' $(ENV_FILE) 2>/dev/null | tail -1 | cut -d= -f2),spendle)

.DEFAULT_GOAL := help

.PHONY: help env setup up up-build build rebuild migrate restart down down-v ps status logs logs-api \
	logs-worker health url open shell-api shell-worker psql job-runs migration-records backup \
	backups cp-backup recover restore restore-replace config test-db lint format format-check \
	typecheck frontend-check gate slice test-ops mocks

help: ## Show this help
	@echo "Spendle — the operations of docs/operations.md"
	@echo
	@awk 'BEGIN{FS=":.*##"} /^[a-zA-Z0-9_-]+:.*##/{printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo
	@echo 'Variables:  OWNER=<login-name>  DUMP=<path>  FILE=<path>  ARGS="<script args>"'
	@echo "Instance:   $(BASE_URL)"

# --- The instance: start, stop, rebuild (runbook section 1 and 2) ------------

# `sed -i.bak` rather than `sed -i` throughout: the backup suffix is the one form both GNU sed and
# the BSD sed on macOS accept, so `make env` and `make setup` work on every machine.
env: ## Create .env from .env.example, with fresh secrets, if it does not exist
	@if [ -f "$(ROOT)/.env" ]; then \
		echo ".env already exists; leaving it alone"; \
	else \
		cp "$(ROOT)/.env.example" "$(ROOT)/.env"; \
		if command -v openssl >/dev/null 2>&1; then \
			s=$$(openssl rand -base64 48 | tr -d '\n'); \
			k=$$(openssl rand -base64 32 | tr -d '\n'); \
			sed -i.bak "s|^SESSION_SECRET=.*|SESSION_SECRET=$$s|" "$(ROOT)/.env"; \
			sed -i.bak "s|^ENCRYPTION_KEY=.*|ENCRYPTION_KEY=$$k|" "$(ROOT)/.env"; \
			rm -f "$(ROOT)/.env.bak"; \
			echo "Created .env with freshly generated SESSION_SECRET and ENCRYPTION_KEY."; \
		else \
			echo "Created .env — replace SESSION_SECRET and ENCRYPTION_KEY before exposing it."; \
		fi; \
	fi

# `make setup` is the first-run path an installer follows: it creates .env through `env`, asks the
# two questions that have a useful default (the household's time zone and the port), then builds and
# starts. A port that moves takes `APP_BASE_URL` with it, because that is the address `make open`,
# `make url` and the links Spendle prints are built from.
setup: ## First run: create .env if needed, ask a couple of questions, then build and start
	@docker compose version >/dev/null 2>&1 || { \
		echo "Docker Compose is not available. See INSTALL.md for how to install Docker,"; \
		echo "then run 'make setup' again."; exit 1; }
	@if [ -f "$(ROOT)/.env" ]; then \
		echo ".env already exists; leaving it as it is (edit it by hand to change an answer)."; \
	else \
		$(MAKE) --no-print-directory env; \
		printf 'What time zone is your household in? [America/Chicago]: '; \
		read tz; \
		if [ -n "$$tz" ]; then \
			sed -i.bak "s|^DEFAULT_TIME_ZONE=.*|DEFAULT_TIME_ZONE=$$tz|" "$(ROOT)/.env"; \
			rm -f "$(ROOT)/.env.bak"; \
		fi; \
		printf 'Which port should Spendle open on this computer? [8080]: '; \
		read port; \
		if [ -n "$$port" ]; then \
			sed -i.bak -e "s|^APP_PORT=.*|APP_PORT=$$port|" \
				-e "s|^APP_BASE_URL=.*|APP_BASE_URL=http://localhost:$$port|" "$(ROOT)/.env"; \
			rm -f "$(ROOT)/.env.bak"; \
		fi; \
	fi
	@$(MAKE) --no-print-directory up-build
	@echo "Open that address in your browser and create the first account (the Owner)."

up: ## Start the whole instance: migrate, api, worker, web
	$(APP) up -d
	@echo "Up. The instance is at $(BASE_URL)"

up-build: ## Build the images, then start the instance
	$(APP) up -d --build
	@echo "Up. The instance is at $(BASE_URL)"

build: ## Build the instance's images without starting anything
	$(APP) build

rebuild: ## Pull base images, rebuild, migrate and start (the upgrade path)
	$(APP) build --pull
	$(APP) run --rm migrate
	$(APP) up -d
	@echo "Rebuilt and up. The instance is at $(BASE_URL)"

migrate: ## Run the migration step on its own
	$(APP) run --rm migrate

restart: ## Recreate the containers, picking up .env changes
	$(APP) down
	$(APP) up -d
	@echo "Restarted. The instance is at $(BASE_URL)"

down: ## Stop the instance and keep its data
	$(APP) down

down-v: ## Stop the instance and DELETE its data and backups volumes
	@printf 'This deletes the postgres-data and backups volumes. Type yes to continue: '; \
	read ans; case "$$ans" in y|Y|yes|YES) ;; *) echo aborted; exit 1;; esac; \
	$(APP) down -v

# --- Looking at it: containers, logs, health, shells -------------------------

ps: ## Show the instance's containers and their health
	$(APP) ps

status: ## Alias for ps
	@$(MAKE) --no-print-directory ps

logs: ## Follow the API and worker logs (runbook section 10)
	$(APP) logs -f --tail=200 api worker

logs-api: ## Follow the API log
	$(APP) logs -f --tail=200 api

logs-worker: ## Follow the worker log
	$(APP) logs -f --tail=200 worker

health: ## Show the instance's readiness and liveness
	@printf 'readiness  GET :$(PORT)/readyz  -> '; \
		curl -fsS "http://localhost:$(PORT)/readyz" || printf '(not ready)'; echo
	@printf 'liveness   GET :$(PORT)/healthz -> '; \
		curl -fsS "http://localhost:$(PORT)/healthz" || printf '(not live)'; echo

url: ## Print the address the household uses
	@echo "$(BASE_URL)"

open: ## Open the instance in a browser
	@xdg-open "$(BASE_URL)" >/dev/null 2>&1 || open "$(BASE_URL)" >/dev/null 2>&1 \
		|| echo "Open $(BASE_URL) in a browser."

shell-api: ## Open a shell inside the API container
	$(APP) exec api sh

shell-worker: ## Open a shell inside the worker container
	$(APP) exec worker sh

psql: ## Open psql on the development database
	$(APP) exec postgres psql -U $(PG_USER) -d $(PG_DB)

# --- What ran, and what the schema is at (runbook sections 2 and 3) ----------

job-runs: ## Show the most recent worker job runs
	$(APP) exec postgres psql -U $(PG_USER) -d $(PG_DB) -c \
		'SELECT job, started_at, finished_at, failure FROM job_runs ORDER BY started_at DESC LIMIT 20'

migration-records: ## Show when each migration was applied
	$(APP) exec postgres psql -U $(PG_USER) -d $(PG_DB) -c \
		'SELECT revision, applied_at FROM migration_records ORDER BY applied_at'


# --- Backups and restore (runbook sections 4 and 5) --------------------------

backup: ## Take a backup now, into the backups volume
	$(APP) exec worker spendle backup

backups: ## List the backups in the volume
	$(APP) exec worker ls -l /backups

cp-backup: ## Copy a backup out of the container: make cp-backup FILE=/backups/<name>.dump
	@test -n "$(FILE)" || { echo 'usage: make cp-backup FILE=/backups/<name>.dump'; exit 2; }
	$(APP) cp worker:$(FILE) .

recover: ## Print a 1-hour reset link for an Owner: make recover OWNER=<login>
	@test -n "$(OWNER)" || { echo 'usage: make recover OWNER=<login-name>'; exit 2; }
	$(APP) exec api spendle recover $(OWNER)

restore: ## Restore a backup: make restore DUMP=/backups/<name>.dump
	@test -n "$(DUMP)" || { echo 'usage: make restore DUMP=/backups/<name>.dump'; exit 2; }
	$(APP) run --rm migrate spendle restore $(DUMP)

restore-replace: ## Restore over existing data: make restore-replace DUMP=/backups/<name>.dump
	@test -n "$(DUMP)" || { echo 'usage: make restore-replace DUMP=/backups/<name>.dump'; exit 2; }
	$(APP) run --rm migrate spendle restore $(DUMP) --replace

# --- Development: the scripts in scripts/ (PLAN.md section 5) ----------------
# The long jobs (the gate, the slice gate, the operations tests) are started once through the
# watcher, which writes /tmp/Spendle/<name>.log and <name>.status, and awaited with
# scripts/await-run.sh — the rule of the repository, so every run leaves its verdict behind.

config: ## Validate the Compose configuration
	$(DC) config -q && echo 'compose config ok'

test-db: ## Start the throwaway test database
	$(DC) up -d --wait postgres-test

lint: ## Lint the backend with ruff
	$(ROOT)/scripts/tool.sh backend uv run ruff check .

format: ## Format the backend with ruff (writes changes)
	$(ROOT)/scripts/tool.sh backend uv run ruff format .

format-check: ## Check backend formatting without writing
	$(ROOT)/scripts/tool.sh backend uv run ruff format --check .

typecheck: ## Type-check the backend with mypy --strict
	$(ROOT)/scripts/tool.sh backend uv run mypy --strict src tests migrations

frontend-check: ## Type-check the frontend
	$(ROOT)/scripts/tool.sh frontend pnpm tsc --noEmit

gate: ## Run the full phase gate through the watcher: make gate ARGS="--only IDN"
	@rm -f /tmp/Spendle/gate.status
	@setsid nohup $(ROOT)/scripts/watched-run.sh gate -- $(ROOT)/scripts/check.sh $(ARGS) >/dev/null 2>&1 &
	@$(ROOT)/scripts/await-run.sh gate

slice: ## Run the slice gate through the watcher: make slice ARGS="backend/tests/..."
	@test -n "$(ARGS)" || { echo 'usage: make slice ARGS="backend/tests/unit/test_x.py ..."'; exit 2; }
	@rm -f /tmp/Spendle/slice.status
	@setsid nohup $(ROOT)/scripts/watched-run.sh slice -- $(ROOT)/scripts/check-slice.sh $(ARGS) >/dev/null 2>&1 &
	@$(ROOT)/scripts/await-run.sh slice

test-ops: ## Run the operations tests through the watcher (drives a real stack)
	@rm -f /tmp/Spendle/test-ops.status
	@setsid nohup $(ROOT)/scripts/watched-run.sh test-ops -- $(ROOT)/scripts/test-ops.sh >/dev/null 2>&1 &
	@$(ROOT)/scripts/await-run.sh test-ops

mocks: ## Render mock pages to PNG: make mocks ARGS="docs/mocks/phase-XX-name"
	@test -n "$(ARGS)" || { echo 'usage: make mocks ARGS="docs/mocks/phase-XX-name"'; exit 2; }
	$(ROOT)/scripts/render-mocks.sh $(ARGS)

