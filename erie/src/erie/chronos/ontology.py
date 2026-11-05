"""Chronos canonical world ontology.

CHRONOS-002 — the world model. This module defines the shape of the world
Chronos will ultimately learn:

  "What exists?"

The ontology is the collection of concepts describing categories of reality
— it is not customer knowledge. "Organization", "Contract", and "Policy" are
ontology concepts; "Acme Corporation", "Vendor Agreement #482", and "Employee
Handbook" are discovered knowledge that belongs to later milestones.

The canonical ontology is immutable, deterministic, and validated:

- unique ontology identities
- valid parent relationships
- acyclic hierarchy
- deterministic ordering (concepts are ordered by canonical concept id)
- immutable definitions (frozen dataclasses)

The ontology supports deterministic traversal: parents, children, ancestors,
descendants, root, and the canonical organization hierarchy:

  Organization -> Business Domain -> Capability -> Knowledge Domain
               -> System -> Collection -> Artifact

No learning occurs here. Nothing is discovered, extracted, or summarized.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.chronos.exceptions import ChronosNotFoundError, ChronosValidationError
from erie.chronos.identity import (
    canonical_concept_id,
    canonical_ontology_id,
    is_concept_id,
)
from erie.chronos.models import PrimitiveCategory

__all__ = [
    "CANONICAL_ONTOLOGY",
    "ONTOLOGY_NAME",
    "Ontology",
    "OntologyConcept",
    "OntologySummary",
    "ancestors",
    "canonical_ontology",
    "children",
    "compute_ontology_summary",
    "concepts",
    "descendants",
    "get_concept",
    "is_ancestor",
    "is_canonical_concept_id",
    "organization_hierarchy",
    "parent",
    "primitive_category_for",
    "root_concepts",
]

ONTOLOGY_NAME = "chronos"

# Canonical concept definitions: (name, description, parent name or "").
# The parent chain Organization -> Business Domain -> Capability ->
# Knowledge Domain -> System -> Collection -> Artifact is the hierarchy
# through which Chronos understands an organization.
_CANONICAL_CONCEPT_DEFINITIONS: tuple[tuple[str, str, str], ...] = (
    (
        "organization",
        "The top-level existence in a Chronos world — the entity being learned.",
        "",
    ),
    (
        "business_domain",
        "A major area of business activity within an organization.",
        "organization",
    ),
    (
        "capability",
        "A capacity an organization possesses to achieve a purpose.",
        "business_domain",
    ),
    (
        "knowledge_domain",
        "A bounded area of knowledge relevant to a capability.",
        "capability",
    ),
    (
        "system",
        "A structured assembly of parts serving an organizational purpose.",
        "knowledge_domain",
    ),
    (
        "collection",
        "A grouped set of artifacts within a knowledge domain.",
        "system",
    ),
    (
        "artifact",
        "A distinct item of recorded knowledge within a collection.",
        "collection",
    ),
    ("person", "A human being relevant to the organization.", "organization"),
    ("place", "A location relevant to the organization.", "organization"),
    (
        "asset",
        "A thing of value owned or controlled by the organization.",
        "organization",
    ),
    ("product", "A thing the organization offers to customers.", "organization"),
    (
        "service",
        "An offering of value delivered by the organization.",
        "organization",
    ),
    (
        "process",
        "A defined sequence of activities the organization performs.",
        "organization",
    ),
    (
        "policy",
        "A stated rule or principle governing organizational behavior.",
        "organization",
    ),
    (
        "event",
        "A happening relevant to the organization. Placeholder only — "
        "timeline semantics arrive in CHRONOS-008.",
        "organization",
    ),
)

# The canonical organization hierarchy (world categories).
_ORGANIZATION_HIERARCHY_NAMES: tuple[str, ...] = (
    "organization",
    "business_domain",
    "capability",
    "knowledge_domain",
    "system",
    "collection",
    "artifact",
)


@dataclass(frozen=True)
class OntologyConcept:
    """A single immutable concept in the chronos ontology.

    ``concept_id`` is deterministic (from the canonical concept name); an
    empty ``parent_id`` marks a root concept. Ontology concepts describe
    categories of reality — they are never customer knowledge.
    """

    concept_id: str
    name: str
    description: str = ""
    parent_id: str = ""

    def __post_init__(self) -> None:
        if not self.concept_id or not str(self.concept_id).strip():
            raise ValueError("OntologyConcept.concept_id is required.")
        if not self.name or not str(self.name).strip():
            raise ValueError("OntologyConcept.name is required.")


@dataclass(frozen=True)
class OntologySummary:
    """Immutable, derived summary of an ontology.

    Contains only derived information: concept counts, root and leaf counts,
    maximum depth, and the depth distribution.
    """

    ontology_id: str = ""
    concept_count: int = 0
    root_count: int = 0
    leaf_count: int = 0
    max_depth: int = 0
    depth_distribution: tuple[tuple[int, int], ...] = ()

    def __post_init__(self) -> None:
        for name in (
            "concept_count",
            "root_count",
            "leaf_count",
            "max_depth",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"OntologySummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class Ontology:
    """The immutable ontology: the structure of the world Chronos learns.

    The ontology describes categories of reality. It is never populated with
    customer knowledge — instances belong to later milestones.
    """

    ontology_id: str
    name: str
    concepts: tuple[OntologyConcept, ...] = ()
    summary: OntologySummary = field(default_factory=OntologySummary)
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.ontology_id or not str(self.ontology_id).strip():
            raise ValueError("Ontology.ontology_id is required.")
        if not self.name or not str(self.name).strip():
            raise ValueError("Ontology.name is required.")

    def __str__(self) -> str:
        return self.name


def _build_concepts() -> tuple[OntologyConcept, ...]:
    """Build the canonical concepts from the definitions, sorted by id."""
    by_name: dict[str, OntologyConcept] = {}
    for name, description, parent_name in _CANONICAL_CONCEPT_DEFINITIONS:
        concept = OntologyConcept(
            concept_id=canonical_concept_id(name),
            name=name,
            description=description,
            parent_id=canonical_concept_id(parent_name) if parent_name else "",
        )
        by_name[name] = concept

    if len(by_name) != len(_CANONICAL_CONCEPT_DEFINITIONS):
        raise ChronosValidationError(
            "Canonical ontology definitions contain duplicate concept names."
        )

    for name, _description, parent_name in _CANONICAL_CONCEPT_DEFINITIONS:
        if parent_name and parent_name not in by_name:
            raise ChronosValidationError(
                f"Canonical ontology concept {name!r} references "
                f"unknown parent {parent_name!r}."
            )

    return tuple(sorted(by_name.values(), key=lambda concept: concept.concept_id))


def _lookup(ontology: Ontology, concept_id: str) -> OntologyConcept:
    for concept in ontology.concepts:
        if concept.concept_id == concept_id:
            return concept
    raise ChronosNotFoundError(f"Ontology concept {concept_id!r} not found.")


def compute_ontology_summary(ontology: Ontology) -> OntologySummary:
    """Derive the ontology summary deterministically from an ontology.

    Never raises: unresolved parents terminate their walk, so the summary can
    be computed for malformed ontologies (validation reports the defects).
    """
    by_id = {concept.concept_id: concept for concept in ontology.concepts}
    depths: dict[str, int] = {}
    for concept in ontology.concepts:
        depth = 0
        current = concept
        visited: set[str] = set()
        while current.parent_id:
            if current.concept_id in visited:
                break
            visited.add(current.concept_id)
            parent_concept = by_id.get(current.parent_id)
            if parent_concept is None:
                break
            depth += 1
            current = parent_concept
        depths[concept.concept_id] = depth

    depth_counts: dict[int, int] = {}
    for depth in depths.values():
        depth_counts[depth] = depth_counts.get(depth, 0) + 1

    root_count = sum(1 for concept in ontology.concepts if not concept.parent_id)
    leaf_count = sum(
        1
        for concept in ontology.concepts
        if not any(
            other.parent_id == concept.concept_id for other in ontology.concepts
        )
    )

    return OntologySummary(
        ontology_id=ontology.ontology_id,
        concept_count=len(ontology.concepts),
        root_count=root_count,
        leaf_count=leaf_count,
        max_depth=max(depths.values(), default=0),
        depth_distribution=tuple(
            sorted(depth_counts.items(), key=lambda pair: pair[0])
        ),
    )


def canonical_ontology() -> Ontology:
    """Build the canonical, immutable chronos ontology."""
    concepts = _build_concepts()
    ontology = Ontology(
        ontology_id=canonical_ontology_id(ONTOLOGY_NAME),
        name=ONTOLOGY_NAME,
        concepts=concepts,
        summary=OntologySummary(),
    )
    return Ontology(
        ontology_id=ontology.ontology_id,
        name=ontology.name,
        concepts=ontology.concepts,
        summary=compute_ontology_summary(ontology),
        schema_version=ontology.schema_version,
    )


CANONICAL_ONTOLOGY: Ontology = canonical_ontology()


def is_canonical_concept_id(concept_id: str) -> bool:
    """True if ``concept_id`` is a canonical ontology concept id."""
    if not is_concept_id(concept_id):
        return False
    return any(
        concept.concept_id == concept_id for concept in CANONICAL_ONTOLOGY.concepts
    )


def primitive_category_for(concept_id: str) -> PrimitiveCategory:
    """The primitive category of a noun given its ontology classification.

    The intentionally primitive Person/Place/Thing distinction is the highest
    level of understanding: person -> PERSON, place -> PLACE, everything else
    (including unclassified and unknown) -> THING. Ontology refinement
    matures understanding without ever changing the noun's identity.
    """
    if not concept_id:
        return PrimitiveCategory.THING
    if not is_concept_id(concept_id):
        return PrimitiveCategory.THING
    for concept in CANONICAL_ONTOLOGY.concepts:
        if concept.concept_id == concept_id:
            if concept.name == "person":
                return PrimitiveCategory.PERSON
            if concept.name == "place":
                return PrimitiveCategory.PLACE
            return PrimitiveCategory.THING
    return PrimitiveCategory.THING


def get_concept(ontology: Ontology, concept_id: str) -> OntologyConcept:
    """Return the concept with ``concept_id``, or raise not-found."""
    return _lookup(ontology, concept_id)


def concepts(ontology: Ontology) -> tuple[OntologyConcept, ...]:
    """All concepts in deterministic order (by canonical concept id)."""
    return tuple(sorted(ontology.concepts, key=lambda concept: concept.concept_id))


def root_concepts(ontology: Ontology) -> tuple[OntologyConcept, ...]:
    """Concepts without a parent, in deterministic order."""
    return tuple(
        sorted(
            (concept for concept in ontology.concepts if not concept.parent_id),
            key=lambda concept: concept.concept_id,
        )
    )


def children(ontology: Ontology, concept_id: str) -> tuple[OntologyConcept, ...]:
    """Direct children of a concept, in deterministic order."""
    _lookup(ontology, concept_id)
    return tuple(
        sorted(
            (
                concept
                for concept in ontology.concepts
                if concept.parent_id == concept_id
            ),
            key=lambda concept: concept.concept_id,
        )
    )


def parent(ontology: Ontology, concept_id: str) -> OntologyConcept | None:
    """The parent of a concept, or None for a root concept."""
    concept = _lookup(ontology, concept_id)
    if not concept.parent_id:
        return None
    return _lookup(ontology, concept.parent_id)


def ancestors(ontology: Ontology, concept_id: str) -> tuple[OntologyConcept, ...]:
    """Ancestors of a concept, root-first, excluding the concept itself."""
    concept = _lookup(ontology, concept_id)
    chain: list[OntologyConcept] = []
    current = concept
    while current.parent_id:
        current = _lookup(ontology, current.parent_id)
        chain.insert(0, current)
    return tuple(chain)


def descendants(ontology: Ontology, concept_id: str) -> tuple[OntologyConcept, ...]:
    """All descendants of a concept, in deterministic order, excluding itself."""
    _lookup(ontology, concept_id)
    result: list[OntologyConcept] = []
    frontier = children(ontology, concept_id)
    while frontier:
        current = frontier[0]
        frontier = frontier[1:]
        result.append(current)
        frontier = frontier + children(ontology, current.concept_id)
    return tuple(sorted(result, key=lambda concept: concept.concept_id))


def is_ancestor(
    ontology: Ontology,
    ancestor_id: str,
    descendant_id: str,
) -> bool:
    """True if ``ancestor_id`` is a strict ancestor of ``descendant_id``."""
    _lookup(ontology, ancestor_id)
    _lookup(ontology, descendant_id)
    if ancestor_id == descendant_id:
        return False
    return ancestor_id in {
        concept.concept_id for concept in ancestors(ontology, descendant_id)
    }


def organization_hierarchy(ontology: Ontology) -> tuple[OntologyConcept, ...]:
    """The canonical organization hierarchy, root-first.

    Organization -> Business Domain -> Capability -> Knowledge Domain
                 -> System -> Collection -> Artifact
    """
    by_name = {concept.name: concept for concept in ontology.concepts}
    missing = [name for name in _ORGANIZATION_HIERARCHY_NAMES if name not in by_name]
    if missing:
        raise ChronosValidationError(
            "Canonical organization hierarchy is incomplete: "
            + ", ".join(missing)
            + "."
        )
    chain = tuple(by_name[name] for name in _ORGANIZATION_HIERARCHY_NAMES)
    for lower, upper in zip(chain[1:], chain[:-1]):
        if lower.parent_id != upper.concept_id:
            raise ChronosValidationError(
                "Canonical organization hierarchy is not a parent chain."
            )
    return chain
