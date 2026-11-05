from backend.arche.cartridge import CartridgeDescriptor
from backend.arche.communication_state_transition import (
    StateEvidence,
    TransitionDisposition,
    TransitionRequest,
    evaluate_transition,
)
from backend.arche.model import ModelRequest
from backend.arche.persona_communication_packet import (
    PersonaCommunicationPacketError,
    attach_persona_communication_packet,
    build_persona_communication_packet,
)


def _cartridge():
    return CartridgeDescriptor(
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


def test_authorized_state_and_cartridge_flavor_assemble_into_packet():
    decision = evaluate_transition(
        TransitionRequest(
            current_state_id="warm_host",
            candidate_state_id="compassionate_challenger",
            supporting_evidence=(StateEvidence("tribunal recommends St5", 0.9),),
            turns_in_current_state=2,
        )
    )

    packet = build_persona_communication_packet(cartridge=_cartridge(), transition=decision)

    assert decision.disposition == TransitionDisposition.ENTER
    assert packet.canonical_slot == "St5"
    assert packet.state_id == "compassionate_challenger"
    assert packet.pressure == "medium"
    assert packet.relationship_contract == "intellectual_peer"
    assert packet.voice_texture == ("measured", "load-bearing")
    assert packet.preferred_moves == ("name the weak joint",)


def test_hold_on_same_state_uses_current_state_packet():
    decision = evaluate_transition(
        TransitionRequest(
            current_state_id="grounded_anchor",
            candidate_state_id="grounded_anchor",
        )
    )

    packet = build_persona_communication_packet(cartridge=_cartridge(), transition=decision)

    assert decision.disposition == TransitionDisposition.HOLD
    assert packet.canonical_slot == "St0"
    assert packet.state_id == "grounded_anchor"
    assert packet.voice_texture == ()
    assert "modulation_applied" in packet.metadata
    assert packet.metadata["modulation_applied"] is False


def test_unauthorized_movement_cannot_be_assembled_as_active_packet():
    decision = evaluate_transition(
        TransitionRequest(
            current_state_id="warm_host",
            candidate_state_id="tactical_commander",
            supporting_evidence=(StateEvidence("weak urgency", 0.2),),
            turns_in_current_state=0,
        )
    )

    try:
        build_persona_communication_packet(cartridge=_cartridge(), transition=decision)
    except PersonaCommunicationPacketError as exc:
        assert "unauthorized state movement" in str(exc)
    else:
        raise AssertionError("expected unauthorized movement to fail")


def test_packet_attaches_to_model_request_as_first_class_field():
    decision = evaluate_transition(
        TransitionRequest(
            current_state_id="warm_host",
            candidate_state_id="compassionate_challenger",
            supporting_evidence=(StateEvidence("tribunal recommends St5", 0.9),),
            turns_in_current_state=2,
        )
    )
    packet = build_persona_communication_packet(cartridge=_cartridge(), transition=decision)
    request = attach_persona_communication_packet(ModelRequest(), packet)

    assert request.persona_communication_packet is packet
    payload = request.as_dict()
    assert payload["persona_communication_packet"]["canonical_slot"] == "St5"
    assert payload["persona_communication_packet"]["voice_texture"] == (
        "measured",
        "load-bearing",
    )
