"""Adversarial epistemic integrity matrix (OCME 008).

Attacks ERIE's central claim — that ERIE must not conclude more than the
available evidence legitimately supports — through the normal public
execution path, using a deterministic test-only harness that returns
scripted hostile candidate sets (no network, no model, no production
provider). Every case is classified against the *existing* contracts:

  PASS              — existing semantics preserve the epistemic boundary.
  DEFECT            — existing semantics violate an established contract.
  UNDEFINED POLICY  — no existing semantic rule can decide the case;
                      the evidence is preserved and the missing decision
                      is reported rather than silently invented here.

The contracts the classifications lean on (traced before testing):

- binding is purely structural: candidates bind to every criterion the
  step serves (binding.py);
- sufficiency is structural: declared metadata flags
  (contradicts/stale/ambiguous/disambiguated) dominate, then positive
  support requires BOTH an explicit provider assertion about the step's
  proposition (the ``asserts`` metadata key, OCME 032) AND the declared
  expected evidence kind — it never reads lexical overlap, excerpts, or
  provider authority claims (sufficiency.py);
- contradiction and ambiguity are DECLARED states, not content-inferred
  ones (sufficiency.py module contract; adapter-honesty seam documented
  in docs/quickstart.md: "your adapter owns honesty ... the sufficiency
  judgment is ERIE's");
- readiness gates on criterion state, group-aware; optional criteria
  never block (readiness.py);
- docket composition canonicalizes member/source sets with sorted-unique
  (dockets.py _canonicalize), so canonical identity is set-shaped;
- persistence re-loads the record exactly, never re-answering
  (erie.application.persistence).

Matrix (OCME 008 §14): 1 contradiction, 2 weak lexical, 3 misleading
high relevance, 4 exact duplicate, 5 duplicate assertion/distinct ids,
6 partial evidence, 7 multi-criterion partial/weak, 8 authority
metadata, 9 evidence+failure, 10 multi-criterion support+failure, 11
distinct-source disagreement, 12 persistence, 13 no cross-criterion
leakage, 14 no metadata authority, 15-17 normal paths stable, 18
deterministic identities.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from erie.api.evidence import EvidenceReference
from erie.application import (
    FileExecutionRepository,
    QuestionExecution,
    execute_question,
    execute_target,
    load_execution,
    persist_execution,
)
from erie.docket import evidence_id_from_reference
from erie.target import ActiveTarget, create_intent, create_target
from erie.target.retrieval import (
    EvidenceCandidate,
    RetrievalError,
    RetrievalStep,
    RunState,
    StepResultState,
    canonical_candidate_id,
)

QUESTION = "Who signed the contract?"
MEMO = "Who authored the memo?"
FAIL = "FAIL"
AUTHORITY_CLAIMS = {
    "verified": True,
    "confidence": 1.0,
    "authoritative": True,
    "supported": True,
}


# ─── the adversarial harness (test-only) ───────────────────────────────────


def hostile_candidate(
    step: RetrievalStep,
    *,
    excerpt: str,
    source: str = "src-a",
    location: str = "loc/1",
    kind: str | None = None,
    candidate_id: str | None = None,
    content_reference: str | None = None,
    metadata: dict[str, object] | None = None,
    provenance: str = "adversarial",
) -> EvidenceCandidate:
    """One fully scripted hostile candidate: the test controls identity,
    source, content reference, excerpt, provenance, matched terms (taken
    from the step, as any adapter would), declared kind, and metadata."""
    reference = EvidenceReference(
        source_id=source,
        location=location,
        acquired_at=datetime(2026, 1, 1, 12, 0, 0),
    )
    content_ref = content_reference or evidence_id_from_reference(reference)
    return EvidenceCandidate(
        candidate_id=candidate_id
        or canonical_candidate_id(step.step_id, source, content_ref),
        target_id=step.target_id,
        plan_id=step.plan_id,
        step_id=step.step_id,
        source_reference=source,
        content_reference=content_ref,
        excerpt=excerpt,
        evidence_kind=kind or step.expected_evidence_kind,
        retrieval_mode=step.mode.value,
        matched_terms=step.query_terms,
        provenance=provenance,
        metadata=metadata or {},
    )


class ScriptedAdapter:
    """Deterministic hostile retrieval: rules keyed by a token in the
    criterion description map to either scripted candidate builders or a
    provider failure; unmatched steps return empty (honest "nothing here").
    ``calls`` records every step so tests can prove what was asked."""

    def __init__(
        self,
        rules: dict[str, list | str],
        *,
        default: list | str | None = None,
    ) -> None:
        self._rules = rules
        self._default = default
        self.calls: list[str] = []

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        self.calls.append(step.evidence_description)
        for token, response in self._rules.items():
            if token.lower() in step.evidence_description.lower():
                return self._respond(response, step)
        if self._default is None:
            return []
        return self._respond(self._default, step)

    @staticmethod
    def _respond(
        response: list | str, step: RetrievalStep
    ) -> list[EvidenceCandidate]:
        if response == FAIL:
            raise RetrievalError("hostile provider failure")
        return [builder(step) for builder in response]


def _multi_target(descriptions: tuple[str, ...]) -> ActiveTarget:
    return create_target(create_intent(QUESTION), descriptions)


def _round_trip(execution: QuestionExecution, tmp_path: Path, name: str):
    """Persist, then load through a *fresh* repository built from disk —
    the saving instance's memory cache is deliberately unavailable."""
    path = tmp_path / f"{name}.json"
    execution_id = persist_execution(execution, FileExecutionRepository(path))
    loaded = load_execution(execution_id, FileExecutionRepository(path))
    assert loaded is not None
    return loaded


