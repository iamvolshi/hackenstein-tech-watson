"""ELLE's grey list — file during turns, reason once a day.

Darren's rulings, Nov 6: ELLE does NOT call the model per
turn or every few minutes. She builds a grey list of the
uncertain / not-known / unverified items and reasons over
it once a day, in one batched pass. The pass reports what
it cost (tokens in/out, dollars), and with cheap models
that should be pennies. All HTTP here is mocked — no live
OpenRouter call, no real key anywhere; test keys are
obviously fake ("test-key").
"""
import json

import pytest

from scribe.grey_list import GreyList
from scribe.interface import ScribeInterface
from scribe.openrouter_provider import OpenRouterProvider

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


def _clear_model_env(monkeypatch):
    for name in (
        "OPENROUTER_API_KEY",
        "OPENROUTER_MODEL",
        "OPENROUTER_MODEL_TALK",
        "OPENROUTER_MODEL_ELLE",
        "OPENROUTER_MODEL_WATSON",
    ):
        monkeypatch.delenv(name, raising=False)


def _fake_pass(monkeypatch, calls, content, usage=None):
    """Monkeypatch urlopen to answer with ``content``, counting calls."""

    def _urlopen(request, timeout=None):
        calls.append(json.loads(request.data.decode("utf-8")))
        return _FakeHTTPResponse({
            "choices": [{"message": {"content": content}}],
            "usage": usage or {"prompt_tokens": 1000, "completion_tokens": 200},
            "model": "fake-model",
        })

    monkeypatch.setattr(
        "scribe.openrouter_provider.urllib.request.urlopen", _urlopen
    )


def _elle_provider(monkeypatch):
    _clear_model_env(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)
    return OpenRouterProvider(part="elle")


# ------------------------------------------------------------------
# The list itself: add, dedupe, stay open until settled
# ------------------------------------------------------------------

def test_grey_items_accumulate_and_dedupe(tmp_path):
    grey = GreyList(tmp_path / "data")
    first = grey.add("is the rota pinned for Friday?", source="talk")
    assert first["already_listed"] is False
    assert first["status"] == "grey"
    grey.add("somebody said the rota moved", source="talk")
    assert len(grey.open_items()) == 2
    # The same unresolved text is filed once, not twice.
    again = grey.add("is the rota pinned for Friday?", source="talk")
    assert again["already_listed"] is True
    assert again["id"] == first["id"]
    assert len(grey.open_items()) == 2


def test_add_needs_text(tmp_path):
    grey = GreyList(tmp_path / "data")
    with pytest.raises(ValueError, match="needs some text"):
        grey.add("   ", source="talk")


# ------------------------------------------------------------------
# The pass: empty means no call; one list means one call
# ------------------------------------------------------------------

def test_empty_grey_list_makes_no_call(monkeypatch, tmp_path):
    provider = _elle_provider(monkeypatch)
    calls = []
    _fake_pass(monkeypatch, calls, content="")
    grey = GreyList(tmp_path / "data")
    result = grey.reason_over(provider)
    assert result["called"] is False
    assert result["cost_usd"] == 0.0
    assert result["prompt_tokens"] == 0
    assert calls == []


def test_no_provider_is_a_plain_refusal_not_a_fake_pass(tmp_path):
    grey = GreyList(tmp_path / "data")
    grey.add("is the rota pinned for Friday?", source="talk")
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        grey.reason_over(None)


def test_one_pass_calls_once_and_files_verdicts_and_cost(monkeypatch, tmp_path):
    provider = _elle_provider(monkeypatch)
    assert provider.model == "deepseek/deepseek-chat-v3.1"
    grey = GreyList(tmp_path / "data")
    first = grey.add("the rota is pinned for Friday", source="talk")
    second = grey.add("somebody said the rota moved to Monday", source="talk")
    third = grey.add("did the lighthouse keeper quit?", source="talk")
    calls = []
    _fake_pass(
        monkeypatch, calls,
        content=(
            f"SETTLED: {first['id']} - the rota stands for Friday\n"
            f"STAYS GREY: {second['id']} - hearsay, nothing on record\n"
            # Third item is not mentioned at all: it stays grey.
        ),
        usage={"prompt_tokens": 1000, "completion_tokens": 200},
    )
    result = grey.reason_over(provider)
    # Exactly one call, over the whole list, with ELLE's model.
    assert result["called"] is True
    assert len(calls) == 1
    assert calls[0]["model"] == "deepseek/deepseek-chat-v3.1"
    body_text = calls[0]["messages"][1]["content"]
    assert first["id"] in body_text
    assert second["id"] in body_text
    assert third["id"] in body_text
    # Verdicts: one settled, two stayed grey.
    assert result["settled"] == [first["id"]]
    assert result["stayed_grey"] == [second["id"], third["id"]]
    # Lessons are derived, never facts.
    assert result["lessons"] == [{
        "item_id": first["id"],
        "lesson": "the rota stands for Friday",
        "derived": True,
    }]
    # Cost in plain numbers: 1000 in at $0.25/M, 200 out at $0.95/M.
    assert result["prompt_tokens"] == 1000
    assert result["completion_tokens"] == 200
    assert result["cost_usd"] == pytest.approx(0.00025 + 0.00019)
    # The settled item leaves the open list; the grey stay on it.
    assert [item["id"] for item in grey.open_items()] == [
        second["id"], third["id"],
    ]
    # The pass itself is on record, with its cost.
    passes = grey.passes()
    assert len(passes) == 1
    assert passes[0]["model"] == "deepseek/deepseek-chat-v3.1"
    assert passes[0]["cost_usd"] == pytest.approx(0.00044)
    assert passes[0]["lessons"][0]["derived"] is True


