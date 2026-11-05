from backend.arche.governance import TribunalAuthority, TribunalMemberAuthority, TribunalVerdict
from backend.arche.verdict_from_authority import (
    build_tribunal_verdict_from_authority,
    build_tribunal_verdicts_from_authorities,
)


def test_tribunal_authority_can_build_verdict_without_execution():
    authority = TribunalAuthority(
        state_authorized=False,
        mode_authorized=False,
        member_recommendations=[
            TribunalMemberAuthority(
                member="state_mode_authority",
                recommended_state="St4",
                recommended_mode="111",
                confidence=0.77,
                admissible=False,
            )
        ],
        metadata={"handoff": "state_to_tribunal"},
    )

    verdict = build_tribunal_verdict_from_authority(authority, packet_id="packet_v1")

    assert isinstance(verdict, TribunalVerdict)
    assert verdict.packet_id == "packet_v1"
    assert verdict.admissible is False
    assert verdict.selected_state is None
    assert verdict.selected_mode is None
    assert verdict.authority is authority
    assert verdict.metadata["source"] == "tribunal_authority"
    assert verdict.metadata["packet_id"] == "packet_v1"
    assert verdict.metadata["member_count"] == 1
    assert verdict.metadata["handoff"] == "state_to_tribunal"


def test_authorized_tribunal_authority_selects_state_and_mode_in_verdict():
    authority = TribunalAuthority(
        state_authorized=True,
        mode_authorized=True,
        member_recommendations=[
            TribunalMemberAuthority(
                member="state_mode_authority",
                recommended_state="St7",
                recommended_mode="811",
                confidence=1.0,
                admissible=True,
            )
        ],
    )

    verdict = build_tribunal_verdict_from_authority(authority, packet_id="packet_v2")

    assert verdict.admissible is True
    assert verdict.selected_state == "St7"
    assert verdict.selected_mode == "811"


def test_tribunal_authorities_can_build_verdicts():
    authorities = [
        TribunalAuthority(metadata={"index": 0}),
        TribunalAuthority(metadata={"index": 1}),
    ]

    verdicts = build_tribunal_verdicts_from_authorities(authorities, packet_prefix="state")

    assert len(verdicts) == 2
    assert [verdict.packet_id for verdict in verdicts] == ["state_0", "state_1"]
    assert [verdict.metadata["index"] for verdict in verdicts] == [0, 1]
