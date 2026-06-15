"""POST /chat — the core conversation endpoint."""

import asyncio
import json
import logging

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from jade.config import settings
from jade.db import engine, get_session
from jade.models.database import Conversation, Message
from jade.models.schemas import ChatRequest, ChatResponse
from jade.services.memory import (
    build_memory_context,
    extract_memories,
    retrieve_memories,
)
from jade.services.ollama import ollama

logger = logging.getLogger(__name__)
router = APIRouter()

SYSTEM_PROMPT = (
    "You are Jade, a private personal assistant. "
    "You have access to memories from prior conversations. "
    "Be concise, helpful, and direct."
)


def _build_messages(
    system: str, history: list[Message], user_input: str
) -> list[dict[str, str]]:
    """Assemble the message list for Ollama."""
    msgs: list[dict[str, str]] = [{"role": "system", "content": system}]
    for m in history:
        msgs.append({"role": m.role, "content": m.content})
    msgs.append({"role": "user", "content": user_input})
    return msgs


def _get_or_create_conversation(
    session: Session, conversation_id: str | None
) -> Conversation:
    if conversation_id:
        conv = session.get(Conversation, conversation_id)
        if conv:
            return conv
    conv = Conversation()
    session.add(conv)
    session.commit()
    session.refresh(conv)
    return conv


@router.post("/chat")
async def chat(
    body: ChatRequest,
    stream: bool = Query(default=True),
    session: Session = Depends(get_session),
):
    # Resolve or create conversation
    conv = _get_or_create_conversation(session, body.conversation_id)

    # Auto-title from first message
    if conv.title is None:
        conv.title = body.message[:80]
        session.add(conv)
        session.commit()

    # Load conversation history
    history = session.exec(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.created_at)  # type: ignore[arg-type]
    ).all()

    # Retrieve relevant memories
    memories = retrieve_memories(body.message)
    memory_context = build_memory_context(memories)
    system = SYSTEM_PROMPT
    if memory_context:
        system = f"{SYSTEM_PROMPT}\n\n{memory_context}"

    # Build message list
    messages = _build_messages(system, list(history), body.message)

    # Persist user message
    user_msg = Message(
        conversation_id=conv.id, role="user", content=body.message
    )
    session.add(user_msg)
    session.commit()

    if not stream:
        # Non-streaming: return full JSON response
        response_text = await ollama.chat(
            model=settings.jade_model, messages=messages, stream=False
        )
        assert isinstance(response_text, str)

        # Persist assistant message
        asst_msg = Message(
            conversation_id=conv.id, role="assistant", content=response_text
        )
        session.add(asst_msg)
        session.commit()

        # Background memory extraction
        all_msgs = [{"role": m.role, "content": m.content} for m in history]
        all_msgs.append({"role": "user", "content": body.message})
        all_msgs.append({"role": "assistant", "content": response_text})
        asyncio.create_task(
            extract_memories(conv.id, all_msgs, settings.extraction_model)
        )

        return ChatResponse(conversation_id=conv.id, response=response_text)

    # Streaming: SSE response
    async def event_stream():
        full_response = []
        gen = await ollama.chat(
            model=settings.jade_model, messages=messages, stream=True
        )
        async for chunk in gen:
            full_response.append(chunk)
            yield f"data: {json.dumps({'chunk': chunk})}\n\n"

        response_text = "".join(full_response)
        yield f"data: {json.dumps({'done': True, 'conversation_id': conv.id})}\n\n"

        # Persist assistant message after stream completes
        with Session(engine) as s:
            asst_msg = Message(
                conversation_id=conv.id,
                role="assistant",
                content=response_text,
            )
            s.add(asst_msg)
            s.commit()

        # Background memory extraction
        all_msgs = [{"role": m.role, "content": m.content} for m in history]
        all_msgs.append({"role": "user", "content": body.message})
        all_msgs.append({"role": "assistant", "content": response_text})
        asyncio.create_task(
            extract_memories(conv.id, all_msgs, settings.extraction_model)
        )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
