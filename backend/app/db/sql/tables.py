"""
tables.py — SQLAlchemy table models for the workspace (PostgreSQL)
=====================================================================
The database shape of sessions, chat messages and document versions.
Application code never sees these classes: the repository converts them
to and from the Pydantic models in `app.db.models`.

Every change here needs an Alembic migration (`make migration name=...`);
`make db-check` fails when the models and the migrations disagree.

Constraint names follow PostgreSQL's own defaults so a database built by
the migrations is identical to one created by the original raw-SQL schema.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, MetaData, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING_CONVENTION = {
    "pk": "%(table_name)s_pkey",
    "fk": "%(table_name)s_%(column_0_name)s_fkey",
    "uq": "%(table_name)s_%(column_0_N_name)s_key",
    "ix": "%(table_name)s_%(column_0_N_name)s_idx",
    "ck": "%(table_name)s_%(constraint_name)s_check",
}

EMPTY_JSON = text("'{}'::jsonb")


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class SessionRow(Base):
    __tablename__ = "workspace_sessions"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    journal_id: Mapped[str] = mapped_column(Text)
    article_type: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    active_run_id: Mapped[Optional[str]] = mapped_column(Text)
    current_version_id: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ChatMessageRow(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (Index("chat_messages_session_idx", "session_id", "created_at"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    session_id: Mapped[str] = mapped_column(Text, ForeignKey("workspace_sessions.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=EMPTY_JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class DocumentVersionRow(Base):
    __tablename__ = "document_versions"
    __table_args__ = (UniqueConstraint("session_id", "number"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    session_id: Mapped[str] = mapped_column(Text, ForeignKey("workspace_sessions.id", ondelete="CASCADE"))
    number: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(Text)
    parent_id: Mapped[Optional[str]] = mapped_column(Text)
    journal_id: Mapped[str] = mapped_column(Text)
    article_type: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text, server_default=text("''"))
    artifacts: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=EMPTY_JSON)
    compiled: Mapped[Optional[bool]] = mapped_column(Boolean)
    validation_passed: Mapped[Optional[bool]] = mapped_column(Boolean)
    error_count: Mapped[Optional[int]] = mapped_column(Integer)
    warning_count: Mapped[Optional[int]] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
