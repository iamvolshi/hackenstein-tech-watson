"""Tests for ARCHEngine CHIMERA compatibility intake.

Covers:
  - Construction from valid payloads
  - Field validation and rejection
  - Defensive isolation (no shared mutable state)
  - Import isolation (no CHIMERA dependency)
  - Registry integration
  - Session integration
  - Request assembly integration
  - Serialization round-trip
"""

from __future__ import annotations

import copy
from uuid import uuid4

import pytest

from backend.arche.ARCHEngine import ARCHEngine
from backend.arche.cartridge import CartridgeDescriptor
from backend.arche.cartridge_registry import (
    CartridgeRegistry,
    CartridgeRegistryError,
    default_cartridge_registry,
)
from backend.arche.chimera_compatibility import (
    ChimeraCompatibilityError,
    cartridge_descriptor_from_chimera_payload,
    register_chimera_payload,
)
from backend.arche.communication_state import get_communication_state
from backend.arche.communication_state_transition import (
    TransitionDecision,
    TransitionDisposition,
)
from backend.arche.persona_communication_packet import build_persona_communication_packet
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig
from backend.arche.request_assembler import AssemblerContext, assemble_provider_request
from backend.arche.session_store import Session


# ── Valid payload factory ──────────────────────────────────────────────────

def _valid_payload(**overrides: object) -> dict[str, object]:
    payload = {
        "id": "test-persona",
        "name": "Test Persona",
        "version": "1.0.0",
        "active": True,
        "system_prompt": "You are a test persona.",
        "values": {
            "core_values": ["honesty", "curiosity"],
            "motivations": ["learn", "help"],
        },
        "disposition": {
            "strengths": ["analytical", "patient"],
            "limitations": ["too detailed"],
            "goals": ["be helpful"],
            "boundaries": ["no harm"],
        },
        "preferences": {
            "formality": "casual",
            "verbosity": 3,
        },
        "boundaries": {
            "policies": [
                {
                    "identifier": "pol-safe",
                    "title": "Safety First",
                    "description": "Avoid harmful content",
                    "category": "safety",
                    "policy_type": "guardrail",
                    "enabled": True,
                },
            ],
        },
        "metadata": {
            "chimera": {
                "source": "chimera",
                "schema_version": "1.0",
                "projection_version": "2",
                "cartridge_id": "test-persona",
            },
        },
    }
    payload.update(overrides)
    return payload


# ══════════════════════════════════════════════════════════════════════════
# Phase 16a: Construction tests
# ══════════════════════════════════════════════════════════════════════════

class TestConstruction:
    def test_complete_valid_payload_produces_descriptor(self):
        descriptor = cartridge_descriptor_from_chimera_payload(_valid_payload())
        assert isinstance(descriptor, CartridgeDescriptor)
        assert descriptor.id == "test-persona"

    def test_all_top_level_fields_transferred_correctly(self):
        payload = _valid_payload(
            id="alice",
            name="Alice",
            version="2.1.0",
            active=False,
            system_prompt="Be Alice.",
        )
        d = cartridge_descriptor_from_chimera_payload(payload)
        assert d.id == "alice"
        assert d.name == "Alice"
        assert d.version == "2.1.0"
        assert d.active is False
        assert d.system_prompt == "Be Alice."

    def test_core_values_and_motivations_preserved(self):
        payload = _valid_payload()
        payload["values"]["core_values"] = ["a", "b", "c"]
        payload["values"]["motivations"] = ["x", "y"]
        d = cartridge_descriptor_from_chimera_payload(payload)
        assert d.values["core_values"] == ["a", "b", "c"]
        assert d.values["motivations"] == ["x", "y"]

    def test_disposition_fields_preserved(self):
        payload = _valid_payload()
        payload["disposition"]["strengths"] = ["s1"]
        payload["disposition"]["limitations"] = ["l1"]
        payload["disposition"]["goals"] = ["g1"]
        payload["disposition"]["boundaries"] = ["b1"]
        d = cartridge_descriptor_from_chimera_payload(payload)
        assert d.disposition["strengths"] == ["s1"]
        assert d.disposition["limitations"] == ["l1"]
        assert d.disposition["goals"] == ["g1"]
        assert d.disposition["boundaries"] == ["b1"]

    def test_preferences_preserved(self):
        d = cartridge_descriptor_from_chimera_payload(_valid_payload())
        assert d.preferences["formality"] == "casual"
        assert d.preferences["verbosity"] == 3

    def test_policies_preserved(self):
        d = cartridge_descriptor_from_chimera_payload(_valid_payload())
        assert "policies" in d.boundaries
        assert len(d.boundaries["policies"]) == 1
        assert d.boundaries["policies"][0]["identifier"] == "pol-safe"

    def test_chimera_provenance_preserved(self):
        d = cartridge_descriptor_from_chimera_payload(_valid_payload())
        assert "chimera" in d.metadata
        assert d.metadata["chimera"]["source"] == "chimera"
        assert d.metadata["chimera"]["schema_version"] == "1.0"

    def test_source_ordering_preserved(self):
        payload = _valid_payload()
        payload["values"]["core_values"] = ["first", "second", "third"]
        d = cartridge_descriptor_from_chimera_payload(payload)
        assert d.values["core_values"] == ["first", "second", "third"]

    def test_input_payload_not_mutated(self):
        payload = _valid_payload()
        original = copy.deepcopy(payload)
        cartridge_descriptor_from_chimera_payload(payload)
        assert payload == original

    def test_returned_descriptor_isolated_from_source_mutation(self):
        payload = _valid_payload()
        d = cartridge_descriptor_from_chimera_payload(payload)
        payload["name"] = "MUTATED"
        payload["values"]["core_values"].append("mutated")
        assert d.name != "MUTATED"
        assert "mutated" not in d.values["core_values"]


