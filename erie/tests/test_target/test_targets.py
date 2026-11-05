"""Tests for ERIE Target-Centered Cognition — targets, criteria, state, pressure."""

from __future__ import annotations

from dataclasses import replace

import pytest

from erie.target import (
    ActiveTarget,
    CriterionEvaluation,
    CriterionStatus,
    IntentKind,
    NextCognitiveAction,
    TargetLifecycle,
    TargetState,
    abandon_target,
    add_target,
    canonical_criterion_id,
    canonical_intent_id,
    canonical_seed_id,
    canonical_target_id,
    canonical_workspace_id,
    create_intent,
    create_target,
    create_workspace,
    evaluate,
    is_criterion_id,
    is_intent_id,
    is_seed_id,
    is_target_id,
    is_workspace_id,
    next_action,
    pressure,
    seed_for_semantic_reasoning,
    targets_in,
    validate_workspace,
)
from erie.target.exceptions import TargetCompositionError
from erie.target.models import active_target_from_record, active_target_to_record


def _intent(description: str = "resolve alice's employer"):
    return create_intent(description)


def _target(intent=None, criteria=("employer identified", "evidence confirmed")):
    return create_target(intent or _intent(), criteria)


def _evaluation(criterion_id: str, status: CriterionStatus, missing=()):
    return CriterionEvaluation(
        criterion_id=criterion_id,
        status=status,
        missing_evidence=tuple(missing),
    )


def _satisfy(target: ActiveTarget, *statuses: CriterionStatus):
    evaluations = tuple(
        _evaluation(criterion.criterion_id, status)
        for criterion, status in zip(target.criteria, statuses)
    )
    workspace = create_workspace("case-42")
    workspace = add_target(workspace, target)
    return evaluate(workspace, target.target_id, evaluations)


class TestIdentity:
    def test_prefixes(self) -> None:
        assert is_intent_id(canonical_intent_id("find the employer", IntentKind.RESOLVE))
        assert is_criterion_id(
            canonical_criterion_id("target_1", "employer identified")
        )
        assert is_target_id(
            canonical_target_id(
                "intent_1", ("criterion_a", "criterion_b")
            )
        )
        assert is_workspace_id(canonical_workspace_id("case-42"))
        assert is_seed_id(
            canonical_seed_id("target_1", NextCognitiveAction.ASK)
        )

    def test_deterministic(self) -> None:
        assert create_intent("find employer").intent_id == create_intent(
            "find employer"
        ).intent_id

    def test_identical_targets_collapse(self) -> None:
        assert _target().target_id == _target().target_id
        different = _target(criteria=("employer identified",))
        assert _target().target_id != different.target_id

    def test_criteria_scoped_to_target(self) -> None:
        intent = _intent()
        target = create_target(intent, ("employer identified",))
        for criterion in target.criteria:
            assert criterion.target_id == target.target_id


class TestCreation:
    def test_intent(self) -> None:
        intent = _intent("find the employer")
        assert intent.kind == IntentKind.INVESTIGATE
        assert intent.intent_id.startswith("intent_")

    def test_target_starts_unknown(self) -> None:
        target = _target()
        assert target.state == TargetState.UNKNOWN
        assert target.lifecycle == TargetLifecycle.ACTIVE
        assert not target.was_resolved
        # A fresh target has unsatisfied criteria: derived pressure is high
        # and the honest next action is to ask.
        assert target.pressure >= 7
        assert target.next_action == NextCognitiveAction.ASK

    def test_requires_criteria(self) -> None:
        with pytest.raises(TargetCompositionError, match="criterion"):
            create_target(_intent(), ())

    def test_requires_intent(self) -> None:
        with pytest.raises(TargetCompositionError, match="intent"):
            create_target(None, ("criterion",))  # type: ignore[arg-type]


