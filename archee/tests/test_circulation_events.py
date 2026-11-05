from backend.arche.circulation_events import (
    CirculationEventType,
    create_adapter_selected_event,
    create_capability_requested_event,
    create_capability_resolved_event,
    create_execution_attempted_event,
    create_outcome_observed_event,
    create_permission_reviewed_event,
)


def test_capability_requested_event_is_inert_and_serializable():
    event = create_capability_requested_event(
        "behavior requested recall",
        source_id="behavior-1",
        payload={"capability": "recall"},
        metadata={"trace": "test"},
    )

    assert event.event_type == CirculationEventType.CAPABILITY_REQUESTED
    assert event.subject == "behavior requested recall"
    assert event.source_id == "behavior-1"
    assert event.payload == {"capability": "recall"}
    assert event.metadata == {"trace": "test"}
    assert event.as_dict()["event_type"] == CirculationEventType.CAPABILITY_REQUESTED


def test_capability_resolved_event_records_resolution_only():
    event = create_capability_resolved_event(
        "capability resolved",
        payload={"status": "resolved"},
    )

    assert event.event_type == CirculationEventType.CAPABILITY_RESOLVED
    assert event.payload == {"status": "resolved"}


def test_adapter_selected_event_records_translation_boundary_only():
    event = create_adapter_selected_event(
        "adapter selected",
        payload={"adapter": "mcp"},
    )

    assert event.event_type == CirculationEventType.ADAPTER_SELECTED
    assert event.payload == {"adapter": "mcp"}


def test_permission_reviewed_event_records_permission_result_only():
    event = create_permission_reviewed_event(
        "permission reviewed",
        payload={"status": "requires_review"},
    )

    assert event.event_type == CirculationEventType.PERMISSION_REVIEWED
    assert event.payload == {"status": "requires_review"}


def test_execution_attempted_event_records_attempt_only():
    event = create_execution_attempted_event(
        "execution attempted",
        payload={"status": "attempted"},
    )

    assert event.event_type == CirculationEventType.EXECUTION_ATTEMPTED
    assert event.payload == {"status": "attempted"}


def test_outcome_observed_event_records_observation_only():
    event = create_outcome_observed_event(
        "outcome observed",
        payload={"changed": False},
    )

    assert event.event_type == CirculationEventType.OUTCOME_OBSERVED
    assert event.payload == {"changed": False}
