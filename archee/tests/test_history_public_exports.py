from backend.arche import (
    SEED_HISTORY_VERSION,
    TRUST_HISTORY_VERSION,
    SeedHistory,
    SeedKind,
    SeedRecord,
    SeedStatus,
    SeedSurface,
    TrustHistory,
    TrustRecord,
    TrustStatus,
    TrustSurface,
    create_seed_history,
    create_seed_record,
    create_seed_surface,
    create_trust_history,
    create_trust_record,
    create_trust_surface,
)


def test_seed_history_public_exports_are_usable():
    record = create_seed_record(
        "public seed export",
        kind=SeedKind.CUSTOM,
        status=SeedStatus.ACTIVE,
        source="test",
    )
    history = create_seed_history(records=[record])
    surface = create_seed_surface(history=history)

    assert isinstance(SEED_HISTORY_VERSION, str)
    assert isinstance(record, SeedRecord)
    assert isinstance(history, SeedHistory)
    assert isinstance(surface, SeedSurface)
    assert surface.snapshot()["history"]["record_count"] == 1


def test_trust_history_public_exports_are_usable():
    record = create_trust_record(
        "public trust export",
        source="test",
        route="local",
        status=TrustStatus.STABLE,
    )
    history = create_trust_history(records=[record])
    surface = create_trust_surface(history=history)

    assert isinstance(TRUST_HISTORY_VERSION, str)
    assert isinstance(record, TrustRecord)
    assert isinstance(history, TrustHistory)
    assert isinstance(surface, TrustSurface)
    assert surface.snapshot()["history"]["record_count"] == 1
