# Behavior Wiring Clump 6 — Myth to Seed

Status: pending CI.

Boundary wired:

```text
MythRecord
        ↓
build_seed_from_myth / build_seed_trace_from_myths
        ↓
AsyncSeed + SeedEvidence + SeedTrace
```

Files added:

```text
backend/arche/seed_from_myth.py
tests/test_myth_seed_handoff.py
```

Important correction during clump:

```text
MythRecord does not expose theme, assumption, strength, or source_ids directly.
Those values live as statement, confidence, evidence_ids, and optional metadata.
```

Fix commits in this clump:

```text
90c049c0640ab60ca86d5ae8a872b2953f041841  add myth to seed helper
82d850dc7e8af9ec80f444741d18c7980c5a6bea  add myth seed handoff tests
7b371e4d3005618c5b8787ccc28a6824b71f6b24  align myth seed helper with MythRecord shape
28331a41d8d33f7438eb31fedb8290218057deae  align myth seed tests with MythRecord shape
```

Final clump commit before this note:

```text
28331a41d8d33f7438eb31fedb8290218057deae
```

CI status:

```text
Pending operator-visible Actions result.
```
