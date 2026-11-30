"""
celery_app.py — Celery Application Factory
============================================
Configures the Celery instance with Redis as both broker and result backend.
This module is imported by both `main.py` (to dispatch tasks) and
`worker.py` (which registers the actual task functions).

Start the worker with:
    celery -A backend.celery_app worker --loglevel=info --pool=solo
"""

from celery import Celery
from config import get_settings

settings = get_settings()

# ── Celery Instance ─────────────────────────────────────────────────────
celery = Celery(
    "plagiarism_engine",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

# ── Celery Configuration ───────────────────────────────────────────────
celery.conf.update(
    # Serialize everything as JSON for cross-boundary compatibility
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    # Timezone
    timezone="UTC",
    enable_utc=True,
    # Results expire after 5 minutes (statelessness guarantee)
    result_expires=settings.REDIS_TTL_SECONDS,
    # Solo pool — required for CPU-bound SPECTER2 model inference
    worker_pool="solo",
    # Prefetch 1 task at a time (heavy compute per task)
    worker_prefetch_multiplier=1,
    # Auto-discover tasks in the worker module
    imports=["worker"],
)
