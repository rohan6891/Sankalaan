# Sankalan — one command per task. Same commands locally and in CI.
#
# Needs: GNU make, uv, Node (see .nvmrc), Docker. Recipes use only uv / npm / docker,
# so they run under sh (Linux, macOS, WSL, Git Bash) and cmd.exe alike.

PY_SERVICES := backend similarity-service/backend latex-compiler   # each has pyproject.toml + uv.lock
PY_VENVS    := backend similarity-service/backend                  # local venvs (the compiler runs in Docker only)
UIS         := frontend

# Infrastructure settings for integration tests come from the root .env (git-ignored).
-include .env
POSTGRES_PORT ?= 5432
MINIO_PORT    ?= 9000
COMPILER_PORT ?= 8080
# The compose Postgres as seen from the host (credentials from .env, never printed)
HOST_DATABASE_URL = postgresql://$(POSTGRES_USER):$(POSTGRES_PASSWORD)@127.0.0.1:$(POSTGRES_PORT)/$(POSTGRES_DB)

.DEFAULT_GOAL := help
.PHONY: help install lock lint typecheck test test-integration check migrate migrate-host migration db-check dev build down ps logs

help:
	@echo Sankalan tasks:
	@echo - make install: create or refresh every venv and node_modules from the lock files
	@echo - make lock: re-resolve dependencies, writing uv.lock and the generated requirements.txt
	@echo - make lint: ruff on every Python service, eslint on the UI
	@echo - make typecheck: TypeScript check of the UI
	@echo - make test: unit tests of every Python service, no services needed
	@echo - make test-integration: backend tests against the running stack, run make dev first
	@echo - make check: lint, typecheck and test
	@echo - make migrate: apply database migrations, also runs automatically on make dev
	@echo - make migration name="what changed": generate a migration from the table models
	@echo - make db-check: fail if the table models and the migrations disagree
	@echo - make dev: start the docker compose stack, building images only if missing
	@echo - make build: rebuild the application images, not the large latex-compiler
	@echo - make down, make ps, make logs: stop, list or follow the stack

# ── Dependencies ──────────────────────────────────────────────────────────
install:
	$(foreach s,$(PY_VENVS),uv --directory $(s) sync --frozen &&) echo Python environments ready
	$(foreach u,$(UIS),npm --prefix $(u) ci &&) echo Node modules ready

lock:
	$(foreach s,$(PY_SERVICES),uv --directory $(s) lock && uv --directory $(s) export --frozen --no-dev --no-hashes --no-emit-project --quiet -o requirements.txt &&) echo Locks and requirements.txt updated

# ── Quality ───────────────────────────────────────────────────────────────
lint:
	uv --directory backend run --frozen ruff check . ../similarity-service/backend ../latex-compiler
	$(foreach u,$(UIS),npm --prefix $(u) run lint &&) echo UI lint passed

typecheck:
	$(foreach u,$(UIS),npm --prefix $(u) exec -- tsc --noEmit -p $(u) &&) echo Type check passed

test:
	$(foreach s,$(PY_VENVS),uv --directory $(s) run --frozen python -m pytest -q &&) echo Unit tests passed

test-integration: export LATEX_SERVICE_URL = http://127.0.0.1:$(COMPILER_PORT)
test-integration: export TEST_DATABASE_URL = postgresql://$(POSTGRES_USER):$(POSTGRES_PASSWORD)@127.0.0.1:$(POSTGRES_PORT)/$(POSTGRES_DB)
test-integration: export TEST_MINIO_ENDPOINT = 127.0.0.1:$(MINIO_PORT)
test-integration: export TEST_MINIO_ACCESS_KEY = $(MINIO_ROOT_USER)
test-integration: export TEST_MINIO_SECRET_KEY = $(MINIO_ROOT_PASSWORD)
test-integration: migrate-host
	uv --directory backend run --frozen python -m pytest -q -rs

check: lint typecheck test

# ── Database migrations (Alembic) ─────────────────────────────────────────
migrate:
	docker compose run --rm migrate

migrate-host: export DATABASE_URL = $(HOST_DATABASE_URL)
migrate-host:
	uv --directory backend run --frozen python -m app.db.migrate

migration: export DATABASE_URL = $(HOST_DATABASE_URL)
migration:
	$(if $(name),,$(error Usage: make migration name="what changed"))
	uv --directory backend run --frozen python -m alembic revision --autogenerate -m "$(name)"

db-check: export DATABASE_URL = $(HOST_DATABASE_URL)
db-check: migrate-host
	uv --directory backend run --frozen python -m alembic check

# ── Docker stack ──────────────────────────────────────────────────────────
dev:
	docker compose up -d

build:
	docker compose build backend migrate frontend similarity-api similarity-worker

down:
	docker compose down

ps:
	docker compose ps

logs:
	docker compose logs -f
