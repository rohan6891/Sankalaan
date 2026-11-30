"""
main.py — FastAPI HTTP Gateway & SSE Streaming
================================================
This is the API entry-point. It exposes two endpoints:

  POST /api/upload       → Accepts PDF, stores bytes in Redis, dispatches
                            a Celery task, and returns the task_id instantly.

  GET  /api/stream/{id}  → Opens an SSE connection, subscribes to the
                            Redis Pub/Sub channel `channel_{task_id}`, and
                            relays live status updates + the final result
                            payload down to the Next.js client.

Start with:
    uvicorn main:app --reload --port 8000
"""

import uuid
import json
import asyncio
import logging

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse
import redis.asyncio as aioredis

from config import get_settings
from models import UploadResponse, StreamEvent

# ── Logging ─────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── Settings ────────────────────────────────────────────────────────────
settings = get_settings()

# ── FastAPI App ─────────────────────────────────────────────────────────
app = FastAPI(
    title="Academic Semantic Plagiarism & Claim-Checking Engine",
    version="1.0.0",
    description="Two-tier semantic analysis: Macro (Abstract↔Abstract) and Micro (Claim↔Abstract)",
)

# ── CORS — allow the Next.js frontend origin ───────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Async Redis connection pool (for Pub/Sub + key storage) ────────────
redis_pool: aioredis.Redis | None = None


@app.on_event("startup")
async def startup():
    """Initialize the async Redis connection pool on server boot."""
    global redis_pool
    redis_pool = aioredis.from_url(
        settings.REDIS_URL,
        decode_responses=False,  # We store raw bytes for PDFs
    )
    logger.info("✅ Async Redis pool connected at %s", settings.REDIS_URL)


@app.on_event("shutdown")
async def shutdown():
    """Gracefully close the Redis pool."""
    global redis_pool
    if redis_pool:
        await redis_pool.aclose()
        logger.info("🛑 Redis pool closed")


# ╭──────────────────────────────────────────────────────────────────────╮
# │  POST /api/upload — File Ingestion & Queueing Layer                  │
# ╰──────────────────────────────────────────────────────────────────────╯

