# BOOT SCREEN UI CONTRACT — EB13

Status: ACTIVE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Define the public boot screen UI contract before any frontend implementation.

EB13 is contract only.

No frontend code.
No API changes.
No model calls.
No persona behavior.
No signal controls.
No admin implementation.

## Locked Boot Screen Principle

```text
Public boot screen = persona selection.
Admin/operator access = hidden gesture or protected route.
```

The public boot screen must not expose admin login, system internals, diagnostics, model routing, or protected engine details.

## Primary Boot Screen Copy

```text
ARCHEngine is online.

Choose a persona to begin.
```

## Persona Order

```text
BRUNEL
PSYRENE
GALBUD
CHIMERA
```

CHIMERA appears last.

## Persona Rows

```text
BRUNEL  — Steady reasoning companion        AVAILABLE
PSYRENE — Expressive emotional companion    IN DEV
GALBUD  — Friendly everyday companion       IN DEV
CHIMERA — Create a new persona              IN DEV
```

## Row Behavior

### BRUNEL

```text
status: AVAILABLE
action: selectable
on select: POST /public/select-persona { "persona_id": "brunel" }
expected result: chat_enabled true
```

### PSYRENE

```text
status: IN DEV
action: disabled
on select: no public load
optional message: That persona is in development.
```

### GALBUD

```text
status: IN DEV
action: disabled
on select: no public load
optional message: That persona is in development.
```

### CHIMERA

```text
status: IN DEV
action: disabled
on select: no public load
optional message: Persona creation is in development.
```

## Layout Rules

Mobile-first layout:

```text
centered brand/title
short boot message
stacked persona rows
large tap targets
no chat input before persona selection
no visible admin button
```

Desktop layout:

```text
same information
centered panel or card
no extra navigation required
```

## Public State Rules

Before cartridge selection:

```text
requires_persona_selection: true
chat_enabled: false
active_cartridge: null
chat input hidden or disabled
persona list visible
```

After BRUNEL selection:

```text
requires_persona_selection: false
chat_enabled: true
active_cartridge: brunel
persona selection may collapse or transition into chat
```

Unavailable personas:

```text
visible but disabled
status shown as IN DEV
no cartridge load
no chat enablement
```

## Hidden Admin Rule

Admin/operator access must not appear as a visible boot-screen option.

Allowed future access patterns:

```text
keyboard: Ctrl + Shift + A
mobile: long-press ARCHE mark for 5 seconds
protected route: /operator or /admin with server-side auth
```

If hidden access is triggered, the public boot screen may open an operator access panel.

Operator panel copy:

```text
Operator Access
Enter admin key
```

Do not implement admin access in this contract.

## Do Not Show

The public boot screen must not show:

```text
Admin Login
Debug
Diagnostics
System Prompt
Model Route
Governance Internals
Constitution Internals
Municipal Code Internals
Tribunal
Pressure
Whisperers
Logs
Raw JSON
```

## Public API Dependency

The boot screen reads:

```text
GET /public/boot
```

The boot screen selects:

```text
POST /public/select-persona
```

The boot screen should not use:

```text
POST /public/empty-input
```

except as a defensive fallback if input somehow arrives before cartridge selection.

## Accessibility Rules

Minimum accessibility expectations:

```text
all persona rows keyboard reachable
disabled rows marked disabled
status labels readable as text
hidden admin gesture not required for normal use
no color-only status meaning
```

## EB13 Final Contract

```text
Boot screen is simple persona selection.
BRUNEL is the only available launch option.
PSYRENE, GALBUD, and CHIMERA are visible as IN DEV.
CHIMERA is last.
Admin is hidden, not advertised.
No chat box appears before persona selection.
```
