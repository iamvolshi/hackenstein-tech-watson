# OCME-008 — Handoff Sheet: ERIE Trigger Policy (When Gossip Should Ask)

**Status:** PROPOSED (not yet approved — nothing in `src/` changes until this sheet is accepted)
**Scope:** a trigger seam in the slow path; **not** the exchange itself.
**Traceability:** receipt "SHARON and ERIE" section. GRAYs: triggers causing Gossip to request ERIE involvement; ERIE request/response formats; epistemic-question representation; retry behavior; exact authority ERIE evidence contributes to maturity.

---

## 1. The gap

`EpistemicGroundingProvider` is a settled, tested boundary protocol — with **no caller**. The receipt is explicit that the *decision* to invoke ERIE is policy ("Not every Gossip item should invoke ERIE"; "A summary hit is not proof") and that the *exchange format* is unresolved. Those are two different GRAYs, and they can be separated: **when to ask** can be seam'd now; **what to ask** stays behind its GRAY.

## 2. What any accepted shape must preserve

1. **ELLE gives ERIE attention; ERIE gives ELLE knowledge.** The trigger decides attention; ERIE's response (or UNKNOWN) never becomes ELLE's learning judgment — evidence joins ancestry, it does not form rules directly.
2. **ERIE UNKNOWN does not mean FALSE.** A trigger policy that treats missing evidence as contradiction is wrong by construction.
3. **The exchange GRAY stays untouched.** The seam decides yes/no; building the actual inquiry (epistemic-question representation) is a separate, later approval.
4. **No summary shortcuts yet.** "Existing ERIE/CHRONOS summaries may eventually provide opportunity signals" — those systems don't exist here; the seam must not invent them.

## 3. Candidate shapes (the approver picks one)

### Shape A (recommended): `EpistemicTriggerPolicy` seam, mirroring MaturityPolicy

```python
class EpistemicTriggerPolicy(Protocol):
    def should_query_grounding(self, gossip: Gossip, profile: DevelopmentalSignalProfile) -> bool: ...
```

Wired into `SlowPathCoordinator` like `maturity_policy`; when it says yes, the turn records an `epistemic_inquiry_requested` provenance node — and stops there. The inquiry itself is emitted to the caller (e.g. on the turn result) for the host/ERIE side to fulfill, since the exchange contract is a GRAY.

- **Why recommended:** it lands the *decision* boundary without inventing the *exchange*; the provenance node keeps "ELLE asked" auditable even while the answer format is unresolved; identical pluggable-policy precedent as OCME-005.

### Shape B: eager query through the existing protocol

Call `EpistemicGroundingProvider.query_grounding` directly when the policy fires.

- **Why weaker:** `query_grounding` takes an `EpistemicInquiry` whose meaningful construction ("epistemic-question representation") is an explicit GRAY — building real inquiries now means resolving that GRAY by convention. Only viable if the approver also approves a minimal inquiry schema in the same decision.

### Shape C: defer entirely

No seam until ERIE's side exists.

- **Why weaker:** leaves the tested protocol dead code and the "when to ask" policy — which IS ELLE-owned — unexpressed.

## 4. Open questions for the approver

1. Shape A, B, or C?
2. Trigger inputs: gossip + signal profile (recommended), or profile only?
3. Should a "yes" also be recordable when no provider is wired (attention without knowledge), or is a wired provider required for the node?
4. Retry behavior (a GRAY): does the seam record *repeated* asks, or is dedup expected at policy level?

## 5. Acceptance criteria

1. Existing suite passes unchanged; constructor default (`trigger_policy=None`) never asks, pinned by test.
2. A yes-policy produces the `epistemic_inquiry_requested` provenance node and an observable inquiry handoff; a no-policy produces neither.
3. No `EpistemicInquiry` construction beyond an opaque placeholder token — the question-representation GRAY is not resolved.
4. No CognitiveProvider involvement: triggering is deterministic.

## 6. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Seam drifts into inventing the exchange format | Medium | Acceptance #3 forbids inquiry construction; handoff is opaque |
| Triggered asks spam provenance on every turn | Medium | Open question 4 (dedup) must be answered before implementation |
| Evidence authority leaks into maturity | Low | Out of scope by acceptance; separate GRAY, separate sheet |
