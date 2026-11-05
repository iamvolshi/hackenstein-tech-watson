from backend.arche.diagnostics import (
    DiagnosticLevel,
    DiagnosticSource,
    create_diagnostic_history,
    create_diagnostic_record,
    create_observability_surface,
    create_statistics_surface,
)


def test_diagnostic_history_records_observations_without_deciding():
    record = create_diagnostic_record(
        "capability denied",
        level=DiagnosticLevel.WARNING,
        source=DiagnosticSource.CAPABILITY,
        source_id="capability-1",
        payload={"reason": "missing authorization"},
        metadata={"operator_visible": True},
    )
    history = create_diagnostic_history(records=[record])

    assert history.records == [record]
    assert history.by_level(DiagnosticLevel.WARNING) == [record]
    assert history.by_source(DiagnosticSource.CAPABILITY) == [record]
    assert history.as_dict()["record_count"] == 1


def test_statistics_surface_summarizes_records_without_acting():
    records = [
        create_diagnostic_record(
            "tool security warning",
            level=DiagnosticLevel.WARNING,
            source=DiagnosticSource.TOOL_SECURITY,
        ),
        create_diagnostic_record(
            "execution failed",
            level=DiagnosticLevel.ERROR,
            source=DiagnosticSource.EXECUTION,
        ),
    ]
    statistics = create_statistics_surface(metadata={"scope": "unit"})

    summary = statistics.summarize(records)

    assert summary["record_count"] == 2
    assert summary["levels"] == {"warning": 1, "error": 1}
    assert summary["sources"] == {"tool_security": 1, "execution": 1}
    assert summary["metadata"] == {"scope": "unit"}


def test_observability_surface_snapshots_diagnostics_without_mutation():
    surface = create_observability_surface(metadata={"owner": "operator"})
    record = create_diagnostic_record(
        "replay observation",
        level=DiagnosticLevel.INFO,
        source=DiagnosticSource.REPLAY,
    )

    observed = surface.observe(record)
    snapshot = surface.snapshot()

    assert observed is record
    assert snapshot["history"]["record_count"] == 1
    assert snapshot["statistics"]["sources"] == {"replay": 1}
    assert snapshot["metadata"] == {"owner": "operator"}
