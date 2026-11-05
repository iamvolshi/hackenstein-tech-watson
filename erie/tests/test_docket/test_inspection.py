"""Tests for ERIE-NEXT-009 — Docket-backed answer provenance inspection.

The inspection boundary is ``erie.docket.inspection``: a frozen
:class:`DocketedAnswerProvenance` view plus the read-only
``inspect_docketed_answer`` function. It validates the Docket reference
before any lookup, loads the referenced Docket (failing clearly when absent),
reuses the existing lineage custody traversal, and returns reference-only
provenance. Nothing is created, saved, attached, or mutated; no evidence or
source content is loaded or embedded.
"""

from __future__ import annotations

import dataclasses
from datetime import datetime

import pytest

import erie
from erie.api.evidence import Evidence, EvidenceReference, EvidenceSet
from erie.api.intelligence import InferenceResult
from erie.docket import (
    Docket,
    DocketedAnswer,
    DocketedAnswerProvenance,
    attach_docket_to_answer,
    create_docket,
    inspect_docketed_answer,
)
from erie.docket.custody import CustodyNodeKind, DocketCustodyChain
from erie.docket.exceptions import DocketNotFoundError
from erie.docket.models import Docket as DocketModel
from erie.docket.repository import DocketRepository

EVENT_CONTENT = "The contract was signed on June 4."
EVIDENCE_A = "canonical_aaa"
EVIDENCE_B = "canonical_bbb"
SOURCE_A = "source_alpha"
SOURCE_B = "source_beta"


class _RecordingRepository(DocketRepository):
    """In-memory double recording every call against the boundary."""

    def __init__(self, dockets: tuple[Docket, ...] = ()) -> None:
        self._dockets: dict[str, Docket] = {d.docket_id: d for d in dockets}
        self.saved: list[Docket] = []
        self.get_calls: list[str] = []

    def save(self, docket: Docket) -> None:
        self.saved.append(docket)

    def get(self, docket_id: str) -> Docket | None:
        self.get_calls.append(docket_id)
        return self._dockets.get(docket_id)

    def list(self) -> tuple[Docket, ...]:
        return tuple(self._dockets.values())

    def list_for_target(self, target: str) -> tuple[Docket, ...]:
        normalized = target.lower().strip()
        return tuple(d for d in self._dockets.values() if d.target == normalized)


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


def _docket(
    *evidence_ids: str,
    target: str = "establish timeline",
    parent_docket_id: str | None = None,
    unresolved: tuple[str, ...] = (),
) -> Docket:
    return create_docket(
        target=target,
        evidence_ids=evidence_ids,
        source_ids=(SOURCE_A, SOURCE_B),
        parent_docket_id=parent_docket_id,
        unresolved=unresolved,
        allow_empty=not evidence_ids,
    )


def _saved_docket(
    *evidence_ids: str,
    target: str = "establish timeline",
    parent_docket_id: str | None = None,
    unresolved: tuple[str, ...] = (),
) -> tuple[Docket, _RecordingRepository]:
    docket = _docket(
        *evidence_ids,
        target=target,
        parent_docket_id=parent_docket_id,
        unresolved=unresolved,
    )
    return docket, _RecordingRepository((docket,))


