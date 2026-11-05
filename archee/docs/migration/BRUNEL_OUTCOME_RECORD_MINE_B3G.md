# BRUNEL OUTCOME RECORD MINE — B3G

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Source repository scanned: ArchePersona/brunel
Source branch: main

## Purpose

Mine Brunel's existing outcome-record prototype before adding more consequence behavior to ARCHEngine.

This is audit only.

No Brunel files were changed.
No ARCHE runtime files were changed.

## Source Files Reviewed

```text
ArchePersona/brunel/README.md
ArchePersona/brunel/backend/server.py
ArchePersona/brunel/backend/arche/core.py
ArchePersona/brunel/backend/rk_engine.py
ArchePersona/brunel/backend/model_client.py
ArchePersona/brunel/backend/arche/courthouse.py
```

## Relevant Brunel Structure

Brunel already contains an outcome-like prototype inside:

```text
backend/arche/courthouse.py
```

Relevant source structure:

```text
OutcomeRecord
Sys64.open_outcome(...)
Sys64.resolve_outcome(...)
needs_salvage
reinforces
salvage_priority
reinforcement_applied
outcome_resolved
```

## Mining Verdict

Brunel's `OutcomeRecord` should not be copied wholesale.

It should be mined for concepts only.

## Concepts Worth Migrating Later

```text
pending outcome
resolved outcome
score
observed flags
salvage priority
reinforcement marker
outcome evidence events
```

## Concepts To Avoid Copying Directly

```text
state enum names
mode enum names
Courthouse prototype class shape
Sys64 in-memory storage shape
hardcoded score semantics
prototype judge names
```

## ARCHEngine Mapping

Current ARCHEngine consequence layer:

```text
ConsequenceRecord
ConsequenceChain
```

Possible future mapping:

```text
OutcomeRecord.score          -> consequence_score or outcome_score
OutcomeRecord.needs_salvage  -> remediation_required
OutcomeRecord.reinforces     -> reinforces_behavior
salvage_priority             -> remediation_priority
observed_flags               -> evidence_ids or evidence_markers
```

## Boundary

Do not wire this yet.

The next code should not call Brunel.
The next code should not import Brunel.
The next code should not change continuity packets.
The next code should not write storage.

## Next Safe Brick

```text
B3H — Consequence Outcome Score Audit
```

Scope:

```text
Audit score/remediation semantics before adding fields to ConsequenceRecord.
No code yet.
```
