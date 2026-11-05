"""Target-centered cognition operations.

ERIE-002 — the deterministic core of target management:

  Intent
      v
  Target
      v
  Satisfaction Criteria
      v
  Deterministic Evaluation
      v
  State Evaluation
      v
  Next Cognitive Action
      (continue / wait / acquire evidence / ask / invoke semantic reasoning / resolve)

Deterministic cognition first: ERIE attempts to satisfy target criteria
deterministically. Only when deterministic cognition reaches a boundary does
the policy choose among semantic reasoning, asking for evidence, waiting for
future evidence, or declaring the target currently unresolvable. Model
invocation is a policy decision — never a default behavior.

Active targets wake only when relevant events occur (new evidence, Chronos
change, context change, pressure change, explicit review) — continuous
background reasoning never happens.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Iterable

from erie.target.exceptions import TargetCompositionError
from erie.target.identity import (
    canonical_criterion_id,
    canonical_intent_id,
    canonical_pad_id,
    canonical_scratch_entry_id,
    canonical_seed_id,
    canonical_target_id,
    canonical_workspace_id,
)
from erie.target.models import (
    ActiveTarget,
    CriterionEvaluation,
    CriterionKind,
    CriterionProvenance,
    CriterionStatus,
    EvaluationMethod,
    Intent,
    IntentKind,
    NextCognitiveAction,
    PiggybackSeed,
    SatisfactionCriterion,
    ScratchPad,
    TargetLifecycle,
    TargetState,
    TargetWorkspace,
    TargetWorkspaceSummary,
)

__all__ = [
    "abandon_target",
    "add_target",
    "archive_target",
    "create_criterion",
    "create_intent",
    "create_target",
    "create_workspace",
    "derive_state",
    "derive_target",
    "derive_target_summary",
    "evaluate",
    "next_action",
    "pressure",
    "seed_for_semantic_reasoning",
    "targets_in",
    "validate_workspace",
]


def create_criterion(
    description: str,
    *,
    kind: CriterionKind = CriterionKind.UNSPECIFIED,
    required: bool = True,
    blocking: bool = False,
    alternative_group: str = "",
    weight: int = 0,
    derived_from: str = "",
    evaluation_method: EvaluationMethod = EvaluationMethod.UNSPECIFIED,
    provenance: CriterionProvenance = CriterionProvenance.USER,
    provenance_reference: str = "",
    target_id: str = "",
    schema_version: int = 1,
) -> SatisfactionCriterion:
    """Create a first-class satisfaction criterion.

    The criterion is a deterministic object: kind, required, blocking,
    alternative group, weight, derivation source, evaluation method, and
    provenance. ``target_id`` is bound by :func:`create_target`.
    """
    if not description or not str(description).strip():
        raise TargetCompositionError("A criterion description is required.")
    if kind not in CriterionKind:
        raise TargetCompositionError(f"Unknown criterion kind {kind!r}.")
    if blocking and not required:
        raise TargetCompositionError(
            "A blocking criterion must also be required."
        )
    if weight < 0:
        raise TargetCompositionError(
            f"Criterion weight must be >= 0, got {weight}."
        )
    if derived_from and not derived_from.startswith("criterion_"):
        raise TargetCompositionError(
            "derived_from must reference a 'criterion_' id."
        )
    if evaluation_method not in EvaluationMethod:
        raise TargetCompositionError(
            f"Unknown evaluation method {evaluation_method!r}."
        )
    if provenance not in CriterionProvenance:
        raise TargetCompositionError(f"Unknown criterion provenance {provenance!r}.")

    resolved_target_id = target_id or "pending"
    return SatisfactionCriterion(
        criterion_id=canonical_criterion_id(
            resolved_target_id, description, schema_version=schema_version
        ),
        target_id=resolved_target_id,
        description=description,
        kind=kind,
        required=required,
        blocking=blocking,
        alternative_group=alternative_group,
        weight=weight,
        derived_from=derived_from,
        evaluation_method=evaluation_method,
        provenance=provenance,
        provenance_reference=provenance_reference,
    )


def create_intent(
    description: str,
    kind: IntentKind = IntentKind.INVESTIGATE,
    *,
    schema_version: int = 1,
) -> Intent:
    """Create a deterministic intent — why cognition exists."""
    if not description or not str(description).strip():
        raise TargetCompositionError(
            "An intent description is required."
        )
    if kind not in IntentKind:
        raise TargetCompositionError(f"Unknown intent kind {kind!r}.")
    return Intent(
        intent_id=canonical_intent_id(description, kind, schema_version=schema_version),
        description=description,
        kind=kind,
    )


def create_target(
    intent: Intent,
    criterion_descriptions: tuple[str | SatisfactionCriterion, ...] | list[str | SatisfactionCriterion],
    *,
    schema_version: int = 1,
) -> ActiveTarget:
    """Create a persistent active target from an intent and its criteria.

    The target id is deterministic from intent + criterion set — identical
    targets collapse into one, keeping the working set idempotent. Criteria
    may be plain descriptions (default first-class criteria) or full
    :class:`SatisfactionCriterion` objects. A target begins unknown, active,
    with no pressure and no next action beyond waiting.
    """
    if intent is None:
        raise TargetCompositionError("A target requires an intent.")
    if not criterion_descriptions:
        raise TargetCompositionError(
            "A target requires at least one satisfaction criterion."
        )

    intent_id = intent.intent_id

    # First pass: collect descriptions, validate, detect duplicates.
    # target_id is derived from intent + descriptions (not from criterion_ids),
    # so criterion ids can then be derived from target_id without circularity.
    descriptions: list[str] = []
    parsed: list[tuple[SatisfactionCriterion | str, str]] = []
    for item in criterion_descriptions:
        if item is None:
            raise TargetCompositionError(
                "A criterion must not be None."
            )
        if isinstance(item, SatisfactionCriterion):
            desc = item.description
            if not desc or not str(desc).strip():
                raise TargetCompositionError(
                    "A criterion description is required."
                )
            descriptions.append(desc)
            parsed.append((item, desc))
        else:
            description = str(item)
            if not description or not str(description).strip():
                raise TargetCompositionError(
                    "A criterion description is required."
                )
            descriptions.append(description)
            parsed.append((item, description))

    # Deterministic target id from intent + sorted descriptions.
    target_id = canonical_target_id(
        intent_id,
        tuple(sorted(descriptions)),
        schema_version=schema_version,
    )

    # Second pass: derive each criterion id from target_id + description,
    # and validate pre-built criteria against it.
    seen: set[str] = set()
    criteria: list[SatisfactionCriterion] = []
    for original, description in parsed:
        criterion_id = canonical_criterion_id(
            target_id, description, schema_version=schema_version
        )
        if criterion_id in seen:
            raise TargetCompositionError(
                f"Duplicate criterion {criterion_id!r}."
            )
        seen.add(criterion_id)
        if isinstance(original, SatisfactionCriterion):
            if original.criterion_id != criterion_id:
                raise TargetCompositionError(
                    f"Criterion {original.criterion_id!r} does not match its "
                    f"deterministic id for this target."
                )
            criteria.append(original)
        else:
            criteria.append(
                SatisfactionCriterion(
                    criterion_id=criterion_id,
                    target_id=target_id,
                    description=description,
                )
            )

    target = ActiveTarget(
        target_id=target_id,
        intent=intent,
        criteria=tuple(criteria),
        evaluations=(),
        scratch_pad=_empty_pad(target_id, schema_version=schema_version),
        state=TargetState.UNKNOWN,
        lifecycle=TargetLifecycle.ACTIVE,
        pressure=0,
        next_action=NextCognitiveAction.WAIT,
        missing_evidence=(),
        was_resolved=False,
    )
    return _finalize_target(target)


def _empty_pad(target_id: str, *, schema_version: int = 1) -> ScratchPad:
    """Lazily imported scratch pad factory (avoids an import cycle)."""
    from erie.target.scratch import empty_pad as _factory

    return _factory(target_id, schema_version=schema_version)


def derive_target(
    parent: ActiveTarget,
    description: str,
    criterion_descriptions: tuple[str, ...] | list[str],
    *,
    from_criterion_id: str,
    kind: IntentKind = IntentKind.INVESTIGATE,
    schema_version: int = 1,
) -> ActiveTarget:
    """Derive a new target from an unsatisfied criterion (recursive cognition).

    When a criterion cannot be satisfied directly — e.g. "identity uncertain"
    — ERIE derives a new target ("determine identity"). The child target's
    criteria carry ``derived_from`` and DERIVED provenance, so the recursion
    is fully traceable. Children are ordinary targets: they may be evaluated,
    resolved, and may themselves derive further targets.
    """
    if parent is None:
        raise TargetCompositionError("Cannot derive from None.")
    if not from_criterion_id or not from_criterion_id.startswith("criterion_"):
        raise TargetCompositionError(
            "from_criterion_id must reference a 'criterion_' id."
        )
    if not any(
        criterion.criterion_id == from_criterion_id
        for criterion in parent.criteria
    ):
        raise TargetCompositionError(
            f"Criterion {from_criterion_id!r} is not a criterion of target "
            f"{parent.target_id!r}."
        )

    child = create_target(
        create_intent(description, kind, schema_version=schema_version),
        list(criterion_descriptions),
        schema_version=schema_version,
    )
    child_criteria = tuple(
        SatisfactionCriterion(
            criterion_id=criterion.criterion_id,
            target_id=criterion.target_id,
            description=criterion.description,
            kind=criterion.kind,
            required=criterion.required,
            blocking=criterion.blocking,
            alternative_group=criterion.alternative_group,
            weight=criterion.weight,
            derived_from=from_criterion_id,
            evaluation_method=criterion.evaluation_method,
            provenance=CriterionProvenance.DERIVED,
            provenance_reference=(
                f"derived from {parent.target_id}:{from_criterion_id}"
            ),
            schema_version=criterion.schema_version,
        )
        for criterion in child.criteria
    )
    return _finalize_target(_rebuild_target(child, criteria=child_criteria))


def _statuses(target: ActiveTarget) -> tuple[CriterionStatus, ...]:
    by_id = {evaluation.criterion_id: evaluation for evaluation in target.evaluations}
    statuses: list[CriterionStatus] = []
    for criterion in target.criteria:
        evaluation = by_id.get(criterion.criterion_id)
        statuses.append(
            evaluation.status
            if evaluation is not None
            else CriterionStatus.UNSATISFIED
        )
    return tuple(statuses)


def _status_of(target: ActiveTarget, criterion: SatisfactionCriterion) -> CriterionStatus:
    for evaluation in target.evaluations:
        if evaluation.criterion_id == criterion.criterion_id:
            return evaluation.status
    return CriterionStatus.UNSATISFIED


def _group_satisfied(target: ActiveTarget, group: str) -> bool:
    """An alternative group is satisfied when any member is satisfied (OR)."""
    return any(
        _status_of(target, criterion) == CriterionStatus.SATISFIED
        for criterion in target.criteria
        if criterion.alternative_group == group
    )


def _required_satisfied(target: ActiveTarget) -> bool:
    """Group-aware AND/OR satisfaction of all required criteria.

    Required criteria AND together; criteria sharing an alternative group form
    an OR clause that ANDs with everything else. Blocking criteria are
    required and participate in the same evaluation.
    """
    groups: set[str] = set()
    for criterion in target.criteria:
        if not criterion.required:
            continue
        if criterion.alternative_group:
            groups.add(criterion.alternative_group)
            continue
        if _status_of(target, criterion) != CriterionStatus.SATISFIED:
            return False
    for group in groups:
        if not _group_satisfied(target, group):
            return False
    return True


def _has_unsatisfied_blocking(target: ActiveTarget) -> bool:
    return any(
        criterion.blocking
        and _status_of(target, criterion) != CriterionStatus.SATISFIED
        for criterion in target.criteria
    )


def derive_state(target: ActiveTarget) -> TargetState:
    """Derive the target's state by evaluating its criteria.

    Evaluations, never goals:

    - all required criteria satisfied (group-aware) -> resolved
    - any ambiguous            -> ambiguous
    - all exhausted            -> exhausted
    - previously resolved      -> reopened (new evidence unsatisfied it)
    - any satisfied            -> partial
    - otherwise                -> unknown
    """
    statuses = _statuses(target)
    if not statuses:
        return TargetState.UNKNOWN
    if _required_satisfied(target):
        if any(criterion.required for criterion in target.criteria):
            return TargetState.RESOLVED
        if all(
            _status_of(target, criterion) == CriterionStatus.SATISFIED
            for criterion in target.criteria
        ):
            return TargetState.RESOLVED
    if any(status == CriterionStatus.AMBIGUOUS for status in statuses):
        return TargetState.AMBIGUOUS
    if all(status == CriterionStatus.EXHAUSTED for status in statuses):
        return TargetState.EXHAUSTED
    if target.was_resolved and any(
        status == CriterionStatus.UNSATISFIED for status in statuses
    ):
        return TargetState.REOPENED
    if any(status == CriterionStatus.SATISFIED for status in statuses):
        return TargetState.PARTIAL
    return TargetState.UNKNOWN


def _missing_evidence(target: ActiveTarget) -> tuple[str, ...]:
    by_id = {evaluation.criterion_id: evaluation for evaluation in target.evaluations}
    needed: set[str] = set()
    for criterion in target.criteria:
        evaluation = by_id.get(criterion.criterion_id)
        if evaluation is None:
            continue
        if evaluation.status == CriterionStatus.UNSATISFIED:
            needed.update(evaluation.missing_evidence)
    return tuple(sorted(needed))


def pressure(target: ActiveTarget) -> int:
    """The deterministic pressure of a target, in [0, 9].

    Pressure is a property of the target — independent of reasoning. It is
    derived from the criteria state: the weighted share of unresolved
    criteria (each criterion contributes its weight, at least 1), a bonus
    when evidence is missing, a bonus when a resolved target has reopened,
    and a bonus when a blocking criterion is unsatisfied.
    """
    total_weight = sum(max(1, criterion.weight) for criterion in target.criteria)
    if total_weight == 0:
        return 0
    unresolved_weight = 0
    for criterion in target.criteria:
        status = _status_of(target, criterion)
        if status in (CriterionStatus.UNSATISFIED, CriterionStatus.AMBIGUOUS):
            unresolved_weight += max(1, criterion.weight)
    base = (9 * unresolved_weight + total_weight // 2) // total_weight
    value = base
    if _missing_evidence(target):
        value += 1
    if derive_state(target) == TargetState.REOPENED:
        value += 2
    if _has_unsatisfied_blocking(target):
        value += 1
    return max(0, min(9, value))


def next_action(target: ActiveTarget) -> NextCognitiveAction:
    """The deterministic next cognitive action for a target.

    Policy table over the derived state and pressure. Deterministic cognition
    comes first; semantic reasoning is invoked only when the boundary is
    reached.
    """
    state = derive_state(target)
    value = pressure(target)
    missing = bool(_missing_evidence(target))

    if state == TargetState.RESOLVED:
        return NextCognitiveAction.RESOLVE
    if state == TargetState.EXHAUSTED:
        return NextCognitiveAction.WAIT
    if state == TargetState.UNKNOWN:
        # Nothing is known: the honest action is to ask for direction.
        return NextCognitiveAction.ASK
    if state == TargetState.AMBIGUOUS:
        return NextCognitiveAction.ASK if value >= 4 else NextCognitiveAction.WAIT
    if state == TargetState.REOPENED:
        return (
            NextCognitiveAction.ACQUIRE_EVIDENCE
            if value >= 5
            else NextCognitiveAction.WAIT
        )
    # PARTIAL
    if value >= 6:
        return (
            NextCognitiveAction.ACQUIRE_EVIDENCE
            if missing
            else NextCognitiveAction.INVOKE_SEMANTIC_REASONING
        )
    if value >= 3:
        return NextCognitiveAction.CONTINUE
    return NextCognitiveAction.WAIT


def _rebuild_target(target: ActiveTarget, **overrides: Any) -> ActiveTarget:
    return ActiveTarget(
        target_id=overrides.get("target_id", target.target_id),
        intent=overrides.get("intent", target.intent),
        criteria=overrides.get("criteria", target.criteria),
        evaluations=overrides.get("evaluations", target.evaluations),
        scratch_pad=overrides.get("scratch_pad", target.scratch_pad),
        state=overrides.get("state", target.state),
        lifecycle=overrides.get("lifecycle", target.lifecycle),
        pressure=overrides.get("pressure", target.pressure),
        next_action=overrides.get("next_action", target.next_action),
        missing_evidence=overrides.get("missing_evidence", target.missing_evidence),
        was_resolved=overrides.get("was_resolved", target.was_resolved),
        metadata=deepcopy(target.metadata),
        schema_version=target.schema_version,
    )


def _finalize_target(target: ActiveTarget) -> ActiveTarget:
    """Rebuild a target with all derived fields recomputed.

    Derived fields are computed after ``was_resolved`` is decided, so the
    finalized object is always internally consistent.
    """
    state = derive_state(target)
    lifecycle = target.lifecycle
    if (
        lifecycle == TargetLifecycle.ACTIVE
        and state == TargetState.RESOLVED
    ):
        lifecycle = TargetLifecycle.SATISFIED
    finalized = _rebuild_target(
        target,
        state=state,
        lifecycle=lifecycle,
        was_resolved=target.was_resolved or state == TargetState.RESOLVED,
    )
    return _rebuild_target(
        finalized,
        pressure=pressure(finalized),
        next_action=next_action(finalized),
        missing_evidence=_missing_evidence(finalized),
    )


def create_workspace(
    workspace_name: str,
    *,
    metadata: dict[str, object] | None = None,
    schema_version: int = 1,
) -> TargetWorkspace:
    """Create the working set of active targets."""
    if not workspace_name or not str(workspace_name).strip():
        raise TargetCompositionError(
            "A workspace name is required."
        )
    workspace = TargetWorkspace(
        workspace_id=canonical_workspace_id(
            workspace_name, schema_version=schema_version
        ),
        workspace_name=workspace_name,
        targets=(),
        summary=TargetWorkspaceSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )
    return _finalize_workspace(workspace)


def _finalize_workspace(workspace: TargetWorkspace) -> TargetWorkspace:
    result = validate_workspace(workspace)
    if not result["valid"]:
        raise TargetCompositionError(
            "; ".join(issue for issue in result["issues"])
        )
    return TargetWorkspace(
        workspace_id=workspace.workspace_id,
        workspace_name=workspace.workspace_name,
        targets=workspace.targets,
        summary=derive_target_summary(workspace),
        metadata=deepcopy(workspace.metadata),
        schema_version=workspace.schema_version,
    )


def add_target(
    workspace: TargetWorkspace,
    target: ActiveTarget,
) -> TargetWorkspace:
    """Add a target to the working set (idempotent by deterministic id)."""
    if workspace is None:
        raise TargetCompositionError("Cannot add a target to None.")
    if target is None:
        raise TargetCompositionError("Cannot add a None target.")
    for existing in workspace.targets:
        if existing.target_id == target.target_id:
            return workspace  # identical targets collapse
    return _finalize_workspace(
        TargetWorkspace(
            workspace_id=workspace.workspace_id,
            workspace_name=workspace.workspace_name,
            targets=workspace.targets + (target,),
            summary=workspace.summary,
            metadata=deepcopy(workspace.metadata),
            schema_version=workspace.schema_version,
        )
    )


def _find_target(workspace: TargetWorkspace, target_id: str) -> ActiveTarget:
    for target in workspace.targets:
        if target.target_id == target_id:
            return target
    from erie.target.exceptions import TargetCompositionError as _E

    raise _E(f"Target {target_id!r} not found in workspace.")


def _replace_target(workspace: TargetWorkspace, target: ActiveTarget) -> TargetWorkspace:
    new_targets = tuple(
        target if existing.target_id == target.target_id else existing
        for existing in workspace.targets
    )
    return _finalize_workspace(
        TargetWorkspace(
            workspace_id=workspace.workspace_id,
            workspace_name=workspace.workspace_name,
            targets=new_targets,
            summary=workspace.summary,
            metadata=deepcopy(workspace.metadata),
            schema_version=workspace.schema_version,
        )
    )


def evaluate(
    workspace: TargetWorkspace,
    target_id: str,
    evaluations: Iterable[CriterionEvaluation] | None,
) -> TargetWorkspace:
    """Re-evaluate a target when relevant events occur.

    Active targets wake when new evidence arrives, Chronos changes, context
    changes, pressure changes, or an explicit review occurs. Provided
    evaluations replace the matching criterion evaluations; criteria without
    a new evaluation keep their previous one (unsatisfied until first
    evaluated). State, pressure, next action, and lifecycle are derived.
    """
    if workspace is None:
        raise TargetCompositionError("Cannot evaluate on None.")
    target = _find_target(workspace, target_id)
    if target.lifecycle in (TargetLifecycle.ABANDONED, TargetLifecycle.ARCHIVED):
        from erie.target.exceptions import TargetCompositionError as _E

        raise _E("A terminal target may never be re-evaluated.")

    known_ids = {criterion.criterion_id for criterion in target.criteria}
    merged = {evaluation.criterion_id: evaluation for evaluation in target.evaluations}
    for evaluation in evaluations or ():
        if evaluation is None:
            raise TargetCompositionError("An evaluation must not be None.")
        if evaluation.criterion_id not in known_ids:
            raise TargetCompositionError(
                f"Evaluation {evaluation.criterion_id!r} is not a criterion "
                f"of target {target_id!r}."
            )
        merged[evaluation.criterion_id] = evaluation

    evaluated = _rebuild_target(
        target,
        evaluations=tuple(
            merged[criterion.criterion_id]
            for criterion in target.criteria
            if criterion.criterion_id in merged
        ),
    )
    return _replace_target(workspace, _finalize_target(evaluated))


def abandon_target(workspace: TargetWorkspace, target_id: str) -> TargetWorkspace:
    """Abandon a target: it leaves the working set of active cognition."""
    target = _find_target(workspace, target_id)
    if target.lifecycle in (TargetLifecycle.ABANDONED, TargetLifecycle.ARCHIVED):
        return workspace
    return _replace_target(
        workspace, _rebuild_target(target, lifecycle=TargetLifecycle.ABANDONED)
    )


def archive_target(workspace: TargetWorkspace, target_id: str) -> TargetWorkspace:
    """Archive a target (terminal, never regressed)."""
    target = _find_target(workspace, target_id)
    if target.lifecycle in (TargetLifecycle.ABANDONED, TargetLifecycle.ARCHIVED):
        return workspace
    return _replace_target(
        workspace, _rebuild_target(target, lifecycle=TargetLifecycle.ARCHIVED)
    )


def targets_in(
    workspace: TargetWorkspace,
    state: TargetState | None = None,
    lifecycle: TargetLifecycle | None = None,
) -> tuple[ActiveTarget, ...]:
    """Targets in the working set, deterministically ordered by id."""
    if workspace is None:
        raise TargetCompositionError("Cannot query targets on None.")
    return tuple(
        sorted(
            (
                target
                for target in workspace.targets
                if (state is None or target.state == state)
                and (lifecycle is None or target.lifecycle == lifecycle)
            ),
            key=lambda target: target.target_id,
        )
    )


def derive_target_summary(workspace: TargetWorkspace) -> TargetWorkspaceSummary:
    """Derive the workspace summary deterministically."""
    state_counts: dict[TargetState, int] = {state: 0 for state in TargetState}
    lifecycle_counts: dict[TargetLifecycle, int] = {
        lifecycle: 0 for lifecycle in TargetLifecycle
    }
    resolved = 0
    for target in workspace.targets:
        state_counts[target.state] += 1
        lifecycle_counts[target.lifecycle] += 1
        if target.state == TargetState.RESOLVED:
            resolved += 1
    return TargetWorkspaceSummary(
        workspace_id=workspace.workspace_id,
        total_targets=len(workspace.targets),
        active_targets=lifecycle_counts[TargetLifecycle.ACTIVE],
        satisfied_targets=lifecycle_counts[TargetLifecycle.SATISFIED],
        abandoned_targets=lifecycle_counts[TargetLifecycle.ABANDONED],
        archived_targets=lifecycle_counts[TargetLifecycle.ARCHIVED],
        resolved_targets=resolved,
        unresolved_targets=len(workspace.targets) - resolved,
        state_distribution=tuple(
            sorted(state_counts.items(), key=lambda pair: pair[0].value)
        ),
        lifecycle_distribution=tuple(
            sorted(lifecycle_counts.items(), key=lambda pair: pair[0].value)
        ),
    )


def validate_workspace(workspace: TargetWorkspace) -> dict[str, Any]:
    """Validate a workspace: unique ids and derived-field consistency."""
    issues: list[str] = []
    if workspace is None:
        return {"valid": False, "issues": ["Workspace must not be null."]}
    seen: set[str] = set()
    for target in workspace.targets:
        if target.target_id in seen:
            issues.append(f"Duplicate target_id {target.target_id!r}.")
        seen.add(target.target_id)
        criterion_ids: set[str] = set()
        for criterion in target.criteria:
            if criterion.target_id != target.target_id:
                issues.append(
                    f"Target {target.target_id!r} criterion {criterion.criterion_id!r} "
                    f"is bound to a different target."
                )
            if criterion.criterion_id in criterion_ids:
                issues.append(
                    f"Target {target.target_id!r} has duplicate criterion "
                    f"{criterion.criterion_id!r}."
                )
            criterion_ids.add(criterion.criterion_id)
        derived_state = derive_state(target)
        if target.state != derived_state:
            issues.append(
                f"Target {target.target_id!r} state must match the derived "
                f"state ({derived_state.value})."
            )
        if target.pressure != pressure(target):
            issues.append(
                f"Target {target.target_id!r} pressure must match the derived "
                f"pressure ({pressure(target)})."
            )
        if target.next_action != next_action(target):
            issues.append(
                f"Target {target.target_id!r} next action must match the "
                f"derived action ({next_action(target).value})."
            )
        if target.missing_evidence != _missing_evidence(target):
            issues.append(
                f"Target {target.target_id!r} missing evidence must be derived."
            )
        _validate_scratch_pad(target, issues)
    return {"valid": len(issues) == 0, "issues": issues}


def _validate_scratch_pad(target: ActiveTarget, issues: list[str]) -> None:
    """Validate a target's scratch pad: binding, canonical ids, uniqueness."""
    pad = target.scratch_pad
    if pad is None:
        return
    if pad.target_id != target.target_id:
        issues.append(
            f"Target {target.target_id!r} scratch pad is bound to a "
            f"different target."
        )
    expected_pad_id = canonical_pad_id(target.target_id)
    if pad.pad_id != expected_pad_id:
        issues.append(
            f"Target {target.target_id!r} scratch pad id must match the "
            f"deterministic id."
        )
    seen: set[str] = set()
    for i, entry in enumerate(pad.entries):
        if entry.target_id != target.target_id:
            issues.append(
                f"Target {target.target_id!r} scratch entry {entry.entry_id!r} "
                f"is bound to a different target."
            )
        if entry.entry_id in seen:
            issues.append(
                f"Target {target.target_id!r} has duplicate scratch entry "
                f"{entry.entry_id!r}."
            )
        seen.add(entry.entry_id)
        expected_entry_id = canonical_scratch_entry_id(
            target.target_id, i, entry.kind, entry.content
        )
        if entry.entry_id != expected_entry_id:
            issues.append(
                f"Target {target.target_id!r} scratch entry {i} does not "
                f"match its deterministic id."
            )


