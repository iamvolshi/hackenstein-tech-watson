# RATTER Threat Model & Mitigations

| Threat | Risk Level | Mitigation Strategy |
|---|---|---|
| Forged runtime events | High | HMAC / Ed25519 signature checks against registered runtime public keys. |
| Replayed / Duplicated events | High | Compound uniqueness key (`tenant_id`, `runtime_id`, `external_event_id`). |
| Sequence Tampering / Deleted Events | High | Cryptographic event chain (`chain_hash` linking prior event hash). |
| Self-Approval of Critical Commands | Critical | Separation of duties enforcement — requester ID cannot match approver ID. |
| CSV / Formula Injection | Medium | Sanitize leading `=`, `+`, `-`, `@` characters in tabular export fields. |
| XSS via Event Payloads | High | HTML-escaped JSON rendering in frontend detail views; non-executable payloads. |