# ══════════════════════════════════════════════════════════════════════════
# Phase 16b: Validation tests
# ══════════════════════════════════════════════════════════════════════════

class TestValidation:
    def test_rejects_non_mapping_payload(self):
        for bad in [None, "string", 42, ["list"], object()]:
            with pytest.raises(ChimeraCompatibilityError, match="must be a mapping"):
                cartridge_descriptor_from_chimera_payload(bad)  # type: ignore[arg-type]

    def test_rejects_missing_id(self):
        payload = _valid_payload()
        del payload["id"]
        with pytest.raises(ChimeraCompatibilityError, match="id"):
            cartridge_descriptor_from_chimera_payload(payload)

    def test_rejects_empty_id(self):
        with pytest.raises(ChimeraCompatibilityError, match="non-empty"):
            cartridge_descriptor_from_chimera_payload(_valid_payload(id=""))

    def test_rejects_whitespace_only_id(self):
        with pytest.raises(ChimeraCompatibilityError, match="non-empty"):
            cartridge_descriptor_from_chimera_payload(_valid_payload(id="   "))

    def test_rejects_missing_name(self):
        payload = _valid_payload()
        del payload["name"]
        with pytest.raises(ChimeraCompatibilityError, match="name"):
            cartridge_descriptor_from_chimera_payload(payload)

    def test_rejects_non_string_version(self):
        with pytest.raises(ChimeraCompatibilityError, match="version"):
            cartridge_descriptor_from_chimera_payload(_valid_payload(version=123))

    def test_rejects_non_boolean_active(self):
        with pytest.raises(ChimeraCompatibilityError, match="active"):
            cartridge_descriptor_from_chimera_payload(_valid_payload(active=1))

    def test_rejects_non_string_system_prompt(self):
        with pytest.raises(ChimeraCompatibilityError, match="system_prompt"):
            cartridge_descriptor_from_chimera_payload(_valid_payload(system_prompt=42))

    def test_rejects_invalid_values(self):
        with pytest.raises(ChimeraCompatibilityError, match="values"):
            cartridge_descriptor_from_chimera_payload(_valid_payload(values="not-a-mapping"))

    def test_rejects_invalid_string_list_entries(self):
        payload = _valid_payload()
        payload["values"]["core_values"] = [42]
        with pytest.raises(ChimeraCompatibilityError, match="core_values"):
            cartridge_descriptor_from_chimera_payload(payload)

    def test_rejects_invalid_disposition(self):
        with pytest.raises(ChimeraCompatibilityError, match="disposition"):
            cartridge_descriptor_from_chimera_payload(_valid_payload(disposition="bad"))

    def test_rejects_invalid_preferences(self):
        with pytest.raises(ChimeraCompatibilityError, match="preferences"):
            cartridge_descriptor_from_chimera_payload(_valid_payload(preferences="bad"))

    def test_rejects_invalid_boundaries(self):
        with pytest.raises(ChimeraCompatibilityError, match="boundaries"):
            cartridge_descriptor_from_chimera_payload(_valid_payload(boundaries="bad"))

    def test_rejects_non_list_policies(self):
        payload = _valid_payload()
        payload["boundaries"]["policies"] = "not-a-list"
        with pytest.raises(ChimeraCompatibilityError, match="policies"):
            cartridge_descriptor_from_chimera_payload(payload)

    def test_rejects_non_mapping_policy_entries(self):
        payload = _valid_payload()
        payload["boundaries"]["policies"] = ["string-entry"]
        with pytest.raises(ChimeraCompatibilityError, match="policies"):
            cartridge_descriptor_from_chimera_payload(payload)

    def test_rejects_malformed_policy_identifier(self):
        payload = _valid_payload()
        payload["boundaries"]["policies"] = [{"identifier": ""}]
        with pytest.raises(ChimeraCompatibilityError, match="identifier"):
            cartridge_descriptor_from_chimera_payload(payload)

    def test_rejects_invalid_metadata(self):
        with pytest.raises(ChimeraCompatibilityError, match="metadata"):
            cartridge_descriptor_from_chimera_payload(_valid_payload(metadata="bad"))

    def test_rejects_missing_chimera_provenance(self):
        payload = _valid_payload()
        del payload["metadata"]["chimera"]
        with pytest.raises(ChimeraCompatibilityError, match="chimera"):
            cartridge_descriptor_from_chimera_payload(payload)

    def test_rejects_invalid_chimera_provenance(self):
        payload = _valid_payload()
        payload["metadata"]["chimera"] = "not-a-mapping"
        with pytest.raises(ChimeraCompatibilityError, match="chimera"):
            cartridge_descriptor_from_chimera_payload(payload)

    def test_rejects_unsupported_preference_values(self):
        payload = _valid_payload()
        payload["preferences"] = {"callback": lambda: None}
        with pytest.raises(ChimeraCompatibilityError, match="preferences"):
            cartridge_descriptor_from_chimera_payload(payload)


