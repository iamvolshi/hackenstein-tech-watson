"""Reasoning-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no LLMs.

The Reasoning engine evaluates investigations and produces deterministic
conclusions. It never changes the Investigation or any underlying engine domain.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.reasoning.exceptions import (
    ReasoningCompositionError,
    ReasoningIdentityError,
    ReasoningValidationError,
)
from erie.reasoning.identity import (
    canonical_reasoning_id as _canonical_reasoning_id,
)
from erie.reasoning.models import (
    ReasoningConclusion,
    ReasoningConfidence,
    ReasoningConflict,
    ReasoningFinding,
    ReasoningGap,
    ReasoningRecommendation,
    ReasoningResult,
)
from erie.reasoning.validation import (
    ValidationIssue,
    ValidationResult,
    validate_investigation_input,
    validate_reasoning_conclusion,
    validate_reasoning_confidence,
    validate_reasoning_conflict,
    validate_reasoning_finding,
    validate_reasoning_gap,
    validate_reasoning_recommendation,
    validate_reasoning_result,
)

__all__ = [
    "evaluate",
    "create_identity",
    "derive_findings",
    "derive_conflicts",
    "derive_gaps",
    "derive_recommendations",
    "calculate_confidence",
    "add_conclusion",
    "add_finding",
    "add_conflict",
    "add_gap",
    "add_recommendation",
    "update_overall_confidence",
    "validate",
    "_compute_overall_confidence",
]


def create_identity(
    investigation: Investigation | CanonicalInvestigation,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic reasoning_id for an investigation.

    Raises :class:`ReasoningIdentityError` if the investigation id is missing.
    """
    if not investigation.canonical_id or not str(investigation.canonical_id).strip():
        raise ReasoningIdentityError(
            "Investigation canonical id is required for reasoning identity."
        )
    return _canonical_reasoning_id(investigation.canonical_id, schema_version=schema_version)


def _clone_result(
    result: ReasoningResult,
    **overrides: Any,
) -> ReasoningResult:
    """Return a new ReasoningResult with selected fields overridden (immutable)."""
    return ReasoningResult(
        reasoning_id=overrides.get("reasoning_id", result.reasoning_id),
        investigation_id=overrides.get("investigation_id", result.investigation_id),
        investigation_canonical_id=overrides.get(
            "investigation_canonical_id", result.investigation_canonical_id
        ),
        conclusions=overrides.get("conclusions", result.conclusions),
        findings=overrides.get("findings", result.findings),
        conflicts=overrides.get("conflicts", result.conflicts),
        gaps=overrides.get("gaps", result.gaps),
        recommendations=overrides.get("recommendations", result.recommendations),
        overall_confidence=overrides.get("overall_confidence", result.overall_confidence),
        metadata=deepcopy(overrides.get("metadata", result.metadata)),
        schema_version=overrides.get("schema_version", result.schema_version),
    )


def _compute_overall_confidence(
    conclusions: tuple[ReasoningConclusion, ...],
    findings: tuple[ReasoningFinding, ...],
    conflicts: tuple[ReasoningConflict, ...],
    gaps: tuple[ReasoningGap, ...],
) -> ReasoningConfidence | None:
    """Compute an overall :class:`ReasoningConfidence` from conclusions/findings.

    If no conclusions or findings exist, returns None.
    Uses the mean of all confidence levels as the composite.
    """
    levels: list[float] = []
    all_evidence: list[str] = []
    all_claims: list[str] = []
    all_sources: list[str] = []

    for conclusion in conclusions:
        levels.append(conclusion.confidence.level)
        all_evidence.extend(conclusion.confidence.evidence_ids)
        all_claims.extend(conclusion.confidence.claim_ids)
        all_sources.extend(conclusion.confidence.sources)

    for finding in findings:
        levels.append(finding.confidence.level)
        all_evidence.extend(finding.confidence.evidence_ids)
        all_claims.extend(finding.confidence.claim_ids)
        all_sources.extend(finding.confidence.sources)

    if not levels:
        return None

    mean_level = sum(levels) / len(levels)

    # Evidence confidence baseline. No per-evidence weights are available
    # at reasoning time, so evidence_confidence is the constant baseline.
    evidence_conf = 0.5

    return ReasoningConfidence(
        level=round(mean_level, 4),
        method="arithmetic_mean",
        evidence_confidence=evidence_conf,
        conclusion_confidence=round(mean_level, 4),
        evidence_ids=tuple(dict.fromkeys(all_evidence)),
        claim_ids=tuple(dict.fromkeys(all_claims)),
        sources=tuple(dict.fromkeys(all_sources)),
        weight=float(len(levels)),
        metadata={"conflict_count": len(conflicts), "gap_count": len(gaps)},
    )


