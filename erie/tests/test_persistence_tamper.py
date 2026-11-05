"""Tampered execution records are rejected, honest ones replay (OCME 011).

OCME 007 proved honest records replay faithfully.  OCME 011 attacks the
same boundary with records edited after the fact.  The load path's
defenses are the record's own deterministic identities: every artifact id
that is derived from other stored fields is re-derived on load and a
mismatch fails loudly with ``ExecutionPersistenceError`` — never as a
silently rewritten history, and never as a foreign exception leaking
through the documented boundary.

Classifications pinned here:

- **Repaired (DEFECT → rejected):** content/state flips, forged packet /
  ingredient / fragment / trace / docket ids, broken run counters,
  candidate removal, docket composition mismatches, question rewrites,
  ingredient evidence swaps.  Each is provable from the record's own
  derivations, so no signature or envelope is needed to catch it.
- **Accepted, consistent rewrite (structural limit, reported):** tampering
  with run-internal content nothing else in the record derives from
  (e.g. a candidate excerpt).  Detecting that class requires a
  content manifest / signature — a design decision this milestone
  explicitly does not make; it only records that load cannot prove
  such a rewrite false today.
- **Accepted, open record (undefined policy, reported):** unknown extra
  fields.  The record readers read known keys; whether records should be
  closed (reject unknown fields) is a schema-evolution policy decision,
  not a correctness fix, and is left to the owning boundary's owner.

Positive controls prove every honest state from OCMEs 001–007 still
saves and replays exactly — detection never breaks honest replay.
"""

from __future__ import annotations

import copy
import json
from datetime import datetime
from typing import Any

import pytest

from erie.api.evidence import EvidenceReference
from erie.application import (
    execute_question,
    execute_target,
    load_execution,
    persist_execution,
    question_execution_from_record,
    question_execution_to_record,
)
from erie.application.exceptions import (
    ExecutionConflictError,
    ExecutionPersistenceError,
)
from erie.application.persistence import FileExecutionRepository
from erie.docket import evidence_id_from_reference
from erie.target import create_intent, create_target
from erie.target.retrieval import canonical_candidate_id
from erie.target.retrieval.execution import EvidenceCandidate
from erie.target.retrieval.models import RetrievalStep

QUESTION = "Who signed the contract?"


def _full_adapter():
    """One candidate per step, declared evidence kind, one asserted claim."""

    class _Full:
        def retrieve(self, step: RetrievalStep):
            reference = EvidenceReference(
                source_id="src-a",
                location="loc/1",
                acquired_at=datetime(2026, 1, 1, 12, 0, 0),
            )
            content_ref = evidence_id_from_reference(reference)
            return [
                EvidenceCandidate(
                    candidate_id=canonical_candidate_id(
                        step.step_id, "src-a", content_ref
                    ),
                    target_id=step.target_id,
                    plan_id=step.plan_id,
                    step_id=step.step_id,
                    source_reference="src-a",
                    content_reference=content_ref,
                    excerpt="Acme signed the contract on June 4.",
                    evidence_kind=step.expected_evidence_kind,
                    retrieval_mode=step.mode.value,
                    matched_terms=step.query_terms,
                    provenance="tamper-probe",
                    metadata={"asserts": "Acme signed the contract on June 4."},
                )
            ]

    return _Full()


def _supported_record() -> dict[str, Any]:
    return question_execution_to_record(execute_question(QUESTION, _full_adapter()))


def _target_record() -> dict[str, Any]:
    target = create_target(create_intent(QUESTION), (QUESTION,))
    return question_execution_to_record(execute_target(target, _full_adapter()))


def _attempt(record: dict[str, Any], mutate) -> str:
    """Apply ``mutate`` to a fresh copy; 'accepted' or the rejection text."""
    r = copy.deepcopy(record)
    mutate(r)
    try:
        question_execution_from_record(r)
    except ExecutionPersistenceError as exc:
        return f"rejected: {exc}"
    return "accepted"


def _tmp_path(name: str) -> str:
    import os
    import tempfile

    directory = tempfile.mkdtemp(prefix="erie-tamper-")
    return os.path.join(directory, f"{name}.json")