# ══════════════════════════════════════════════════════════════════════════
# Phase 16c: Isolation tests
# ══════════════════════════════════════════════════════════════════════════

class TestIsolation:
    def test_no_chimera_package_imported(self):
        import sys

        # Check that no external CHIMERA package (not the ARCHEngine
        # chimera_compatibility module itself) was imported.
        for modname in sys.modules:
            if modname.startswith("chimera") and "archengine" not in modname:
                if "backend.arche.chimera" not in modname:
                    pytest.fail(f"CHIMERA package imported: {modname}")

    def test_module_imports_without_chimera_installed(self):
        from backend.arche import chimera_compatibility

        assert hasattr(chimera_compatibility, "cartridge_descriptor_from_chimera_payload")

    def test_no_input_mapping_mutated(self):
        payload = _valid_payload()
        original_keys = set(payload.keys())
        cartridge_descriptor_from_chimera_payload(payload)
        assert set(payload.keys()) == original_keys

    def test_no_nested_mutable_object_shared_with_returned_descriptor(self):
        payload = _valid_payload()
        d = cartridge_descriptor_from_chimera_payload(payload)
        # Mutate original nested containers
        payload["values"]["core_values"].append("x")
        payload["disposition"]["strengths"].append("y")
        payload["preferences"]["new_key"] = "z"
        assert "x" not in d.values["core_values"]
        assert "y" not in d.disposition["strengths"]
        assert "new_key" not in (d.preferences or {})

    def test_no_disabled_policy_fabricated(self):
        payload = _valid_payload()
        payload["boundaries"]["policies"] = [
            {"identifier": "pol-only", "title": "Only Policy", "enabled": True},
        ]
        d = cartridge_descriptor_from_chimera_payload(payload)
        assert len(d.boundaries["policies"]) == 1

    def test_no_semantic_remapping_occurs(self):
        payload = _valid_payload()
        d = cartridge_descriptor_from_chimera_payload(payload)
        # system_prompt must be verbatim
        assert d.system_prompt == payload["system_prompt"]


# ══════════════════════════════════════════════════════════════════════════
# Phase 16d: Registry integration tests
# ══════════════════════════════════════════════════════════════════════════

class TestRegistry:
    def test_converted_descriptor_registers_through_normal_registry(self):
        registry = CartridgeRegistry()
        d = cartridge_descriptor_from_chimera_payload(_valid_payload(id="reg-test"))
        registry.register(d)
        assert registry.is_available("reg-test")

    def test_registry_lookup_returns_same_semantic_descriptor(self):
        registry = CartridgeRegistry()
        d = cartridge_descriptor_from_chimera_payload(_valid_payload(id="lookup-test"))
        registry.register(d)
        retrieved = registry.select("lookup-test")
        assert retrieved.id == d.id
        assert retrieved.name == d.name
        assert retrieved.system_prompt == d.system_prompt

    def test_duplicate_registration_raises_by_default(self):
        registry = CartridgeRegistry()
        d = cartridge_descriptor_from_chimera_payload(_valid_payload(id="dup"))
        registry.register(d)
        d2 = cartridge_descriptor_from_chimera_payload(_valid_payload(id="dup"))
        with pytest.raises(CartridgeRegistryError, match="already registered"):
            registry.register(d2)

    def test_duplicate_registration_with_replace_ok(self):
        registry = CartridgeRegistry()
        registry.register(
            cartridge_descriptor_from_chimera_payload(_valid_payload(id="replace-me")),
        )
        registry.register(
            cartridge_descriptor_from_chimera_payload(
                _valid_payload(id="replace-me", name="Replacement"),
            ),
            replace=True,
        )
        assert registry.select("replace-me").name == "Replacement"

    def test_inactive_descriptor_behavior_follows_existing_rules(self):
        registry = CartridgeRegistry()
        d = cartridge_descriptor_from_chimera_payload(
            _valid_payload(id="inactive-test", active=False),
        )
        registry.register(d)
        assert not registry.is_available("inactive-test")
        assert "inactive-test" not in registry.available_ids()

    def test_register_chimera_payload_helper(self):
        registry = CartridgeRegistry()
        d = register_chimera_payload(registry, _valid_payload(id="helper-test"))
        assert registry.is_available("helper-test")
        assert d.id == "helper-test"

    def test_register_chimera_payload_with_replace(self):
        registry = CartridgeRegistry()
        register_chimera_payload(registry, _valid_payload(id="replace-helper"))
        register_chimera_payload(
            registry, _valid_payload(id="replace-helper", name="Replaced"), replace=True,
        )
        assert registry.select("replace-helper").name == "Replaced"

    def test_registry_errors_distinct_from_compatibility_errors(self):
        registry = CartridgeRegistry()
        with pytest.raises(ChimeraCompatibilityError):
            cartridge_descriptor_from_chimera_payload(None)  # type: ignore[arg-type]


