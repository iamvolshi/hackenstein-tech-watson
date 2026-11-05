# OCME-009 — Handoff Sheet: Bill Review Lifecycle (External Acceptance Port)

**Status:** PROPOSED (not yet approved — nothing in `src/` changes until this sheet is accepted)
**Scope:** how a Bill's external consideration outcome is recorded; **not** who approves, not the review workflow, not any LAW semantics inside ELLE.
**Traceability:** receipt "Bills and LAW" section. GRAYs: exact Bill review lifecycle; Bill acceptance workflow; approval authority. Settled: "A Bill is not LAW"; "ELLE must never autonomously enact LAW"; "Rules can emerge operationally. Laws require acceptance."

---

## 1. The gap

Bills can be proposed, scoped, provenance-linked, and stored — then nothing. There is no way for the external authority (whoever/whatever "LAW consideration" is) to hand an outcome back, so a Bill's fate is unrecordable in ELLE's own history. Note the asymmetry with the rest of the engine: ELLE records *everything* append-only, yet the single most governance-critical event — was this proposition accepted? — has no record shape.

## 2. What any accepted shape must preserve

1. **ELLE never enacts.** Acceptance is *received from outside*, never decided inside. Any shape where ELLE code sets an accepted state on its own authority is a violation.
2. **A Bill stays a Bill.** Even an accepted proposition does not become LAW *inside* ELLE — LAW is external by architecture. ELLE records the outcome as history; the resulting LAW lives in the external system.
3. **Append-only.** An outcome is a new record; the original proposition is never rewritten. Rejected outcomes remain history like everything else.
4. **The approval-authority GRAY stays outside.** ELLE must not name, model, or authenticate the approver — it receives an outcome it can attribute but not verify.

## 3. Candidate shapes (the approver picks one)

### Shape A (recommended): outcome records via an external acceptance port

```python
class BillAcceptancePort(Protocol):
    """External LAW authority. ELLE submits; the port returns outcomes."""
    def submit_bill(self, bill: Bill) -> None: ...
    def poll_outcome(self, bill_id: str) -> BillOutcome | None: ...
```

plus an append-only `record_bill_outcome(bill_id, outcome, note)` on the store, where `BillOutcome` is a tiny immutable record (`ACCEPTED` / `REJECTED` / `UNDER_CONSIDERATION`, decided_at, external reference). The store gains `get_bill_outcomes(bill_id)`.

- **Why recommended:** the port makes "external" structural (ELLE literally cannot accept — it can only submit and record what comes back); outcome records extend the existing append-only store naturally; the approver-identity GRAY stays behind the port.

### Shape B: status field on Bill revisions

A `status` on Bill set through a new `Bill.with_status(...)` revision method, driven by the host.

- **Why weaker:** a mutable-feeling status invites ELLE-internal status transitions; the "who set this and why" attribution lives in the caller's discipline rather than in a record shape. Achievable as a view over Shape A's outcome records without a new field.

### Shape C: defer

Bills remain write-only propositions.

- **Why weakest:** the acceptance boundary — the one thing the receipt says Laws *require* — has no representation at all.

## 4. Open questions for the approver

1. Shape A, B, or C?
2. Outcome vocabulary: is `UNDER_CONSIDERATION` a recordable outcome, or only terminal `ACCEPTED`/`REJECTED`?
3. Does an accepted Bill's outcome record link into rule formation in any way (e.g. provenance reference when a Rule cites an accepted proposition), or is the linkage strictly host-side?
4. Is submission push (port call) or export-only (host reads the store)?

## 5. Acceptance criteria

1. Existing suite passes unchanged; `Bill.is_law` remains always-False, pinned.
2. No code path sets an ACCEPTED outcome except through material returned by the acceptance port (test: direct store writes of outcomes require the record type, and no coordinator/engine method produces one).
3. Outcome records are append-only: recording twice creates two records, never rewrites.
4. The port protocol contains no authentication, identity, or workflow semantics.

## 6. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Drift toward modeling the approver | Medium | Acceptance #4; the port is deliberately anonymous |
| Accepted outcomes read as "ELLE now has LAW" | Medium | Docstring + test pin: `is_law` stays False; outcomes are history records only |
| Workflow creep (review stages, votes) | High temptation | Explicitly out of scope; the review-workflow GRAY needs its own sheet if ever wanted |
