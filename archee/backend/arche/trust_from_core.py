"""Build TRUST Balancer requests from Core output."""

from __future__ import annotations

from .core import CoreAssembly
from .trust_balancer import TrustBalanceRequest, TrustBalanceTrace, create_trust_balance_trace


def build_trust_request_from_core(assembly: CoreAssembly) -> TrustBalanceRequest:
    """Build a TRUST Balancer request from CoreAssembly."""
    seed = assembly.response_seed
    return TrustBalanceRequest(
        packet_id=assembly.packet_id,
        core_seed=seed.as_dict(),
        authority_context=seed.authority_context,
        constraints=seed.constraints,
        metadata={
            **assembly.metadata,
            "source": "core_assembly",
            "assembly_id": assembly.assembly_id,
        },
    )


def build_trust_trace_from_core(assembly: CoreAssembly) -> TrustBalanceTrace:
    """Build a TRUST Balancer trace from CoreAssembly."""
    request = build_trust_request_from_core(assembly)
    trace = create_trust_balance_trace(request=request)
    trace.metadata["source"] = "core_assembly"
    trace.metadata["assembly_id"] = assembly.assembly_id
    return trace
