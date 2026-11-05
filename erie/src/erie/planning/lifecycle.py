"""Planning-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no execution, no LLMs.

The Planning engine consumes the Investigation, Reasoning, Policy, and
Assessment domains and produces a deterministic, ordered plan. It never
executes the plan and never owns the domains it consumes.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.assessment.models import Assessment, OpportunityKind, RiskKind
from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.planning.exceptions import (
    PlanningCompositionError,
    PlanningIdentityError,
    PlanningValidationError,
)
from erie.planning.identity import (
    canonical_plan_id as _canonical_plan_id,
)
from erie.planning.identity import plan_identity
from erie.planning.models import (
    Plan,
    PlanConstraint,
    PlanConstraintKind,
    PlanDependency,
    PlanDependencyKind,
    PlanIdentity,
    PlanObjective,
    PlanObjectiveKind,
    PlanPriority,
    PlanResult,
    PlanStep,
    PlanSummary,
)
from erie.planning.validation import (
    order_step_ids,
    unresolved_dependency_targets,
    validate_plan,
    validate_plan_constraint,
    validate_plan_dependency,
    validate_plan_identity,
    validate_plan_objective,
    validate_plan_step,
    validate_plan_summary,
)
from erie.policy.models import PolicyDecision, PolicyResult
from erie.reasoning.models import GapKind, ReasoningResult

__all__ = [
    "build_plan",
    "add_step",
    "order_steps",
    "prioritize",
    "create_identity",
    "plan_result",
    "validate_dependencies",
    "validate",
]

_OBJECTIVE_DESCRIPTIONS: dict[PlanObjectiveKind, str] = {
    PlanObjectiveKind.RESOLVE_CONFLICT: "Resolve unresolved conflicts in the investigation.",
    PlanObjectiveKind.STRENGTHEN_EVIDENCE: "Strengthen the evidence supporting claims.",
    PlanObjectiveKind.IMPROVE_CHRONOLOGY: "Improve the chronology of the investigation.",
    PlanObjectiveKind.VERIFY_ENTITY: "Verify entities and their relationships.",
    PlanObjectiveKind.RESOLVE_UNSUPPORTED_CLAIM: "Resolve claims that lack sufficient support.",
}

_BASE_PRIORITY: dict[PlanObjectiveKind, float] = {
    PlanObjectiveKind.RESOLVE_CONFLICT: 0.9,
    PlanObjectiveKind.RESOLVE_UNSUPPORTED_CLAIM: 0.8,
    PlanObjectiveKind.STRENGTHEN_EVIDENCE: 0.7,
    PlanObjectiveKind.IMPROVE_CHRONOLOGY: 0.6,
    PlanObjectiveKind.VERIFY_ENTITY: 0.5,
}

_PRIORITY_RANK: dict[PlanPriority, int] = {
    PlanPriority.CRITICAL: 3,
    PlanPriority.HIGH: 2,
    PlanPriority.MEDIUM: 1,
    PlanPriority.LOW: 0,
}

# Mapping from reasoning gaps to planning objectives.
_OBJECTIVE_FROM_GAP: dict[GapKind, PlanObjectiveKind] = {
    GapKind.INSUFFICIENT_EVIDENCE: PlanObjectiveKind.STRENGTHEN_EVIDENCE,
    GapKind.MISSING_EVIDENCE: PlanObjectiveKind.STRENGTHEN_EVIDENCE,
    GapKind.MISSING_ENTITY: PlanObjectiveKind.VERIFY_ENTITY,
    GapKind.ORPHAN_RELATIONSHIP: PlanObjectiveKind.VERIFY_ENTITY,
    GapKind.UNRESOLVED_CHRONOLOGY: PlanObjectiveKind.IMPROVE_CHRONOLOGY,
    GapKind.UNSUPPORTED_CLAIM: PlanObjectiveKind.RESOLVE_UNSUPPORTED_CLAIM,
}

# Mapping from assessment risks to planning objectives.
_OBJECTIVE_FROM_RISK: dict[RiskKind, PlanObjectiveKind] = {
    RiskKind.INSUFFICIENT_EVIDENCE: PlanObjectiveKind.STRENGTHEN_EVIDENCE,
    RiskKind.UNRESOLVED_CONFLICTS: PlanObjectiveKind.RESOLVE_CONFLICT,
    RiskKind.WEAK_CHRONOLOGY: PlanObjectiveKind.IMPROVE_CHRONOLOGY,
    RiskKind.UNSUPPORTED_CONCLUSIONS: PlanObjectiveKind.RESOLVE_UNSUPPORTED_CLAIM,
    RiskKind.LOW_CONFIDENCE: PlanObjectiveKind.STRENGTHEN_EVIDENCE,
    RiskKind.ORPHAN_ENTITIES: PlanObjectiveKind.VERIFY_ENTITY,
}

# Mapping from assessment opportunities to planning objectives.
_OBJECTIVE_FROM_OPPORTUNITY: dict[OpportunityKind, PlanObjectiveKind] = {
    OpportunityKind.CORROBORATE_EVIDENCE: PlanObjectiveKind.STRENGTHEN_EVIDENCE,
    OpportunityKind.STRENGTHEN_RELATIONSHIPS: PlanObjectiveKind.VERIFY_ENTITY,
    OpportunityKind.RESOLVE_CONFLICTS: PlanObjectiveKind.RESOLVE_CONFLICT,
    OpportunityKind.IMPROVE_CHRONOLOGY: PlanObjectiveKind.IMPROVE_CHRONOLOGY,
    OpportunityKind.IDENTIFY_MISSING_ENTITIES: PlanObjectiveKind.VERIFY_ENTITY,
}

# Deterministic step templates per objective: (suffix, rationale, expected_outcome).
_STEP_TEMPLATES: dict[PlanObjectiveKind, tuple[tuple[str, str, str], ...]] = {
    PlanObjectiveKind.RESOLVE_CONFLICT: (
        (
            "review_conflicts",
            "Conflicts must be reviewed before they can be resolved.",
            "Conflicting claims and evidence are catalogued.",
        ),
        (
            "resolve_conflicts",
            "A resolution path is required once conflicts are understood.",
            "Conflicts are resolved or formally deferred.",
        ),
    ),
    PlanObjectiveKind.STRENGTHEN_EVIDENCE: (
        (
            "gather_evidence",
            "Additional evidence is needed to strengthen the investigation.",
            "Additional evidence is collected and attached.",
        ),
        (
            "corroborate_claims",
            "Claims should be corroborated by multiple independent sources.",
            "Claims are corroborated by multiple sources.",
        ),
    ),
    PlanObjectiveKind.IMPROVE_CHRONOLOGY: (
        (
            "build_chronology",
            "A coherent chronology is required for reliable conclusions.",
            "A coherent chronology is established from canon events.",
        ),
    ),
    PlanObjectiveKind.VERIFY_ENTITY: (
        (
            "identify_entities",
            "Missing or unverified entities must be identified.",
            "Missing entities are identified.",
        ),
        (
            "verify_entity_relationships",
            "Entity relationships must be verified once entities are known.",
            "Entity relationships are verified.",
        ),
    ),
    PlanObjectiveKind.RESOLVE_UNSUPPORTED_CLAIM: (
        (
            "review_unsupported_claims",
            "Unsupported claims must be identified before reassessment.",
            "Unsupported claims are identified and reviewed.",
        ),
        (
            "reassess_claims",
            "Claims must be reassessed once their support is known.",
            "Claims are reassessed against evidence.",
        ),
    ),
}


def _level_from_value(value: float) -> PlanPriority:
    if value >= 0.8:
        return PlanPriority.CRITICAL
    if value >= 0.6:
        return PlanPriority.HIGH
    if value >= 0.4:
        return PlanPriority.MEDIUM
    return PlanPriority.LOW


def create_identity(
    investigation: Investigation | CanonicalInvestigation,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic plan_id for an investigation.

    Raises :class:`PlanningIdentityError` if the investigation id is missing.
    """
    if not investigation.canonical_id or not str(investigation.canonical_id).strip():
        raise PlanningIdentityError(
            "Investigation canonical id is required for plan identity."
        )
    return _canonical_plan_id(investigation.canonical_id, schema_version=schema_version)


