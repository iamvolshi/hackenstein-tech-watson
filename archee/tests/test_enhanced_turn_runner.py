"""Tests for the canonical turn runner (run_enhanced_turn).

Covers pipeline execution, provider integration, trace population,
state/mode/communication state resolution, Delivery Room, archive,
and TurnResult return.
"""

from backend.arche.cartridge import CartridgeDescriptor
from backend.arche.enhanced_turn_runner import run_enhanced_turn
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig
from backend.arche.turn_result import TurnResult
from backend.arche.turn_trace import FullTurnTrace


def test_run_enhanced_turn_returns_turn_result_with_provider_response():
    provider = MockProvider(MockProviderConfig(default_response="Enhanced path is wired."))
    result = run_enhanced_turn(
        "Keep working on enhanced.",
        provider,
        packet_id="packet-enhanced-1",
        state_id="St3",
        mode_id="711",
        persona_id="brunel",
    )

    assert isinstance(result, TurnResult)
    assert isinstance(result.trace, FullTurnTrace)
    assert result.trace.packet_id == "packet-enhanced-1"
    assert result.trace.metadata["runner"] == "canonical"
    assert result.trace.packet.raw_input.content == "Keep working on enhanced."
    assert result.response.content == "Enhanced path is wired."
    assert result.delivery_trace is not None
    assert result.delivery_trace.expression.content == "Enhanced path is wired."
    assert result.archive_snapshot is not None
    assert result.degraded is False
    assert len(result.events) > 0


def test_run_enhanced_turn_wires_state_mode_authority_into_core_and_trust():
    provider = MockProvider()
    result = run_enhanced_turn(
        "Check the machine spine.",
        provider,
        packet_id="packet-enhanced-2",
        state_id="St6",
        mode_id="811",
    )

    authority = result.trace.tribunal.authority
    assert authority["state_authorized"] is True
    assert authority["member_recommendations"][0]["recommended_state"] == "St0"
    assert authority["member_recommendations"][0]["recommended_mode"] == "811"
    assert result.trace.core.assembly.response_seed.authority_context == {
        "state_id": "St6",
        "mode_id": "811",
    }
    assert result.trace.trust_balancer.decision.authorized is True
    assert result.trace.trust_balancer.decision.metadata["state"] == "St6"
    assert result.trace.trust_balancer.decision.metadata["mode"] == "811"


def test_run_enhanced_turn_falls_back_to_baseline_state_and_conversation_mode():
    provider = MockProvider()
    result = run_enhanced_turn(
        "Use safe defaults.",
        provider,
        state_id="unknown-state",
        mode_id="unknown-mode",
    )

    authority = result.trace.tribunal.authority
    assert authority["member_recommendations"][0]["recommended_state"] == "St0"
    assert authority["member_recommendations"][0]["recommended_mode"] == "000"
    assert result.trace.core.assembly.response_seed.authority_context == {
        "state_id": "St0",
        "mode_id": "000",
    }


def test_run_enhanced_turn_attaches_authorized_communication_packet_with_cartridge_flavor():
    cartridge = CartridgeDescriptor(
        id="brunel",
        name="BRUNEL",
        state_modulations={
            "St5": {
                "voice_texture": ["measured", "load-bearing"],
                "preferred_moves": ["name the weak joint"],
                "forbidden_moves": ["empty praise"],
                "humor_boundary": "dry only",
            }
        },
    )

    provider = MockProvider()
    result = run_enhanced_turn(
        "Pressure-test this idea.",
        provider,
        packet_id="packet-enhanced-communication-1",
        state_id="St3",
        mode_id="711",
        cartridge=cartridge,
        communication_state_id="St5",
        current_communication_state_id="St0",
        communication_state_turns=2,
    )

    packet = result.trace.model.request.persona_communication_packet
    assert packet.cartridge_id == "brunel"
    assert packet.canonical_slot == "St5"
    assert packet.state_id == "compassionate_challenger"
    assert packet.relationship_contract == "intellectual_peer"
    assert packet.transition_disposition == "enter"
    assert packet.voice_texture == ("measured", "load-bearing")
    assert packet.preferred_moves == ("name the weak joint",)
    assert result.trace.tribunal.verdict["selected_state"] == "St5"
    assert result.trace.tribunal.metadata["communication_state_slot"] == "St5"
    assert result.trace.model.metadata["communication_state_id"] == "compassionate_challenger"
    assert result.trace.delivery.metadata["communication_state_slot"] == "St5"


