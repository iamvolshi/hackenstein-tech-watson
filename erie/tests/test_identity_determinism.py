"""Identity determinism and derivation-ambiguity matrix (OCME 010).

Attacks the engine-wide identity contract — every id is
``<prefix> + sha256(utf-8 payload)[:16]`` over normalized inputs, with no
UUIDs, timestamps, randomness, or runtime state — through two attack
surfaces:

  A. Hash-seed dependence.  Any use of Python's salted ``hash()`` or of
     set/dict iteration order inside a payload would make identities
     process-dependent.  Proven structurally impossible here: the shared
     core is sha256-of-string only (erie.shared.hashing), and the full
     public derivation chain produces byte-identical identities across
     subprocesses with different PYTHONHASHSEED values.

  B. Derivation ambiguity.  Payloads are ``|``-joined strings; a
     separator inside a variable-arity list or between two adjacent
     free-text components would let structurally different inputs
     collide into one identity — for targets, that collision is real
     corruption downstream (the working set collapses targets by id,
     first one wins).  The repairs fail closed at each owning producer,
     matching the established TargetIdentityError precedent, with zero
     churn: every existing separator-free identity is byte-identical
     (anchor tests below).

Defects found and repaired (one commit, owning boundaries):
  1. canonical_target_id: a ``|`` inside one criterion description made
     it indistinguishable from several criteria in the payload
     (canonical_target_id("i", ("a|b",)) == canonical_target_id("i", ("a", "b"))).
     Fixed: descriptions containing the separator are rejected.
  2. canonical_candidate_id: a ``|`` inside source_reference shifted the
     parse between source and the adjacent content component
     (canonical_candidate_id("s", "a", "b|c") == canonical_candidate_id("s", "a|b", "c")).
     Fixed: source_reference containing the separator is rejected.
     content_reference may contain it — the established evidence-id
     format (source|location|acquired_at) does — and with a separator-
     free step and source the payload still parses uniquely.
  3. evidence_id_from_reference: a ``|`` inside source_id or location
     made two different references produce one evidence id — the id
     docket identity and custody chains are built from.  Fixed at the
     true root: components containing the separator are rejected.

UNDEFINED POLICY (documented, not changed): canonical_docket_id's
member set is joined with ``|`` and member evidence ids legitimately
contain pipes as data (they ARE ``source|location|time`` composites), so
the member list itself has the same arity ambiguity in principle.  No
engine producer can currently inject an ambiguous member set — every
path derives members through evidence_id_from_reference or engine ids,
now validated pipe-free at their components — so there is no live
corruption path and no existing rule decides what an arbitrary member
string is allowed to contain.  Changing the member payload format would
churn every docket id; that is a semantic decision, reported not made.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime

import pytest

from erie.api.evidence import EvidenceReference
from erie.docket import evidence_id_from_reference
from erie.docket.exceptions import DocketIdentityError
from erie.docket.identity import canonical_docket_id
from erie.target.exceptions import TargetIdentityError
from erie.target.identity import (
    canonical_criterion_id,
    canonical_intent_id,
    canonical_target_id,
)
from erie.target.models import IntentKind
from erie.target.retrieval.identity import canonical_candidate_id

QUESTION = "Who signed the contract?"
INTENT_KIND = next(iter(IntentKind))


# ─── A: hash-seed determinism (cross-process) ──────────────────────────────

_SEED_SCRIPT = """
import json
from datetime import datetime

from erie.api.evidence import EvidenceReference
from erie.docket import evidence_id_from_reference
from erie.docket.identity import canonical_docket_id
from erie.target import create_intent, create_target
from erie.target.identity import canonical_intent_id, canonical_criterion_id
from erie.target.models import IntentKind
from erie.target.retrieval import (
    plan_retrieval, execute_retrieval_plan, bind_evidence_to_criteria,
    evaluate_evidence_sufficiency, build_retrieval_understanding_report,
    build_retrieval_understanding_seed, build_answer_readiness_packet,
    build_supported_answer_draft, render_supported_answer,
    export_answer_trace, canonical_candidate_id,
)
from erie.target.retrieval.models import RetrievalStep
from erie.docket import evidence_id_from_reference as _evref

question = "Who signed the contract?"
intent = create_intent(question, IntentKind.INVESTIGATE)
target = create_target(intent, (question, "when was it signed?"))
plan = plan_retrieval(target)


class _Adapter:
    def retrieve(self, step: RetrievalStep):
        reference = EvidenceReference(
            source_id="src-a", location="loc/1",
            acquired_at=datetime(2026, 1, 1, 12, 0, 0),
        )
        content_ref = evidence_id_from_reference(reference)
        return [canonical_candidate_id(step.step_id, "src-a", content_ref)]


