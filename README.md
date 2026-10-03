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
├── db/              # Workspace repository: sessions, chat messages, versions (memory / Postgres)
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
| Secrets | `backend/.env` (see `.env.example`) | `GROQ_API_KEY=...` |
| App config | `app/config.py` defaults | `LLMSettings.provider = "groq"` |
| Per-environment override | env var `GROUP__FIELD` | `COMPILER__BACKEND=remote` |

## Run & test

```bash
python -m venv venv && ./venv/Scripts/pip install -r requirements-dev.txt
./venv/Scripts/python -m uvicorn app.main:app --reload
./venv/Scripts/python -m pytest -v
# real PDF compilation against the latex-compiler service (skipped if unreachable)
LATEX_SERVICE_URL=http://localhost:8080 ./venv/Scripts/python -m pytest -m integration
# PostgreSQL repository + checkpoint-survival tests
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/sankalan ./venv/Scripts/python -m pytest tests/db tests/agent
./venv/Scripts/python -m pyflakes app tests
```

> The PostgreSQL checkpointer uses psycopg's async driver, which needs a selector event
> loop on Windows; run it in Docker (Linux) or keep `agent.checkpointer = "memory"` locally.
