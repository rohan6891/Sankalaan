# 🔬 Academic Semantic Plagiarism & Claim-Checking Engine

![Status](https://img.shields.io/badge/Status-Active-success)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Next.js](https://img.shields.io/badge/Next.js-16%2B-black)
![License](https://img.shields.io/badge/License-MIT-green)

A cutting-edge, dual-tier semantic analysis engine designed to detect academic plagiarism beyond simple string matching. By leveraging **SPECTER2 embeddings**, **Groq AI (Llama 3)**, and **Semantic Scholar's academic graph**, this tool analyzes the foundational claims and abstract overlap of research papers to flag conceptual plagiarism and lack of novelty.

---

## 🌟 The Core Problem
Traditional academic plagiarism checkers (like Turnitin or iThenticate) rely heavily on **Lexical Matching** (string matching, n-grams, or fingerprinting). While they are incredibly good at catching lazy copy-and-paste plagiarism, they fundamentally fail at detecting **Conceptual Plagiarism**. If a researcher steals a core idea and completely rewrites the text using different vocabulary (paraphrasing), lexical checkers will report a 0% match. 

**The Design Goal:** Build an engine that understands the *meaning* (semantics) of the text, not just the vocabulary. It reads a paper, understands the core claims being made, and finds other papers that make those exact same claims—regardless of the words used to express them.

---

## 🧠 Design Philosophy: Dual-Tier Semantic Analysis

To solve conceptual plagiarism, this system is designed around a "Dual-Tier" approach, mimicking how a human peer-reviewer evaluates a paper for novelty:

### Tier 1: Macro-Level Analysis (The "Vibe" Check)
- **The Concept:** Does the general premise of this paper look exactly like the premise of another paper?
- **The Process:** We take the entire abstract (the summary of the paper) and compare it against millions of existing abstracts. 
- **The Engine:** By generating a single 768-dimensional dense vector representing the abstract, we perform a cosine similarity check. If the angle between two vectors is extremely tight (e.g., >85% similar), we flag it. It means the papers are fundamentally talking about the exact same overall topic and conclusion.

### Tier 2: Micro-Level Analysis (The "Claim" Check)
- **The Concept:** A paper might have a novel overall topic (passing Tier 1), but it might steal a specific, granular methodology or sub-idea from another paper.
- **The Process:** Instead of looking at the whole abstract, we isolate the specific, original "claims" the author is making. We then embed *just that specific sentence* and map it against the literature. 
- **The Engine:** If a highly specific claim mathematically matches a sentence in a paper from 2017, the system flags it. It forces the author to prove that their specific sub-ideas are also original.

---

## 🤖 The Brains: Distilling & Encoding

Your engine leverages two entirely different types of AI, each doing what it does best in a strict programmatic pipeline:

### 1. Groq (Llama-3): Cognitive Data Distillation
Large Language Models (LLMs) are great at reading comprehension but too slow and expensive for massive database searches. Instead of parsing messy PDF text with regex, the raw text is handed to Llama-3. The LLM acts as a **Cognitive Extractor**: it reads the paper, strips away boilerplate literature reviews, identifies the exact paper title, verbatim abstract, and distills the paper down into a clean list of isolated, novel scientific claims. This structured JSON acts as the clean fuel for the rest of the pipeline.

### 2. SPECTER2 (Hugging Face): The Semantic Mathematician
To compare the distilled ideas against millions of papers, the system uses SPECTER2, an encoder model specifically trained by the Allen Institute for AI on academic citation graphs. 
- **Two adapters:** the **proximity** adapter (`allenai/specter2`) embeds the paper as `title [SEP] abstract` for Tier 1 (paper ↔ paper); the **ad-hoc query** adapter (`allenai/specter2_adhoc_query`) embeds each short claim for Tier 2 (query ↔ paper).
- **Same vector space as Semantic Scholar:** embeddings take the first (`[CLS]`) token, as in the SPECTER2 model card and Semantic Scholar's precomputed `specter_v2` vectors, so local vectors can be compared directly with the candidates' vectors.
- **Self-exclusion:** a candidate with the same title as the uploaded paper (its published version or preprint) is left out and listed under "Excluded from comparison" in the report.
- **Scope:** only abstracts and extracted claims are compared, so this is an idea-overlap / novelty signal, not passage-level plagiarism detection. Thresholds predate the pooling and adapter fixes and still need calibrating on a labelled set.

### 3. Final Adjudication (AI Reasoning)
When the vector math flags a macro-abstract or micro-claim as highly similar (>80-85%), the system doesn't just return a number. It passes the flagged source text and the matched literature back to the LLM. The AI acts as a judge, explaining in human-readable text exactly *why* the math flagged the texts, pointing out the conceptual overlap.

---

## 🏗️ System Architecture

Processing PDFs, querying external APIs, and running heavy machine learning tensor math are incredibly slow operations. To prevent browser timeouts, the system process is heavily **decoupled and asynchronous**:

```mermaid
graph TD;
    Client[Next.js Frontend] -->|Upload PDF| API[FastAPI Server]
    API -->|Raw Bytes| Redis[Redis Data Store]
    API -->|Dispatch Task| Celery[Celery Worker]
    Celery -->|1. Extraction| Groq[Groq AI]
    Celery -->|2. Retrieval| S2[Semantic Scholar API]
    Celery -->|3. Vector Math| ML[Local SPECTER2 Model]
    Celery -->|4. Adjudication| Adjudicator[Groq AI]
    Celery -->|Stream Events| Redis
    Redis -->|SSE Pub/Sub| Client
```

1. **The Fast Ingestion (FastAPI & Redis):** When a PDF is uploaded, the FastAPI server *immediately* drops the raw bytes into Redis and returns a `task_id` in milliseconds. The HTTP request is instantly closed.
2. **The Heavy Lifter (Celery Worker):** A background Celery worker picks up the `task_id`, grabs the PDF bytes, and begins the heavy, CPU-bound processing (Groq distillation, API fetching, Vector Math). 
3. **The Live Telemetry (SSE):** Because the user is waiting, the Celery worker broadcasts its current status back to Redis using Pub/Sub. The FastAPI server streams these updates via Server-Sent Events (SSE) to the Next.js frontend, creating a live-updating loading dashboard.

---

## 🚀 Getting Started

### Prerequisites
- **Redis** running on `localhost:6379`
- **Node.js** (v18+)
- **Python** (3.10+)
- API Keys: [Groq API](https://console.groq.com/) and [Semantic Scholar API](https://api.semanticscholar.org/) (optional but recommended).

### 1. Backend Setup (FastAPI & Celery)

```bash
cd backend
python -m venv venv
source venv/bin/activate  # (Windows: venv\Scripts\activate)
pip install -r requirements.txt
```

Create your environment variables:
```bash
cp .env.example .env
```
Ensure your `GROQ_API_KEY` is populated in the `.env` file.

**Start the Backend Services:**
```bash
python run.py
```
*(The backend will be available at `http://localhost:8000`)*

### 2. Frontend Setup (Next.js)

```bash
cd frontend
npm install
npm run dev
```
*(The dashboard will be available at `http://localhost:3000`)*

---

## ⚙️ Configuration Tuning

You can adjust the engine's strictness directly in the `backend/.env` file:
- `TIER1_THRESHOLD` (Default: `0.85`) - The cosine similarity requirement to flag a macro-level abstract overlap.
- `TIER2_THRESHOLD` (Default: `0.80`) - The cosine similarity requirement to flag a specific extracted claim.
- `REDIS_TTL_SECONDS` (Default: `900`) - Timeout safety net (15 minutes) for Celery payload statelessness.
- `EXCLUDE_SELF_MATCHES` (Default: `true`) / `SELF_MATCH_TITLE_SIMILARITY` (Default: `0.90`) - Leave out candidates whose title matches the uploaded paper's.
- `SEMANTIC_SCHOLAR_REQUEST_DELAY_SECONDS` (Default: `1.1`) - Minimum gap between any two Semantic Scholar requests (retries included). An API key allows 1 request/second, so keep it above `1.0`.
- `SEMANTIC_SCHOLAR_MAX_RETRIES` (Default: `5`) / `SEMANTIC_SCHOLAR_RETRY_BACKOFF_SECONDS` (Default: `3.0`) - On HTTP 429, retry up to this many attempts, waiting backoff × attempt seconds before each retry.

`backend/.env.example` lists every variable the backend reads.

---

## 🧪 Tests

```bash
cd backend
./venv/Scripts/python -m pytest        # unit tests: no API keys, Redis or model needed
```

The torch-dependent unit test skips itself where torch can't load. On Windows machines where
Application Control blocks torch's DLLs, run the tests in Linux (Docker). The real-model test
downloads SPECTER2 (~440 MB) and calls the Semantic Scholar API, so it only runs when opted in:

```bash
RUN_MODEL_TESTS=1 python -m pytest tests/test_specter2_model.py -s
```

---

## 📝 License

This project is licensed under the MIT License. See the LICENSE file for details.
