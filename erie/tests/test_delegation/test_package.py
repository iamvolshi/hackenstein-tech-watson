"""Tests for the delegation package — exports and integration."""

from __future__ import annotations

import erie.delegation as delegation_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(delegation_pkg, "DelegationIdentity")
        assert hasattr(delegation_pkg, "canonical_delegation_id")
        assert hasattr(delegation_pkg, "delegation_identity")
        assert hasattr(delegation_pkg, "is_delegation_id")
        assert hasattr(delegation_pkg, "is_participant_id")
        assert hasattr(delegation_pkg, "DELEGATION_PREFIX")
        assert hasattr(delegation_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(delegation_pkg, "Delegation")
        assert hasattr(delegation_pkg, "DelegationAssignment")
        assert hasattr(delegation_pkg, "DelegationAssignmentKind")
        assert hasattr(delegation_pkg, "DelegationChain")
        assert hasattr(delegation_pkg, "DelegationPolicy")
        assert hasattr(delegation_pkg, "DelegationState")
        assert hasattr(delegation_pkg, "DelegationSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(delegation_pkg, "create_delegation")
        assert hasattr(delegation_pkg, "create_identity")
        assert hasattr(delegation_pkg, "accept")
        assert hasattr(delegation_pkg, "decline")
        assert hasattr(delegation_pkg, "withdraw")
        assert hasattr(delegation_pkg, "complete")
        assert hasattr(delegation_pkg, "append_chain")
        assert hasattr(delegation_pkg, "derive_summary")
        assert hasattr(delegation_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(delegation_pkg, "ValidationIssue")
        assert hasattr(delegation_pkg, "ValidationResult")
        assert hasattr(delegation_pkg, "validate_delegation")
        assert hasattr(delegation_pkg, "validate_delegation_chain")
        assert hasattr(delegation_pkg, "validate_delegation_policy")
        assert hasattr(delegation_pkg, "validate_delegation_state")

    def test_contract_exports(self) -> None:
        assert hasattr(delegation_pkg, "DelegationRegistry")
        assert hasattr(delegation_pkg, "DelegationRepository")
        assert hasattr(delegation_pkg, "DelegationValidator")
        assert hasattr(delegation_pkg, "DelegationIdentityProvider")
        assert hasattr(delegation_pkg, "create_delegation_between")
        assert hasattr(delegation_pkg, "get_delegation")
        assert hasattr(delegation_pkg, "upsert_delegation")

    def test_exception_exports(self) -> None:
        assert hasattr(delegation_pkg, "DelegationError")
        assert hasattr(delegation_pkg, "DelegationValidationError")
        assert hasattr(delegation_pkg, "DelegationIdentityError")
        assert hasattr(delegation_pkg, "DelegationCompositionError")
        assert hasattr(delegation_pkg, "DelegationNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.agent import AgentRole, create_agent
        from erie.delegation import (
            accept,
            append_chain,
            complete,
            create_delegation,
            derive_summary,
            validate,
        )
        from erie.delegation.models import (
            DelegationAssignment,
            DelegationAssignmentKind,
            DelegationPolicy,
            DelegationState,
        )
        from erie.specialist import SpecialistProfile, create_specialist

        # Runtime participants the delegation will reference.
        assigner = create_agent("coordinator", AgentRole.COORDINATOR)
        receiver = create_specialist("assessor", SpecialistProfile.ASSESSMENT_SPECIALIST)

        assignment = DelegationAssignment(
            assignment_id="delegate_objective_1",
            kind=DelegationAssignmentKind.OBJECTIVE,
            reference="objective_1",
        )

        delegation = create_delegation(
            assigner.agent_id,
            receiver.specialist_id,
            assignment,
            policy=DelegationPolicy.REQUIRED_APPROVAL,
        )
        assert delegation.source_id == assigner.agent_id
        assert delegation.target_id == receiver.specialist_id
        assert delegation.state == DelegationState.CREATED
        assert validate(delegation).valid

        # Responsibility is accepted, completed, then chained onward.
        accepted = accept(delegation)
        assert accepted.state == DelegationState.ACCEPTED
        completed = complete(accepted)
        assert completed.state == DelegationState.COMPLETED

        summary = derive_summary(delegation)
        assert summary.current_owner == receiver.specialist_id
        assert summary.chain_depth == 2
        assert summary.delegation_count == 1

        chained = append_chain(delegation, assigner.agent_id)
        assert chained.source_id == receiver.specialist_id
        assert chained.target_id == assigner.agent_id
        assert chained.summary.delegation_count == 2
        assert validate(chained).valid

        # Delegation assigns responsibility only — the participants are
        # untouched and never invoked.
        assert assigner.state.value == "created"
        assert receiver.agent_id == "assessor"