# ─── positive controls: honest records still replay ────────────────────────


def test_honest_supported_record_loads_exactly() -> None:
    record = _supported_record()
    assert question_execution_from_record(record) == execute_question(
        QUESTION, _full_adapter()
    )


def test_honest_target_record_loads_exactly() -> None:
    record = _target_record()
    target = create_target(create_intent(QUESTION), (QUESTION,))
    assert question_execution_from_record(record) == execute_target(
        target, _full_adapter()
    )


def test_honest_insufficient_and_provider_failure_records_replay() -> None:
    class _Empty:
        def retrieve(self, step: RetrievalStep):
            return []

    class _Broken:
        def retrieve(self, step: RetrievalStep):
            raise RuntimeError("provider down")

    empty = question_execution_to_record(execute_question(QUESTION, _Empty()))
    broken = question_execution_to_record(execute_question(QUESTION, _Broken()))
    assert question_execution_from_record(empty).state.value == ("cannot_answer")
    assert question_execution_from_record(broken).state.value == ("cannot_answer")


def test_honest_record_survives_full_repository_round_trip() -> None:
    execution = execute_question(QUESTION, _full_adapter())
    repository = FileExecutionRepository(_tmp_path("honest"))
    execution_id = persist_execution(execution, repository)
    assert load_execution(execution_id, repository) == execution


# ─── repaired class: derivable identities are re-derived on load ───────────


def test_answer_text_tampering_rejected() -> None:
    outcome = _attempt(
        _supported_record(),
        lambda r: r["answer"].__setitem__("text", "ERIE never said this."),
    )
    assert "rejected" in outcome
    assert "answer text" in outcome


def test_answer_state_flip_rejected() -> None:
    outcome = _attempt(
        _supported_record(),
        lambda r: r["answer"].__setitem__("state", "cannot_answer"),
    )
    assert "rejected" in outcome
    assert "answer_id" in outcome


def test_readiness_state_flip_rejected() -> None:
    outcome = _attempt(
        _supported_record(),
        lambda r: r["readiness"].__setitem__(
            "readiness_state", "blocked_insufficient_evidence"
        ),
    )
    assert "rejected" in outcome
    assert "packet_id" in outcome


def test_forged_packet_id_rejected() -> None:
    outcome = _attempt(
        _supported_record(),
        lambda r: r["readiness"].__setitem__("packet_id", "arpkt_forged0000"),
    )
    assert "rejected" in outcome
    assert "packet_id" in outcome


def test_forged_ingredient_id_rejected() -> None:
    def mutate(r: dict[str, Any]) -> None:
        r["readiness"]["answer_ingredients"][0]["ingredient_id"] = "aring_forged00000"

    outcome = _attempt(_supported_record(), mutate)
    assert "rejected" in outcome
    assert "ingredient" in outcome


def test_forged_fragment_id_rejected() -> None:
    outcome = _attempt(
        _supported_record(),
        lambda r: r["answer"].__setitem__("fragment_ids", ["safrg_forged00000000"]),
    )
    assert "rejected" in outcome
    assert "fragments" in outcome


def test_forged_trace_export_id_rejected() -> None:
    outcome = _attempt(
        _supported_record(),
        lambda r: r["trace"].__setitem__("export_id", "atexp_forged00000"),
    )
    assert "rejected" in outcome
    assert "export_id" in outcome


def test_trace_content_divergence_from_answer_rejected() -> None:
    def mutate(r: dict[str, Any]) -> None:
        r["trace"]["text"] = "a different execution's text"

    outcome = _attempt(_supported_record(), mutate)
    assert "rejected" in outcome
    assert "trace" in outcome


def test_broken_run_counters_rejected() -> None:
    outcome = _attempt(
        _supported_record(),
        lambda r: r["run"].__setitem__("total_candidates", 99),
    )
    assert "rejected" in outcome
    assert "total candidates" in outcome


