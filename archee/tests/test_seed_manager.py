from backend.arche.seed_manager import (
    SeedKind,
    SeedStatus,
    create_seed_manager,
    create_seed_record,
)


def test_seed_manager_registers_seed_without_activation():
    manager = create_seed_manager(metadata={"owner": "reflection"})
    seed = create_seed_record(
        "USER_WELLBEING_MONITOR",
        kind=SeedKind.WATCH,
        hypothesis="watch for wellbeing drift",
        owner="seeds",
    )

    added = manager.add_seed(seed)

    assert manager.metadata == {"owner": "reflection"}
    assert added is seed
    assert manager.seeds[seed.seed_id] is seed
    assert seed.status == SeedStatus.DORMANT


def test_seed_manager_activates_seed_without_running_it():
    manager = create_seed_manager()
    seed = manager.add_seed(create_seed_record("MULTILINGUAL_RELATIONSHIP_HYPOTHESIS"))

    activation = manager.activate(seed.seed_id, reason="scheduled", metadata={"task": "seed"})

    assert seed.status == SeedStatus.ACTIVE
    assert activation.seed_id == seed.seed_id
    assert activation.reason == "scheduled"
    assert activation.metadata == {"task": "seed"}
    assert manager.activations == [activation]


def test_seed_record_accumulates_evidence_without_resolving():
    seed = create_seed_record("pattern probe", evidence=[{"source": "archive"}])

    evidence = seed.add_evidence({"source": "outcome", "value": 1})

    assert evidence == {"source": "outcome", "value": 1}
    assert seed.evidence == [{"source": "archive"}, {"source": "outcome", "value": 1}]
    assert seed.status == SeedStatus.DORMANT


def test_seed_manager_suspend_and_resolve_preserve_records():
    manager = create_seed_manager()
    seed = manager.add_seed(create_seed_record("dream cycle"))

    suspended = manager.suspend(seed.seed_id, reason="not enough evidence")
    resolved = manager.resolve(seed.seed_id, reason="covered by lesson")

    assert suspended is seed
    assert resolved is seed
    assert seed.status == SeedStatus.RESOLVED
    assert seed.metadata["suspend_reason"] == "not enough evidence"
    assert seed.metadata["resolve_reason"] == "covered by lesson"


def test_seed_manager_diagnostics_are_serializable():
    manager = create_seed_manager()
    seed = manager.add_seed(
        create_seed_record(
            "relationship hypothesis",
            kind=SeedKind.HYPOTHESIS,
            metadata={"lane": "relationships"},
        )
    )
    manager.activate(seed.seed_id)

    assert manager.as_dict()["seed_count"] == 1
    assert manager.get_seeds()[0]["metadata"] == {"lane": "relationships"}
    assert manager.get_activations()[0]["seed_id"] == seed.seed_id
