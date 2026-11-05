"""Build tribunal authority views from state/mode authority candidates."""

from __future__ import annotations

from .governance import TribunalAuthority, TribunalMemberAuthority
from .state_mode import StateModeAuthority


def build_tribunal_authority_from_state(authority: StateModeAuthority) -> TribunalAuthority:
    """Build an inert tribunal authority view from a state/mode authority candidate."""
    recommended_state = authority.state.state_id if authority.state else None
    recommended_mode = authority.mode.mode_id if authority.mode else None

    member = TribunalMemberAuthority(
        member="state_mode_authority",
        watched_domains=("state", "mode"),
        recommended_state=recommended_state,
        recommended_mode=recommended_mode,
        confidence=authority.confidence,
        pressure=authority.pressure,
        admissible=authority.authorized,
        rationale_packet={
            **authority.metadata,
            "source": authority.source,
            "recommended_state": recommended_state,
            "recommended_mode": recommended_mode,
        },
    )

    return TribunalAuthority(
        consensus_level=1 if authority.authorized else 0,
        forced_transition=False,
        state_authorized=authority.authorized,
        mode_authorized=authority.authorized,
        emergency_authorized=False,
        member_recommendations=[member],
        admissible_pressure={
            "state_mode_authority": authority.pressure,
        },
        metadata={
            **authority.metadata,
            "source": "state_mode_authority",
            "authority_source": authority.source,
        },
    )


def build_tribunal_authorities_from_states(authorities: list[StateModeAuthority]) -> list[TribunalAuthority]:
    """Build inert tribunal authority views from state/mode authority candidates."""
    return [build_tribunal_authority_from_state(authority) for authority in authorities]
