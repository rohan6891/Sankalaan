"""
telemetry.py — Tool 5: Redis Pub/Sub Broadcaster
==================================================
Provides functions to broadcast pipeline status updates, final results,
and error payloads to the Redis Pub/Sub channel `channel_{task_id}`.

The FastAPI SSE endpoint subscribes to these channels and relays events
in real-time to the connected Next.js EventSource client.

Flow:  Worker → broadcast() → Redis PUBLISH → FastAPI SSE → Client
"""

import logging
import redis

from config import get_settings
from models import StreamEvent, FinalReport

logger = logging.getLogger(__name__)
settings = get_settings()

# ── Synchronous Redis client (runs inside the Celery worker process) ───
_redis = redis.from_url(settings.REDIS_URL, decode_responses=True)


def _channel(task_id: str) -> str:
    """Derive the Redis Pub/Sub channel name for a given task."""
    return f"channel_{task_id}"


def broadcast(task_id: str, message: str) -> None:
    """
    Publish a status update string to the task's Redis channel.

    Args:
        task_id:  UUIDv4 identifying the processing job.
        message:  Human-readable status string, e.g.
                  "[Extracting Abstract and Claims...]"
    """
    event = StreamEvent(event_type="status", data=message)
    _redis.publish(_channel(task_id), event.model_dump_json())
    logger.info("[%s] 📡 %s", task_id[:8], message)


def publish_result(task_id: str, report: FinalReport) -> None:
    """
    Publish the final structured JSON report to the task's Redis channel.
    This is the terminal event — the SSE stream will close after receiving it.

    Also stores the result in a Redis key `result:{task_id}` with TTL
    so late-connecting clients can still retrieve the data.
    """
    event = StreamEvent(event_type="result", data=report.model_dump_json())
    _redis.publish(_channel(task_id), event.model_dump_json())

    # Persist for late-connecting clients
    _redis.setex(
        f"result:{task_id}",
        settings.REDIS_TTL_SECONDS,
        report.model_dump_json(),
    )
    logger.info("[%s] 🏁 Final result published", task_id[:8])


def publish_error(task_id: str, error_message: str) -> None:
    """
    Publish an error report when the pipeline fails catastrophically.
    Ensures the SSE stream terminates cleanly with an error event.
    """
    # FinalReport's other fields all have defaults, so this cannot fail validation
    # (it used to raise inside the error handler, leaving the client waiting).
    error_report = FinalReport(
        task_id=task_id,
        final_judgement="The analysis failed before it could finish.",
        status="error",
        error_message=error_message,
    )
    event = StreamEvent(event_type="error", data=error_report.model_dump_json())
    _redis.publish(_channel(task_id), event.model_dump_json())

    # Persist error for late-connecting clients
    _redis.setex(
        f"result:{task_id}",
        settings.REDIS_TTL_SECONDS,
        error_report.model_dump_json(),
    )
    logger.error("[%s] ❌ Error published: %s", task_id[:8], error_message)
