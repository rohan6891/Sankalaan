# paper-orchestra (selected components)

Upstream: https://github.com/google-research/paper-orchestra — commit `d9bae99`
Licence: Apache-2.0 ([`LICENSE`](LICENSE)), Copyright 2026 Google LLC.

PaperOrchestra is a multi-agent system that **writes** papers from ideas and experiment logs.
Sankalan processes the author's **own** paper, so only the parts that fit Sankalan's review,
revision, citation and formatting stages were taken. Everything else was left out.

## Rules for using these files

- **Staging only.** Nothing in Sankalan imports from `third_party/`. When a phase starts, the
  relevant code or prompt is **ported** into its `backend/` module, adapted to Sankalan's
  interfaces (`AbstractLLMProvider`, Pydantic outputs, injected settings).
- **Keep attribution.** Ported files keep the Google copyright header and add a line saying they
  were modified for Sankalan (Apache-2.0 §4(b)). List them in the root `THIRD_PARTY_NOTICES.md`.
- Files are verbatim from `d9bae99` except where marked **modified** below.

## What was taken, and where it goes

| File | What to take | Destination | Phase |
|---|---|---|---|
| `autoraters/agent_review.py` | Reviewer persona + score rubric (1–10 Overall with anchored descriptions; Soundness / Presentation / Contribution / Originality / Quality / Clarity / Significance 1–4; Confidence), review JSON schema, ensemble of reviews → **meta-review** aggregation | `backend/app/review/` (rubric, reviewer, synthesizer) | 4 — LLM Council |
| `methods/agents/content_refinement_agent.py` | **Accept/revert rule** (`run()`, ~L336–420): keep a revision only if Overall rises; if equal, only if sub-score gains ≥ losses; otherwise revert and stop. Also the **visual formatting review** prompt in `_get_formatting_review` (per-figure/table status + other layout issues as JSON) | `backend/app/revision/acceptance.py`; `backend/app/validation/checks/visual.py` | 5; 7 |
| `methods/prompts/content_refinement_agent.py` | Revision guardrails: verify every number against the source of truth, ignore requests for new experiments, preserve listed strengths, cite only known keys, keep LaTeX compilable, JSON worklog of actions | `backend/app/revision/` prompts | 5 |
| `methods/prompts/format_agent.py` | Layout rules to turn into **deterministic checks**: figure near/before first reference, no figure after Conclusion, column-width sizing, no fixed height+width | `backend/app/validation/checks/layout.py` | 7 |
| `utils/scholar_utils.py` (**modified**: no longer prints the API key) | `s2_title_search`: title → Semantic Scholar with fuzzy match + year hint + date cutoff | `backend/app/citations/resolver.py`; similarity-service reference-list resolution | 5; 1 (M2) |
| `methods/agents/literature_review_agent.py` | Only `_generate_key`, `_generate_bibtex`, `_generate_citation_map`, `_normalize_title`, `_is_paper_allowed` | `backend/app/citations/bibtex.py` | 5 |
| `utils/pdf_utils.py` | `pdf_to_grid_images` (2×2 page grids for a vision model), `load_paper` (PyMuPDF → pypdf fallback), reference-section extraction prompt | `validation/checks/visual.py`; similarity-service `sources/` | 7; 1 (M2) |
| `utils/content_parsing_utils.py` | Prompt: messy citation string → clean title (hyphen and merged-word rules) | similarity-service `sources/` (reference-list resolution) | 1 (M2) |
| `autoraters/sxs_paper_quality.py` | Side-by-side comparison of two papers (text + page images) | `evals/runners/` — show V1 vs final improvement | 4/5 evals |
| `templates/cvpr2025/`, `templates/iclr2025/` | Class/style/bst files, LaTeX templates, `guidelines.md` | `backend/app/journals/profiles/` (+ Jinja templates), `latex-compiler/texmf/`; guidelines as requirement-parser test inputs | 3 |

### Known problems to fix when porting

- `s2_title_search`: swallows every exception, 5 s timeout, no retry on HTTP 429, prints instead of logging.
- `_generate_bibtex`: does not escape LaTeX special characters (`& % $ # _ { }`) in titles/venues; defaults a missing year to 2024.
- Refinement/format agents send the **whole LaTeX** to the LLM and take back a rewritten file — do **not** port that part. Sankalan edits one addressed part at a time (`backend/app/agent/content_ops.py`) and verifies nothing else changed.
- The review code calls Gemini directly; port through `AbstractLLMProvider` with Pydantic validation.
- Check each `.sty`/`.bst` file's own licence before shipping it in the compiler image.

## What was left out, and why

| Upstream | Reason |
|---|---|
| `methods/agents/outline_agent.py`, `section_writing_agent.py`, `plotting_agent.py`, literature-review *writing* parts, `methods/paper_writer*.py`, `paper_writing_cli.*` | Generate papers from scratch — a different product; raises academic-integrity issues |
| `utils/paper_banana_utils.py` | Diagram generation for generated papers |
| `utils/gemini_utils.py`, `openai_utils.py`, `llm_backend_utils.py`, `common_utils.py` | Sankalan already has a provider abstraction |
| `utils/prompt_utils.py` | "No-leakage" prompt for writing papers from provided materials only |
| `compile_latex` in `pdf_utils.py` | Sankalan has the `latex-compiler` service |
| `autoraters/citation_f1.py`, `lit_review_quality.py`, `sxs_lit_review_quality.py` | Evaluate generated literature reviews / reference lists — not needed now |
| `frontend/` | Gradio demo of the writing pipeline |
