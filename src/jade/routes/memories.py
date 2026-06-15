"""Memory listing and deletion endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlmodel import Session, select

from jade.db import get_session
from jade.models.database import Memory
from jade.models.schemas import MemoryOut

router = APIRouter(prefix="/memories", tags=["memories"])


@router.get("", response_model=list[MemoryOut])
def list_memories(
    category: str | None = None,
    limit: int = 100,
    session: Session = Depends(get_session),
):
    stmt = select(Memory).order_by(Memory.created_at.desc()).limit(limit)  # type: ignore[arg-type]
    if category:
        stmt = stmt.where(Memory.category == category)
    return session.exec(stmt).all()


@router.delete("/{memory_id}")
def delete_memory(
    memory_id: str,
    session: Session = Depends(get_session),
):
    memory = session.get(Memory, memory_id)
    if not memory:
        raise HTTPException(status_code=404, detail="Memory not found")

    # Remove from FTS index
    session.exec(
        text("DELETE FROM memory_fts WHERE memory_id = :mid").bindparams(
            mid=memory_id
        )
    )

    session.delete(memory)
    session.commit()
    return {"deleted": memory_id}
