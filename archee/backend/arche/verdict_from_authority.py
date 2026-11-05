"""Build tribunal verdicts from tribunal authority views."""

from __future__ import annotations

from .governance import TribunalAuthority, TribunalVerdict


def build_tribunal_verdict_from_authority(
    authority: TribunalAuthority,
    *,
    packet_id: str,
) -> TribunalVerdict:
    """Package tribunal authority into a verdict without executing governance."""
    selected_state = None
    selected_mode = None
    if authority.member_recommendations:
        first = authority.member_recommendations[0]
        selected_state = first.recommended_state
        selected_mode = first.recommended_mode

    return TribunalVerdict(
        packet_id=packet_id,
        admissible=authority.state_authorized or authority.mode_authorized,
        selected_state=selected_state if authority.state_authorized else None,
        selected_mode=selected_mode if authority.mode_authorized else None,
        authority=authority,
        metadata={
            **authority.metadata,
            "source": "tribunal_authority",
            "packet_id": packet_id,
            "member_count": len(authority.member_recommendations),
        },
    )


def build_tribunal_verdicts_from_authorities(
    authorities: list[TribunalAuthority],
    *,
    packet_prefix: str = "authority",
) -> list[TribunalVerdict]:
    """Package tribunal authority views into verdicts without executing governance."""
    return [
        build_tribunal_verdict_from_authority(authority, packet_id=f"{packet_prefix}_{index}")
        for index, authority in enumerate(authorities)
    ]
