"""Decision-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no reasoning, no
execution, no agents.

The Decision engine records deterministic engine choices. It never performs
reasoning or execution, and it never makes choices — it records them.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.decision.exceptions import (
    DecisionCompositionError,
    DecisionValidationError,
)
from erie.decision.identity import (
    canonical_decision_id as _canonical_decision_id,
)
from erie.decision.identity import decision_identity
from erie.decision.models import (
    Decision,
    DecisionAlternative,
    DecisionChoice,
    DecisionConfidence,
    DecisionEvidence,
    DecisionIdentity,
    DecisionJustification,
    DecisionSummary,
    DecisionType,
)
from erie.decision.validation import (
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
    "create_decision",
    "create_identity",
    "add_alternative",
    "attach_evidence",
    "attach_justification",
    "set_confidence",
    "derive_confidence",
    "derive_summary",
    "validate",
]

_DERIVED_CONFIDENCE_METHOD = "deterministic_factors"


def _maybe_recompute_confidence(decision: Decision) -> Decision:
    """Recompute the derived confidence when it was auto-derived.

    Explicitly-set confidence (any method other than the derived one) is
    preserved as the caller's snapshot.
    """
    if decision.confidence is not None and (
        decision.confidence.method != _DERIVED_CONFIDENCE_METHOD
    ):
        return decision
    return _rebuild_decision(decision, confidence=derive_confidence(decision))


def create_identity(
    decision_type: DecisionType,
    selected_reference: str,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic decision_id.

    Raises :class:`DecisionIdentityError` if the inputs are not stable.
    """
    return _canonical_decision_id(
        decision_type, selected_reference, schema_version=schema_version
    )


def _rebuild_decision(decision: Decision, **overrides: Any) -> Decision:
    """Return a new Decision with selected fields overridden (immutable)."""
    return Decision(
        decision_id=overrides.get("decision_id", decision.decision_id),
        decision_type=overrides.get("decision_type", decision.decision_type),
        choice=overrides.get("choice", decision.choice),
        alternatives=overrides.get("alternatives", decision.alternatives),
        evidence=overrides.get("evidence", decision.evidence),
        justification=overrides.get("justification", decision.justification),
        confidence=overrides.get("confidence", decision.confidence),
        summary=overrides.get("summary", decision.summary),
        metadata=deepcopy(overrides.get("metadata", decision.metadata)),
        schema_version=overrides.get("schema_version", decision.schema_version),
    )


def _finalize(decision: Decision) -> Decision:
    """Rebuild a decision with its derived summary and validate it."""
    rebuilt = _rebuild_decision(decision, summary=compute_summary(decision))

    result = validate_decision(rebuilt)
    if not result.valid:
        raise DecisionValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def derive_confidence(decision: Decision) -> DecisionConfidence:
    """Derive a deterministic :class:`DecisionConfidence` for a decision.

    Confidence in the decision itself is derived from the strength of its
    justification and evidence. Higher is never automatic — it reflects the
    documented supporting references.
    """
    if decision is None:
        raise DecisionCompositionError("Cannot derive confidence for None.")

    level = 0.5
    factors: list[str] = []

    if decision.justification is not None:
        if decision.justification.supporting_policy:
            level += 0.1
            factors.append("policy")
        if decision.justification.supporting_reasoning:
            level += 0.1
            factors.append("reasoning")
        if decision.justification.supporting_assessment:
            level += 0.1
            factors.append("assessment")
        if decision.justification.supporting_strategy:
            level += 0.1
            factors.append("strategy")

    if decision.evidence:
        level += 0.1
        factors.append("evidence")

    confidence = DecisionConfidence(
        level=round(min(1.0, level), 4),
        method=_DERIVED_CONFIDENCE_METHOD,
        factors=tuple(factors),
    )

    result = validate_decision_confidence(confidence)
    if not result.valid:
        raise DecisionValidationError("; ".join(i.message for i in result.issues))
    return confidence


