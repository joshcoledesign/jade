"""Conversation listing and detail endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from jade.db import get_session
from jade.models.database import Conversation, Message
from jade.models.schemas import ConversationDetail, ConversationOut, MessageOut

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationOut])
def list_conversations(
    limit: int = 50,
    session: Session = Depends(get_session),
):
    conversations = session.exec(
        select(Conversation)
        .order_by(Conversation.updated_at.desc())  # type: ignore[arg-type]
        .limit(limit)
    ).all()
    return conversations


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: str,
    session: Session = Depends(get_session),
):
    conv = session.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    messages = session.exec(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at)  # type: ignore[arg-type]
    ).all()

    return ConversationDetail(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[
            MessageOut(
                id=m.id, role=m.role, content=m.content, created_at=m.created_at
            )
            for m in messages
        ],
    )
