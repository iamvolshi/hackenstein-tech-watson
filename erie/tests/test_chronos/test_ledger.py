"""Tests for chronos noun ledger — primitives, refinement, projection."""

from __future__ import annotations

import pytest

from erie.chronos import (
    activate_world,
    canonical_concept_id,
    canonical_refinement_id,
    create_world,
    derive_noun_registry,
    discover_nouns,
    get_object,
    is_refinement_id,
    lookup_noun,
    refine_concept,
    sync_nouns,
)
from erie.chronos.exceptions import (
    ChronosCompositionError,
    ChronosStateError,
)
from erie.chronos.models import ConceptRefinement, PrimitiveCategory
from erie.chronos.ontology import primitive_category_for


def _world(content: str = "Then Alice manages the bakery. Acme Corporation runs the Enterprise Portal."):
    world = activate_world(create_world("acme"))
    return sync_nouns(world, discover_nouns(content))


def _object_id(world, key: str) -> str:
    for obj in world.objects:
        if obj.object_key == key:
            return obj.object_id
    raise AssertionError(f"Object {key!r} not found.")


class TestPrimitiveClassification:
    def test_derivation(self) -> None:
        assert primitive_category_for(canonical_concept_id("person")) == (
            PrimitiveCategory.PERSON
        )
        assert primitive_category_for(canonical_concept_id("place")) == (
            PrimitiveCategory.PLACE
        )
        assert primitive_category_for(canonical_concept_id("organization")) == (
            PrimitiveCategory.THING
        )
        assert primitive_category_for(canonical_concept_id("system")) == (
            PrimitiveCategory.THING
        )
        assert primitive_category_for("") == PrimitiveCategory.THING
        assert primitive_category_for("concept_unknown") == PrimitiveCategory.THING

    def test_every_noun_has_exactly_one_primitive(self) -> None:
        world = _world()
        registry = derive_noun_registry(world)
        assert registry.summary.total_nouns > 0
        for entry in registry.entries:
            assert entry.primitive_category in PrimitiveCategory
            assert entry.primitive_category == primitive_category_for(entry.concept_id)
        assert (
            registry.summary.person_nouns
            + registry.summary.place_nouns
            + registry.summary.thing_nouns
        ) == registry.summary.total_nouns

    def test_person_and_thing_projection(self) -> None:
        from erie.chronos import refine_concept as _rc

        world = _world()
        # Refine unclassified Alice to the person concept — the primitive
        # category follows deterministically.
        alice_id = _object_id(world, "alice")
        world = _rc(world, alice_id, canonical_concept_id("person"))
        registry = derive_noun_registry(world)
        alice = lookup_noun(registry, "alice")
        assert alice is not None
        assert alice.primitive_category == PrimitiveCategory.PERSON
        acme = lookup_noun(registry, "acme corporation")
        assert acme is not None
        assert acme.primitive_category == PrimitiveCategory.THING
        assert registry.summary.person_nouns >= 1
        assert registry.summary.thing_nouns >= 2
        assert registry.summary.place_nouns == 0

    def test_summary_primitive_distribution(self) -> None:
        world = _world()
        registry = derive_noun_registry(world)
        by_category = dict(registry.summary.primitive_distribution)
        assert by_category[PrimitiveCategory.PERSON] == registry.summary.person_nouns
        assert by_category[PrimitiveCategory.PLACE] == registry.summary.place_nouns
        assert by_category[PrimitiveCategory.THING] == registry.summary.thing_nouns


