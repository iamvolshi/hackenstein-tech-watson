from backend.arche.core_from_tribunal import build_core_assembly_from_tribunal
from backend.arche.model import ModelRequest, ModelTrace
from backend.arche.model_from_trust import build_model_request_from_trust, build_model_trace_from_trust
from backend.arche.state_mode import StateModeAuthority, default_modes, default_states
from backend.arche.tribunal_from_state import build_tribunal_authority_from_state
from backend.arche.trust_balancer import TrustBalanceTrace
from backend.arche.trust_from_core import build_trust_trace_from_core
from backend.arche.verdict_from_authority import build_tribunal_verdict_from_authority


def _authorized_core_assembly():
    states = {state.state_id: state for state in default_states()}
    modes = {mode.mode_id: mode for mode in default_modes()}
    authority = StateModeAuthority(
        state=states["St7"],
        mode=modes["811"],
        authorized=True,
        source="operator_override",
        confidence=1.0,
        pressure=0.5,
        metadata={"handoff": "state_authority_to_model"},
    )
    tribunal_authority = build_tribunal_authority_from_state(authority)
    verdict = build_tribunal_verdict_from_authority(tribunal_authority, packet_id="packet_state_model_1")
    return build_core_assembly_from_tribunal(verdict=verdict)


def test_state_authority_can_reach_trust_trace_and_model_request():
    assembly = _authorized_core_assembly()

    trust_trace = build_trust_trace_from_core(assembly)
    model_request = build_model_request_from_trust(trust_trace)

    assert isinstance(trust_trace, TrustBalanceTrace)
    assert isinstance(model_request, ModelRequest)
    assert trust_trace.packet_id == "packet_state_model_1"
    assert model_request.packet_id == "packet_state_model_1"
    assert model_request.trust_decision is trust_trace.decision
    assert model_request.constraints["authorized"] is True
    assert model_request.status == "authorized"
    assert model_request.metadata["source"] == "trust_balance_trace"
    assert model_request.metadata["assembly_id"] == assembly.assembly_id


def test_state_authority_can_reach_model_trace():
    assembly = _authorized_core_assembly()

    trust_trace = build_trust_trace_from_core(assembly)
    model_trace = build_model_trace_from_trust(trust_trace)

    assert isinstance(model_trace, ModelTrace)
    assert model_trace.packet_id == "packet_state_model_1"
    assert model_trace.request.packet_id == "packet_state_model_1"
    assert model_trace.request.trust_decision is trust_trace.decision
    assert model_trace.metadata["source"] == "trust_balance_trace"
    assert model_trace.metadata["trust_decision_id"] == trust_trace.decision.decision_id
