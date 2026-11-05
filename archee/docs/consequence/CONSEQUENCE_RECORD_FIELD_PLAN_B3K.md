# CONSEQUENCE RECORD FIELD PLAN — B3K

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Plan the next ConsequenceRecord field expansion before changing code.

Audit only.

No code changes.

## Current ConsequenceRecord Fields

```text
consequence_id
event_id
outcome
behavior_change
source
confidence
metadata
```

## Planned Future Fields

Do not add all fields blindly.

Recommended next code expansion should add only:

```text
outcome_score: int = 0
remediation_required: bool = False
remediation_priority: str | None = None
reinforces_behavior: bool = False
```

## Field Meanings

```text
outcome_score
```

Observed result score. `0` means pending or unknown.

```text
remediation_required
```

Whether the outcome suggests corrective follow-up may be needed.

```text
remediation_priority
```

How urgent the corrective follow-up appears.

```text
reinforces_behavior
```

Whether the outcome supports repeating or strengthening the behavior.

## Deferred Fields

Do not add yet:

```text
evidence_ids
observed_flags
resolved_at
actor_id
storage_id
```

Reason:

```text
Those fields imply storage, evidence plumbing, or runtime behavior that is not designed yet.
```

## Next Safe Code Brick

```text
B3L — ConsequenceRecord Outcome Fields
```

Scope:

```text
Add planned inert fields to ConsequenceRecord.
Update neutral tests.
No runtime wiring.
No storage.
No inference.
```
