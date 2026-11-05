# Basket Pattern: Packet Families

## Status

Basket candidate. Strong promotion candidate.

## Core Idea

ARCHEngine should not force every internal signal into one packet shape.

Different behavioral objects have different information density, speed requirements, and storage needs.

```text
Small packets  = fast signaling
Medium packets = behavioral control objects
Large records  = memory, evidence, transcript, and lessons
```

This extends the existing Observable Packet / SYS64 / CIS64 idea rather than replacing it.

## Proposed Family

```text
ObservablePacket = raw normalized telemetry from Packet Broker
SYS64            = fast behavioral control signal
CIS64            = compact continuity / identity / state signal
MomentStamp64    = compact timestamp + moment identity marker
OUT128           = outcome and consequence packet
CONF256          = confidence and belief packet
TRUST128         = trust-state packet
PRESSURE128      = behavioral pressure packet
STATE128         = state/mode compressor packet
LESSON256        = distilled lesson candidate packet
ArchiveRecord    = full transcript, evidence, sidecars, and long-term memory
```

## Design Rule

The small packet should decide whether the machine needs to care.

The medium packet should explain what changed.

The large record should preserve the full story.

## Why This Helps

ARCHE is an attention-allocation architecture. Packet size should reflect attention cost.

A live turn should not require reading full transcripts or long explanations just to know whether something is risky, trusted, novel, contradictory, or emotionally sensitive.

## Core Split

```text
SYS64   = What is happening right now?
OUT128  = What happened because of what we did?
CONF256 = Why did we believe that?
TRUST128 = How much faith do we have?
Archive = What is the full story?
```

## Anti-Pattern

Do not cram everything into SYS64.

Do not shrink SYS64 just because outcome moves out.

If outcome moves into OUT128, use the freed SYS64 space for live control values such as confidence, trust, novelty, contradiction, risk, pressure, and routing hints.

## Promotion Test

Packet Families graduate if they make the engine faster, more explainable, and easier to debug without hiding behavioral influence.

No packet may affect behavior without being traceable by COURTHOUSE SHADOW.