class TestStateDerivation:
    def test_all_satisfied_resolved(self) -> None:
        workspace = _satisfy(_target(), CriterionStatus.SATISFIED, CriterionStatus.SATISFIED)
        target = workspace.targets[0]
        assert target.state == TargetState.RESOLVED
        assert target.lifecycle == TargetLifecycle.SATISFIED
        assert target.next_action == NextCognitiveAction.RESOLVE
        assert target.was_resolved

    def test_partial(self) -> None:
        workspace = _satisfy(_target(), CriterionStatus.SATISFIED, CriterionStatus.UNSATISFIED)
        assert workspace.targets[0].state == TargetState.PARTIAL

    def test_unknown(self) -> None:
        workspace = _satisfy(_target(), CriterionStatus.UNSATISFIED, CriterionStatus.UNSATISFIED)
        assert workspace.targets[0].state == TargetState.UNKNOWN

    def test_ambiguous(self) -> None:
        workspace = _satisfy(_target(), CriterionStatus.AMBIGUOUS, CriterionStatus.SATISFIED)
        assert workspace.targets[0].state == TargetState.AMBIGUOUS

    def test_exhausted(self) -> None:
        workspace = _satisfy(_target(), CriterionStatus.EXHAUSTED, CriterionStatus.EXHAUSTED)
        assert workspace.targets[0].state == TargetState.EXHAUSTED
        assert workspace.targets[0].next_action == NextCognitiveAction.WAIT

    def test_reopened(self) -> None:
        target = _target()
        workspace = _satisfy(target, CriterionStatus.SATISFIED, CriterionStatus.SATISFIED)
        target_id = workspace.targets[0].target_id
        # New evidence contradicts: the resolved target reopens.
        workspace = evaluate(
            workspace,
            target_id,
            (
                _evaluation(
                    workspace.targets[0].criteria[0].criterion_id,
                    CriterionStatus.UNSATISFIED,
                    ("employment records",),
                ),
                _evaluation(
                    workspace.targets[0].criteria[1].criterion_id,
                    CriterionStatus.SATISFIED,
                ),
            ),
        )
        target = workspace.targets[0]
        assert target.state == TargetState.REOPENED
        assert target.pressure >= 4
        assert target.next_action == NextCognitiveAction.ACQUIRE_EVIDENCE

    def test_un_evaluated_criteria_are_unsatisfied(self) -> None:
        target = _target()
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        workspace = evaluate(
            workspace,
            target.target_id,
            (_evaluation(target.criteria[0].criterion_id, CriterionStatus.SATISFIED),),
        )
        assert workspace.targets[0].state == TargetState.PARTIAL


class TestPressure:
    def test_pressure_scales_with_unsatisfied(self) -> None:
        target = _target()
        none = _satisfy(target, CriterionStatus.UNSATISFIED, CriterionStatus.UNSATISFIED)
        partial = _satisfy(
            target, CriterionStatus.SATISFIED, CriterionStatus.UNSATISFIED
        )
        assert pressure(none.targets[0]) > pressure(partial.targets[0])

    def test_missing_evidence_bonus(self) -> None:
        target = _target(criteria=("a", "b", "c"))
        without = _satisfy(
            target, CriterionStatus.UNSATISFIED, CriterionStatus.UNSATISFIED, CriterionStatus.SATISFIED
        )
        with_missing = evaluate(
            without,
            without.targets[0].target_id,
            (
                _evaluation(
                    without.targets[0].criteria[0].criterion_id,
                    CriterionStatus.UNSATISFIED,
                    ("employment records",),
                ),
            ),
        )
        assert with_missing.targets[0].pressure > without.targets[0].pressure

    def test_bounds(self) -> None:
        target = _target()
        workspace = _satisfy(
            target, CriterionStatus.UNSATISFIED, CriterionStatus.UNSATISFIED
        )
        assert 0 <= workspace.targets[0].pressure <= 9

    def test_resolved_pressure_zero(self) -> None:
        workspace = _satisfy(_target(), CriterionStatus.SATISFIED, CriterionStatus.SATISFIED)
        assert workspace.targets[0].pressure == 0


