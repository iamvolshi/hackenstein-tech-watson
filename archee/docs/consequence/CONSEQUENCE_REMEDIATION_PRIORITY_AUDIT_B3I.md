# CONSEQUENCE REMEDIATION PRIORITY AUDIT — B3I

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Define remediation priority semantics before adding remediation fields to ConsequenceRecord.

Audit only.

No code changes.

## Source Context

Brunel prototype source:

```text
ArchePersona/brunel/backend/arche/courthouse.py
```

Relevant mined ideas:

```text
needs_salvage
salvage_priority
salvage_scheduled
```

## Decision

Do not use Brunel's word `salvage` in ARCHEngine core primitives yet.

Use clearer operating language:

```text
remediation_required
remediation_priority
```

## Proposed Future Fields

```text
remediation_required: bool
remediation_priority: str | None
```

Possible priority values:

```text
low
medium
high
urgent
```

## Meaning

```text
remediation_required
```

means a consequence/outcome indicates that the system may need corrective follow-up.

```text
remediation_priority
```

means how quickly or strongly that corrective follow-up should be handled.

## Boundary

This audit does not add fields.

No runtime remediation.
No automatic follow-up.
No storage.
No continuity wiring.