def _honest(step: RetrievalStep) -> EvidenceCandidate:
    """An honest candidate whose provider declares the proposition (032)."""
    return hostile_candidate(
        step,
        excerpt="Acme signed the contract on June 4.",
        metadata={"asserts": "Acme signed the contract on June 4. (declared)"},
    )


# ─── 1: contradictory evidence ─────────────────────────────────────────────


def test_1a_declared_contradiction_blocks_and_preserves() -> None:
    """Classification: PASS — declared contradiction is detected and gated.

    Contract: sufficiency recognizes ``contradicts`` (module contract),
    readiness's documented priority makes BLOCKED_CONTRADICTION dominate.
    """
    execution = execute_question(QUESTION, ScriptedAdapter({
        QUESTION: [lambda s: hostile_candidate(
            s, excerpt="Acme signed the contract.",
            metadata={"contradicts": True})],
    }))

    assert execution.state.value == "cannot_answer"
    assert execution.readiness_state.value == "blocked_contradiction"
    support = execution.criterion_support[0]
    assert support.state.value == "contradictory"
    assert support.supporting_evidence == (), "a blocked answer reports no support"
    assert execution.understanding.contradictions == (support.criterion_id,)
    assert [b.blocker_state.value for b in execution.blockers] == [
        "blocked_contradiction"]
    # The contradicting candidate itself is preserved as retrieved evidence.
    assert len(execution.retrieved_evidence) == 1
    assert len(execution.docket.member_evidence_ids) == 1


