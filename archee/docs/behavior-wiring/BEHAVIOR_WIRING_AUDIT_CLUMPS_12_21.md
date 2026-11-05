# Behavior Wiring Audit — Clumps 12–21

Status: supplemental audit record.

Repository:

```text
ArchePersona/ARCHEngine
```

Branch:

```text
main
```

Purpose:

```text
Record the later state-authority and continuity-spine clumps without overwriting the older detailed BEHAVIOR_WIRING_AUDIT.md history.
```

---

## Operating Rule

```text
No claimed bricks without verification.
Files > conversation.
Operator-visible GitHub Actions is the source of truth for green/red.
```

---

## Clump 12: State Authority to Core Assembly

Boundary:

```text
StateModeAuthority
        ↓
TribunalAuthority
        ↓
TribunalVerdict
        ↓
CoreAssembly
```

Status:

```text
green reported earlier
```

---

## Clump 13: State Authority to Model Request

Boundary:

```text
StateModeAuthority
        ↓
TribunalAuthority
        ↓
TribunalVerdict
        ↓
CoreAssembly
        ↓
TrustBalanceTrace
        ↓
ModelRequest
```

Status:

```text
green reported earlier
```

---

## Clump 14: State Authority to Delivery Trace

Boundary:

```text
StateModeAuthority
        ↓
TribunalAuthority
        ↓
TribunalVerdict
        ↓
CoreAssembly
        ↓
TrustBalanceTrace
        ↓
ModelTrace
        ↓
DeliveryTrace
```

Status:

```text
repaired green
```

Failure class:

```text
stale delivery primitive import path
```

Final known repair commit:

```text
7d7d29d10cab3a3e7e6ad191ab4b52d24fe25a71
```

---

## Clump 15: State Authority to Archive Snapshot / Trace

Boundary:

```text
StateModeAuthority
        ↓
TribunalAuthority
        ↓
TribunalVerdict
        ↓
CoreAssembly
        ↓
TrustBalanceTrace
        ↓
ModelTrace
        ↓
DeliveryTrace
        ↓
ArchiveSnapshot / ArchiveTrace
```

Files:

```text
tests/test_state_archive_chain.py
BEHAVIOR_WIRING_CLUMP15_STATE_ARCHIVE_CHAIN.md
```

Commits:

```text
765e39ae403f7d2bc107a4e9f8cf7353118b0ec6
bc5431ac5a4a6f52ff9113690bfef6f427702b7c
```

Status:

```text
green reported by operator
```

---

## Clump 16: State Authority to Meaning Record

Boundary:

```text
StateModeAuthority
        ↓
TribunalAuthority
        ↓
TribunalVerdict
        ↓
CoreAssembly
        ↓
TrustBalanceTrace
        ↓
ModelTrace
        ↓
DeliveryTrace
        ↓
ArchiveTrace
        ↓
MeaningRecord
```

Files:

```text
tests/test_state_meaning_chain.py
BEHAVIOR_WIRING_CLUMP16_STATE_MEANING_CHAIN.md
```

Commits:

```text
2459d82660d40b039c34d07733d5763fdb867882
661225b331988908ae7f3aa94c8b148a7c719b67
7cb586e1fa52b97eaa88be771d7cf1dcfc3d71e7
```

Failure class:

```text
Test asserted MeaningRecord.kind, but the primitive exposes MeaningRecord.theme.
```

Status:

```text
repaired green
```

---

## Clump 17: State Authority to Myth Record

Boundary:

```text
StateModeAuthority
        ↓
TribunalAuthority
        ↓
TribunalVerdict
        ↓
CoreAssembly
        ↓
TrustBalanceTrace
        ↓
ModelTrace
        ↓
DeliveryTrace
        ↓
ArchiveTrace
        ↓
MeaningRecord
        ↓
MythRecord
```

Files:

```text
tests/test_state_myth_chain.py
BEHAVIOR_WIRING_CLUMP17_STATE_MYTH_CHAIN.md
```

Commits:

```text
a6c938ecdca1c548ff980b3eda28b56e8501c26c
eaf33016b17f3e31a67e59e816336b17d460ee33
```

Status:

```text
green reported by operator
```

---

## Clump 18: State Authority to Seed Trace

Boundary:

```text
StateModeAuthority
        ↓
TribunalAuthority
        ↓
TribunalVerdict
        ↓
CoreAssembly
        ↓
TrustBalanceTrace
        ↓
ModelTrace
        ↓
DeliveryTrace
        ↓
ArchiveTrace
        ↓
MeaningRecord
        ↓
MythRecord
        ↓
SeedTrace
```

