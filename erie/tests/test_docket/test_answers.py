"""Tests for ERIE-NEXT-008 — attaching Docket references to answers.

Discovered boundary (recorded per OCME section 4): ERIE's real answer/synthesis
surface is ``erie.api.intelligence.InferenceResult`` — a frozen public dataclass
(``output``, ``evidence``, ``claims``) exported through ``erie.api`` and the
top-level package. It is a public answer API, so this OCME does not reshape it:
the Docket reference is attached as a frozen wrapper (:class:`DocketedAnswer`)
in the docket package. InferenceResult has no explicit "support status" field —
its support semantics are its claims tuple (every claim references evidence that
supports it); a no-support answer is an empty claims tuple. It has no
serialization, so no serialization boundary is added here.

The attachment is reference-only: it never loads the Docket repository, never
creates a Docket, never embeds custody chains, and never copies evidence or
output content into the reference.
"""

from __future__ import annotations

import dataclasses
import inspect
from datetime import datetime

import pytest

import erie
from erie.api.evidence import Evidence, EvidenceReference, EvidenceSet
from erie.api.intelligence import InferenceResult
from erie.api.retrieval import RetrievalResult
from erie.docket import (
    Docket,
    DocketedAnswer,
    attach_docket_id_to_answer,
    attach_docket_to_answer,
    create_docket,
)

EVENT_CONTENT = "The contract was signed on June 4."
EVIDENCE_A = "canonical_aaa"
EVIDENCE_B = "canonical_bbb"


def _evidence(source_id: str, location: str) -> Evidence:
    return Evidence(
        content=EVENT_CONTENT,
        reference=EvidenceReference(
            source_id=source_id,
            location=location,
            acquired_at=datetime(2026, 1, 1, 12, 0, 0),
        ),
    )


def _answer(output: str = "The timeline is established.", *evidence: Evidence) -> InferenceResult:
    claims = tuple(e.reference.source_id for e in evidence)
    return InferenceResult(
        output=output,
        evidence=EvidenceSet(items=evidence),
        claims=claims,
    )


def _docket(*evidence_ids: str, target: str = "establish timeline") -> Docket:
    return create_docket(
        target=target,
        evidence_ids=evidence_ids,
        allow_empty=not evidence_ids,
    )


class TestBoundary:
    def test_boundary_is_real_inference_result_not_invented(self) -> None:
        answer = _answer("The timeline is established.", _evidence("source_x", "loc/1"))
        docketed = attach_docket_id_to_answer(answer, _docket(EVIDENCE_A).docket_id)
        assert isinstance(docketed.answer, InferenceResult)
        assert docketed.answer is answer
        assert InferenceResult.__module__ == "erie.api.intelligence"


class TestAttachment:
    def test_attaches_valid_docket_id(self) -> None:
        answer = _answer()
        docket = _docket(EVIDENCE_A)
        docketed = attach_docket_id_to_answer(answer, docket.docket_id)
        assert docketed.docket_id == docket.docket_id

    def test_attaches_docket_object_already_in_hand(self) -> None:
        answer = _answer()
        docket = _docket(EVIDENCE_A, EVIDENCE_B)
        docketed = attach_docket_to_answer(answer, docket)
        assert docketed.docket_id == docket.docket_id

    def test_rejects_invalid_docket_id(self) -> None:
        answer = _answer()
        for bad in ("evidence_abc", "docket", "docket123", ""):
            with pytest.raises(ValueError, match="docket_id"):
                attach_docket_id_to_answer(answer, bad)

    def test_rejects_non_docket_object(self) -> None:
        with pytest.raises(TypeError, match="Docket"):
            attach_docket_to_answer(_answer(), object())  # type: ignore[arg-type]

    def test_rejects_non_answer_object(self) -> None:
        with pytest.raises(TypeError, match="InferenceResult"):
            DocketedAnswer(answer="not an answer", docket_id=_docket().docket_id)  # type: ignore[arg-type]


