"""Tests for ERIE-003 — first-class satisfaction criteria."""

from __future__ import annotations

import pytest

from erie.target import (
    CriterionEvaluation,
    CriterionKind,
    CriterionProvenance,
    CriterionStatus,
    EvaluationMethod,
    NextCognitiveAction,
    TargetState,
    add_target,
    create_criterion,
    create_intent,
    create_target,
    create_workspace,
    derive_target,
    evaluate,
    pressure,
    targets_in,
    validate_workspace,
)
from erie.target.exceptions import TargetCompositionError
from erie.target.identity import canonical_target_id


def _intent(description: str = "launch ready"):
    return create_intent(description)


def _evaluation(criterion_id: str, status: CriterionStatus, missing=()):
    return CriterionEvaluation(
        criterion_id=criterion_id,
        status=status,
        missing_evidence=tuple(missing),
    )


def _workspace_with(target):
    workspace = create_workspace("case-42")
    return add_target(workspace, target)


def _evaluate_all(workspace, target, *statuses):
    return evaluate(
        workspace,
        target.target_id,
        tuple(
            _evaluation(criterion.criterion_id, status)
            for criterion, status in zip(target.criteria, statuses)
        ),
    )


class TestFirstClassCriterion:
    def test_defaults(self) -> None:
        target = create_target(_intent(), ("tests pass",))
        criterion = target.criteria[0]
        assert criterion.kind == CriterionKind.UNSPECIFIED
        assert criterion.required is True
        assert criterion.blocking is False
        assert criterion.alternative_group == ""
        assert criterion.weight == 0
        assert criterion.derived_from == ""
        assert criterion.evaluation_method == EvaluationMethod.UNSPECIFIED
        assert criterion.provenance == CriterionProvenance.USER
        assert criterion.target_id == target.target_id

    def test_full_criterion_object(self) -> None:
        intent = _intent()
        # A criterion already bound to a different target is rejected.
        wrong = create_criterion(
            "security approved",
            kind=CriterionKind.CONSTRAINT,
            required=True,
            blocking=True,
            alternative_group="",
            weight=3,
            evaluation_method=EvaluationMethod.EXTERNAL,
            provenance=CriterionProvenance.INVESTIGATION,
            provenance_reference="security checklist v2",
            target_id="other_target",
        )
        with pytest.raises(TargetCompositionError, match="does not match"):
            create_target(intent, (wrong,))
        # Properties are recorded from description when created by create_target.
        target = create_target(intent, ("security approved",))
        bound = target.criteria[0]
        # Default kind is UNSPECIFIED — create_target does not infer kind.
        assert bound.kind == CriterionKind.UNSPECIFIED
        assert bound.blocking is False
        assert bound.weight == 0
        assert bound.evaluation_method == EvaluationMethod.UNSPECIFIED
        assert bound.provenance == CriterionProvenance.USER
        assert bound.target_id == target.target_id

    def test_blocking_implies_required(self) -> None:
        with pytest.raises(TargetCompositionError, match="required"):
            create_criterion("x", blocking=True, required=False)

    def test_negative_weight_rejected(self) -> None:
        with pytest.raises(TargetCompositionError, match="weight"):
            create_criterion("x", weight=-1)

    def test_invalid_derived_from_rejected(self) -> None:
        with pytest.raises(TargetCompositionError, match="derived_from"):
            create_criterion("x", derived_from="not-a-criterion")

    def test_mismatched_criterion_id_rejected(self) -> None:
        intent = _intent()
        wrong = create_criterion("some description", target_id="intent_other")
        with pytest.raises(TargetCompositionError, match="deterministic id"):
            create_target(intent, (wrong,))

    def test_duplicate_descriptions_rejected(self) -> None:
        with pytest.raises(TargetCompositionError, match="Duplicate criterion"):
            create_target(_intent(), ("tests pass", "tests pass"))