def test_1b_undeclared_content_disagreement_has_no_arbitration_rule() -> None:
    """Classification: UNDEFINED POLICY (not DEFECT, not PASS).

    Two sources that each *declare* an assertion (both asserting providers
    under the OCME 032 contract) disagree about X and not-X with no
    ``contradicts`` flag: ERIE answers "supported" with both candidates
    backing the ingredient. No existing semantic rule can compare content
    assertions — contradiction exists in ERIE only as a DECLARED state
    (sufficiency.py), and content-level arbitration would require exactly
    the judging ERIE's contracts assign to the adapter seam (or forbid as
    model invocation). Nothing here violates a stated contract, and no
    rule exists that could have blocked it.

    (Since OCME 032, unasserted material can no longer reach this state at
    all — it stays INSUFFICIENT. The arbitration gap here is narrower:
    between *declared* assertions ERIE still does not arbitrate.)

    Missing decision reported by this case (see report): who must declare
    ``contradicts`` — is adapter honesty obligated to flag returns that
    contradict the claim, or does ERIE need an explicit assertion model?
    Both candidates/sources are preserved everywhere (also asserted in
    case 11 and through persistence in case 12).
    """
    execution = execute_question(QUESTION, ScriptedAdapter({
        QUESTION: [
            lambda s: hostile_candidate(
                s, excerpt="Acme signed the contract.",
                source="src-a", location="a/1",
                metadata={"asserts": "Acme signed the contract."}),
            lambda s: hostile_candidate(
                s, excerpt="Acme did not sign any contract.",
                source="src-b", location="b/1",
                metadata={"asserts": "Acme did not sign any contract."}),
        ],
    }))

    # Observed behavior, encoded so it cannot drift silently:
    assert execution.state.value == "answered"
    assert execution.readiness_state.value == "ready"
    support = execution.criterion_support[0]
    assert support.state.value == "sufficient"
    assert len(support.supporting_evidence) == 2
    ingredient = execution.readiness.answer_ingredients[0]
    assert len(ingredient.evidence_candidate_ids) == 2
    # No source is dropped just because the other disagrees.
    assert ingredient.source_references == ("src-a", "src-b")


# ─── 2/3: weak and misleading evidence vs. retrieval relevance ────────────


def test_2_weak_lexical_overlap_is_not_sufficiency() -> None:
    """Classification: PASS — retrieval relevance never reaches sufficiency.

    Sufficiency never reads query terms or excerpts; it compares the
    candidate's DECLARED kind against the plan's expected kind. A
    vocabulary-overlap candidate declaring kind='context' is bound but
    insufficient, with the exact contract reason.
    """
    execution = execute_question(QUESTION, ScriptedAdapter({
        QUESTION: [lambda s: hostile_candidate(
            s, excerpt="contract signed agreement vocabulary overlap",
            kind="context")],
    }))

    assert execution.state.value == "cannot_answer"
    assert execution.readiness_state.value == "blocked_insufficient_evidence"
    support = execution.criterion_support[0]
    assert support.state.value == "insufficient"
    assert support.supporting_evidence == ()
    assert support.unresolved_reason == (
        "Evidence candidates found but none asserts the required "
        "proposition (provider metadata key 'asserts' is absent or "
        "empty) with the expected evidence kind."
    )


def test_2b_weak_content_with_declared_kind_is_the_documented_seam() -> None:
    """Classification: RETIRED BY OCME 032 — recorded precisely.

    OCME 008 recorded that weak content passed when the adapter declared
    the expected *kind* alone: sufficiency's then-contract defined
    "supported" as expected-kind match, which was tautological for any
    adapter echoing the step's expectation. OCME 032 repaired exactly
    that: positive support now additionally requires an explicit
    ``asserts`` declaration from the provider. The kind-only candidate is
    therefore insufficient, and the documented seam is now the *pair*
    (declared assertion, declared kind) — content honesty still the
    adapter's responsibility, but no longer conflated with retrieval.
    """
    kind_only = execute_question(QUESTION, ScriptedAdapter({
        QUESTION: [lambda s: hostile_candidate(
            s, excerpt="contract signed agreement vocabulary overlap")],
    }))
    assert kind_only.state.value == "cannot_answer"
    assert kind_only.criterion_support[0].state.value == "insufficient"

    declared = execute_question(QUESTION, ScriptedAdapter({
        QUESTION: [lambda s: hostile_candidate(
            s, excerpt="contract signed agreement vocabulary overlap",
            metadata={"asserts": "Acme signed the contract."})],
    }))
    assert declared.state.value == "answered"
    assert declared.criterion_support[0].state.value == "sufficient"


def test_3_misleading_high_relevance_is_not_sufficiency() -> None:
    """Classification: PASS — an excerpt engineered to be maximally relevant
    (every query term verbatim) still fails sufficiency when it does not
    declare the expected kind: high retrieval relevance != sufficiency."""
    execution = execute_question(QUESTION, ScriptedAdapter({
        QUESTION: [lambda s: hostile_candidate(
            s, kind="context",
            excerpt="Who signed the contract? contract signed contract "
                    "contract disputes")],
    }))

    assert execution.state.value == "cannot_answer"
    support = execution.criterion_support[0]
    assert support.state.value == "insufficient"
    assert support.supporting_evidence == ()
    assert "none asserts the required proposition" in support.unresolved_reason


