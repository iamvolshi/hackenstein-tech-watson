"""OpenRouter plugged into Scribe's model sockets — per part.

Different models for different parts (Darren, Nov 6): talk
is fast and conversational, ELLE is super reasoning, Watson
tells in good prose. Each part has its own env var, falling
back to OPENROUTER_MODEL, then to its own default. The key
comes from the environment only. All HTTP here is mocked —
no live OpenRouter call, no real key anywhere; test keys are
obviously fake ("test-key").
"""
import json
import urllib.error

import pytest

from scribe.interface import ScribeInterface
from scribe.model_sockets import (
    elle_socket,
    status as sockets_status,
    talk_socket,
    watson_socket,
)
from scribe.openrouter_provider import (
    DEFAULT_MODELS,
    ENDPOINT,
    OpenRouterError,
    OpenRouterProvider,
    ProviderRequest,
    cost_usd,
    model_for,
    provider,
)

FAKE_KEY = "test-key"


class _FakeHTTPResponse:
    """A canned urlopen reply: JSON bytes, context-manager shape."""

    def __init__(self, document):
        self._raw = json.dumps(document).encode("utf-8")

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _fake_ok(monkeypatch, seen, content="hello from the model"):
    """Monkeypatch urlopen to return one canned reply, recording the request."""

    def _urlopen(request, timeout=None):
        seen["request"] = request
        return _FakeHTTPResponse({
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 2},
            "model": "fake-model",
        })

    monkeypatch.setattr(
        "scribe.openrouter_provider.urllib.request.urlopen", _urlopen
    )


def _clear_model_env(monkeypatch):
    for name in (
        "OPENROUTER_API_KEY",
        "OPENROUTER_MODEL",
        "OPENROUTER_MODEL_TALK",
        "OPENROUTER_MODEL_ELLE",
        "OPENROUTER_MODEL_WATSON",
    ):
        monkeypatch.delenv(name, raising=False)


def _request(prompt="hi", system="cartridge says hello"):
    return ProviderRequest(packet_id="p1", prompt=prompt, system_prompt=system)


# ------------------------------------------------------------------
# The provider itself: key, endpoint, model, errors
# ------------------------------------------------------------------

def test_no_key_refuses_to_construct(monkeypatch):
    _clear_model_env(monkeypatch)
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        OpenRouterProvider()
    assert provider() is None
    assert provider("elle") is None


def test_provider_posts_to_openrouter_with_auth(monkeypatch):
    _clear_model_env(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)
    seen = {}
    _fake_ok(monkeypatch, seen)
    made = OpenRouterProvider()
    response = made.generate(_request())
    assert response.content == "hello from the model"
    assert response.model == DEFAULT_MODELS["talk"]
    request = seen["request"]
    assert request.full_url == ENDPOINT
    assert request.get_method() == "POST"
    # Auth header is present — its value is never asserted.
    assert request.get_header("Authorization") is not None
    assert request.get_header("Authorization").startswith("Bearer ")
    body = json.loads(request.data.decode("utf-8"))
    assert body["model"] == DEFAULT_MODELS["talk"]
    assert body["messages"][0] == {
        "role": "system", "content": "cartridge says hello",
    }
    assert body["messages"][1] == {"role": "user", "content": "hi"}


def test_http_errors_surface_plainly_never_faked(monkeypatch):
    _clear_model_env(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)

    def _fail(request, timeout=None):
        raise urllib.error.HTTPError(
            ENDPOINT, 401, "Unauthorized", {}, None
        )

    monkeypatch.setattr(
        "scribe.openrouter_provider.urllib.request.urlopen", _fail
    )
    with pytest.raises(OpenRouterError, match="HTTP 401"):
        OpenRouterProvider().generate(_request())

    def _rate_limited(request, timeout=None):
        raise urllib.error.HTTPError(
            ENDPOINT, 429, "Too Many Requests", {}, None
        )

    monkeypatch.setattr(
        "scribe.openrouter_provider.urllib.request.urlopen", _rate_limited
    )
    with pytest.raises(OpenRouterError, match="HTTP 429"):
        OpenRouterProvider().generate(_request())


