'''Tests for Assignment 015: Persona Expression Conformance and Drift Evidence.'''
import pytest
from backend.arche import evaluate_conformance, compute_response_digest, PersonaExpressionConformance, PersonaModulationFieldEvidence
import dataclasses
from backend.arche.cognitive_snapshot import PersonaModulationSnapshot


def test_response_digest_determinism():
    txt = "Hello world"
    d1 = compute_response_digest(txt)
    d2 = compute_response_digest(txt)
    assert d1 == d2
    assert d1 != compute_response_digest(txt + "!")


def test_signature_phrasing_detection():
    # Build a snapshot with signature_phrasing
    snapshot = PersonaModulationSnapshot(
        cartridge_id="c",
        cartridge_version="v",
        selected_state_id="st",
        has_modulation=True,
        voice_texture=(),
        signature_phrasing=("Hello world", "Goodbye"),
        preferred_moves=(),
        forbidden_moves=(),
        lexical_bias=(),
        metaphor_bias=(),
        humor_boundary=None,
        warmth_boundary=None,
    )
    response = "Hello world! This is a test."
    conformance = evaluate_conformance(snapshot, response)
    # Find the field result for signature_phrasing
    field = next(fr for fr in conformance.field_results if fr.field_name == "signature_phrasing")
    assert field.status == "observed"
    assert "Hello world" in field.observed_evidence
    # No false positive for missing phrase
    assert "Goodbye" not in field.observed_evidence


def test_forbidden_move_contradiction():
    snapshot = PersonaModulationSnapshot(
        cartridge_id="c",
        cartridge_version="v",
        selected_state_id="st",
        has_modulation=True,
        voice_texture=(),
        signature_phrasing=(),
        preferred_moves=(),
        forbidden_moves=("never do X",),
        lexical_bias=(),
        metaphor_bias=(),
        humor_boundary=None,
        warmth_boundary=None,
    )
    response = "We should never do X in this scenario."
    conformance = evaluate_conformance(snapshot, response)
    field = next(fr for fr in conformance.field_results if fr.field_name == "forbidden_moves")
    assert field.status == "contradicted"
    assert "never do X" in field.observed_evidence
    assert conformance.overall_status == "explicit_contradiction"


def test_lexical_bias_observed_and_not_observed():
    snapshot = PersonaModulationSnapshot(
        cartridge_id="c",
        cartridge_version="v",
        selected_state_id="st",
        has_modulation=True,
        voice_texture=(),
        signature_phrasing=(),
        preferred_moves=(),
        forbidden_moves=(),
        lexical_bias=("analytical", "precise"),
        metaphor_bias=(),
        humor_boundary=None,
        warmth_boundary=None,
    )
    response = "An analytical approach is required."
    conformance = evaluate_conformance(snapshot, response)
    field = next(fr for fr in conformance.field_results if fr.field_name == "lexical_bias")
    assert field.status == "observed"
    assert "analytical" in field.observed_evidence
    assert "precise" not in field.observed_evidence


def test_overall_status_consistent_and_mixed():
    # Consistent: only observed, no not_observed
    snapshot = PersonaModulationSnapshot(
        cartridge_id="c",
        cartridge_version="v",
        selected_state_id="st",
        has_modulation=True,
        voice_texture=(),
        signature_phrasing=("hello",),
        preferred_moves=(),
        forbidden_moves=(),
        lexical_bias=(),
        metaphor_bias=(),
        humor_boundary=None,
        warmth_boundary=None,
    )
    response = "hello"
    conformance = evaluate_conformance(snapshot, response)
    assert conformance.overall_status == "consistent"
    # Mixed: observed and not_observed
    snapshot2 = PersonaModulationSnapshot(
        cartridge_id="c",
        cartridge_version="v",
        selected_state_id="st",
        has_modulation=True,
        voice_texture=(),
        signature_phrasing=("hello", "goodbye"),
        preferred_moves=(),
        forbidden_moves=(),
        lexical_bias=("absent",),
        metaphor_bias=(),
        humor_boundary=None,
        warmth_boundary=None,
    )
    response2 = "hello"
    conformance2 = evaluate_conformance(snapshot2, response2)
    assert conformance2.overall_status == "mixed"


