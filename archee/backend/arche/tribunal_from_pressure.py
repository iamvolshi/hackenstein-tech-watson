"""Build Tribunal verdict structures from pressure and Whisperer output."""

from __future__ import annotations

from .governance import TribunalAuthority, TribunalMemberAuthority, TribunalVerdict
from .pressure import PressureStack
from .whisperers import WhispererField


def build_tribunal_verdict_from_pressure(
    *,
    stack: PressureStack,
    whisperers: WhispererField | None = None,
    threshold: float = 1.0,
) -> TribunalVerdict:
    """Build a structural Tribunal verdict from pressure state.

    This does not execute state changes. It only creates the authority posture
    for downstream review.
    """
    total_pressure = stack.total_pressure
    forced_transition = total_pressure >= threshold
    state_authorized = forced_transition and stack.admissible_pressure > 0

    recommendations = []
    if whisperers is not None:
        recommendations = [
            TribunalMemberAuthority(
                member=signal.whisperer,
                watched_domains=(signal.pressure_packet.domain,) if signal.pressure_packet and signal.pressure_packet.domain else (),
                recommended_state=None,
                recommended_mode=None,
                confidence=signal.confidence,
                pressure=signal.pressure_packet.value if signal.pressure_packet else 0.0,
                admissible=signal.pressure_packet.admissible if signal.pressure_packet else None,
                rationale_packet=signal.as_dict(),
            )
            for signal in whisperers.signals
        ]

    authority = TribunalAuthority(
        consensus_level=len(recommendations),
        forced_transition=forced_transition,
        state_authorized=state_authorized,
        mode_authorized=False,
        emergency_authorized=False,
        member_recommendations=recommendations,
        admissible_pressure={
            "total": total_pressure,
            "admissible": stack.admissible_pressure,
            "threshold": threshold,
        },
        metadata={"source": "pressure_stack"},
    )

    return TribunalVerdict(
        packet_id=stack.packet_id or "unknown",
        admissible=stack.admissible_pressure > 0,
        selected_state=None,
        selected_mode=None,
        authority=authority,
        metadata={"source": "pressure_stack", **stack.metadata},
    )