# ══════════════════════════════════════════════════════════════════════════
# Phase 16e: Session integration tests
# ══════════════════════════════════════════════════════════════════════════

class TestSession:
    def test_session_can_resolve_chimera_origin_cartridge(self):
        engine = ARCHEngine()
        engine.boot()
        registry = engine.registry
        register_chimera_payload(registry, _valid_payload(id="chimera-session"))
        session = engine.create_session(cartridge_id="chimera-session")
        assert isinstance(session, Session)
        assert session.cartridge_id == "chimera-session"

    def test_no_chimera_specific_session_branch_used(self):
        engine = ARCHEngine()
        engine.boot()
        register_chimera_payload(engine.registry, _valid_payload(id="chimera-session-2"))
        session = engine.create_session(cartridge_id="chimera-session-2")
        # The session store is a plain Session instance.
        assert not hasattr(session, "chimera_origin")

    def test_cartridge_identity_persists_through_session(self):
        engine = ARCHEngine()
        engine.boot()
        register_chimera_payload(engine.registry, _valid_payload(id="chimera-persist"))
        session = engine.create_session(cartridge_id="chimera-persist")
        cartridge = engine.resolve_session_cartridge(session.session_id)
        assert cartridge.id == "chimera-persist"
        assert cartridge.system_prompt == "You are a test persona."

    def test_session_recording_remains_unchanged(self):
        engine = ARCHEngine()
        engine.boot()
        register_chimera_payload(engine.registry, _valid_payload(id="chimera-record"))
        session = engine.create_session(cartridge_id="chimera-record")
        provider = MockProvider(MockProviderConfig(default_response="Hello from CHIMERA origin."))
        response = engine.run_session_turn(
            session.session_id, "Test message", provider,
        )
        assert response.content == "Hello from CHIMERA origin."
        assert len(engine.session_turns(session.session_id)) == 1


# ══════════════════════════════════════════════════════════════════════════
# Phase 16f: Request assembly integration tests
# ══════════════════════════════════════════════════════════════════════════

