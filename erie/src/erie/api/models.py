"""Model contracts.

Model capabilities — generation, embeddings, tokenization — sit behind these
contracts. Concrete model providers are adapters; the engine never knows a
provider by name.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class ModelAdapter(ABC):
    """Contract for language model generation."""

    @abstractmethod
    def generate(self, prompt: str) -> str:
        """Generate a completion for a prompt."""


class EmbeddingAdapter(ABC):
    """Contract for embedding production."""

    @abstractmethod
    def embed(self, text: str) -> list[float]:
        """Produce an embedding vector for text."""


class TokenizerAdapter(ABC):
    """Contract for tokenization."""

    @abstractmethod
    def encode(self, text: str) -> list[int]:
        """Encode text into token identifiers."""

    @abstractmethod
    def decode(self, tokens: list[int]) -> str:
        """Decode token identifiers into text."""