class TestKindsOntology:
    def test_vocabulary(self) -> None:
        assert CriterionKind.EVIDENCE.value == "evidence"
        assert CriterionKind.IDENTITY.value == "identity"
        assert CriterionKind.TEMPORAL.value == "temporal"
        assert CriterionKind.CONSISTENCY.value == "consistency"
        assert CriterionKind.COMPLETENESS.value == "completeness"
        assert CriterionKind.CONSTRAINT.value == "constraint"
        assert CriterionKind.UNSPECIFIED.value == "unspecified"

    def test_kinds_recorded(self) -> None:
        intent = _intent()
        descriptions = ("identity confirmed", "documents consistent")
        target_id = canonical_target_id(
            intent.intent_id, descriptions, schema_version=1
        )
        target = create_target(
            intent,
            (
                create_criterion(
                    "identity confirmed",
                    kind=CriterionKind.IDENTITY,
                    target_id=target_id,
                ),
                create_criterion(
                    "documents consistent",
                    kind=CriterionKind.CONSISTENCY,
                    target_id=target_id,
                ),
            ),
        )
        kinds = {criterion.kind for criterion in target.criteria}
        assert kinds == {CriterionKind.IDENTITY, CriterionKind.CONSISTENCY}


class TestComposition:
    def test_and_across_required(self) -> None:
        intent = _intent()
        target = create_target(
            intent,
            ("tests pass", "security approved"),
        )
        workspace = _workspace_with(target)
        # Only one satisfied: AND is unsatisfied.
        workspace = evaluate(
            workspace,
            target.target_id,
            (
                _evaluation(target.criteria[0].criterion_id, CriterionStatus.SATISFIED),
                _evaluation(target.criteria[1].criterion_id, CriterionStatus.UNSATISFIED),
            ),
        )
        assert workspace.targets[0].state == TargetState.PARTIAL
        # Both satisfied: AND resolves.
        workspace = evaluate(
            workspace,
            target.target_id,
            (
                _evaluation(target.criteria[0].criterion_id, CriterionStatus.SATISFIED),
                _evaluation(target.criteria[1].criterion_id, CriterionStatus.SATISFIED),
            ),
        )
        assert workspace.targets[0].state == TargetState.RESOLVED

    def test_or_within_alternative_group(self) -> None:
        intent = _intent()
        descriptions = (
            "tests pass",
            "manual review passed",
            "automated check passed",
        )
        target_id = canonical_target_id(
            intent.intent_id, descriptions, schema_version=1
        )
        target = create_target(
            intent,
            (
                create_criterion(
                    "tests pass",
                    target_id=target_id,
                ),
                create_criterion(
                    "manual review passed",
                    alternative_group="verification",
                    target_id=target_id,
                ),
                create_criterion(
                    "automated check passed",
                    alternative_group="verification",
                    target_id=target_id,
                ),
            ),
        )
        workspace = _workspace_with(target)
        # Only one member of the OR group satisfied: the group is satisfied.
        workspace = evaluate(
            workspace,
            target.target_id,
            (
                _evaluation(target.criteria[0].criterion_id, CriterionStatus.SATISFIED),
                _evaluation(target.criteria[1].criterion_id, CriterionStatus.SATISFIED),
                _evaluation(target.criteria[2].criterion_id, CriterionStatus.UNSATISFIED),
            ),
        )
        assert workspace.targets[0].state == TargetState.RESOLVED

    def test_or_group_unsatisfied_when_no_member(self) -> None:
        intent = _intent()
        descriptions = (
            "manual review passed",
            "automated check passed",
        )
        target_id = canonical_target_id(
            intent.intent_id, descriptions, schema_version=1
        )
        target = create_target(
            intent,
            (
                create_criterion(
                    "manual review passed",
                    alternative_group="verification",
                    target_id=target_id,
                ),
                create_criterion(
                    "automated check passed",
                    alternative_group="verification",
                    target_id=target_id,
                ),
            ),
        )
        workspace = _workspace_with(target)
        workspace = _evaluate_all(
            workspace, target, CriterionStatus.UNSATISFIED, CriterionStatus.UNSATISFIED
        )
        assert workspace.targets[0].state == TargetState.UNKNOWN