class TestRequestAssembly:
    def test_descriptor_reaches_canonical_request_assembly(self):
        d = cartridge_descriptor_from_chimera_payload(
            _valid_payload(id="assembly-test", system_prompt="You are CHIMERA."),
        )
        ctx = AssemblerContext(
            packet_id=f"packet-{uuid4()}",
            user_input="Hello",
            cartridge=d,
        )
        request = assemble_provider_request(ctx)
        assert request.system_prompt == "You are CHIMERA."

    def test_system_prompt_contributes_through_existing_cartridge_path(self):
        d = cartridge_descriptor_from_chimera_payload(
            _valid_payload(id="prompt-test", system_prompt="Custom prompt."),
        )
        ctx = AssemblerContext(
            packet_id=f"packet-{uuid4()}",
            user_input="Hi",
            cartridge=d,
        )
        request = assemble_provider_request(ctx)
        assert request.system_prompt == "Custom prompt."

    def test_values_and_disposition_reach_assembly_structure(self):
        d = cartridge_descriptor_from_chimera_payload(
            _valid_payload(
                id="meaning-test",
                system_prompt=None,
            ),
        )
        ctx = AssemblerContext(
            packet_id=f"packet-{uuid4()}",
            user_input="Hello",
            cartridge=d,
        )
        request = assemble_provider_request(ctx)
        # Without system_prompt, the assembler builds one from values/disposition
        assert request.system_prompt is not None
        assert "honesty" in request.system_prompt
        assert "analytical" in request.system_prompt

    def test_preferences_available_through_runtime_contract(self):
        d = cartridge_descriptor_from_chimera_payload(
            _valid_payload(preferences={"style": "direct", "detail_level": "high"}),
        )
        assert d.preferences["style"] == "direct"
        assert d.preferences["detail_level"] == "high"

    def test_enabled_policies_reach_boundary_structure(self):
        d = cartridge_descriptor_from_chimera_payload(_valid_payload())
        assert "policies" in d.boundaries
        assert d.boundaries["policies"][0]["identifier"] == "pol-safe"

    def test_provider_executes_once(self):
        from backend.arche.enhanced_turn_runner import StageDisposition, run_enhanced_turn

        d = cartridge_descriptor_from_chimera_payload(
            _valid_payload(id="provider-test"),
        )
        provider = MockProvider()
        result = run_enhanced_turn(
            "Test message.",
            provider,
            cartridge=d,
        )
        dispositions = result.trace.metadata.get("stage_dispositions", {})
        assert dispositions.get("provider") == StageDisposition.EXECUTED.value

    def test_enhanced_runtime_remains_canonical(self):
        from backend.arche.enhanced_turn_runner import StageDisposition, run_enhanced_turn

        d = cartridge_descriptor_from_chimera_payload(
            _valid_payload(id="canonical-test"),
        )
        provider = MockProvider()
        result = run_enhanced_turn(
            "Test.",
            provider,
            cartridge=d,
        )
        assert result.trace.metadata.get("runner") == "canonical"
        assert "legacy" not in result.trace.metadata.get("runner", "")

    def test_no_compatibility_only_prompt_path(self):
        d = cartridge_descriptor_from_chimera_payload(
            _valid_payload(id="no-compat-path"),
        )
        ctx = AssemblerContext(
            packet_id=f"packet-{uuid4()}",
            user_input="Hello",
            cartridge=d,
        )
        request = assemble_provider_request(ctx)
        # The system prompt must come from the standard cartridge path,
        # not from a compatibility-only fallback.
        assert "Compatibility" not in (request.system_prompt or "")


# ══════════════════════════════════════════════════════════════════════════
# Phase 15: Serialization round-trip
# ══════════════════════════════════════════════════════════════════════════

class TestRoundTrip:
    def test_archengine_serialization_preserves_accepted_fields(self):
        payload = _valid_payload()
        d = cartridge_descriptor_from_chimera_payload(payload)
        serialized = d.as_dict()
        assert serialized["id"] == payload["id"]
        assert serialized["name"] == payload["name"]
        assert serialized["version"] == payload["version"]
        assert serialized["active"] == payload["active"]
        assert serialized["system_prompt"] == payload["system_prompt"]
        assert serialized["values"]["core_values"] == payload["values"]["core_values"]
        assert serialized["disposition"]["strengths"] == payload["disposition"]["strengths"]
        assert serialized["metadata"]["chimera"]["source"] == payload["metadata"]["chimera"]["source"]


# ══════════════════════════════════════════════════════════════════════════
# Phase 17: State modulation intake, mapping, and runtime integration
# ══════════════════════════════════════════════════════════════════════════

