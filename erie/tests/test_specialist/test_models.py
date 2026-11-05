"""Tests for specialist models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.specialist.models import (
    Specialist,
    SpecialistAssignment,
    SpecialistAssignmentKind,
    SpecialistAvailability,
    SpecialistExpertise,
    SpecialistProfile,
    SpecialistSummary,
)


class TestSpecialistProfile:
    def test_members(self) -> None:
        assert SpecialistProfile.EVIDENCE_ANALYST.value == "evidence_analyst"
        assert SpecialistProfile.REASONING_SPECIALIST.value == "reasoning_specialist"
        assert len(SpecialistProfile) >= 8


class TestSpecialistExpertise:
    def test_construct(self) -> None:
        expertise = SpecialistExpertise(
            expertise_id="exp_1",
            capability_reference="capability_assessment",
        )
        assert expertise.capability_reference == "capability_assessment"

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="expertise_id is required"):
            SpecialistExpertise(expertise_id="", capability_reference="r1")

    def test_rejects_empty_capability_reference(self) -> None:
        with pytest.raises(ValueError, match="capability_reference is required"):
            SpecialistExpertise(expertise_id="e1", capability_reference="")

    def test_frozen(self) -> None:
        expertise = SpecialistExpertise(
            expertise_id="e1", capability_reference="r1"
        )
        with pytest.raises(AttributeError):
            expertise.capability_reference = "r2"  # type: ignore[misc]


class TestSpecialistAssignment:
    def test_construct(self) -> None:
        assignment = SpecialistAssignment(
            assignment_id="assign_1",
            kind=SpecialistAssignmentKind.OBJECTIVE,
            reference="objective_1",
        )
        assert assignment.kind == SpecialistAssignmentKind.OBJECTIVE

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            SpecialistAssignment(
                assignment_id="a1",
                kind="bogus",  # type: ignore[arg-type]
                reference="r1",
            )

    def test_frozen(self) -> None:
        assignment = SpecialistAssignment(
            assignment_id="a1",
            kind=SpecialistAssignmentKind.SESSION,
            reference="s1",
        )
        with pytest.raises(AttributeError):
            assignment.reference = "s2"  # type: ignore[misc]


class TestSpecialistSummary:
    def test_defaults(self) -> None:
        summary = SpecialistSummary()
        assert summary.availability == SpecialistAvailability.AVAILABLE
        assert summary.expertise_count == 0

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            SpecialistSummary(assignment_count=-1)

    def test_rejects_invalid_availability(self) -> None:
        with pytest.raises(ValueError, match="availability"):
            SpecialistSummary(availability="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        summary = SpecialistSummary()
        with pytest.raises(AttributeError):
            summary.expertise_count = 2  # type: ignore[misc]


class TestSpecialist:
    def test_construct(self) -> None:
        specialist = Specialist(
            specialist_id="specialist_abc",
            agent_id="agent_1",
            profile=SpecialistProfile.EVIDENCE_ANALYST,
        )
        assert specialist.availability == SpecialistAvailability.AVAILABLE
        assert specialist.assignments == ()

    def test_str(self) -> None:
        specialist = Specialist(
            specialist_id="specialist_abc",
            agent_id="agent_1",
            profile=SpecialistProfile.EVIDENCE_ANALYST,
        )
        assert str(specialist) == "specialist_abc"

    def test_frozen(self) -> None:
        specialist = Specialist(
            specialist_id="specialist_abc",
            agent_id="agent_1",
            profile=SpecialistProfile.EVIDENCE_ANALYST,
        )
        with pytest.raises(AttributeError):
            specialist.availability = SpecialistAvailability.BUSY  # type: ignore[misc]
