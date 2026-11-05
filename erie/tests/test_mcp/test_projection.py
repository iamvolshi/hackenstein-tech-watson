"""Unit tests: the MCP result projection preserves the application surface.

The projection is the wire contract for ``erie.ask``; these tests pin that
it copies ERIE's established application-facing values exactly — states,
identities, evidence attribution, gaps, and provider failures — and never
fabricates epistemic values.
"""

from __future__ import annotations

import pytest

from erie.application import execute_question, execute_target
from erie.mcp import project_execution
from erie.target import create_intent, create_target
from tests.test_mcp._adapters import (
    EVIDENCE_ID,
    EXCERPT,
    MEMO,
    QUESTION,
    SOURCE_ID,
    StubAdapter,
)


def test_supported_projection_preserves_state_and_ids() -> None:
    execution = execute_question(QUESTION, StubAdapter())

    view = project_execution(execution)

    assert view["state"] == "answered"
    assert view["readiness_state"] == "ready"
    assert view["text"] == execution.text
    assert view["question"] == QUESTION
    assert view["target_id"] == execution.target_id
    assert view["answer_id"] == execution.answer_id
    assert view["trace_id"] == execution.trace_id
    assert view["docket_id"] == execution.docket_id
    assert view["evidence_ids"] == [EVIDENCE_ID]
    assert view["source_references"] == [SOURCE_ID]
    assert view["unresolved_gaps"] == []
    assert view["retrieval_failures"] == []


def test_supported_projection_preserves_evidence_attribution() -> None:
    execution = execute_question(QUESTION, StubAdapter())

    view = project_execution(execution)

    assert len(view["supporting_evidence"]) == 1
    evidence = view["supporting_evidence"][0]
    assert evidence["candidate_id"] == execution.supporting_evidence[0].candidate_id
    assert evidence["content_reference"] == EVIDENCE_ID
    assert evidence["source_reference"] == SOURCE_ID
    assert evidence["excerpt"] == EXCERPT
    assert evidence["provenance"] == "mcp_test_adapter"
    assert view["criterion_support"][0]["state"] == "sufficient"
    assert view["criterion_support"][0]["evidence_ids"] == [EVIDENCE_ID]
    assert view["criterion_support"][0]["unresolved_reason"] == ""


def test_insufficient_projection_preserves_the_gap() -> None:
    execution = execute_question(MEMO, StubAdapter(found=False))

    view = project_execution(execution)

    assert view["state"] == "cannot_answer"
    assert view["readiness_state"] == "blocked_insufficient_evidence"
    assert view["supporting_evidence"] == []
    assert len(view["unresolved_gaps"]) == 1
    assert view["unresolved_gaps"] == [execution.unresolved_gaps[0]]
    assert view["criterion_support"][0]["state"] == "insufficient"
    assert view["criterion_support"][0]["unresolved_reason"] != ""
    assert view["retrieval_failures"] == []


def test_provider_failure_projection_is_distinct_from_insufficiency() -> None:
    failed = project_execution(
        execute_question(QUESTION, StubAdapter(failure="provider down"))
    )
    empty = project_execution(execute_question(MEMO, StubAdapter(found=False)))

    assert failed["state"] == "cannot_answer"
    assert failed["retrieval_failures"] == ["provider down"]
    assert failed["supporting_evidence"] == []
    assert empty["retrieval_failures"] == []
    assert failed["retrieval_failures"] != empty["retrieval_failures"]


def test_projection_view_is_plain_json_machinery() -> None:
    view = project_execution(execute_question(QUESTION, StubAdapter()))

    import json

    encoded = json.dumps(view)
    decoded = json.loads(encoded)
    assert decoded["state"] == "answered"
    assert decoded["evidence_ids"] == [EVIDENCE_ID]


def test_projection_covers_multi_criterion_application_path() -> None:
    target = create_target(create_intent(QUESTION), (QUESTION, MEMO))
    execution = execute_target(
        target,
        StubAdapter(),
    )

    view = project_execution(execution)

    assert view["state"] == execution.state.value
    assert len(view["criterion_support"]) == 2
    assert view["target_id"] == execution.target_id


@pytest.mark.parametrize(
    ("found", "failure"),
    [(True, None), (False, None), (True, "provider down")],
)
def test_projection_ids_are_deterministic(found: bool, failure: str | None) -> None:
    first = project_execution(
        execute_question(QUESTION, StubAdapter(found=found, failure=failure))
    )
    second = project_execution(
        execute_question(QUESTION, StubAdapter(found=found, failure=failure))
    )

    assert first["answer_id"] == second["answer_id"]
    assert first["trace_id"] == second["trace_id"]
    assert first["docket_id"] == second["docket_id"]