def evaluate(
    investigation: Investigation | CanonicalInvestigation,
    *,
    findings: tuple[ReasoningFinding, ...] | None = None,
    conflicts: tuple[ReasoningConflict, ...] | None = None,
    gaps: tuple[ReasoningGap, ...] | None = None,
    recommendations: tuple[ReasoningRecommendation, ...] | None = None,
    conclusions: tuple[ReasoningConclusion, ...] | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> ReasoningResult:
    """Evaluate an investigation and produce a deterministic :class:`ReasoningResult`.

    The reasoning_id is deterministic from the investigation's canonical id +
    schema version — no UUIDs, no timestamps, no runtime state.

    The investigation is never mutated.
    """
    input_validation = validate_investigation_input(investigation)
    if not input_validation.valid:
        raise ReasoningCompositionError(
            "Investigation is not valid for reasoning: "
            + "; ".join(i.message for i in input_validation.issues)
        )

    rid = create_identity(investigation, schema_version=schema_version)

    final_findings = tuple(findings) if findings is not None else ()
    final_conflicts = tuple(conflicts) if conflicts is not None else ()
    final_gaps = tuple(gaps) if gaps is not None else ()
    final_recommendations = (
        tuple(recommendations) if recommendations is not None else ()
    )
    final_conclusions = tuple(conclusions) if conclusions is not None else ()

    overall = _compute_overall_confidence(
        final_conclusions, final_findings, final_conflicts, final_gaps
    )

    result = ReasoningResult(
        reasoning_id=rid,
        investigation_id=investigation.investigation_id,
        investigation_canonical_id=investigation.canonical_id,
        findings=final_findings,
        conflicts=final_conflicts,
        gaps=final_gaps,
        recommendations=final_recommendations,
        conclusions=final_conclusions,
        overall_confidence=overall,
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    validation = validate_reasoning_result(result)
    if not validation.valid:
        raise ReasoningValidationError(
            "; ".join(i.message for i in validation.issues)
        )
    return result


def derive_findings(
    result: ReasoningResult,
    *,
    findings: tuple[ReasoningFinding, ...] | None = None,
) -> ReasoningResult:
    """Return a new :class:`ReasoningResult` with added findings (immutable).

    Merges with existing findings by conclusion, deduplicating.
    """
    new_findings = tuple(findings) if findings is not None else ()
    existing = result.findings

    existing_conclusions: set[str] = {f.conclusion for f in existing}
    merged: list[ReasoningFinding] = list(existing)
    for f in new_findings:
        if f.conclusion in existing_conclusions:
            merged = [f if item.conclusion == f.conclusion else item for item in merged]
        else:
            merged.append(f)
            existing_conclusions.add(f.conclusion)

    new_overall = _compute_overall_confidence(
        result.conclusions, tuple(merged), result.conflicts, result.gaps
    )
    updated = _clone_result(
        result,
        findings=tuple(merged),
        overall_confidence=new_overall,
    )
    validation = validate_reasoning_result(updated)
    if not validation.valid:
        raise ReasoningValidationError(
            "; ".join(i.message for i in validation.issues)
        )
    return updated


def derive_conflicts(
    conflicts: tuple[ReasoningConflict, ...],
) -> tuple[ReasoningConflict, ...]:
    """Validate and return a tuple of conflicts (pure extractor)."""
    for i, conflict in enumerate(conflicts):
        result = validate_reasoning_conflict(conflict)
        if not result.valid:
            raise ReasoningValidationError(
                f"Conflict {i}: {'; '.join(i.message for i in result.issues)}"
            )
    return conflicts


def derive_gaps(
    gaps: tuple[ReasoningGap, ...],
) -> tuple[ReasoningGap, ...]:
    """Validate and return a tuple of gaps (pure extractor)."""
    for i, gap in enumerate(gaps):
        result = validate_reasoning_gap(gap)
        if not result.valid:
            raise ReasoningValidationError(
                f"Gap {i}: {'; '.join(i.message for i in result.issues)}"
            )
    return gaps


def derive_recommendations(
    recommendations: tuple[ReasoningRecommendation, ...],
) -> tuple[ReasoningRecommendation, ...]:
    """Validate and return a tuple of recommendations (pure extractor)."""
    for i, rec in enumerate(recommendations):
        result = validate_reasoning_recommendation(rec)
        if not result.valid:
            raise ReasoningValidationError(
                f"Recommendation {i}: {'; '.join(i.message for i in result.issues)}"
            )
    return recommendations


def calculate_confidence(
    result: ReasoningResult,
) -> ReasoningConfidence | None:
    """Recompute the overall reasoning confidence from a result's conclusions/findings."""
    return _compute_overall_confidence(
        result.conclusions, result.findings, result.conflicts, result.gaps
    )


def add_conclusion(
    result: ReasoningResult,
    conclusion: ReasoningConclusion,
) -> ReasoningResult:
    """Return a new :class:`ReasoningResult` with a conclusion added (immutable).

    If a conclusion with the same conclusion string exists, the new one
    replaces it; otherwise it is appended.
    """
    val_result = validate_reasoning_conclusion(conclusion)
    if not val_result.valid:
        raise ReasoningValidationError(
            "; ".join(i.message for i in val_result.issues)
        )

    existing_map: dict[str, ReasoningConclusion] = {}
    order: list[str] = []
    for c in result.conclusions:
        if c.conclusion not in existing_map:
            order.append(c.conclusion)
        existing_map[c.conclusion] = c

    if conclusion.conclusion not in existing_map:
        order.append(conclusion.conclusion)
    existing_map[conclusion.conclusion] = conclusion

    new_conclusions = tuple(existing_map[k] for k in order)

    updated = _clone_result(result, conclusions=new_conclusions)
    new_overall = _compute_overall_confidence(
        new_conclusions, result.findings, result.conflicts, result.gaps
    )
    updated = _clone_result(updated, overall_confidence=new_overall)

    validation = validate_reasoning_result(updated)
    if not validation.valid:
        raise ReasoningValidationError(
            "; ".join(i.message for i in validation.issues)
        )
    return updated


def add_finding(
    result: ReasoningResult,
    finding: ReasoningFinding,
) -> ReasoningResult:
    """Return a new :class:`ReasoningResult` with a finding added (immutable)."""
    val_result = validate_reasoning_finding(finding)
    if not val_result.valid:
        raise ReasoningValidationError(
            "; ".join(i.message for i in val_result.issues)
        )
    return derive_findings(result, findings=(finding,))


def add_conflict(
    result: ReasoningResult,
    conflict: ReasoningConflict,
) -> ReasoningResult:
    """Return a new :class:`ReasoningResult` with a conflict added (immutable)."""
    val_result = validate_reasoning_conflict(conflict)
    if not val_result.valid:
        raise ReasoningValidationError(
            "; ".join(i.message for i in val_result.issues)
        )
    updated = _clone_result(result, conflicts=result.conflicts + (conflict,))
    validation = validate_reasoning_result(updated)
    if not validation.valid:
        raise ReasoningValidationError(
            "; ".join(i.message for i in validation.issues)
        )
    return updated


def add_gap(
    result: ReasoningResult,
    gap: ReasoningGap,
) -> ReasoningResult:
    """Return a new :class:`ReasoningResult` with a gap added (immutable)."""
    val_result = validate_reasoning_gap(gap)
    if not val_result.valid:
        raise ReasoningValidationError(
            "; ".join(i.message for i in val_result.issues)
        )
    updated = _clone_result(result, gaps=result.gaps + (gap,))
    validation = validate_reasoning_result(updated)
    if not validation.valid:
        raise ReasoningValidationError(
            "; ".join(i.message for i in validation.issues)
        )
    return updated


def add_recommendation(
    result: ReasoningResult,
    recommendation: ReasoningRecommendation,
) -> ReasoningResult:
    """Return a new :class:`ReasoningResult` with a recommendation added (immutable)."""
    val_result = validate_reasoning_recommendation(recommendation)
    if not val_result.valid:
        raise ReasoningValidationError(
            "; ".join(i.message for i in val_result.issues)
        )
    updated = _clone_result(
        result, recommendations=result.recommendations + (recommendation,)
    )
    validation = validate_reasoning_result(updated)
    if not validation.valid:
        raise ReasoningValidationError(
            "; ".join(i.message for i in validation.issues)
        )
    return updated


def update_overall_confidence(
    result: ReasoningResult,
    confidence: ReasoningConfidence,
) -> ReasoningResult:
    """Return a new :class:`ReasoningResult` with updated overall confidence (immutable)."""
    val_result = validate_reasoning_confidence(confidence)
    if not val_result.valid:
        raise ReasoningValidationError(
            "; ".join(i.message for i in val_result.issues)
        )
    updated = _clone_result(result, overall_confidence=confidence)
    validation = validate_reasoning_result(updated)
    if not validation.valid:
        raise ReasoningValidationError(
            "; ".join(i.message for i in validation.issues)
        )
    return updated


def validate(
    obj: Any,
) -> ValidationResult:
    """Validate a reasoning object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.investigation.validation import (
        validate_canonical_investigation as _validate_canonical_inv,
    )
    from erie.investigation.validation import (
        validate_investigation as _validate_inv,
    )
    from erie.reasoning.validation import (
        validate_reasoning_conclusion,
        validate_reasoning_confidence,
        validate_reasoning_conflict,
        validate_reasoning_finding,
        validate_reasoning_gap,
        validate_reasoning_recommendation,
    )

    def _adapt(investigation_result: Any) -> ValidationResult:
        """Convert an investigation-domain ValidationResult to reasoning-domain."""
        issues = tuple(
            ValidationIssue(code=i.code, message=i.message) for i in investigation_result.issues
        )
        return ValidationResult(valid=investigation_result.valid, issues=issues)

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, ReasoningResult):
        return validate_reasoning_result(obj)
    if isinstance(obj, Investigation):
        return _adapt(_validate_inv(obj))
    if isinstance(obj, CanonicalInvestigation):
        return _adapt(_validate_canonical_inv(obj))
    if isinstance(obj, ReasoningConclusion):
        return validate_reasoning_conclusion(obj)
    if isinstance(obj, ReasoningFinding):
        return validate_reasoning_finding(obj)
    if isinstance(obj, ReasoningConflict):
        return validate_reasoning_conflict(obj)
    if isinstance(obj, ReasoningGap):
        return validate_reasoning_gap(obj)
    if isinstance(obj, ReasoningRecommendation):
        return validate_reasoning_recommendation(obj)
    if isinstance(obj, ReasoningConfidence):
        return validate_reasoning_confidence(obj)
    return ValidationResult.ok()
