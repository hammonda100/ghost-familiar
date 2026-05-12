"""Ollama LLM adapter."""

import httpx
from typing import AsyncIterator

from twin.llm.base import LLMInterface


class OllamaClient(LLMInterface):
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "llama3"):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=30.0,
        )

    async def generate(self, prompt: str, **kwargs) -> str:
        response = await self._client.post(
            "/api/generate",
            json={"model": self.model, "prompt": prompt, "stream": False},
        )
        response.raise_for_status()
        return response.json()["response"]

    async def stream(self, prompt: str, **kwargs) -> AsyncIterator[str]:
        async with self._client.stream(
            "POST",
            "/api/generate",
            json={"model": self.model, "prompt": prompt, "stream": True},
        ) as response:
            response.raise_for_status()
            async for chunk in response.aiter_text():
                data = __import__("json").loads(chunk)
                yield data.get("response", "")

    async def check_available(self) -> bool:
        try:
            resp = await self._client.get("/", timeout=5.0)
            return resp.status_code == 200
        except Exception:
            return False

    async def close(self):
        await self._client.aclose()