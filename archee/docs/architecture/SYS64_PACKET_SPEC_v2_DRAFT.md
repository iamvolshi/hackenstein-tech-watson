# SYS64 Packet Spec v2 — Draft Audit

Status: DRAFT. Architecture audit only. Do not implement from this file until locked.

Purpose: reconcile the older Sys64 packet work with the current ARCHEngine architecture language.

Current rule: preserve the good physics, revise the byte layout before deployment.

---

## Core Principle

SYS64 is the continuity substrate.

sys64 packets are the carrier format.

The packet is the center of gravity. Subsystems do not create parallel event universes. They mark, weigh, advise, judge, act, and learn against the packet.

---

## CAN-Bus Style Frame Rule

A sys64 packet has a header and a payload.

The header is separate from the 64-byte payload.

The 64 bytes belong to the SYS64 payload only.

Header fields are structural transport/correlation metadata. They are not decision content and should not consume payload bytes.

---

## Subway / Train Model

Decision and outcome are asynchronous siblings.

They are not independent objects.

They are two directions on the same SYS64 track.

```text
Decision train outbound
<same Packet ID / sequence spine>
Outcome train inbound
```

The Packet ID / sequence spine is mandatory. No outcome may be accepted or merged unless it correlates to the originating decision packet.

---

## Current Operational Flow

```text
Input
↓
Packet Broker creates SYS64/sys64 packet
↓
Sniffers inspect packet slots
↓
Sniffers flip binary detection slots 0 → 1
↓
Triage passes flagged packet forward for now
↓
The Chamber receives packet
↓
The Lords inspect packet flags and weight significance 1 → 9
↓
Whisperers attach piggyback flags / suggestions
↓
Tribunal judges
↓
State / Mode pressure resolves
↓
COREdinator acts
↓
Outcome train returns asynchronously
↓
Packet ID / sequence correlates outcome to decision
↓
Learning / Archive
```

---

## Authority Boundaries

### Packet Broker

Owns packet creation.

Does not interpret meaning.

Does not judge.

Does not assign Lord weights.

### Sniffers

Own binary detection only.

They inspect packet slots and flip detection values from 0 to 1.

They do not create standalone DetectedEvent objects.

They do not assign 1–9 significance weights.

They do not judge.

### The Lords

Own domain opinion and significance weighting.

They receive packet flags and may weight significance from 1 to 9.

They are domain authorities, not system authorities.

Initial Lords:

```text
Lord Perception
Lord Recall
Lord Reason
Lord Threat
Lord Social
Lord Reward
```

Old term mapping:

```text
Agents → The Lords
Agent signals → Lord signals / Lord weights
Agent outcome deltas → Lord outcome deltas
```

### Whisperers

Own piggyback flags and trim suggestions.

They do not directly change Lord weights.

They do not judge.

They advise the Tribunal through packet-attached piggyback recommendations.

Old term mapping:

```text
Whisperer weights → Whisperer piggyback influence / suggestions
Whisperer outcome weights → Whisperer recommendation credibility deltas
```

### Tribunal

Owns judgment.

The Tribunal weighs packet flags, Lord opinions, Whisperer piggybacks, pressure, and governance constraints.

Old term mapping:

```text
Judgment Engines → deprecated
Judgment → Tribunal responsibility
```

### COREdinator

Acts only after authority is resolved.

---

## Existing v1 Packet Structure Found in Prior SYS64 Work

Older v1 packet work defines a 64-byte payload format:

```text
Payload bytes 0–31   Decision packet / Sys32
Payload bytes 32–63  Outcome feedback packet / Sys64 completion
```

Older decision half:

```text
0–2    Sequence number
3–10   Timestamp
11     State + Mode
12–17  Agent signals current + peak
18     Tribunal flags
19–21  Whisperer weights
22–23  Topic + memory location
24–26  Whisperer pressure pots
27     Archetype + Mood
28     Confidence + Trust
29     Emotional timing pressure + Entropy
30–31  User input text ID
```

Older outcome half:

```text
32–34  Sequence echo
35     Outcome score
36–41  Agent outcome weights
42–44  Whisperer outcome weights
45     State transition feedback
46     Mode transition feedback
47–49  Rule violations detected
50–51  User satisfaction signal
52–63  Reserved feedback expansion
```

---

## v2 Audit: Header Reclaim

Timestamp and packet correlation are structural metadata, not decision content.

Locked v2 direction:

```text
Frame Header — outside the 64-byte payload
- Packet ID / sequence spine
- Timestamp
- Phase / direction
- TTL
- Source / origin
- Integrity check if retained

64-byte SYS64 Payload
- Decision Train
- Outcome Train
```

Decision Train payload:

```text
- State
- Mode
- Sniffer flag slots
- Lord signal / weight slots
- Tribunal flags
- Whisperer piggybacks
- Pressure pots
- Memory refs
- Archetype / mood
- Confidence / trust
- Timing pressure / entropy
- User input reference
```

Outcome Train payload:

```text
- Packet ID / sequence echo if needed for redundancy
- Outcome score
- Lord outcome deltas
- Whisperer recommendation credibility deltas
- State transition feedback
- Mode transition feedback
- OutputGate / rule violation feedback
- User satisfaction signal
- Learning / archive reference
```

Moving timestamp and packet correlation into the header reclaims decision-payload space.

Packet ID / sequence in the header is mandatory. Outcome correlation must not depend only on payload content.

---

## Open Questions Before Implementation

1. Exact header fields and byte widths.
2. Is Packet ID separate from sequence, or does sequence continue acting as packet correlation spine?
3. Does timestamp remain full uint64 microseconds, or can it be compressed relative to session start?
4. Where do binary sniffer slots live inside the 64-byte payload?
5. Do Lord weights replace older current+peak agent fields directly, or do current+peak survive?
6. Do Whisperer piggybacks need signed byte fields, bit flags, or both?
7. Does CRC/integrity belong in the transport header for Python prototype, production C/Rust, or both?
8. How does the 200ms TTL get represented: header field, runtime metadata, or external scheduler only?

---

## Do Not Build Yet

Implementation is paused until v2 answers the open questions above.

Next concrete work:

```text
1. Lock exact header fields.
2. Preserve 64-byte payload discipline.
3. Map sniffer binary slots.
4. Rename old Agent fields to Lord fields where structurally correct.
5. Reconcile Whisperer piggybacks vs older Whisperer weight fields.
6. Lock outcome train fields.
```
