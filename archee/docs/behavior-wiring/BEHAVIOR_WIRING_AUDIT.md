# ARCHEngine Behavior Wiring Audit

Status: wiring phase started.

Repository:

```text
ArchePersona/ARCHEngine
```

Branch:

```text
main
```

Purpose: track behavior wiring clumps after the cleanup/split phase.

---

## Operating Rule

```text
Batch related behavior bricks.
Test the boundary.
Preserve facades.
Do not ask the operator to babysit every tiny commit.
```

---

## Clump 1: Observation to Chamber to Pressure

Boundary wired:

```text
DetectedEvent + TriageDecision
        ↓
build_chamber_frame_from_observation
        ↓
ChamberFrame + LordOpinion
        ↓
build_pressure_stack_from_chamber
        ↓
PressureStack + PressurePacket
```

Files added:

```text
backend/arche/chamber_primitives/observation_handoff.py
backend/arche/pressure_from_chamber.py
tests/test_observation_to_chamber_handoff.py
tests/test_chamber_to_pressure_handoff.py
```

Files updated:

```text
backend/arche/chamber_primitives/__init__.py
backend/arche/chamber.py
ENGINE_MAP.md
```

Commits in this clump:

```text
0f937669bfe008f997fb1c4a78a5843811248df2  add observation to chamber test
da3c9e998a390a0b7e6b198e65091cb96738c2da  add observation handoff helper
b0f11e1255b5df34ccea14fb99eb48514f820fcb  export helper from chamber_primitives
e1e72ccdf8764eeef35d9a4b9ea17101883d0524  expose helper through chamber facade
a22be669b9c65a03e5fb773d9c7bb61b381d3bdd  lock helper in test
8f530b365ce5c2c4c1e47ea9462d947520395cde  add chamber to pressure helper
0274274e3a07b2996922d4780b1956340c703b01  add chamber to pressure tests
c6699fda55a1ff29aa93f5e9447f13bb14fe5ef4  update engine map
```

Final clump commit before audit update:

```text
c6699fda55a1ff29aa93f5e9447f13bb14fe5ef4
```

---

## Clump 2: Pressure to Whisperers to Tribunal Verdict

Boundary wired:

```text
PressureStack + PressurePacket
        ↓
build_whisperer_field_from_pressure
        ↓
WhispererField + WhispererSignal
        ↓
build_tribunal_verdict_from_pressure
        ↓
TribunalVerdict + TribunalAuthority
```

Important discovery:

```text
No standalone backend/arche/tribunal.py exists at time of wiring.
Tribunal verdict and authority structures currently live under governance primitives.
```

Files added:

```text
backend/arche/whisperers_from_pressure.py
backend/arche/tribunal_from_pressure.py
tests/test_pressure_whisperer_tribunal_handoff.py
```

Files updated:

```text
ENGINE_MAP.md
BEHAVIOR_WIRING_AUDIT.md
```

Commits in this clump:

```text
104a3e6e490ea65c935f3db07e034de73af0f956  add pressure to whisperer helper
fc9a256825368c9c09d3a6d215bd296afd3a52c5  add pressure to tribunal verdict helper
b75fb3b684febfd23c7bae235f49b9c40bc97350  add pressure whisperer tribunal tests
75cd451dcff23166f7e7429ab8e66dacdd451d8b  update engine map
```

Final clump commit before audit update:

```text
75cd451dcff23166f7e7429ab8e66dacdd451d8b
```

---

## Clump 3: Tribunal Verdict to Core to TRUST

Boundary wired:

```text
TribunalVerdict + WhispererField
        ↓
build_core_assembly_from_tribunal
        ↓
CoreContext + ResponseSeed + CoreAssembly
        ↓
build_trust_trace_from_core
        ↓
TrustBalanceRequest + TrustBalanceTrace
```

Files added:

```text
backend/arche/core_from_tribunal.py
backend/arche/trust_from_core.py
tests/test_tribunal_core_trust_handoff.py
```

Files updated:

```text
ENGINE_MAP.md
BEHAVIOR_WIRING_AUDIT.md
```

Commits in this clump:

```text
f09ae854dd2142bcbae3e5478c5ff7226c4ad60a  add tribunal to core helper
d82e333205bc0ef978e50e73e9c094922cd828c0  add core to trust helper
cbe2a78415ea298f3b24b7c126e01de4ebe7e69a  add tribunal core trust tests
5efe7e36f362fcbf7ac6fe7654a9cb86be223571  update engine map
2be587ff933d76bd6c403820f2e7d032aa03a6dd  update behavior audit
```

Red CI observed by operator at:

```text
2be587ff933d76bd6c403820f2e7d032aa03a6dd
```

Fix commits:

```text
f4b673fc7a343f78e9c67bb6ff95b52c265082c4  fix Core -> TRUST metadata source precedence
b5d45fd6413cc662dc2d9b88455448d40d359832  harden Tribunal -> Core metadata source precedence
e43271b4ffde01c2c00b9a53ca0b4d4ad40ef8fa  record clump three red fix commits
```

Failure class:

```text
Boundary metadata precedence bug.
Downstream helper metadata was being overwritten by upstream source metadata.
```

Final fixed status:

```text
green reported by operator at e43271b4ffde01c2c00b9a53ca0b4d4ad40ef8fa
```

---

## Clump 4: TRUST to Model to Delivery

Boundary wired:

```text
TrustBalanceTrace
        ↓
build_model_request_from_trust / build_model_trace_from_trust
        ↓
ModelRequest + ModelTrace
        ↓
build_delivery_trace_from_model_result / build_delivery_trace_from_model_trace
        ↓
DeliveryTrace
```

Files added:

```text
backend/arche/model_from_trust.py
backend/arche/delivery_from_model.py
tests/test_trust_model_delivery_handoff.py
```

