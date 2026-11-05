"""Tests for ERIE-004 — the cognitive scratch pad."""

from __future__ import annotations

import pytest

from erie.target import (
    CriterionEvaluation,
    CriterionStatus,
    NextCognitiveAction,
    ScratchEntryKind,
    ScratchEntryStatus,
    TargetState,
    add_target,
    canonical_scratch_entry_id,
    create_intent,
    create_target,
    create_workspace,
    evaluate,
    is_pad_id,
    is_scratch_entry_id,
    seed_for_semantic_reasoning,
    validate_workspace,
)
from erie.target.exceptions import TargetCompositionError
from erie.target.scratch import (
    active_entries,
    discard_entry,
    discard_pad,
    mark_evaluated,
    scratch_note,
    verify_entry,
)


def _target(description: str = "determine employer"):
    return create_target(create_intent(description), ("employer identified",))


def _satisfied(target):
    workspace = create_workspace("case-42")
    workspace = add_target(workspace, target)
    return evaluate(
        workspace,
        target.target_id,
        tuple(
            CriterionEvaluation(criterion_id=c.criterion_id, status=CriterionStatus.SATISFIED)
            for c in target.criteria
        ),
    ).targets[0]


class TestPadBasics:
    def test_every_target_owns_a_pad(self) -> None:
        target = _target()
        assert target.scratch_pad is not None
        assert is_pad_id(target.scratch_pad.pad_id)
        assert target.scratch_pad.target_id == target.target_id
        assert target.scratch_pad.entries == ()

    def test_pad_never_knowledge(self) -> None:
        target = _target()
        target = scratch_note(
            target, ScratchEntryKind.POSSIBLE_EXPLANATION, "Acme may be the employer"
        )
        # The note changes the pad, never the target's cognition state.
        assert target.state == TargetState.UNKNOWN
        assert target.scratch_pad.entries
        # And never touches criteria or evaluations.
        assert len(target.criteria) == 1
        assert target.evaluations == ()


class TestEntries:
    def test_kinds_vocabulary(self) -> None:
        assert ScratchEntryKind.OBSERVATION.value == "observation"
        assert ScratchEntryKind.POSSIBLE_EXPLANATION.value == "possible_explanation"
        assert ScratchEntryKind.CANDIDATE_PATH.value == "candidate_path"
        assert ScratchEntryKind.ELIMINATED_POSSIBILITY.value == "eliminated_possibility"
        assert ScratchEntryKind.WORKING_NOTE.value == "working_note"
        assert ScratchEntryKind.REMINDER.value == "reminder"
        assert ScratchEntryKind.INTERMEDIATE_DERIVATION.value == "intermediate_derivation"
        assert ScratchEntryKind.UNRESOLVED_CONTRADICTION.value == "unresolved_contradiction"
        assert ScratchEntryKind.BREADCRUMB.value == "breadcrumb"
        assert ScratchEntryKind.SEMANTIC_NOTE.value == "semantic_note"

    def test_note_added(self) -> None:
        target = _target()
        target = scratch_note(
            target,
            ScratchEntryKind.OBSERVATION,
            "HR record contradicts payroll",
            provenance="hr-vs-payroll",
        )
        entry = target.scratch_pad.entries[0]
        assert entry.kind == ScratchEntryKind.OBSERVATION
        assert entry.status == ScratchEntryStatus.CURRENT
        assert entry.provenance == "hr-vs-payroll"
        assert is_scratch_entry_id(entry.entry_id)

    def test_identical_observations_collapse(self) -> None:
        target = _target()
        target = scratch_note(
            target, ScratchEntryKind.OBSERVATION, "Acme ruled out"
        )
        again = scratch_note(target, ScratchEntryKind.OBSERVATION, "Acme ruled out")
        assert again is target
        assert len(target.scratch_pad.entries) == 1

    def test_distinct_kinds_do_not_collapse(self) -> None:
        target = _target()
        target = scratch_note(target, ScratchEntryKind.OBSERVATION, "Acme ruled out")
        target = scratch_note(
            target, ScratchEntryKind.ELIMINATED_POSSIBILITY, "Acme ruled out"
        )
        assert len(target.scratch_pad.entries) == 2

    def test_requires_content(self) -> None:
        with pytest.raises(TargetCompositionError, match="content"):
            scratch_note(_target(), ScratchEntryKind.WORKING_NOTE, "")

    def test_unknown_kind_rejected(self) -> None:
        with pytest.raises(TargetCompositionError, match="kind"):
            scratch_note(_target(), "bogus", "x")  # type: ignore[arg-type]


class TestLifecycle:
    def test_evaluate_then_discard(self) -> None:
        target = _target()
        target = scratch_note(target, ScratchEntryKind.CANDIDATE_PATH, "try path A")
        entry = target.scratch_pad.entries[0]
        target = mark_evaluated(target, entry.entry_id)
        assert target.scratch_pad.entries[0].status == ScratchEntryStatus.EVALUATED
        target = discard_entry(target, entry.entry_id)
        assert target.scratch_pad.entries[0].status == ScratchEntryStatus.DISCARDED
        assert active_entries(target) == ()

    def test_verify(self) -> None:
        target = _target()
        target = scratch_note(target, ScratchEntryKind.OBSERVATION, "record matches")
        entry = target.scratch_pad.entries[0]
        target = verify_entry(target, entry.entry_id)
        assert target.scratch_pad.entries[0].status == ScratchEntryStatus.VERIFIED
        assert active_entries(target) == ()

    def test_terminal_entries_immutable(self) -> None:
        target = _target()
        target = scratch_note(target, ScratchEntryKind.OBSERVATION, "x")
        entry = target.scratch_pad.entries[0]
        target = discard_entry(target, entry.entry_id)
        with pytest.raises(TargetCompositionError, match="terminal"):
            mark_evaluated(target, entry.entry_id)

    def test_active_entries_exclude_verified_and_discarded(self) -> None:
        target = _target()
        target = scratch_note(target, ScratchEntryKind.OBSERVATION, "keep me")
        keep = target.scratch_pad.entries[0]
        target = scratch_note(target, ScratchEntryKind.BREADCRUMB, "verified breadcrumb")
        done = target.scratch_pad.entries[1]
        target = verify_entry(target, done.entry_id)
        active = active_entries(target)
        assert [entry.entry_id for entry in active] == [keep.entry_id]

    def test_unknown_entry_rejected(self) -> None:
        with pytest.raises(TargetCompositionError, match="not found"):
            mark_evaluated(_target(), "scratch_missing")