def seed_for_semantic_reasoning(
    target: ActiveTarget,
    description: str = "",
) -> PiggybackSeed:
    """Build the complete piggyback seed for semantic reasoning.

    The model never starts from scratch — it receives the target, criteria,
    derived state, satisfied and unsatisfied criteria, missing evidence,
    pressure, and the requested cognitive operation.
    """
    if target is None:
        raise TargetCompositionError("Cannot seed for None.")
    satisfied = tuple(
        sorted(
            criterion.criterion_id
            for criterion in target.criteria
            if any(
                evaluation.criterion_id == criterion.criterion_id
                and evaluation.status == CriterionStatus.SATISFIED
                for evaluation in target.evaluations
            )
        )
    )
    unsatisfied = tuple(
        sorted(
            criterion.criterion_id
            for criterion in target.criteria
            if not any(
                evaluation.criterion_id == criterion.criterion_id
                and evaluation.status == CriterionStatus.SATISFIED
                for evaluation in target.evaluations
            )
        )
    )
    return PiggybackSeed(
        seed_id=canonical_seed_id(target.target_id, target.next_action),
        target_id=target.target_id,
        intent=target.intent,
        criteria=target.criteria,
        evaluations=target.evaluations,
        scratch_pad=target.scratch_pad,
        state=target.state,
        satisfied_criteria=satisfied,
        unsatisfied_criteria=unsatisfied,
        missing_evidence=target.missing_evidence,
        pressure=target.pressure,
        requested_operation=target.next_action,
        description=description,
    )