def _rebuild_plan(plan: Plan, **overrides: Any) -> Plan:
    """Return a new Plan with selected fields overridden (immutable)."""
    return Plan(
        plan_id=overrides.get("plan_id", plan.plan_id),
        investigation_id=overrides.get("investigation_id", plan.investigation_id),
        investigation_canonical_id=overrides.get(
            "investigation_canonical_id", plan.investigation_canonical_id
        ),
        objectives=overrides.get("objectives", plan.objectives),
        steps=overrides.get("steps", plan.steps),
        constraints=overrides.get("constraints", plan.constraints),
        summary=overrides.get("summary", plan.summary),
        metadata=deepcopy(overrides.get("metadata", plan.metadata)),
        schema_version=overrides.get("schema_version", plan.schema_version),
    )


def _derive_objectives(
    investigation: Investigation | CanonicalInvestigation,
    *,
    reasoning: ReasoningResult | None,
    policy: PolicyResult | None,
    assessment: Assessment | None,
) -> tuple[PlanObjective, ...]:
    """Derive plan objectives deterministically from engine inputs."""
    seen: set[PlanObjectiveKind] = set()
    objectives: list[PlanObjective] = []

    def add(kind: PlanObjectiveKind, source: str) -> None:
        if kind in seen:
            return
        seen.add(kind)
        objectives.append(
            PlanObjective(
                objective_id=f"objective_{kind.value}",
                kind=kind,
                description=_OBJECTIVE_DESCRIPTIONS[kind],
                source=source,
            )
        )

    if reasoning is not None:
        for gap in reasoning.gaps:
            kind = _OBJECTIVE_FROM_GAP.get(gap.kind)
            if kind is not None:
                add(kind, f"reasoning_gap:{gap.kind.value}")
        if reasoning.conflicts:
            add(
                PlanObjectiveKind.RESOLVE_CONFLICT,
                f"reasoning_conflicts:{len(reasoning.conflicts)}",
            )

    if assessment is not None:
        for risk in assessment.risks:
            kind = _OBJECTIVE_FROM_RISK.get(risk.kind)
            if kind is not None:
                add(kind, f"assessment_risk:{risk.kind.value}")
        for opportunity in assessment.opportunities:
            kind = _OBJECTIVE_FROM_OPPORTUNITY.get(opportunity.kind)
            if kind is not None:
                add(kind, f"assessment_opportunity:{opportunity.kind.value}")

    if policy is not None and policy.overall == PolicyDecision.FAIL:
        add(
            PlanObjectiveKind.RESOLVE_UNSUPPORTED_CLAIM,
            "policy_overall:fail",
        )

    if not objectives:
        add(PlanObjectiveKind.STRENGTHEN_EVIDENCE, "baseline")

    return tuple(sorted(objectives, key=lambda o: o.kind.value))