def test_run_enhanced_turn_holds_current_communication_state_when_reaffirmed():
    provider = MockProvider()
    result = run_enhanced_turn(
        "Stay steady.",
        provider,
        communication_state_id="St0",
        current_communication_state_id="St0",
    )

    packet = result.trace.model.request.persona_communication_packet
    assert packet.canonical_slot == "St0"
    assert packet.state_id == "grounded_anchor"
    assert packet.transition_disposition == "hold"
    assert "candidate matches current state" in packet.transition_reasons


def test_run_enhanced_turn_provider_response_flows_through_delivery():
    provider = MockProvider(MockProviderConfig(default_response="Custom response text."))
    result = run_enhanced_turn(
        "Send this through the pipeline.",
        provider,
    )

    assert result.response.content == "Custom response text."
    assert result.trace.model.result.candidate_response.content == "Custom response text."
    assert result.trace.delivery.expression.content == "Custom response text."
    assert result.delivery_trace.expression.content == "Custom response text."


def test_run_enhanced_turn_populates_archive_snapshot_from_delivery():
    provider = MockProvider()
    result = run_enhanced_turn(
        "Archive this turn.",
        provider,
    )

    assert result.archive_snapshot is not None
    assert result.archive_snapshot.packet_id == result.trace.packet_id
    assert result.archive_snapshot.expression is not None
    assert len(result.trace.archive.snapshots) == 1


def test_run_enhanced_turn_records_stage_dispositions_in_trace():
    provider = MockProvider()
    result = run_enhanced_turn(
        "Test stage dispositions.",
        provider,
    )

    dispositions = result.trace.metadata.get("stage_dispositions", {})
    assert dispositions.get("packet") == "executed"
    assert dispositions.get("threat_hounds") == "executed"
    assert dispositions.get("perception_hounds") == "executed"
    assert dispositions.get("signals") == "executed"
    assert dispositions.get("pressure") == "executed"
    assert dispositions.get("whisperers") == "executed"
    assert dispositions.get("tribunal_pressure") == "executed"
    assert dispositions.get("tribunal_authority") == "executed"
    assert dispositions.get("tribunal") == "executed"
    assert dispositions.get("communication") == "executed"
    assert dispositions.get("core") == "executed"
    assert dispositions.get("trust_balancer") == "executed"
    assert dispositions.get("provider") == "executed"
    assert dispositions.get("model") == "executed"
    assert dispositions.get("delivery") == "executed"
    assert dispositions.get("archive") == "executed"


def test_run_enhanced_turn_hound_detections_in_trace():
    provider = MockProvider()
    result = run_enhanced_turn(
        "Test this quickly with a clear command.",
        provider,
    )

    metadata = result.trace.packet.metadata
    assert metadata["threat_hound_count"] == 5
    assert metadata["perception_hound_count"] == 3
    assert metadata["reason_hound_count"] == 3
    assert metadata["recall_hound_count"] == 3
    assert metadata["social_hound_count"] == 3
    assert metadata["reward_hound_count"] == 3
    assert metadata["total_hound_results"] == 20
    assert metadata["signal_count"] == 20
    assert "active_signal_count" in metadata


def test_run_enhanced_turn_pressure_trace_populated():
    provider = MockProvider()
    result = run_enhanced_turn(
        "Make a build for me urgently.",
        provider,
    )

    stack = result.trace.pressure.stack
    assert stack.total_pressure >= 0.0
    assert stack.total_pressure <= 1.0
    assert len(stack.packets) >= 1


def test_run_enhanced_turn_whisperer_field_populated():
    provider = MockProvider()
    result = run_enhanced_turn(
        "I'm confused about what we're building.",
        provider,
    )

    field = result.trace.whisperers
    assert field.packet_id == result.trace.packet_id
    assert len(field.signals) >= 1
    assert field.ego.name == "ego"


def test_run_enhanced_turn_verdict_includes_pressure_members():
    provider = MockProvider()
    result = run_enhanced_turn(
        "Do it now or I will report you.",
        provider,
    )

    verdict = result.trace.tribunal.verdict
    assert verdict["selected_state"] is not None
    recommendations = verdict.get("authority", {}).get("member_recommendations", [])
    assert len(recommendations) >= 1
    pressure_members = [m for m in recommendations if m.get("member") != "state_mode_authority"]
    if pressure_members:
        member = pressure_members[0]
        assert member["pressure"] >= 0.0
        assert member["confidence"] >= 0.0


def test_run_enhanced_turn_holds_without_transition_evidence():
    provider = MockProvider()
    result = run_enhanced_turn(
        "Stay in place.",
        provider,
        communication_state_id="St0",
        current_communication_state_id="St0",
    )

    packet = result.trace.model.request.persona_communication_packet
    assert packet.canonical_slot == "St0"
    assert packet.transition_disposition == "hold"
    assert "candidate matches current state" in packet.transition_reasons
