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
supercheap models. Testing rule (Darren, Nov 6): while
testing, the defaults are the best FREE models — $0,
verified against OpenRouter's live models list (Nov 7,
2026). Talk defaults to ``google/gemma-4-26b-a4b-it:free``
(fast: only 3.8B parameters activate per token, 262K
context); ELLE defaults to
``nvidia/nemotron-3-ultra-550b-a55b:free`` (an open
frontier-reasoning model, 55B active parameters, 1M
context — the best reasoning available among free
models); Watson defaults to ``google/gemma-4-31b-it:free``
(a 30.7B dense model with configurable thinking, 262K
context). The paid upgrade path, picked only by env var,
never by default: talk/Watson ``meta/muse-glimmer-30b``
($0.30/$1.20 per million tokens in/out — Darren's Nov 5
Elara bot model), ELLE ``deepseek/deepseek-chat-v3.1``
($0.25/$0.95 per million — a 671B hybrid reasoning
model), and the expensive upgrade
``anthropic/claude-opus-5.5`` ($4/$20 per million).
Every call records its token usage and a dollar cost
estimate (``last_usage``, ``last_cost_usd``) so a day's
reasoning pass can show what it cost in plain numbers;
a free model costs $0.00, filed as 0 — a model with no
known price reports its cost as unknown, never as zero.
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
# Testing defaults (Darren, Nov 6): the best FREE models,
# $0, each verified in OpenRouter's live models list, Nov 7,
# 2026. Talk is the fast conversational one:
# google/gemma-4-26b-a4b-it:free — instruction-tuned, only
# 3.8B parameters activate per token, 262K context. Watson
# tells in good prose: google/gemma-4-31b-it:free — a 30.7B
# dense model with configurable thinking, 262K context.
# ELLE is super reasoning, among free models: her default is
# nvidia/nemotron-3-ultra-550b-a55b:free — an open
# frontier-reasoning model, 55B active parameters out of
# 550B, 1M context, reasoning on by default. No :free
# variant was assumed for any of these: gpt-oss-120b:free,
# gpt-oss-20b:free, deepseek-v4.1-flash:free,
# deepseek-v4-flash-0731:free, qwen3.6-35b-a3b:free,
# llama-3.1-8b-instruct:free and mistral-nemo:free were all
# checked and do NOT exist in the catalog. The paid upgrade
# path is by env var only: talk/Watson meta/muse-glimmer-30b
# ($0.30/$1.20 per million), ELLE deepseek/deepseek-chat-v3.1
# ($0.25/$0.95 per million), expensive upgrade
# anthropic/claude-opus-5.5 ($4/$20 per million).
DEFAULT_MODELS = {
    "talk": "google/gemma-4-26b-a4b-it:free",
    "elle": "nvidia/nemotron-3-ultra-550b-a55b:free",
    "watson": "google/gemma-4-31b-it:free",
}
DEFAULT_MODEL = DEFAULT_MODELS["talk"]

# Price per token in US dollars (prompt, completion), from
# OpenRouter's live models list, Nov 7, 2026. Only models
# whose price was actually seen in the catalog are listed —
# a model not listed here reports its cost as unknown.
# The free testing defaults are priced (0.0, 0.0): a free
# model's call costs $0.00, filed as 0, never as unknown.
MODEL_PRICES = {
    "google/gemma-4-26b-a4b-it:free": (0.0, 0.0),
    "nvidia/nemotron-3-ultra-550b-a55b:free": (0.0, 0.0),
    "google/gemma-4-31b-it:free": (0.0, 0.0),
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
