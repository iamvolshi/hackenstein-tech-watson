from backend.arche.core import CoreAssembly, CoreContext, ResponseSeed
from backend.arche.core_from_tribunal import (
    build_core_assembly_from_tribunal,
    build_core_context_from_tribunal,
    build_response_seed_from_core_context,
)
from backend.arche.governance import TribunalVerdict
from backend.arche.pressure import PressurePacket, PressureStack
from backend.arche.tribunal_from_pressure import build_tribunal_verdict_from_pressure
from backend.arche.trust_balancer import TrustBalanceRequest, TrustBalanceTrace
from backend.arche.trust_from_core import build_trust_request_from_core, build_trust_trace_from_core
from backend.arche.whisperers_from_pressure import build_whisperer_field_from_pressure


def _verdict():
    stack = PressureStack(
        packet_id="packet_core_1",
        packets=[
            PressurePacket(
                source="Lord Threat",
                domain="threat",
                value=1.2,
                confidence=0.9,
                admissible=True,
            )
        ],
        total_pressure=1.2,
        admissible_pressure=1.2,
    )
    whisperers = build_whisperer_field_from_pressure(stack)
    return build_tribunal_verdict_from_pressure(stack=stack, whisperers=whisperers), whisperers


def test_tribunal_verdict_builds_core_context():
    verdict, whisperers = _verdict()

    context = build_core_context_from_tribunal(
        verdict=verdict,
        whisperers=whisperers,
        memory_context={"last_known_project": "ARCHEngine"},
    )

    assert isinstance(context, CoreContext)
    assert context.packet_id == "packet_core_1"
    assert context.tribunal_verdict is verdict
    assert context.whisperer_field is whisperers
    assert context.memory_context["last_known_project"] == "ARCHEngine"
    assert context.metadata["source"] == "tribunal_verdict"


def test_core_context_builds_response_seed():
    verdict, whisperers = _verdict()
    context = build_core_context_from_tribunal(verdict=verdict, whisperers=whisperers)

    seed = build_response_seed_from_core_context(context)

    assert isinstance(seed, ResponseSeed)
    assert seed.packet_id == "packet_core_1"
    assert seed.purpose == "authorized_response_seed"
    assert seed.constraints["admissible"] is True
    assert seed.constraints["state_authorized"] is True
    assert seed.evidence_context["tribunal_verdict"]["packet_id"] == "packet_core_1"
    assert seed.unresolved == []


def test_tribunal_verdict_builds_core_assembly():
    verdict, whisperers = _verdict()

    assembly = build_core_assembly_from_tribunal(verdict=verdict, whisperers=whisperers)

    assert isinstance(assembly, CoreAssembly)
    assert assembly.packet_id == "packet_core_1"
    assert assembly.context.tribunal_verdict is verdict
    assert assembly.response_seed.packet_id == "packet_core_1"
    assert assembly.metadata["source"] == "tribunal_verdict"


def test_core_assembly_builds_trust_request_and_trace():
    verdict, whisperers = _verdict()
    assembly = build_core_assembly_from_tribunal(verdict=verdict, whisperers=whisperers)

    request = build_trust_request_from_core(assembly)
    trace = build_trust_trace_from_core(assembly)

    assert isinstance(request, TrustBalanceRequest)
    assert request.packet_id == "packet_core_1"
    assert request.core_seed["packet_id"] == "packet_core_1"
    assert request.constraints["state_authorized"] is True
    assert request.metadata["source"] == "core_assembly"
    assert isinstance(trace, TrustBalanceTrace)
    assert trace.packet_id == "packet_core_1"
    assert trace.request.packet_id == "packet_core_1"
    assert trace.decision.authorized is True
    assert trace.metadata["source"] == "core_assembly"
