"""Tests for the capability package — exports and integration."""

from __future__ import annotations

import erie.capability as capability_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(capability_pkg, "CapabilityIdentity")
        assert hasattr(capability_pkg, "canonical_capability_id")
        assert hasattr(capability_pkg, "capability_identity")
        assert hasattr(capability_pkg, "is_capability_id")
        assert hasattr(capability_pkg, "CAPABILITY_PREFIX")
        assert hasattr(capability_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(capability_pkg, "Capability")
        assert hasattr(capability_pkg, "CapabilityKind")
        assert hasattr(capability_pkg, "CapabilityObjectKind")
        assert hasattr(capability_pkg, "CapabilityInput")
        assert hasattr(capability_pkg, "CapabilityOutput")
        assert hasattr(capability_pkg, "CapabilityConstraint")
        assert hasattr(capability_pkg, "CapabilityConstraintKind")
        assert hasattr(capability_pkg, "CapabilityDependency")
        assert hasattr(capability_pkg, "CapabilityDependencyKind")
        assert hasattr(capability_pkg, "CapabilitySummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(capability_pkg, "create_capability")
        assert hasattr(capability_pkg, "create_identity")
        assert hasattr(capability_pkg, "add_input")
        assert hasattr(capability_pkg, "add_output")
        assert hasattr(capability_pkg, "add_dependency")
        assert hasattr(capability_pkg, "add_constraint")
        assert hasattr(capability_pkg, "derive_summary")
        assert hasattr(capability_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(capability_pkg, "ValidationIssue")
        assert hasattr(capability_pkg, "ValidationResult")
        assert hasattr(capability_pkg, "validate_capability")
        assert hasattr(capability_pkg, "validate_capability_input")
        assert hasattr(capability_pkg, "validate_capability_output")
        assert hasattr(capability_pkg, "validate_capability_dependency")

    def test_contract_exports(self) -> None:
        assert hasattr(capability_pkg, "CapabilityEngine")
        assert hasattr(capability_pkg, "CapabilityRepository")
        assert hasattr(capability_pkg, "CapabilityValidator")
        assert hasattr(capability_pkg, "CapabilityIdentityProvider")
        assert hasattr(capability_pkg, "create_capability_for_kind")
        assert hasattr(capability_pkg, "get_capability")
        assert hasattr(capability_pkg, "upsert_capability")

    def test_exception_exports(self) -> None:
        assert hasattr(capability_pkg, "CapabilityError")
        assert hasattr(capability_pkg, "CapabilityValidationError")
        assert hasattr(capability_pkg, "CapabilityIdentityError")
        assert hasattr(capability_pkg, "CapabilityCompositionError")
        assert hasattr(capability_pkg, "CapabilityNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.capability import (
            add_constraint,
            add_dependency,
            add_input,
            add_output,
            create_capability,
            derive_summary,
            validate,
        )
        from erie.capability.models import (
            CapabilityConstraint,
            CapabilityConstraintKind,
            CapabilityDependency,
            CapabilityDependencyKind,
            CapabilityInput,
            CapabilityKind,
            CapabilityObjectKind,
            CapabilityOutput,
        )

        # Describe the engine's semantic capabilities.
        investigation = create_capability(
            "investigation",
            CapabilityKind.INVESTIGATION,
            description="Compose engine domains into an immutable investigation.",
        )
        assessment = create_capability(
            "assessment",
            CapabilityKind.ASSESSMENT,
            description="Evaluate investigation quality across dimensions.",
        )
        planning = create_capability(
            "planning",
            CapabilityKind.PLANNING,
            description="Produce deterministic ordered plans.",
        )
        strategy = create_capability(
            "strategy",
            CapabilityKind.STRATEGY_SELECTION,
            description="Select a preferred plan deterministically.",
        )
        decision = create_capability(
            "decision",
            CapabilityKind.DECISION_RECORDING,
            description="Record every engine choice.",
        )

        # Assessment inputs/outputs/constraints.
        assessment = add_input(
            assessment,
            CapabilityInput(
                input_id="in_investigation",
                kind=CapabilityObjectKind.INVESTIGATION,
                description="The investigation to assess.",
            ),
        )
        assessment = add_output(
            assessment,
            CapabilityOutput(
                output_id="out_assessment",
                kind=CapabilityObjectKind.ASSESSMENT,
            ),
        )
        assessment = add_constraint(
            assessment,
            CapabilityConstraint(
                constraint_id="c_deterministic",
                kind=CapabilityConstraintKind.DETERMINISTIC,
            ),
        )

        # Semantic composition: planning requires investigation; strategy
        # consumes assessment; decision records what strategy selected.
        planning = add_dependency(
            planning,
            CapabilityDependency(
                dependency_id="plan_requires_inv",
                source_capability_id=planning.capability_id,
                target_capability_id=investigation.capability_id,
                kind=CapabilityDependencyKind.REQUIRES,
            ),
        )
        strategy = add_dependency(
            strategy,
            CapabilityDependency(
                dependency_id="strategy_consumes_assessment",
                source_capability_id=strategy.capability_id,
                target_capability_id=assessment.capability_id,
                kind=CapabilityDependencyKind.CONSUMES,
            ),
        )
        decision = add_dependency(
            decision,
            CapabilityDependency(
                dependency_id="decision_produces_for_strategy",
                source_capability_id=decision.capability_id,
                target_capability_id=strategy.capability_id,
                kind=CapabilityDependencyKind.PRODUCES_FOR,
            ),
        )

        # Everything validates and summaries are derived.
        assert validate(assessment).valid
        assert validate(planning).valid
        assert validate(strategy).valid
        assert validate(decision).valid
        assert derive_summary(assessment).input_count == 1
        assert derive_summary(assessment).output_count == 1
        assert derive_summary(strategy).dependency_count == 1