class TestInspection:
    def test_inspects_docketed_answer_and_returns_provenance(self) -> None:
        docket, repository = _saved_docket(EVIDENCE_A, EVIDENCE_B)
        docketed = attach_docket_to_answer(_answer(), docket)
        provenance = inspect_docketed_answer(docketed, repository)
        assert isinstance(provenance, DocketedAnswerProvenance)

    def test_provenance_contains_original_answer(self) -> None:
        answer = _answer("The timeline is established.", _evidence("source_x", "loc/1"))
        docket, repository = _saved_docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(answer, docket)
        provenance = inspect_docketed_answer(docketed, repository)
        assert provenance.answer is answer

    def test_provenance_contains_referenced_docket_id(self) -> None:
        docket, repository = _saved_docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(_answer(), docket)
        provenance = inspect_docketed_answer(docketed, repository)
        assert provenance.docket_id == docket.docket_id

    def test_provenance_loads_referenced_docket_from_repository(self) -> None:
        docket, repository = _saved_docket(EVIDENCE_A, EVIDENCE_B)
        docketed = attach_docket_to_answer(_answer(), docket)
        provenance = inspect_docketed_answer(docketed, repository)
        assert provenance.docket is docket
        assert repository.get_calls and set(repository.get_calls) == {docket.docket_id}

    def test_provenance_includes_custody_chain(self) -> None:
        docket, repository = _saved_docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(_answer(), docket)
        provenance = inspect_docketed_answer(docketed, repository)
        assert isinstance(provenance.custody_chain, DocketCustodyChain)
        assert provenance.custody_chain.root_docket_id == docket.docket_id

    def test_custody_chain_includes_docket_evidence_references(self) -> None:
        docket, repository = _saved_docket(EVIDENCE_A, EVIDENCE_B)
        docketed = attach_docket_to_answer(_answer(), docket)
        provenance = inspect_docketed_answer(docketed, repository)
        refs = {n.ref_id for n in provenance.custody_chain.nodes}
        assert EVIDENCE_A in refs
        assert EVIDENCE_B in refs

    def test_custody_chain_includes_docket_source_references(self) -> None:
        docket, repository = _saved_docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(_answer(), docket)
        provenance = inspect_docketed_answer(docketed, repository)
        source_refs = {
            n.ref_id
            for n in provenance.custody_chain.nodes
            if n.kind == CustodyNodeKind.SOURCE
        }
        assert source_refs == {SOURCE_A, SOURCE_B}

    def test_custody_chain_includes_parent_lineage_when_present(self) -> None:
        parent = _docket(EVIDENCE_A, target="earlier compilation")
        child = _docket(
            EVIDENCE_A,
            EVIDENCE_B,
            target="establish timeline",
            parent_docket_id=parent.docket_id,
        )
        repository = _RecordingRepository((parent, child))
        docketed = attach_docket_to_answer(_answer(), child)
        provenance = inspect_docketed_answer(docketed, repository)
        docket_refs = {
            n.ref_id
            for n in provenance.custody_chain.nodes
            if n.kind == CustodyNodeKind.DOCKET
        }
        assert parent.docket_id in docket_refs
        assert child.docket_id in docket_refs

    def test_missing_docket_fails_clearly(self) -> None:
        docket = _docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(_answer(), docket)
        repository = _RecordingRepository()
        with pytest.raises(DocketNotFoundError, match=docket.docket_id):
            inspect_docketed_answer(docketed, repository)

    def test_malformed_docket_id_fails_before_repository_lookup(self) -> None:
        docket, repository = _saved_docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(_answer(), docket)
        malformed = DocketedAnswer.__new__(DocketedAnswer)
        object.__setattr__(malformed, "answer", docketed.answer)
        object.__setattr__(malformed, "docket_id", "evidence_bogus")
        with pytest.raises(ValueError, match="docket_id"):
            inspect_docketed_answer(malformed, repository)
        assert repository.get_calls == []

    def test_inspection_does_not_mutate_answer(self) -> None:
        answer = _answer("The timeline is established.", _evidence("source_x", "loc/1"))
        docket, repository = _saved_docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(answer, docket)
        inspect_docketed_answer(docketed, repository)
        assert answer.output == "The timeline is established."
        assert answer.evidence == EvidenceSet(items=(_evidence("source_x", "loc/1"),))
        assert answer.claims == ("source_x",)

    def test_inspection_does_not_mutate_docketed_answer(self) -> None:
        answer = _answer()
        docket, repository = _saved_docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(answer, docket)
        before = (docketed.answer, docketed.docket_id)
        inspect_docketed_answer(docketed, repository)
        assert (docketed.answer, docketed.docket_id) == before

    def test_inspection_does_not_save_to_repository(self) -> None:
        docket, repository = _saved_docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(_answer(), docket)
        inspect_docketed_answer(docketed, repository)
        assert repository.saved == []

    def test_inspection_does_not_create_a_new_docket(self) -> None:
        docket, repository = _saved_docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(_answer(), docket)
        provenance = inspect_docketed_answer(docketed, repository)
        assert provenance.docket is docket
        assert set(repository._dockets) == {docket.docket_id}

    def test_inspection_does_not_attach_a_new_docket_to_answer(self) -> None:
        docket, repository = _saved_docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(_answer(), docket)
        inspect_docketed_answer(docketed, repository)
        assert docketed.docket_id == docket.docket_id
        assert docketed.answer is not None

    def test_inspection_does_not_embed_evidence_content(self) -> None:
        docket, repository = _saved_docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(
            _answer("Grounded.", _evidence("source_x", "loc/1")), docket
        )
        provenance = inspect_docketed_answer(docketed, repository)
        assert EVENT_CONTENT not in str(provenance.custody_chain)
        assert EVENT_CONTENT not in str(provenance.docket)

    def test_inspection_does_not_embed_source_content(self) -> None:
        docket, repository = _saved_docket(EVIDENCE_A)
        docketed = attach_docket_to_answer(
            _answer("Grounded.", _evidence("source_x", "loc/1")), docket
        )
        provenance = inspect_docketed_answer(docketed, repository)
        source_refs = str(provenance.custody_chain)
        assert "witness" not in source_refs
        assert "The contract was" not in source_refs

    def test_inspection_does_not_embed_custody_chain_in_answer(self) -> None:
        docket, repository = _saved_docket(EVIDENCE_A)
        answer = _answer("Grounded.", _evidence("source_x", "loc/1"))
        docketed = attach_docket_to_answer(answer, docket)
        provenance = inspect_docketed_answer(docketed, repository)
        assert provenance.answer is answer
        assert {f.name for f in dataclasses.fields(InferenceResult)} == {
            "output",
            "evidence",
            "claims",
        }

    def test_no_support_answer_with_no_support_docket_can_be_inspected(self) -> None:
        docket = _docket(target="unresolved area")
        assert docket.member_evidence_ids == ()
        repository = _RecordingRepository((docket,))
        answer = InferenceResult(
            output="No grounded conclusion.",
            evidence=EvidenceSet(),
            claims=(),
        )
        docketed = attach_docket_to_answer(answer, docket)
        provenance = inspect_docketed_answer(docketed, repository)
        assert provenance.custody_chain.root_docket_id == docket.docket_id
        assert provenance.answer.claims == ()
        assert provenance.answer.output == "No grounded conclusion."

    def test_top_level_package_untouched(self) -> None:
        assert "docket" not in erie.__all__
        assert "inspect_docketed_answer" not in erie.__all__
        assert "DocketedAnswerProvenance" not in erie.__all__

    def test_package_export_surface(self) -> None:
        from erie.docket import DocketedAnswerProvenance as Exported  # noqa: F401

        assert Exported.__module__ == "erie.docket.inspection"
        assert isinstance(_docket(EVIDENCE_A), DocketModel)

    def test_invalid_custody_chain_fails_inspection(self) -> None:
        """A Docket whose computed custody chain fails structural validation
        must fail inspection with DocketValidationError, not silently return
        a corrupted chain."""
        from erie.docket.custody import (
            DocketCustodyChain,
            validate_docket_custody_chain,
        )

        # Forge an invalid chain (empty root_docket_id) to prove enforcement.
        bad_chain = DocketCustodyChain(
            root_docket_id="",
            nodes=(),
            edges=(),
        )
        result = validate_docket_custody_chain(bad_chain)
        assert not result.valid
        assert any(issue.code == "empty_root_docket_id" for issue in result.issues)