# Basket: Cartridge Runtime Bridge Gap

## Status

Archaeology note. Do not implement blindly.

## Discovery

ARCHEngine currently has two cartridge surfaces:

```text
backend/arche/cartridge.py
```

and

```text
backend/arche/ARCHEngine.py
```

The first now carries optional cartridge-owned meaning sections:

```text
values
disposition
mythology
culture
preferences
boundaries
relationships
goals
```

The second has an older local `Cartridge` runtime descriptor used by `RuntimeConfig`, `_normalize_cartridge()`, `load_cartridge()`, and `assemble_runtime()`.

## Current Gap

The meaning-section cartridge descriptor does not yet clearly flow into the runtime cartridge slot.

This should not be solved by flattening the two surfaces or deleting either one.

## Likely Direction

Small compatibility bridge only:

```text
CartridgeDescriptor
↓
ARCHEngine runtime cartridge slot
↓
assemble_runtime()
```

The bridge should preserve inert meaning material without executing persona behavior, importing Brunel, calling models, or changing boot behavior.

## Guardrails

Do not introduce:

```text
DispositionEngine
DispositionManager
DispositionSurface
```

Do not merge unrelated cartridge concepts.

Do not make cartridges execute.

Do not make ARCHEngine depend on any persona implementation.

## Why It Matters

Persona Cartridge ownership is now doctrinally clear:

```text
values
disposition
mythology
culture
preferences
boundaries
relationships
goals
```

Those sections need a safe path into seed/prompt preparation later, but the runtime bridge should remain inert and null-safe.