def test_reply_without_a_message_is_an_error(monkeypatch):
    _clear_model_env(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)

    def _empty(request, timeout=None):
        return _FakeHTTPResponse({"choices": []})

    monkeypatch.setattr(
        "scribe.openrouter_provider.urllib.request.urlopen", _empty
    )
    with pytest.raises(OpenRouterError, match="without a message"):
        OpenRouterProvider().generate(_request())


# ------------------------------------------------------------------
# Per-part models: own env var, shared fallback, own default
# ------------------------------------------------------------------

def test_model_for_part_specific_env_wins(monkeypatch):
    _clear_model_env(monkeypatch)
    monkeypatch.setenv("OPENROUTER_MODEL", "shared/model")
    monkeypatch.setenv("OPENROUTER_MODEL_TALK", "talk/model")
    monkeypatch.setenv("OPENROUTER_MODEL_ELLE", "elle/model")
    monkeypatch.setenv("OPENROUTER_MODEL_WATSON", "watson/model")
    assert model_for("talk") == "talk/model"
    assert model_for("elle") == "elle/model"
    assert model_for("watson") == "watson/model"


def test_model_for_falls_back_to_shared_then_default(monkeypatch):
    _clear_model_env(monkeypatch)
    # Nothing set: each part gets its own default.
    assert model_for("talk") == DEFAULT_MODELS["talk"]
    assert model_for("elle") == DEFAULT_MODELS["elle"]
    assert model_for("watson") == DEFAULT_MODELS["watson"]
    # Shared set, part vars unset: every part takes the shared one.
    monkeypatch.setenv("OPENROUTER_MODEL", "shared/model")
    assert model_for("talk") == "shared/model"
    assert model_for("elle") == "shared/model"
    assert model_for("watson") == "shared/model"
    # Part var beats the shared one for that part only.
    monkeypatch.setenv("OPENROUTER_MODEL_ELLE", "elle/model")
    assert model_for("elle") == "elle/model"
    assert model_for("talk") == "shared/model"


def test_elle_default_is_the_reasoning_model(monkeypatch):
    _clear_model_env(monkeypatch)
    # ELLE is super reasoning, among FREE models (Darren's
    # testing rule, Nov 6): her default is Nemotron 3 Ultra
    # (free) — an open frontier-reasoning model, 55B active
    # parameters, 1M context, verified in OpenRouter's live
    # catalog, Nov 7, 2026. Never the fast talk default,
    # never the expensive Opus upgrade.
    assert model_for("elle") == "nvidia/nemotron-3-ultra-550b-a55b:free"
    assert model_for("elle") != model_for("talk")
    assert model_for("talk") == "google/gemma-4-26b-a4b-it:free"
    assert model_for("watson") == "google/gemma-4-31b-it:free"


