# Basket Pattern: Event Bus

## Grabbed From

- AutoGen topic/subscription architecture
- Celery message broker model
- General pub/sub and event-driven systems

## What To Steal

The useful idea is not a framework dependency. The useful idea is loose coupling.

Instead of wiring every ARCHE subsystem directly to every other subsystem, ARCHE can emit typed events and allow interested modules to subscribe.

```text
Observable Packet Created
↓
Event Bus
↓
Novelty Sniffer
Contradiction Sniffer
Memory Manager
Threat Engine
Social Engine
Reward Engine
Archive Writer
```

## ARCHE Translation

Use the event bus as the nervous-system signal layer after Packet Broker normalization.

Packet Broker remains dumb:

```text
observe → normalize → timestamp → packetize → emit
```

The Event Bus handles distribution:

```text
emit(packet.created)
fan out to subscribers
collect responses where needed
preserve audit trail
```

## Candidate Event Types

```text
packet.created
memory.hit
memory.miss
contradiction.detected
novelty.detected
threat.flagged
social.shift
reward.signal
state.pressure_changed
mode.requested
tribunal.vote_cast
trust.route_requested
delivery.rewrite_requested
archive.lesson_candidate
```

## Why It Helps

This prevents ARCHEngine from becoming a pile of hardcoded calls. New sniffers, judgment engines, and background services can attach without rewriting the core pipeline.

## Risks

- Event soup with no ownership.
- Too much async behavior during a live user turn.
- Silent subscribers changing behavior invisibly.

## ARCHE Rule

Every behavior-affecting event must be traceable by COURTHOUSE SHADOW.

No ghost influence.

## Promotion Test

This graduates only if it makes new modules easier to add without making behavior harder to explain.