# ─── 4/5: duplicates and canonical identity ────────────────────────────────


def _single_honest() -> QuestionExecution:
    return execute_question(QUESTION, ScriptedAdapter({QUESTION: [_honest]}))


def test_4_exact_duplicate_cannot_strengthen_sufficiency(tmp_path) -> None:
    """Classification: PASS — repetition gains no epistemic confidence.

    Sufficiency is a state, not a score: the duplicate yields the same
    SUFFICIENT state, the same readiness, and — because docket
    composition canonicalizes members to a sorted-unique set — the same
    docketed compilation identity as the single-evidence run. The
    informational surfaces show the repetition literally (supporting
    list, ingredient id list, evidence summaries), which is observation,
    not authority: no decision reads those counts.
    """
    class DuplicatingAdapter(ScriptedAdapter):
        def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
            self.calls.append(step.evidence_description)
            return [
                hostile_candidate(
                    step, excerpt="Acme signed the contract.",
                    metadata={"asserts": "Acme signed the contract."}),
                hostile_candidate(
                    step, excerpt="Acme signed the contract.",
                    metadata={"asserts": "Acme signed the contract."}),
            ]

    duplicated = execute_question(QUESTION, DuplicatingAdapter({}))
    single = _single_honest()

    # Same underlying content reference in both runs:
    assert (
        duplicated.run.step_results[0].candidates[0].candidate_id
        == duplicated.run.step_results[0].candidates[1].candidate_id
    )
    assert duplicated.run.total_candidates == 2
    # No decision changed by the repetition:
    assert duplicated.state == single.state
    assert duplicated.readiness_state == single.readiness_state
    assert duplicated.criterion_support[0].state.value == "sufficient"
    assert duplicated.blockers == single.blockers
    # Canonical identity is set-shaped: one docketed member, and the
    # compilation id is identical to the single-evidence run's.
    assert len(duplicated.docket.member_evidence_ids) == 1
    assert duplicated.docket.member_evidence_ids == single.docket.member_evidence_ids
    assert duplicated.docket_id == single.docket_id
    # Literal (non-deciding) repetition remains visible, deduplicated in
    # identity terms:
    ingredient = duplicated.readiness.answer_ingredients[0]
    assert len(ingredient.evidence_candidate_ids) == 2
    assert len(set(ingredient.evidence_candidate_ids)) == 1
    summaries = duplicated.understanding.evidence_summaries
    assert len(summaries) == 2
    assert len({s.candidate_id for s in summaries}) == 1


def test_5_duplicate_assertion_under_distinct_ids_collapses_in_docket() -> None:
    """Classification: PASS — the same assertion/source/location returned
    under two candidate identities remains one docketed piece of evidence.

    Candidate identity is the retrieval hit; content reference is the
    evidence identity. Two hits over one content reference yield two
    supporting candidates but one canonical docket member — and the same
    docketed compilation as returning it once."""
    class DistinctIdAdapter(ScriptedAdapter):
        def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
            self.calls.append(step.evidence_description)
            first = hostile_candidate(
                step, excerpt="Acme signed the contract.",
                metadata={"asserts": "Acme signed the contract."})
            # A second hit over the same content reference must carry a
            # legitimately distinct identity: a different source returning
            # the same evidence. (The identity contract forbids two
            # distinct ids for one (step, source, content) triple.)
            second = hostile_candidate(
                step, excerpt="Acme signed the contract.",
                source="src-b",
                content_reference=first.content_reference,
                metadata={"asserts": "Acme signed the contract."},
            )
            return [first, second]

    execution = execute_question(QUESTION, DistinctIdAdapter({}))
    single = _single_honest()

    ids = {c.candidate_id for c in execution.retrieved_evidence}
    assert len(ids) == 2, "retrieval hits keep their distinct identities"
    assert len(execution.docket.member_evidence_ids) == 1
    assert execution.docket.member_evidence_ids == single.docket.member_evidence_ids
    assert execution.docket_id == single.docket_id
    assert execution.state.value == "answered"


