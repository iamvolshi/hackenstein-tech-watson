"""Tests for capability validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.capability import create_capability
from erie.capability.identity import canonical_capability_id
from erie.capability.models import (
    Capability,
    CapabilityConstraint,
    CapabilityConstraintKind,
    CapabilityDependency,
    CapabilityDependencyKind,
    CapabilityIdentity,
    CapabilityInput,
    CapabilityKind,
    CapabilityObjectKind,
    CapabilityOutput,
    CapabilitySummary,
)
from erie.capability.validation import (
    ValidationIssue,
    ValidationResult,
    validate_capability,
    validate_capability_constraint,
    validate_capability_dependency,
    validate_capability_identity,
    validate_capability_input,
    validate_capability_output,
    validate_capability_summary,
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
        identity = CapabilityIdentity(
            capability_id=canonical_capability_id("assessment"),
            capability_name="assessment",
        )
        assert validate_capability_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_capability_identity(None).valid

    def test_wrong_capability_id(self) -> None:
        identity = CapabilityIdentity(
            capability_id="capability_wrong",
            capability_name="assessment",
        )
        result = validate_capability_identity(identity)
        assert not result.valid
        assert any(i.code == "capability_id_mismatch" for i in result.issues)


class TestValidateInput:
    def test_valid(self) -> None:
        input_ = CapabilityInput(
            input_id="i1", kind=CapabilityObjectKind.INVESTIGATION
        )
        assert validate_capability_input(input_).valid

    def test_null(self) -> None:
        assert not validate_capability_input(None).valid

    def test_empty_id_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="input_id is required"):
            CapabilityInput(input_id="", kind=CapabilityObjectKind.EVIDENCE)


class TestValidateOutput:
    def test_valid(self) -> None:
        output = CapabilityOutput(output_id="o1", kind=CapabilityObjectKind.PLAN)
        assert validate_capability_output(output).valid

    def test_null(self) -> None:
        assert not validate_capability_output(None).valid


class TestValidateConstraint:
    def test_valid(self) -> None:
        constraint = CapabilityConstraint(
            constraint_id="c1", kind=CapabilityConstraintKind.EXPLAINABLE
        )
        assert validate_capability_constraint(constraint).valid

    def test_null(self) -> None:
        assert not validate_capability_constraint(None).valid


class TestValidateDependency:
    def test_valid(self) -> None:
        dependency = CapabilityDependency(
            dependency_id="d1",
            source_capability_id="a",
            target_capability_id="b",
            kind=CapabilityDependencyKind.CONSUMES,
        )
        assert validate_capability_dependency(dependency).valid

    def test_null(self) -> None:
        assert not validate_capability_dependency(None).valid


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = CapabilitySummary(
            capability_id="c1",
            input_count=2,
            output_count=1,
        )
        assert validate_capability_summary(summary).valid

    def test_negative_count_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            CapabilitySummary(constraint_count=-1)


class TestValidateCapability:
    def test_valid_created(self) -> None:
        capability = create_capability("assessment", CapabilityKind.ASSESSMENT)
        assert validate_capability(capability).valid

    def test_valid_with_components(self) -> None:
        capability = create_capability("assessment", CapabilityKind.ASSESSMENT)
        from erie.capability import add_input, add_output

        capability = add_input(
            capability,
            CapabilityInput(
                input_id="i1", kind=CapabilityObjectKind.INVESTIGATION
            ),
        )
        capability = add_output(
            capability,
            CapabilityOutput(output_id="o1", kind=CapabilityObjectKind.ASSESSMENT),
        )
        assert validate_capability(capability).valid

    def test_null(self) -> None:
        assert not validate_capability(None).valid

    def test_mismatched_capability_id(self) -> None:
        capability = Capability(
            capability_id="capability_wrong",
            capability_name="assessment",
            kind=CapabilityKind.ASSESSMENT,
        )
        result = validate_capability(capability)
        assert not result.valid
        assert any(i.code == "capability_id_mismatch" for i in result.issues)

    def test_duplicate_inputs(self) -> None:
        input_ = CapabilityInput(
            input_id="i1", kind=CapabilityObjectKind.EVIDENCE
        )
        capability = Capability(
            capability_id=canonical_capability_id("assessment"),
            capability_name="assessment",
            kind=CapabilityKind.ASSESSMENT,
            inputs=(input_, input_),
        )
        result = validate_capability(capability)
        assert not result.valid
        assert any(i.code == "duplicate_input_id" for i in result.issues)

    def test_dependency_source_mismatch(self) -> None:
        capability = create_capability("assessment", CapabilityKind.ASSESSMENT)
        capability = Capability(
            capability_id=capability.capability_id,
            capability_name=capability.capability_name,
            kind=capability.kind,
            inputs=capability.inputs,
            outputs=capability.outputs,
            constraints=capability.constraints,
            dependencies=(
                CapabilityDependency(
                    dependency_id="d1",
                    source_capability_id="capability_other",
                    target_capability_id="capability_b",
                    kind=CapabilityDependencyKind.REQUIRES,
                ),
            ),
            summary=capability.summary,
        )
        result = validate_capability(capability)
        assert not result.valid
        assert any(i.code == "dependency_source_mismatch" for i in result.issues)

    def test_self_dependency(self) -> None:
        capability = create_capability("assessment", CapabilityKind.ASSESSMENT)
        capability = Capability(
            capability_id=capability.capability_id,
            capability_name=capability.capability_name,
            kind=capability.kind,
            inputs=capability.inputs,
            outputs=capability.outputs,
            constraints=capability.constraints,
            dependencies=(
                CapabilityDependency(
                    dependency_id="d1",
                    source_capability_id=capability.capability_id,
                    target_capability_id=capability.capability_id,
                    kind=CapabilityDependencyKind.REQUIRES,
                ),
            ),
            summary=capability.summary,
        )
        result = validate_capability(capability)
        assert not result.valid
        assert any(i.code == "self_dependency" for i in result.issues)

    def test_summary_consistency(self) -> None:
        capability = create_capability("assessment", CapabilityKind.ASSESSMENT)
        capability = Capability(
            capability_id=capability.capability_id,
            capability_name=capability.capability_name,
            kind=capability.kind,
            inputs=capability.inputs,
            outputs=capability.outputs,
            constraints=capability.constraints,
            dependencies=capability.dependencies,
            summary=CapabilitySummary(),
        )
        result = validate_capability(capability)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)
