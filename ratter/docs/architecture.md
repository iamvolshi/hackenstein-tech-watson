# RATTER Architecture Specification

## 1. System Boundaries
RATTER operates entirely outside the boundary of observed behavioral runtimes.
- **Data Flow**: Ingress is via authenticated POST endpoints (`/api/v1/ingest/events`).
- **Command Path**: Commands flow outbound via registered runtime webhooks or polling endpoints (`/api/v1/commands`).
- **Storage**: Append-only local storage engine enforcing tenant isolation.

## 2. Ingestion & Integrity Engine
1. **Canonicalization & Payload Hashing**:
   - SHA-256 hash computed over sorted canonical JSON payloads.
2. **Chain Hash Linkage**:
   - `chain_hash = SHA256(previous_chain_hash + payload_hash + sequence_number)`.
3. **Sequence & Gap Verification**:
   - Detects sequence regress, missing event IDs, and duplicate sequence numbers.
4. **Signature Validation**:
   - Validates HMAC/Ed25519 signatures against registered public key IDs.

## 3. Command Execution Lifecycle
```text
[Operator Request] ──► [Risk Check] ──► [Approval Queue?] ──► [Submitted to Runtime]
                                                                      │
                                                                      ▼
[Completed / Failed] ◄── [Result Event Ingested] ◄── [Runtime Evaluates]
```

## 4. Guardrail Affirmation
- RATTER treats the observed runtime as a black box.
- Telemetry describes what the runtime publicly reported. It does not expose or prove hidden reasoning.
- Administrative actions are requests. The runtime remains the execution authority.
- RATTER must never infer or reproduce proprietary behavioral machinery.
- RATTER preserves evidence. It does not rewrite history.
