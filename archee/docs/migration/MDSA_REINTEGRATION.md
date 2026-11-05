# MDSA Reintegration

Status: architectural correction / lineage note

## Purpose

This note restores MDSA to the ARCHEngine map.

MDSA is not a side project, old demo artifact, or separate architecture branch. MDSA is the observation substrate of ARCHEngine.

In current repo terms, MDSA is represented primarily by:

```text
Packet Broker
Attention
Sniffers
Triage
Signal traces
```

Those pieces should be understood as the engine's multi-dimensional signal intake layer.

## Core Definition

MDSA means Multi-Dimensional Signal Architecture.

Its job is to observe input streams, detect meaningful change across multiple dimensions, reduce those observations into compact signals, and feed downstream engine layers.

MDSA does not decide final meaning.
MDSA does not execute behavior.
MDSA does not govern action.

MDSA observes, detects, compresses, and reports.

## ARCHEngine Role

MDSA answers the foundational engine question:

```text
How does ARCHE know something changed?
```

Without observation, there is no signal.
Without signal, there is no state delta.
Without state delta, there is no meaning update.
Without meaning update, there is no identity reconciliation.
Without identity reconciliation, continuity cannot be preserved.

Therefore:

```text
MDSA is engine-critical.
```

## Corrected Engine Stack

```text
Raw Input / Experience
        ↓
MDSA
Observation substrate
        ↓
Packet / Signal Layer
Compact observed change
        ↓
Attention / Triage
Signal priority and routing
        ↓
Chamber / Lords
Domain-specific weighted positions
        ↓
Whisperers
Long-horizon pressure and drift signals
        ↓
Tribunal
Arbitration
        ↓
Core
Coordinated response seed
        ↓
Trust Balancer / Quartermaster / Routing
Resource and model governance
        ↓
Delivery / OutputGate
Expression shaping and leakage protection
        ↓
Archive / Myth / Seeds
Continuity, learning, meaning, and future influence
```

## Boundary Rule

MDSA should remain observational.

Sniffers detect.
Triage prioritizes.
Chamber/Lords interpret within domains.
Whisperers apply long-horizon pressure.
Tribunal arbitrates.
Core coordinates.

Do not collapse these jobs into one layer.

## Relation To Older MDSA Handoffs

Older MDSA handoffs described:

- passive sniffers
- stateless translators
- compact token IDs
- weighted flags
- broadcast-style signal buses
- feedback-loop adaptation
- cognitive input observation

Those concepts are lineage documents for this repo's observation path.

The current code does not need to reproduce every older MDSA implementation detail directly, but it should preserve the core architectural principle:

```text
Observe out-of-band.
Emit compact signals.
Let downstream layers interpret and govern.
```

## One-Line Lock

```text
MDSA lets ARCHE see.
```
