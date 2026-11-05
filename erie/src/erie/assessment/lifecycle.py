"""Assessment-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no LLMs, no timestamps.

The Assessment engine answers: "Given everything the engine currently knows,
how healthy, complete, trustworthy, and actionable is this investigation?"

Assessment consumes the engine domains (investigation, reasoning, policy). It
never changes them and never owns them.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.assessment.exceptions import (
    AssessmentCompositionError,
    AssessmentIdentityError,
    AssessmentValidationError,
)
from erie.assessment.identity import assessment_identity
from erie.assessment.identity import (
    canonical_assessment_id as _canonical_assessment_id,
)
from erie.assessment.models import (
    Assessment,
    AssessmentDimension,
    AssessmentFinding,
    AssessmentIdentity,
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
    validate_assessment,
    validate_assessment_finding,
    validate_assessment_identity,
    validate_assessment_opportunity,
    validate_assessment_risk,
    validate_assessment_score,
    validate_assessment_summary,
)
from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.policy.models import PolicyDecision, PolicyResult
from erie.reasoning.models import ReasoningResult

__all__ = [
    "assess",
    "create_identity",
    "calculate_scores",
    "identify_risks",
    "identify_opportunities",
    "derive_findings",
    "build_summary",
    "validate",
]

_STRENGTH_THRESHOLD = 0.7
_WEAKNESS_THRESHOLD = 0.4


def create_identity(
    investigation: Investigation | CanonicalInvestigation,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic assessment_id for an investigation.

    Raises :class:`AssessmentIdentityError` if the investigation id is missing.
    """
    if not investigation.canonical_id or not str(investigation.canonical_id).strip():
        raise AssessmentIdentityError(
            "Investigation canonical id is required for assessment identity."
        )
    return _canonical_assessment_id(
        investigation.canonical_id, schema_version=schema_version
    )


def _saturate(numerator: int, denominator: int, at: float) -> float:
    """Fraction of ``denominator`` covered by ``numerator``, saturating at ``at``."""
    if denominator <= 0:
        return 0.0
    return min(1.0, (numerator / denominator) / at)


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _policy_is_fail(policy: PolicyResult | None) -> bool:
    return policy is not None and policy.overall == PolicyDecision.FAIL


