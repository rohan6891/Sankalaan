# Sankalan 2.0 — Formatting Agent (backend)

> Agents reason. Tools execute. The workflow coordinates.

## Layout

```
app/
├── config.py        # ALL configuration (secrets ← .env, app config ← defaults here)
├── container.py     # Composition root — the only place implementations are chosen
├── main.py          # FastAPI app factory: create_app(settings)
├── llm/             # Shared, model-agnostic LLM access (used by every agent)
│   ├── base.py      #   AbstractLLMProvider (interface)
│   ├── providers.py #   Groq / OpenAI / Anthropic / Gemini adapters
│   └── factory.py   #   registry + build_llm_provider(settings)
├── journals/        # Journal requirements — layered, data-driven profiles
│   ├── profiles/    #   *.yaml layers: base → publisher → journal (see its README)
│   ├── models.py    #   JournalRequirements (resolved contract), JournalProfile (layer)
│   ├── repository.py#   JournalProfileRepository port + YAML implementation
│   ├── resolver.py  #   merges layers (+ article type + user overrides)
│   └── catalog.py   #   facade: list journals (selector) / resolve requirements
├── documents/       # Document processing: upload → structured Manuscript (content never rewritten)
│   ├── extraction/  #   one extractor per format (txt, md, tex, docx, pdf) + registry
│   ├── structuring/ #   section detectors (rules / LLM anchors / auto) + assembler
│   └── processor.py #   facade: process_file / process_text → StructuredDocument
├── formatting/      # Formatting TOOLS (deterministic, no LLM)
│   ├── rendering/   #   Manuscript + JournalRequirements → LaTeX (Jinja templates per class)
│   ├── compilation/ #   LaTeX → PDF + structured diagnostics (local TeX / Docker service)
│   └── conversion/  #   LaTeX → DOCX (pandoc)
├── validation/      # Formatting VALIDATION (deterministic checks → ValidationReport)
│   ├── checks/      #   one module per category: build, layout, structure, front_matter,
│   │                #   limits, citations, statements, content (+ registry in __init__)
│   ├── pdf_facts.py #   measures the compiled PDF once (pages, size, font, columns, text)
│   └── validator.py #   runs checks by scope (text/layout → impact analysis), config policy
├── agent/           # Formatting Agent — LangGraph workflow (reasoning)
│   ├── graph.py     #   interpret → build → validate → plan_remedies ⇄ ask (interrupt) → finalize
│   ├── remedies.py  #   failed check → question for the user → answer applied to the manuscript
│   ├── instructions.py # free-text instructions → allow-listed layout settings (conflicts are asked)
│   ├── assistant.py #   content edits ONLY with consent (e.g. shorten abstract)
│   └── factory.py   #   agent + checkpointer (memory / PostgreSQL: paused runs survive restarts)
├── versions/        # Immutable document versions: files → storage, metadata → repository
├── services/        # Workspace use cases (workspace.py groups them):
│                    #   sessions · intake (upload → V1) · runs (agent) · versions (read/export/recompile)
│                    #   runs execute as background tasks → run_events.py (per-session event broker)
├── storage/         # Artifact storage (local / MinIO) — never exposed as raw URLs
├── db/              # Workspace repository: sessions, chat messages, versions
│   ├── base.py      #   WorkspaceRepository port; models.py = Pydantic records; memory.py = tests
│   ├── sql/         #   PostgreSQL via SQLAlchemy: tables.py, repository.py, engine.py, schema.py
│   └── migrate.py   #   python -m app.db.migrate — bring the database to the latest schema
└── api/             # HTTP + WebSocket adapters (thin; no wiring, no globals)
    ├── routers/     #   one module per resource (see "API" below)
    └── errors.py    #   domain exceptions → {"detail", "error"} + HTTP status
tests/               # pytest suite, mirrors app/ (fixtures/ + samples.py: papers, stubs.py: fakes)
```

## API

All REST routes are under `/api` (interactive docs: `/docs`). Errors from the domain
always look like `{"detail": "<message>", "error": "<code>"}` (e.g. `session_not_found`).

