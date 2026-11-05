"""Smoke tests for the inert ARCHEngine scaffold."""

from backend.arche import (
    ARCHITECTURE_REVISION,
    ArchitectureLayer,
    ArchitectureManifest,
    BootValidationIssue,
    BootValidationReport,
    create_boot_snapshot,
    create_noop_turn_snapshot,
    default_architecture_manifest,
    validate_manifest,
)


def test_default_manifest_validates_cleanly():
    manifest = default_architecture_manifest()
    report = validate_manifest(manifest)

    assert manifest.revision == ARCHITECTURE_REVISION
    assert report.valid is True
    assert report.issues == []


def test_boot_snapshot_validates_cleanly():
    snapshot = create_boot_snapshot()

    assert snapshot.manifest.revision == ARCHITECTURE_REVISION
    assert snapshot.validation.valid is True
    assert snapshot.validation.issues == []
    assert snapshot.governance.constitution.active is True


def test_noop_turn_snapshot_creates_packet_and_trace():
    snapshot = create_noop_turn_snapshot(content="hello", origin="user_text")

    assert snapshot.raw_input.content == "hello"
    assert snapshot.packet.payload == "hello"
    assert snapshot.packet.input_id == snapshot.raw_input.input_id
    assert snapshot.receipt.packet.packet_id == snapshot.packet.packet_id
    assert snapshot.trace.packet_id == snapshot.packet.packet_id
    assert snapshot.trace.packet.receipt.packet.packet_id == snapshot.packet.packet_id


def test_boot_validation_issue_and_report_are_public_records():
    issue = BootValidationIssue(
        severity="error",
        code="MISSING_REQUIRED_LAYER",
        message="Missing required architecture layer: packet",
        metadata={"layer_id": "packet"},
    )
    report = BootValidationReport(valid=False, issues=[issue])

    assert report.valid is False
    assert report.issues == [issue]
    assert issue.as_dict()["code"] == "MISSING_REQUIRED_LAYER"
    assert report.as_dict()["issues"][0]["metadata"] == {"layer_id": "packet"}


def test_validate_manifest_reports_missing_required_layers():
    manifest = ArchitectureManifest(layers=[])

    report = validate_manifest(manifest)

    assert report.valid is False
    assert "MISSING_REQUIRED_LAYER" in {issue.code for issue in report.issues}


def test_validate_manifest_reports_duplicate_layer_ids():
    manifest = ArchitectureManifest(
        layers=[
            ArchitectureLayer(
                "packet",
                "Packet Broker",
                "backend.arche.packet",
                "first packet layer",
                stage_order=10,
            ),
            ArchitectureLayer(
                "packet",
                "Packet Broker Duplicate",
                "backend.arche.packet",
                "duplicate packet layer",
                stage_order=11,
            ),
        ]
    )

    report = validate_manifest(manifest)

    assert report.valid is False
    assert "DUPLICATE_LAYER_ID" in {issue.code for issue in report.issues}


def test_validate_manifest_reports_non_monotonic_stage_order_without_invalidating():
    manifest = default_architecture_manifest()
    manifest.layers = list(reversed(manifest.layers))

    report = validate_manifest(manifest)

    assert "NON_MONOTONIC_STAGE_ORDER" in {issue.code for issue in report.issues}
    assert not any(issue.severity == "error" for issue in report.issues)
    assert report.valid is True
