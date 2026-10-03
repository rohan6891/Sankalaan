"""
run_events.py — Live run events, published per session
=========================================================
Runs execute in the background (services/runs.py) and publish here;
adapters (WebSocket, REST, a future orchestrator) subscribe. A run
therefore never depends on a client staying connected.

The events of a session's latest run are kept, so a subscriber that
joins mid-run (page reload, second tab) first catches up, and `history`
returns a finished run's events. In-process only: one backend worker.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import AsyncIterator

from app.services.events import WorkspaceEvent


class RunEventBroker:
    def __init__(self) -> None:
        self._history: dict[str, list[WorkspaceEvent]] = {}
        self._active: set[str] = set()
        self._subscribers: dict[str, set[asyncio.Queue[WorkspaceEvent]]] = defaultdict(set)

    def begin(self, session_id: str) -> None:
        """A new run starts: forget the previous run's events."""
        self._history[session_id] = []
        self._active.add(session_id)

    def publish(self, session_id: str, event: WorkspaceEvent) -> None:
        self._history.setdefault(session_id, []).append(event)
        for queue in self._subscribers[session_id]:
            queue.put_nowait(event)

    def finish(self, session_id: str) -> None:
        self._active.discard(session_id)

    def history(self, session_id: str) -> list[WorkspaceEvent]:
        """Events of the latest run (complete once the run has finished)."""
        return list(self._history.get(session_id, []))

    def forget(self, session_id: str) -> None:
        self._history.pop(session_id, None)
        self._active.discard(session_id)

    async def subscribe(self, session_id: str) -> AsyncIterator[WorkspaceEvent]:
        """Every event from now on — preceded by the active run's events so far."""
        queue: asyncio.Queue[WorkspaceEvent] = asyncio.Queue()
        if session_id in self._active:
            for event in self._history.get(session_id, []):
                queue.put_nowait(event)
        self._subscribers[session_id].add(queue)
        try:
            while True:
                yield await queue.get()
        finally:
            self._subscribers[session_id].discard(queue)
            if not self._subscribers[session_id]:
                del self._subscribers[session_id]
