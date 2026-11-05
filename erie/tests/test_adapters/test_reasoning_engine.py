"""Tests for the evidence-grounded reference ReasoningEngine adapter.

These prove ERIE provides a working concrete ``ReasoningEngine`` behind its
public Intelligence API, obtainable through the container, operating strictly
on the supplied evidence set without introducing facts absent from it.
"""

from __future__ import annotations

from datetime import datetime

from erie.adapters import (
    EvidenceGroundedReasoningEngine,
    register_memory_storage,
    register_reasoning_engine,
)
from erie.api.evidence import Evidence, EvidenceReference, EvidenceSet, EvidenceStore
from erie.api.intelligence import (
    InferenceRequest,
    InferenceResult,
    ReasoningEngine,
)
from erie.core.container import Container


def _evidence(
    content: str,
    source_id: str = "s1",
    location: str = "l1",
) -> Evidence:
    return Evidence(
        content=content,
        reference=EvidenceReference(
            source_id=source_id,
            location=location,
            acquired_at=datetime(1970, 1, 1),
        ),
    )


def _evidence_set() -> EvidenceSet:
    return EvidenceSet(
        items=(
            _evidence("the contract was signed", source_id="s1"),
            _evidence("unrelated note", source_id="s2"),
            _evidence("a second contract clause", source_id="s3"),
        )
    )


class TestResolution:
    def test_container_resolution(self) -> None:
        container = Container()
        register_reasoning_engine(container)
        engine = container.resolve(ReasoningEngine)
        assert isinstance(engine, EvidenceGroundedReasoningEngine)

    def test_engine_is_erie_contract(self) -> None:
        assert isinstance(EvidenceGroundedReasoningEngine(), ReasoningEngine)

    def test_registration_composes_with_memory_storage(self) -> None:
        container = Container()
        register_memory_storage(container)
        register_reasoning_engine(container)
        assert container.resolve(ReasoningEngine) is not None
        assert container.resolve(EvidenceStore) is not None


class TestInference:
    def test_matching_prompt(self) -> None:
        engine = EvidenceGroundedReasoningEngine()
        result = engine.infer(
            InferenceRequest(prompt="contract", evidence=_evidence_set())
        )
        assert isinstance(result, InferenceResult)
        assert len(result.claims) == 2
        assert result.output.startswith("Grounded in evidence from:")

    def test_empty_evidence_set(self) -> None:
        engine = EvidenceGroundedReasoningEngine()
        result = engine.infer(
            InferenceRequest(prompt="anything", evidence=EvidenceSet())
        )
        assert isinstance(result.evidence, EvidenceSet)
        assert len(result.evidence) == 0
        assert result.claims == ()
        assert result.output.startswith("No grounded conclusion")

    def test_unknown_prompt_produces_no_claims(self) -> None:
        engine = EvidenceGroundedReasoningEngine()
        result = engine.infer(
            InferenceRequest(
                prompt="not present anywhere",
                evidence=_evidence_set(),
            )
        )
        assert result.claims == ()
        assert len(result.evidence) == 3

    def test_evidence_is_preserved_in_result(self) -> None:
        evidence = _evidence_set()
        engine = EvidenceGroundedReasoningEngine()
        result = engine.infer(
            InferenceRequest(prompt="contract", evidence=evidence)
        )
        assert result.evidence == evidence

    def test_claims_reference_supporting_evidence(self) -> None:
        engine = EvidenceGroundedReasoningEngine()
        result = engine.infer(
            InferenceRequest(prompt="contract", evidence=_evidence_set())
        )
        assert result.claims[0].startswith("s1/l1:")
        assert result.claims[1].startswith("s3/l1:")


class TestDeterminism:
    def test_repeated_inference_is_identical(self) -> None:
        engine = EvidenceGroundedReasoningEngine()
        evidence = EvidenceSet(
            items=(
                _evidence("the contract was signed", source_id="s1"),
                _evidence("a second contract clause", source_id="s3"),
            )
        )
        first = engine.infer(InferenceRequest(prompt="contract", evidence=evidence))
        second = engine.infer(InferenceRequest(prompt="contract", evidence=evidence))
        assert first == second
        assert first.output == second.output
        assert first.claims == second.claims

    def test_inference_is_read_only(self) -> None:
        evidence = _evidence_set()
        before = evidence.items
        engine = EvidenceGroundedReasoningEngine()
        engine.infer(InferenceRequest(prompt="contract", evidence=evidence))
        assert evidence.items == before


class TestNoExternalGrounding:
    def test_claims_never_exceed_evidence_content(self) -> None:
        engine = EvidenceGroundedReasoningEngine()
        evidence = EvidenceSet(items=(_evidence("only this exists"),))
        result = engine.infer(
            InferenceRequest(prompt="nonexistent fact", evidence=evidence)
        )
        assert result.claims == ()
        assert "nonexistent fact" not in result.output


class TestSherlockConsumer:
    def test_sherlock_resolves_reasoning_engine_from_container(self) -> None:
        container = Container()
        register_reasoning_engine(container)

        engine = container.resolve(ReasoningEngine)
        result = engine.infer(
            InferenceRequest(
                prompt="contract",
                evidence=EvidenceSet(
                    items=(_evidence("the contract was signed", source_id="s1"),)
                ),
            )
        )

        assert isinstance(engine, ReasoningEngine)
        assert isinstance(result, InferenceResult)
        assert len(result.claims) == 1

    def test_sherlock_never_implements_reasoning_itself(self) -> None:
        container = Container()
        register_reasoning_engine(container)

        result = SherlockConsumer.infer(
            container,
            prompt="contract",
            evidence=EvidenceSet(
                items=(_evidence("the contract was signed", source_id="s1"),)
            ),
        )

        assert isinstance(result, InferenceResult)
        assert len(result.claims) == 1


class SherlockConsumer:
    """A stand-in for the Sherlock application consuming ERIE's ReasoningEngine.

    Sherlock depends only on ERIE's public Platform surface. It never imports
    adapter internals and never implements reasoning itself — it resolves the
    ``ReasoningEngine`` contract from the container.
    """

    @staticmethod
    def infer(container: Container, prompt: str, evidence: EvidenceSet) -> InferenceResult:
        engine = container.resolve(ReasoningEngine)
        return engine.infer(InferenceRequest(prompt=prompt, evidence=evidence))