| Area | Endpoints |
|---|---|
| System | `GET /system` — LLM, upload formats, which journal classes the compiler can build |
| Journals | `GET /journals`, `GET /journals/{id}`, `GET\|POST /journals/{id}/requirements` |
| Sessions | `POST\|GET /sessions`, `GET\|PATCH\|DELETE /sessions/{id}`, `GET /sessions/{id}/messages`, `GET /sessions/{id}/questions` |
| Paper & runs | `POST /sessions/{id}/document` (file or text → V1), `POST /sessions/{id}/runs`, `POST /sessions/{id}/answers` — each returns the step's events once the agent asks or finishes; `409 run_in_progress` while a run is active |
| Versions | `GET\|POST /sessions/{id}/versions` (POST = recompile edited LaTeX; its content is read back from the LaTeX, so checks see the edits), `GET /sessions/{id}/versions/{vid}`, `…/files/{pdf\|tex\|source\|manuscript\|report}?download=`, `…/docx`, `…/report`, `…/manuscript` |
| Tools (stateless) | `POST /documents/structure`, `POST /latex/render\|compile\|docx`, `GET /validation/checks`, `POST /validation/validate` |
| Live runs | WebSocket `/ws/agent/{session_id}` — send `{"command": "run" \| "answer", ...}`, receive `status/warning/questions/version/done/error` events |

**Runs never depend on a client.** `start`/`answer` validate the request, then the
agent runs in a background task that publishes to the session's event broker. A
socket only forwards events: if it drops (reload, closed tab) the run continues,
and a client that (re)connects first receives the run's events so far. Deleting a
session stops its run; shutdown and restarts mark unfinished runs as interrupted.

## Design rules

- **Depend on interfaces.** Agents and services receive `AbstractLLMProvider`,
  `BaseArtifactStorage`, `BaseDatabaseRepository`, … — never concrete classes.
- **One composition root.** `Container.build(settings)` wires everything. The API
  reads it from `app.state.container`; an orchestrator or test can build its own
  without FastAPI.
- **Extend by registration.** New LLM provider / storage / DB / compiler backend =
  implement the interface + add one entry to that package's `factory.py`.
  New journal = add one YAML layer under `journals/profiles/` (no code).
  New upload format = implement `DocumentExtractor` + add it to `extraction/registry.py`.
  New journal class = add a template extending `_base.tex.j2` + reference it (and its
  `engine`) from a profile.
  New validation rule = subclass `FormattingCheck` + list it in `validation/checks/__init__.py`.
- **LLMs locate, code slices.** Where an LLM helps (e.g. finding sections in messy
  text) it returns verbatim anchors only; deterministic code cuts the source text,
  so the author's content is never paraphrased or lost.
- **No hard-coded values.** Configuration lives in `app/config.py`; secrets in `.env`.

## Configuration

| Kind | Where | Example |
|---|---|---|
| Secrets | `backend/.env` (see `.env.example`) | `GROQ_API_KEY=...`, `DATABASE_URL=...`, `MINIO_ACCESS_KEY=...` |
| App config | `app/config.py` defaults | `LLMSettings.provider = "groq"` |
| Per-environment override | env var `GROUP__FIELD` | `STORAGE__MINIO_ENDPOINT=minio:9000` |

The defaults are the integrated stack: **PostgreSQL** (sessions, versions, paused
runs), **MinIO** (every stored file — private buckets, created at startup) and the
**latex-compiler** service. `docker compose up -d postgres minio latex-compiler`
(from the repository root) provides them. For a throwaway run without services:
`DATABASE__BACKEND=memory STORAGE__BACKEND=local AGENT__CHECKPOINTER=memory`.

## Run & test

```bash
uv sync                                     # venv from uv.lock (Python 3.13, dev tools included)
# Windows: psycopg's async driver (PostgreSQL checkpointer) needs a selector event loop
uv run python -m uvicorn app.main:app --reload --loop asyncio:SelectorEventLoop
uv run python -m pytest -v                  # unit tests: in-process backends, no services needed
# integration tests against the compose services (each group skipped when its variable is unset;
# use 127.0.0.1 — compose publishes ports on IPv4 loopback only, and "localhost" may try IPv6 first)
export LATEX_SERVICE_URL=http://127.0.0.1:8080
export TEST_DATABASE_URL=postgresql://<user>:<password>@127.0.0.1:5432/sankalan
export TEST_MINIO_ENDPOINT=127.0.0.1:9000 TEST_MINIO_ACCESS_KEY=<user> TEST_MINIO_SECRET_KEY=<password>
uv run python -m pytest
uv run ruff check .                         # lint (rules in the repo-root ruff.toml)
uv run python -m app.db.migrate             # apply migrations (DATABASE_URL from .env)
uv run python -m alembic revision --autogenerate -m "add users"   # after changing app/db/sql/tables.py
uv run python -m alembic check              # models vs migrations
```

From the repository root, `make test`, `make test-integration` and `make lint` do the same.
Add or change a dependency in `pyproject.toml`, then run `make lock` (rewrites `uv.lock` and the
generated `requirements.txt` that the Docker image installs).
