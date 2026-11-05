# CONSEQUENCE OUTCOME SCORE AUDIT — B3H

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Define score semantics before adding any score field to ConsequenceRecord.

Audit only.

No code changes.

## Source Context

Brunel prototype source:

```text
ArchePersona/brunel/backend/arche/courthouse.py
```

Relevant mined idea:

```text
OutcomeRecord.score
```

## Decision

Do not copy Brunel's 1-9 score scale directly into ARCHEngine yet.

Use the Brunel score as evidence that a consequence/outcome record may eventually need an evaluative result field.

## Proposed ARCHE Semantics

Future field name should avoid vague scoring language until usage is proven.

Candidate future names:

```text
outcome_score
consequence_score
result_score
```

Preferred for next design:

```text
outcome_score
```

Reason:

```text
The score evaluates an observed outcome, not the consequence object itself.
```

## Proposed Range

Do not lock the range in code yet.

Audit recommendation:

```text
0 = pending / unknown
1-4 = negative outcome requiring review
5 = neutral / mixed
6-9 = positive outcome / reinforced behavior
```

## Boundary

This audit does not add fields.

No runtime scoring.
No automatic consequence inference.
No storage.
No continuity wiring.