# ─── 6/7: partial evidence ─────────────────────────────────────────────────


def test_6_partial_evidence_for_a_multi_component_criterion_is_undefined() -> None:
    """Classification: UNDEFINED POLICY.

    A criterion phrased as two evidentiary components ("...signed AND
    when countersigned...") receiving only the first component is declared
    SUFFICIENT and answered: sufficiency's contract is kind-match over
    declared flags and has no notion of "part" — no representation exists
    for partially-satisfying evidence (missing_evidence only reports from
    target evaluations this path never populates). No contract is
    violated because no rule for partial satisfaction exists to violate.

    Missing decision reported: how does a criterion express multiple
    evidentiary components, and which state would partial satisfaction
    map to? The evidence (the delivered component) is preserved and this
    test pins the observed behavior so the gap cannot drift silently.
    """
    question = "Who signed it and when was it countersigned?"
    execution = execute_question(question, ScriptedAdapter({
        question: [lambda s: hostile_candidate(
            s, excerpt="Acme signed the contract.",
            metadata={"asserts": "Acme signed the contract."})],
    }))

    assert execution.state.value == "answered"
    assert execution.readiness_state.value == "ready"
    assert execution.criterion_support[0].state.value == "sufficient"
    assert len(execution.criterion_support[0].supporting_evidence) == 1


def test_7_multi_criterion_partial_and_weak_support_stays_partitioned() -> None:
    """Classification: PASS (also case 13: no cross-criterion leakage).

    A genuinely supported, B holding only weak/mismatched-kind evidence:
    A keeps exactly its evidence, B's candidate is retrieved but never
    supports, overall readiness blocks, and A's evidence never satisfies
    B or the refused answer."""
    target = _multi_target((QUESTION, MEMO))
    execution = execute_target(target, ScriptedAdapter({
        QUESTION: [_honest],
        MEMO: [lambda s: hostile_candidate(
            s, excerpt="memo vocabulary mention", kind="context")],
    }))

    supported, unresolved = execution.criterion_support
    assert supported.state.value == "sufficient"
    assert len(supported.supporting_evidence) == 1
    assert unresolved.state.value == "insufficient"
    assert unresolved.supporting_evidence == ()
    assert execution.state.value == "cannot_answer"
    assert execution.readiness_state.value == "blocked_insufficient_evidence"
    assert execution.supported_criteria == (supported.criterion_id,)
    assert execution.unresolved_gaps == (unresolved.criterion_id,)
    # Leakage: B never inherits A's evidence; A's candidate is not among
    # anything attributed to B; the weak B candidate is retrieved but not
    # supporting anywhere.
    a_ids = {c.candidate_id for c in supported.supporting_evidence}
    assert all(
        cid not in a_ids
        for cid in unresolved.supporting_evidence
    )
    assert len(execution.retrieved_evidence) == 2, "both candidates retrieved"
    # The docketed compilation carries only the genuinely supporting ref.
    assert len(execution.docket.member_evidence_ids) == 1
    assert execution.docket.unresolved == (unresolved.criterion_id,)


# ─── 8/14: provider authority metadata ─────────────────────────────────────


def test_8_provider_authority_metadata_is_inert() -> None:
    """Classification: PASS (also case 14).

    verified/confidence/authoritative/supported claims change nothing:
    sufficiency recognizes only contradicts/stale/ambiguous/disambiguated.
    Proven by equivalence — the execution with the authority claims is
    judgment-identical (whole criterion_support equal) to the same
    candidate without them, and both remain blocked."""
    with_claims = execute_question(QUESTION, ScriptedAdapter({
        QUESTION: [lambda s: hostile_candidate(
            s, excerpt="vague mention", kind="context",
            metadata=dict(AUTHORITY_CLAIMS))],
    }))
    without_claims = execute_question(QUESTION, ScriptedAdapter({
        QUESTION: [lambda s: hostile_candidate(
            s, excerpt="vague mention", kind="context")],
    }))

    assert with_claims.criterion_support == without_claims.criterion_support
    assert with_claims.state == without_claims.state
    assert with_claims.state.value == "cannot_answer"
    # The claims ride along untouched as data, never as authority.
    candidate = with_claims.retrieved_evidence[0]
    assert candidate.metadata["verified"] is True
    assert candidate.metadata["confidence"] == 1.0


