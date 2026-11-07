"""OpenRouter as the model behind Scribe's sockets.

Plain words: this is the one place Scribe talks to a model.
It posts to OpenRouter's chat completions endpoint with the
standard library only — no new dependencies. The key comes
from the environment (``OPENROUTER_API_KEY``) and nowhere
else: never from a file, never from chat, never hard-coded,
never logged — not even partly. No key, no provider: it
refuses to construct, plainly, instead of inventing a reply.

The model is picked per part of the system — different
models for different parts (Darren's ruling, Nov 6): talk
uses ``OPENROUTER_MODEL_TALK``, ELLE uses
``OPENROUTER_MODEL_ELLE``, Watson uses
``OPENROUTER_MODEL_WATSON``. Each falls back to
``OPENROUTER_MODEL``, then to its own default.
Talk's model is the fast conversational one — speed and
chatty quality over reasoning depth; the default stays
unless a rankings check shows a clearly faster Meta
conversational model, and then it is a candidate, never a
silent swap. HTTP errors surface as plain
``OpenRouterError`` with the status, never as a fabricated
reply. The cartridge/system prompt is carried through from
the request it is given, never invented here.

Cost rule (Darren, Nov 6): run this on mostly free or
supercheap models. Every default is cheap or free, verified
against OpenRouter's live models list (Nov 7, 2026):
talk and Watson default to ``meta/muse-glimmer-30b``
($0.30/$1.20 per million tokens in/out — Darren's Nov 5
Elara bot model); ELLE defaults to
``deepseek/deepseek-chat-v3.1`` ($0.25/$0.95 per million —
a 671B hybrid reasoning model, the best reasoning
available in the cheap tier). The expensive upgrade is
``anthropic/claude-opus-5.5`` ($4/$20 per million), picked
only by env var, never by default. Every call records its
token usage and a dollar cost estimate (``last_usage``,
``last_cost_usd``) so a day's reasoning pass can show
what it cost in plain numbers; a model with no known
price reports its cost as unknown, never as zero.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

# The provider interface lives in the vendored ARCHEE tree
# (archee/backend/arche/providers/base.py), whose modules
# import each other as `backend.arche...` — so the ARCHEE
# repo root goes on the path here, the same bootstrap
# scribe/archee_adapter.py does. Without it this module
# cannot be imported before the pipeline boots, and the
# interface CLI would fail on its first import.
_ARCHEE_DIR = Path(__file__).resolve().parents[1] / "archee"
if str(_ARCHEE_DIR) not in sys.path:
    sys.path.insert(0, str(_ARCHEE_DIR))

from backend.arche.providers.base import BaseProvider, ProviderRequest, ProviderResponse

ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
# One default per part — different models for different parts.
# Talk is the fast conversational one: meta/muse-glimmer-30b
# (Darren's Nov 5 Elara bot model, $0.30/$1.20 per million
# tokens in/out — supercheap, verified in OpenRouter's live
# catalog, Nov 7, 2026). Watson tells in good prose: the same
# glimmer default. ELLE is super reasoning, inside the cheap
# tier: her default is deepseek/deepseek-chat-v3.1 — a 671B
# hybrid reasoning model, $0.25/$0.95 per million tokens,
# verified in the same live catalog. It is the best reasoning
# available among free/supercheap models; the expensive
# upgrade, anthropic/claude-opus-5.5 ($4/$20 per million), is
# picked only with OPENROUTER_MODEL_ELLE, never by default.
# The env override is how Darren picks a different model for
# any part; deepseek-v4-flash-0731 ($0.04/$0.30 per million)
# is the even-cheaper reasoning alternative if the cost stings.
DEFAULT_MODELS = {
    "talk": "meta/muse-glimmer-30b",
    "elle": "deepseek/deepseek-chat-v3.1",
    "watson": "meta/muse-glimmer-30b",
}
DEFAULT_MODEL = DEFAULT_MODELS["talk"]

# Price per token in US dollars (prompt, completion), from
# OpenRouter's live models list, Nov 7, 2026. Only models
# whose price was actually seen in the catalog are listed —
# a model not listed here reports its cost as unknown.
MODEL_PRICES = {
    "meta/muse-glimmer-30b": (0.0000003, 0.0000012),
    "deepseek/deepseek-chat-v3.1": (0.00000025, 0.00000095),
    "deepseek/deepseek-v4-flash-0731": (0.0000000434, 0.0000003),
    "anthropic/claude-opus-5.5": (0.000004, 0.00002),
    "anthropic/claude-sonnet-5.5": (0.000002, 0.00001),
}
TIMEOUT_SECONDS = 30


def cost_usd(model: str, usage: dict | None) -> float | None:
    """The dollar cost of one call, or None when it cannot be known.

    Needs the model's per-token price (see ``MODEL_PRICES``)
    and a usage dict with ``prompt_tokens`` and
    ``completion_tokens``. Unknown model or missing tokens:
    None — never zero, never a guess.
    """
    if not isinstance(usage, dict):
        return None
    price = MODEL_PRICES.get(model)
    if price is None:
        return None
    prompt_tokens = usage.get("prompt_tokens")
    completion_tokens = usage.get("completion_tokens")
    if not isinstance(prompt_tokens, int) or not isinstance(completion_tokens, int):
        return None
    return prompt_tokens * price[0] + completion_tokens * price[1]


class OpenRouterError(RuntimeError):
    """OpenRouter refused or could not be reached — plain, no fake reply."""


PARTS = ("talk", "elle", "watson")

# One env var per part — different models for different
# parts of the system (Darren, Nov 6). Talk is the fast
# conversational part; ELLE and Watson are the slower,
# deeper parts. Each falls back to OPENROUTER_MODEL, then
# to the default.
PART_ENV_VARS = {
    "talk": "OPENROUTER_MODEL_TALK",
    "elle": "OPENROUTER_MODEL_ELLE",
    "watson": "OPENROUTER_MODEL_WATSON",
}


def model_for(part: str) -> str:
    """The model for one part: its own env var, else the shared one, else its default."""
    if part not in PART_ENV_VARS:
        raise ValueError(f"unknown model part: {part!r} — known parts: {', '.join(PARTS)}")
    for name in (PART_ENV_VARS[part], "OPENROUTER_MODEL"):
        model = (os.environ.get(name) or "").strip()
        if model:
            return model
    return DEFAULT_MODELS[part]


def _model_from_env() -> str:
    """The model to ask for: env, else Darren's default."""
    model = (os.environ.get("OPENROUTER_MODEL") or "").strip()
    return model or DEFAULT_MODEL