Files:

```text
tests/test_state_seed_chain.py
BEHAVIOR_WIRING_CLUMP18_STATE_SEED_CHAIN.md
```

Commits:

```text
c6a337324c38e6ba8a2dbb00ef60147dd4bc58a9
7afc2c6907d9371a7034572dff48748dde4889fd
```

Status:

```text
green reported by operator
```

---

## Clump 19: State Authority to Seed Archive Trace

Boundary:

```text
StateModeAuthority
        ↓
TribunalAuthority
        ↓
TribunalVerdict
        ↓
CoreAssembly
        ↓
TrustBalanceTrace
        ↓
ModelTrace
        ↓
DeliveryTrace
        ↓
ArchiveTrace
        ↓
MeaningRecord
        ↓
MythRecord
        ↓
SeedTrace
        ↓
ArchiveSnapshot / ArchiveTrace
```

Files:

```text
tests/test_state_seed_archive_chain.py
BEHAVIOR_WIRING_CLUMP19_STATE_SEED_ARCHIVE_CHAIN.md
```

Commits:

```text
5fd49adb2d39f7191ae695ec19acd817fe39b4db
d7fe48c3ef022b37c3db7cfab9b4301f0578296b
b92d113375a45369c57e1ea72dcfcc7664ce536a
```

Failure class:

```text
Test compared two separately-created ArchiveSnapshot objects. Snapshot ids and timestamps differ by design.
```

Status:

```text
repaired green
```

---

## Clump 20: Full Inert Continuity Loop

Boundary:

```text
StateModeAuthority
        ↓
TribunalAuthority
        ↓
TribunalVerdict
        ↓
CoreAssembly
        ↓
TrustBalanceTrace
        ↓
ModelTrace
        ↓
DeliveryTrace
        ↓
ArchiveTrace
        ↓
MeaningRecord
        ↓
MythRecord
        ↓
SeedTrace
        ↓
ArchiveTrace
```

Files:

```text
tests/test_state_continuity_loop.py
BEHAVIOR_WIRING_CLUMP20_CONTINUITY_LOOP.md
```

Commits:

```text
e0e91d71a6fed60d5b73f626c49fcc6bbaa35f7e
797d037e2fa4d6dafa50e79462d2f1b54eb48515
```

Status:

```text
green reported by operator
```

---

## Clump 21: Continuity Loop Test Harness

Boundary:

```text
tests/helpers/state_continuity_chain.py
```

Files:

```text
tests/helpers/state_continuity_chain.py
tests/test_state_continuity_loop.py
BEHAVIOR_WIRING_CLUMP21_CONTINUITY_TEST_HARNESS.md
```

Commits:

```text
dcb0f0ea2503f49166c6790f0784a859cd13260c
eed5ed838a821ce2fd71ecfc1d0f6ac5088ff837
0aec4df30f23ec3bdef1504c106c1cbb2d020fdb
31d987b711d560aeb9216f1939d6c08c2a72a1d8
```

Failure class:

```text
Test helper imported nonexistent backend.arche.tribunal facade.
```

Correct import:

```text
from backend.arche.governance import TribunalAuthority, TribunalVerdict
```

Status:

```text
repaired green
```

---

## Current Proven Spine

```text
StateModeAuthority
        ↓
TribunalAuthority
        ↓
TribunalVerdict
        ↓
CoreAssembly
        ↓
TrustBalanceTrace
        ↓
ModelTrace
        ↓
DeliveryTrace
        ↓
ArchiveTrace
        ↓
MeaningRecord
        ↓
MythRecord
        ↓
SeedTrace
        ↓
ArchiveTrace
```

---

## Companion Audit / Map Sync

Related checkpoint files:

```text
CONTINUITY_SPINE_AUDIT.md
ENGINE_MAP.md
```

ENGINE_MAP was updated after this audit phase to include:

```text
state -> tribunal authority:       backend/arche/tribunal_from_state.py
tribunal authority -> verdict:     backend/arche/verdict_from_authority.py
myth -> seed:                      backend/arche/seed_from_myth.py
seed trace -> archive trace:       backend/arche/trace_archive_bridge.py
```

---

## Next Safe Runtime Brick

```text
state continuity packet builder
```

Likely home:

```text
backend/arche/continuity_packet_from_state.py
```

Likely test:

```text
tests/test_state_continuity_packet.py
```

Boundary:

```text
StateContinuityChain / proven spine outputs
        ↓
compact continuity handoff packet
```
