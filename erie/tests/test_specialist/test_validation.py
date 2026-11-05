"""Tests for specialist validation — invariants."""

from __future__ import annotations

import pytest

from erie.specialist import create_specialist
from erie.specialist.identity import canonical_specialist_id
from erie.specialist.models import (
    Specialist,
    SpecialistAssignment,
    SpecialistAssignmentKind,
    SpecialistAvailability,
    SpecialistExpertise,
    SpecialistIdentity,
    SpecialistProfile,
    SpecialistSummary,
)
from erie.specialist.validation import (
    ValidationIssue,
    ValidationResult,
    validate_specialist,
    validate_specialist_assignment,
    validate_specialist_expertise,
    validate_specialist_identity,
    validate_specialist_summary,
)


def _expertise(expertise_id: str = "exp_1") -> SpecialistExpertise:
    return SpecialistExpertise(
        expertise_id=expertise_id,
        capability_reference="capability_assessment",
    )


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)

    def test_fail(self) -> None:
        result = ValidationResult.fail(ValidationIssue(code="x", message="y"))
        assert not result.valid
        assert not bool(result)


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = SpecialistIdentity(
            specialist_id=canonical_specialist_id(
                "agent_1", SpecialistProfile.EVIDENCE_ANALYST
            ),
            agent_id="agent_1",
            profile=SpecialistProfile.EVIDENCE_ANALYST,
        )
        assert validate_specialist_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_specialist_identity(None).valid

    def test_wrong_specialist_id(self) -> None:
        identity = SpecialistIdentity(
            specialist_id="specialist_wrong",
            agent_id="agent_1",
            profile=SpecialistProfile.EVIDENCE_ANALYST,
        )
        result = validate_specialist_identity(identity)
        assert not result.valid
        assert any(i.code == "specialist_id_mismatch" for i in result.issues)


class TestValidateExpertise:
    def test_valid(self) -> None:
        assert validate_specialist_expertise(_expertise()).valid

    def test_null(self) -> None:
        assert not validate_specialist_expertise(None).valid

    def test_empty_capability_reference_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="capability_reference is required"):
            SpecialistExpertise(expertise_id="e1", capability_reference="")


class TestValidateAssignment:
    def test_valid(self) -> None:
        assignment = SpecialistAssignment(
            assignment_id="a1",
            kind=SpecialistAssignmentKind.WORKFLOW,
            reference="workflow_1",
        )
        assert validate_specialist_assignment(assignment).valid

    def test_null(self) -> None:
        assert not validate_specialist_assignment(None).valid


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = SpecialistSummary(
            specialist_id="s1",
            profile=SpecialistProfile.REASONING_SPECIALIST,
            expertise_count=2,
            availability=SpecialistAvailability.BUSY,
        )
        assert validate_specialist_summary(summary).valid

    def test_negative_count_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            SpecialistSummary(expertise_count=-1)


class TestValidateSpecialist:
    def test_valid_created(self) -> None:
        specialist = create_specialist("agent_1", SpecialistProfile.EVIDENCE_ANALYST)
        assert validate_specialist(specialist).valid

    def test_valid_with_expertise(self) -> None:
        specialist = create_specialist("agent_1", SpecialistProfile.EVIDENCE_ANALYST)
        from erie.specialist import add_expertise

        specialist = add_expertise(specialist, _expertise())
        assert validate_specialist(specialist).valid

    def test_null(self) -> None:
        assert not validate_specialist(None).valid

    def test_mismatched_specialist_id(self) -> None:
        specialist = Specialist(
            specialist_id="specialist_wrong",
            agent_id="agent_1",
            profile=SpecialistProfile.EVIDENCE_ANALYST,
        )
        result = validate_specialist(specialist)
        assert not result.valid
        assert any(i.code == "specialist_id_mismatch" for i in result.issues)

    def test_invalid_profile_returns_validation_result(self) -> None:
        specialist = Specialist(
            specialist_id="specialist_wrong",
            agent_id="agent_1",
            profile="bogus",  # type: ignore[arg-type]
        )
        result = validate_specialist(specialist)
        assert not result.valid
        assert any(i.code == "invalid_profile" for i in result.issues)

    def test_missing_agent(self) -> None:
        specialist = Specialist(
            specialist_id=canonical_specialist_id(
                "agent_1", SpecialistProfile.EVIDENCE_ANALYST
            ),
            agent_id="",
            profile=SpecialistProfile.EVIDENCE_ANALYST,
        )
        result = validate_specialist(specialist)
        assert not result.valid
        assert any(i.code == "missing_agent" for i in result.issues)

    def test_duplicate_expertise(self) -> None:
        expertise = _expertise()
        specialist = Specialist(
            specialist_id=canonical_specialist_id(
                "agent_1", SpecialistProfile.EVIDENCE_ANALYST
            ),
            agent_id="agent_1",
            profile=SpecialistProfile.EVIDENCE_ANALYST,
            expertise=(expertise, expertise),
        )
        result = validate_specialist(specialist)
        assert not result.valid
        assert any(i.code == "duplicate_expertise_id" for i in result.issues)

    def test_duplicate_assignments(self) -> None:
        assignment = SpecialistAssignment(
            assignment_id="a1",
            kind=SpecialistAssignmentKind.OBJECTIVE,
            reference="objective_1",
        )
        specialist = Specialist(
            specialist_id=canonical_specialist_id(
                "agent_1", SpecialistProfile.EVIDENCE_ANALYST
            ),
            agent_id="agent_1",
            profile=SpecialistProfile.EVIDENCE_ANALYST,
            assignments=(assignment, assignment),
        )
        result = validate_specialist(specialist)
        assert not result.valid
        assert any(i.code == "duplicate_assignment_id" for i in result.issues)

    def test_summary_consistency(self) -> None:
        specialist = create_specialist("agent_1", SpecialistProfile.EVIDENCE_ANALYST)
        specialist = Specialist(
            specialist_id=specialist.specialist_id,
            agent_id=specialist.agent_id,
            profile=specialist.profile,
            availability=specialist.availability,
            expertise=specialist.expertise,
            assignments=specialist.assignments,
            summary=SpecialistSummary(),
        )
        result = validate_specialist(specialist)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)
