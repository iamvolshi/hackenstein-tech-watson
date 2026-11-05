"""Tests for the chronos ontology — registry, traversal, integrity."""

from __future__ import annotations

import pytest

from erie.chronos.exceptions import ChronosNotFoundError
from erie.chronos.identity import (
    canonical_concept_id,
    canonical_ontology_id,
)
from erie.chronos.ontology import (
    CANONICAL_ONTOLOGY,
    ONTOLOGY_NAME,
    Ontology,
    OntologyConcept,
    OntologySummary,
    ancestors,
    canonical_ontology,
    children,
    compute_ontology_summary,
    concepts,
    descendants,
    get_concept,
    is_ancestor,
    is_canonical_concept_id,
    organization_hierarchy,
    parent,
    root_concepts,
)
from erie.chronos.validation import validate_ontology

CONCEPT_NAMES = {
    "organization",
    "business_domain",
    "capability",
    "knowledge_domain",
    "system",
    "collection",
    "artifact",
    "person",
    "place",
    "asset",
    "product",
    "service",
    "process",
    "policy",
    "event",
}


def _concept_id(name: str) -> str:
    return canonical_concept_id(name)


class TestCanonicalOntology:
    def test_contains_all_canonical_concepts(self) -> None:
        assert {c.name for c in CANONICAL_ONTOLOGY.concepts} == CONCEPT_NAMES

    def test_identity(self) -> None:
        assert CANONICAL_ONTOLOGY.ontology_id == canonical_ontology_id(ONTOLOGY_NAME)
        assert CANONICAL_ONTOLOGY.name == ONTOLOGY_NAME

    def test_deterministic_build(self) -> None:
        assert canonical_ontology() == CANONICAL_ONTOLOGY

    def test_single_root(self) -> None:
        roots = root_concepts(CANONICAL_ONTOLOGY)
        assert len(roots) == 1
        assert roots[0].name == "organization"

    def test_summary(self) -> None:
        summary = CANONICAL_ONTOLOGY.summary
        assert summary.concept_count == 15
        assert summary.root_count == 1
        assert summary.max_depth == 6
        assert summary.depth_distribution == (
            (0, 1),
            (1, 9),
            (2, 1),
            (3, 1),
            (4, 1),
            (5, 1),
            (6, 1),
        )

    def test_canonical_validation_passes(self) -> None:
        assert validate_ontology(CANONICAL_ONTOLOGY).valid

    def test_immutable(self) -> None:
        with pytest.raises(Exception):
            CANONICAL_ONTOLOGY.concepts = ()  # type: ignore[misc]

    def test_concepts_ordered_by_id(self) -> None:
        ids = [c.concept_id for c in concepts(CANONICAL_ONTOLOGY)]
        assert ids == sorted(ids)

    def test_no_customer_knowledge(self) -> None:
        # The ontology contains categories of reality only — never instances.
        for concept in CANONICAL_ONTOLOGY.concepts:
            assert concept.name == concept.name.lower()
        assert not any(
            "alice" in c.name or "acme" in c.name for c in CANONICAL_ONTOLOGY.concepts
        )


class TestConceptLookup:
    def test_get_concept(self) -> None:
        concept = get_concept(CANONICAL_ONTOLOGY, _concept_id("policy"))
        assert concept.name == "policy"
        assert "rule" in concept.description

    def test_get_concept_not_found(self) -> None:
        with pytest.raises(ChronosNotFoundError, match="not found"):
            get_concept(CANONICAL_ONTOLOGY, "concept_missing")

    def test_is_canonical_concept_id(self) -> None:
        assert is_canonical_concept_id(_concept_id("person"))
        assert is_canonical_concept_id(_concept_id("event"))
        assert not is_canonical_concept_id("concept_missing")
        assert not is_canonical_concept_id("")
        assert not is_canonical_concept_id("organization")

    def test_identity_deterministic(self) -> None:
        assert canonical_concept_id("Organization") == canonical_concept_id("organization")


class TestHierarchy:
    def test_organization_hierarchy_chain(self) -> None:
        chain = organization_hierarchy(CANONICAL_ONTOLOGY)
        assert [c.name for c in chain] == [
            "organization",
            "business_domain",
            "capability",
            "knowledge_domain",
            "system",
            "collection",
            "artifact",
        ]
        for lower, upper in zip(chain[1:], chain[:-1]):
            assert lower.parent_id == upper.concept_id

    def test_parent_relationships(self) -> None:
        assert (
            parent(CANONICAL_ONTOLOGY, _concept_id("business_domain")).concept_id
            == _concept_id("organization")
        )
        assert (
            parent(CANONICAL_ONTOLOGY, _concept_id("artifact")).concept_id
            == _concept_id("collection")
        )
        assert parent(CANONICAL_ONTOLOGY, _concept_id("organization")) is None

    def test_children(self) -> None:
        org_children = children(CANONICAL_ONTOLOGY, _concept_id("organization"))
        assert {c.name for c in org_children} == {
            "business_domain",
            "person",
            "place",
            "asset",
            "product",
            "service",
            "process",
            "policy",
            "event",
        }
        assert children(CANONICAL_ONTOLOGY, _concept_id("artifact")) == ()

    def test_children_deterministic_order(self) -> None:
        ids = [c.concept_id for c in children(CANONICAL_ONTOLOGY, _concept_id("organization"))]
        assert ids == sorted(ids)

    def test_ancestors(self) -> None:
        chain = ancestors(CANONICAL_ONTOLOGY, _concept_id("artifact"))
        assert [c.name for c in chain] == [
            "organization",
            "business_domain",
            "capability",
            "knowledge_domain",
            "system",
            "collection",
        ]

    def test_ancestors_of_root(self) -> None:
        assert ancestors(CANONICAL_ONTOLOGY, _concept_id("organization")) == ()

    def test_descendants(self) -> None:
        names = {
            c.name for c in descendants(CANONICAL_ONTOLOGY, _concept_id("organization"))
        }
        assert names == CONCEPT_NAMES - {"organization"}

    def test_descendants_of_leaf(self) -> None:
        assert descendants(CANONICAL_ONTOLOGY, _concept_id("artifact")) == ()

    def test_is_ancestor(self) -> None:
        assert is_ancestor(
            CANONICAL_ONTOLOGY, _concept_id("organization"), _concept_id("artifact")
        )
        assert is_ancestor(
            CANONICAL_ONTOLOGY, _concept_id("knowledge_domain"), _concept_id("collection")
        )
        assert not is_ancestor(
            CANONICAL_ONTOLOGY, _concept_id("artifact"), _concept_id("organization")
        )
        assert not is_ancestor(
            CANONICAL_ONTOLOGY, _concept_id("organization"), _concept_id("organization")
        )
        assert not is_ancestor(
            CANONICAL_ONTOLOGY, _concept_id("person"), _concept_id("artifact")
        )


