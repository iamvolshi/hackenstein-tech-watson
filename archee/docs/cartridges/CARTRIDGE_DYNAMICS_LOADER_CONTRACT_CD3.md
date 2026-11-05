# CD3 — Cartridge Dynamics Loader Contract

**Status:** Contract / not runtime behavior  
**Scope:** Cartridge dynamics loading boundary  
**Depends on:** `PACKET_BROKER_CARTRIDGE_DYNAMICS_CONTRACT.md`, `backend/arche/cartridge_dynamics.py`  
**Runtime activation:** None  

## Purpose

CD3 defines how ARCHEngine should safely recognize, resolve, and return cartridge dynamics profiles.

The loader exists so the engine can ask:

```text
What dynamics profile should this cartridge run with?
```

without hardcoding behavior into Core, public boot, prompt assembly, or the Packet Broker.

This is a loader contract only. It must not make the system more expressive by itself.

## Locked Hierarchy

```text
ARCHEngine runs the machinery.
Cartridge defines the dynamics.
Admin controls the live board.
```

Expanded:

```text
Cartridge populates values.
Loader resolves values.
Packet Broker shapes packet intensity.
Core coordinates authorized runtime.
Admin adjusts live operating levels.
Engine executes.
```

## Loader Responsibility

The loader should provide one narrow service:

```text
cartridge identity / descriptor
↓
CartridgeDynamicsProfile
```

The loader may resolve known dormant profiles such as:

```text
brunel-commercial → brunel_commercial_dynamics()
brunel-lab-rk     → brunel_lab_rk_dynamics()
psyrene           → psyrene_dynamics()
missing/unknown   → neutral fallback
```

## Non-Responsibilities

The loader must not:

- change public boot payloads
- activate persona behavior
- alter prompt assembly
- select state or mode
- influence Tribunal decisions
- route models
- expose private cartridge internals to public APIs
- apply admin overrides directly
- mutate cartridge defaults
- infer persona meaning beyond the registered profile

## Inputs

The loader should eventually accept one or more of:

```text
cartridge_id
cartridge descriptor
loaded cartridge metadata
explicit dynamics profile object
```

For CD4 implementation, a small string-based resolver is enough.

## Outputs

The loader returns a `CartridgeDynamicsProfile`.

The profile returned by the loader must always be safe to inspect internally and must always have a complete channel map.

Unknown or missing cartridge dynamics must return a neutral fallback profile, not `None`.

## Fallback Rule

Missing dynamics are not an error.

They mean:

```text
No custom cartridge dynamics are present.
Use neutral dynamics.
```

This preserves forward compatibility with old cartridges, public boot work, and ordinary persona loading.

## Profile Resolution Rule

Cartridge dynamics should be resolved by explicit identity, not guessed from tone or prompt text.

Allowed resolution sources, in order of preference:

1. explicit dynamics profile passed in
2. cartridge descriptor field
3. known cartridge id mapping
4. neutral fallback

The engine must not infer compressor values from personality prose.

## Neutral Dynamics Rule

Neutral dynamics must represent a stable, safe, low-surprise operating profile.

Neutral does not mean dead.

Neutral means no persona-specific signal dynamics are applied.

## Admin Override Boundary

The loader does not apply live admin overrides.

Admin override belongs to a later layer:

```text
Cartridge defaults
↓
Loader resolves profile
↓
Admin override layer may adjust live profile
↓
Packet Broker uses effective profile
```

This preserves the difference between cartridge truth and live board state.

## Public Safety Rule

Cartridge dynamics are internal runtime configuration.

They must not be included in public boot payloads, Selector Screen payloads, or public API responses.

Public users may see persona availability and safe descriptors.

They must not see:

- channel compressor settings
- signal weights
- threshold values
- send levels
- admin override state
- broker internals

## Test Requirements for CD4

CD4 should add tests proving:

1. BRUNEL Commercial resolves to a restrained BRUNEL profile.
2. BRUNEL Lab / RK resolves to a hotter continuity profile.
3. PSYRENE resolves to a more expressive profile.
4. unknown cartridge id returns neutral dynamics.
5. missing cartridge id returns neutral dynamics.
6. loader output is a `CartridgeDynamicsProfile`.
7. loader does not alter public boot payload behavior.
8. loader does not mutate returned profile defaults when called repeatedly.

## Suggested CD4 File

```text
backend/arche/cartridge_dynamics_loader.py
```

Suggested functions:

```python
resolve_cartridge_dynamics(cartridge_id: str | None) -> CartridgeDynamicsProfile
known_cartridge_dynamics() -> dict[str, Callable[[], CartridgeDynamicsProfile]]
```

Optional later helper:

```python
resolve_cartridge_dynamics_from_descriptor(descriptor: Mapping[str, Any]) -> CartridgeDynamicsProfile
```

## CD4 Constraint

CD4 may implement the loader and tests.

CD4 must not wire the loader into ARCHEngine runtime yet.

The loader should be importable and testable, but inert.

## Next Bricks

```text
CD4 — Loader implementation + tests
CD5 — Packet Broker primitive: accept packet, apply channel dynamics, return shaped signal
CD6 — Admin override primitive: live-board changes without mutating cartridge defaults
CD7 — Read-only internal diagnostics for current effective broker profile
```

## Locked Summary

```text
A cartridge is not a prompt.
A cartridge is the persona operating spec.
The loader resolves that operating spec safely.
Missing dynamics fall back to neutral.
Admin override comes later.
Runtime behavior does not change in CD3.
```
