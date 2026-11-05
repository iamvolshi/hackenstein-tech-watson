from backend.arche.core_seed import Core, ResponseSeed


def test_response_seed_defaults_meaning_sections_to_empty_mapping():
    seed = ResponseSeed(
        state="steady",
        mode="conversation",
        mediator_posture="neutral",
    )

    assert seed.meaning_sections == {}
    assert seed.to_dict()["meaning_sections"] == {}


def test_core_assemble_seed_is_null_safe_for_meaning_sections():
    seed = Core().assemble_seed(
        state="steady",
        mode="conversation",
        mediator_posture="neutral",
        meaning_sections=None,
    )

    assert seed.meaning_sections == {}


def test_core_assemble_seed_preserves_cartridge_meaning_sections():
    meaning_sections = {
        "values": {"core": ["stewardship", "honesty"]},
        "disposition": {"temperament": ["patient", "precise"]},
        "goals": {"primary": "build carefully"},
    }

    seed = Core().assemble_seed(
        state="focused",
        mode="operations",
        mediator_posture="builder",
        memory_context="previous work matters",
        meaning_sections=meaning_sections,
        metadata={"cartridge_id": "brunel"},
    )

    assert seed.meaning_sections == meaning_sections
    assert seed.to_dict()["meaning_sections"] == meaning_sections
    assert seed.metadata == {"cartridge_id": "brunel"}


def test_response_seed_keeps_meaning_sections_inert():
    seed = ResponseSeed(
        state="steady",
        mode="conversation",
        mediator_posture="neutral",
        meaning_sections={"disposition": {"temperament": ["warm"]}},
    )

    assert seed.to_dict()["meaning_sections"] == {
        "disposition": {"temperament": ["warm"]}
    }
    assert not hasattr(seed, "execute")
    assert not hasattr(seed, "call_model")