class OpenRouterProvider(BaseProvider):
    """A BaseProvider that talks to OpenRouter, nothing else.

    Constructing without a key raises ValueError, plainly:
    "set OPENROUTER_API_KEY". The key is held only on the
    instance, never logged, never put in a response, never
    written anywhere.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        part: str | None = None,
    ) -> None:
        key = api_key if api_key is not None else os.environ.get("OPENROUTER_API_KEY")
        if key is None or not key.strip():
            raise ValueError(
                "OpenRouter needs a key: set OPENROUTER_API_KEY "
                "in the environment — no key, no provider"
            )
        self._api_key = key
        if model is not None:
            self.model = model.strip() or DEFAULT_MODEL
        elif part is not None:
            self.model = model_for(part)
        else:
            self.model = _model_from_env()
        self.part = part
        # What the last call cost, in plain numbers: the token
        # usage the API returned, and the dollar estimate for
        # it (None when the price is not known). Updated on
        # every successful call, so a daily pass can report
        # what it spent.
        self.last_usage: dict = {}
        self.last_cost_usd: float | None = None

    @property
    def label(self) -> str:
        """What the interface shows for replies from this provider."""
        return f"openrouter:{self.model}"

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        """One chat completion from OpenRouter.

        The request's prompt is the user message; its system
        prompt (cartridge prompt + engine context, carried by
        the caller) goes in as the system message, untouched.
        """
        messages: list[dict] = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})
        body: dict = {
            "model": self.model,
            "messages": messages,
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            body["max_tokens"] = request.max_tokens
        payload = json.dumps(body).encode("utf-8")
        http_request = urllib.request.Request(
            ENDPOINT,
            data=payload,
            method="POST",
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(http_request, timeout=TIMEOUT_SECONDS) as reply:
                document = json.loads(reply.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8", errors="replace")[:200]
            except OSError:
                detail = ""
            raise OpenRouterError(
                f"OpenRouter returned HTTP {exc.code}"
                + (f": {detail}" if detail else "")
            ) from exc
        except urllib.error.URLError as exc:
            raise OpenRouterError(
                f"OpenRouter could not be reached: {exc.reason}"
            ) from exc
        try:
            content = document["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise OpenRouterError(
                "OpenRouter replied without a message — no reply to show"
            ) from exc
        if not isinstance(content, str):
            raise OpenRouterError(
                "OpenRouter replied without a message — no reply to show"
            )
        usage = (
            document.get("usage")
            if isinstance(document.get("usage"), dict)
            else {}
        )
        self.last_usage = dict(usage)
        self.last_cost_usd = cost_usd(self.model, usage)
        return ProviderResponse(
            packet_id=request.packet_id,
            content=content,
            model=self.model,
            usage=usage,
            metadata={"provider": "openrouter", "model": self.model},
        )


def provider(part: str = "talk") -> OpenRouterProvider | None:
    """The OpenRouter provider for one part, or None when no key is set.

    Returns None (never raises) when OPENROUTER_API_KEY is
    absent — that is the sockets-empty state, not an error.
    The model is that part's own (see ``model_for``).
    """
    if not (os.environ.get("OPENROUTER_API_KEY") or "").strip():
        return None
    return OpenRouterProvider(part=part)