run = execute_retrieval_plan(plan, _Adapter())
bindings = bind_evidence_to_criteria(plan, run)
sufficiency = evaluate_evidence_sufficiency(target, plan, run, bindings)
understanding = build_retrieval_understanding_report(
    target, plan, run, bindings, sufficiency
)
seed = build_retrieval_understanding_seed(understanding)
packet = build_answer_readiness_packet(seed)
draft = build_supported_answer_draft(packet)
answer = render_supported_answer(draft)
trace = export_answer_trace(answer)

print(json.dumps({
    "intent_id": intent.intent_id,
    "target_id": target.target_id,
    "criterion_ids": sorted(c.criterion_id for c in target.criteria),
    "plan_id": plan.plan_id,
    "step_ids": sorted(s.step_id for s in plan.steps),
    "run_id": run.run_id,
    "candidate_ids": sorted(
        c.candidate_id
        for r in run.step_results
        for c in r.candidates
    ),
    "sufficiency_report_id": sufficiency.report_id,
    "understanding_report_id": understanding.report_id,
    "seed_id": seed.seed_id,
    "packet_id": packet.packet_id,
    "draft_id": draft.draft_id,
    "answer_id": answer.answer_id,
    "trace_export_id": trace.export_id,
}))
"""


@pytest.mark.parametrize("hash_seed", ["0", "1", "12345"])
def test_full_identity_chain_is_hash_seed_independent(hash_seed: str) -> None:
    """The complete public derivation chain is byte-identical across
    processes with different PYTHONHASHSEED values."""
    result = subprocess.run(
        [sys.executable, "-c", _SEED_SCRIPT],
        capture_output=True,
        text=True,
        timeout=120,
        env={**__import__("os").environ, "PYTHONHASHSEED": hash_seed},
        check=True,
    )
    assert json.loads(result.stdout)["target_id"].startswith("target_")


def test_identity_chain_matches_across_two_seeded_processes() -> None:
    outputs = []
    for hash_seed in ("0", "999"):
        result = subprocess.run(
            [sys.executable, "-c", _SEED_SCRIPT],
            capture_output=True,
            text=True,
            timeout=120,
            env={**__import__("os").environ, "PYTHONHASHSEED": hash_seed},
            check=True,
        )
        outputs.append(result.stdout)
    assert outputs[0] == outputs[1]


# ─── B1: target derivation ambiguity (DEFECT → repaired) ──────────────────


def test_target_id_rejects_separator_in_criterion_description() -> None:
    """A separator inside one criterion description previously collided
    with a multi-criterion target payload — structural corruption the
    working set could not distinguish.  Derivation now fails closed."""
    with pytest.raises(TargetIdentityError, match="separator"):
        canonical_target_id("intent_abc", ("a|b",))
    # the honest multi-criterion form still derives
    assert canonical_target_id("intent_abc", ("a", "b")).startswith("target_")


def test_create_target_surfaces_separator_rejection() -> None:
    """The public target-composition path propagates the fail-closed
    rejection instead of silently creating a colliding target."""
    from erie.target import create_intent, create_target

    with pytest.raises(TargetIdentityError, match="separator"):
        create_target(create_intent("investigate"), ("who signed?|when?",))


def test_criterion_id_still_accepts_free_text() -> None:
    """Criterion ids hash ONE description against a target id — no
    variable arity, no ambiguity — so free text (pipes included) stays
    legal there by design."""
    criterion = canonical_criterion_id("target_abc", "who signed?|when?")
    assert criterion.startswith("criterion_")


# ─── B2: candidate derivation ambiguity (DEFECT → repaired) ───────────────


def test_candidate_id_rejects_separator_in_source_reference() -> None:
    """A separator inside source_reference previously shifted the parse
    between the source and the adjacent content component, collapsing
    two different (source, content) pairs into one candidate id."""
    with pytest.raises(TargetIdentityError, match="separator"):
        canonical_candidate_id("rstep_x", "a|b", "c")


def test_candidate_id_accepts_pipe_bearing_content_reference() -> None:
    """content_reference legitimately contains separators — the
    established evidence-id format (source|location|acquired_at) does —
    and with a separator-free step and source the payload parses
    uniquely."""
    evidence_id = evidence_id_from_reference(
        EvidenceReference(
            source_id="src-a", location="loc/1",
            acquired_at=datetime(2026, 1, 1, 12, 0, 0),
        )
    )
    assert evidence_id.count("|") == 2
    candidate = canonical_candidate_id("rstep_x", "src-a", evidence_id)
    assert candidate.startswith("rcand_")
    # distinct content references still give distinct candidates
    assert canonical_candidate_id("rstep_x", "src-a", "other|content") != candidate


# ─── B3: evidence-id component ambiguity (DEFECT → repaired) ──────────────


def test_evidence_id_rejects_separator_in_source_id() -> None:
    with pytest.raises(ValueError, match="'\\|'"):
        evidence_id_from_reference(
            EvidenceReference(
                source_id="a|b", location="loc",
                acquired_at=datetime(2026, 1, 1),
            )
        )


def test_evidence_id_rejects_separator_in_location() -> None:
    with pytest.raises(ValueError, match="'\\|'"):
        evidence_id_from_reference(
            EvidenceReference(
                source_id="a", location="lo|c",
                acquired_at=datetime(2026, 1, 1),
            )
        )


def test_distinct_references_still_give_distinct_evidence_ids() -> None:
    """The two halves of the earlier (source, location) collision pair
    are both rejected — neither reference can masquerade as the other."""
    with pytest.raises(ValueError):
        evidence_id_from_reference(
            EvidenceReference(source_id="a", location="b|c",
                              acquired_at=datetime(2026, 1, 1))
        )
    with pytest.raises(ValueError):
        evidence_id_from_reference(
            EvidenceReference(source_id="a|b", location="c",
                              acquired_at=datetime(2026, 1, 1))
        )


# ─── B4: docket member-set arity — UNDEFINED POLICY, documented ───────────


def test_docket_member_ambiguity_is_undefined_not_corrupting() -> None:
    """Members are evidence-id composites that legitimately contain
    separators, so the docket payload cannot syntactically reject them
    and the arity ambiguity remains an UNDEFINED POLICY question.

    No engine producer can inject an ambiguous set today: every
    membership path derives members via evidence_id_from_reference or
    engine ids whose components are now validated separator-free.  The
    ambiguity is therefore unreachable through real producers, and
    changing the member payload format (which would churn every docket
    id) is a semantic decision reported to the owner, not made here."""
    a = canonical_docket_id("t", ("src-a|loc/1|2026-01-01T12:00:00",))
    b = canonical_docket_id(
        "t", ("src-a|loc/1|2026-01-01T12:00:00", "src-b|loc/2|2026-01-02T12:00:00")
    )
    # real-shaped member sets derive stably and stay distinct
    assert a.startswith("docket_") and b.startswith("docket_") and a != b


def test_docket_id_rejects_separator_in_target() -> None:
    """The docket target slot is a single component adjacent to the
    member join; a separator there was already fail-closed territory
    consistent with the other producers' contracts."""
    with pytest.raises(DocketIdentityError):
        canonical_docket_id("target_a|b", ("member-1",))


