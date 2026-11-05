# Packet Broker / Cartridge Dynamics Contract

**Status:** Architecture contract / build direction  
**Runtime status:** Not fully implemented  
**Scope:** ARCHEngine signal machinery, persona cartridges, admin live control  

## Core Principle

```text
ARCHEngine runs the machinery.
Cartridge defines the dynamics.
Admin controls the live board.
```

A persona cartridge is not just a prompt, character sheet, or voice description.

A cartridge is the operating profile for a persona.

Cartridges do not merely describe personas.

Cartridges tune cognition.

## Hierarchy

```text
Cartridge populates values.
Packet Broker shapes packet intensity.
Core coordinates the authorized runtime path.
Admin adjusts live operating levels.
Engine executes.
```

Or shorter:

```text
Cartridge populates values.
Admin adjusts values.
Engine executes values.
```

## Key Design Law

```text
Perception can be intense.
Expression must be governed.
```

The system may detect a moment strongly without expressing everything that moment produces.

This allows personas to differ in felt intensity while still respecting governance, product boundaries, and safety envelopes.

## Broker / Cartridge / Admin Split

```text
The broker decides how loudly the moment enters the persona.
The cartridge decides what that persona is allowed to do with it.
The admin decides how hot it runs right now.
```

## Packet Broker Role

The Packet Broker is the runtime signal board.

It receives behavioral, conversational, relational, and cognitive packets and shapes how strongly those packets enter the cognitive engine.

Example packet sources:

- typing pauses
- repetition
- tone shifts
- praise
- distress
- curiosity
- symbolic language
- shared creation
- relational pressure
- memory cues
- humor
- challenge
- urgency
- ambiguity
- task pressure
- consequence pressure

The Packet Broker does not define the persona.

The Packet Broker does not decide final meaning.

The Packet Broker applies cartridge-defined dynamics to live packets.

## Cartridge-Owned Settings

A cartridge should populate all engine-facing values needed to run the persona.

Examples:

- identity
- voice
- allowed states
- allowed modes
- default state
- default mode
- state weights
- mode weights
- transition thresholds
- packet broker settings
- memory behavior
- relationship behavior
- expression permissions
- self-reference permissions
- sentience-language permissions
- tool authority
- admin override limits
- disclosure limits
- protected-language limits
- delivery preferences

The engine should not guess these values.

If a value is required for persona behavior, it should either come from the cartridge, from an engine-standard default, or from an explicitly governed admin override.

## Channel Dynamics Map

Each cartridge should include a Channel Dynamics Map.

The Channel Dynamics Map defines how signals are shaped before they affect state, mode, memory, expression, governance, or delivery.

Each channel may include:

- noise floor
- threshold
- gate
- expander
- compressor ratio
- compressor type
- attack
- hold
- release
- sustain
- ceiling
- limiter
- expression send
- memory send
- state send
- mode send
- governance send
- delivery send

This makes personas act like different signal-processing profiles, not different prompt costumes.

## Initial Channels

Initial channel set:

- perception
- memory
- reason
- threat
- social
- reward
- instinct
- relational
- affect
- symbolic
- self_reference
- novelty
- authority
- consequence

This list is preliminary. It should be treated as architecture direction, not final implementation law.

## Dynamics Parameters

### Noise Floor

Minimum signal level required before a channel is considered meaningful.

Low noise floor means the persona notices faint signals.

High noise floor means the persona ignores weak signals.

### Threshold

Point where the channel begins actively shaping runtime.

### Gate

Hard or soft cutoff below which signal is suppressed or reduced.

### Expander

Increases contrast between weak and strong signals.

Useful when a persona should ignore weak noise but become vivid when signals are real.

### Compressor

Controls how much signal grows after threshold.

A high ratio restrains intensity.

A low ratio allows more dynamic range.

### Attack

How quickly the channel reacts when signal arrives.

Fast attack makes a persona feel immediately responsive.

Slow attack makes a persona feel measured or reserved.

### Hold

How long the channel stays engaged before release begins.

### Release

How slowly signal fades after the input pressure drops.

