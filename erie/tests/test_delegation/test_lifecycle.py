"""Tests for delegation lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.delegation import (
    accept,
    append_chain,
    complete,
    create_delegation,
    create_identity,
    decline,
    derive_summary,
    validate,
    withdraw,
)
from erie.delegation.exceptions import (
    DelegationCompositionError,
    DelegationIdentityError,
)
from erie.delegation.identity import delegation_identity
from erie.delegation.models import (
    Delegation,
    DelegationAssignment,
    DelegationAssignmentKind,
    DelegationChain,
    DelegationIdentity,
    DelegationPolicy,
    DelegationState,
    DelegationSummary,
)


def _delegation(
    source: str = "agent_1",
    target: str = "specialist_2",
    reference: str = "objective_1",
) -> Delegation:
    assignment = DelegationAssignment(
        assignment_id="assign_1",
        kind=DelegationAssignmentKind.OBJECTIVE,
        reference=reference,
    )
    return create_delegation(source, target, assignment)


def _assignment(reference: str = "objective_1") -> DelegationAssignment:
    return DelegationAssignment(
        assignment_id="assign_1",
        kind=DelegationAssignmentKind.OBJECTIVE,
        reference=reference,
    )


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity("agent_1", "specialist_2", "objective_1") == (
            create_identity("agent_1", "specialist_2", "objective_1")
        )

    def test_prefix(self) -> None:
        assert create_identity("agent_1", "specialist_2", "objective_1").startswith(
            "delegation_"
        )

    def test_rejects_empty_source(self) -> None:
        with pytest.raises(DelegationIdentityError, match="required"):
            create_identity("", "specialist_2", "objective_1")


class TestCreateDelegation:
    def test_creates_delegation(self) -> None:
        delegation = _delegation()
        assert isinstance(delegation, Delegation)
        assert delegation.state == DelegationState.CREATED
        assert delegation.policy == DelegationPolicy.ALLOWED
        assert delegation.chain is not None
        assert delegation.chain.origin == "agent_1"
        assert delegation.chain.current_owner == "specialist_2"

    def test_deterministic(self) -> None:
        d1 = _delegation()
        d2 = _delegation()
        assert d1.delegation_id == d2.delegation_id
        assert d1.summary == d2.summary

    def test_same_identity_for_same_responsibility(self) -> None:
        d1 = _delegation(reference="objective_1")
        d2 = _delegation(reference="objective_1")
        assert d1.delegation_id == d2.delegation_id

    def test_different_references_differ(self) -> None:
        d1 = _delegation(reference="objective_1")
        d2 = _delegation(reference="objective_2")
        assert d1.delegation_id != d2.delegation_id

    def test_rejects_invalid_source(self) -> None:
        with pytest.raises(DelegationCompositionError, match="Agent or Specialist"):
            create_delegation("objective_1", "specialist_2", _assignment())

    def test_rejects_invalid_target(self) -> None:
        with pytest.raises(DelegationCompositionError, match="Agent or Specialist"):
            create_delegation("agent_1", "objective_1", _assignment())

    def test_rejects_source_equals_target(self) -> None:
        with pytest.raises(DelegationCompositionError, match="same participant"):
            create_delegation("agent_1", "agent_1", _assignment())

    def test_rejects_invalid_policy(self) -> None:
        with pytest.raises(DelegationCompositionError, match="Invalid policy"):
            create_delegation(
                "agent_1",
                "specialist_2",
                _assignment(),
                policy="bogus",  # type: ignore[arg-type]
            )

    def test_rejects_none_assignment(self) -> None:
        with pytest.raises(DelegationCompositionError, match="assignment"):
            create_delegation(
                "agent_1", "specialist_2", None  # type: ignore[arg-type]
            )


class TestSchemaVersion:
    def test_v2_delegation_validates(self) -> None:
        delegation = create_delegation(
            "agent_1", "specialist_2", _assignment(), schema_version=2
        )
        assert delegation.schema_version == 2
        assert validate(delegation).valid

    def test_v2_identity_bundle_validates(self) -> None:
        identity = delegation_identity(
            "agent_1", "specialist_2", "objective_1", schema_version=2
        )
        assert identity.schema_version == 2
        assert validate(identity).valid

    def test_v2_append_chain_preserves_version(self) -> None:
        delegation = create_delegation(
            "agent_1", "specialist_2", _assignment(), schema_version=2
        )
        chained = append_chain(delegation, "agent_3")
        assert chained.schema_version == 2
        assert validate(chained).valid


class TestAccept:
    def test_accepts(self) -> None:
        delegation = _delegation()
        accepted = accept(delegation)
        assert accepted.state == DelegationState.ACCEPTED
        assert accepted.delegation_id == delegation.delegation_id

    def test_immutable(self) -> None:
        delegation = _delegation()
        accept(delegation)
        assert delegation.state == DelegationState.CREATED

    def test_rejects_from_terminal(self) -> None:
        delegation = complete(accept(_delegation()))
        with pytest.raises(DelegationCompositionError, match="terminal"):
            accept(delegation)


class TestDecline:
    def test_declines(self) -> None:
        delegation = _delegation()
        declined = decline(delegation)
        assert declined.state == DelegationState.DECLINED

    def test_declined_is_terminal(self) -> None:
        delegation = decline(_delegation())
        with pytest.raises(DelegationCompositionError, match="terminal"):
            accept(delegation)
        with pytest.raises(DelegationCompositionError, match="terminal"):
            complete(delegation)


class TestWithdraw:
    def test_withdraws(self) -> None:
        delegation = _delegation()
        withdrawn = withdraw(delegation)
        assert withdrawn.state == DelegationState.WITHDRAWN

    def test_withdraws_after_accept(self) -> None:
        delegation = accept(_delegation())
        withdrawn = withdraw(delegation)
        assert withdrawn.state == DelegationState.WITHDRAWN


class TestComplete:
    def test_completes_after_accept(self) -> None:
        delegation = _delegation()
        completed = complete(accept(delegation))
        assert completed.state == DelegationState.COMPLETED

    def test_rejects_without_accept(self) -> None:
        with pytest.raises(DelegationCompositionError, match="Cannot transition"):
            complete(_delegation())

    def test_completed_is_terminal(self) -> None:
        delegation = complete(accept(_delegation()))
        with pytest.raises(DelegationCompositionError, match="terminal"):
            withdraw(delegation)


class TestAppendChain:
    def test_appends_owner(self) -> None:
        delegation = _delegation()
        chained = append_chain(delegation, "agent_3")
        assert chained.source_id == "specialist_2"
        assert chained.target_id == "agent_3"
        assert chained.delegation_id != delegation.delegation_id
        assert chained.chain is not None
        assert chained.chain.origin == "agent_1"
        assert chained.chain.current_owner == "agent_3"
        assert chained.chain.previous_owners == ("specialist_2",)
        assert chained.state == DelegationState.CREATED
        assert validate(chained).valid

    def test_preserves_policy_and_assignment(self) -> None:
        assignment = _assignment("workflow_9")
        delegation = create_delegation(
            "agent_1",
            "specialist_2",
            assignment,
            policy=DelegationPolicy.REQUIRED_APPROVAL,
        )
        chained = append_chain(delegation, "agent_3")
        assert chained.policy == DelegationPolicy.REQUIRED_APPROVAL
        assert chained.assignment == assignment

    def test_summary_depth_and_count(self) -> None:
        delegation = _delegation()
        first = append_chain(delegation, "agent_3")
        assert first.summary.chain_depth == 3
        assert first.summary.delegation_count == 2
        second = append_chain(first, "specialist_4")
        assert second.summary.chain_depth == 4
        assert second.summary.delegation_count == 3
        assert second.chain is not None
        assert second.chain.previous_owners == ("specialist_2", "agent_3")

    def test_immutable(self) -> None:
        delegation = _delegation()
        append_chain(delegation, "agent_3")
        assert delegation.target_id == "specialist_2"
        assert delegation.chain is not None
        assert delegation.chain.previous_owners == ()

    def test_rejects_current_owner(self) -> None:
        with pytest.raises(DelegationCompositionError, match="current owner"):
            append_chain(_delegation(), "specialist_2")

    def test_rejects_invalid_owner(self) -> None:
        with pytest.raises(DelegationCompositionError, match="Agent or Specialist"):
            append_chain(_delegation(), "objective_1")

    def test_rejects_terminal(self) -> None:
        delegation = complete(accept(_delegation()))
        with pytest.raises(DelegationCompositionError, match="terminal"):
            append_chain(delegation, "agent_3")


class TestDeriveSummary:
    def test_derives_summary(self) -> None:
        delegation = _delegation()
        summary = derive_summary(delegation)
        assert isinstance(summary, DelegationSummary)
        assert summary.source_id == "agent_1"
        assert summary.target_id == "specialist_2"
        assert summary.current_owner == "specialist_2"
        assert summary.chain_depth == 2
        assert summary.delegation_count == 1
        assert summary.assignment_state == DelegationState.CREATED

    def test_rejects_none(self) -> None:
        with pytest.raises(DelegationCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_delegation(self) -> None:
        assert validate(_delegation()).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        identity = DelegationIdentity(
            delegation_id=create_identity("agent_1", "specialist_2", "objective_1"),
            source_id="agent_1",
            target_id="specialist_2",
            assignment_reference="objective_1",
        )
        assert validate(identity).valid

    def test_assignment(self) -> None:
        assert validate(_assignment()).valid

    def test_chain(self) -> None:
        chain = DelegationChain(origin="agent_1", current_owner="specialist_2")
        assert validate(chain).valid
