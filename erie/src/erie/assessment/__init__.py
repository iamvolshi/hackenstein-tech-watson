"""ERIE Assessment Domain.

The Assessment Domain answers one question:

  "Given everything the engine currently knows, how healthy, complete,
   trustworthy, and actionable is this investigation?"

Assessment consumes the engine domains (evidence, claims, entities,
relationships, canon, investigation, reasoning, policy) and produces
deterministic scores, findings, risks, opportunities, and a summary. It never
changes them.

Identity is deterministic: assessment_id = "assessment_" +
sha256(investigation_canonical_id + "|" + schema_version)[:16]. No UUIDs, no
execution timestamps, no runtime state, no storage ids.

Assessment is deterministic engine evaluation only. It introduces no storage,
orchestration, infrastructure, application logic, or workflow execution.

Architecture:
  - ``erie.assessment`` (this package) — engine domain implementation:
    immutable assessment models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.assessment.contracts import (
    AssessmentEngine,
    AssessmentIdentityProvider,
    AssessmentRepository,
    AssessmentValidator,
    assess_investigation,
    canonical_assessment_id,
    get_assessment,
    is_assessment_id,
    upsert_assessment,
)
from erie.assessment.exceptions import (
    AssessmentCompositionError,
    AssessmentError,
    AssessmentEvaluationError,
    AssessmentIdentityError,
    AssessmentNotFoundError,
    AssessmentScoreError,
    AssessmentValidationError,
)
from erie.assessment.identity import (
    ASSESSMENT_PREFIX,
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    AssessmentIdentity,
    assessment_identity,
    normalize_investigation_canonical_id,
)
from erie.assessment.lifecycle import (
    assess,
    build_summary,
    calculate_scores,
    create_identity,
    derive_findings,
    identify_opportunities,
    identify_risks,
    validate,
)
from erie.assessment.models import (
    Assessment,
    AssessmentDimension,
    AssessmentFinding,
    AssessmentOpportunity,
    AssessmentReadiness,
    AssessmentRisk,
    AssessmentScore,
    AssessmentSeverity,
    AssessmentSummary,
    FindingKind,
    OpportunityKind,
    RiskKind,
)
from erie.assessment.validation import (
    ValidationIssue,
    ValidationResult,
    validate_assessment,
    validate_assessment_finding,
    validate_assessment_identity,
    validate_assessment_opportunity,
    validate_assessment_risk,
    validate_assessment_score,
    validate_assessment_summary,
)

__all__ = [
    # Identity
    "ASSESSMENT_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "AssessmentIdentity",
    "canonical_assessment_id",
    "assessment_identity",
    "normalize_investigation_canonical_id",
    "is_assessment_id",
    # Models
    "Assessment",
    "AssessmentDimension",
    "AssessmentScore",
    "AssessmentFinding",
    "AssessmentRisk",
    "AssessmentOpportunity",
    "AssessmentSummary",
    "AssessmentSeverity",
    "AssessmentReadiness",
    "FindingKind",
    "RiskKind",
    "OpportunityKind",
    # Lifecycle
    "assess",
    "create_identity",
    "calculate_scores",
    "identify_risks",
    "identify_opportunities",
    "derive_findings",
    "build_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_assessment",
    "validate_assessment_identity",
    "validate_assessment_score",
    "validate_assessment_finding",
    "validate_assessment_risk",
    "validate_assessment_opportunity",
    "validate_assessment_summary",
    # Contracts
    "AssessmentEngine",
    "AssessmentRepository",
    "AssessmentValidator",
    "AssessmentIdentityProvider",
    "assess_investigation",
    "get_assessment",
    "upsert_assessment",
    # Exceptions
    "AssessmentError",
    "AssessmentValidationError",
    "AssessmentIdentityError",
    "AssessmentEvaluationError",
    "AssessmentCompositionError",
    "AssessmentScoreError",
    "AssessmentNotFoundError",
]
