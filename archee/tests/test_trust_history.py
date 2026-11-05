from backend.arche.trust_history import (
    TrustStatus,
    create_trust_history,
    create_trust_record,
    create_trust_surface,
)


def test_trust_record_preserves_fields():
    record = create_trust_record(
        "route succeeded",
        source="trust_balancer",
        route="local",
        confidence=0.8,
        status=TrustStatus.IMPROVED,
        reason="successful local route",
        metadata={"source": "test"},
    )

    assert record.subject == "route succeeded"
    assert record.source == "trust_balancer"
    assert record.route == "local"
    assert record.confidence == 0.8
    assert record.status == TrustStatus.IMPROVED
    assert record.reason == "successful local route"
    assert record.metadata == {"source": "test"}


def test_trust_history_appends_and_filters_records():
    improved = create_trust_record(
        "local route worked",
        source="trust_balancer",
        route="local",
        status=TrustStatus.IMPROVED,
    )
    degraded = create_trust_record(
        "cloud route failed",
        source="adapter",
        route="cloud",
        status=TrustStatus.DEGRADED,
    )
    history = create_trust_history(records=[improved])

    assert history.append(degraded) is degraded
    assert history.records == [improved, degraded]
    assert history.by_source("adapter") == [degraded]
    assert history.by_route("local") == [improved]
    assert history.by_status(TrustStatus.DEGRADED) == [degraded]


def test_trust_surface_observes_records_and_snapshots_history():
    surface = create_trust_surface(metadata={"role": "witness"})
    record = create_trust_record("repair completed", status=TrustStatus.REPAIRED)

    assert surface.observe(record) is record

    snapshot = surface.snapshot()
    assert snapshot["surface_id"] == surface.surface_id
    assert snapshot["history"]["record_count"] == 1
    assert snapshot["metadata"] == {"role": "witness"}


def test_trust_records_are_serializable():
    record = create_trust_record(
        "trust stable",
        source="courthouse_shadow",
        route="sentinel",
        status=TrustStatus.STABLE,
    )
    history = create_trust_history(records=[record])
    surface = create_trust_surface(history=history)

    assert record.as_dict()["status"] == TrustStatus.STABLE
    assert history.as_dict()["record_count"] == 1
    assert surface.as_dict()["history"]["record_count"] == 1