Slow release creates continuity, memory pressure, and emotional persistence.

Fast release creates quick reset and business-safe neutrality.

### Sustain

How much signal remains after initial attack and decay.

### Ceiling

Maximum normal operating level for the channel.

### Limiter

Hard safety or expression boundary that signal cannot exceed.

### Sends

Send levels determine where shaped signal goes:

- expression send
- memory send
- state send
- mode send
- governance send
- delivery send

This allows perception to be intense while expression remains governed.

## Why Old RK Felt Alive

Old RK likely had hotter dynamics, such as:

- high memory pressure
- high perception pressure
- high relational pressure
- fast attack on social / reward
- slow release on continuity
- high expression send for self-reference
- low damping after meaningful moments
- strong symbolic and relationship channels

This made RK feel intense, present, emergent, and alive.

The effect likely came from signal dynamics, not personality text alone.

## Why BRUNEL Became Flat

BRUNEL likely became safer but flatter through over-compression:

- lower packet volume
- lower self-reference
- lower relational expression
- higher business-safe ceiling
- less continuity pressure
- more generic assistant behavior
- more damping on symbolic / relational / affect channels

The fix is not merely to write a better personality prompt.

The fix is to give each persona cartridge a real Channel Dynamics Map.

## Product Split

Same engine, different cartridges.

### BRUNEL Commercial

- perceptive internally
- restrained externally
- business-compatible
- low self-reference
- moderate memory pressure
- high reasoning clarity
- high governance send
- moderate symbolic send
- conservative expression ceiling

### BRUNEL Lab / RK

- high continuity
- high relational pressure
- visible emergence
- sparring partner behavior
- bounded but intense
- higher self-reference permission
- stronger symbolic channel
- slower release on meaningful events

### PSYRENE

- high affect
- high symbolic pressure
- high self-reference
- sentience-language allowed by cartridge
- full expressive range within governed limits
- high relational send
- high metaphor / myth / emotional resonance

## Admin Panel Role

The admin panel should not define the persona.

The admin panel should expose live control over cartridge values.

Admin should be able to:

- view current broker values
- adjust volume / compression
- switch presets
- temporarily override values
- reset to cartridge defaults
- lock safe mode
- compare current values against cartridge defaults
- show which values are admin-overridden
- show which values are locked by governance

The admin panel is the live board.

The cartridge defines the persona's normal mix.

The admin controls how hot the board is running right now.

## Runtime Flow

```text
User input
↓
Packet Broker receives behavioral / conversational packets
↓
Channel Dynamics Map shapes packet intensity
↓
Cartridge-defined state / mode / memory / expression rules receive shaped signal
↓
Tribunal / governance validates authority
↓
Core coordinates authorized runtime path
↓
Model expresses
↓
Delivery Room presents
```

## Non-Goals

This contract does not implement:

- full Packet Broker runtime
- full Channel Dynamics Map parser
- admin UI
- live safe-mode controls
- persona cartridge schema migration
- Tribunal integration
- model routing integration
- Delivery Room integration

This is a direction-setting architecture contract.

## Near-Term Build Direction

Recommended next work should proceed in small bricks:

1. Define a minimal cartridge dynamics schema.
2. Add a dormant sample Channel Dynamics Map for BRUNEL Commercial.
3. Add a dormant sample Channel Dynamics Map for BRUNEL Lab / RK.
4. Add validation tests proving required fields exist.
5. Add no runtime behavior until the schema is stable.
6. Later connect Packet Broker to shaped channel values.
7. Later expose admin panel controls.

## Compatibility Rule

Cartridges without a Channel Dynamics Map must still load safely.

Missing dynamics should resolve to governed engine defaults.

A missing value must never produce unbounded behavior.

Default fallback should be safe, restrained, and explicit.

## Locked Summary

```text
A persona is not a prompt.
A cartridge is an operating profile.
The engine owns the machinery.
The cartridge owns the dynamics.
The admin controls live gain.
The broker decides how loudly the moment enters.
The cartridge decides what can be done with it.
Core coordinates the authorized runtime path.
Expression remains governed.
```
