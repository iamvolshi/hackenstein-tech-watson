"""ERIE Explanation Domain.

The Explanation Domain answers one question:

  "Why does the engine believe this?"

Explanation organizes deterministic engine facts into an explainable graph
structure. It does not perform reasoning and does not generate prose. Nodes
represent engine objects, edges represent explainable relationships, and
chains are deterministic explanation paths from a root object.

Explanation references the engine domains (evidence, claims, entities,
relationships, canon, investigation, reasoning, assessment, planning,
execution, workflow, strategy, decision) but owns no copies — only references.
No rendering, no visualization, no layout: presentation belongs to
applications.

Identity is deterministic: explanation_id = "explanation_" + sha256(
root_reference + "|" + schema_version)[:16]. No UUIDs, no timestamps, no
runtime state, no storage ids.

Explanation introduces no LLM prompting, natural-language generation, report
generation, markdown/HTML rendering, graph visualization, UI, storage,
orchestration, or execution.

Architecture:
  - ``erie.explanation`` (this package) — engine domain implementation:
    immutable explanation graph models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.explanation.contracts import (
    ExplanationEngine,
    ExplanationIdentityProvider,
    ExplanationRepository,
    ExplanationValidator,
    canonical_explanation_id,
    create_explanation_for_root,
    get_explanation,
    is_explanation_id,
    upsert_explanation,
)
from erie.explanation.exceptions import (
    ExplanationCompositionError,
    ExplanationError,
    ExplanationIdentityError,
    ExplanationNotFoundError,
    ExplanationValidationError,
)
from erie.explanation.identity import (
    EXPLANATION_PREFIX,
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    ExplanationIdentity,
    explanation_identity,
    normalize_reference,
)
from erie.explanation.lifecycle import (
    add_edge,
    add_node,
    add_reference,
    create_explanation,
    create_identity,
    derive_chains,
    derive_summary,
    validate,
)
from erie.explanation.models import (
    Explanation,
    ExplanationChain,
    ExplanationEdge,
    ExplanationEdgeKind,
    ExplanationNode,
    ExplanationNodeKind,
    ExplanationReference,
    ExplanationSummary,
)
from erie.explanation.validation import (
    ValidationIssue,
    ValidationResult,
    compute_chains,
    compute_summary,
    validate_explanation,
    validate_explanation_chain,
    validate_explanation_edge,
    validate_explanation_identity,
    validate_explanation_node,
    validate_explanation_reference,
    validate_explanation_summary,
)

__all__ = [
    # Identity
    "EXPLANATION_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "ExplanationIdentity",
    "canonical_explanation_id",
    "explanation_identity",
    "normalize_reference",
    "is_explanation_id",
    # Models
    "Explanation",
    "ExplanationNode",
    "ExplanationNodeKind",
    "ExplanationEdge",
    "ExplanationEdgeKind",
    "ExplanationReference",
    "ExplanationChain",
    "ExplanationSummary",
    # Lifecycle
    "create_explanation",
    "create_identity",
    "add_node",
    "add_reference",
    "add_edge",
    "derive_chains",
    "derive_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_explanation",
    "validate_explanation_identity",
    "validate_explanation_node",
    "validate_explanation_edge",
    "validate_explanation_reference",
    "validate_explanation_chain",
    "validate_explanation_summary",
    "compute_chains",
    "compute_summary",
    # Contracts
    "ExplanationEngine",
    "ExplanationRepository",
    "ExplanationValidator",
    "ExplanationIdentityProvider",
    "create_explanation_for_root",
    "get_explanation",
    "upsert_explanation",
    # Exceptions
    "ExplanationError",
    "ExplanationValidationError",
    "ExplanationIdentityError",
    "ExplanationCompositionError",
    "ExplanationNotFoundError",
]
