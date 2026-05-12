"""Abstract LLM interface."""

from abc import ABC, abstractmethod
from typing import AsyncIterator


class LLMInterface(ABC):
    """Interface for all LLM backends."""

    @abstractmethod
    async def generate(self, prompt: str, **kwargs) -> str:
        """Generate a complete response."""
        ...

    @abstractmethod
    async def stream(self, prompt: str, **kwargs) -> AsyncIterator[str]:
        """Stream response token by token."""
        ...

    @abstractmethod
    async def check_available(self) -> bool:
        """Check if the backend is reachable."""
        ...