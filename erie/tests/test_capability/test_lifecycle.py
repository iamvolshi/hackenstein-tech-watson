"""Tests for capability lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.capability import (
    add_constraint,
    add_dependency,
    add_input,
    add_output,
    create_capability,
    create_identity,
    derive_summary,
    validate,
)
from erie.capability.exceptions import (
    CapabilityCompositionError,
    CapabilityIdentityError,
)
from erie.capability.identity import capability_identity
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


def _capability() -> Capability:
    return create_capability("assessment", CapabilityKind.ASSESSMENT)


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity("assessment") == create_identity("assessment")

    def test_prefix(self) -> None:
        assert create_identity("assessment").startswith("capability_")

    def test_rejects_empty(self) -> None:
        with pytest.raises(CapabilityIdentityError, match="required"):
            create_identity("")


class TestCreateCapability:
    def test_creates_capability(self) -> None:
        capability = _capability()
        assert isinstance(capability, Capability)
        assert capability.kind == CapabilityKind.ASSESSMENT

    def test_deterministic(self) -> None:
        c1 = create_capability("assessment", CapabilityKind.ASSESSMENT)
        c2 = create_capability("assessment", CapabilityKind.ASSESSMENT)
        assert c1.capability_id == c2.capability_id
        assert c1.summary == c2.summary

    def test_rejects_empty_name(self) -> None:
        with pytest.raises(CapabilityCompositionError, match="name is required"):
            create_capability("", CapabilityKind.ASSESSMENT)

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(CapabilityCompositionError, match="Invalid capability kind"):
            create_capability("assessment", "bogus")  # type: ignore[arg-type]


class TestSchemaVersion:
    def test_v2_capability_validates(self) -> None:
        capability = create_capability(
            "assessment", CapabilityKind.ASSESSMENT, schema_version=2
        )
        assert capability.schema_version == 2
        assert validate(capability).valid

    def test_v2_identity_bundle_validates(self) -> None:
        identity = capability_identity("assessment", schema_version=2)
        assert identity.schema_version == 2
        assert validate(identity).valid


class TestAddInput:
    def test_adds_input(self) -> None:
        capability = _capability()
        updated = add_input(
            capability,
            CapabilityInput(
                input_id="i1", kind=CapabilityObjectKind.INVESTIGATION
            ),
        )
        assert len(updated.inputs) == 1
        assert updated.summary.input_count == 1

    def test_replaces_existing(self) -> None:
        capability = _capability()
        capability = add_input(
            capability,
            CapabilityInput(
                input_id="i1", kind=CapabilityObjectKind.INVESTIGATION
            ),
        )
        updated = add_input(
            capability,
            CapabilityInput(
                input_id="i1", kind=CapabilityObjectKind.REASONING, required=False
            ),
        )
        assert len(updated.inputs) == 1
        assert updated.inputs[0].kind == CapabilityObjectKind.REASONING

    def test_immutable(self) -> None:
        capability = _capability()
        add_input(
            capability,
            CapabilityInput(input_id="i1", kind=CapabilityObjectKind.EVIDENCE),
        )
        assert len(capability.inputs) == 0


class TestAddOutput:
    def test_adds_output(self) -> None:
        capability = _capability()
        updated = add_output(
            capability,
            CapabilityOutput(output_id="o1", kind=CapabilityObjectKind.ASSESSMENT),
        )
        assert len(updated.outputs) == 1
        assert updated.summary.output_count == 1

    def test_replaces_existing(self) -> None:
        capability = _capability()
        capability = add_output(
            capability,
            CapabilityOutput(output_id="o1", kind=CapabilityObjectKind.ASSESSMENT),
        )
        updated = add_output(
            capability,
            CapabilityOutput(output_id="o1", kind=CapabilityObjectKind.PLAN),
        )
        assert len(updated.outputs) == 1
        assert updated.outputs[0].kind == CapabilityObjectKind.PLAN


class TestAddConstraint:
    def test_adds_constraint(self) -> None:
        capability = _capability()
        updated = add_constraint(
            capability,
            CapabilityConstraint(
                constraint_id="c1", kind=CapabilityConstraintKind.DETERMINISTIC
            ),
        )
        assert len(updated.constraints) == 1
        assert updated.summary.constraint_count == 1

    def test_replaces_existing(self) -> None:
        capability = _capability()
        capability = add_constraint(
            capability,
            CapabilityConstraint(
                constraint_id="c1", kind=CapabilityConstraintKind.DETERMINISTIC
            ),
        )
        updated = add_constraint(
            capability,
            CapabilityConstraint(
                constraint_id="c1", kind=CapabilityConstraintKind.EXPLAINABLE
            ),
        )
        assert len(updated.constraints) == 1
        assert updated.constraints[0].kind == CapabilityConstraintKind.EXPLAINABLE


class TestAddDependency:
    def test_adds_dependency(self) -> None:
        capability = _capability()
        reasoning = create_capability("reasoning", CapabilityKind.REASONING)
        updated = add_dependency(
            capability,
            CapabilityDependency(
                dependency_id="dep_1",
                source_capability_id=capability.capability_id,
                target_capability_id=reasoning.capability_id,
                kind=CapabilityDependencyKind.CONSUMES,
            ),
        )
        assert len(updated.dependencies) == 1
        assert updated.summary.dependency_count == 1

    def test_rejects_wrong_source(self) -> None:
        capability = _capability()
        with pytest.raises(CapabilityCompositionError, match="source"):
            add_dependency(
                capability,
                CapabilityDependency(
                    dependency_id="dep_1",
                    source_capability_id="capability_other",
                    target_capability_id="capability_b",
                    kind=CapabilityDependencyKind.REQUIRES,
                ),
            )

    def test_rejects_self_dependency(self) -> None:
        capability = _capability()
        with pytest.raises(CapabilityCompositionError, match="depend on itself"):
            add_dependency(
                capability,
                CapabilityDependency(
                    dependency_id="dep_1",
                    source_capability_id=capability.capability_id,
                    target_capability_id=capability.capability_id,
                    kind=CapabilityDependencyKind.REQUIRES,
                ),
            )

    def test_immutable(self) -> None:
        capability = _capability()
        reasoning = create_capability("reasoning", CapabilityKind.REASONING)
        add_dependency(
            capability,
            CapabilityDependency(
                dependency_id="dep_1",
                source_capability_id=capability.capability_id,
                target_capability_id=reasoning.capability_id,
                kind=CapabilityDependencyKind.REQUIRES,
            ),
        )
        assert len(capability.dependencies) == 0


class TestDeriveSummary:
    def test_derives_counts(self) -> None:
        capability = _capability()
        capability = add_input(
            capability,
            CapabilityInput(input_id="i1", kind=CapabilityObjectKind.INVESTIGATION),
        )
        capability = add_output(
            capability,
            CapabilityOutput(output_id="o1", kind=CapabilityObjectKind.ASSESSMENT),
        )
        capability = add_constraint(
            capability,
            CapabilityConstraint(
                constraint_id="c1", kind=CapabilityConstraintKind.DETERMINISTIC
            ),
        )
        summary = derive_summary(capability)
        assert isinstance(summary, CapabilitySummary)
        assert summary.input_count == 1
        assert summary.output_count == 1
        assert summary.constraint_count == 1

    def test_rejects_none(self) -> None:
        with pytest.raises(CapabilityCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_capability(self) -> None:
        assert validate(_capability()).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        identity = CapabilityIdentity(
            capability_id=create_identity("assessment"),
            capability_name="assessment",
        )
        assert validate(identity).valid

    def test_input(self) -> None:
        capability = add_input(
            _capability(),
            CapabilityInput(input_id="i1", kind=CapabilityObjectKind.EVIDENCE),
        )
        assert validate(capability.inputs[0]).valid