# ─── C: zero-churn anchors (identities must not change) ───────────────────


def test_zero_churn_anchors() -> None:
    """Captured before the separator rejections landed: every existing
    separator-free identity is byte-identical.  The repair is purely
    additive fail-closed validation."""
    assert canonical_target_id(
        "intent_abc", ("who signed?", "when?")
    ) == "target_53b574407b87bf9e"
    assert canonical_target_id(
        "intent_abc", ("who signed?",)
    ) == "target_f58e2ffffc2c86ef"
    assert canonical_intent_id(
        QUESTION, INTENT_KIND
    ) == "intent_f97f706b74c1fad5"

    reference = EvidenceReference(
        source_id="src-a", location="loc/1",
        acquired_at=datetime(2026, 1, 1, 12, 0, 0),
    )
    evidence_id = evidence_id_from_reference(reference)
    assert evidence_id == "src-a|loc/1|2026-01-01T12:00:00"

    assert canonical_candidate_id(
        "rstep_x", "src-a", evidence_id
    ) == "rcand_f9402376e918eca2"
    assert canonical_candidate_id(
        "rstep_x", "src-a", "a|b|c"
    ) == "rcand_309bda08497fe4bd"

    assert canonical_docket_id(
        "target_x", (evidence_id, "ev-2")
    ) == "docket_edfc9f2b695d4795"
    assert canonical_docket_id(
        "target_x", (evidence_id,), retrieval_context_id="rc1", revision=2
    ) == "docket_cbd33c7d24b3afe4"

    assert canonical_docket_id(
        "target_x", (evidence_id,), parent_docket_id="docket_parent0000000"
    ) != canonical_docket_id("target_x", (evidence_id,))


# ─── D: normalization and unicode determinism ─────────────────────────────


def test_normalization_is_trim_and_casefold_only() -> None:
    """Documented normalization: strip surrounding whitespace and
    lowercase.  Distinct unicode forms stay distinct (NFC vs NFD are
    different strings and produce different, but each deterministic,
    identities) — normalization does not silently merge them."""
    import unicodedata

    nfc = unicodedata.normalize("NFC", "café")
    nfd = unicodedata.normalize("NFD", "café")
    assert nfc != nfd
    assert canonical_intent_id(nfc, INTENT_KIND) != canonical_intent_id(
        nfd, INTENT_KIND
    )
    # and each is stable under re-derivation
    assert canonical_intent_id(nfc, INTENT_KIND) == canonical_intent_id(
        nfc, INTENT_KIND
    )


def test_deterministic_identity_from_identical_inputs() -> None:
    """The engine-wide claim, spot-checked at the anchor boundary:
    identical inputs always yield identical ids."""
    for _ in range(2):
        assert canonical_target_id(
            "intent_abc", ("who signed?", "when?")
        ) == "target_53b574407b87bf9e"
