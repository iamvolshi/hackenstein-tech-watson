# ARCHEngine Architecture Diagram

**AR-K3N-J1N | ARCHE-V13: The Impossible Engine**

---

## System Overview

ARCHEngine is a sovereign behavioral engine that turns code into human-compatible behavior. It operates as a pipeline with clear stages, governance boundaries, and persistent cognitive structures.

---

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           ARCHEngine Runtime                                 │
│                                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐                  │
│  │   Cartridge  │───▶│ Constitution │◀───│   Governance │                  │
│  │  (Persona)   │    │   (Floor)    │    │  (Tribunal)  │                  │
│  └──────────────┘    └──────────────┘    └──────────────┘                  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Turn Processing Pipeline (The Spine)

```
RAW INPUT / EXPERIENCE
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  1. SENSORS / RAW INPUT                                                     │
│     - Observation frame from user/environment                                │
│     - RawInputFrame: packet_id, raw_input, source, timestamp                │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  2. PACKET BROKER                                                            │
│     - Turns observed input into engine-facing packets                       │
│     - PacketBrokerFrame: packet_id, broker_data                             │
│     - Signal shaping with cartridge dynamics (CD5)                          │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  3. LANGUAGE LAYER                                                           │
│     - Normalizes language, translation, cross-lingual input                 │
│     - LanguageFrame: packet_id, language, translated, content               │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  4. MDSA / OBSERVATION SUBSTRATE                                            │
│     - Sniffers detect events (passive observation)                          │
│     - DetectedEvent, SnifferReport, TriageDecision                          │
│     - Attention assignment and resource allocation                          │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  5. CHAMBER / LORDS                                                          │
│     - Domain positions from Lords (Perception, Recall, Social, etc.)        │
│     - LordOpinion: weighted positions from each domain                       │
│     - ChamberFrame: handoff frame for downstream processing                 │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  6. JUDGMENT + PRESSURE                                                      │
│     - Pressure structures and packets                                        │
│     - PressureFrame: pressure signals from Chamber opinions                  │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  7. WHISPERERS                                                               │
│     - Long-horizon pressure influences                                       │
│     - Ego (stability), Novelty (adaptation), Drift (mismatch pressure)       │
│     - WhispererField: adjustments to pressure stack                         │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  8. TRIBUNAL + GOVERNANCE                                                    │
│     - Admissibility, Municipal Code compliance, authority recommendations   │
│     - TribunalVerdict: admissible, municipal_code, recommendations          │
│     - StateModeAuthority: posture and authority container                    │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  9. CORE / COREdinator                                                       │
│     - Coordinates admissible evidence, assembles action                      │
│     - CoreContext: tribunal_verdict, state_mode_authority, evidence          │
│     - ResponseSeed: assembled seed for downstream cognition                 │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  10. TRUST BALANCER                                                          │
│      - Resource/escalation governance, routing decisions                    │
│      - TrustBalanceDecision: route, model_class, routing_weight              │
│      - Quartermaster: resource posture decisions                             │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  11. ROUTING BRIDGE + FREEMAP                                               │
│      - Model/routing catalog support                                         │
│      - FreemapChoice: model selection from catalog                          │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  12. MODEL CANDIDATE                                                         │
│      - LLM generates candidate response                                     │
│      - ModelResult: candidate_response, metadata                            │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  13. DELIVERY ROOM                                                           │
│      - Expression shaping, gating, pacing, caching                           │
│      - MetroGnome: rhythm, pacing, length, pauses                            │
│      - Midwife: tone, clarity, softness, timing                              │
│      - ExpressionGate: release valve for paced expression                   │
│      - SidePlate: holds deferred thought for later re-entry                  │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  14. ARCHIVE                                                                 │
│      - Outcome/archive path                                                  │
│      - ArchiveSnapshot: evidence, seed_updates, failed_paths                 │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  15. MEANING → MYTH → SEEDS                                                  │
│      - MeaningRecord: candidate significance                                 │
│      - MythRecord: stabilized narrative assumptions                           │
│      - AsyncSeed: persistent cognitive objects                               │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  16. CHRONOLOGY (Event Timeline)                                             │
│      - ChronologyEvent: inert record of something that happened              │
│      - EventChain: ordered chain of events                                   │
│      - Timeline: read-only timeline entries                                  │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  17. CONSEQUENCE ENGINE                                                      │
│      - ConsequenceRecord: what changed because an event happened             │
│      - ConsequenceChain: ordered chain of consequences                       │
│      - ConsequenceTimeline: read-only consequence timeline                   │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  18. CONTINUITY HANDOFF PACKET                                               │
│      - ContinuityHandoffPacket: compact packet from spine outputs            │
│      - Carries optional chronology timeline                                  │
│      - ContinuityConsumer: downstream consumer view                          │
└─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  19. CONTINUITY PUBLIC API BOUNDARY                                          │
│      - Public API boundary prevents internal leakage                         │
│      - Only exports through backend.arche.continuity facade                  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Component Architecture

### Core Governance Layer

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        CONSTITUTION (Engine Floor)                           │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │ AC-001: Human Agency Is Primary                                        │  │
│  │ AC-002: Unknown Is Valid                                               │  │
│  │ AC-003: No Fabricated Certainty                                        │  │
│  │ AC-004: Bounded Authority                                              │  │
│  │ AC-005: Memory Serves Continuity, Not Control                          │  │
│  │ AC-006: Governance Outranks Persona                                     │  │
│  │ AC-007: Observe And Report                                             │  │
│  │ AC-008: Baseline Is The Floor State                                    │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                              ▲                                                │
│                              │ Cartridges cannot modify                       │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Packet System

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        PACKET FAMILIES                                       │
│                                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │   RAW INPUT  │  │  ENGINE PKT  │  │    SYS64     │  │   OUT128     │   │
│  │   (input)    │  │  (shared)    │  │  (control)   │  │  (output)    │   │
│  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘   │
│                                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │   CONF256    │  │   TRUST128   │  │ PRESSURE128  │  │   STATE128   │   │
│  │  (config)    │  │  (trust)     │  │  (pressure)  │  │   (state)    │   │
│  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘   │
│                                                                              │
│  Packet Broker → Signal Shaping (CD5) → Channel Dynamics → Sends            │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Chamber / Lords System

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        CHAMBER / LORDS                                       │
│                                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │  PERCEPTION  │  │    RECALL    │  │    SOCIAL    │  │    THREAT    │   │
│  │   Lord       │  │   Lord       │  │   Lord       │  │   Lord       │   │
│  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘   │
│                                                                              │
│  ┌──────────────┐  ┌──────────────┐                                           │
│  │    REWARD    │  │    REASON    │                                           │
│  │   Lord       │  │   Lord       │                                           │
│  └──────────────┘  └──────────────┘                                           │
│                              │                                                │
│                              ▼                                                │
│                    LordOpinion (weighted positions)                          │
│                              │                                                │
│                              ▼                                                │
│                    ChamberFrame (handoff frame)                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Governance / Tribunal System

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    GOVERNANCE / TRIBUNAL                                     │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                      Municipal Code                                   │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                │  │
│  │  │ Base Code    │  │   Chapter    │  │    Stack     │                │  │
│  │  │ (engine)     │  │ (cartridge)  │  │  (combined)  │                │  │
│  │  └──────────────┘  └──────────────┘  └──────────────┘                │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                              │                                                │
│                              ▼                                                │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    Tribunal Authority                                 │  │
│  │  MemberView → Posture → Authority Aggregation                        │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                              │                                                │
│                              ▼                                                │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    Tribunal Verdict                                    │  │
│  │  Admissible? | Municipal Code | Recommendations | Excluded          │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Delivery Room System

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        DELIVERY ROOM                                          │
│                                                                              │
│  Model Candidate                                                             │
│       │                                                                      │
│       ▼                                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │ MetroGnome   │  │   Midwife    │  │   Gate       │  │    Cache     │   │
│  │ (pacing)     │  │  (shaping)   │  │  (release)   │  │  (preserve)  │   │
│  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘   │
│       │                  │                  │                  │             │
│       └──────────────────┴──────────────────┴──────────────────┘             │
│                              │                                                │
│                              ▼                                                │
│                    Delivery Coordinator                                     │
│                              │                                                │
│                              ▼                                                │
│                    DeliveredExpression                                       │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Memory / Learning System

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    MEMORY / LEARNING PIPELINE                                │
│                                                                              │
│  Archive → Meaning → Myth → Seeds → Archive (loop)                          │
│     │         │       │       │         │                                   │
│     ▼         ▼       ▼       ▼         ▼                                   │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐                │
│  │ Archive │ │ Meaning │ │  Myth   │ │  Seed   │ │ Archive │                │
│  │ Snapshot│ │ Record  │ │ Record  │ │ Manager │ │ Trace   │                │
│  └─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘                │
│                                                                              │
│  Parallel Systems:                                                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                      │
│  │ Chronology   │  │ Consequence  │  │ Continuity   │                      │
│  │ (events)     │  │ (changes)    │  │ (handoff)    │                      │
│  └──────────────┘  └──────────────┘  └──────────────┘                      │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Data Flow Handoffs

The system uses explicit handoff helpers to maintain clean boundaries:

```
observation → chamber:              chamber_primitives/observation_handoff.py
chamber → pressure:                 pressure_from_chamber.py
pressure → whisperers:              whisperers_from_pressure.py
pressure → tribunal:                tribunal_from_pressure.py
state → tribunal authority:         tribunal_from_state.py
tribunal authority → verdict:       verdict_from_authority.py
tribunal → core:                    core_from_tribunal.py
core → trust:                       trust_from_core.py
trust → model:                      model_from_trust.py
model → delivery:                   delivery_from_model.py
delivery → archive:                 archive_from_delivery.py
archive → meaning:                  meaning_from_archive.py
meaning → myth:                     myth_from_meaning.py
myth → seed:                        seed_from_myth.py
seed trace → archive trace:         trace_archive_bridge.py
spine → continuity packet:          continuity_packet_from_state.py
continuity packet → consumer view:  continuity_consumer.py
```

---

## Package Structure

```
backend/arche/
├── ARCHEngine.py              # Main engine class and frame definitions
├── constitution.py            # Engine floor (immutable)
├── packets/                   # Packet family modules
│   ├── raw_input.py
│   ├── engine_packet.py
│   ├── sys64.py
│   ├── out128.py
│   └── ...
├── observation/               # MDSA substrate
│   ├── detected_event.py
│   ├── sniffer_report.py
│   └── triage_decision.py
├── chamber_primitives/        # Chamber/Lords
│   ├── domains.py
│   ├── lord_opinion.py
│   └── chamber_frame.py
├── governance_primitives/     # Tribunal/Governance
│   ├── municipal_code_rule.py
│   ├── verdict.py
│   └── posture.py
├── delivery_primitives/       # Delivery Room
│   ├── beat.py
│   ├── gate.py
│   └── cache.py
├── meaning_primitives/        # Meaning/Myth
│   ├── impression.py
│   ├── myth.py
│   └── meaning_record.py
├── chronology/                # Event timeline
│   ├── event.py
│   ├── event_chain.py
│   └── timeline.py
├── consequence/               # Change tracking
│   ├── consequence.py
│   ├── consequence_chain.py
│   └── timeline.py
└── [facade files]             # Re-export only (no logic)
    ├── packet.py
    ├── attention.py
    ├── chamber.py
    ├── delivery_room.py
    ├── governance.py
    └── continuity.py
```

---

## Current Status

**Phase**: Phase 2 (First Pulse achieved)

**Working**: Minimal inert turn runner
- Boot validation
- No-op snapshots
- FullTurnTrace
- Initial turn pulse
- Turn runner smoke test

**Not Yet Implemented**:
- Cognition routing
- State selection
- Model calls
- Active behavior paths

---

## Key Design Principles

1. **One Concept = One Module**: No god files. Split when concepts grow.
2. **Facades for Coordination**: Facade files re-export only, no domain logic.
3. **Explicit Handoffs**: Clear boundaries between stages via helper modules.
4. **Constitutional Floor**: Cartridges modify above the floor, not the floor itself.
5. **Governance Outranks Persona**: Engine governance > cartridge identity.
6. **Inert Records First**: Build structure before adding behavior.
7. **Public API Boundaries**: Prevent internal leakage through strict boundaries.
