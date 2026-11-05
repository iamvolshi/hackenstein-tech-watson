from backend.arche.core import CoreAssembly, ResponseSeed


def test_core_response_seed_defaults_meaning_sections_to_empty_mapping():
    seed = ResponseSeed()

    assert seed.meaning_sections == {}
    assert seed.as_dict()["meaning_sections"] == {}


def test_core_response_seed_preserves_meaning_sections():
    sections = {
        "values": {"items": ["a"]},
        "disposition": {"items": ["b"]},
    }

    seed = ResponseSeed(meaning_sections=sections)

    assert seed.meaning_sections == sections
    assert seed.as_dict()["meaning_sections"] == sections


def test_core_assembly_carries_response_seed_meaning_sections():
    sections = {"goals": {"primary": "steady"}}
    seed = ResponseSeed(packet_id="packet-1", meaning_sections=sections)
    assembly = CoreAssembly(packet_id="packet-1", response_seed=seed)

    assert assembly.response_seed.meaning_sections == sections
    assert assembly.as_dict()["response_seed"]["meaning_sections"] == sections
