# ARCHEngine

**AR-K3N-J1N**
**ARCHE-V13: The Impossible Engine**

Turning code into human-compatible behavior.

---

## Status

Phase 1 is complete.

Phase 2 is underway.

First Pulse achieved, and a mock BRUNEL turn now runs end to end without any external model call.

---

## Requirements

Python 3.11+ (the engine uses `from datetime import UTC`).

---

## First Pulse

A minimal inert turn runner exists.

```text
create_turn_trace()
↓
FullTurnTrace
↓
"Initial engine pulse created."
```

Simply proof that blood can begin flowing through the machine.

---

## Current Capabilities

The machine now possesses:

- Boot validation and no-op snapshots
- `FullTurnTrace` and the initial turn pulse
- A provider abstraction (`backend/arche/providers/base.py`)
- `MockProvider`, the default, test-safe provider that makes no external API calls
  (`backend/arche/providers/mock_provider.py`)
- A request assembler that builds provider requests from engine context
  (`backend/arche/request_assembler.py`)
- An in-memory session store (`backend/arche/session_store.py`)
- An engine-owned cartridge registry and boot/session boundary
  (`backend/arche/cartridge_registry.py`): `engine.boot()`, `engine.available_cartridges()`,
  `engine.select_cartridge(id)`, `engine.create_session(cartridge_id=...)`
- Cartridge-bound request assembly: `engine.assemble_session_request(...)` and
  `engine.run_session_turn(...)` resolve a session's cartridge and honor small
  cartridge-owned defaults (`system_prompt`, `default_temperature`, `default_max_tokens`),
  with precedence explicit-argument > cartridge-default > assembler-default
- A minimal local cartridge manifest loader (`backend/arche/cartridge_loader.py`):
  `load_cartridge_manifest(path)` / `load_cartridge_registry(path)` parse a local JSON
  manifest into validated `CartridgeDescriptor`s and into the existing registry, failing
  safely with `CartridgeManifestError` on malformed manifests
- Optional engine boot from a local manifest: `ARCHEngine(cartridge_manifest_path=path).boot()`
  populates the engine-owned registry from that manifest (no path keeps the default
  `brunel`; a malformed manifest fails safely and leaves the engine unbooted)
- Minimal in-memory session turn recording (`backend/arche/session_turn.py`):
  `run_session_turn(...)` appends a small `SessionTurn` (session id, cartridge id,
  user message, response content, provider model, request params) after a successful
  provider response, readable via `engine.session_turns(session_id)`; failed turns
  record nothing and no persistence is involved
- Bounded prior-turn context: `assemble_session_request(..., history_limit=N)` /
  `run_session_turn(..., history_limit=N)` optionally include up to N recent recorded
  turns as conversational context (default 0 = none), ordered oldest-to-newest and
  never duplicating the current message; invalid limits fail safely
- A minimal session context policy (`backend/arche/session_context.py`):
  `SessionContextPolicy(history_limit=N)` passed via `context_policy=` controls how
  much bounded prior-turn context assembly includes (default 0 = none); an explicit
  `history_limit=` overrides the policy, and invalid limits/objects fail safely with
  `SessionContextPolicyError`
- Cartridge-owned session context default: a `CartridgeDescriptor.default_history_limit`
  (also loadable from a manifest) becomes the session's default `context_policy` at
  `create_session`, so sessions from that cartridge include bounded history by default;
  request-time `history_limit=` / `context_policy=` still override it, and no default
  keeps the conservative 0
- A minimal session metadata boundary (`backend/arche/session_metadata.py`):
  `create_session(metadata=...)` accepts an optional mapping of string keys to simple
  values (str/int/float/bool/None), stored as a copy-protected read-only mapping so the
  original input and the exposed field cannot be mutated; defaults to empty and rejects
  bad shapes safely with `SessionMetadataError`. It is runtime/session info only — not
  cartridge meaning
- An end-to-end engine / mock BRUNEL turn test (`tests/test_engine_mock_turn.py`)

These are inert scaffolds: no live model provider, no HTTP transport, no persistent
storage, and no shipped UI exist on `main` yet.

---

## Tests

```bash
python -m pytest
```

---

The cathedral foundation is poured.

Now we begin pumping blood through the pipes.