class TestNextActionPolicy:
    def test_unknown_always_asks(self) -> None:
        target = _target()
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        # Nothing is known: the honest action is to ask for direction.
        assert workspace.targets[0].next_action == NextCognitiveAction.ASK

    def test_unknown_high_pressure_asks(self) -> None:
        target = _target()
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        workspace = evaluate(
            workspace,
            target.target_id,
            (
                _evaluation(
                    target.criteria[0].criterion_id,
                    CriterionStatus.UNSATISFIED,
                    ("records",),
                ),
                _evaluation(
                    target.criteria[1].criterion_id,
                    CriterionStatus.UNSATISFIED,
                    ("records",),
                ),
            ),
        )
        evaluated = workspace.targets[0]
        assert pressure(evaluated) >= 7
        assert evaluated.next_action == NextCognitiveAction.ASK

    def test_partial_high_pressure_invokes_semantic_reasoning(self) -> None:
        target = _target(criteria=("employer identified", "verified", "documented"))
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        workspace = evaluate(
            workspace,
            target.target_id,
            (
                _evaluation(
                    target.criteria[0].criterion_id,
                    CriterionStatus.SATISFIED,
                ),
                _evaluation(
                    target.criteria[1].criterion_id,
                    CriterionStatus.UNSATISFIED,
                ),
                _evaluation(
                    target.criteria[2].criterion_id,
                    CriterionStatus.UNSATISFIED,
                ),
            ),
        )
        evaluated = workspace.targets[0]
        assert evaluated.state == TargetState.PARTIAL
        assert evaluated.next_action == NextCognitiveAction.INVOKE_SEMANTIC_REASONING

    def test_partial_missing_evidence_acquires_first(self) -> None:
        target = _target(criteria=("employer identified", "verified", "documented"))
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        workspace = evaluate(
            workspace,
            target.target_id,
            (
                _evaluation(target.criteria[0].criterion_id, CriterionStatus.SATISFIED),
                _evaluation(
                    target.criteria[1].criterion_id,
                    CriterionStatus.UNSATISFIED,
                    ("documents",),
                ),
                _evaluation(target.criteria[2].criterion_id, CriterionStatus.UNSATISFIED),
            ),
        )
        evaluated = workspace.targets[0]
        # Missing evidence means acquire, never guess.
        assert evaluated.next_action == NextCognitiveAction.ACQUIRE_EVIDENCE

    def test_ambiguous_asks_at_medium_pressure(self) -> None:
        target = _target()
        workspace = _satisfy(target, CriterionStatus.AMBIGUOUS, CriterionStatus.SATISFIED)
        assert workspace.targets[0].next_action == NextCognitiveAction.ASK

    def test_exhausted_waits(self) -> None:
        target = _target()
        workspace = _satisfy(target, CriterionStatus.EXHAUSTED, CriterionStatus.EXHAUSTED)
        assert workspace.targets[0].next_action == NextCognitiveAction.WAIT

    def test_policy_deterministic(self) -> None:
        target = _target()
        workspace = _satisfy(target, CriterionStatus.SATISFIED, CriterionStatus.UNSATISFIED)
        evaluated = workspace.targets[0]
        assert next_action(evaluated) == next_action(evaluated)


class TestWorkspace:
    def test_add_deduplicates(self) -> None:
        workspace = create_workspace("case-42")
        target = _target()
        workspace = add_target(workspace, target)
        again = add_target(workspace, target)
        assert again is workspace
        assert workspace.summary.total_targets == 1

    def test_summary(self) -> None:
        workspace = create_workspace("case-42")
        target = _target()
        workspace = add_target(workspace, target)
        workspace = _satisfy(target, CriterionStatus.SATISFIED, CriterionStatus.SATISFIED)
        assert workspace.summary.total_targets == 1
        assert workspace.summary.satisfied_targets == 1
        assert workspace.summary.resolved_targets == 1

    def test_targets_in_filter(self) -> None:
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, _target(_intent("investigate acme")))
        workspace = add_target(
            workspace, _target(_intent("verify contract"), ("signed",))
        )
        assert len(targets_in(workspace)) == 2
        assert len(targets_in(workspace, state=TargetState.UNKNOWN)) == 2

    def test_abandon_and_archive(self) -> None:
        workspace = create_workspace("case-42")
        target = _target()
        workspace = add_target(workspace, target)
        workspace = abandon_target(workspace, target.target_id)
        assert workspace.targets[0].lifecycle == TargetLifecycle.ABANDONED
        assert abandon_target(workspace, target.target_id) is workspace
        with pytest.raises(TargetCompositionError, match="terminal"):
            evaluate(
                workspace,
                target.target_id,
                (_evaluation(target.criteria[0].criterion_id, CriterionStatus.SATISFIED),),
            )

    def test_validate_workspace(self) -> None:
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, _target())
        result = validate_workspace(workspace)
        assert result["valid"] is True