class TestSemanticsUnchanged:
    def test_does_not_mutate_original_answer(self) -> None:
        answer = _answer("The timeline is established.", _evidence("source_x", "loc/1"))
        docketed = attach_docket_id_to_answer(answer, _docket(EVIDENCE_A).docket_id)
        assert docketed.answer is answer
        assert answer.output == "The timeline is established."
        assert answer.evidence == EvidenceSet(
            items=(_evidence("source_x", "loc/1"),)
        )
        assert answer.claims == ("source_x",)

    def test_preserves_answer_output_text(self) -> None:
        output = "The timeline is established."
        docketed = attach_docket_id_to_answer(_answer(output), _docket().docket_id)
        assert docketed.answer.output == output

    def test_preserves_claim_support_semantics(self) -> None:
        answer = _answer("Grounded.", _evidence("source_x", "loc/1"))
        docketed = attach_docket_id_to_answer(answer, _docket(EVIDENCE_A).docket_id)
        assert docketed.answer.claims == ("source_x",)

    def test_preserves_evidence_references(self) -> None:
        evidence = (_evidence("source_x", "loc/1"), _evidence("source_y", "loc/2"))
        answer = _answer("Grounded.", *evidence)
        docketed = attach_docket_id_to_answer(answer, _docket(EVIDENCE_A, EVIDENCE_B).docket_id)
        assert docketed.answer.evidence == EvidenceSet(items=evidence)

    def test_preserves_ordering(self) -> None:
        evidence = (
            _evidence("source_y", "loc/2"),
            _evidence("source_x", "loc/1"),
            _evidence("source_z", "loc/3"),
        )
        answer = _answer("Grounded.", *evidence)
        docketed = attach_docket_id_to_answer(answer, _docket().docket_id)
        assert tuple(docketed.answer.evidence) == evidence
        assert docketed.answer.claims == ("source_y", "source_x", "source_z")

    def test_preserves_no_support_answer_semantics(self) -> None:
        answer = InferenceResult(
            output="No grounded conclusion.",
            evidence=EvidenceSet(),
            claims=(),
        )
        docketed = attach_docket_id_to_answer(answer, _docket().docket_id)
        assert docketed.answer.output == "No grounded conclusion."
        assert docketed.answer.evidence == EvidenceSet()
        assert docketed.answer.claims == ()

    def test_attaches_no_support_docket_to_no_support_answer(self) -> None:
        answer = InferenceResult(
            output="No grounded conclusion.",
            evidence=EvidenceSet(),
            claims=(),
        )
        docket = _docket(target="unresolved area")
        assert docket.member_evidence_ids == ()
        docketed = attach_docket_to_answer(answer, docket)
        assert docketed.docket_id == docket.docket_id
        assert docketed.answer.claims == ()


class TestBoundariesHeld:
    def test_attach_requires_no_docket_repository(self) -> None:
        for fn in (attach_docket_id_to_answer, attach_docket_to_answer):
            params = inspect.signature(fn).parameters
            assert "repository" not in params
            assert "store" not in params

    def test_attach_never_creates_a_docket(self) -> None:
        assert inspect.signature(attach_docket_id_to_answer).parameters.keys() == {
            "answer",
            "docket_id",
        }
        docket = _docket(EVIDENCE_A, EVIDENCE_B)
        docketed = attach_docket_to_answer(_answer(), docket)
        assert docketed.docket_id == docket.docket_id

    def test_attach_does_not_alter_retrieval_result(self) -> None:
        evidence = (_evidence("source_x", "loc/1"),)
        result = RetrievalResult(query="establish timeline", evidence=EvidenceSet(items=evidence))
        answer = _answer("Grounded.", *evidence)
        attach_docket_id_to_answer(answer, _docket(EVIDENCE_A).docket_id)
        assert result.query == "establish timeline"
        assert result.evidence == EvidenceSet(items=evidence)

    def test_no_serialization_boundary_fabricated(self) -> None:
        assert not hasattr(InferenceResult, "to_dict")
        assert not hasattr(InferenceResult, "to_record")
        assert {f.name for f in dataclasses.fields(DocketedAnswer)} == {
            "answer",
            "docket_id",
        }

    def test_no_deserialization_boundary_fabricated(self) -> None:
        assert not hasattr(DocketedAnswer, "from_record")
        assert not hasattr(DocketedAnswer, "from_dict")

    def test_no_custody_chain_embedded(self) -> None:
        docketed = attach_docket_to_answer(_answer(), _docket(EVIDENCE_A))
        assert {f.name for f in dataclasses.fields(DocketedAnswer)} == {
            "answer",
            "docket_id",
        }
        assert "nodes" not in str(docketed.__dict__)

    def test_no_evidence_content_copied_into_reference(self) -> None:
        docket = _docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(
            _answer("Grounded.", _evidence("source_x", "loc/1")), docket
        )
        assert docketed.docket_id == docket.docket_id
        assert EVENT_CONTENT not in docketed.docket_id
        assert docketed.docket_id.startswith("docket_")

    def test_no_output_content_copied_into_reference(self) -> None:
        output = "The timeline is established."
        docketed = attach_docket_id_to_answer(_answer(output), _docket().docket_id)
        assert output not in docketed.docket_id
        assert docketed.docket_id == _docket().docket_id


class TestPublicSurface:
    def test_top_level_package_untouched(self) -> None:
        assert "docket" not in erie.__all__
        assert "DocketedAnswer" not in erie.__all__
        assert "attach_docket_to_answer" not in erie.__all__

    def test_public_answer_model_unchanged(self) -> None:
        fields = {f.name for f in dataclasses.fields(InferenceResult)}
        assert fields == {"output", "evidence", "claims"}
        answer = InferenceResult(output="o", evidence=EvidenceSet(), claims=())
        assert InferenceResult("o", EvidenceSet(), ()) == answer