def test_candidate_removed_from_step_rejected() -> None:
    outcome = _attempt(
        _supported_record(),
        lambda r: r["run"]["step_results"][0].__setitem__("candidates", []),
    )
    assert "rejected" in outcome


def test_step_state_flip_rejected() -> None:
    def mutate(r: dict[str, Any]) -> None:
        r["run"]["step_results"][0]["state"] = "empty"
        r["run"]["step_results"][0]["candidates"] = []

    outcome = _attempt(_supported_record(), mutate)
    assert "rejected" in outcome


def test_candidate_content_reference_tamper_rejected() -> None:
    """A forged content reference breaks the candidate identity binding.

    The tamper is caught at the tighter candidate-identity boundary
    (candidate_id must match its step, source, and content references)
    before the docket-member correspondence is even reached.
    """

    def mutate(r: dict[str, Any]) -> None:
        r["run"]["step_results"][0]["candidates"][0]["content_reference"] = (
            "forged|loc|2026-01-01T12:00:00"
        )

    outcome = _attempt(_supported_record(), mutate)
    assert "rejected" in outcome
    assert "candidate_id does not match" in outcome


def test_unresolved_gap_fabrication_rejected() -> None:
    outcome = _attempt(
        _supported_record(),
        lambda r: r["understanding"].__setitem__(
            "unresolved_gaps", ["criterion_forged"]
        ),
    )
    assert "rejected" in outcome
    assert "unresolved" in outcome


def test_question_rewrite_rejected() -> None:
    """The question establishes the docket label; rewriting it is provable."""
    outcome = _attempt(
        _supported_record(),
        lambda r: r["target_input"].__setitem__("question", "Who robbed the bank?"),
    )
    assert "rejected" in outcome
    assert "labeled" in outcome


def test_ingredient_evidence_swap_rejected() -> None:
    """Two candidates on one criterion: the ingredient's evidence list is
    derived from the record's own bindings, so swapping it is provable."""

    class _Two:
        def retrieve(self, step: RetrievalStep):
            reference = EvidenceReference(
                source_id="src-a",
                location="loc/1",
                acquired_at=datetime(2026, 1, 1, 12, 0, 0),
            )
            second = EvidenceReference(
                source_id="src-b",
                location="loc/2",
                acquired_at=datetime(2026, 1, 1, 12, 0, 0),
            )
            first_ref = evidence_id_from_reference(reference)
            second_ref = evidence_id_from_reference(second)
            return [
                EvidenceCandidate(
                    candidate_id=canonical_candidate_id(
                        step.step_id, "src-a", first_ref
                    ),
                    target_id=step.target_id,
                    plan_id=step.plan_id,
                    step_id=step.step_id,
                    source_reference="src-a",
                    content_reference=first_ref,
                    excerpt="Acme signed on June 4.",
                    evidence_kind=step.expected_evidence_kind,
                    retrieval_mode=step.mode.value,
                    matched_terms=step.query_terms,
                    provenance="tamper-probe",
                    metadata={"asserts": "Acme signed the contract on June 4."},
                ),
                EvidenceCandidate(
                    candidate_id=canonical_candidate_id(
                        step.step_id, "src-b", second_ref
                    ),
                    target_id=step.target_id,
                    plan_id=step.plan_id,
                    step_id=step.step_id,
                    source_reference="src-b",
                    content_reference=second_ref,
                    excerpt="Acme signed on June 5.",
                    evidence_kind=step.expected_evidence_kind,
                    retrieval_mode=step.mode.value,
                    matched_terms=step.query_terms,
                    provenance="tamper-probe",
                    metadata={"asserts": "Acme signed the contract on June 4."},
                ),
            ]

    record = question_execution_to_record(execute_question(QUESTION, _Two()))
    assert question_execution_from_record(copy.deepcopy(record))

    def mutate(r: dict[str, Any]) -> None:
        ingredients = r["readiness"]["answer_ingredients"]
        ingredients[0]["evidence_candidate_ids"] = list(
            reversed(ingredients[0]["evidence_candidate_ids"])
        )

    outcome = _attempt(record, mutate)
    assert "rejected" in outcome
    assert "ingredient" in outcome


