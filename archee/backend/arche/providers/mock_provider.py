"""Mock provider for testing without external API calls."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .base import BaseProvider, ProviderRequest, ProviderResponse


@dataclass(slots=True)
class MockProviderConfig:
    """Configuration for the mock provider."""

    default_response: str = "Hello! I am Brunel. How can I help you today?"
    model_name: str = "mock-provider"
    echo_prompt: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


class MockProvider(BaseProvider):
    """Deterministic mock provider for testing.

    This provider returns a fixed response without making any external API calls.
    It is useful for testing the engine turn flow without requiring API keys.
    """

    def __init__(self, config: MockProviderConfig | None = None) -> None:
        self.config = config or MockProviderConfig()

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        """Generate a deterministic mock response.

        Args:
            request: The provider request containing prompt and metadata.

        Returns:
            A ProviderResponse with deterministic content.
        """
        response_content = self.config.default_response

        if self.config.echo_prompt:
            response_content = f"Echo: {request.prompt}"

        return ProviderResponse(
            packet_id=request.packet_id,
            content=response_content,
            model=self.config.model_name,
            usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            metadata={
                "mock": True,
                "no_api_call": True,
                **self.config.metadata,
                **request.metadata,
            },
        )