class TestComputeSummary:
    def test_derived_matches_stored(self) -> None:
        assert compute_ontology_summary(CANONICAL_ONTOLOGY) == CANONICAL_ONTOLOGY.summary


class TestValidateOntology:
    def test_missing_ontology(self) -> None:
        assert not validate_ontology(None).valid

    def test_duplicate_concept_id(self) -> None:
        concept = OntologyConcept(
            concept_id=_concept_id("person"), name="person"
        )
        ontology = Ontology(
            ontology_id=canonical_ontology_id("test"),
            name="test",
            concepts=(concept, concept),
        )
        result = validate_ontology(ontology)
        assert not result.valid
        assert any(i.code == "duplicate_concept_id" for i in result.issues)

    def test_duplicate_concept_name(self) -> None:
        ontology = Ontology(
            ontology_id=canonical_ontology_id("test"),
            name="test",
            concepts=(
                OntologyConcept(concept_id=_concept_id("a"), name="person"),
                OntologyConcept(concept_id=_concept_id("b"), name="person"),
            ),
        )
        result = validate_ontology(ontology)
        assert not result.valid
        assert any(i.code == "duplicate_concept_name" for i in result.issues)

    def test_unknown_parent(self) -> None:
        ontology = Ontology(
            ontology_id=canonical_ontology_id("test"),
            name="test",
            concepts=(
                OntologyConcept(
                    concept_id=_concept_id("a"),
                    name="a",
                    parent_id="concept_missing",
                ),
            ),
        )
        result = validate_ontology(ontology)
        assert not result.valid
        assert any(i.code == "unknown_parent" for i in result.issues)

    def test_self_cycle(self) -> None:
        concept = OntologyConcept(
            concept_id=_concept_id("a"), name="a", parent_id=_concept_id("a")
        )
        ontology = Ontology(
            ontology_id=canonical_ontology_id("test"),
            name="test",
            concepts=(concept,),
        )
        result = validate_ontology(ontology)
        assert not result.valid
        assert any(i.code == "cycle_detected" for i in result.issues)

    def test_mutual_cycle(self) -> None:
        a = OntologyConcept(
            concept_id=_concept_id("a"), name="a", parent_id=_concept_id("b")
        )
        b = OntologyConcept(
            concept_id=_concept_id("b"), name="b", parent_id=_concept_id("a")
        )
        ontology = Ontology(
            ontology_id=canonical_ontology_id("test"),
            name="test",
            concepts=(a, b),
        )
        result = validate_ontology(ontology)
        assert not result.valid
        assert any(i.code == "cycle_detected" for i in result.issues)

    def test_non_deterministic_order(self) -> None:
        a_id = _concept_id("a")
        b_id = _concept_id("b")
        sorted_ids = tuple(sorted([a_id, b_id]))
        reversed_concepts = tuple(
            OntologyConcept(concept_id=cid, name=cid) for cid in reversed(sorted_ids)
        )
        ontology = Ontology(
            ontology_id=canonical_ontology_id("test"),
            name="test",
            concepts=reversed_concepts,
            summary=compute_ontology_summary(
                Ontology(
                    ontology_id=canonical_ontology_id("test"),
                    name="test",
                    concepts=reversed_concepts,
                )
            ),
        )
        result = validate_ontology(ontology)
        assert not result.valid
        assert any(i.code == "non_deterministic_order" for i in result.issues)

    def test_summary_consistency(self) -> None:
        concept = OntologyConcept(concept_id=_concept_id("a"), name="a")
        ontology = Ontology(
            ontology_id=canonical_ontology_id("test"),
            name="test",
            concepts=(concept,),
            summary=OntologySummary(),  # stale
        )
        result = validate_ontology(ontology)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)


class TestSeparationOfOntologyAndKnowledge:
    def test_ontology_is_structure_only(self) -> None:
        # Concepts describe categories; nothing here is a customer instance.
        for concept in CANONICAL_ONTOLOGY.concepts:
            assert concept.name not in {
                "alice",
                "acme corporation",
                "vendor agreement #482",
                "employee handbook",
            }

    def test_event_is_placeholder(self) -> None:
        event = get_concept(CANONICAL_ONTOLOGY, _concept_id("event"))
        assert "placeholder" in event.description.lower()
