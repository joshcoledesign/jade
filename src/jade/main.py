"""Jade — local personal chatbot with persistent memory."""

import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI

from jade.config import settings
from jade.db import init_db
from jade.models.schemas import HealthResponse
from jade.routes.chat import router as chat_router
from jade.routes.conversations import router as conversations_router
from jade.routes.memories import router as memories_router
from jade.services.ollama import ollama

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    logger.info("Initializing database...")
    init_db()

    logger.info("Checking Ollama connectivity...")
    if not await ollama.health_check():
        logger.error(
            "Cannot reach Ollama at %s. "
            "Install it from https://ollama.com and run: ollama serve",
            settings.ollama_base_url,
        )
        sys.exit(1)

    logger.info("Checking model availability: %s", settings.jade_model)
    if not await ollama.model_available(settings.jade_model):
        logger.error(
            "Model '%s' not found. Pull it with: ollama pull %s",
            settings.jade_model,
            settings.jade_model,
        )
        sys.exit(1)

    # Check extraction model (warn but don't block)
    if not await ollama.model_available(settings.extraction_model):
        logger.warning(
            "Extraction model '%s' not found. Memory extraction will fail "
            "until you run: ollama pull %s",
            settings.extraction_model,
            settings.extraction_model,
        )

    logger.info("Jade is ready. Model: %s", settings.jade_model)
    yield
    # --- Shutdown ---
    logger.info("Jade shutting down.")


app = FastAPI(
    title="Jade",
    description="Local personal chatbot with persistent memory",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(chat_router)
app.include_router(conversations_router)
app.include_router(memories_router)


@app.get("/health", response_model=HealthResponse)
async def health():
    ollama_ok = await ollama.health_check()
    model_ok = await ollama.model_available(settings.jade_model) if ollama_ok else False
    return HealthResponse(
        status="ok" if ollama_ok and model_ok else "degraded",
        ollama="connected" if ollama_ok else "unreachable",
        model=settings.jade_model if model_ok else f"{settings.jade_model} (not found)",
        database="ok",
    )
