# Basket: Brunel Excavation

Brunel is now treated as an internal scrapyard / fossil bed for ARCHEngine.

Rule: preserve useful bones, not accidental demo coupling.

## First-Pass Finds

### 1. Courthouse Shadow

Source: `ArchePersona/brunel/backend/arche/courthouse.py`

Already ported to ARCHEngine as:

```text
backend/arche/courthouse_shadow.py
```

Useful bones:

```text
IngredientBasket
CandidateResponse / CandidateEnvelope
CourthouseVerdict
OutputGate / deterministic final check
Sys64 compact event evidence
OutcomeRecord consequence opening
```

Status: ported as inert observational scaffold.

### 2. Delivery Policy

Source: `ArchePersona/brunel/backend/arche/delivery_policy.py`

Useful bones:

```text
PacingProfile
EndingStyle
CertaintyStyle
QuestionPolicy
DeliveryPolicy
build_delivery_policy(...)
```

Why it matters:

Delivery policy is not styling. It is behavior landing control: density, pacing, question behavior, certainty, warmth, humor, intensity, and ending style.

Recommended ARCHE destination:

```text
backend/arche/delivery_policy.py
```

Status: should port as inert deterministic scaffold.

### 3. Expression Gate + Response Envelope

Source: `ArchePersona/brunel/backend/arche/delivery.py`

Useful bones:

```text
GateSeverity
GateFinding
GateResult
ResponseEnvelope
DeliveryResult
ExpressionGate
split_into_beats
build_response_envelope
```

Why it matters:

The response does not go straight from LLM to user. It goes through a deterministic final gate and a human-paced delivery envelope.

Recommended ARCHE destination:

```text
backend/arche/delivery_room.py
```

Status: should port after delivery policy.

### 4. Memory Manager / Continuity Layers

Source: `ArchePersona/brunel/backend/arche/memory_manager.py`

Useful bones:

```text
MemoryCandidate
PresearchBuffer
extract_recall_terms
should_presearch
update_session_continuity
assemble_prompt_memory_context
continuity_synopsis
conversation_archive
context_pages
topic_entropy candidates
```

Why it matters:

This is not just memory. It is live recall preparation, synopsis maintenance, archive shaping, and prompt-safe memory assembly.

Recommended ARCHE destination:

```text
backend/arche/memory_manager.py
```

Status: strong candidate. Needs careful port because it mutates session state.

### 5. Core Response Seed

Source: `ArchePersona/brunel/backend/arche/core.py`

Useful bones:

```text
ResponseSeed
validate_chat_input
normalize_legacy_signals
generate_response_seed
apply_delivery_to_session
```

Why it matters:

The Core should not call the LLM or write final public language. It should assemble a private response seed: flags, chips, agent signals, tribunal result, state/mode, memory presearch, mediator posture, delivery policy, prompt ingredients, and packet broker summary.

Recommended ARCHE destination:

```text
backend/arche/core_seed.py
```

Status: strong candidate, but should be adapted after the new packet/event/registry foundations settle.

### 6. Mediator Posture

Source: `ArchePersona/brunel/backend/arche/mediator.py`

Useful bones:

```text
MediatorPosture
Mediator.build_posture(...)
threshold_execution
steady_protective
continuity_support
focused_workbench
relational_grounded
baseline_present
```

Why it matters:

Mediator converts internal readings into one compact response posture. It prevents dumping raw state, mode, signal, memory, and pressure values into delivery.

Recommended ARCHE destination:

```text
backend/arche/mediator.py
```

Status: should port as deterministic scaffold.

### 7. Packet Broker Trim Layer

Source: `ArchePersona/brunel/backend/arche/packet_broker.py`

Useful bones:

```text
BrokerPacket
BrokerSummary
volume semantics
message_received
file_context_attached
large_context_block
heat_marker
course_correction
technical_work
relational_context
short_directive
bounded signal_trim
```

Why it matters:

This is a crude but useful bridge between raw typed telemetry and agent signal pressure. However, modern ARCHE doctrine says Packet Broker should observe, normalize, timestamp, packetize, and forward — not interpret meaning.

Recommended handling:

Split it.

```text
Packet Broker keeps raw observation events.
Sniffers own interpretation like heat_marker / technical_work.
Triage or pressure layer owns signal trim.
```

Status: do not port directly. Salvage event taxonomy and volume/trim idea into the Basket.

## Current Port Priority

```text
1. delivery_policy.py
2. mediator.py
3. delivery_room.py
4. memory_manager.py
5. core_seed.py
6. packet_broker taxonomy split
```

## Important Doctrine

Brunel is a cartridge/demo fossil.

ARCHEngine is the machine.

Bring over bones, not demo entanglement.