class TestRefinement:
    def test_refines_without_changing_identity(self) -> None:
        world = _world()
        # "enterprise" is discovered unclassified (Thing) — a genuine
        # refinement target, unlike already-classified nouns.
        enterprise_id = _object_id(world, "enterprise")
        before = get_object(world, enterprise_id)
        assert before.concept == ""
        world = refine_concept(
            world, enterprise_id, canonical_concept_id("business_domain")
        )
        after = get_object(world, enterprise_id)
        assert after.object_id == before.object_id
        assert after.object_key == before.object_key
        assert after.concept == canonical_concept_id("business_domain")

    def test_refinement_history_recorded(self) -> None:
        world = _world()
        enterprise_id = _object_id(world, "enterprise")
        world = refine_concept(
            world, enterprise_id, canonical_concept_id("business_domain")
        )
        obj = get_object(world, enterprise_id)
        assert len(obj.refinements) == 1
        refinement = obj.refinements[0]
        assert refinement.object_id == enterprise_id
        assert refinement.previous_concept == ""
        assert refinement.new_concept == canonical_concept_id("business_domain")
        assert is_refinement_id(refinement.refinement_id)
        assert refinement.refinement_id == canonical_refinement_id(
            enterprise_id, 0, "", canonical_concept_id("business_domain")
        )

    def test_refinement_chain(self) -> None:
        world = _world()
        enterprise_id = _object_id(world, "enterprise")
        world = refine_concept(
            world, enterprise_id, canonical_concept_id("business_domain")
        )
        world = refine_concept(world, enterprise_id, canonical_concept_id("capability"))
        obj = get_object(world, enterprise_id)
        assert len(obj.refinements) == 2
        assert obj.refinements[0].new_concept == canonical_concept_id("business_domain")
        assert obj.refinements[1].previous_concept == canonical_concept_id(
            "business_domain"
        )
        assert obj.refinements[1].new_concept == canonical_concept_id("capability")
        assert obj.concept == canonical_concept_id("capability")

    def test_same_concept_is_noop(self) -> None:
        world = _world()
        enterprise_id = _object_id(world, "enterprise")
        world = refine_concept(
            world, enterprise_id, canonical_concept_id("business_domain")
        )
        assert (
            refine_concept(world, enterprise_id, canonical_concept_id("business_domain"))
            is world
        )

    def test_non_canonical_concept_rejected(self) -> None:
        world = _world()
        enterprise_id = _object_id(world, "enterprise")
        with pytest.raises(ChronosCompositionError, match="canonical ontology concept"):
            refine_concept(world, enterprise_id, "concept_unknown")
        with pytest.raises(ChronosCompositionError, match="canonical ontology concept"):
            refine_concept(world, enterprise_id, "")

    def test_unknown_object(self) -> None:
        from erie.chronos.exceptions import ChronosNotFoundError

        with pytest.raises(ChronosNotFoundError, match="not found"):
            refine_concept(_world(), "object_missing", canonical_concept_id("system"))

    def test_retired_never_refines(self) -> None:
        from erie.chronos import retire_object

        world = _world()
        enterprise_id = _object_id(world, "enterprise")
        world = retire_object(world, enterprise_id)
        with pytest.raises(ChronosStateError, match="retired"):
            refine_concept(world, enterprise_id, canonical_concept_id("business_domain"))

    def test_refinement_preserves_everything_else(self) -> None:
        from erie.chronos import materialize
        from erie.chronos.materialization import MaterializationReason

        world = _world()
        enterprise_id = _object_id(world, "enterprise")
        world = materialize(world, enterprise_id, MaterializationReason.DEMAND)
        before = get_object(world, enterprise_id)
        world = refine_concept(
            world, enterprise_id, canonical_concept_id("business_domain")
        )
        after = get_object(world, enterprise_id)
        assert after.maturity == before.maturity
        assert after.occurrence_count == before.occurrence_count
        assert after.evidence_count == before.evidence_count
        assert after.materialization_state == before.materialization_state
        assert after.version == before.version
        assert after.checksum == before.checksum

    def test_ledger_reflects_refinement(self) -> None:
        world = _world()
        enterprise_id = _object_id(world, "enterprise")
        world = refine_concept(
            world, enterprise_id, canonical_concept_id("business_domain")
        )
        registry = derive_noun_registry(world)
        enterprise = lookup_noun(registry, "enterprise")
        assert enterprise is not None
        assert enterprise.concept_id == canonical_concept_id("business_domain")
        assert enterprise.primitive_category == PrimitiveCategory.THING  # derived, stable


class TestLedgerCompleteness:
    def test_every_discovered_noun_in_ledger(self) -> None:
        world = _world()
        registry = derive_noun_registry(world)
        assert registry.summary.total_nouns == world.summary.total_objects
        ledger_keys = {entry.canonical_name for entry in registry.entries}
        object_keys = {obj.object_key for obj in world.objects}
        assert ledger_keys == object_keys

    def test_materialization_never_determines_existence(self) -> None:
        from erie.chronos import materialize
        from erie.chronos.materialization import MaterializationReason

        world = _world()
        acme_id = _object_id(world, "acme corporation")
        world = materialize(world, acme_id, MaterializationReason.DEMAND)
        registry = derive_noun_registry(world)
        # Materialized and existence-only nouns are both present.
        assert lookup_noun(registry, "acme corporation") is not None
        assert lookup_noun(registry, "enterprise portal") is not None
        assert registry.summary.total_nouns == world.summary.total_objects

    def test_retirement_never_removes_from_ledger(self) -> None:
        from erie.chronos import retire_object

        world = _world()
        acme_id = _object_id(world, "acme corporation")
        world = retire_object(world, acme_id)
        registry = derive_noun_registry(world)
        acme = lookup_noun(registry, "acme corporation")
        assert acme is not None  # no noun may be discarded
        assert registry.summary.total_nouns == world.summary.total_objects

    def test_no_duplicates(self) -> None:
        world = _world()
        registry = derive_noun_registry(world)
        names = [entry.canonical_name for entry in registry.entries]
        assert len(names) == len(set(names))
        assert names == sorted(names)


