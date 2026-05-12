"""OpenAI / Anthropic API adapter."""

import httpx
from typing import AsyncIterator

from twin.llm.base import LLMInterface


class APIClient(LLMInterface):
    """Unified client for OpenAI-compatible and Anthropic APIs."""

    def __init__(
        self,
        provider: str = "openai",
        api_key: str = "",
        model: str = "gpt-4o-mini",
        base_url: str | None = None,
    ):
        self.provider = provider
        self.api_key = api_key
        self.model = model
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

        if provider == "anthropic":
            self._endpoint = "https://api.anthropic.com/v1/messages"
            headers["x-api-key"] = api_key
            headers["anthropic-version"] = "2023-06-01"
        elif base_url:
            self._endpoint = f"{base_url.rstrip('/')}/chat/completions"
        else:
            self._endpoint = "https://api.openai.com/v1/chat/completions"

        self._client = httpx.AsyncClient(
            base_url="" if provider == "anthropic" else (base_url or ""),
            headers=headers,
            timeout=30.0,
        )

    async def generate(self, prompt: str, **kwargs) -> str:
        result = ""
        async for chunk in self.stream(prompt, **kwargs):
            result += chunk
        return result

    async def stream(self, prompt: str, **kwargs) -> AsyncIterator[str]:
        if self.provider == "anthropic":
            async for chunk in self._stream_anthropic(prompt):
                yield chunk
        else:
            async for chunk in self._stream_openai(prompt):
                yield chunk

    async def _stream_openai(self, prompt: str) -> AsyncIterator[str]:
        body = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
        }
        async with self._client.stream("POST", "/chat/completions", json=body) as resp:
            resp.raise_for_status()
            async for chunk in resp.aiter_text():
                for line in chunk.strip().split("\n"):
                    line = line.strip()
                    if line.startswith("data: ") and line[6:] != "[DONE]":
                        try:
                            data = __import__("json").loads(line[6:])
                            delta = data["choices"][0]["delta"].get("content", "")
                            if delta:
                                yield delta
                        except Exception:
                            pass

    async def _stream_anthropic(self, prompt: str) -> AsyncIterator[str]:
        import json as _json
        body = {
            "model": self.model,
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
        }
        async with self._client.stream("POST", "/v1/messages", json=body) as resp:
            resp.raise_for_status()
            async for chunk in resp.aiter_text():
                for line in chunk.strip().split("\n"):
                    line = line.strip()
                    if line.startswith("data: ") and line[6:] != "[DONE]":
                        try:
                            data = _json.loads(line[6:])
                            if data.get("type") == "content_block_delta":
                                yield data["delta"].get("text", "")
                        except Exception:
                            pass

    async def check_available(self) -> bool:
        return bool(self.api_key)

    async def close(self):
        await self._client.aclose()