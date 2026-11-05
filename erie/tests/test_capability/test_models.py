"""Tests for capability models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.capability.models import (
    Capability,
    CapabilityConstraint,
    CapabilityConstraintKind,
    CapabilityDependency,
    CapabilityDependencyKind,
    CapabilityInput,
    CapabilityKind,
    CapabilityObjectKind,
    CapabilityOutput,
    CapabilitySummary,
)


class TestCapabilityKind:
    def test_members(self) -> None:
        assert CapabilityKind.ASSESSMENT.value == "assessment"
        assert CapabilityKind.PLANNING.value == "planning"
        assert len(CapabilityKind) >= 19


class TestCapabilityInput:
    def test_construct(self) -> None:
        input_ = CapabilityInput(
            input_id="in_1",
            kind=CapabilityObjectKind.INVESTIGATION,
            required=True,
        )
        assert input_.kind == CapabilityObjectKind.INVESTIGATION
        assert input_.required is True

    def test_rejects_empty_input_id(self) -> None:
        with pytest.raises(ValueError, match="input_id is required"):
            CapabilityInput(input_id="", kind=CapabilityObjectKind.EVIDENCE)

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            CapabilityInput(input_id="i1", kind="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        input_ = CapabilityInput(input_id="i1", kind=CapabilityObjectKind.CLAIM)
        with pytest.raises(AttributeError):
            input_.kind = CapabilityObjectKind.EVIDENCE  # type: ignore[misc]


class TestCapabilityOutput:
    def test_construct(self) -> None:
        output = CapabilityOutput(
            output_id="out_1",
            kind=CapabilityObjectKind.ASSESSMENT,
        )
        assert output.kind == CapabilityObjectKind.ASSESSMENT

    def test_rejects_empty_output_id(self) -> None:
        with pytest.raises(ValueError, match="output_id is required"):
            CapabilityOutput(output_id="", kind=CapabilityObjectKind.PLAN)

    def test_frozen(self) -> None:
        output = CapabilityOutput(output_id="o1", kind=CapabilityObjectKind.PLAN)
        with pytest.raises(AttributeError):
            output.kind = CapabilityObjectKind.STRATEGY  # type: ignore[misc]


class TestCapabilityConstraint:
    def test_construct(self) -> None:
        constraint = CapabilityConstraint(
            constraint_id="c1",
            kind=CapabilityConstraintKind.DETERMINISTIC,
        )
        assert constraint.kind == CapabilityConstraintKind.DETERMINISTIC

    def test_rejects_empty_constraint_id(self) -> None:
        with pytest.raises(ValueError, match="constraint_id is required"):
            CapabilityConstraint(
                constraint_id="", kind=CapabilityConstraintKind.IMMUTABLE
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            CapabilityConstraint(
                constraint_id="c1", kind="bogus"  # type: ignore[arg-type]
            )

    def test_frozen(self) -> None:
        constraint = CapabilityConstraint(
            constraint_id="c1", kind=CapabilityConstraintKind.VALIDATED
        )
        with pytest.raises(AttributeError):
            constraint.kind = CapabilityConstraintKind.EXPLAINABLE  # type: ignore[misc]


class TestCapabilityDependency:
    def test_construct(self) -> None:
        dependency = CapabilityDependency(
            dependency_id="dep_1",
            source_capability_id="capability_a",
            target_capability_id="capability_b",
            kind=CapabilityDependencyKind.REQUIRES,
        )
        assert dependency.kind == CapabilityDependencyKind.REQUIRES

    def test_rejects_empty_source(self) -> None:
        with pytest.raises(ValueError, match="source_capability_id is required"):
            CapabilityDependency(
                dependency_id="d1",
                source_capability_id="",
                target_capability_id="b",
                kind=CapabilityDependencyKind.ENHANCES,
            )

    def test_frozen(self) -> None:
        dependency = CapabilityDependency(
            dependency_id="d1",
            source_capability_id="a",
            target_capability_id="b",
            kind=CapabilityDependencyKind.PRODUCES_FOR,
        )
        with pytest.raises(AttributeError):
            dependency.kind = CapabilityDependencyKind.CONSUMES  # type: ignore[misc]


class TestCapabilitySummary:
    def test_defaults(self) -> None:
        summary = CapabilitySummary()
        assert summary.input_count == 0
        assert summary.output_count == 0

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            CapabilitySummary(dependency_count=-1)

    def test_frozen(self) -> None:
        summary = CapabilitySummary()
        with pytest.raises(AttributeError):
            summary.input_count = 2  # type: ignore[misc]


class TestCapability:
    def test_construct(self) -> None:
        capability = Capability(
            capability_id="capability_abc",
            capability_name="assessment",
            kind=CapabilityKind.ASSESSMENT,
        )
        assert capability.inputs == ()
        assert capability.outputs == ()

    def test_str(self) -> None:
        capability = Capability(
            capability_id="capability_abc",
            capability_name="assessment",
            kind=CapabilityKind.ASSESSMENT,
        )
        assert str(capability) == "capability_abc"

    def test_frozen(self) -> None:
        capability = Capability(
            capability_id="capability_abc",
            capability_name="assessment",
            kind=CapabilityKind.ASSESSMENT,
        )
        with pytest.raises(AttributeError):
            capability.kind = CapabilityKind.PLANNING  # type: ignore[misc]
