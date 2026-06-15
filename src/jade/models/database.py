"""SQLModel table definitions for Jade."""

from datetime import datetime, timezone
from uuid import uuid4

from sqlmodel import Field, Relationship, SQLModel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _new_id() -> str:
    return uuid4().hex


class Conversation(SQLModel, table=True):
    id: str = Field(default_factory=_new_id, primary_key=True)
    title: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)

    messages: list["Message"] = Relationship(back_populates="conversation")


class Message(SQLModel, table=True):
    id: str = Field(default_factory=_new_id, primary_key=True)
    conversation_id: str = Field(foreign_key="conversation.id", index=True)
    role: str  # "user" | "assistant"
    content: str
    created_at: datetime = Field(default_factory=_utcnow)

    conversation: Conversation | None = Relationship(back_populates="messages")


class Memory(SQLModel, table=True):
    id: str = Field(default_factory=_new_id, primary_key=True)
    source_conversation_id: str = Field(foreign_key="conversation.id", index=True)
    content: str
    category: str  # "fact" | "preference" | "instruction"
    created_at: datetime = Field(default_factory=_utcnow)
