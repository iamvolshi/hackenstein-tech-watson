from backend.arche import create_turn_trace
from backend.arche.turn_trace import TURN_TRACE_STAGES, TURN_TRACE_VERSION, FullTurnTrace


def test_create_turn_trace_returns_full_turn_trace():
    trace = create_turn_trace()

    assert isinstance(trace, FullTurnTrace)
    assert trace.packet_id is None
    assert "Initial engine pulse created." in trace.notes


def test_create_turn_trace_preserves_packet_id_across_outer_spine():
    trace = create_turn_trace(packet_id="packet-1")

    assert trace.packet_id == "packet-1"
    assert trace.as_dict()["packet_id"] == "packet-1"
    assert trace.as_dict()["notes"] == ["Initial engine pulse created."]


def test_turn_trace_exposes_expected_inert_stage_spine():
    trace = create_turn_trace(packet_id="packet-2")

    assert TURN_TRACE_VERSION
    assert TURN_TRACE_STAGES == (
        "packet",
        "language",
        "attention",
        "judgment",
        "pressure",
        "whisperers",
        "tribunal",
        "core",
        "trust_balancer",
        "model",
        "delivery",
        "archive",
        "myth",
        "seeds",
    )
    assert trace.packet is not None
    assert trace.language is not None
    assert trace.attention is not None
    assert trace.judgment is not None
    assert trace.pressure is not None
    assert trace.whisperers is not None
    assert trace.tribunal is not None
    assert trace.core is not None
    assert trace.trust_balancer is not None
    assert trace.model is not None
    assert trace.delivery is not None
    assert trace.archive is not None
    assert trace.myth is not None
    assert trace.seeds is not None