def test_immutability_of_conformance_and_field():
    snapshot = PersonaModulationSnapshot(
        cartridge_id="c",
        cartridge_version="v",
        selected_state_id="st",
        has_modulation=True,
        voice_texture=(),
        signature_phrasing=(),
        preferred_moves=(),
        forbidden_moves=(),
        lexical_bias=(),
        metaphor_bias=(),
        humor_boundary=None,
        warmth_boundary=None,
    )
    conformance = evaluate_conformance(snapshot, "test")
    with pytest.raises(dataclasses.FrozenInstanceError):
        conformance.overall_status = "changed"
    field = conformance.field_results[0]
    with pytest.raises(dataclasses.FrozenInstanceError):
        field.status = "changed"


def test_serialization_roundtrip():
    snapshot = PersonaModulationSnapshot(
        cartridge_id="c",
        cartridge_version="v",
        selected_state_id="st",
        has_modulation=True,
        voice_texture=("crisp",),
        signature_phrasing=("hello",),
        preferred_moves=("move1",),
        forbidden_moves=(),
        lexical_bias=(),
        metaphor_bias=(),
        humor_boundary=None,
        warmth_boundary=None,
    )
    conformance = evaluate_conformance(snapshot, "hello")
    d = conformance.as_dict()
    restored = PersonaExpressionConformance.from_dict(d)
    assert restored == conformance
    # Ensure dict is mutable without affecting original
    d["overall_status"] = "tampered"
    assert restored.overall_status != "tampered"


def test_runtime_integration_conformance_present():
    from backend.arche.enhanced_turn_runner import run_enhanced_turn
    from backend.arche.cartridge import CartridgeDescriptor, PersonaStateModulation
    from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig
    # Cartridge with simple modulation
    desc = CartridgeDescriptor(
        id="test-cart",
        state_modulations={
            "grounded_anchor": PersonaStateModulation(
                signature_phrasing=("hello",),
                forbidden_moves=("never do X",),
            )
        },
    )
    provider = MockProvider(MockProviderConfig(default_response="hello"))
    result = run_enhanced_turn(
        user_text="test",
        provider=provider,
        cartridge=desc,
        packet_id="fixed-pkt",
    )
    assert result.persona_expression_conformance is not None
    # Verify that conformance reflects the response content
    conf = result.persona_expression_conformance
    assert conf.response_digest == compute_response_digest("hello")
    # Should be consistent (observed signature, no forbidden)
    assert conf.overall_status == "consistent"


def test_replay_determinism():
    from backend.arche.cognitive_snapshot import PersonaModulationSnapshot
    snapshot = PersonaModulationSnapshot(
        cartridge_id="c",
        cartridge_version="v",
        selected_state_id="st",
        has_modulation=True,
        voice_texture=(),
        signature_phrasing=("hello",),
        preferred_moves=(),
        forbidden_moves=(),
        lexical_bias=(),
        metaphor_bias=(),
        humor_boundary=None,
        warmth_boundary=None,
    )
    response = "hello"
    c1 = evaluate_conformance(snapshot, response)
    c2 = evaluate_conformance(snapshot, response)
    assert c1 == c2
    assert c1.as_dict() == c2.as_dict()


def test_legacy_no_modulation_conformance():
    # No modulation snapshot (has_modulation=False)
    snapshot = PersonaModulationSnapshot(
        cartridge_id="c",
        cartridge_version="v",
        selected_state_id="st",
        has_modulation=False,
        voice_texture=(),
        signature_phrasing=(),
        preferred_moves=(),
        forbidden_moves=(),
        lexical_bias=(),
        metaphor_bias=(),
        humor_boundary=None,
        warmth_boundary=None,
    )
    conformance = evaluate_conformance(snapshot, "any response")
    assert conformance.overall_status == "no_modulation"
    # All fields should be not_applicable or indeterminate
    for fr in conformance.field_results:
        assert fr.status in {"not_applicable", "indeterminate"}
