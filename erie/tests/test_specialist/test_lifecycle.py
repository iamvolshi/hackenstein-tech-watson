"""Tests for specialist lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.specialist import (
    add_expertise,
    assign,
    attach_agent,
    change_availability,
    create_identity,
    create_specialist,
    derive_summary,
    validate,
)
from erie.specialist.exceptions import (
    SpecialistCompositionError,
    SpecialistIdentityError,
)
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


def _specialist() -> Specialist:
    return create_specialist("agent_1", SpecialistProfile.EVIDENCE_ANALYST)


def _expertise(expertise_id: str = "exp_1") -> SpecialistExpertise:
    return SpecialistExpertise(
        expertise_id=expertise_id,
        capability_reference="capability_assessment",
    )


def _assignment(assignment_id: str = "assign_1") -> SpecialistAssignment:
    return SpecialistAssignment(
        assignment_id=assignment_id,
        kind=SpecialistAssignmentKind.OBJECTIVE,
        reference="objective_1",
    )


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity(
            "agent_1", SpecialistProfile.EVIDENCE_ANALYST
        ) == create_identity("agent_1", SpecialistProfile.EVIDENCE_ANALYST)

    def test_prefix(self) -> None:
        assert create_identity(
            "agent_1", SpecialistProfile.EVIDENCE_ANALYST
        ).startswith("specialist_")

    def test_rejects_empty_agent(self) -> None:
        with pytest.raises(SpecialistIdentityError, match="required"):
            create_identity("", SpecialistProfile.EVIDENCE_ANALYST)


class TestCreateSpecialist:
    def test_creates_specialist(self) -> None:
        specialist = _specialist()
        assert isinstance(specialist, Specialist)
        assert specialist.profile == SpecialistProfile.EVIDENCE_ANALYST
        assert specialist.availability == SpecialistAvailability.AVAILABLE

    def test_deterministic(self) -> None:
        s1 = create_specialist("agent_1", SpecialistProfile.EVIDENCE_ANALYST)
        s2 = create_specialist("agent_1", SpecialistProfile.EVIDENCE_ANALYST)
        assert s1.specialist_id == s2.specialist_id
        assert s1.summary == s2.summary

    def test_rejects_empty_agent(self) -> None:
        with pytest.raises(SpecialistCompositionError, match="agent id"):
            create_specialist("", SpecialistProfile.EVIDENCE_ANALYST)

    def test_rejects_invalid_profile(self) -> None:
        with pytest.raises(SpecialistCompositionError, match="Invalid profile"):
            create_specialist("agent_1", "bogus")  # type: ignore[arg-type]


class TestSchemaVersionRegression:
    def test_schema_version_two_validates(self) -> None:
        specialist = create_specialist(
            "agent_1", SpecialistProfile.EVIDENCE_ANALYST, schema_version=2
        )
        assert specialist.schema_version == 2
        assert validate(specialist).valid

    def test_schema_version_two_identity(self) -> None:
        v2 = create_specialist(
            "agent_1", SpecialistProfile.EVIDENCE_ANALYST, schema_version=2
        )
        assert v2.specialist_id == create_identity(
            "agent_1", SpecialistProfile.EVIDENCE_ANALYST, schema_version=2
        )

    def test_schema_version_changes_identity(self) -> None:
        v1 = create_specialist("agent_1", SpecialistProfile.EVIDENCE_ANALYST)
        v2 = create_specialist(
            "agent_1", SpecialistProfile.EVIDENCE_ANALYST, schema_version=2
        )
        assert v1.specialist_id != v2.specialist_id

    def test_schema_version_preserved_by_rebuilds(self) -> None:
        specialist = create_specialist(
            "agent_1", SpecialistProfile.EVIDENCE_ANALYST, schema_version=2
        )
        specialist = add_expertise(specialist, _expertise())
        updated = attach_agent(specialist, "agent_2")
        assert updated.schema_version == 2
        assert validate(updated).valid


class TestAttachAgent:
    def test_rebinds_agent(self) -> None:
        specialist = _specialist()
        updated = attach_agent(specialist, "agent_2")
        assert updated.agent_id == "agent_2"
        assert updated.specialist_id != specialist.specialist_id
        assert updated.specialist_id == create_identity(
            "agent_2", SpecialistProfile.EVIDENCE_ANALYST
        )

    def test_preserves_profile_and_expertise(self) -> None:
        specialist = add_expertise(_specialist(), _expertise())
        updated = attach_agent(specialist, "agent_2")
        assert updated.profile == SpecialistProfile.EVIDENCE_ANALYST
        assert len(updated.expertise) == 1

    def test_rejects_empty(self) -> None:
        with pytest.raises(SpecialistCompositionError, match="agent id"):
            attach_agent(_specialist(), "")


class TestAddExpertise:
    def test_adds_expertise(self) -> None:
        specialist = _specialist()
        updated = add_expertise(specialist, _expertise())
        assert len(updated.expertise) == 1
        assert updated.summary.expertise_count == 1

    def test_replaces_existing(self) -> None:
        specialist = _specialist()
        specialist = add_expertise(specialist, _expertise("exp_1"))
        updated = add_expertise(
            specialist,
            SpecialistExpertise(
                expertise_id="exp_1",
                capability_reference="capability_planning",
            ),
        )
        assert len(updated.expertise) == 1
        assert updated.expertise[0].capability_reference == "capability_planning"

    def test_immutable(self) -> None:
        specialist = _specialist()
        add_expertise(specialist, _expertise())
        assert len(specialist.expertise) == 0


class TestAssign:
    def test_assigns(self) -> None:
        specialist = _specialist()
        updated = assign(specialist, _assignment())
        assert len(updated.assignments) == 1
        assert updated.summary.assignment_count == 1

    def test_multiple_assignments(self) -> None:
        specialist = _specialist()
        specialist = assign(specialist, _assignment("assign_1"))
        updated = assign(specialist, _assignment("assign_2"))
        assert len(updated.assignments) == 2

    def test_immutable(self) -> None:
        specialist = _specialist()
        assign(specialist, _assignment())
        assert len(specialist.assignments) == 0


class TestChangeAvailability:
    def test_changes_availability(self) -> None:
        specialist = _specialist()
        updated = change_availability(specialist, SpecialistAvailability.RESERVED)
        assert updated.availability == SpecialistAvailability.RESERVED
        assert updated.summary.availability == SpecialistAvailability.RESERVED

    def test_available_while_assigned(self) -> None:
        specialist = assign(_specialist(), _assignment())
        updated = change_availability(specialist, SpecialistAvailability.AVAILABLE)
        assert updated.availability == SpecialistAvailability.AVAILABLE
        assert len(updated.assignments) == 1
        assert validate(updated).valid

    def test_rejects_invalid(self) -> None:
        with pytest.raises(SpecialistCompositionError, match="Invalid availability"):
            change_availability(_specialist(), "bogus")  # type: ignore[arg-type]


class TestDeriveSummary:
    def test_derives_summary(self) -> None:
        specialist = _specialist()
        specialist = add_expertise(specialist, _expertise())
        specialist = assign(specialist, _assignment())
        summary = derive_summary(specialist)
        assert isinstance(summary, SpecialistSummary)
        assert summary.profile == SpecialistProfile.EVIDENCE_ANALYST
        assert summary.expertise_count == 1
        assert summary.assignment_count == 1

    def test_rejects_none(self) -> None:
        with pytest.raises(SpecialistCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_specialist(self) -> None:
        assert validate(_specialist()).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        identity = SpecialistIdentity(
            specialist_id=create_identity(
                "agent_1", SpecialistProfile.EVIDENCE_ANALYST
            ),
            agent_id="agent_1",
            profile=SpecialistProfile.EVIDENCE_ANALYST,
        )
        assert validate(identity).valid

    def test_expertise(self) -> None:
        assert validate(_expertise()).valid

    def test_assignment(self) -> None:
        assert validate(_assignment()).valid