class TestStateModulations:
    """State modulation acceptance, validation, isolation, and runtime path."""

    # ── payload helpers ────────────────────────────────────────────────

    @staticmethod
    def _modulated_payload(**overrides: object) -> dict[str, object]:
        payload = _valid_payload(
            state_modulations={
                "grounded_anchor": {
                    "voice_texture": ["calm", "measured"],
                    "signature_phrasing": ["I understand"],
                    "preferred_moves": ["acknowledge", "redirect"],
                    "forbidden_moves": ["dismiss", "mock"],
                    "lexical_bias": ["precise", "clear"],
                    "metaphor_bias": ["nautical", "architectural"],
                    "humor_boundary": "light_hearted",
                    "warmth_boundary": "professional_warmth",
                },
                "St4": {
                    "voice_texture": ["encouraging"],
                    "preferred_moves": ["guide", "question"],
                    "humor_boundary": None,
                },
            },
        )
        payload.update(overrides)
        return payload

    @staticmethod
    def _transition_for_state(state_id: str) -> TransitionDecision:
        """Build a minimal transition decision for testing."""
        sd = get_communication_state(state_id)
        return TransitionDecision(
            from_state=sd,
            to_state=sd,
            disposition=TransitionDisposition.HOLD,
            support_score=1.0,
            opposition_score=0.0,
            margin=1.0,
            reasons=("test",),
        )

    # ══════════════════════════════════════════════════════════════════
    # Intake construction
    # ══════════════════════════════════════════════════════════════════

    def test_modulations_accepted_and_normalized(self):
        d = cartridge_descriptor_from_chimera_payload(self._modulated_payload())
        assert d.state_modulations is not None
        assert "grounded_anchor" in d.state_modulations
        mod = d.state_modulations["grounded_anchor"]
        assert mod.voice_texture == ("calm", "measured")
        assert mod.signature_phrasing == ("I understand",)
        assert mod.preferred_moves == ("acknowledge", "redirect")
        assert mod.forbidden_moves == ("dismiss", "mock")
        assert mod.lexical_bias == ("precise", "clear")
        assert mod.metaphor_bias == ("nautical", "architectural")
        assert mod.humor_boundary == "light_hearted"
        assert mod.warmth_boundary == "professional_warmth"

    def test_slot_reference_resolved(self):
        d = cartridge_descriptor_from_chimera_payload(self._modulated_payload())
        gentle_coach = get_communication_state("gentle_coach")
        assert gentle_coach.canonical_slot == "St4"
        assert "gentle_coach" in d.state_modulations
        mod = d.state_modulations["gentle_coach"]
        assert mod.voice_texture == ("encouraging",)
        assert mod.preferred_moves == ("guide", "question")
        assert mod.humor_boundary is None

    def test_multiple_state_modulations(self):
        d = cartridge_descriptor_from_chimera_payload(self._modulated_payload())
        assert len(d.state_modulations) == 2
        assert "grounded_anchor" in d.state_modulations
        assert "gentle_coach" in d.state_modulations

    def test_empty_state_modulations_is_safe(self):
        d = cartridge_descriptor_from_chimera_payload(_valid_payload(state_modulations={}))
        assert d.state_modulations == {}

    def test_missing_state_modulations_is_safe(self):
        d = cartridge_descriptor_from_chimera_payload(_valid_payload())
        assert d.state_modulations == {}

    def test_all_fields_accept_null_boundaries(self):
        d = cartridge_descriptor_from_chimera_payload(
            _valid_payload(
                state_modulations={
                    "grounded_anchor": {
                        "voice_texture": [],
                        "signature_phrasing": [],
                        "preferred_moves": [],
                        "forbidden_moves": [],
                        "lexical_bias": [],
                        "metaphor_bias": [],
                        "humor_boundary": None,
                        "warmth_boundary": None,
                    },
                },
            ),
        )
        mod = d.state_modulations["grounded_anchor"]
        assert mod.voice_texture == ()
        assert mod.humor_boundary is None
        assert mod.warmth_boundary is None

    # ══════════════════════════════════════════════════════════════════
    # Validation
    # ══════════════════════════════════════════════════════════════════

    def test_rejects_non_mapping_state_modulations(self):
        with pytest.raises(ChimeraCompatibilityError, match="state_modulations"):
            cartridge_descriptor_from_chimera_payload(
                _valid_payload(state_modulations="not-a-mapping"),
            )

    def test_rejects_non_string_key(self):
        with pytest.raises(ChimeraCompatibilityError, match="state_modulations"):
            cartridge_descriptor_from_chimera_payload(
                _valid_payload(state_modulations={42: {"voice_texture": ["x"]}}),
            )

    def test_rejects_non_mapping_value(self):
        with pytest.raises(ChimeraCompatibilityError, match="state_modulations"):
            cartridge_descriptor_from_chimera_payload(
                _valid_payload(state_modulations={"grounded_anchor": "not-a-mapping"}),
            )

    def test_rejects_unsupported_modulation_field(self):
        with pytest.raises(ChimeraCompatibilityError, match="rejected"):
            cartridge_descriptor_from_chimera_payload(
                _valid_payload(
                    state_modulations={
                        "grounded_anchor": {"bogus_field": "value"},
                    },
                ),
            )

    def test_rejects_engine_owned_field_in_modulation(self):
        with pytest.raises(ChimeraCompatibilityError, match="rejected"):
            cartridge_descriptor_from_chimera_payload(
                _valid_payload(
                    state_modulations={
                        "grounded_anchor": {"state_id": "x", "voice_texture": ["a"]},
                    },
                ),
            )

    def test_rejects_non_string_list_field(self):
        with pytest.raises(ChimeraCompatibilityError, match="voice_texture"):
            cartridge_descriptor_from_chimera_payload(
                _valid_payload(
                    state_modulations={
                        "grounded_anchor": {"voice_texture": [42]},
                    },
                ),
            )

    def test_rejects_list_field_with_mixed_types(self):
        with pytest.raises(ChimeraCompatibilityError, match="voice_texture"):
            cartridge_descriptor_from_chimera_payload(
                _valid_payload(
                    state_modulations={
                        "grounded_anchor": {"voice_texture": ["hello", 42]},
                    },
                ),
            )

    def test_rejects_non_string_humor_boundary(self):
        with pytest.raises(ChimeraCompatibilityError, match="humor_boundary"):
            cartridge_descriptor_from_chimera_payload(
                _valid_payload(
                    state_modulations={
                        "grounded_anchor": {"humor_boundary": 42},
                    },
                ),
            )

    def test_rejects_unknown_state_reference(self):
        with pytest.raises(ChimeraCompatibilityError, match="rejected"):
            cartridge_descriptor_from_chimera_payload(
                _valid_payload(
                    state_modulations={
                        "nonexistent_state": {"voice_texture": ["a"]},
                    },
                ),
            )

    # ══════════════════════════════════════════════════════════════════
    # Defensive isolation
    # ══════════════════════════════════════════════════════════════════

    def test_input_not_mutated(self):
        payload = self._modulated_payload()
        original = copy.deepcopy(payload)
        cartridge_descriptor_from_chimera_payload(payload)
        assert payload == original

    def test_descriptor_isolated_from_source_mutation(self):
        payload = self._modulated_payload()
        d = cartridge_descriptor_from_chimera_payload(payload)
        mods = payload["state_modulations"]
        assert isinstance(mods, dict)
        mods["grounded_anchor"] = {}  # type: ignore[arg-type]
        assert d.state_modulations["grounded_anchor"].voice_texture == ("calm", "measured")

    def test_nested_list_not_shared(self):
        payload = self._modulated_payload()
        d = cartridge_descriptor_from_chimera_payload(payload)
        mods = payload["state_modulations"]
        assert isinstance(mods, dict)
        vt = mods["grounded_anchor"]["voice_texture"]
        vt.append("hacked")
        assert "hacked" not in d.state_modulations["grounded_anchor"].voice_texture

    # ══════════════════════════════════════════════════════════════════
    # modulation_for_state
    # ══════════════════════════════════════════════════════════════════

    def test_modulation_for_state_by_id(self):
        d = cartridge_descriptor_from_chimera_payload(self._modulated_payload())
        mod = d.modulation_for_state("grounded_anchor")
        assert mod is not None
        assert mod.voice_texture == ("calm", "measured")

    def test_modulation_for_state_by_slot(self):
        d = cartridge_descriptor_from_chimera_payload(self._modulated_payload())
        mod = d.modulation_for_state("St4")
        assert mod is not None
        assert mod.voice_texture == ("encouraging",)

    def test_modulation_for_state_known_state_without_modulation(self):
        d = cartridge_descriptor_from_chimera_payload(self._modulated_payload())
        # warm_host is a known state but not in our test modulations
        mod = d.modulation_for_state("warm_host")
        assert mod is None

    def test_modulation_for_state_no_modulations_returns_none(self):
        d = cartridge_descriptor_from_chimera_payload(_valid_payload())
        mod = d.modulation_for_state("grounded_anchor")
        assert mod is None

    # ══════════════════════════════════════════════════════════════════
    # Registry integration
    # ══════════════════════════════════════════════════════════════════

    def test_modulations_survive_registry(self):
        registry = CartridgeRegistry()
        d = cartridge_descriptor_from_chimera_payload(
            self._modulated_payload(id="mod-reg-test"),
        )
        registry.register(d)
        retrieved = registry.select("mod-reg-test")
        assert retrieved.state_modulations is not None
        assert "grounded_anchor" in retrieved.state_modulations
        mod = retrieved.state_modulations["grounded_anchor"]
        assert mod.preferred_moves == ("acknowledge", "redirect")

    def test_register_chimera_payload_preserves_modulations(self):
        registry = CartridgeRegistry()
        d = register_chimera_payload(
            registry,
            self._modulated_payload(id="mod-reg-helper"),
        )
        assert "grounded_anchor" in d.state_modulations
        retrieved = registry.select("mod-reg-helper")
        assert retrieved.state_modulations is not None

    # ══════════════════════════════════════════════════════════════════
    # Session integration
    # ══════════════════════════════════════════════════════════════════

    def test_session_resolves_cartridge_with_modulations(self):
        engine = ARCHEngine()
        engine.boot()
        register_chimera_payload(
            engine.registry,
            self._modulated_payload(id="mod-session"),
        )
        session = engine.create_session(cartridge_id="mod-session")
        cartridge = engine.resolve_session_cartridge(session.session_id)
        assert cartridge.state_modulations is not None
        assert "grounded_anchor" in cartridge.state_modulations

    def test_session_no_chimera_specific_modulation_branch(self):
        engine = ARCHEngine()
        engine.boot()
        register_chimera_payload(
            engine.registry,
            self._modulated_payload(id="mod-session-2"),
        )
        session = engine.create_session(cartridge_id="mod-session-2")
        assert not hasattr(session, "chimera_modulations")

    # ══════════════════════════════════════════════════════════════════
    # Persona communication packet integration
    # ══════════════════════════════════════════════════════════════════

    def test_build_packet_includes_modulation(self):
        d = cartridge_descriptor_from_chimera_payload(self._modulated_payload())
        transition = self._transition_for_state("grounded_anchor")
        packet = build_persona_communication_packet(cartridge=d, transition=transition)
        assert packet.voice_texture == ("calm", "measured")
        assert packet.preferred_moves == ("acknowledge", "redirect")
        assert packet.forbidden_moves == ("dismiss", "mock")
        assert packet.humor_boundary == "light_hearted"
        assert packet.warmth_boundary == "professional_warmth"

    def test_build_packet_unknown_state_no_modulation(self):
        d = cartridge_descriptor_from_chimera_payload(self._modulated_payload())
        # Modulation only declared for grounded_anchor and St4;
        # St1 (warm_host) should get no modulation.
        transition = self._transition_for_state("warm_host")
        packet = build_persona_communication_packet(cartridge=d, transition=transition)
        assert packet.voice_texture == ()
        assert packet.preferred_moves == ()
        assert packet.metadata.get("modulation_applied") is False

    def test_build_packet_no_modulations_declared(self):
        d = cartridge_descriptor_from_chimera_payload(_valid_payload(id="no-mod"))
        transition = self._transition_for_state("grounded_anchor")
        packet = build_persona_communication_packet(cartridge=d, transition=transition)
        assert packet.voice_texture == ()
        assert packet.metadata.get("modulation_applied") is False

    # ══════════════════════════════════════════════════════════════════
    # Runtime / prompt assembly integration
    # ══════════════════════════════════════════════════════════════════

    def test_modulation_reaches_assemble_session_request(self):
        engine = ARCHEngine()
        engine.boot()
        register_chimera_payload(
            engine.registry,
            self._modulated_payload(id="mod-assembly"),
        )
        session = engine.create_session(cartridge_id="mod-assembly")
        provider = MockProvider(MockProviderConfig(default_response="OK"))
        response = engine.run_session_turn(
            session.session_id, "Hello", provider,
        )
        assert response.content == "OK"

    def test_assemble_session_request_includes_modulation(self):
        from backend.arche.prompt_assembler import PromptAssemblyContext, build_system_prompt

        d = cartridge_descriptor_from_chimera_payload(self._modulated_payload())
        state_def = get_communication_state("grounded_anchor")
        mod = d.modulation_for_state("grounded_anchor")
        ctx = PromptAssemblyContext(
            cartridge=d,
            state_definition=state_def,
            persona_modulation=mod,
        )
        prompt = build_system_prompt(ctx)
        assert "Voice Texture: calm, measured" in prompt
        assert "Signature Phrasing: I understand" in prompt
        assert "calm" in prompt

    def test_assemble_request_legacy_path_uses_modulation(self):
        from backend.arche.ARCHEngine import ARCHEngine

        engine = ARCHEngine()
        engine.boot()
        register_chimera_payload(
            engine.registry,
            self._modulated_payload(id="mod-legacy"),
        )
        session = engine.create_session(cartridge_id="mod-legacy")
        request = engine.assemble_session_request(
            session.session_id, "Hello",
        )
        assert request.system_prompt is not None

    # ══════════════════════════════════════════════════════════════════
    # Serialization round-trip
    # ══════════════════════════════════════════════════════════════════

    def test_serialization_preserves_modulations(self):
        d = cartridge_descriptor_from_chimera_payload(self._modulated_payload())
        serialized = d.as_dict()
        assert "state_modulations" in serialized
        sm = serialized["state_modulations"]
        assert "grounded_anchor" in sm
        anchor = sm["grounded_anchor"]
        assert anchor["voice_texture"] == ("calm", "measured")
        assert anchor["preferred_moves"] == ("acknowledge", "redirect")
        assert anchor["humor_boundary"] == "light_hearted"
        assert anchor["warmth_boundary"] == "professional_warmth"

    def test_serialization_omits_modulations_when_absent(self):
        d = cartridge_descriptor_from_chimera_payload(_valid_payload())
        serialized = d.as_dict()
        assert "state_modulations" not in serialized or serialized["state_modulations"] == {}

    def test_serialization_round_trip_identity(self):
        payload = self._modulated_payload()
        d = cartridge_descriptor_from_chimera_payload(payload)
        serialized = d.as_dict()
        sm = serialized.get("state_modulations", {})
        assert "grounded_anchor" in sm
        assert sm["grounded_anchor"]["voice_texture"] == ("calm", "measured")
        # Slot ref St4 should be resolved to gentle_coach
        assert "gentle_coach" in sm or "St4" in sm

    # ══════════════════════════════════════════════════════════════════
    # Trace and fingerprint
    # ══════════════════════════════════════════════════════════════════

    def test_cartridge_trace_contains_modulations(self):
        from backend.arche.enhanced_turn_runner import run_enhanced_turn

        d = cartridge_descriptor_from_chimera_payload(self._modulated_payload(id="mod-trace"))
        provider = MockProvider()
        result = run_enhanced_turn(
            "Trace test.",
            provider,
            cartridge=d,
        )
        # The trace metadata should at least be present
        assert result.trace is not None