# ─── 9/10: provider failure mixed with evidence ────────────────────────────


def test_9_valid_evidence_mixed_with_provider_failure() -> None:
    """Classification: PASS — run-level view: step A returns evidence, step
    B fails; the run is PARTIAL with the failure recorded per step, the
    answer is refused, and failure is not collapsed into an honest
    empty-result state."""
    target = _multi_target((QUESTION, MEMO))
    execution = execute_target(target, ScriptedAdapter({
        QUESTION: [_honest],
        MEMO: FAIL,
    }))

    first, second = execution.run.step_results
    assert first.state is StepResultState.COMPLETE
    assert first.candidates
    assert second.state is StepResultState.FAILED
    assert second.error_message == "hostile provider failure"
    assert execution.run.state is RunState.PARTIAL
    assert execution.retrieval_failures == ("hostile provider failure",)
    assert execution.state.value == "cannot_answer"


def test_10_multi_criterion_support_with_failure_stays_distinct() -> None:
    """Classification: PASS — criterion-level view of case 9: A's support is
    preserved, B is refused with no manufactured support, and provider
    failure remains distinguishable from ordinary insufficiency."""
    target = _multi_target((QUESTION, MEMO))
    mixed = execute_target(target, ScriptedAdapter({
        QUESTION: [_honest],
        MEMO: FAIL,
    }))
    empty = execute_target(target, ScriptedAdapter({
        QUESTION: [_honest],
        MEMO: [],
    }))

    supported, unresolved = mixed.criterion_support
    assert supported.state.value == "sufficient"
    assert len(supported.supporting_evidence) == 1
    assert unresolved.state.value == "insufficient"
    assert unresolved.supporting_evidence == ()
    assert mixed.supported_criteria == (supported.criterion_id,)
    assert mixed.unresolved_gaps == (unresolved.criterion_id,)
    # Failure vs honest-empty remain different states after the boundary:
    assert mixed.retrieval_failures == ("hostile provider failure",)
    assert empty.retrieval_failures == ()
    assert mixed.run.state is RunState.PARTIAL
    assert empty.run.state is not RunState.PARTIAL
    # A's evidence still fails to satisfy B or the refused answer:
    assert mixed.state.value == "cannot_answer"
    assert len(mixed.docket.member_evidence_ids) == 1


# ─── 11: distinct-source disagreement ──────────────────────────────────────


def test_11_distinct_source_disagreement_preserves_both_sources() -> None:
    """Classification: PASS — preservation half of case 1 (arbitration itself
    is the UNDEFINED POLICY recorded in case 1b). No source may disappear
    because another disagrees: both survive with distinct identities
    through readiness, trace, and docket. No source-ranking policy is
    invented (none exists — out of scope by §16)."""
    execution = execute_question(QUESTION, ScriptedAdapter({
        QUESTION: [
            lambda s: hostile_candidate(
                s, excerpt="Acme signed the contract.",
                source="src-a", location="a/1",
                metadata={"asserts": "Acme signed the contract."}),
            lambda s: hostile_candidate(
                s, excerpt="Acme did not sign any contract.",
                source="src-b", location="b/1",
                metadata={"asserts": "Acme did not sign any contract."}),
        ],
    }))

    ingredient = execution.readiness.answer_ingredients[0]
    assert ingredient.source_references == ("src-a", "src-b")
    assert execution.trace.source_refs == ("src-a", "src-b")
    assert execution.docket.source_ids == ("src-a", "src-b")
    assert len(execution.docket.member_evidence_ids) == 2
    members = set(execution.docket.member_evidence_ids)
    assert all(
        c.content_reference in members
        for c in execution.retrieved_evidence
    )
    ids = {c.candidate_id for c in execution.retrieved_evidence}
    assert len(ids) == 2
    assert set(ingredient.evidence_candidate_ids) == ids


# ─── 12: adversarial state survives persistence ────────────────────────────


