"""ERIE Decision Domain.

The Decision Domain answers one question:

  "Why did the engine choose this outcome instead of another?"

A Decision is the canonical, immutable record of an engine choice: what was
decided, why, what evidence supported it, what alternatives were considered,
what policy justified it, and how confident the engine was.

Decision records choices — it never makes them. It never performs reasoning or
execution. Decision references the engine domains (evidence, claims, entities,
relationships, canon, investigation, reasoning, assessment, strategy,
workflow, execution, planning, policy) but owns no copies — only references.

Identity is deterministic: decision_id = "decision_" + sha256(decision_type +
"|" + selected_reference + "|" + schema_version)[:16]. No UUIDs, no
timestamps, no runtime state, no storage ids.

Decision introduces no orchestration, execution, queues, workers, scheduling,
retries, LLMs, storage, infrastructure, or application logic.

Architecture:
  - ``erie.decision`` (this package) — engine domain implementation:
    immutable decision models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.decision.contracts import (
    DecisionEngine,
    DecisionIdentityProvider,
    DecisionRepository,
    DecisionValidator,
    canonical_decision_id,
    create_decision_record,
    get_decision,
    is_decision_id,
    upsert_decision,
)
from erie.decision.exceptions import (
    DecisionCompositionError,
    DecisionError,
    DecisionIdentityError,
    DecisionNotFoundError,
    DecisionValidationError,
)
from erie.decision.identity import (
    DECISION_PREFIX,
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    DecisionIdentity,
    decision_identity,
    normalize_reference,
)
from erie.decision.lifecycle import (
    add_alternative,
    attach_evidence,
    attach_justification,
    create_decision,
    create_identity,
    derive_confidence,
    derive_summary,
    set_confidence,
    validate,
)
from erie.decision.models import (
    Decision,
    DecisionAlternative,
    DecisionChoice,
    DecisionConfidence,
    DecisionEvidence,
    DecisionEvidenceSource,
    DecisionJustification,
    DecisionSummary,
    DecisionType,
)
from erie.decision.validation import (
    ValidationIssue,
    ValidationResult,
    compute_summary,
    validate_decision,
    validate_decision_alternative,
    validate_decision_choice,
    validate_decision_confidence,
    validate_decision_evidence,
    validate_decision_identity,
    validate_decision_justification,
    validate_decision_summary,
)

__all__ = [
    # Identity
    "DECISION_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "DecisionIdentity",
    "canonical_decision_id",
    "decision_identity",
    "normalize_reference",
    "is_decision_id",
    # Models
    "Decision",
    "DecisionType",
    "DecisionChoice",
    "DecisionAlternative",
    "DecisionEvidence",
    "DecisionEvidenceSource",
    "DecisionJustification",
    "DecisionConfidence",
    "DecisionSummary",
    # Lifecycle
    "create_decision",
    "create_identity",
    "add_alternative",
    "attach_evidence",
    "attach_justification",
    "set_confidence",
    "derive_confidence",
    "derive_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_decision",
    "validate_decision_identity",
    "validate_decision_choice",
    "validate_decision_alternative",
    "validate_decision_evidence",
    "validate_decision_justification",
    "validate_decision_confidence",
    "validate_decision_summary",
    "compute_summary",
    # Contracts
    "DecisionEngine",
    "DecisionRepository",
    "DecisionValidator",
    "DecisionIdentityProvider",
    "create_decision_record",
    "get_decision",
    "upsert_decision",
    # Exceptions
    "DecisionError",
    "DecisionValidationError",
    "DecisionIdentityError",
    "DecisionCompositionError",
    "DecisionNotFoundError",
]
