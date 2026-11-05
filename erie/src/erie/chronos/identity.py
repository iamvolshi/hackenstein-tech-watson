"""Deterministic chronos identity.

Chronos is ERIE's persistent knowledge memory. Identity is derived from
semantic meaning, never from execution state:

  world_id     = "world_"     + sha256(world_name + "|" + schema_version)[:16]
  object_id    = "object_"    + sha256(world_id + "|" + object_key + "|" + schema_version)[:16]
  change_id    = "change_"    + sha256(object_id + "|" + version + "|" + kind + "|" + schema_version)[:16]
  concept_id   = "concept_"   + sha256(concept_name + "|" + schema_version)[:16]
  ontology_id  = "ontology_"  + sha256(ontology_name + "|" + schema_version)[:16]
  registry_id  = "registry_"  + sha256(world_id + "|" + schema_version)[:16]
  request_id   = "request_"   + sha256(world_id + "|" + object_id + "|" + reason + "|" + schema_version)[:16]
  relationship_id = "relationship_" + sha256(world_id + "|" + source + "|" + target + "|" + type + "|" + schema_version)[:16]
  evidence_id  = "evidence_"  + sha256(reference + "|" + schema_version)[:16]
  proposal_id  = "proposal_"  + sha256(relationship_id + "|" + resolved_object_id + "|" + evidence_reference + "|" + schema_version)[:16]
  refinement_id = "refinement_" + sha256(object_id + "|" + ordinal + "|" + previous + "|" + new + "|" + schema_version)[:16]
  event_id     = "event_"      + sha256(world_id + "|" + subject + "|" + action + "|" + object + "|" + when + "|" + schema_version)[:16]
  event_checksum = sha256(subject + "|" + action + "|" + object + "|" + when + "|" + sorted evidence references)  (full digest)
  relationship_checksum = sha256(source + "|" + target + "|" + type + "|" + sorted evidence references)  (full digest)
  checksum     = sha256(content)  (full digest)

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.chronos.exceptions import ChronosIdentityError
from erie.chronos.models import (
    ChangeKind,
    ChronosObjectIdentity,
    ChronosWorldIdentity,
    EventAction,
    ExpansionReason,
    RelationshipType,
)
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "CHANGE_PREFIX",
    "CHECKSUM_LENGTH",
    "CONCEPT_PREFIX",
    "EVIDENCE_PREFIX",
    "EVENT_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "OBJECT_PREFIX",
    "ONTOLOGY_PREFIX",
    "PROPOSAL_PREFIX",
    "REFINEMENT_PREFIX",
    "REGISTRY_PREFIX",
    "RELATIONSHIP_PREFIX",
    "REQUEST_PREFIX",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "WORLD_PREFIX",
    "canonical_change_id",
    "canonical_checksum",
    "canonical_concept_id",
    "canonical_evidence_id",
    "canonical_event_checksum",
    "canonical_event_id",
    "canonical_object_id",
    "canonical_ontology_id",
    "canonical_proposal_id",
    "canonical_refinement_id",
    "canonical_registry_id",
    "canonical_relationship_checksum",
    "canonical_relationship_id",
    "canonical_request_id",
    "canonical_world_id",
    "is_change_id",
    "is_concept_id",
    "is_evidence_id",
    "is_event_id",
    "is_object_id",
    "is_ontology_id",
    "is_proposal_id",
    "is_refinement_id",
    "is_registry_id",
    "is_relationship_id",
    "is_request_id",
    "is_world_id",
    "normalize_concept_name",
    "normalize_object_key",
    "normalize_world_name",
    "object_identity",
    "world_identity",
]

WORLD_PREFIX = "world_"
OBJECT_PREFIX = "object_"
CHANGE_PREFIX = "change_"
CONCEPT_PREFIX = "concept_"
ONTOLOGY_PREFIX = "ontology_"
REGISTRY_PREFIX = "registry_"
REQUEST_PREFIX = "request_"
RELATIONSHIP_PREFIX = "relationship_"
EVIDENCE_PREFIX = "evidence_"
PROPOSAL_PREFIX = "proposal_"
REFINEMENT_PREFIX = "refinement_"
EVENT_PREFIX = "event_"
IDENTITY_HASH_LENGTH = 16
CHECKSUM_LENGTH = 64
SCHEMA_VERSION = 1
SEPARATOR = "|"


def normalize_world_name(name: str | None) -> str:
    """Normalize a world name for identity derivation."""
    if not name:
        return ""
    return str(name).lower().strip()


def normalize_object_key(key: str | None) -> str:
    """Normalize an object key for identity derivation."""
    if not key:
        return ""
    return str(key).lower().strip()


def normalize_concept_name(name: str | None) -> str:
    """Normalize an ontology concept name for identity derivation."""
    if not name:
        return ""
    return str(name).lower().strip()


def canonical_checksum(content: str) -> str:
    """Full sha256 digest of a knowledge object's canonical content."""
    return _sha256_hex(content or "")