def calculate_scores(
    investigation: Investigation | CanonicalInvestigation,
    *,
    reasoning: ReasoningResult | None = None,
    policy: PolicyResult | None = None,
) -> tuple[AssessmentScore, ...]:
    """Compute a deterministic score for every assessment dimension.

    All scores are floats in ``[0, 1]`` derived from engine state — counts,
    ratios, confidence, and available reasoning/policy inputs. No randomness,
    no AI judgement. Each dimension is scored independently.

    Scoring contract (documented, deterministic):

    - Evidence Quality: coverage of claims by evidence (3 evidence/claim
      saturates) blended with the investigation summary confidence.
    - Evidence Coverage: evidence share of total references.
    - Claim Support: evidence per claim (2 evidence/claim saturates).
    - Entity Resolution: entities per claim (1.5 entities/claim saturates).
    - Relationship Integrity: relationship density among entities (50% of a
      fully-connected graph saturates).
    - Canon Completeness: canon events per claim (1 event/claim saturates).
    - Investigation Completeness: share of the five reference kinds present
      blended with total reference coverage (20 references saturates); halved
      when the investigation fails policy evaluation.
    - Reasoning Quality: reasoning overall confidence minus conflict/gap
      penalties; neutral 0.5 when no reasoning input is available.
    """
    stats = investigation.statistics
    confidence = investigation.summary.confidence

    evidence_coverage = round(
        stats.evidence_count / max(1, stats.total_references), 4
    )

    evidence_quality = round(
        0.7 * _saturate(stats.evidence_count, max(1, stats.claim_count), 3.0)
        + 0.3 * confidence,
        4,
    )

    claim_support = round(
        _saturate(stats.evidence_count, max(1, stats.claim_count), 2.0), 4
    )

    entity_resolution = round(
        _saturate(stats.entity_count, max(1, stats.claim_count), 1.5), 4
    )

    if stats.entity_count < 2:
        relationship_integrity = 0.0
    else:
        potential = stats.entity_count * (stats.entity_count - 1) / 2
        relationship_integrity = round(
            _saturate(stats.relationship_count, int(potential), 0.5), 4
        )

    canon_completeness = round(
        _saturate(stats.canon_event_count, max(1, stats.claim_count), 1.0), 4
    )

    kinds_present = sum(
        1
        for count in (
            stats.evidence_count,
            stats.claim_count,
            stats.entity_count,
            stats.relationship_count,
            stats.canon_event_count,
        )
        if count > 0
    )
    investigation_completeness = round(
        0.6 * (kinds_present / 5.0) + 0.4 * _saturate(stats.total_references, 20, 1.0),
        4,
    )
    if _policy_is_fail(policy):
        investigation_completeness = round(investigation_completeness * 0.5, 4)

    if reasoning is not None:
        reasoning_conf = (
            reasoning.overall_confidence.level
            if reasoning.overall_confidence is not None
            else 0.0
        )
        conflict_penalty = 0.1 * len(reasoning.conflicts)
        gap_penalty = 0.05 * len(reasoning.gaps)
        reasoning_quality = round(
            _clamp(reasoning_conf - conflict_penalty - gap_penalty), 4
        )
        reasoning_basis: tuple[str, ...] = (
            f"reasoning_conf={reasoning_conf:.4f}",
            f"conflicts={len(reasoning.conflicts)}",
            f"gaps={len(reasoning.gaps)}",
        )
    else:
        reasoning_quality = 0.5
        reasoning_basis = ("no_reasoning_input",)

    scores = (
        AssessmentScore(
            dimension=AssessmentDimension.EVIDENCE_QUALITY,
            value=evidence_quality,
            basis=("evidence_count", "claim_count", "summary_confidence"),
        ),
        AssessmentScore(
            dimension=AssessmentDimension.EVIDENCE_COVERAGE,
            value=evidence_coverage,
            basis=("evidence_count", "total_references"),
        ),
        AssessmentScore(
            dimension=AssessmentDimension.CLAIM_SUPPORT,
            value=claim_support,
            basis=("evidence_count", "claim_count"),
        ),
        AssessmentScore(
            dimension=AssessmentDimension.ENTITY_RESOLUTION,
            value=entity_resolution,
            basis=("entity_count", "claim_count"),
        ),
        AssessmentScore(
            dimension=AssessmentDimension.RELATIONSHIP_INTEGRITY,
            value=relationship_integrity,
            basis=("entity_count", "relationship_count"),
        ),
        AssessmentScore(
            dimension=AssessmentDimension.CANON_COMPLETENESS,
            value=canon_completeness,
            basis=("canon_event_count", "claim_count"),
        ),
        AssessmentScore(
            dimension=AssessmentDimension.INVESTIGATION_COMPLETENESS,
            value=investigation_completeness,
            basis=(
                "kinds_present",
                "total_references",
                "policy_overall" if _policy_is_fail(policy) else "policy_ok",
            ),
        ),
        AssessmentScore(
            dimension=AssessmentDimension.REASONING_QUALITY,
            value=reasoning_quality,
            basis=reasoning_basis,
        ),
    )
    return scores