class TestLedgerIntegrity:
    def test_deterministic_lookup(self) -> None:
        world = _world()
        registry = derive_noun_registry(world)
        acme = lookup_noun(registry, "acme corporation")
        assert acme is not None
        assert lookup_noun(registry, acme.noun_id) == acme
        assert lookup_noun(registry, "absent") is None

    def test_ledger_is_projection_only(self) -> None:
        world = _world()
        first = derive_noun_registry(world)
        second = derive_noun_registry(world)
        assert first == second


class TestRefinementValidation:
    def test_chain_break_rejected(self) -> None:
        from erie.chronos.models import KnowledgeObject
        from erie.chronos.validation import validate_knowledge_object

        world = _world()
        acme_id = _object_id(world, "acme corporation")
        obj = get_object(world, acme_id)
        org = canonical_concept_id("organization")
        sys_c = canonical_concept_id("system")
        broken = KnowledgeObject(
            object_id=obj.object_id,
            object_key=obj.object_key,
            concept=sys_c,
            content=obj.content,
            checksum=obj.checksum,
            version=1,
            changes=obj.changes,
            refinements=(
                ConceptRefinement(
                    refinement_id=canonical_refinement_id(acme_id, 0, "", org),
                    object_id=acme_id,
                    previous_concept="",
                    new_concept=org,
                ),
                ConceptRefinement(
                    refinement_id=canonical_refinement_id(acme_id, 1, "bogus", sys_c),
                    object_id=acme_id,
                    previous_concept="bogus",
                    new_concept=sys_c,
                ),
            ),
        )
        result = validate_knowledge_object(broken)
        assert not result.valid
        assert any(i.code == "refinement_chain_break" for i in result.issues)

    def test_concept_history_mismatch_rejected(self) -> None:
        from erie.chronos.models import KnowledgeObject
        from erie.chronos.validation import validate_knowledge_object

        world = _world()
        acme_id = _object_id(world, "acme corporation")
        obj = get_object(world, acme_id)
        org = canonical_concept_id("organization")
        stale = KnowledgeObject(
            object_id=obj.object_id,
            object_key=obj.object_key,
            concept="",  # does not match the latest refinement
            content=obj.content,
            checksum=obj.checksum,
            version=1,
            changes=obj.changes,
            refinements=(
                ConceptRefinement(
                    refinement_id=canonical_refinement_id(acme_id, 0, "", org),
                    object_id=acme_id,
                    previous_concept="",
                    new_concept=org,
                ),
            ),
        )
        result = validate_knowledge_object(stale)
        assert not result.valid
        assert any(i.code == "concept_history_mismatch" for i in result.issues)

    def test_record_primitive_mismatch_rejected(self) -> None:
        from erie.chronos.models import NounRecord
        from erie.chronos.validation import validate_noun_record

        record = NounRecord(
            noun_id="object_1",
            canonical_name="acme",
            concept_id=canonical_concept_id("person"),
            primitive_category=PrimitiveCategory.THING,  # wrong derivation
            checksum="a" * 64,
        )
        result = validate_noun_record(record)
        assert not result.valid
        assert any(i.code == "primitive_mismatch" for i in result.issues)


class TestIntegration:
    def test_ledger_root_of_cognition(self) -> None:
        world = _world()
        enterprise_id = _object_id(world, "enterprise")

        # Everything begins as a noun: Thing (unclassified at discovery).
        registry = derive_noun_registry(world)
        enterprise = lookup_noun(registry, "enterprise")
        assert enterprise.primitive_category == PrimitiveCategory.THING

        # Refinement matures understanding without recreating the noun.
        world = refine_concept(
            world, enterprise_id, canonical_concept_id("business_domain")
        )
        registry = derive_noun_registry(world)
        enterprise = lookup_noun(registry, "enterprise")
        assert enterprise.concept_id == canonical_concept_id("business_domain")
        assert enterprise.primitive_category == PrimitiveCategory.THING

        # The ledger remains the single existence surface.
        assert registry.summary.total_nouns == world.summary.total_objects
        obj = get_object(world, enterprise_id)
        assert len(obj.refinements) == 1