def _derive_steps(
    objectives: tuple[PlanObjective, ...],
) -> tuple[PlanStep, ...]:
    """Create deterministic steps from objectives, with internal dependencies."""
    steps: list[PlanStep] = []
    by_kind: dict[PlanObjectiveKind, list[str]] = {}

    for objective in objectives:
        template = _STEP_TEMPLATES[objective.kind]
        step_ids: list[str] = []
        for i, (suffix, rationale, outcome) in enumerate(template):
            step_id = f"step_{objective.kind.value}_{suffix}"
            step_ids.append(step_id)

            dependencies: list[PlanDependency] = []
            if i > 0:
                prev_suffix = template[i - 1][0]
                dependencies.append(
                    PlanDependency(
                        dependency_id=f"dep_{step_id}_prev",
                        kind=PlanDependencyKind.REQUIRES,
                        target_step_id=f"step_{objective.kind.value}_{prev_suffix}",
                        description=f"Precedes {step_id}.",
                    )
                )

            steps.append(
                PlanStep(
                    step_id=step_id,
                    objective=objective,
                    rationale=rationale,
                    dependencies=tuple(dependencies),
                    priority=_level_from_value(_BASE_PRIORITY[objective.kind]),
                    priority_value=_BASE_PRIORITY[objective.kind],
                    expected_outcome=outcome,
                )
            )
        by_kind[objective.kind] = step_ids

    # Cross-objective ordering: resolution work requires evidence strengthening.
    resolution_kinds = {
        PlanObjectiveKind.RESOLVE_CONFLICT,
        PlanObjectiveKind.RESOLVE_UNSUPPORTED_CLAIM,
    }
    strengthen_ids = by_kind.get(PlanObjectiveKind.STRENGTHEN_EVIDENCE, ())
    if strengthen_ids:
        for index, step in enumerate(steps):
            if step.objective.kind not in resolution_kinds:
                continue
            extra = tuple(
                PlanDependency(
                    dependency_id=f"dep_{step.step_id}_{sid}",
                    kind=PlanDependencyKind.REQUIRES,
                    target_step_id=sid,
                    description="Resolution requires evidence strengthening.",
                )
                for sid in strengthen_ids
            )
            steps[index] = PlanStep(
                step_id=step.step_id,
                objective=step.objective,
                rationale=step.rationale,
                dependencies=step.dependencies + extra,
                priority=step.priority,
                priority_value=step.priority_value,
                expected_outcome=step.expected_outcome,
                constraints=step.constraints,
                metadata=deepcopy(step.metadata),
            )

    return tuple(steps)