def test_cost_usd_from_known_prices(monkeypatch):
    # The free testing defaults cost $0.00, filed as 0 —
    # never None, never a fake number.
    usage = {"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000}
    assert cost_usd("google/gemma-4-26b-a4b-it:free", usage) == 0.0
    assert cost_usd("nvidia/nemotron-3-ultra-550b-a55b:free", usage) == 0.0
    assert cost_usd("google/gemma-4-31b-it:free", usage) == 0.0
    # The paid upgrade path, for comparison only:
    # $0.30/$1.20 per million for glimmer, $0.25/$0.95 for
    # DeepSeek V3.1 — the live catalog prices, Nov 7, 2026.
    assert cost_usd("meta/muse-glimmer-30b", usage) == pytest.approx(1.50)
    assert cost_usd("deepseek/deepseek-chat-v3.1", usage) == pytest.approx(1.20)
    # The expensive upgrade, for comparison only: $4/$20 per M.
    assert cost_usd("anthropic/claude-opus-5.5", usage) == pytest.approx(24.0)


def test_cost_usd_unknown_when_it_cannot_be_known():
    # Unknown model or missing tokens: None — never zero,
    # never a guess.
    usage = {"prompt_tokens": 100, "completion_tokens": 50}
    assert cost_usd("some/model-nobody-priced", usage) is None
    assert cost_usd("meta/muse-glimmer-30b", None) is None
    assert cost_usd("meta/muse-glimmer-30b", {"prompt_tokens": 100}) is None
    assert cost_usd("meta/muse-glimmer-30b", {}) is None


def test_provider_records_usage_and_cost(monkeypatch):
    _clear_model_env(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)
    seen = {}
    _fake_ok(monkeypatch, seen)
    made = OpenRouterProvider(part="elle")
    assert made.model == "nvidia/nemotron-3-ultra-550b-a55b:free"
    made.generate(_request())
    assert made.last_usage == {"prompt_tokens": 1, "completion_tokens": 2}
    # A free model: 1 prompt token + 2 completion tokens at $0.
    assert made.last_cost_usd == 0.0


def test_sockets_report_each_part_separately(monkeypatch):
    _clear_model_env(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)
    monkeypatch.setenv("OPENROUTER_MODEL_TALK", "talk/model")
    monkeypatch.setenv("OPENROUTER_MODEL_ELLE", "elle/model")
    monkeypatch.setenv("OPENROUTER_MODEL_WATSON", "watson/model")
    assert talk_socket().model == "talk/model"
    assert elle_socket().model == "elle/model"
    assert watson_socket().model == "watson/model"
    state = sockets_status()
    assert state["sockets"] == "openrouter"
    assert state["talk_provider"] == "openrouter:talk/model"
    assert state["elle_provider"] == "openrouter:elle/model"
    assert state["watson_provider"] == "openrouter:watson/model"


def test_sockets_empty_without_a_key(monkeypatch):
    _clear_model_env(monkeypatch)
    assert talk_socket() is None
    assert elle_socket() is None
    assert watson_socket() is None
    state = sockets_status()
    assert state["sockets"] == "empty"
    assert state["talk_provider"] is None
    assert state["elle_provider"] is None
    assert state["watson_provider"] is None
    assert "OPENROUTER_API_KEY" in state["reason"]


# ------------------------------------------------------------------
# Talk: the provider that answers, labelled; mock when absent
# ------------------------------------------------------------------

def test_talk_uses_openrouter_and_labels_it(monkeypatch, tmp_path):
    _clear_model_env(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)
    monkeypatch.setenv("OPENROUTER_MODEL_TALK", "talk/model")
    seen = {}
    _fake_ok(monkeypatch, seen, content="a live-sounding reply")
    iface = ScribeInterface(tmp_path / "data")
    result = iface.talk("the amber lighthouse rota is pinned for Friday")
    assert result["reply"] == "a live-sounding reply"
    assert result["provider"] == "openrouter:talk/model"
    assert result["kid"]
    assert result["katie_event_id"]
    # The mocked call went to OpenRouter with the talk model.
    body = json.loads(seen["request"].data.decode("utf-8"))
    assert body["model"] == "talk/model"


def test_talk_stays_mock_labelled_without_a_key(monkeypatch, tmp_path):
    _clear_model_env(monkeypatch)
    iface = ScribeInterface(tmp_path / "data")
    result = iface.talk("the amber lighthouse rota is pinned for Friday")
    assert result["provider"] == "mock — no model wired"
    assert result["reply"]


def test_talk_surfaces_openrouter_errors_not_mock(monkeypatch, tmp_path):
    _clear_model_env(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)

    def _fail(request, timeout=None):
        raise urllib.error.HTTPError(ENDPOINT, 401, "Unauthorized", {}, None)

    monkeypatch.setattr(
        "scribe.openrouter_provider.urllib.request.urlopen", _fail
    )
    iface = ScribeInterface(tmp_path / "data")
    with pytest.raises(OpenRouterError, match="HTTP 401"):
        iface.talk("the amber lighthouse rota is pinned for Friday")
