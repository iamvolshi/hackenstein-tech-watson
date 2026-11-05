"""Model-facing persona communication packet assembly.

This module combines an authorized canonical communication state with the active
cartridge's persona modulation. It does not select or authorize state, call a model,
or mutate cartridge meaning.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .cartridge import CartridgeDescriptor, PersonaStateModulation
from .communication_state import CommunicationStateDefinition
from .communication_state_transition import TransitionDecision

PERSONA_COMMUNICATION_PACKET_VERSION = "0.1.0"


class PersonaCommunicationPacketError(ValueError):
    """Raised when packet assembly crosses an ARCHE ownership boundary."""


@dataclass(frozen=True, slots=True)
class PersonaCommunicationPacket:
    """Authorized posture plus cartridge-owned modulation for a model."""

    cartridge_id: str
    state_id: str
    canonical_slot: str
    state_name: str
    core_function: str
    closeness: str
    pressure: str
    risk_posture: str
    expressive_temperature: tuple[str, ...]
    relationship_contract: str
    engine_forbid: tuple[str, ...]
    voice_texture: tuple[str, ...] = ()
    preferred_moves: tuple[str, ...] = ()
    forbidden_moves: tuple[str, ...] = ()
    lexical_bias: tuple[str, ...] = ()
    metaphor_bias: tuple[str, ...] = ()
    humor_boundary: str | None = None
    warmth_boundary: str | None = None
    signature_phrasing: tuple[str, ...] = ()
    transition_disposition: str = "hold"
    transition_reasons: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _modulation_for_state(
    cartridge: CartridgeDescriptor,
    state: CommunicationStateDefinition,
) -> PersonaStateModulation | None:
    return cartridge.modulation_for_state(state.state_id)


def build_persona_communication_packet(
    *,
    cartridge: CartridgeDescriptor,
    transition: TransitionDecision,
) -> PersonaCommunicationPacket:
    """Assemble the model-facing packet from an authorized transition result.

    The transition decision is the authority source. The cartridge contributes
    persona-specific modulation through ``PersonaStateModulation``.
    """
    if not transition.entered and transition.from_state.state_id != transition.to_state.state_id:
        raise PersonaCommunicationPacketError(
            "cannot assemble packet for an unauthorized state movement"
        )

    state = transition.to_state if transition.entered else transition.from_state
    modulation = _modulation_for_state(cartridge, state)

    modulation_payload: dict[str, Any] = {}
    if modulation is not None:
        modulation_payload = {
            "voice_texture": modulation.voice_texture,
            "preferred_moves": modulation.preferred_moves,
            "forbidden_moves": modulation.forbidden_moves,
            "lexical_bias": modulation.lexical_bias,
            "metaphor_bias": modulation.metaphor_bias,
            "humor_boundary": modulation.humor_boundary,
            "warmth_boundary": modulation.warmth_boundary,
            "signature_phrasing": modulation.signature_phrasing,
        }

    return PersonaCommunicationPacket(
        cartridge_id=cartridge.id,
        state_id=state.state_id,
        canonical_slot=state.canonical_slot,
        state_name=state.name,
        core_function=state.core_function,
        closeness=state.closeness,
        pressure=state.pressure,
        risk_posture=state.risk_posture,
        expressive_temperature=state.expressive_temperature,
        relationship_contract=state.relationship_contract,
        engine_forbid=state.forbid,
        transition_disposition=transition.disposition.value,
        transition_reasons=transition.reasons,
        metadata={
            "packet_version": PERSONA_COMMUNICATION_PACKET_VERSION,
            "transition_support": transition.support_score,
            "transition_opposition": transition.opposition_score,
            "transition_margin": transition.margin,
            "modulation_applied": modulation is not None,
        },
        **modulation_payload,
    )


def attach_persona_communication_packet(
    model_request: Any,
    packet: PersonaCommunicationPacket,
) -> Any:
    """Attach an assembled packet to a model request without changing authority.

    ``Any`` keeps this boundary free of a circular import with ``model.py``. The
    request must expose a writable ``persona_communication_packet`` attribute.
    """
    if not hasattr(model_request, "persona_communication_packet"):
        raise PersonaCommunicationPacketError(
            "model request does not expose persona_communication_packet"
        )
    model_request.persona_communication_packet = packet
    return model_request
