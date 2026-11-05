# MINIMAL BOOT SCREEN IMPLEMENTATION BLOCKER — EB14

Status: BLOCKED BY REPOSITORY SURFACE

Repository: ArchePersona/ARCHEngine
Branch: main

## Purpose

Determine whether the locked EB13 boot screen can be implemented in this repository.

## Result

The ARCHEngine repository does not currently expose a frontend surface.

Searches for common frontend entry points returned no implementation target:

```text
index.html
package.json
frontend
Vite
React
static HTML/CSS/JS app root
```

Because this repo is currently engine/backend/library shaped, EB14 should not force a frontend into it.

## Decision

Do not add frontend files to ARCHEngine until a frontend surface is explicitly created or the correct frontend repository is selected.

This preserves the repo boundary:

```text
ARCHEngine = engine/backend/library surface
Boot screen UI = frontend surface
```

## Locked EB13 Boot Screen

```text
ARCHEngine is online.

Choose a persona to begin.

BRUNEL  — Steady reasoning companion        AVAILABLE
PSYRENE — Expressive emotional companion    IN DEV
GALBUD  — Friendly everyday companion       IN DEV
CHIMERA — Create a new persona              IN DEV
```

## Required Frontend Target

A valid implementation target should include one of:

```text
index.html
package.json
src/App.*
app/page.*
pages/index.*
frontend/ directory
static/ directory
web app repo
```

## Implementation Handoff

When a frontend target exists, implement:

```text
GET /public/boot on load
render persona rows from payload
BRUNEL selectable
IN DEV rows disabled
CHIMERA last
no chat box before selection
no visible admin button
hidden admin gesture only if explicitly scoped
```

## Admin Rule

Admin access remains hidden.

Do not show:

```text
Admin Login
Settings
Diagnostics
Debug
Model Route
Logs
System Prompt
```

Allowed later patterns:

```text
Ctrl + Shift + A
long-press ARCHE mark for 5 seconds
protected /operator route
```

## EB14 Final Outcome

```text
EB14 does not implement UI in ARCHEngine because no frontend surface exists.
The correct next move is either:
1. point to the frontend repo, or
2. create a dedicated frontend shell repo/surface.
```

## Recommended Next Brick

```text
EB15 — Frontend Target Selection
```

Scope:

```text
Identify the repo/surface where the boot screen belongs.
No code unless the target is confirmed.
```