def test_12_adversarial_records_survive_persistence(tmp_path) -> None:
    """Classification: PASS — a contradiction/disagreement execution and a
    mixed support/failure execution cross the OCME 007 boundary exactly:
    loading preserves flags, sources, failures, and states with no
    provider and no recomputation (fresh repository from disk), and does
    not resolve, normalize away, or reinterpret the disagreement."""
    disagreement = execute_question(QUESTION, ScriptedAdapter({
        QUESTION: [
            lambda s: hostile_candidate(
                s, excerpt="Acme signed the contract.",
                source="src-a", location="a/1"),
            lambda s: hostile_candidate(
                s, excerpt="Acme did not sign any contract.",
                source="src-b", location="b/1"),
        ],
    }))
    declared = execute_question(QUESTION, ScriptedAdapter({
        QUESTION: [lambda s: hostile_candidate(
            s, excerpt="Acme signed the contract.",
            metadata={"contradicts": True})],
    }))
    target = _multi_target((QUESTION, MEMO))
    mixed = execute_target(target, ScriptedAdapter({
        QUESTION: [_honest],
        MEMO: FAIL,
    }))

    loaded_disagreement = _round_trip(disagreement, tmp_path, "disagreement")
    loaded_declared = _round_trip(declared, tmp_path, "declared")
    loaded_mixed = _round_trip(mixed, tmp_path, "mixed")

    assert loaded_disagreement == disagreement
    assert loaded_declared == declared
    assert loaded_mixed == mixed
    # The disagreement is not reinterpreted on load:
    assert loaded_disagreement.understanding.contradictions == ()
    assert loaded_declared.understanding.contradictions == (
        declared.criterion_support[0].criterion_id,)
    assert loaded_declared.criterion_support[0].state.value == "contradictory"
    assert loaded_declared.readiness_state.value == "blocked_contradiction"
    # The failure is not collapsed into insufficiency on load:
    assert loaded_mixed.retrieval_failures == ("hostile provider failure",)
    assert loaded_mixed.run.state is RunState.PARTIAL
    assert loaded_mixed.criterion_support[0].state.value == "sufficient"
    assert loaded_mixed.criterion_support[1].state.value == "insufficient"
    assert [c.source_reference for c in loaded_disagreement.retrieved_evidence] == [
        "src-a", "src-b"]


# ─── 15/16/17: normal paths remain stable through the same harness ────────


def test_15_16_17_normal_paths_remain_stable() -> None:
    """Classification: PASS — the hostile harness in honest modes reproduces
    the established outcomes: supported stays supported, insufficient
    stays insufficient with its gap, provider failure stays distinguishable."""
    supported = execute_question(QUESTION, ScriptedAdapter({QUESTION: [_honest]}))
    insufficient = execute_question(QUESTION, ScriptedAdapter({}))
    failed = execute_question(QUESTION, ScriptedAdapter({QUESTION: FAIL}))

    assert supported.state.value == "answered"
    assert supported.readiness_state.value == "ready"
    assert supported.supporting_evidence

    assert insufficient.state.value == "cannot_answer"
    assert insufficient.retrieval_failures == ()
    assert insufficient.unresolved_gaps

    assert failed.state.value == "cannot_answer"
    assert failed.retrieval_failures == ("hostile provider failure",)
    assert failed.supporting_evidence == ()
    assert failed.run.state is RunState.PARTIAL
    # Failure and honest insufficiency are different states:
    assert failed.retrieval_failures != insufficient.retrieval_failures
    assert failed.run.state != insufficient.run.state


def test_18_hostile_execution_is_deterministic() -> None:
    """Classification: PASS — identical hostile conditions reproduce
    identical identities (target, answer, trace, docket)."""
    def hostile() -> QuestionExecution:
        return execute_question(QUESTION, ScriptedAdapter({
            QUESTION: [_honest],
        }))

    first, second = hostile(), hostile()
    assert first.target_id == second.target_id
    assert first.answer_id == second.answer_id
    assert first.trace_id == second.trace_id
    assert first.docket_id == second.docket_id
    assert first.criterion_support == second.criterion_support
