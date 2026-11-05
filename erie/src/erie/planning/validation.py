"""Planning-domain validation.

Engine invariants only. No infrastructure validation, no execution/storage
checks. Validation recomputes deterministic identity and checks structural
invariants: dependency integrity, constraint integrity, priority bounds, and
objective consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.planning.identity import (
    canonical_plan_id as _canonical_plan_id,
)
from erie.planning.identity import (
    normalize_investigation_canonical_id,
)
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
    PlanStep,
    PlanSummary,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "validate_plan",
    "validate_plan_identity",
    "validate_plan_objective",
    "validate_plan_step",
    "validate_plan_dependency",
    "validate_plan_constraint",
    "validate_plan_summary",
    "validate_dependencies",
    "order_step_ids",
    "unresolved_dependency_targets",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a plan object."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.valid

    @classmethod
    def ok(cls) -> ValidationResult:
        return cls(valid=True)

    @classmethod
    def fail(cls, *issues: ValidationIssue) -> ValidationResult:
        return cls(valid=False, issues=tuple(issues))


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def validate_plan_identity(identity: PlanIdentity | None) -> ValidationResult:
    """Validate engine invariants of a :class:`PlanIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "PlanIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.plan_id or not identity.plan_id.startswith("plan_"):
        issues.append(_issue("invalid_plan_id", "plan_id must be a 'plan_' id."))

    if not identity.investigation_canonical_id or not str(
        identity.investigation_canonical_id
    ).strip():
        issues.append(
            _issue(
                "missing_investigation_canonical_id",
                "investigation_canonical_id must be non-empty.",
            )
        )

    if normalize_investigation_canonical_id(identity.investigation_canonical_id):
        expected = _canonical_plan_id(
            identity.investigation_canonical_id, schema_version=identity.schema_version
        )
        if identity.plan_id != expected:
            issues.append(
                _issue(
                    "plan_id_mismatch",
                    f"plan_id {identity.plan_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_plan_objective(objective: PlanObjective | None) -> ValidationResult:
    """Validate a :class:`PlanObjective`: id present, kind valid."""
    if objective is None:
        return ValidationResult.fail(
            _issue("missing_objective", "PlanObjective must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not objective.objective_id or not str(objective.objective_id).strip():
        issues.append(
            _issue("missing_objective_id", "PlanObjective.objective_id is required.")
        )

    if not isinstance(objective.kind, PlanObjectiveKind):
        issues.append(
            _issue("invalid_objective_kind", f"Unknown objective kind {objective.kind!r}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_plan_dependency(dependency: PlanDependency | None) -> ValidationResult:
    """Validate a :class:`PlanDependency`: id, kind, target present."""
    if dependency is None:
        return ValidationResult.fail(
            _issue("missing_dependency", "PlanDependency must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not dependency.dependency_id or not str(dependency.dependency_id).strip():
        issues.append(
            _issue("missing_dependency_id", "PlanDependency.dependency_id is required.")
        )

    if not isinstance(dependency.kind, PlanDependencyKind):
        issues.append(
            _issue("invalid_dependency_kind", f"Unknown dependency kind {dependency.kind!r}.")
        )

    if not dependency.target_step_id or not str(dependency.target_step_id).strip():
        issues.append(
            _issue(
                "missing_dependency_target",
                "PlanDependency.target_step_id is required.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_plan_constraint(constraint: PlanConstraint | None) -> ValidationResult:
    """Validate a :class:`PlanConstraint`: id, kind, value bounds."""
    if constraint is None:
        return ValidationResult.fail(
            _issue("missing_constraint", "PlanConstraint must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not constraint.constraint_id or not str(constraint.constraint_id).strip():
        issues.append(
            _issue(
                "missing_constraint_id",
                "PlanConstraint.constraint_id is required.",
            )
        )

    if not isinstance(constraint.kind, PlanConstraintKind):
        issues.append(
            _issue("invalid_constraint_kind", f"Unknown constraint kind {constraint.kind!r}.")
        )

    if constraint.value is not None and (constraint.value < 0.0 or constraint.value > 1.0):
        issues.append(
            _issue(
                "constraint_value_out_of_range",
                f"Constraint value must be in [0, 1] or None, got {constraint.value}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_plan_step(step: PlanStep | None) -> ValidationResult:
    """Validate a :class:`PlanStep`: id, objective, rationale, priority bounds."""
    if step is None:
        return ValidationResult.fail(
            _issue("missing_step", "PlanStep must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not step.step_id or not str(step.step_id).strip():
        issues.append(_issue("missing_step_id", "PlanStep.step_id is required."))

    if not step.rationale or not str(step.rationale).strip():
        issues.append(_issue("missing_rationale", "PlanStep.rationale is required."))

    if not isinstance(step.priority, PlanPriority):
        issues.append(_issue("invalid_priority", f"Unknown priority {step.priority!r}."))

    if step.priority_value < 0.0 or step.priority_value > 1.0:
        issues.append(
            _issue(
                "priority_value_out_of_range",
                f"priority_value must be in [0, 1], got {step.priority_value}.",
            )
        )

    objective_result = validate_plan_objective(step.objective)
    for issue in objective_result.issues:
        issues.append(_issue(issue.code, f"Step {step.step_id}: {issue.message}"))

    for i, dep in enumerate(step.dependencies):
        dep_result = validate_plan_dependency(dep)
        for issue in dep_result.issues:
            issues.append(
                _issue(issue.code, f"Step {step.step_id} dependency {i}: {issue.message}")
            )

    for i, constraint in enumerate(step.constraints):
        constraint_result = validate_plan_constraint(constraint)
        for issue in constraint_result.issues:
            issues.append(
                _issue(
                    issue.code,
                    f"Step {step.step_id} constraint {i}: {issue.message}",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_plan_summary(summary: PlanSummary | None) -> ValidationResult:
    """Validate a :class:`PlanSummary`: counts non-negative, priority valid."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    for name in ("step_count", "objective_count", "dependency_count", "constraint_count"):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"PlanSummary.{name} must be non-negative.")
            )

    if not isinstance(summary.overall_priority, PlanPriority):
        issues.append(
            _issue("invalid_priority", f"Unknown priority {summary.overall_priority!r}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _dependency_graph(
    plan: Plan,
) -> tuple[dict[str, list[str]], dict[str, int], list[str]]:
    """Build the step dependency graph for a plan.

    Returns ``(graph, in_degree, unresolved)`` where ``graph[step_id]`` lists
    successors, ``in_degree[step_id]`` counts incoming ordering edges, and
    ``unresolved`` lists referenced target step ids that are not in the plan.
    Ordering edges come from ``requires``/``blocks``/``optional`` dependencies
    (target before step). ``parallel`` imposes no edge.
    """
    step_ids = {step.step_id for step in plan.steps}
    graph: dict[str, list[str]] = {step.step_id: [] for step in plan.steps}
    in_degree: dict[str, int] = {step.step_id: 0 for step in plan.steps}
    unresolved: list[str] = []

    for step in plan.steps:
        for dep in step.dependencies:
            target = dep.target_step_id
            if dep.kind == PlanDependencyKind.PARALLEL:
                continue
            if target not in step_ids:
                if target not in unresolved:
                    unresolved.append(target)
                continue
            if target == step.step_id:
                continue
            graph[target].append(step.step_id)
            in_degree[step.step_id] += 1

    return graph, in_degree, unresolved


def _priority_key(step_id: str, by_id: dict[str, PlanStep]) -> tuple[float, str]:
    """Deterministic sort key for step ordering: priority desc, then step id."""
    step = by_id[step_id]
    return (-step.priority_value, step_id)


def _topological_order(plan: Plan) -> tuple[list[str], bool]:
    """Topologically order step ids by their dependencies.

    Returns ``(ordered_step_ids, has_cycles)``. Steps are priority-aware: when
    multiple steps are simultaneously ready, the higher-priority step (then
    step_id) is emitted first. When a cycle exists, the remaining steps are
    appended in deterministic order.
    """
    graph, in_degree, _ = _dependency_graph(plan)
    by_id = {step.step_id: step for step in plan.steps}

    ready = sorted(
        [step_id for step_id, degree in in_degree.items() if degree == 0],
        key=lambda sid: _priority_key(sid, by_id),
    )
    ordered: list[str] = []

    while ready:
        node = ready.pop(0)
        ordered.append(node)
        for successor in sorted(graph[node]):
            in_degree[successor] -= 1
            if in_degree[successor] == 0:
                ready.append(successor)
                ready.sort(key=lambda sid: _priority_key(sid, by_id))

    has_cycles = len(ordered) < len(in_degree)
    if has_cycles:
        remaining = sorted(
            (step_id for step_id in in_degree if step_id not in ordered),
            key=lambda sid: _priority_key(sid, by_id),
        )
        ordered.extend(remaining)

    return ordered, has_cycles


def order_step_ids(plan: Plan | None) -> tuple[list[str], bool]:
    """Return the deterministic, priority-aware topological step ordering.

    Returns ``(ordered_step_ids, has_cycles)`` for a :class:`Plan`. Parallel
    dependencies impose no edge; ``requires``/``blocks``/``optional`` place the
    target before the dependent step.
    """
    if plan is None:
        return [], False
    return _topological_order(plan)


def unresolved_dependency_targets(plan: Plan | None) -> tuple[str, ...]:
    """Return the dependency target step ids that are not in the plan."""
    if plan is None:
        return ()
    _, _, unresolved = _dependency_graph(plan)
    return tuple(unresolved)


def validate_dependencies(plan: Plan | None) -> ValidationResult:
    """Validate a plan's dependency graph: references resolve, no cycles."""
    if plan is None:
        return ValidationResult.fail(
            _issue("missing_plan", "Plan must not be null.")
        )

    issues: list[ValidationIssue] = []

    _, _, unresolved = _dependency_graph(plan)
    for target in unresolved:
        issues.append(
            _issue(
                "unresolved_dependency",
                f"Dependency references unknown step {target!r}.",
            )
        )

    _, has_cycles = _topological_order(plan)
    if has_cycles:
        issues.append(
            _issue("dependency_cycle", "Plan dependencies contain a cycle.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_plan(plan: Plan | None) -> ValidationResult:
    """Validate a :class:`Plan`: identity, objectives, steps, dependencies."""
    if plan is None:
        return ValidationResult.fail(
            _issue("missing_plan", "Plan must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not plan.plan_id or not plan.plan_id.startswith("plan_"):
        issues.append(_issue("invalid_plan_id", "plan_id must be a 'plan_' id."))

    if not plan.investigation_id or not str(plan.investigation_id).strip():
        issues.append(
            _issue("missing_investigation_id", "investigation_id must be non-empty.")
        )

    if not plan.investigation_canonical_id or not str(
        plan.investigation_canonical_id
    ).strip():
        issues.append(
            _issue(
                "missing_investigation_canonical_id",
                "investigation_canonical_id must be non-empty.",
            )
        )

    if normalize_investigation_canonical_id(plan.investigation_canonical_id):
        expected = _canonical_plan_id(
            plan.investigation_canonical_id, schema_version=plan.schema_version
        )
        if plan.plan_id != expected:
            issues.append(
                _issue(
                    "plan_id_mismatch",
                    f"plan_id {plan.plan_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    # Objective integrity: unique ids.
    objective_ids: set[str] = set()
    for i, objective in enumerate(plan.objectives):
        objective_result = validate_plan_objective(objective)
        for issue in objective_result.issues:
            issues.append(_issue(issue.code, f"Objective {i}: {issue.message}"))
        if objective.objective_id in objective_ids:
            issues.append(
                _issue(
                    "duplicate_objective_id",
                    f"Duplicate objective_id {objective.objective_id!r}.",
                )
            )
        objective_ids.add(objective.objective_id)

    # Step integrity: unique ids, valid structure.
    step_ids: set[str] = set()
    for i, step in enumerate(plan.steps):
        step_result = validate_plan_step(step)
        for issue in step_result.issues:
            issues.append(_issue(issue.code, f"Step {i}: {issue.message}"))
        if step.step_id in step_ids:
            issues.append(
                _issue("duplicate_step_id", f"Duplicate step_id {step.step_id!r}.")
            )
        step_ids.add(step.step_id)

    # Constraint integrity.
    constraint_ids: set[str] = set()
    for i, constraint in enumerate(plan.constraints):
        constraint_result = validate_plan_constraint(constraint)
        for issue in constraint_result.issues:
            issues.append(_issue(issue.code, f"Constraint {i}: {issue.message}"))
        if constraint.constraint_id in constraint_ids:
            issues.append(
                _issue(
                    "duplicate_constraint_id",
                    f"Duplicate constraint_id {constraint.constraint_id!r}.",
                )
            )
        constraint_ids.add(constraint.constraint_id)

    # Dependency integrity across the whole plan.
    dependency_result = validate_dependencies(plan)
    for issue in dependency_result.issues:
        issues.append(issue)

    # Summary consistency.
    summary_result = validate_plan_summary(plan.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