def is_world_id(wid: str | None) -> bool:
    """True if ``wid`` looks like a world id (``world_`` prefix)."""
    return bool(wid) and isinstance(wid, str) and wid.startswith(WORLD_PREFIX)


def is_object_id(oid: str | None) -> bool:
    """True if ``oid`` looks like an object id (``object_`` prefix)."""
    return bool(oid) and isinstance(oid, str) and oid.startswith(OBJECT_PREFIX)


def is_change_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a change id (``change_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith(CHANGE_PREFIX)


def is_concept_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a concept id (``concept_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith(CONCEPT_PREFIX)


def is_ontology_id(oid: str | None) -> bool:
    """True if ``oid`` looks like an ontology id (``ontology_`` prefix)."""
    return bool(oid) and isinstance(oid, str) and oid.startswith(ONTOLOGY_PREFIX)


def is_registry_id(rid: str | None) -> bool:
    """True if ``rid`` looks like a registry id (``registry_`` prefix)."""
    return bool(rid) and isinstance(rid, str) and rid.startswith(REGISTRY_PREFIX)


def canonical_registry_id(
    world_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic registry id from world id + schema version.

    A world has exactly one noun registry.
    """
    if not world_id or not str(world_id).strip():
        raise ChronosIdentityError(
            "World id is required for registry_id derivation."
        )
    payload = f"{world_id}{SEPARATOR}{schema_version}"
    return f"{REGISTRY_PREFIX}{_truncate(_sha256_hex(payload))}"


def is_request_id(rid: str | None) -> bool:
    """True if ``rid`` looks like a request id (``request_`` prefix)."""
    return bool(rid) and isinstance(rid, str) and rid.startswith(REQUEST_PREFIX)


def canonical_request_id(
    world_id: str,
    object_id: str,
    reason: ExpansionReason,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic request id from world + object + reason.

    Identical requests (same object, same reason) collapse into one id, which
    is exactly what makes expansion idempotent.
    """
    if not world_id or not str(world_id).strip():
        raise ChronosIdentityError(
            "World id is required for request_id derivation."
        )
    if not object_id or not str(object_id).strip():
        raise ChronosIdentityError(
            "Object id is required for request_id derivation."
        )
    if not isinstance(reason, ExpansionReason):
        raise ChronosIdentityError(
            f"Expansion reason is invalid for request_id derivation: {reason!r}."
        )
    payload = (
        f"{world_id}{SEPARATOR}{object_id}{SEPARATOR}"
        f"{reason.value}{SEPARATOR}{schema_version}"
    )
    return f"{REQUEST_PREFIX}{_truncate(_sha256_hex(payload))}"


def is_relationship_id(rid: str | None) -> bool:
    """True if ``rid`` looks like a relationship id (``relationship_`` prefix)."""
    return bool(rid) and isinstance(rid, str) and rid.startswith(RELATIONSHIP_PREFIX)


def canonical_relationship_id(
    world_id: str,
    source_id: str,
    target_id: str,
    relationship_type: RelationshipType,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic relationship id from world + ordered endpoints + type.

    Repeated discovery of the same directed connection produces the same id,
    so relationships are never duplicated.
    """
    if not world_id or not str(world_id).strip():
        raise ChronosIdentityError(
            "World id is required for relationship_id derivation."
        )
    if not source_id or not str(source_id).strip():
        raise ChronosIdentityError(
            "Source id is required for relationship_id derivation."
        )
    if not target_id or not str(target_id).strip():
        raise ChronosIdentityError(
            "Target id is required for relationship_id derivation."
        )
    if not isinstance(relationship_type, RelationshipType):
        raise ChronosIdentityError(
            f"Relationship type is invalid for relationship_id derivation: "
            f"{relationship_type!r}."
        )
    payload = (
        f"{world_id}{SEPARATOR}{source_id}{SEPARATOR}{target_id}{SEPARATOR}"
        f"{relationship_type.value}{SEPARATOR}{schema_version}"
    )
    return f"{RELATIONSHIP_PREFIX}{_truncate(_sha256_hex(payload))}"


def is_evidence_id(eid: str | None) -> bool:
    """True if ``eid`` looks like an evidence id (``evidence_`` prefix)."""
    return bool(eid) and isinstance(eid, str) and eid.startswith(EVIDENCE_PREFIX)


def canonical_evidence_id(
    reference: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic evidence id from the normalized evidence reference."""
    normalized = normalize_object_key(reference)
    if not normalized:
        raise ChronosIdentityError(
            "Evidence reference is required for evidence_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{EVIDENCE_PREFIX}{_truncate(_sha256_hex(payload))}"


def is_proposal_id(pid: str | None) -> bool:
    """True if ``pid`` looks like a proposal id (``proposal_`` prefix)."""
    return bool(pid) and isinstance(pid, str) and pid.startswith(PROPOSAL_PREFIX)


def canonical_proposal_id(
    relationship_id: str,
    resolved_object_id: str,
    evidence_reference: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic proposal id from relationship + resolved object + evidence.

    Identical proposals collapse into one id, keeping frontier processing
    idempotent.
    """
    if not relationship_id or not str(relationship_id).strip():
        raise ChronosIdentityError(
            "Relationship id is required for proposal_id derivation."
        )
    if not resolved_object_id or not str(resolved_object_id).strip():
        raise ChronosIdentityError(
            "Resolved object id is required for proposal_id derivation."
        )
    if not evidence_reference or not str(evidence_reference).strip():
        raise ChronosIdentityError(
            "Evidence reference is required for proposal_id derivation."
        )
    payload = (
        f"{relationship_id}{SEPARATOR}{resolved_object_id}{SEPARATOR}"
        f"{evidence_reference}{SEPARATOR}{schema_version}"
    )
    return f"{PROPOSAL_PREFIX}{_truncate(_sha256_hex(payload))}"


def is_refinement_id(rid: str | None) -> bool:
    """True if ``rid`` looks like a refinement id (``refinement_`` prefix)."""
    return bool(rid) and isinstance(rid, str) and rid.startswith(REFINEMENT_PREFIX)


def is_event_id(eid: str | None) -> bool:
    """True if ``eid`` looks like an event id (``event_`` prefix)."""
    return bool(eid) and isinstance(eid, str) and eid.startswith(EVENT_PREFIX)


def canonical_event_id(
    world_id: str,
    subject_id: str,
    action: EventAction,
    object_id: str,
    when: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic event id from world + participants + action + when.

    Re-discovering the same event produces the same id, so events are never
    duplicated; a placeholder field participates in the identity so a
    placeholder-born event keeps its id through in-place resolution.
    """
    if not world_id or not str(world_id).strip():
        raise ChronosIdentityError(
            "World id is required for event_id derivation."
        )
    if not subject_id or not str(subject_id).strip():
        raise ChronosIdentityError(
            "Subject id is required for event_id derivation."
        )
    if not isinstance(action, EventAction):
        raise ChronosIdentityError(
            f"Event action is invalid for event_id derivation: {action!r}."
        )
    if not object_id or not str(object_id).strip():
        raise ChronosIdentityError(
            "Object id is required for event_id derivation."
        )
    payload = (
        f"{world_id}{SEPARATOR}{subject_id}{SEPARATOR}{action.value}{SEPARATOR}"
        f"{object_id}{SEPARATOR}{when}{SEPARATOR}{schema_version}"
    )
    return f"{EVENT_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_event_checksum(
    subject_id: str,
    action: EventAction,
    object_id: str,
    when: str,
    evidence_references: tuple[str, ...],
) -> str:
    """Full sha256 digest of an event's canonical payload.

    Covers the participants, the action, the temporal reference, and the
    sorted evidence references.
    """
    sorted_refs = tuple(sorted(evidence_references))
    payload = (
        f"{subject_id}{SEPARATOR}{action.value}{SEPARATOR}{object_id}{SEPARATOR}"
        f"{when}{SEPARATOR}" + SEPARATOR.join(sorted_refs)
    )
    return _sha256_hex(payload)


def canonical_refinement_id(
    object_id: str,
    ordinal: int,
    previous_concept: str,
    new_concept: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic refinement id from object + ordinal + concept transition.

    The ordinal is the position of the refinement in the object's append-only
    refinement history, which makes every entry uniquely reproducible.
    """
    if not object_id or not str(object_id).strip():
        raise ChronosIdentityError(
            "Object id is required for refinement_id derivation."
        )
    if ordinal < 0:
        raise ChronosIdentityError(
            f"Refinement ordinal must be >= 0, got {ordinal}."
        )
    if not new_concept or not str(new_concept).strip():
        raise ChronosIdentityError(
            "New concept is required for refinement_id derivation."
        )
    payload = (
        f"{object_id}{SEPARATOR}{ordinal}{SEPARATOR}"
        f"{previous_concept}{SEPARATOR}{new_concept}{SEPARATOR}{schema_version}"
    )
    return f"{REFINEMENT_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_relationship_checksum(
    source_id: str,
    target_id: str,
    relationship_type: RelationshipType,
    evidence_references: tuple[str, ...],
) -> str:
    """Full sha256 digest of a relationship's canonical payload.

    The checksum covers the ordered endpoints, the type, and the sorted
    evidence references — the stable content of the relationship.
    """
    sorted_refs = tuple(sorted(evidence_references))
    payload = (
        f"{source_id}{SEPARATOR}{target_id}{SEPARATOR}"
        f"{relationship_type.value}{SEPARATOR}"
        + SEPARATOR.join(sorted_refs)
    )
    return _sha256_hex(payload)


def canonical_concept_id(
    concept_name: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic concept id from concept name + schema version."""
    normalized = normalize_concept_name(concept_name)
    if not normalized:
        raise ChronosIdentityError(
            "Concept name is required for concept_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{CONCEPT_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_ontology_id(
    ontology_name: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic ontology id from ontology name + schema version."""
    normalized = normalize_world_name(ontology_name)
    if not normalized:
        raise ChronosIdentityError(
            "Ontology name is required for ontology_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{ONTOLOGY_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_world_id(
    world_name: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic world id from world name + schema version."""
    normalized = normalize_world_name(world_name)
    if not normalized:
        raise ChronosIdentityError(
            "World name is required for world_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{WORLD_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_object_id(
    world_id: str,
    object_key: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic object id from world id + object key + schema version.

    An object's identity is scoped to its world: the same key in a different
    world yields a different object id.
    """
    normalized = normalize_object_key(object_key)
    if not normalized:
        raise ChronosIdentityError(
            "Object key is required for object_id derivation."
        )
    if not world_id or not str(world_id).strip():
        raise ChronosIdentityError(
            "World id is required for object_id derivation."
        )
    payload = f"{world_id}{SEPARATOR}{normalized}{SEPARATOR}{schema_version}"
    return f"{OBJECT_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_change_id(
    object_id: str,
    version: int,
    kind: ChangeKind,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic change id from object id + version + change kind."""
    if not isinstance(kind, ChangeKind):
        raise ChronosIdentityError(
            f"Change kind is invalid for change_id derivation: {kind!r}."
        )
    if not object_id or not str(object_id).strip():
        raise ChronosIdentityError(
            "Object id is required for change_id derivation."
        )
    payload = (
        f"{object_id}{SEPARATOR}{version}{SEPARATOR}"
        f"{kind.value}{SEPARATOR}{schema_version}"
    )
    return f"{CHANGE_PREFIX}{_truncate(_sha256_hex(payload))}"


def world_identity(
    world_name: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> ChronosWorldIdentity:
    """Compute the deterministic identity bundle for a world."""
    return ChronosWorldIdentity(
        world_id=canonical_world_id(world_name, schema_version=schema_version),
        world_name=normalize_world_name(world_name),
        schema_version=schema_version,
    )


def object_identity(
    world_id: str,
    object_key: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> ChronosObjectIdentity:
    """Compute the deterministic identity bundle for a knowledge object."""
    return ChronosObjectIdentity(
        world_id=world_id,
        object_id=canonical_object_id(
            world_id, object_key, schema_version=schema_version
        ),
        object_key=normalize_object_key(object_key),
        schema_version=schema_version,
    )