class TestBlocking:
    def test_blocking_prevents_resolution(self) -> None:
        intent = _intent()
        descriptions = ("legal approved", "tests pass")
        target_id = canonical_target_id(
            intent.intent_id, descriptions, schema_version=1
        )
        target = create_target(
            intent,
            (
                create_criterion(
                    "legal approved",
                    blocking=True,
                    target_id=target_id,
                ),
                create_criterion(
                    "tests pass",
                    target_id=target_id,
                ),
            ),
        )
        workspace = _workspace_with(target)
        # Everything satisfied except the blocking criterion: not resolved,
        # and the missing evidence forces acquisition before any reasoning.
        workspace = evaluate(
            workspace,
            target.target_id,
            (
                _evaluation(
                    target.criteria[0].criterion_id,
                    CriterionStatus.UNSATISFIED,
                    ("legal opinion",),
                ),
                _evaluation(target.criteria[1].criterion_id, CriterionStatus.SATISFIED),
            ),
        )
        evaluated = workspace.targets[0]
        assert evaluated.state == TargetState.PARTIAL
        assert evaluated.next_action == NextCognitiveAction.ACQUIRE_EVIDENCE

    def test_blocking_without_missing_evidence_escalates(self) -> None:
        intent = _intent()
        descriptions = ("legal approved", "tests pass")
        target_id = canonical_target_id(
            intent.intent_id, descriptions, schema_version=1
        )
        target = create_target(
            intent,
            (
                create_criterion(
                    "legal approved",
                    blocking=True,
                    target_id=target_id,
                ),
                create_criterion(
                    "tests pass",
                    target_id=target_id,
                ),
            ),
        )
        workspace = _workspace_with(target)
        workspace = evaluate(
            workspace,
            target.target_id,
            (
                _evaluation(target.criteria[0].criterion_id, CriterionStatus.UNSATISFIED),
                _evaluation(target.criteria[1].criterion_id, CriterionStatus.SATISFIED),
            ),
        )
        evaluated = workspace.targets[0]
        assert evaluated.state == TargetState.PARTIAL
        # Blocking forces escalation: nothing to acquire, so semantic
        # reasoning is invoked at the boundary.
        assert evaluated.next_action == NextCognitiveAction.INVOKE_SEMANTIC_REASONING

    def test_blocking_raises_pressure(self) -> None:
        intent = _intent()
        descriptions = ("tests pass", "legal approved")
        target_id = canonical_target_id(
            intent.intent_id, descriptions, schema_version=1
        )
        blocked = create_target(
            intent,
            (
                create_criterion(
                    "tests pass",
                    target_id=target_id,
                ),
                create_criterion(
                    "legal approved",
                    blocking=True,
                    target_id=target_id,
                ),
            ),
        )
        unblocked = create_target(
            create_intent("plain"),
            ("tests pass", "legal approved"),
        )
        blocked_ws = _workspace_with(blocked)
        unblocked_ws = _workspace_with(unblocked)
        blocked_ws = _evaluate_all(
            blocked_ws, blocked, CriterionStatus.SATISFIED, CriterionStatus.UNSATISFIED
        )
        unblocked_ws = _evaluate_all(
            unblocked_ws, unblocked, CriterionStatus.SATISFIED, CriterionStatus.UNSATISFIED
        )
        assert (
            pressure(blocked_ws.targets[0]) > pressure(unblocked_ws.targets[0])
        )


class TestWeightedPressure:
    def test_heavy_criterion_dominates(self) -> None:
        intent = _intent()
        descriptions = ("critical gate", "minor note")
        target_id = canonical_target_id(
            intent.intent_id, descriptions, schema_version=1
        )
        target = create_target(
            intent,
            (
                create_criterion(
                    "critical gate",
                    weight=8,
                    target_id=target_id,
                ),
                create_criterion(
                    "minor note",
                    weight=1,
                    target_id=target_id,
                ),
            ),
        )
        workspace = _workspace_with(target)
        workspace = _evaluate_all(
            workspace, target, CriterionStatus.UNSATISFIED, CriterionStatus.SATISFIED
        )
        # 8 of 9 weighted units unresolved: pressure is high and the policy
        # escalates at the deterministic boundary.
        evaluated = workspace.targets[0]
        assert pressure(evaluated) >= 7
        assert evaluated.next_action == NextCognitiveAction.INVOKE_SEMANTIC_REASONING