def identify_risks(
    investigation: Investigation | CanonicalInvestigation,
    *,
    reasoning: ReasoningResult | None = None,
    policy: PolicyResult | None = None,
) -> tuple[AssessmentRisk, ...]:
    """Detect engine-level risks describing the current investigation state.

    Risks describe engine state — they are not workflow tasks.
    """
    stats = investigation.statistics
    confidence = investigation.summary.confidence

    risks: list[AssessmentRisk] = []

    if stats.claim_count > 0 and stats.evidence_count == 0:
        risks.append(
            AssessmentRisk(
                risk_id="risk_insufficient_evidence",
                kind=RiskKind.INSUFFICIENT_EVIDENCE,
                dimension=AssessmentDimension.EVIDENCE_QUALITY,
                severity=AssessmentSeverity.HIGH,
                description="Claims exist but no evidence has been collected.",
                basis=("claim_count", "evidence_count"),
            )
        )
    elif stats.claim_count > 0 and stats.evidence_count < stats.claim_count:
        risks.append(
            AssessmentRisk(
                risk_id="risk_insufficient_evidence",
                kind=RiskKind.INSUFFICIENT_EVIDENCE,
                dimension=AssessmentDimension.EVIDENCE_QUALITY,
                severity=AssessmentSeverity.MEDIUM,
                description="Evidence is outnumbered by claims.",
                basis=("claim_count", "evidence_count"),
            )
        )

    if reasoning is not None and reasoning.conflicts:
        risks.append(
            AssessmentRisk(
                risk_id="risk_unresolved_conflicts",
                kind=RiskKind.UNRESOLVED_CONFLICTS,
                dimension=AssessmentDimension.REASONING_QUALITY,
                severity=(
                    AssessmentSeverity.HIGH
                    if len(reasoning.conflicts) >= 2
                    else AssessmentSeverity.MEDIUM
                ),
                description=(
                    f"{len(reasoning.conflicts)} unresolved conflict(s) remain."
                ),
                basis=(f"conflicts={len(reasoning.conflicts)}",),
            )
        )

    if stats.canon_event_count == 0:
        risks.append(
            AssessmentRisk(
                risk_id="risk_weak_chronology",
                kind=RiskKind.WEAK_CHRONOLOGY,
                dimension=AssessmentDimension.CANON_COMPLETENESS,
                severity=AssessmentSeverity.MEDIUM,
                description="No canon events exist; chronology cannot be established.",
                basis=("canon_event_count",),
            )
        )

    if _policy_is_fail(policy):
        risks.append(
            AssessmentRisk(
                risk_id="risk_unsupported_conclusions",
                kind=RiskKind.UNSUPPORTED_CONCLUSIONS,
                dimension=AssessmentDimension.REASONING_QUALITY,
                severity=AssessmentSeverity.HIGH,
                description="The investigation fails policy evaluation.",
                basis=("policy_overall=FAIL",),
            )
        )
    elif reasoning is not None:
        unsupported = [
            f
            for f in reasoning.findings
            if f.category.value == "insufficient_evidence"
            or f.category.value == "unresolved"
        ]
        if unsupported:
            risks.append(
                AssessmentRisk(
                    risk_id="risk_unsupported_conclusions",
                    kind=RiskKind.UNSUPPORTED_CONCLUSIONS,
                    dimension=AssessmentDimension.REASONING_QUALITY,
                    severity=AssessmentSeverity.MEDIUM,
                    description=(
                        f"{len(unsupported)} finding(s) lack sufficient support."
                    ),
                    basis=(f"unsupported_findings={len(unsupported)}",),
                )
            )

    if confidence < 0.5:
        risks.append(
            AssessmentRisk(
                risk_id="risk_low_confidence",
                kind=RiskKind.LOW_CONFIDENCE,
                dimension=AssessmentDimension.INVESTIGATION_COMPLETENESS,
                severity=(
                    AssessmentSeverity.HIGH
                    if confidence < 0.3
                    else AssessmentSeverity.MEDIUM
                ),
                description=f"Investigation confidence is {confidence:.2f}.",
                basis=("summary_confidence",),
            )
        )

    if stats.entity_count > 0 and stats.relationship_count == 0:
        risks.append(
            AssessmentRisk(
                risk_id="risk_orphan_entities",
                kind=RiskKind.ORPHAN_ENTITIES,
                dimension=AssessmentDimension.RELATIONSHIP_INTEGRITY,
                severity=AssessmentSeverity.MEDIUM,
                description="Entities exist but none are connected by relationships.",
                basis=("entity_count", "relationship_count"),
            )
        )

    return tuple(risks)