def create_decision(
    choice: DecisionChoice,
    *,
    alternatives: tuple[DecisionAlternative, ...] | None = None,
    evidence: tuple[DecisionEvidence, ...] | None = None,
    justification: DecisionJustification | None = None,
    confidence: DecisionConfidence | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Decision:
    """Create a deterministic :class:`Decision`.

    ``choice`` is the selected outcome. When ``confidence`` is not provided, a
    deterministic confidence is derived from the decision's justification and
    evidence.
    """
    if choice is None:
        raise DecisionCompositionError("Cannot create a decision without a choice.")

    choice_result = validate_decision_choice(choice)
    if not choice_result.valid:
        raise DecisionCompositionError("; ".join(i.message for i in choice_result.issues))

    identity = decision_identity(
        choice.decision_type, choice.selected_reference, schema_version=schema_version
    )

    decision = Decision(
        decision_id=identity.decision_id,
        decision_type=choice.decision_type,
        choice=choice,
        alternatives=tuple(alternatives) if alternatives is not None else (),
        evidence=tuple(evidence) if evidence is not None else (),
        justification=justification,
        confidence=confidence,
        summary=DecisionSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    if decision.confidence is None:
        decision = _rebuild_decision(decision, confidence=derive_confidence(decision))

    return _finalize(decision)


def add_alternative(
    decision: Decision,
    alternative: DecisionAlternative,
) -> Decision:
    """Return a new :class:`Decision` with an alternative added (immutable).

    If an alternative with the same ``alternative_id`` exists, the existing one
    is replaced.
    """
    if decision is None:
        raise DecisionCompositionError("Cannot add an alternative to None.")
    if alternative is None:
        raise DecisionCompositionError("Cannot add a None alternative.")

    alternative_result = validate_decision_alternative(alternative)
    if not alternative_result.valid:
        raise DecisionCompositionError(
            "; ".join(i.message for i in alternative_result.issues)
        )

    new_alternatives: list[DecisionAlternative] = []
    seen = False
    for existing in decision.alternatives:
        if existing.alternative_id == alternative.alternative_id:
            new_alternatives.append(alternative)
            seen = True
        else:
            new_alternatives.append(existing)
    if not seen:
        new_alternatives.append(alternative)

    return _finalize(
        _rebuild_decision(decision, alternatives=tuple(new_alternatives))
    )


def attach_evidence(
    decision: Decision,
    evidence: DecisionEvidence,
) -> Decision:
    """Return a new :class:`Decision` with supporting evidence attached.

    If evidence with the same ``evidence_id`` exists, the existing one is
    replaced.
    """
    if decision is None:
        raise DecisionCompositionError("Cannot attach evidence to None.")
    if evidence is None:
        raise DecisionCompositionError("Cannot attach None evidence.")

    evidence_result = validate_decision_evidence(evidence)
    if not evidence_result.valid:
        raise DecisionCompositionError("; ".join(i.message for i in evidence_result.issues))

    new_evidence: list[DecisionEvidence] = []
    seen = False
    for existing in decision.evidence:
        if existing.evidence_id == evidence.evidence_id:
            new_evidence.append(evidence)
            seen = True
        else:
            new_evidence.append(existing)
    if not seen:
        new_evidence.append(evidence)

    updated = _rebuild_decision(decision, evidence=tuple(new_evidence))
    return _finalize(_maybe_recompute_confidence(updated))


def attach_justification(
    decision: Decision,
    justification: DecisionJustification,
) -> Decision:
    """Return a new :class:`Decision` with its justification set (immutable)."""
    if decision is None:
        raise DecisionCompositionError("Cannot attach justification to None.")
    if justification is None:
        raise DecisionCompositionError("Cannot attach None justification.")

    justification_result = validate_decision_justification(justification)
    if not justification_result.valid:
        raise DecisionCompositionError(
            "; ".join(i.message for i in justification_result.issues)
        )

    updated = _rebuild_decision(decision, justification=justification)
    return _finalize(_maybe_recompute_confidence(updated))


def set_confidence(
    decision: Decision,
    confidence: DecisionConfidence,
) -> Decision:
    """Return a new :class:`Decision` with its confidence set (immutable)."""
    if decision is None:
        raise DecisionCompositionError("Cannot set confidence on None.")
    if confidence is None:
        raise DecisionCompositionError("Cannot set None confidence.")

    confidence_result = validate_decision_confidence(confidence)
    if not confidence_result.valid:
        raise DecisionCompositionError(
            "; ".join(i.message for i in confidence_result.issues)
        )

    return _finalize(_rebuild_decision(decision, confidence=confidence))


def derive_summary(decision: Decision) -> DecisionSummary:
    """Derive the immutable :class:`DecisionSummary` for a decision.

    Summary is derived only.
    """
    if decision is None:
        raise DecisionCompositionError("Cannot derive a summary for None.")
    return compute_summary(decision)


def validate(
    obj: (
        Decision
        | DecisionChoice
        | DecisionAlternative
        | DecisionEvidence
        | DecisionJustification
        | DecisionConfidence
        | DecisionSummary
        | DecisionIdentity
        | None
    ),
) -> Any:
    """Validate a decision object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.decision.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Decision):
        return validate_decision(obj)
    if isinstance(obj, DecisionChoice):
        return validate_decision_choice(obj)
    if isinstance(obj, DecisionAlternative):
        return validate_decision_alternative(obj)
    if isinstance(obj, DecisionEvidence):
        return validate_decision_evidence(obj)
    if isinstance(obj, DecisionJustification):
        return validate_decision_justification(obj)
    if isinstance(obj, DecisionConfidence):
        return validate_decision_confidence(obj)
    if isinstance(obj, DecisionSummary):
        return validate_decision_summary(obj)
    if isinstance(obj, DecisionIdentity):
        return validate_decision_identity(obj)
    return ValidationResult.ok()
