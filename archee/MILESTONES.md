# ARCHEngine Milestones

## persona-state-modulation-2026-07-17-1739

**Date:** 2026-07-17 17:39 ET

**Purpose:** Remove the obsolete PersonaDefinition abstraction and align cartridge-owned state behavior with ARCHEngine's signal-processing architecture.

### Architecture Decision

Communication State defines relational posture and signal-regulation conditions.

The Persona Cartridge owns stable identity plus persona-specific state modulation and boundaries.

The wider signal-processing chain owns noise floors, gates, compressors, expanders, limits, pressure, weighting, timing, routing, accumulation, and readiness.

The Drift Whisperer owns drift detection and correction.

Prompt Assembly no longer treats pacing as a cartridge-level expression directive.

### Implementation

- Added `PersonaStateModulation` to `backend/arche/cartridge.py`
- Added cartridge-owned `state_modulations`
- Added `modulation_for_state()`
- Removed direct `pacing` configuration and prompt injection
- Renamed `humor_posture` to `humor_boundary`
- Renamed `warmth_posture` to `warmth_boundary`
- Renamed packet metadata `definition_applied` to `modulation_applied`
- Updated ARCHEngine and prompt assembly consumers
- Deleted `backend/arche/persona_definition.py`
- Updated cartridge schema from `0.3.0` to `0.4.0`
- Changed manifest key from `persona_definitions` to `state_modulations`

### Compatibility

- No production cartridge used `persona_definitions`
- No external code depended on `PersonaDefinition`
- No caller depended on `PersonaDefinitionError`
- No migration loader was required

### Validation

- Targeted tests: 17 passed
- One targeted test encountered the known Windows `tmp_path` permissions issue
- Full suite: 527 passed, 38 known Windows `tmp_path` permission errors
- No refactor regression identified