def test_second_pass_only_reasons_over_what_is_still_grey(
    monkeypatch, tmp_path
):
    provider = _elle_provider(monkeypatch)
    grey = GreyList(tmp_path / "data")
    first = grey.add("the rota is pinned for Friday", source="talk")
    second = grey.add("somebody said the rota moved", source="talk")
    calls = []
    _fake_pass(
        monkeypatch, calls,
        content=f"SETTLED: {first['id']} - the rota stands for Friday\n",
    )
    grey.reason_over(provider)
    calls.clear()
    _fake_pass(
        monkeypatch, calls,
        content=f"SETTLED: {second['id']} - the rota moved, confirmed\n",
    )
    result = grey.reason_over(provider)
    assert len(calls) == 1
    # Only the still-grey item went into the second pass.
    assert first["id"] not in calls[0]["messages"][1]["content"]
    assert second["id"] in calls[0]["messages"][1]["content"]
    assert result["settled"] == [second["id"]]
    assert grey.open_items() == []
    assert len(grey.passes()) == 2


# ------------------------------------------------------------------
# Talk never calls ELLE's model; a cannot-answer files grey
# ------------------------------------------------------------------

def test_talk_never_calls_the_elle_model(monkeypatch, tmp_path):
    _clear_model_env(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)
    monkeypatch.setenv("OPENROUTER_MODEL_TALK", "talk/model")
    monkeypatch.setenv("OPENROUTER_MODEL_ELLE", "elle/model")
    calls = []

    def _urlopen(request, timeout=None):
        calls.append(json.loads(request.data.decode("utf-8")))
        return _FakeHTTPResponse({
            "choices": [{"message": {"content": "a live-sounding reply"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 20},
            "model": "fake-model",
        })

    monkeypatch.setattr(
        "scribe.openrouter_provider.urllib.request.urlopen", _urlopen
    )
    iface = ScribeInterface(tmp_path / "data")
    result = iface.talk("when does the lighthouse keeper retire?")
    # One call only, and it is the talk model — ELLE's model
    # is never called during a turn.
    assert len(calls) == 1
    assert calls[0]["model"] == "talk/model"
    assert all(call["model"] != "elle/model" for call in calls)
    # Nothing in the record settles the question, so the turn
    # filed it grey — with no model call to do it.
    assert result["cannot_answer"] is True
    assert result["grey_items_open"] == 1
    assert iface.grey.open_items()[0]["text"] == \
        "when does the lighthouse keeper retire?"
    assert iface.grey.open_items()[0]["source"] == "talk"


def test_reason_grey_list_needs_a_key(monkeypatch, tmp_path):
    _clear_model_env(monkeypatch)
    iface = ScribeInterface(tmp_path / "data")
    iface.grey.add("is the rota pinned for Friday?", source="talk")
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        iface.reason_grey_list()


def test_close_day_runs_the_pass_and_reports_its_cost(
    monkeypatch, tmp_path
):
    _clear_model_env(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)
    calls = []
    item_id = None

    def _urlopen(request, timeout=None):
        calls.append(json.loads(request.data.decode("utf-8")))
        # The grey pass judges the one item; anything else is
        # the talk model answering (not used here).
        return _FakeHTTPResponse({
            "choices": [{"message": {
                "content": f"SETTLED: {item_id} - the rota stands\n",
            }}],
            "usage": {"prompt_tokens": 500, "completion_tokens": 100},
            "model": "fake-model",
        })

    monkeypatch.setattr(
        "scribe.openrouter_provider.urllib.request.urlopen", _urlopen
    )
    iface = ScribeInterface(tmp_path / "data")
    item = iface.grey.add("the rota is pinned for Friday", source="talk")
    item_id = item["id"]
    closed = iface.close_day_button()
    grey_pass = closed["grey_pass"]
    assert grey_pass["called"] is True
    assert grey_pass["model"] == "deepseek/deepseek-chat-v3.1"
    assert grey_pass["settled"] == [item["id"]]
    assert grey_pass["cost_usd"] == pytest.approx(0.000125 + 0.000095)
    assert iface.grey.open_items() == []


def test_close_day_still_closes_with_no_key(monkeypatch, tmp_path):
    _clear_model_env(monkeypatch)
    iface = ScribeInterface(tmp_path / "data")
    iface.grey.add("the rota is pinned for Friday", source="talk")
    closed = iface.close_day_button()
    # The close lands; the pass just says it did not run.
    assert closed["grey_pass"]["called"] is False
    assert "OPENROUTER_API_KEY" in closed["grey_pass"]["reason"]
    assert len(iface.grey.open_items()) == 1