def identify_opportunities(
    investigation: Investigation | CanonicalInvestigation,
    *,
    reasoning: ReasoningResult | None = None,
    policy: PolicyResult | None = None,
) -> tuple[AssessmentOpportunity, ...]:
    """Identify opportunities for improving the investigation.

    Opportunities are observations — they are not agent actions.
    """
    stats = investigation.statistics

    opportunities: list[AssessmentOpportunity] = []

    if stats.claim_count > 0 and stats.evidence_count < stats.claim_count * 2:
        opportunities.append(
            AssessmentOpportunity(
                opportunity_id="opportunity_corroborate_evidence",
                kind=OpportunityKind.CORROBORATE_EVIDENCE,
                dimension=AssessmentDimension.EVIDENCE_QUALITY,
                description="Corroborate claims with additional evidence.",
                potential=0.4,
                basis=("evidence_count", "claim_count"),
            )
        )

    if stats.entity_count >= 2 and stats.relationship_count < stats.entity_count - 1:
        opportunities.append(
            AssessmentOpportunity(
                opportunity_id="opportunity_strengthen_relationships",
                kind=OpportunityKind.STRENGTHEN_RELATIONSHIPS,
                dimension=AssessmentDimension.RELATIONSHIP_INTEGRITY,
                description="Strengthen relationships between known entities.",
                potential=0.5,
                basis=("entity_count", "relationship_count"),
            )
        )

    if reasoning is not None and reasoning.conflicts:
        opportunities.append(
            AssessmentOpportunity(
                opportunity_id="opportunity_resolve_conflicts",
                kind=OpportunityKind.RESOLVE_CONFLICTS,
                dimension=AssessmentDimension.REASONING_QUALITY,
                description="Resolve unresolved conflicts.",
                potential=0.6,
                basis=(f"conflicts={len(reasoning.conflicts)}",),
            )
        )

    if stats.canon_event_count == 0:
        opportunities.append(
            AssessmentOpportunity(
                opportunity_id="opportunity_improve_chronology",
                kind=OpportunityKind.IMPROVE_CHRONOLOGY,
                dimension=AssessmentDimension.CANON_COMPLETENESS,
                description="Establish a chronology with canon events.",
                potential=0.5,
                basis=("canon_event_count",),
            )
        )

    if (stats.claim_count > 0 or stats.evidence_count > 0) and stats.entity_count == 0:
        opportunities.append(
            AssessmentOpportunity(
                opportunity_id="opportunity_identify_missing_entities",
                kind=OpportunityKind.IDENTIFY_MISSING_ENTITIES,
                dimension=AssessmentDimension.ENTITY_RESOLUTION,
                description="Identify entities referenced by evidence and claims.",
                potential=0.5,
                basis=("claim_count", "evidence_count", "entity_count"),
            )
        )

    return tuple(opportunities)


def derive_findings(
    investigation: Investigation | CanonicalInvestigation,
    *,
    scores: tuple[AssessmentScore, ...] | None = None,
    reasoning: ReasoningResult | None = None,
) -> tuple[AssessmentFinding, ...]:
    """Derive strengths, weaknesses, and notes from per-dimension scores.

    A score at or above ``0.7`` is a strength, at or below ``0.4`` a weakness,
    otherwise a note.
    """
    if scores is None:
        scores = calculate_scores(investigation, reasoning=reasoning)

    findings: list[AssessmentFinding] = []

    for score in scores:
        if score.value >= _STRENGTH_THRESHOLD:
            kind = FindingKind.STRENGTH
            severity = AssessmentSeverity.LOW
        elif score.value <= _WEAKNESS_THRESHOLD:
            kind = FindingKind.WEAKNESS
            severity = (
                AssessmentSeverity.HIGH if score.value <= 0.2 else AssessmentSeverity.MEDIUM
            )
        else:
            kind = FindingKind.NOTE
            severity = AssessmentSeverity.INFO

        findings.append(
            AssessmentFinding(
                finding_id=f"finding_{score.dimension.value}",
                dimension=score.dimension,
                kind=kind,
                description=(
                    f"{score.dimension.value}: score {score.value:.2f} "
                    f"({kind.value})"
                ),
                severity=severity,
                basis=score.basis,
            )
        )

    return tuple(findings)