class TestDerivation:
    def test_derive_target_from_criterion(self) -> None:
        parent = create_target(_intent("resolve employment"), ("identity confirmed",))
        criterion = parent.criteria[0]
        child = derive_target(
            parent,
            "determine identity",
            ("name established", "records matched"),
            from_criterion_id=criterion.criterion_id,
        )
        assert child.target_id != parent.target_id
        for child_criterion in child.criteria:
            assert child_criterion.derived_from == criterion.criterion_id
            assert child_criterion.provenance == CriterionProvenance.DERIVED
            assert child_criterion.provenance_reference == (
                f"derived from {parent.target_id}:{criterion.criterion_id}"
            )

    def test_child_is_an_ordinary_target(self) -> None:
        parent = create_target(_intent(), ("identity uncertain",))
        criterion = parent.criteria[0]
        child = derive_target(
            parent,
            "determine identity",
            ("name established",),
            from_criterion_id=criterion.criterion_id,
        )
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, child)
        workspace = _evaluate_all(workspace, child, CriterionStatus.SATISFIED)
        assert workspace.targets[0].state == TargetState.RESOLVED

    def test_recursive_derivation(self) -> None:
        parent = create_target(_intent("launch"), ("identity uncertain",))
        first = parent.criteria[0]
        child = derive_target(
            parent,
            "determine identity",
            ("records matched",),
            from_criterion_id=first.criterion_id,
        )
        second = child.criteria[0]
        grandchild = derive_target(
            child,
            "locate records",
            ("archive found",),
            from_criterion_id=second.criterion_id,
        )
        assert grandchild.criteria[0].derived_from == second.criterion_id
        assert grandchild.criteria[0].provenance == CriterionProvenance.DERIVED

    def test_unknown_criterion_rejected(self) -> None:
        parent = create_target(_intent(), ("a", "b"))
        with pytest.raises(TargetCompositionError, match="not a criterion"):
            derive_target(
                parent,
                "child",
                ("c",),
                from_criterion_id="criterion_missing",
            )

    def test_deterministic_derivation(self) -> None:
        parent = create_target(_intent(), ("identity uncertain",))
        criterion = parent.criteria[0]
        first = derive_target(
            parent, "determine identity", ("name established",), from_criterion_id=criterion.criterion_id
        )
        second = derive_target(
            parent, "determine identity", ("name established",), from_criterion_id=criterion.criterion_id
        )
        assert first.target_id == second.target_id


class TestProvenance:
    def test_criterion_provenance_traceable(self) -> None:
        intent = _intent()
        descriptions = ("legal approved",)
        target_id = canonical_target_id(
            intent.intent_id, descriptions, schema_version=1
        )
        criterion = create_criterion(
            "legal approved",
            provenance=CriterionProvenance.TEMPLATE,
            provenance_reference="launch-template-v1",
            target_id=target_id,
        )
        target = create_target(intent, (criterion,))
        assert target.criteria[0].provenance == CriterionProvenance.TEMPLATE
        assert target.criteria[0].provenance_reference == "launch-template-v1"


class TestWakeAndValidation:
    def test_criteria_wake_targets(self) -> None:
        target = create_target(_intent(), ("tests pass",))
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        # First-class criteria are evaluated per criterion, waking the target.
        workspace = evaluate(
            workspace,
            target.target_id,
            (_evaluation(target.criteria[0].criterion_id, CriterionStatus.SATISFIED),),
        )
        assert workspace.targets[0].state == TargetState.RESOLVED

    def test_workspace_validates_criteria(self) -> None:
        target = create_target(_intent(), ("tests pass",))
        workspace = _workspace_with(target)
        result = validate_workspace(workspace)
        assert result["valid"] is True
        assert targets_in(workspace)
