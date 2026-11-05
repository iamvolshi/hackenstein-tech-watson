# SHERLOCK Documentation

Technical documentation for the SHERLOCK repository, organized by purpose.

## Architecture

- [ARCHITECTURE.md](./architecture/ARCHITECTURE.md) — system architecture and invariants
- [ARCHITECTURAL_CONTRACT.md](./architecture/ARCHITECTURAL_CONTRACT.md) — authoritative contracts between subsystems
- [DATA_MODEL.md](./architecture/DATA_MODEL.md) — persisted Firestore model
- [CASE_ARCHITECTURE_MIGRATION.md](./architecture/CASE_ARCHITECTURE_MIGRATION.md) — Case vs. Project domain boundary
- [IDENTITY_RELATIONSHIPS.md](./architecture/IDENTITY_RELATIONSHIPS.md) — identity, ownership, lifecycle
- [NARRATIVE_RECONSTRUCTION.md](./architecture/NARRATIVE_RECONSTRUCTION.md) — narrative reconstruction engine

## Lifecycle

- [INGESTION_LIFECYCLE.md](./lifecycle/INGESTION_LIFECYCLE.md) — source-scoped ingestion states
- [CHRONOS_LIFECYCLE.md](./lifecycle/CHRONOS_LIFECYCLE.md) — Chronos temporal reconstruction
- [INVESTIGATION_LIFECYCLE.md](./lifecycle/INVESTIGATION_LIFECYCLE.md) — progressive investigation lifecycle

## Investigation

- [INVESTIGATION_WORKSPACE.md](./investigation/INVESTIGATION_WORKSPACE.md) — investigation workspace contract
- [ARTIFACT_RECOVERY.md](./investigation/ARTIFACT_RECOVERY.md) — canonical recovery inventory
- [ARTIFACT_RECOVERY_MODEL.md](./investigation/ARTIFACT_RECOVERY_MODEL.md) — recovery model

## Development / Operations

- [FRONTEND_DEVELOPMENT.md](./development/FRONTEND_DEVELOPMENT.md) — frontend source/mirror workflow
- [STANDARDS.md](./development/STANDARDS.md) — engineering standards and workflow
- [MILESTONES.md](./development/MILESTONES.md) — engineering history
- [IDENTITY_USAGE_INVENTORY.md](./development/IDENTITY_USAGE_INVENTORY.md) — identifier usage inventory
- [PAYMENT_ENTITLEMENTS.md](./development/PAYMENT_ENTITLEMENTS.md) — payment and entitlement contract
- [SECURITY_ACCESS.md](./operations/SECURITY_ACCESS.md) — access and ownership rules
- [ARCHIVE_EXPORT.md](./operations/ARCHIVE_EXPORT.md) — archive export and delivery behavior
- [ARCHIVE_RUNTIME_OWNERSHIP.md](./operations/ARCHIVE_RUNTIME_OWNERSHIP.md) — archive runtime ownership

## Verification

- [DEMO_VERIFICATION.md](./DEMO_VERIFICATION.md) — verification and deployment gates
- [GOLDEN_INVESTIGATION.md](./GOLDEN_INVESTIGATION.md) — canonical investigation certification
- [REPLAY_CERTIFICATION.md](./REPLAY_CERTIFICATION.md) — replay certification

Historical documents and completed migrations live in [../archive](../archive).