def _derive_constraints(
    investigation: Investigation | CanonicalInvestigation,
    *,
    policy: PolicyResult | None,
) -> tuple[PlanConstraint, ...]:
    """Derive plan constraints deterministically from engine state."""
    constraints: list[PlanConstraint] = []

    if investigation.statistics.claim_count > 0:
        constraints.append(
            PlanConstraint(
                constraint_id="constraint_evidence_required",
                kind=PlanConstraintKind.EVIDENCE_REQUIRED,
                description="Claims in the investigation require supporting evidence.",
            )
        )

    confidence = investigation.summary.confidence
    if confidence is not None:
        constraints.append(
            PlanConstraint(
                constraint_id="constraint_confidence_threshold",
                kind=PlanConstraintKind.CONFIDENCE_THRESHOLD,
                description="Engine confidence threshold for plan acceptance.",
                value=round(0.5 * confidence + 0.5, 4),
            )
        )

    if policy is not None:
        constraints.append(
            PlanConstraint(
                constraint_id="constraint_policy_threshold",
                kind=PlanConstraintKind.POLICY_THRESHOLD,
                description=(
                    "Plan must satisfy the policy evaluation of the investigation."
                ),
            )
        )

    if len(investigation.references) > 0:
        constraints.append(
            PlanConstraint(
                constraint_id="constraint_prerequisite_completion",
                kind=PlanConstraintKind.PREREQUISITE_COMPLETION,
                description="Referenced domain objects must be present before execution.",
            )
        )

    return tuple(constraints)


def prioritize(
    plan: Plan,
    *,
    assessment: Assessment | None = None,
    policy: PolicyResult | None = None,
) -> Plan:
    """Return a new :class:`Plan` with deterministic priorities recomputed.

    Base priority comes from each step's objective; an adjustment is derived
    from the assessment overall score and a failing policy evaluation. Identical
    inputs always produce identical priorities.
    """
    adjustment = 0.0
    if assessment is not None:
        base = assessment.summary.overall_score
        if base < 0.3:
            adjustment += 0.2
        elif base < 0.5:
            adjustment += 0.1
    if policy is not None and policy.overall == PolicyDecision.FAIL:
        adjustment += 0.1

    new_steps: list[PlanStep] = []
    for step in plan.steps:
        value = round(min(1.0, _BASE_PRIORITY[step.objective.kind] + adjustment), 4)
        new_steps.append(
            PlanStep(
                step_id=step.step_id,
                objective=step.objective,
                rationale=step.rationale,
                dependencies=step.dependencies,
                priority=_level_from_value(value),
                priority_value=value,
                expected_outcome=step.expected_outcome,
                constraints=step.constraints,
                metadata=deepcopy(step.metadata),
            )
        )

    return _rebuild_plan(plan, steps=tuple(new_steps))


def order_steps(plan: Plan) -> Plan:
    """Return a new :class:`Plan` with steps deterministically ordered.

    Steps are topologically ordered by their dependencies and, within each
    ready set, by priority (descending) then step id.
    """
    ordered_ids, _ = order_step_ids(plan)
    by_id = {step.step_id: step for step in plan.steps}
    ordered_steps = tuple(by_id[step_id] for step_id in ordered_ids)
    return _rebuild_plan(plan, steps=ordered_steps)


def _build_summary(plan: Plan) -> PlanSummary:
    """Build an immutable :class:`PlanSummary` from plan structure."""
    dependency_count = sum(len(step.dependencies) for step in plan.steps)
    _, has_cycles = order_step_ids(plan)

    if plan.steps:
        overall_priority = max(
            plan.steps, key=lambda s: (_PRIORITY_RANK[s.priority], s.step_id)
        ).priority
    else:
        overall_priority = PlanPriority.LOW

    summary = PlanSummary(
        plan_id=plan.plan_id,
        step_count=len(plan.steps),
        objective_count=len(plan.objectives),
        dependency_count=dependency_count,
        constraint_count=len(plan.constraints),
        overall_priority=overall_priority,
        ordered=not has_cycles,
    )

    result = validate_plan_summary(summary)
    if not result.valid:
        raise PlanningValidationError("; ".join(i.message for i in result.issues))
    return summary


