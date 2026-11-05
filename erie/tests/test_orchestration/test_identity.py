"""Tests for orchestration identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.orchestration.exceptions import OrchestrationIdentityError
from erie.orchestration.identity import (
    ORCHESTRATION_PREFIX,
    canonical_orchestration_id,
    is_orchestration_id,
    is_runtime_id,
    is_session_id,
    is_workflow_id,
    normalize_runtime_id,
    orchestration_identity,
)
from erie.orchestration.models import OrchestrationIdentity


class TestIsOrchestrationId:
    def test_valid_prefix(self) -> None:
        assert is_orchestration_id("orchestration_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_orchestration_id("runtime_abc")
        assert not is_orchestration_id("workflow_abc")
        assert not is_orchestration_id("")
        assert not is_orchestration_id(None)


class TestIsRuntimeWorkflowSession:
    def test_runtime(self) -> None:
        assert is_runtime_id("runtime_1")
        assert not is_runtime_id("workflow_1")
        assert not is_runtime_id(None)

    def test_workflow(self) -> None:
        assert is_workflow_id("workflow_1")
        assert not is_workflow_id("runtime_1")
        assert not is_workflow_id(None)

    def test_session(self) -> None:
        assert is_session_id("session_1")
        assert not is_session_id("runtime_1")
        assert not is_session_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_runtime_id("  RUNTIME_ABC  ") == "runtime_abc"

    def test_empty(self) -> None:
        assert normalize_runtime_id(None) == ""
        assert normalize_runtime_id("") == ""


class TestCanonicalOrchestrationId:
    def test_deterministic(self) -> None:
        assert canonical_orchestration_id(
            "runtime_1", "workflow_1"
        ) == canonical_orchestration_id("runtime_1", "workflow_1")

    def test_different_runtimes_differ(self) -> None:
        assert canonical_orchestration_id(
            "runtime_aaa", "workflow_1"
        ) != canonical_orchestration_id("runtime_bbb", "workflow_1")

    def test_different_workflows_differ(self) -> None:
        assert canonical_orchestration_id(
            "runtime_1", "workflow_aaa"
        ) != canonical_orchestration_id("runtime_1", "workflow_bbb")

    def test_prefix(self) -> None:
        assert canonical_orchestration_id("runtime_1", "workflow_1").startswith(
            ORCHESTRATION_PREFIX
        )

    def test_rejects_empty_runtime(self) -> None:
        with pytest.raises(OrchestrationIdentityError, match="required"):
            canonical_orchestration_id("", "workflow_1")

    def test_rejects_empty_workflow(self) -> None:
        with pytest.raises(OrchestrationIdentityError, match="required"):
            canonical_orchestration_id("runtime_1", "")


class TestOrchestrationIdentity:
    def test_bundle_fields(self) -> None:
        identity = orchestration_identity("runtime_1", "workflow_1")
        assert isinstance(identity, OrchestrationIdentity)
        assert identity.runtime_id == "runtime_1"
        assert identity.workflow_id == "workflow_1"
        assert identity.orchestration_id == canonical_orchestration_id(
            "runtime_1", "workflow_1"
        )

    def test_reproducible(self) -> None:
        assert orchestration_identity(
            "runtime_1", "workflow_1"
        ) == orchestration_identity("runtime_1", "workflow_1")
