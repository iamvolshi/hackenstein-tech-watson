from backend.arche.audit import (
    AuditAspect,
    AuditJudgment,
    create_audit_history,
    create_audit_observation,
    create_audit_record,
    create_audit_surface,
)


def test_audit_observation_preserves_aspect_value_confidence_and_metadata():
    observation = create_audit_observation(
        AuditAspect.RISK,
        value=0.72,
        confidence=0.8,
        reason="risk rose after tool security gate",
        source_id="gate-1",
        metadata={"source": "test"},
    )

    assert observation.aspect == AuditAspect.RISK
    assert observation.value == 0.72
    assert observation.confidence == 0.8
    assert observation.reason == "risk rose after tool security gate"
    assert observation.source_id == "gate-1"
    assert observation.metadata == {"source": "test"}


def test_audit_record_links_behavior_execution_outcome_and_observations():
    observation = create_audit_observation(
        AuditAspect.AUTHORITY,
        value="explicit",
        confidence=0.9,
    )

    record = create_audit_record(
        "response was justified",
        judgment=AuditJudgment.JUSTIFIED,
        behavior_id="behavior-1",
        execution_id="execution-1",
        outcome_id="outcome-1",
        observations=[observation],
        reason="behavior matched authority and outcome evidence",
        metadata={"mode": "audit"},
    )

    assert record.subject == "response was justified"
    assert record.judgment == AuditJudgment.JUSTIFIED
    assert record.behavior_id == "behavior-1"
    assert record.execution_id == "execution-1"
    assert record.outcome_id == "outcome-1"
    assert record.observations == [observation]
    assert record.reason == "behavior matched authority and outcome evidence"
    assert record.metadata == {"mode": "audit"}


def test_audit_record_appends_observations_without_acting():
    record = create_audit_record("pending review")
    observation = create_audit_observation(
        AuditAspect.COHERENCE,
        value="low",
        confidence=0.4,
    )

    assert record.add_observation(observation) is observation
    assert record.observations == [observation]
    assert record.judgment == AuditJudgment.INCONCLUSIVE


def test_audit_history_accumulates_and_filters_records():
    justified = create_audit_record(
        "safe behavior",
        judgment=AuditJudgment.JUSTIFIED,
        behavior_id="behavior-1",
        outcome_id="outcome-1",
    )
    questionable = create_audit_record(
        "unclear behavior",
        judgment=AuditJudgment.QUESTIONABLE,
        behavior_id="behavior-2",
        outcome_id="outcome-2",
    )
    history = create_audit_history(records=[justified])

    assert history.append(questionable) is questionable
    assert history.records == [justified, questionable]
    assert history.by_judgment(AuditJudgment.JUSTIFIED) == [justified]
    assert history.by_behavior("behavior-2") == [questionable]
    assert history.by_outcome("outcome-1") == [justified]


def test_audit_surface_observes_records_and_snapshots_history_only():
    surface = create_audit_surface(metadata={"role": "witness"})
    record = create_audit_record(
        "gate and outcome aligned",
        judgment=AuditJudgment.JUSTIFIED,
    )

    assert surface.observe(record) is record

    snapshot = surface.snapshot()
    assert snapshot["surface_id"] == surface.surface_id
    assert snapshot["history"]["record_count"] == 1
    assert snapshot["metadata"] == {"role": "witness"}


def test_audit_records_are_serializable():
    observation = create_audit_observation(
        AuditAspect.OUTCOME,
        value={"delivered": True},
        confidence=1.0,
    )
    record = create_audit_record(
        "outcome matched commitment",
        judgment=AuditJudgment.JUSTIFIED,
        observations=[observation],
    )
    history = create_audit_history(records=[record])
    surface = create_audit_surface(history=history)

    assert observation.as_dict()["aspect"] == AuditAspect.OUTCOME
    assert record.as_dict()["observations"][0]["value"] == {"delivered": True}
    assert history.as_dict()["record_count"] == 1
    assert surface.as_dict()["history"]["record_count"] == 1