def build_plan(
    investigation: Investigation | CanonicalInvestigation,
    *,
    reasoning: ReasoningResult | None = None,
    policy: PolicyResult | None = None,
    assessment: Assessment | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Plan:
    """Produce a complete, immutable, ordered :class:`Plan` for an investigation.

    Composes objectives, steps, and constraints from the investigation,
    reasoning, policy, and assessment inputs. The plan is never executed and
    the inputs are never mutated.
    """
    if investigation is None:
        raise PlanningCompositionError("Cannot build a plan for a None investigation.")

    identity = plan_identity(investigation, schema_version=schema_version)

    objectives = _derive_objectives(
        investigation, reasoning=reasoning, policy=policy, assessment=assessment
    )
    constraints = _derive_constraints(investigation, policy=policy)
    steps = _derive_steps(objectives)

    plan = Plan(
        plan_id=identity.plan_id,
        investigation_id=identity.investigation_id,
        investigation_canonical_id=identity.investigation_canonical_id,
        objectives=objectives,
        steps=steps,
        constraints=constraints,
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    plan = prioritize(plan, assessment=assessment, policy=policy)
    plan = order_steps(plan)
    plan = _rebuild_plan(plan, summary=_build_summary(plan))

    result = validate_plan(plan)
    if not result.valid:
        raise PlanningValidationError("; ".join(i.message for i in result.issues))
    return plan


def add_step(plan: Plan, step: PlanStep) -> Plan:
    """Return a new :class:`Plan` with a step added (immutable).

    If a step with the same ``step_id`` exists, the existing one is replaced.
    """
    if plan is None:
        raise PlanningCompositionError("Cannot add a step to a None plan.")
    if step is None:
        raise PlanningCompositionError("Cannot add a None step.")

    step_result = validate_plan_step(step)
    if not step_result.valid:
        raise PlanningCompositionError("; ".join(i.message for i in step_result.issues))

    new_steps: list[PlanStep] = []
    seen = False
    for existing in plan.steps:
        if existing.step_id == step.step_id:
            new_steps.append(step)
            seen = True
        else:
            new_steps.append(existing)
    if not seen:
        new_steps.append(step)

    updated = _rebuild_plan(plan, steps=tuple(new_steps))
    updated = order_steps(updated)
    updated = _rebuild_plan(updated, summary=_build_summary(updated))

    result = validate_plan(updated)
    if not result.valid:
        raise PlanningValidationError("; ".join(i.message for i in result.issues))
    return updated


def validate_dependencies(plan: Plan | None) -> Any:
    """Validate a plan's dependency graph (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.planning.validation import validate_dependencies as _validate_deps

    return _validate_deps(plan)


def plan_result(plan: Plan | None) -> PlanResult:
    """Build the deterministic :class:`PlanResult` diagnostic for a plan."""
    if plan is None:
        raise PlanningCompositionError("Cannot build a plan result for None.")

    ordered_ids, has_cycles = order_step_ids(plan)
    unresolved = unresolved_dependency_targets(plan)

    messages: list[str] = []
    if has_cycles:
        messages.append("dependency cycle detected")
    for target in unresolved:
        messages.append(f"unresolved dependency: {target}")
    if not has_cycles and not unresolved:
        messages.append("dependency ordering is consistent")

    return PlanResult(
        plan_id=plan.plan_id,
        investigation_id=plan.investigation_id,
        investigation_canonical_id=plan.investigation_canonical_id,
        ordered_step_ids=tuple(ordered_ids),
        has_cycles=has_cycles,
        unresolved_dependencies=tuple(unresolved),
        messages=tuple(messages),
        metadata={"step_count": len(plan.steps)},
    )


def validate(
    obj: (
        Plan
        | PlanStep
        | PlanObjective
        | PlanDependency
        | PlanConstraint
        | PlanSummary
        | PlanIdentity
        | None
    ),
) -> Any:
    """Validate a plan object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.planning.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Plan):
        return validate_plan(obj)
    if isinstance(obj, PlanStep):
        return validate_plan_step(obj)
    if isinstance(obj, PlanObjective):
        return validate_plan_objective(obj)
    if isinstance(obj, PlanDependency):
        return validate_plan_dependency(obj)
    if isinstance(obj, PlanConstraint):
        return validate_plan_constraint(obj)
    if isinstance(obj, PlanSummary):
        return validate_plan_summary(obj)
    if isinstance(obj, PlanIdentity):
        return validate_plan_identity(obj)
    return ValidationResult.ok()
