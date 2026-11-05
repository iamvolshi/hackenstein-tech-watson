"""Tests for the minimal engine-owned session context policy.

Covers the SessionContextPolicy value type (default / validation), its use in
request assembly and run_session_turn, precedence when both context_policy and
history_limit are given, safe failures for bad values/objects, cartridge-default
independence, and MockProvider determinism.
"""

from __future__ import annotations

import pytest

from backend.arche.ARCHEngine import ARCHEngine
from backend.arche.cartridge import CartridgeDescriptor
from backend.arche.cartridge_registry import CartridgeRegistry
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig
from backend.arche.session_context import (
    SessionContextPolicy,
    SessionContextPolicyError,
    resolve_history_limit,
)


def _engine() -> ARCHEngine:
    engine = ARCHEngine()
    engine.boot()
    return engine


def _provider() -> MockProvider:
    return MockProvider(MockProviderConfig(echo_prompt=True))


def _seed(engine: ARCHEngine, session_id: str, messages: list[str]) -> None:
    provider = _provider()
    for message in messages:
        engine.run_session_turn(session_id, message, provider)


# --- policy value type -------------------------------------------------------


def test_default_policy_has_history_limit_zero():
    assert SessionContextPolicy().history_limit == 0


def test_policy_accepts_positive_history_limit():
    assert SessionContextPolicy(history_limit=3).history_limit == 3


@pytest.mark.parametrize("bad", [-1, -10])
def test_policy_rejects_negative_history_limit(bad):
    with pytest.raises(SessionContextPolicyError):
        SessionContextPolicy(history_limit=bad)


@pytest.mark.parametrize("bad", ["2", 1.5, None])
def test_policy_rejects_non_int_history_limit(bad):
    with pytest.raises(SessionContextPolicyError):
        SessionContextPolicy(history_limit=bad)


def test_policy_rejects_bool_history_limit():
    with pytest.raises(SessionContextPolicyError):
        SessionContextPolicy(history_limit=True)


def test_policy_error_is_value_error():
    assert issubclass(SessionContextPolicyError, ValueError)


# --- resolver precedence -----------------------------------------------------


def test_resolver_defaults_to_zero():
    assert resolve_history_limit() == 0


def test_resolver_uses_policy_when_no_explicit_limit():
    assert resolve_history_limit(context_policy=SessionContextPolicy(history_limit=2)) == 2


def test_resolver_explicit_limit_overrides_policy():
    resolved = resolve_history_limit(
        history_limit=1, context_policy=SessionContextPolicy(history_limit=5)
    )
    assert resolved == 1


def test_resolver_rejects_invalid_policy_object():
    with pytest.raises(SessionContextPolicyError):
        resolve_history_limit(context_policy=object())


# --- assembly integration ----------------------------------------------------


def test_assemble_accepts_context_policy():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    _seed(engine, session.session_id, ["first", "second"])

    request = engine.assemble_session_request(
        session.session_id, "third", context_policy=SessionContextPolicy(history_limit=1)
    )

    assert "User: second" in request.prompt
    assert "User: first" not in request.prompt


def test_default_policy_includes_no_prior_turns():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    _seed(engine, session.session_id, ["first"])

    request = engine.assemble_session_request(
        session.session_id, "second", context_policy=SessionContextPolicy()
    )

    assert "Conversation so far:" not in request.prompt


def test_existing_history_limit_argument_still_works():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    _seed(engine, session.session_id, ["first", "second"])

    request = engine.assemble_session_request(session.session_id, "third", history_limit=1)

    assert "User: second" in request.prompt
    assert "User: first" not in request.prompt


def test_explicit_history_limit_overrides_context_policy_in_assembly():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    _seed(engine, session.session_id, ["first", "second", "third"])

    request = engine.assemble_session_request(
        session.session_id,
        "fourth",
        history_limit=1,
        context_policy=SessionContextPolicy(history_limit=3),
    )

    # history_limit=1 wins over policy's 3.
    assert "User: third" in request.prompt
    assert "User: first" not in request.prompt


def test_run_session_turn_accepts_context_policy():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    provider = _provider()
    engine.run_session_turn(session.session_id, "first", provider)

    response = engine.run_session_turn(
        session.session_id,
        "second",
        provider,
        context_policy=SessionContextPolicy(history_limit=1),
    )

    assert "User: first" in response.content


def test_invalid_context_policy_object_fails_safely():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    with pytest.raises(SessionContextPolicyError):
        engine.assemble_session_request(
            session.session_id, "hello", context_policy="not-a-policy"
        )


def test_cartridge_defaults_still_work_with_context_policy():
    descriptor = CartridgeDescriptor(
        id="brunel",
        name="Brunel",
        system_prompt="You are Brunel.",
        default_temperature=0.3,
        default_max_tokens=128,
    )
    registry = CartridgeRegistry()
    registry.register(descriptor)
    engine = ARCHEngine(registry=registry)
    engine.boot()
    session = engine.create_session(cartridge_id="brunel")
    _seed(engine, session.session_id, ["first"])

    request = engine.assemble_session_request(
        session.session_id, "second", context_policy=SessionContextPolicy(history_limit=1)
    )

    assert request.system_prompt.startswith("You are Brunel.")
    assert "[State: Grounded Anchor]" in request.system_prompt
    assert request.temperature == 0.3
    assert request.max_tokens == 128


def test_mock_turn_remains_deterministic_with_policy():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    provider = _provider()
    engine.run_session_turn(session.session_id, "seed", provider)

    policy = SessionContextPolicy(history_limit=1)
    r1 = engine.assemble_session_request(session.session_id, "again", context_policy=policy)
    r2 = engine.assemble_session_request(session.session_id, "again", context_policy=policy)
    first = provider.generate(r1)
    second = provider.generate(r2)

    assert first.metadata["no_api_call"] is True
    assert first.content == second.content