class TestDiscardPad:
    def test_resolution_discards_pad(self) -> None:
        target = _target()
        target = scratch_note(target, ScratchEntryKind.OBSERVATION, "one")
        target = scratch_note(target, ScratchEntryKind.REMINDER, "two")
        target = _satisfied(target)  # target resolves
        assert target.state == TargetState.RESOLVED
        target = discard_pad(target)
        assert all(
            entry.status == ScratchEntryStatus.DISCARDED
            for entry in target.scratch_pad.entries
        )
        assert active_entries(target) == ()
        # The pad history survives for debugging; it is never memory.
        assert len(target.scratch_pad.entries) == 2

    def test_empty_pad_noop(self) -> None:
        target = _target()
        assert discard_pad(target) is target


class TestSeedIntegration:
    def test_pad_joins_the_piggyback_seed(self) -> None:
        target = _target()
        target = scratch_note(
            target, ScratchEntryKind.ELIMINATED_POSSIBILITY, "Acme ruled out"
        )
        target = scratch_note(
            target, ScratchEntryKind.UNRESOLVED_CONTRADICTION, "HR contradicts payroll"
        )
        seed = seed_for_semantic_reasoning(target, "join the investigation")
        assert seed.scratch_pad is not None
        assert seed.scratch_pad.target_id == target.target_id
        contents = {entry.content for entry in seed.scratch_pad.entries}
        assert "Acme ruled out" in contents
        assert "HR contradicts payroll" in contents

    def test_seed_never_starts_from_scratch(self) -> None:
        target = _target()
        target = scratch_note(target, ScratchEntryKind.BREADCRUMB, "chronology needed")
        seed = seed_for_semantic_reasoning(target)
        assert seed.scratch_pad is not None
        assert len(seed.scratch_pad.entries) == 1
        assert seed.target_id == target.target_id
        assert seed.requested_operation == target.next_action


class TestValidation:
    def test_workspace_validates_pads(self) -> None:
        target = _target()
        target = scratch_note(target, ScratchEntryKind.OBSERVATION, "note one")
        target = scratch_note(target, ScratchEntryKind.OBSERVATION, "note two")
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        result = validate_workspace(workspace)
        assert result["valid"] is True

    def test_entry_ids_are_canonical(self) -> None:
        target = _target()
        target = scratch_note(target, ScratchEntryKind.OBSERVATION, "canonical id")
        entry = target.scratch_pad.entries[0]
        assert entry.entry_id == canonical_scratch_entry_id(
            target.target_id, 0, ScratchEntryKind.OBSERVATION, "canonical id"
        )

    def test_re_add_after_discard_is_a_new_entry(self) -> None:
        target = _target()
        target = scratch_note(target, ScratchEntryKind.OBSERVATION, "reconsider me")
        entry = target.scratch_pad.entries[0]
        target = discard_entry(target, entry.entry_id)
        target = scratch_note(target, ScratchEntryKind.OBSERVATION, "reconsider me")
        assert len(target.scratch_pad.entries) == 2
        assert target.scratch_pad.entries[1].status == ScratchEntryStatus.CURRENT


class TestResolutionWorkflow:
    def test_investigation_lifecycle(self) -> None:
        target = _target()

        # Thinking: candidate paths and eliminations stay in the pad.
        target = scratch_note(
            target, ScratchEntryKind.CANDIDATE_PATH, "check employment records"
        )
        target = scratch_note(
            target, ScratchEntryKind.ELIMINATED_POSSIBILITY, "Globex ruled out"
        )
        target = scratch_note(
            target, ScratchEntryKind.UNRESOLVED_CONTRADICTION, "HR vs payroll"
        )
        assert len(active_entries(target)) == 3

        # The contradiction resolves through evidence.
        target = scratch_note(
            target, ScratchEntryKind.OBSERVATION, "payroll supersedes HR"
        )
        contradiction = target.scratch_pad.entries[2]
        resolution = target.scratch_pad.entries[3]
        target = discard_entry(target, contradiction.entry_id)
        target = verify_entry(target, resolution.entry_id)
        target = mark_evaluated(target, target.scratch_pad.entries[0].entry_id)
        target = mark_evaluated(target, target.scratch_pad.entries[1].entry_id)

        # The criterion is satisfied by the verified outcome — externally
        # validated before promotion: the pad never becomes knowledge.
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        workspace = evaluate(
            workspace,
            target.target_id,
            tuple(
                CriterionEvaluation(
                    criterion_id=c.criterion_id,
                    status=CriterionStatus.SATISFIED,
                    evidence_references=("payroll supersedes HR",),
                )
                for c in target.criteria
            ),
        )
        resolved = workspace.targets[0]
        assert resolved.state == TargetState.RESOLVED
        assert resolved.next_action == NextCognitiveAction.RESOLVE

        # Resolution discards the pad: the working thought is done.
        resolved = discard_pad(resolved)
        assert active_entries(resolved) == ()