Files updated:

```text
ENGINE_MAP.md
BEHAVIOR_WIRING_AUDIT.md
```

Commits in this clump:

```text
dc27bfe69b13350680e62ffb4d58c759f92f34c1  add trust to model helper
6a9d2cbe864d1f2fafa2affc5cb23822275fb1a9  add model to delivery helper
a31a759ea379a241eab05bb0e43d312e51e2aa31  add trust model delivery handoff tests
ec9ea62f6dc9d60c9baeb6ba6259246be6a42004  update engine map
684b2d0f4ec268b4b1d08cfac726a1cc02f032bc  update behavior audit
```

Final fixed status:

```text
green reported by operator at 684b2d0f4ec268b4b1d08cfac726a1cc02f032bc
```

---

## Clump 5: Delivery to Archive to Meaning

Boundary wired:

```text
DeliveryTrace
        ↓
build_archive_snapshot_from_delivery / build_archive_trace_from_delivery
        ↓
ArchiveSnapshot + ArchiveTrace
        ↓
build_meaning_record_from_archive_snapshot / build_meaning_records_from_archive_trace
        ↓
MeaningRecord
```

Files added:

```text
backend/arche/archive_from_delivery.py
backend/arche/meaning_from_archive.py
tests/test_delivery_archive_meaning_handoff.py
```

Files updated:

```text
ENGINE_MAP.md
BEHAVIOR_WIRING_AUDIT.md
backend/arche/meaning_primitives/sources.py
```

Commits in this clump:

```text
3ff43d9698007a8b8aeb00ba59754a0c4dbbf67b  add delivery to archive helper
43a1561f0a2e21474e0d7e672ce5975f18577c1f  add archive to meaning helper
b759fc6e586c8c2d2f390ff93ffd7cc600c09394  add delivery archive meaning tests
1ca3a5496b2e5bc8ab82be81831841430596100d  update engine map
90a949847e72950f2b666782eb55172fdba55c0c  update behavior audit
```

Red CI observed by operator at:

```text
90a949847e72950f2b666782eb55172fdba55c0c
```

Failure classes:

```text
MeaningSource.ARCHIVE did not exist.
DeliveryTrace.metadata did not carry caller handoff metadata; DeliveryTrace.candidate.metadata did.
Archive -> Meaning metadata briefly overwrote original delivery source.
```

Fix commits:

```text
486aea494cb69ec4d27b19a07318de7890b7f33d  fix archive meaning source mapping
d884b8e06c37aa658ee1c969e6fc8b8e3cae2689  harden archive delivery metadata source precedence
5ea82faaaa740d70bea154c82af023a102e33047  preserve delivery handoff metadata in archive helper
2814d0032d62bd439eca009ebad59cf782eaac76  record delivery archive meaning red fix
f6720b9d331bb46deb06136842f0e3c8d4478292  add archive meaning source
33074a5b4dc2b2facac69a8213987acfee132f6a  use archive meaning source for archive handoff
b71249d0bc1263056ceae69ad199a7774b329ffe  record archive source red fix
3e9e8f24d4e945036c4cf51c30b275c7a468a3ba  preserve delivery source in archive meaning metadata
```

Final fixed status:

```text
green reported by operator at cedb9b700a9fae505df1773f3807eeaca0be39da
```

---

## Clump 6: Meaning to Myth

Boundary wired:

```text
MeaningRecord
        ↓
build_myth_record_from_meaning / build_myth_records_from_meanings
        ↓
MythRecord
```

Seed wiring status:

```text
Deferred. Connector blocked the seed helper write twice, so no partial seed wiring was committed.
```

Files added:

```text
backend/arche/myth_from_meaning.py
tests/test_meaning_myth_handoff.py
```

Commits in this clump:

```text
ad1af9941ea33781deb2cc826b583b9174d5af0d  add meaning to myth helper
72450c9343340d08d9793441aa4050da355acd1c  add meaning myth handoff tests
```

---

## Compatibility Surfaces Preserved

```python
from backend.arche.chamber import build_chamber_frame_from_observation
from backend.arche.chamber import ChamberFrame
from backend.arche.chamber import LordOpinion
```

Direct helpers:

```python
from backend.arche.pressure_from_chamber import build_pressure_stack_from_chamber
from backend.arche.whisperers_from_pressure import build_whisperer_field_from_pressure
from backend.arche.tribunal_from_pressure import build_tribunal_verdict_from_pressure
from backend.arche.core_from_tribunal import build_core_assembly_from_tribunal
from backend.arche.trust_from_core import build_trust_trace_from_core
from backend.arche.model_from_trust import build_model_trace_from_trust
from backend.arche.delivery_from_model import build_delivery_trace_from_model_trace
from backend.arche.archive_from_delivery import build_archive_trace_from_delivery
from backend.arche.meaning_from_archive import build_meaning_records_from_archive_trace
from backend.arche.myth_from_meaning import build_myth_records_from_meanings
```

---

## CI Status

Clump 1: green reported by operator.
Clump 2: green reported by operator.
Clump 3: red reported by operator at `2be587ff933d76bd6c403820f2e7d032aa03a6dd`; fixed and green reported by operator at `e43271b4ffde01c2c00b9a53ca0b4d4ad40ef8fa`.
Clump 4: green reported by operator at `684b2d0f4ec268b4b1d08cfac726a1cc02f032bc`.
Clump 5: red reported by operator at `90a949847e72950f2b666782eb55172fdba55c0c`; fixed and green reported by operator at `cedb9b700a9fae505df1773f3807eeaca0be39da`.
Clump 6: pending.

The connector can inspect workflow metadata when available, but operator-visible GitHub Actions remains source of truth if connector metadata is absent.