def build_summary(
    scores: tuple[AssessmentScore, ...],
    *,
    risks: tuple[AssessmentRisk, ...] = (),
    opportunities: tuple[AssessmentOpportunity, ...] = (),
    findings: tuple[AssessmentFinding, ...] = (),
    reasoning: ReasoningResult | None = None,
) -> AssessmentSummary:
    """Build an immutable :class:`AssessmentSummary` from derived data.

    - ``overall_score``: weighted mean of the dimension scores.
    - ``readiness``: ``ready`` when overall >= 0.7, ``developing`` when >= 0.4,
      otherwise ``not_ready``.
    - ``confidence``: confidence in the assessment itself — a blend of the
      fraction of dimensions scored from real engine data and the reasoning
      overall confidence (when available).
    - ``strengths``/``weaknesses``: dimension names above/below the thresholds.
    """
    if not scores:
        overall_score = 0.0
    else:
        total_weight = sum(score.weight for score in scores)
        overall_score = round(
            sum(score.value * score.weight for score in scores) / total_weight, 4
        )

    if overall_score >= _STRENGTH_THRESHOLD:
        readiness = AssessmentReadiness.READY
    elif overall_score >= _WEAKNESS_THRESHOLD:
        readiness = AssessmentReadiness.DEVELOPING
    else:
        readiness = AssessmentReadiness.NOT_READY

    scored_from_data = sum(
        1 for score in scores if score.basis != ("no_reasoning_input",)
    )
    data_fraction = scored_from_data / max(1, len(scores)) if scores else 0.0

    if reasoning is not None and reasoning.overall_confidence is not None:
        confidence = round(
            0.5 * data_fraction + 0.5 * reasoning.overall_confidence.level, 4
        )
    else:
        confidence = round(0.5 * data_fraction + 0.25, 4)

    strengths = tuple(
        sorted(score.dimension.value for score in scores if score.value >= _STRENGTH_THRESHOLD)
    )
    weaknesses = tuple(
        sorted(score.dimension.value for score in scores if score.value <= _WEAKNESS_THRESHOLD)
    )

    summary = AssessmentSummary(
        overall_score=overall_score,
        readiness=readiness,
        confidence=confidence,
        strengths=strengths,
        weaknesses=weaknesses,
        metadata={
            "risk_count": len(risks),
            "opportunity_count": len(opportunities),
            "finding_count": len(findings),
        },
    )

    result = validate_assessment_summary(summary)
    if not result.valid:
        raise AssessmentValidationError("; ".join(i.message for i in result.issues))
    return summary


def assess(
    investigation: Investigation | CanonicalInvestigation,
    *,
    reasoning: ReasoningResult | None = None,
    policy: PolicyResult | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Assessment:
    """Produce a complete, immutable :class:`Assessment` for an investigation.

    Composes deterministic scores, findings, risks, opportunities, and a
    summary. The investigation, reasoning result, and policy result are never
    mutated.
    """
    if investigation is None:
        raise AssessmentCompositionError("Cannot assess a None investigation.")

    identity = assessment_identity(investigation, schema_version=schema_version)

    scores = calculate_scores(investigation, reasoning=reasoning, policy=policy)
    risks = identify_risks(investigation, reasoning=reasoning, policy=policy)
    opportunities = identify_opportunities(
        investigation, reasoning=reasoning, policy=policy
    )
    findings = derive_findings(investigation, scores=scores, reasoning=reasoning)
    summary = build_summary(
        scores,
        risks=risks,
        opportunities=opportunities,
        findings=findings,
        reasoning=reasoning,
    )

    assessment = Assessment(
        assessment_id=identity.assessment_id,
        investigation_id=identity.investigation_id,
        investigation_canonical_id=identity.investigation_canonical_id,
        scores=scores,
        findings=findings,
        risks=risks,
        opportunities=opportunities,
        summary=summary,
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    result = validate_assessment(assessment)
    if not result.valid:
        raise AssessmentValidationError("; ".join(i.message for i in result.issues))
    return assessment


def validate(
    obj: (
        Assessment
        | AssessmentScore
        | AssessmentFinding
        | AssessmentRisk
        | AssessmentOpportunity
        | AssessmentSummary
        | AssessmentIdentity
        | None
    ),
) -> Any:
    """Validate an assessment object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.assessment.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Assessment):
        return validate_assessment(obj)
    if isinstance(obj, AssessmentScore):
        return validate_assessment_score(obj)
    if isinstance(obj, AssessmentFinding):
        return validate_assessment_finding(obj)
    if isinstance(obj, AssessmentRisk):
        return validate_assessment_risk(obj)
    if isinstance(obj, AssessmentOpportunity):
        return validate_assessment_opportunity(obj)
    if isinstance(obj, AssessmentSummary):
        return validate_assessment_summary(obj)
    if isinstance(obj, AssessmentIdentity):
        return validate_assessment_identity(obj)
    return ValidationResult.ok()
