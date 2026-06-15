"""Async client for the Ollama HTTP API."""

import json
from collections.abc import AsyncGenerator

import httpx

OLLAMA_BASE_URL = "http://localhost:11434"


class OllamaClient:
    def __init__(self, base_url: str = OLLAMA_BASE_URL):
        self.base_url = base_url

    async def health_check(self) -> bool:
        """Return True if Ollama is reachable."""
        try:
            async with httpx.AsyncClient() as client:
                r = await client.get(self.base_url, timeout=5.0)
                return r.status_code == 200
        except httpx.ConnectError:
            return False

    async def model_available(self, model: str) -> bool:
        """Return True if the given model is pulled locally."""
        try:
            async with httpx.AsyncClient() as client:
                r = await client.get(
                    f"{self.base_url}/api/tags", timeout=10.0
                )
                if r.status_code != 200:
                    return False
                models = r.json().get("models", [])
                return any(
                    m["name"] == model or m["name"].startswith(f"{model}:")
                    for m in models
                )
        except httpx.ConnectError:
            return False

    async def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        stream: bool = True,
    ) -> str | AsyncGenerator[str, None]:
        """Send a chat request. Returns full text or an async generator of chunks."""
        if stream:
            return self._stream_chat(model, messages)
        return await self._full_chat(model, messages)

    async def _full_chat(
        self, model: str, messages: list[dict[str, str]]
    ) -> str:
        async with httpx.AsyncClient() as client:
            r = await client.post(
                f"{self.base_url}/api/chat",
                json={"model": model, "messages": messages, "stream": False},
                timeout=120.0,
            )
            r.raise_for_status()
            return r.json()["message"]["content"]

    async def _stream_chat(
        self, model: str, messages: list[dict[str, str]]
    ) -> AsyncGenerator[str, None]:
        async with httpx.AsyncClient() as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json={"model": model, "messages": messages, "stream": True},
                timeout=httpx.Timeout(5.0, read=120.0),
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    data = json.loads(line)
                    if chunk := data.get("message", {}).get("content", ""):
                        yield chunk
                    if data.get("done", False):
                        return


def get_ollama() -> OllamaClient:
    from jade.config import settings

    return OllamaClient(base_url=settings.ollama_base_url)


ollama = get_ollama()
