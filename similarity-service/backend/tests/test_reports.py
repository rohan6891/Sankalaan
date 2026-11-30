"""Bug 1: the error path must always publish a valid error report."""

import json
from unittest.mock import MagicMock

from models import FinalReport
from tools import telemetry


def test_error_report_needs_only_task_id_and_message():
    report = FinalReport(task_id="t1", status="error", error_message="boom")
    assert report.is_novel is None
    assert report.claims == [] and report.excluded_sources == []


def test_publish_error_publishes_and_stores_error_event(monkeypatch):
    fake_redis = MagicMock()
    monkeypatch.setattr(telemetry, "_redis", fake_redis)

    telemetry.publish_error("task-123", "Groq extraction failed: 401")

    channel, payload = fake_redis.publish.call_args.args
    assert channel == "channel_task-123"
    event = json.loads(payload)
    assert event["event_type"] == "error"
    report = json.loads(event["data"])
    assert report["status"] == "error"
    assert report["error_message"] == "Groq extraction failed: 401"
    # also stored for clients that connect late
    key, _ttl, stored = fake_redis.setex.call_args.args
    assert key == "result:task-123"
    assert json.loads(stored)["status"] == "error"
