from backend.arche.seed_history import (
    SeedKind,
    SeedStatus,
    create_seed_history,
    create_seed_record,
    create_seed_surface,
)


def test_seed_record_preserves_fields():
    record = create_seed_record(
        "monitor relationship hypothesis",
        kind=SeedKind.RELATIONSHIP,
        status=SeedStatus.ACTIVE,
        source="reflection",
        confidence=0.75,
        reason="seed persisted after reflection",
        metadata={"source": "test"},
    )

    assert record.subject == "monitor relationship hypothesis"
    assert record.kind == SeedKind.RELATIONSHIP
    assert record.status == SeedStatus.ACTIVE
    assert record.source == "reflection"
    assert record.confidence == 0.75
    assert record.reason == "seed persisted after reflection"
    assert record.metadata == {"source": "test"}


def test_seed_history_appends_and_filters_records():
    active = create_seed_record(
        "wellbeing monitor",
        kind=SeedKind.WELLBEING,
        status=SeedStatus.ACTIVE,
        source="seed_manager",
    )
    resolved = create_seed_record(
        "memory followup",
        kind=SeedKind.MEMORY,
        status=SeedStatus.RESOLVED,
        source="reflection",
    )
    history = create_seed_history(records=[active])

    assert history.append(resolved) is resolved
    assert history.records == [active, resolved]
    assert history.by_kind(SeedKind.MEMORY) == [resolved]
    assert history.by_status(SeedStatus.ACTIVE) == [active]
    assert history.by_source("reflection") == [resolved]


def test_seed_surface_observes_records_and_snapshots_history():
    surface = create_seed_surface(metadata={"role": "witness"})
    record = create_seed_record("dormant seed", status=SeedStatus.DORMANT)

    assert surface.observe(record) is record

    snapshot = surface.snapshot()
    assert snapshot["surface_id"] == surface.surface_id
    assert snapshot["history"]["record_count"] == 1
    assert snapshot["metadata"] == {"role": "witness"}


def test_seed_records_are_serializable():
    record = create_seed_record(
        "custom seed",
        kind=SeedKind.CUSTOM,
        status=SeedStatus.UNKNOWN,
    )
    history = create_seed_history(records=[record])
    surface = create_seed_surface(history=history)

    assert record.as_dict()["kind"] == SeedKind.CUSTOM
    assert record.as_dict()["status"] == SeedStatus.UNKNOWN
    assert history.as_dict()["record_count"] == 1
    assert surface.as_dict()["history"]["record_count"] == 1
