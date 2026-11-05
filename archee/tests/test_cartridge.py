from backend.arche.cartridge import cartridge_from_id, CartridgeDescriptor


def test_minimal_cartridge_defaults_meaning_sections_to_empty_mappings():
    cartridge = cartridge_from_id("brunel")

    assert cartridge.id == "brunel"
    assert cartridge.governance_profile is not None
    assert cartridge.values == {}
    assert cartridge.disposition == {}
    assert cartridge.mythology == {}
    assert cartridge.culture == {}
    assert cartridge.preferences == {}
    assert cartridge.boundaries == {}
    assert cartridge.relationships == {}
    assert cartridge.goals == {}
    assert cartridge.meaning_sections() == {
        "values": {},
        "disposition": {},
        "mythology": {},
        "culture": {},
        "preferences": {},
        "boundaries": {},
        "relationships": {},
        "goals": {},
    }


def test_none_meaning_sections_are_null_safe():
    cartridge = CartridgeDescriptor(
        id="psyrene",
        values=None,
        disposition=None,
        mythology=None,
        culture=None,
        preferences=None,
        boundaries=None,
        relationships=None,
        goals=None,
    )

    assert all(section == {} for section in cartridge.meaning_sections().values())


def test_cartridge_preserves_meaning_sections_without_runtime_behavior():
    cartridge = CartridgeDescriptor(
        id="galbud",
        values={"core": ["loyalty", "care"]},
        disposition={"temperament": ["warm", "protective"]},
        mythology={"origin": "home base"},
        culture={"style": "practical"},
        preferences={"tone": "plainspoken"},
        boundaries={"never": ["pretend authority"]},
        relationships={"user": "family-centered"},
        goals={"primary": "support the household"},
    )

    sections = cartridge.meaning_sections()

    assert sections["values"] == {"core": ["loyalty", "care"]}
    assert sections["disposition"] == {"temperament": ["warm", "protective"]}
    assert sections["mythology"] == {"origin": "home base"}
    assert sections["culture"] == {"style": "practical"}
    assert sections["preferences"] == {"tone": "plainspoken"}
    assert sections["boundaries"] == {"never": ["pretend authority"]}
    assert sections["relationships"] == {"user": "family-centered"}
    assert sections["goals"] == {"primary": "support the household"}


def test_cartridge_serializes_meaning_sections():
    cartridge = CartridgeDescriptor(
        id="chimera",
        disposition={"blend": {"lion": 0.4, "goat": 0.3, "snake": 0.3}},
    )

    payload = cartridge.as_dict()

    assert payload["id"] == "chimera"
    assert payload["values"] == {}
    assert payload["disposition"] == {
        "blend": {"lion": 0.4, "goat": 0.3, "snake": 0.3}
    }
    assert payload["goals"] == {}
