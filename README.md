# Sankalan 2.0

> Agents reason. Tools execute. The workflow coordinates.

Sankalan takes a research paper plus journal and user requirements and runs it through a
stateful, human-in-the-loop workflow: requirements & conflict resolution → plagiarism /
novelty analysis → LLM-council review → targeted revision → optional humanisation →
journal formatting → final validation → human approval. Every meaningful change creates an
immutable version, and every validation result belongs to the exact version it checked.

**Architecture in brief:** a modular monolith built to be split into services later. Each
bounded context (documents, journals, formatting, similarity, review, revision, workflow, …) sits
behind ports & adapters, implementations are chosen in one composition root, and contexts talk
through application services or a message-bus port (in-process today, RabbitMQ when scaling
needs it). Heavy dependencies already run as separate services (`latex-compiler`,
`similarity-service`).

---

## Folder structure

Status: ✅ in the repo · 🚧 planned (created when its phase starts) · 🔒 local only (git-ignored, never pushed)

Folders are created **as the implementation reaches them**, not up front. When the structure
changes, update this tree in the same commit (see [Conventions](#conventions)).

```
sankalan/
├── README.md                          ✅ this file — keep the tree current
├── .gitignore  .gitattributes         ✅
├── .claude/launch.json                ✅ dev-server preview config
├── docker-compose.yml                 ✅ Postgres, MinIO, compiler, backend, UI
├── .env.example                       ✅ infrastructure secrets template
├── Makefile                           🚧 Phase 0 — dev / test / lint / migrate shortcuts
├── THIRD_PARTY_NOTICES.md             ✅ attribution for vendored code
├── .github/workflows/                 🚧 Phase 0 — ci.yml, evals.yml
│
├── DEVELOPMENT_PLAN.md                🔒 module-by-module build plan
├── docs/
│   ├── architecture/                  🔒 architecture PDF
│   ├── IMPLEMENTATION_PLAN.md         🔒 phases, corrected flow, HITL points
│   ├── PLAGIARISM_CHECKER_PLAN.md     🔒 similarity-service status & plan
│   ├── ENGINEERING_GUIDELINES.md      🔒 LLD rules every module follows
│   ├── adr/                           🔒 architecture decision records
│   └── runbook.md                     🚧 Phase 9 — operations guide (pushed)
│
├── libs/contracts/                    🚧 Phase 1/2 — versioned shared schemas: service DTOs + MessageBus commands/events
│
├── backend/                           ✅ from FormatingAgent/backend (with git history) — core API + workflow
│   ├── alembic/                       🚧 Phase 0 — migrations (replace CREATE TABLE IF NOT EXISTS)
│   ├── app/
│   │   ├── main.py config.py container.py        ✅
│   │   ├── api/routers/               ✅ (+ auth, workflow, decisions, reports 🚧)
│   │   ├── agent/                     ✅ Formatting Agent (LangGraph) — embedded as a workflow subgraph
│   │   ├── documents/ formatting/ journals/ versions/ storage/ llm/ db/ validation/ services/   ✅
│   │   ├── auth/                      🚧 Phase 0 — users, tokens, owner checks
│   │   ├── workflow/                  🚧 Phase 2 — parent graph, state, routing, nodes/
│   │   ├── messaging/                 🚧 Phase 2 — MessageBus port + in-process adapter (RabbitMQ adapter later)
│   │   ├── decisions/                 🚧 Phase 2 — generic human-in-the-loop decisions + audit trail
│   │   ├── context/  knowledge/       🚧 Phase 2 — context builder, chunking + pgvector retrieval
│   │   ├── requirements/              🚧 Phase 3 — guideline parser + conflict detector
│   │   ├── review/                    🚧 Phase 4 — LLM Council (rubric, reviewers, cross-review, synthesis)
│   │   ├── revision/                  🚧 Phase 5 — planner, applier, accept/revert rule
│   │   ├── citations/                 🚧 Phase 5 — title → Semantic Scholar → BibTeX
│   │   ├── humanisation/              🚧 Phase 6 — de-tex / re-tex, rewrite, quality checks
│   │   ├── similarity/                🚧 Phase 2 — client for similarity-service
│   │   └── observability/             🚧 Phase 0 — structured logs, LLM tracing, cost
│   └── tests/                         ✅ mirrors app/ (259 tests)
│
├── similarity-service/                ✅ from PlagiarismChecker (imported as-is, then refactored in Phase 1)
│   ├── backend/                       ✅ today: FastAPI + Celery + SPECTER2 novelty engine (+ M0 fixes, tests)
│   └── frontend/                      ✅ today: standalone Next.js UI (components move to frontend/ in Phase 8)
│   # Phase 1 target: app/{api,segment,sources,fulltext,lexical,semantic,novelty}, tests/, Dockerfile
│
├── latex-compiler/                    ✅ from FormatingAgent — TeX Live + pandoc service
│
├── frontend/                          ✅ from FormatingAgent/frontend (with git history) — Next.js workspace UI
│   ├── src/features/                  ✅ sessions, chat, document, journals, workspace
│   │   └── workflow/ decisions/ similarity/ review/ revision/ versions/   🚧 Phase 8
│   └── e2e/                           🚧 Phase 8 — Playwright
│
├── third_party/
│   └── paper-orchestra/               ✅ selected Google Research PaperOrchestra components (Apache-2.0),
│                                         staged here until each is adapted into backend/ (see its README)
│
├── evals/                             🚧 Phase 1/4/5 — datasets (papers, seeded plagiarism), runners, results
└── infra/                             🚧 Phase 9 — production compose, reverse proxy, backups (RabbitMQ when services split)
```

### Where each part came from

| Source | Destination | How |
|---|---|---|
| `FormatingAgent/backend` (8 commits) | `backend/` | `git subtree add` — history preserved; its uncommitted work carried over in a separate commit |
| `FormatingAgent/frontend` | `frontend/` | `git subtree add` — history preserved; uncommitted work carried over separately |
| `FormatingAgent` root (`fef792d`) | `latex-compiler/`, `docker-compose.yml`, `.env.example` | copied from that commit |
| `PlagiarismChecker` (no git history) | `similarity-service/` | original code first, then the M0 fixes and tests as separate commits |
| `paper-orchestra` (`d9bae99`) | `third_party/paper-orchestra/` | selected files only — see its README |
| broken `Sankalan/.git` (one orphaned commit) | tag `archive/prototype-2026-07-26` | kept for reference |

---

## Run

```bash
cp .env.example .env                  # infrastructure secrets (Postgres, MinIO)
cp backend/.env.example backend/.env  # LLM API keys
docker compose up -d --build
```

### Environment variables

Every component has a committed `.env.example` listing **all** variables it reads. Copy it to
the git-ignored file in the second column and fill in the secrets.

| Template | Copy to | Needed for | Must fill in |
|---|---|---|---|
| [`.env.example`](.env.example) | `.env` | docker compose (Postgres, MinIO, host ports) | `POSTGRES_PASSWORD`, `MINIO_ROOT_PASSWORD` (change ports if 3000/5432 are taken) |
| [`backend/.env.example`](backend/.env.example) | `backend/.env` | core API (required file for compose) | the key of the active LLM provider (default Groq: `GROQ_API_KEY`); `DATABASE_URL` / `MINIO_*` only when running on the host |
| [`frontend/.env.example`](frontend/.env.example) | `frontend/.env.local` | UI dev server | nothing (defaults to `http://127.0.0.1:8000`) |
| [`similarity-service/backend/.env.example`](similarity-service/backend/.env.example) | `similarity-service/backend/.env` | plagiarism / novelty engine | `GROQ_API_KEY`; `SEMANTIC_SCHOLAR_API_KEY` recommended |
| [`similarity-service/frontend/.env.example`](similarity-service/frontend/.env.example) | `similarity-service/frontend/.env.local` | standalone similarity UI | nothing |
| [`latex-compiler/.env.example`](latex-compiler/.env.example) | `latex-compiler/.env` | compiler container (optional) | nothing |

Semantic Scholar pacing (`similarity-service`): `SEMANTIC_SCHOLAR_REQUEST_DELAY_SECONDS`
(default `1.1` — minimum gap between any two requests; a key allows 1 request/second),
`SEMANTIC_SCHOLAR_MAX_RETRIES` and `SEMANTIC_SCHOLAR_RETRY_BACKOFF_SECONDS` (HTTP 429 handling).

Backend application settings live in `backend/app/config.py`; override any of them per
environment with `GROUP__FIELD` (e.g. `LLM__PROVIDER=openai`). Test-only variables
(`TEST_DATABASE_URL`, `TEST_MINIO_*`, `LATEX_SERVICE_URL`, `RUN_MODEL_TESTS`) are set in the shell
— see [Tests](#tests).

UI → http://localhost:3000 · API docs → http://localhost:8000/docs · MinIO console → http://localhost:9001
(log in with `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD`). Services start in dependency order and
all host ports bind to `127.0.0.1`. The compose project name is still `formatingagent`, so the
existing Postgres/MinIO volumes are reused.

Component-level instructions: [`backend/README.md`](backend/README.md),
[`similarity-service/README.md`](similarity-service/README.md).

### Develop one part on the host

```bash
docker compose up -d postgres minio latex-compiler   # infrastructure only
cd backend && uvicorn app.main:app --reload --loop asyncio:SelectorEventLoop   # http://localhost:8000
cd frontend && npm run dev                                                     # http://localhost:3000
```

Use `127.0.0.1`, not `localhost`, for service URLs: compose publishes on IPv4 loopback only, and
browsers may try HTTPS on host names. On Windows the PostgreSQL checkpointer needs the selector
event loop shown above.

> **Windows note:** if Windows Application Control blocks PyTorch DLLs, run the
> similarity-service (and its model tests) in Docker or WSL.

### Where data lives

| Data | Store |
|---|---|
| Every file: original uploads (V1), each version's `.tex`, PDF, structured content, validation report | **MinIO** — buckets `papers` and `outputs`, key `sessions/{id}/v{n}/…` (private; served only through the API) |
| Sessions, chat messages, version metadata | **PostgreSQL** |
| Agent runs paused for the user's answers | **PostgreSQL** (LangGraph checkpointer) — survive restarts |

**Rotating credentials:** Postgres reads `POSTGRES_PASSWORD` only when its volume is first
created. To change it later run
`docker compose exec postgres psql -U <user> -c "ALTER USER <user> PASSWORD '<new>'"`, then update
`.env` (and `backend/.env`). MinIO reads its root credentials from `.env` on every start.

## Tests

```bash
cd backend && pytest                              # unit tests; integration tests skip without services
cd similarity-service/backend && pytest           # unit tests; RUN_MODEL_TESTS=1 for the real SPECTER2 check
```

Integration tests run against the compose services when these are set (each group skips
otherwise):

```bash
export LATEX_SERVICE_URL=http://127.0.0.1:8080
export TEST_DATABASE_URL=postgresql://<user>:<password>@127.0.0.1:5432/sankalan
export TEST_MINIO_ENDPOINT=127.0.0.1:9000 TEST_MINIO_ACCESS_KEY=<user> TEST_MINIO_SECRET_KEY=<password>
```

The pre-migration codebases are kept locally in `old repos/` (git-ignored, not part of the repo).

---

## Conventions

**Commits** follow [Conventional Commits](https://www.conventionalcommits.org/):
`type(scope): summary`, where `type` ∈ `feat fix test docs chore refactor build ci` and
`scope` is the top-level folder (`backend`, `frontend`, `similarity-service`, `latex-compiler`,
`third-party`, `docs`, `repo`). One logical change per commit; the body says *why* and lists
what changed. This log is the project's progress record.

**Code structure & design:** bounded contexts with ports & adapters, imports only through a
context's public `__init__.py`, one composition root (`container.py`), extend by registration,
versioned contracts for anything crossing a boundary, idempotent message handlers, no hard-coded
config, pinned dependencies.

**Structure changes:** any commit that adds, moves or removes a top-level or `app/` folder also
updates the tree above (status marker included).

**Secrets** never go in the repo: `.env` files are git-ignored; only `.env.example` templates
are committed.