class TestPiggybackSeed:
    def test_seed_carries_complete_state(self) -> None:
        target = _target()
        workspace = _satisfy(
            target, CriterionStatus.SATISFIED, CriterionStatus.UNSATISFIED
        )
        evaluated = workspace.targets[0]
        seed = seed_for_semantic_reasoning(evaluated, "join the investigation")

        assert seed.target_id == evaluated.target_id
        assert seed.intent == evaluated.intent
        assert seed.criteria == evaluated.criteria
        assert seed.evaluations == evaluated.evaluations
        assert seed.state == evaluated.state
        assert seed.pressure == evaluated.pressure
        assert seed.requested_operation == evaluated.next_action
        assert seed.satisfied_criteria == (evaluated.criteria[0].criterion_id,)
        assert evaluated.criteria[1].criterion_id in seed.unsatisfied_criteria
        assert seed.description == "join the investigation"
        assert seed.seed_id == canonical_seed_id(
            evaluated.target_id, evaluated.next_action
        )

    def test_seed_deterministic(self) -> None:
        workspace = _satisfy(_target(), CriterionStatus.SATISFIED, CriterionStatus.UNSATISFIED)
        evaluated = workspace.targets[0]
        assert seed_for_semantic_reasoning(evaluated) == seed_for_semantic_reasoning(
            evaluated
        )


class TestEventDrivenCognition:
    def test_target_wakes_on_new_evidence(self) -> None:
        target = _target()
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        # Fresh and unknown: nothing is known yet, so the policy asks.
        assert workspace.targets[0].next_action == NextCognitiveAction.ASK

        # Evidence arrives: the target wakes, is evaluated, and advances.
        workspace = evaluate(
            workspace,
            target.target_id,
            (
                _evaluation(
                    target.criteria[0].criterion_id,
                    CriterionStatus.SATISFIED,
                    ("personnel record v4",),
                ),
            ),
        )
        evaluated = workspace.targets[0]
        assert evaluated.state == TargetState.PARTIAL
        assert evaluated.next_action in (
            NextCognitiveAction.CONTINUE,
            NextCognitiveAction.ACQUIRE_EVIDENCE,
        )

        # All evidence in: resolved — no background reasoning ever ran.
        workspace = evaluate(
            workspace,
            target.target_id,
            (
                _evaluation(
                    target.criteria[1].criterion_id,
                    CriterionStatus.SATISFIED,
                    ("offer letter",),
                ),
            ),
        )
        assert workspace.targets[0].state == TargetState.RESOLVED
        assert workspace.targets[0].lifecycle == TargetLifecycle.SATISFIED
        assert workspace.targets[0].next_action == NextCognitiveAction.RESOLVE

    def test_explicit_review(self) -> None:
        target = _target()
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        workspace = evaluate(workspace, target.target_id, ())
        assert workspace.targets[0].state == TargetState.UNKNOWN


class TestTargetMetadataIsolation:
    def test_record_conversion_detaches_nested_metadata(self) -> None:
        target = replace(
            _target(),
            metadata={"nested": {"tags": ["original"]}},
        )

        record = active_target_to_record(target)
        record["metadata"]["nested"]["tags"].append("record")
        assert target.metadata["nested"]["tags"] == ["original"]

        rebuilt = active_target_from_record(record)
        record["metadata"]["nested"]["tags"].append("caller")
        assert rebuilt.metadata["nested"]["tags"] == ["original", "record"]
