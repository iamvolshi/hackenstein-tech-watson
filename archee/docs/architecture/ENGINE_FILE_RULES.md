# ARCHEngine File Rules

Status: LOCKED

Purpose: prevent god files and keep the engine architecture readable, testable, and safe to grow.

---

# Core Rule

```text
No god files.
```

A file may coordinate a layer.

A file must not become the layer.

---

# File Ownership Rule

```text
One concept = one module.
```

Each module should own one clear engine concept.

Good examples:

```text
packets/sys64.py
packets/trust128.py
packets/pressure128.py
```

Bad examples:

```text
packet.py owns every packet family, broker receipt, trace, and spec.
```

---

# Facade Rule

Facade files are allowed.

A facade file may:

- preserve old import paths
- re-export public names
- document where real implementations live

A facade file may not:

- accumulate new logic
- become the dumping ground for related concepts
- hide multiple engine organs in one file

Example:

```text
backend/arche/packet.py
```

is allowed only as a compatibility facade for:

```text
backend/arche/packets/
```

---

# Split Trigger

A file should be split when it begins to own more than one engine responsibility.

Common warning signs:

- multiple unrelated dataclasses
- multiple packet families
- orchestration mixed with storage
- policy mixed with execution
- parsing mixed with interpretation
- public API mixed with internal state
- tests require importing unrelated concepts from one module

---

# Engine Organ Rule

Each major ARCHE organ should have a clear home.

Current examples:

```text
Constitution      -> constitution.py
Packets           -> packets/
Attention/MDSA    -> attention.py, future observation/
Lords             -> chamber.py, future chamber/
Whisperers        -> whisperers.py, future whisperers/
Meaning/Myth      -> meaning.py, future meaning/
Trust Balancer    -> trust_balancer.py
Delivery          -> delivery_room.py, future delivery/
Cartridges        -> cartridge.py, future cartridges/
```

When an organ grows, split it into a package before it becomes hard to reason about.

---

# Import Compatibility Rule

Refactors should preserve public import paths when possible.

Preferred pattern:

```python
# old import still works
from backend.arche.packet import SYS64Packet

# new direct import also works
from backend.arche.packets import SYS64Packet
```

This lets the engine improve internally without breaking existing tests or callers.

---

# Test Rule

No structural refactor is complete until GitHub Actions passes.

Minimum requirement:

```text
pytest green
```

A refactor that changes file layout but not behavior should not require test expectation changes.

---

# Locked Principle

```text
One concept, one module.
One organ, one home.
Facades re-export.
God files die early.
```