@app.post("/api/upload", response_model=UploadResponse)
async def upload_pdf(file: UploadFile = File(...)):
    """
    Accepts a PDF upload, generates a UUIDv4 task_id, stores the raw
    bytes in Redis (with TTL), dispatches a Celery background task,
    and returns the task_id instantly — zero parsing on the API server.

    Flow:  Client → FastAPI → Redis (bytes) → Celery queue → Worker
    """
    # ── Validate file type ──────────────────────────────────────────────
    if not file.content_type or "pdf" not in file.content_type.lower():
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are accepted. Received: " + str(file.content_type),
        )

    # ── Read raw bytes ──────────────────────────────────────────────────
    try:
        pdf_bytes = await file.read()
    except Exception as e:
        logger.error("Failed to read uploaded file: %s", e)
        raise HTTPException(status_code=500, detail="Failed to read uploaded file.")

    if len(pdf_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    # ── Generate unique task identifier ─────────────────────────────────
    task_id = str(uuid.uuid4())

    # ── Store raw PDF bytes in Redis with 5-minute TTL ──────────────────
    # Key format: pdf:{task_id}
    redis_key = f"pdf:{task_id}"
    try:
        await redis_pool.set(redis_key, pdf_bytes, ex=settings.REDIS_TTL_SECONDS)
        logger.info("📦 Stored %d bytes for task %s", len(pdf_bytes), task_id)
    except Exception as e:
        logger.error("Redis SET failed for task %s: %s", task_id, e)
        raise HTTPException(status_code=500, detail="Failed to store file in queue.")

    # ── Dispatch Celery background task ─────────────────────────────────
    # Import here to avoid circular dependency at module level
    from celery_app import celery
    try:
        celery.send_task("worker.process_paper", args=[task_id])
        logger.info("🚀 Dispatched Celery task for %s", task_id)
    except Exception as e:
        logger.error("Celery dispatch failed for task %s: %s", task_id, e)
        # Clean up the stored PDF bytes on failure
        await redis_pool.delete(redis_key)
        raise HTTPException(status_code=500, detail="Failed to enqueue processing task.")

    # ── Publish initial status to the streaming channel ─────────────────
    init_event = StreamEvent(
        event_type="status",
        data="[Ingesting PDF Payload...]"
    )
    await redis_pool.publish(
        f"channel_{task_id}",
        init_event.model_dump_json()
    )

    return UploadResponse(task_id=task_id)


# ╭──────────────────────────────────────────────────────────────────────╮
# │  GET /api/stream/{task_id} — Server-Sent Events (SSE) Streaming      │
# ╰──────────────────────────────────────────────────────────────────────╯

@app.get("/api/stream/{task_id}")
async def stream_events(task_id: str):
    """
    Opens a persistent SSE connection. Subscribes to the Redis Pub/Sub
    channel `channel_{task_id}` and yields every status update and the
    final result payload to the connected Next.js EventSource client.

    The stream terminates when:
      - A `result` or `error` event_type is received (worker completed)
      - The client disconnects
      - A 5-minute timeout is reached (safety net)

    Flow:  Worker → Redis PUBLISH → this endpoint → SSE → Client
    """

    async def event_generator():
        """Async generator yielding SSE-formatted dicts."""
        # Create a dedicated Redis connection for Pub/Sub
        pubsub_redis = aioredis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
        )
        pubsub = pubsub_redis.pubsub()
        channel_name = f"channel_{task_id}"

        try:
            await pubsub.subscribe(channel_name)
            logger.info("📡 SSE client subscribed to %s", channel_name)

            # Safety timeout: 5 minutes max
            deadline = asyncio.get_event_loop().time() + settings.REDIS_TTL_SECONDS

            while True:
                # Check timeout
                if asyncio.get_event_loop().time() > deadline:
                    yield {
                        "event": "error",
                        "data": json.dumps({"event_type": "error", "data": "Stream timeout reached."}),
                    }
                    break

                # Non-blocking message fetch with short timeout
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=1.0,
                )

                if message and message["type"] == "message":
                    raw_data = message["data"]
                    # Parse the StreamEvent to determine if this is terminal
                    try:
                        event = json.loads(raw_data)
                        event_type = event.get("event_type", "status")

                        yield {
                            "event": event_type,
                            "data": raw_data,
                        }

                        # Terminal events — close the stream
                        if event_type in ("result", "error"):
                            logger.info("🏁 Terminal event for %s — closing SSE", task_id)
                            break

                    except json.JSONDecodeError:
                        # Forward raw string as status
                        yield {
                            "event": "status",
                            "data": json.dumps({"event_type": "status", "data": raw_data}),
                        }
                else:
                    # Yield a heartbeat comment to keep the connection alive
                    await asyncio.sleep(0.5)

        except asyncio.CancelledError:
            logger.info("🔌 SSE client disconnected from %s", channel_name)
        except Exception as e:
            logger.error("SSE stream error for %s: %s", task_id, e)
            yield {
                "event": "error",
                "data": json.dumps({"event_type": "error", "data": str(e)}),
            }
        finally:
            await pubsub.unsubscribe(channel_name)
            await pubsub.aclose()
            await pubsub_redis.aclose()
            logger.info("🧹 Cleaned up Pub/Sub for %s", channel_name)

    return EventSourceResponse(event_generator(), ping=15)


# ╭──────────────────────────────────────────────────────────────────────╮
# │  GET /api/health — Liveness Probe                                    │
# ╰──────────────────────────────────────────────────────────────────────╯

@app.get("/api/health")
async def health_check():
    """Simple liveness check for infrastructure probes."""
    return {"status": "healthy", "service": "plagiarism-engine-api"}
