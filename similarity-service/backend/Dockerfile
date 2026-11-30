# Sankalan similarity service — one image, two roles (see docker-compose.yml):
#   similarity-api     FastAPI gateway (upload → Redis → Celery, SSE progress)   [default CMD]
#   similarity-worker  Celery worker running the SPECTER2 / Semantic Scholar pipeline
# Secrets come from the environment at run time (never baked in — see .dockerignore).

# Base pinned by digest for reproducible builds (refresh deliberately, then rebuild).
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/cache/huggingface
WORKDIR /app

# Exact versions from uv.lock; CPU-only torch comes from the PyTorch index.
COPY requirements.txt .
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt

COPY *.py ./
COPY tools ./tools
RUN useradd --create-home --uid 10001 sankalan \
    && mkdir -p /cache/huggingface && chown -R sankalan /cache
USER sankalan

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2)" || exit 1
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