# ─── cross-artifact docket forgeries fail through the documented boundary ──


def test_docket_member_removal_rejected_as_persistence_error() -> None:
    """Both facts at once: the forgery is caught, and the owning docket
    validator's error surfaces as ExecutionPersistenceError — the
    documented contract — not as a leaked DocketRepositoryError."""
    outcome = _attempt(
        _supported_record(),
        lambda r: r["docket"].__setitem__("member_evidence_ids", []),
    )
    assert "rejected" in outcome


def test_forged_docket_id_surfaces_as_persistence_error() -> None:
    with pytest.raises(ExecutionPersistenceError) as excinfo:
        record = _supported_record()
        record["docket"]["docket_id"] = "docket_forged00000000"
        question_execution_from_record(record)
    assert "artifact validation" in str(excinfo.value)


def test_docket_repository_error_never_leaks() -> None:
    from erie.docket.exceptions import DocketRepositoryError

    record = _supported_record()
    record["docket"]["retrieval_context_id"] = "rrun_forged0000000"
    with pytest.raises(ExecutionPersistenceError):
        try:
            question_execution_from_record(record)
        except DocketRepositoryError:  # pragma: no cover - the old leak
            raise AssertionError("DocketRepositoryError leaked")
        except ExecutionPersistenceError:
            raise


def test_forged_sufficiency_report_id_rejected() -> None:
    outcome = _attempt(
        _supported_record(),
        lambda r: r["understanding"].__setitem__(
            "sufficiency_report_id", "rsuff_forged0000000"
        ),
    )
    assert "rejected" in outcome
    assert "sufficiency report_id" in outcome


# ─── store-level integrity ─────────────────────────────────────────────────


def test_tampered_store_file_fails_loudly_on_open() -> None:
    path = _tmp_path("tampered-store")
    execution = execute_question(QUESTION, _full_adapter())
    repository = FileExecutionRepository(path)
    persist_execution(execution, repository)

    raw = json.loads(open(path, encoding="utf-8").read())
    key = next(iter(raw["executions"]))
    raw["executions"][key]["answer"]["text"] = "rewritten history"
    open(path, "w", encoding="utf-8").write(json.dumps(raw))

    with pytest.raises(ExecutionPersistenceError):
        FileExecutionRepository(path)


def test_conflicting_content_under_same_id_still_conflict() -> None:
    """Save-time conflict semantics are untouched by the load-path checks."""
    path = _tmp_path("conflict")
    repository = FileExecutionRepository(path)
    execution = execute_question(QUESTION, _full_adapter())
    persist_execution(execution, repository)

    import dataclasses

    # Same answer_id, different content, internally coherent: the
    # reason is free text, not part of any identity re-derivation.
    different = dataclasses.replace(
        execution,
        answer=dataclasses.replace(execution.answer, reason="tampered reason"),
        trace=dataclasses.replace(execution.trace, reason="tampered reason"),
    )
    with pytest.raises(ExecutionConflictError):
        repository.save(different)


# ─── accepted classifications, pinned so the policy is explicit ────────────


def test_run_internal_content_rewrite_is_a_consistent_rewrite() -> None:
    """STRUCTURAL LIMIT (reported, not repaired): an excerpt is content the
    record's derivations never read, so rewriting it is provable false
    only with a content manifest/signature — a design decision this
    milestone does not make.  Pinning current behavior so the limit is
    visible rather than assumed away."""
    record = _supported_record()
    record["run"]["step_results"][0]["candidates"][0]["excerpt"] = "hacked"
    loaded = question_execution_from_record(record)
    assert loaded.run.step_results[0].candidates[0].excerpt == "hacked"


def test_unknown_extra_fields_are_currently_ignored() -> None:
    """UNDEFINED POLICY (reported, not decided): records are open — unknown
    fields are ignored by the readers.  Closing them is a schema-evolution
    policy decision for the owning boundary, not a correctness fix."""
    record = _supported_record()
    record["__injected__"] = {"x": 1}
    record["answer"]["__injected__"] = 1
    assert question_execution_from_record(record)
