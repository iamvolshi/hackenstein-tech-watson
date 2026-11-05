# PEEP Architecture

## Purpose

PEEP is the execution-sensing layer for the ARCHETRON ecosystem.

PEEP observes operational reality and publishes normalized events onto the shared event bus.

It does not reason.
It does not build.
It does not govern.

**It sees.**

## Core Responsibility

PEEP converts observations from execution sources into normalized events.

Execution sources include:

- PowerShell
- IDEs
- Git
- Docker
- Browsers
- Test runners
- CI systems
- ARCHEMADA
- Future runtimes

Every source connects through an adapter.

PEEP owns the sensing layer—not the consumers.

## Ecosystem

PowerShell / IDE / Git / Docker / Browser / CI
        │
     Adapters
        │
      PEEP
        │
 Shared Event Bus
        │
ARCHERAT / GATEHOUSE / ERIE / ARCHE / CTRL TOWER

## Principles

1. Observe before controlling.
2. Normalize without losing provenance.
3. Keep adapters replaceable.
4. Publish events, not opinions.
5. Remain independent of consuming applications.
6. Report uncertainty explicitly.
