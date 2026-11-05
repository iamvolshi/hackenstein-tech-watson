from backend.arche import (
    ArtifactManifest,
    ArtifactRecord,
    create_artifact_manifest,
    create_artifact_record,
)


def test_create_artifact_manifest():
    manifest = create_artifact_manifest('Brunel UI', icon='🚂')

    assert isinstance(manifest, ArtifactManifest)
    assert manifest.title == 'Brunel UI'
    assert manifest.icon == '🚂'


def test_create_artifact_record():
    record = create_artifact_record('Cooling Manager', 'notes', icon='🔧')

    assert isinstance(record, ArtifactRecord)
    assert record.manifest.title == 'Cooling Manager'
    assert record.content == 'notes'
