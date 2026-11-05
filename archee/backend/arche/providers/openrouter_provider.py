"""OpenRouter provider for ARCHEngine.

Calls the OpenRouter API using the model selected by the Trust Balancer.
Requires OPENROUTER_API_KEY environment variable.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any
from urllib.request import Request, urlopen
from urllib.error import URLError
import json

from .base import BaseProvider, ProviderRequest, ProviderResponse


OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_API_KEY_ENV = "OPENROUTER_API_KEY"

DEFAULT_MODEL = "meta-llama/llama-3.3-70b-instruct:free"
DEFAULT_TIMEOUT = 60


class OpenRouterError(RuntimeError):
    """Raised when an OpenRouter API call fails."""


@dataclass(slots=True)
class OpenRouterProviderConfig:
    """Configuration for the OpenRouter provider."""

    api_key: str | None = None
    model: str = DEFAULT_MODEL
    timeout: int = DEFAULT_TIMEOUT
    site_url: str | None = None
    site_name: str | None = "ARCHEngine"
    metadata: dict[str, Any] = field(default_factory=dict)


class OpenRouterProvider(BaseProvider):
    """Provider that calls the OpenRouter API."""

    def __init__(self, config: OpenRouterProviderConfig | None = None) -> None:
        self.config = config or OpenRouterProviderConfig()
        self._api_key: str | None = None

    def _resolve_api_key(self) -> str:
        if self.config.api_key:
            return self.config.api_key
        key = os.environ.get(OPENROUTER_API_KEY_ENV)
        if key:
            return key
        raise OpenRouterError(
            f"OpenRouter API key not found. Set {OPENROUTER_API_KEY_ENV} "
            "environment variable or pass api_key to OpenRouterProviderConfig."
        )

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        api_key = self._resolve_api_key()
        model = request.metadata.get("model", self.config.model)

        messages: list[dict[str, str]] = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})

        body = {
            "model": model,
            "messages": messages,
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            body["max_tokens"] = request.max_tokens

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        if self.config.site_url:
            headers["HTTP-Referer"] = self.config.site_url
        if self.config.site_name:
            headers["X-Title"] = self.config.site_name

        try:
            data = json.dumps(body).encode("utf-8")
            req = Request(
                OPENROUTER_API_URL,
                data=data,
                headers=headers,
                method="POST",
            )
            resp = urlopen(req, timeout=self.config.timeout)
            result = json.loads(resp.read().decode("utf-8"))
        except URLError as e:
            raise OpenRouterError(f"OpenRouter request failed: {e}") from e
        except json.JSONDecodeError as e:
            raise OpenRouterError(f"OpenRouter response parse failed: {e}") from e
        except OSError as e:
            raise OpenRouterError(f"OpenRouter connection failed: {e}") from e

        try:
            content = result["choices"][0]["message"]["content"]
            resp_model = result.get("model", model)
            usage = result.get("usage", {})
        except (KeyError, IndexError) as e:
            raise OpenRouterError(
                f"Unexpected OpenRouter response structure: {e}"
            ) from e

        return ProviderResponse(
            packet_id=request.packet_id,
            content=content,
            model=resp_model,
            usage=usage,
            metadata={"provider": "openrouter", **self.config.metadata, **request.metadata},
        )
