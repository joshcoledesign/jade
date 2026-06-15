"""Pydantic request/response schemas for the API."""

from datetime import datetime

from pydantic import BaseModel


class ChatRequest(BaseModel):
    message: str
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    conversation_id: str
    response: str


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    created_at: datetime


class ConversationOut(BaseModel):
    id: str
    title: str | None
    created_at: datetime
    updated_at: datetime


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class MemoryOut(BaseModel):
    id: str
    source_conversation_id: str
    content: str
    category: str
    created_at: datetime


class HealthResponse(BaseModel):
    status: str
    ollama: str
    model: str
    database: str
