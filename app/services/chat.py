"""chat.py — Writes the conversation shown in a session (shared by all workspace services)."""

from __future__ import annotations

from typing import Any

from app.db.base import WorkspaceRepository
from app.db.models import ChatMessage, MessageRole


class ChatLog:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    async def say(self, session_id: str, role: MessageRole, content: str, **data: Any) -> ChatMessage:
        return await self._repository.add_message(
            ChatMessage(session_id=session_id, role=role, content=content, data=data)
        )

    async def history(self, session_id: str) -> list[ChatMessage]:
        return await self._repository.list_messages(session_id)
