"""Memory extraction and retrieval service.

After each assistant response, extracts facts/preferences/instructions
from the conversation and stores them for future retrieval via FTS5.
"""

import json
import logging

from sqlalchemy import text
from sqlmodel import Session, select

from jade.db import engine
from jade.models.database import Memory
from jade.services.ollama import ollama

logger = logging.getLogger(__name__)

EXTRACTION_PROMPT = """Analyze the following conversation and extract any personal facts, preferences, or instructions the user has shared. Return a JSON array of objects, each with:
- "content": the fact/preference/instruction as a concise statement
- "category": one of "fact", "preference", or "instruction"

Only extract information the USER explicitly stated. Do not infer or guess.
If there is nothing worth extracting, return an empty array: []

Return ONLY the JSON array, no other text.

Conversation:
{conversation}"""


async def extract_memories(
    conversation_id: str,
    messages: list[dict[str, str]],
    extraction_model: str,
) -> list[Memory]:
    """Extract memories from recent messages using a small/fast model."""
    # Format the last few exchanges for extraction
    recent = messages[-6:]  # last 3 turns max
    conversation_text = "\n".join(
        f"{m['role'].upper()}: {m['content']}" for m in recent
    )

    prompt = EXTRACTION_PROMPT.format(conversation=conversation_text)

    try:
        raw = await ollama.chat(
            model=extraction_model,
            messages=[{"role": "user", "content": prompt}],
            stream=False,
        )
        # The response is the full text string (non-streaming)
        assert isinstance(raw, str)
        extracted = json.loads(raw)
    except (json.JSONDecodeError, Exception) as e:
        logger.warning("Memory extraction failed: %s", e)
        return []

    if not isinstance(extracted, list):
        return []

    memories: list[Memory] = []
    with Session(engine) as session:
        for item in extracted:
            content = item.get("content", "").strip()
            category = item.get("category", "fact")
            if not content:
                continue
            if category not in ("fact", "preference", "instruction"):
                category = "fact"

            # Check for near-duplicate before inserting
            existing = session.exec(
                select(Memory).where(Memory.content == content)
            ).first()
            if existing:
                continue

            memory = Memory(
                source_conversation_id=conversation_id,
                content=content,
                category=category,
            )
            session.add(memory)
            session.flush()

            # Index in FTS5
            session.exec(
                text(
                    "INSERT INTO memory_fts(content, memory_id) VALUES(:content, :mid)"
                ).bindparams(content=content, mid=memory.id)
            )

            memories.append(memory)

        session.commit()

    logger.info("Extracted %d memories from conversation %s", len(memories), conversation_id)
    return memories


def retrieve_memories(user_message: str, limit: int = 10) -> list[Memory]:
    """Find relevant memories using FTS5 full-text search."""
    # Build a search query from the user's message words
    words = user_message.split()
    if not words:
        return []

    # OR-match on individual words for broader recall
    fts_query = " OR ".join(
        word for word in words if word.isalnum() and len(word) > 2
    )
    if not fts_query:
        return []

    with Session(engine) as session:
        results = session.exec(
            text(
                "SELECT memory_id, rank FROM memory_fts "
                "WHERE memory_fts MATCH :query "
                "ORDER BY rank LIMIT :limit"
            ).bindparams(query=fts_query, limit=limit)
        ).all()

        if not results:
            return []

        memory_ids = [r[0] for r in results]
        memories = session.exec(
            select(Memory).where(Memory.id.in_(memory_ids))  # type: ignore[attr-defined]
        ).all()

        return list(memories)


def build_memory_context(memories: list[Memory]) -> str:
    """Format memories into a context block for the system prompt."""
    if not memories:
        return ""

    lines = ["Here are things you remember about the user:"]
    for m in memories:
        lines.append(f"- [{m.category}] {m.content}")

    return "\n".join(lines)
