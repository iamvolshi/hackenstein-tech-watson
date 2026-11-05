# ARCHEngine Engine Map

Status: living map.

Purpose: keep ARCHE concepts tied to their current repository homes so organs do not get lost, duplicated, or collapsed into god files.

This document maps architecture language to implementation location. It is not a full specification and does not replace source files or tests.

---

## Core Rule

```text
Concept -> one current home -> clear status
```

If a concept grows beyond its current home, split it into a package and leave the original file as a facade only.

---

## Engine Spine

Current turn spine:

```text
packet
language
attention
judgment
pressure
whisperers
tribunal
core
trust_balancer
model
delivery
archive
myth
seeds
chronology
consequence
continuity handoff
```

This spine is the operator-visible path for one engine-facing moment.

---

## Organ Map

| Organ / Concept | Current Home | Status | Notes |
|---|---|---|---|
| Constitution | `backend/arche/constitution.py` | active scaffold | Engine floor. Cartridges do not modify it. |
| Packet identity / packet families | `backend/arche/packets/` | split package | One packet family per module. |
| Packet compatibility surface | `backend/arche/packet.py` | facade | Re-export only. Do not add logic here. |
| Raw input packet | `backend/arche/packets/raw_input.py` | active scaffold | Input container. |
| Engine packet | `backend/arche/packets/engine_packet.py` | active scaffold | Shared packet primitive. |
| Packet family specs | `backend/arche/packets/family_spec.py` | active scaffold | Packet registry/spec definitions. |
| SYS64 | `backend/arche/packets/sys64.py` | active scaffold | Fast behavioral control signal. |
| OUT128 | `backend/arche/packets/out128.py` | active scaffold | Output-facing packet family. |
| CONF256 | `backend/arche/packets/conf256.py` | active scaffold | Configuration / confidence packet family. |
| TRUST128 | `backend/arche/packets/trust128.py` | active scaffold | Trust packet family. |
| PRESSURE128 | `backend/arche/packets/pressure128.py` | active scaffold | Pressure packet family. |
| STATE128 | `backend/arche/packets/state128.py` | active scaffold | State packet family. |
| Packet broker receipt | `backend/arche/packets/packet_broker_receipt.py` | active scaffold | Broker receipt primitive. |
| Packet trace | `backend/arche/packets/packet_trace.py` | active scaffold | Packet trace primitive. |
| MDSA / observation substrate | `backend/arche/observation/` | split package | MDSA lets ARCHE see. Current code language: detected events, sniffer reports, triage decisions, attention trace. |
| Attention compatibility surface | `backend/arche/attention.py` | facade | Re-export only. Do not add logic here. |
| MDSA reintegration note | `MDSA_REINTEGRATION.md` | locked correction | Documents MDSA as ARCHE observation substrate. |
| Language surface | `backend/arche/language.py` | active scaffold | Modality / language metadata. |
| Detected event | `backend/arche/observation/detected_event.py` | active scaffold | Observation event primitive. |
| Sniffer report | `backend/arche/observation/sniffer_report.py` | active scaffold | Passive observation report primitive. |
| Triage decision | `backend/arche/observation/triage_decision.py` | active scaffold | Attention assignment primitive. |
| Attention trace | `backend/arche/observation/attention_trace.py` | active scaffold | Observation trace primitive. |
| Observation to Chamber handoff | `backend/arche/chamber_primitives/observation_handoff.py` | active helper | Builds ChamberFrame from observation output. |
| Chamber / Lords | `backend/arche/chamber_primitives/` | split package | Domain positions from Lords. |
| Chamber compatibility surface | `backend/arche/chamber.py` | facade | Re-export only. Do not add logic here. |
| Lord domains | `backend/arche/chamber_primitives/domains.py` | active scaffold | Perception, Recall, Social, Threat, Reward, Reason. |
| Lord opinion | `backend/arche/chamber_primitives/lord_opinion.py` | active scaffold | Weighted position from one Lord. |
| Lord profile | `backend/arche/chamber_primitives/lord_profile.py` | active scaffold | Domain profile and default Lord set. |
| Chamber frame | `backend/arche/chamber_primitives/chamber_frame.py` | active scaffold | Handoff frame for downstream Whisperers and Tribunal. |
| Judgment | `backend/arche/judgment.py` | deprecated facade | Compatibility layer over Chamber language. |
| Pressure | `backend/arche/pressure.py` | active scaffold | Pressure structures / packets. |
| Chamber to Pressure handoff | `backend/arche/pressure_from_chamber.py` | active helper | Converts Lord opinions into candidate pressure stack. |
| Pressure to Whisperers handoff | `backend/arche/whisperers_from_pressure.py` | active helper | Builds WhispererField from pressure stack. |
| Whisperers | `backend/arche/whisperers.py` | active scaffold | Long-horizon pressure influences. |
| Ego Whisperer | `backend/arche/whisperers.py` | active scaffold | Stability / resistance to unnecessary state change. |
| Novelty Whisperer | `backend/arche/whisperers.py` | active scaffold | Adaptation / attention to new signal. |
| Drift Whisperer | `backend/arche/whisperers.py` | active scaffold | Long-horizon mismatch pressure. |
| Tribunal / verdict assembly | `backend/arche/tribunal_from_pressure.py` | active helper | Builds structural TribunalVerdict from pressure and Whisperer field. |
| Governance primitives | `backend/arche/governance_primitives/` | split package | Municipal Code, Tribunal authority, verdict structures. |
| Governance compatibility surface | `backend/arche/governance.py` | facade | Re-export only. Do not add logic here. |
| Municipal Code rule | `backend/arche/governance_primitives/municipal_code_rule.py` | active scaffold | Runtime governance rule primitive. |
| Base Municipal Code | `backend/arche/governance_primitives/base_code.py` | active scaffold | Base runtime lawbook structure. |
| Municipal Code chapter | `backend/arche/governance_primitives/chapter.py` | active scaffold | Cartridge-specific runtime law chapter. |
| Municipal Code stack | `backend/arche/governance_primitives/stack.py` | active scaffold | Base plus chapter stack. |
| Tribunal member authority | `backend/arche/governance_primitives/member_view.py` | active scaffold | Member recommendation primitive. |
| Tribunal authority | `backend/arche/governance_primitives/posture.py` | active scaffold | Aggregated authority posture. |
| Tribunal verdict | `backend/arche/governance_primitives/verdict.py` | active scaffold | Verdict returned to Core. |
| State to Tribunal authority | `backend/arche/tribunal_from_state.py` | active helper | Builds TribunalAuthority from StateModeAuthority. |
| Tribunal authority to verdict | `backend/arche/verdict_from_authority.py` | active helper | Builds TribunalVerdict from TribunalAuthority. |
| Tribunal to Core handoff | `backend/arche/core_from_tribunal.py` | active helper | Builds CoreContext, ResponseSeed, and CoreAssembly from TribunalVerdict. |
| Core / COREdinator | `backend/arche/core.py` | active scaffold | Core decision / seed assembly. |
| Core to TRUST handoff | `backend/arche/trust_from_core.py` | active helper | Builds TRUST request/trace from CoreAssembly. |
| Trust Balancer | `backend/arche/trust_balancer.py` | active scaffold | Resource / escalation governance. |
| TRUST to Model handoff | `backend/arche/model_from_trust.py` | active helper | Builds ModelRequest/ModelTrace from TrustBalanceTrace. |
| Routing Bridge | `backend/arche/routing_bridge.py` | active scaffold | Bridge to routing / FREEMAP. |
| FREEMAP | `freemap/` | active scaffold | Model/routing catalog support. |
| Quartermaster | `backend/arche/quartermaster.py` | active scaffold | Resource posture. |
| Model candidate | `backend/arche/model.py` | active scaffold | Candidate response container. |
| Model to Delivery handoff | `backend/arche/delivery_from_model.py` | active helper | Builds DeliveryTrace from ModelResult/ModelTrace. |
| Delivery Room | `backend/arche/delivery_primitives/` | split package | Expression shaping, gating, pacing, caching. |
| Delivery compatibility surface | `backend/arche/delivery_room.py` | facade | Re-export only. Do not add logic here. |
| Delivery beat | `backend/arche/delivery_primitives/beat.py` | active scaffold | Paced expression unit. |
| Delivery thought | `backend/arche/delivery_primitives/thought.py` | active scaffold | Candidate expression prepared for release. |
| Expression gate | `backend/arche/delivery_primitives/gate.py` | active scaffold | Release valve for paced expression. |
| Expression cache | `backend/arche/delivery_primitives/cache.py` | active scaffold | Preserves paused or unreleased thought. |
| SidePlate | `backend/arche/delivery_primitives/sideplate.py` | active scaffold | Holds deferred thought for later re-entry. |
| Delivery coordinator | `backend/arche/delivery_primitives/room.py` | active scaffold | Coordinates Midwife, MetroGnome, gate, cache, SidePlate. |
| Output / public boundary | delivery + public API tests | active scaffold | Prevent internal leakage. |
| Continuity public API boundary | `tests/test_continuity_public_api_boundary.py` | active test | Verifies downstream code uses `backend.arche.continuity` only. |
| Archive | `backend/arche/archive.py` | active scaffold | Outcome/archive path. |
| Delivery to Archive handoff | `backend/arche/archive_from_delivery.py` | active helper | Builds archive snapshot/trace from DeliveryTrace. |
| Archive to Meaning handoff | `backend/arche/meaning_from_archive.py` | active helper | Builds MeaningRecord candidates from archive snapshots. |
| Meaning to Myth handoff | `backend/arche/myth_from_meaning.py` | active helper | Builds MythRecord candidates from MeaningRecord. |
| Myth to Seed handoff | `backend/arche/seed_from_myth.py` | active helper | Builds AsyncSeed and SeedTrace from MythRecord. |
| Seed trace to Archive handoff | `backend/arche/trace_archive_bridge.py` | active helper | Builds ArchiveSnapshot and ArchiveTrace from SeedTrace. |
| Chronology / event timeline | `backend/arche/chronology/` | active package | ARCHE-owned events, event chains, and read-only event timelines. |
| Chronology event | `backend/arche/chronology/event.py` | active primitive | Inert record of something that happened. |
| Chronology event chain | `backend/arche/chronology/event_chain.py` | active primitive | Ordered chain of chronology events. |
| Chronology timeline | `backend/arche/chronology/timeline.py` | active primitive | Renders event chains as read-only timeline entries. |
| Chronology public API | `backend/arche/chronology/__init__.py` | package surface | Re-exports chronology primitives and helpers. |
| Consequence engine | `backend/arche/consequence/` | active package | Inert records of what changed because an event happened. |
| Consequence record | `backend/arche/consequence/consequence.py` | active primitive | Captures event_id, outcome, behavior_change, outcome fields, source, confidence, metadata. |
| Consequence chain | `backend/arche/consequence/consequence_chain.py` | active primitive | Ordered chain of consequence records. |
| Consequence timeline | `backend/arche/consequence/timeline.py` | active primitive | Renders consequence chains as read-only timeline entries. |
| Consequence public API | `backend/arche/consequence/__init__.py` | package surface | Re-exports consequence primitives and timeline helpers. |
| Continuity handoff packet | `backend/arche/continuity_packet_from_state.py` | active helper | Builds compact ContinuityHandoffPacket from proven spine outputs; carries optional chronology timeline. |
| Continuity packet compose helper | `backend/arche/continuity_packet_compose.py` | active helper | Composes the inert continuity spine from StateModeAuthority and supplied content; passes through optional timeline. |
| Continuity packet read surface | `backend/arche/continuity_packet_surface.py` | active helper | Exposes payload, summary, id views, timeline_count, and has_timeline for compact continuity packets. |
| Continuity consumer view | `backend/arche/continuity_consumer.py` | active helper | Builds downstream consumer view from public continuity payloads; exposes timeline_count and timeline_lines. |
| Continuity compatibility surface | `backend/arche/continuity.py` | facade | Re-export only. Do not add logic here. |
| Seeds | `backend/arche/seeds.py` / seed-related modules | active scaffold | Persistent cognitive/training seeds. |
| Meaning / Myth | `backend/arche/meaning_primitives/` | split package | Impression, Myth, Meaning, meaning pressure. |
| Meaning compatibility surface | `backend/arche/meaning.py` | facade | Re-export only. Do not add logic here. |
| Impression record | `backend/arche/meaning_primitives/impression.py` | active scaffold | Lingering association primitive. |
| Myth record | `backend/arche/meaning_primitives/myth.py` | active scaffold | Stabilized narrative assumption primitive. |
| Meaning record | `backend/arche/meaning_primitives/meaning_record.py` | active scaffold | Candidate significance primitive. |
| Meaning pressure | `backend/arche/meaning_primitives/meaning_pressure.py` | active scaffold | Meaning pressure signal primitive. |
| Meaning pressure field | `backend/arche/meaning_primitives/pressure_field.py` | active scaffold | Current meaning pressure field. |
| State / Mode | `backend/arche/state_mode.py` | active scaffold | Current posture / state mode. |
| Cartridge | `backend/arche/cartridge.py` | active scaffold | Persona/cartridge identity above constitutional floor. Declares minimal engine-honored defaults (`system_prompt`, `default_temperature`, `default_max_tokens`, `default_history_limit`) with safe validation. |
| Cartridge registry | `backend/arche/cartridge_registry.py` | active scaffold | Engine-owned boundary: lists available cartridge ids, selects a descriptor by id, rejects unknown/unavailable ids safely. |
| Cartridge manifest loader | `backend/arche/cartridge_loader.py` | active scaffold | Engine-owned local-file loader: parses a JSON manifest into `CartridgeDescriptor`s (validated through the descriptor, allowed fields include `default_history_limit`) and into the existing `CartridgeRegistry`; safe `CartridgeManifestError` for missing file / invalid JSON / bad shape / missing id or name / invalid defaults / duplicate ids. No dynamic imports, network, or filesystem scanning. |
| Engine boot + session boundary | `backend/arche/ARCHEngine.py` | active scaffold | `boot()` readies registry/session store; `create_session(cartridge_id)` validates via registry and binds a session to the cartridge. Optional `ARCHEngine(cartridge_manifest_path=...)` loads a local manifest into the engine-owned registry at boot (via the loader boundary), replacing the code-seeded default; no path keeps default `brunel`, an explicit `registry=` takes precedence, and a malformed manifest fails safely (`CartridgeManifestError`) leaving the engine unbooted. |
| Cartridge-bound request assembly | `backend/arche/ARCHEngine.py`, `backend/arche/request_assembler.py` | active scaffold | `assemble_session_request()` / `run_session_turn()` resolve `session.cartridge_id -> descriptor` and pass cartridge-owned material (identity / `system_prompt`) into assembly, honoring cartridge defaults by precedence (explicit argument > cartridge default > assembler default); bad boot/session/cartridge/descriptor paths fail safely. Optional `history_limit` (default 0) includes up to N prior recorded turns as bounded context ordered oldest-to-newest, never duplicating the current message; invalid `history_limit` (negative / non-int / bool) fails safely. |
| Session context policy | `backend/arche/session_context.py`, `backend/arche/session_store.py`, `backend/arche/ARCHEngine.py` | active scaffold | Minimal engine-owned `SessionContextPolicy(history_limit=0)` controlling how many recent recorded turns request assembly includes. A cartridge's `default_history_limit` becomes the session's default `context_policy` at `create_session`. Effective precedence: explicit `history_limit=` > explicit `context_policy=` > session default policy > 0 (no prior context). Validates safely (negative / non-int / bool limit, or non-policy object) via `SessionContextPolicyError`. Only bounds prior-turn context — never touches system prompt, sampling, cartridge selection, or provider routing. |
| Session metadata boundary | `backend/arche/session_metadata.py`, `backend/arche/session_store.py`, `backend/arche/ARCHEngine.py` | active scaffold | Engine-owned safe surface for session-level runtime facts (source, label, tags, correlation ids). `create_session(metadata=...)` validates a mapping of string keys to str/int/float/bool/None and stores a copy-protected read-only `MappingProxyType`; the original input and the exposed field cannot be mutated. Defaults to empty; bad shapes fail safely via `SessionMetadataError`. Not cartridge meaning — never controls cartridge selection, prompt identity, sampling, or history policy. |
| Session turn recording | `backend/arche/session_turn.py`, `backend/arche/session_store.py`, `backend/arche/ARCHEngine.py` | active scaffold | Minimal in-memory `SessionTurn` record appended by `run_session_turn()` only after a successful provider response (session_id, cartridge_id, user message, response content, provider model, packet_id, request params). Read via `engine.session_turns(session_id)` / `session.turns`. Failed turns record nothing; references cartridge by id (no embedded meaning); no persistence, summarization, or memory extraction. |
| Conversation / history | conversation/history modules | active scaffold | Conversation and public history surfaces. |
| Working papers / artifacts | working paper/artifact modules | active scaffold | Project artifact surfaces. |
| Diagnostics / metrics | diagnostics/statistics/audit modules | active scaffold | Visibility and health surfaces. |
| File architecture rules | `ENGINE_FILE_RULES.md` | locked rule | No god files. One concept = one module. |
| Engine map | `ENGINE_MAP.md` | living map | Concept-to-file routing map. |

---

## Current Facades

These files are allowed to re-export or coordinate only. They should not accumulate domain logic.

| Facade | Points To |
|---|---|
| `backend/arche/packet.py` | `backend/arche/packets/` |
| `backend/arche/meaning.py` | `backend/arche/meaning_primitives/` |
| `backend/arche/attention.py` | `backend/arche/observation/` |
| `backend/arche/chamber.py` | `backend/arche/chamber_primitives/` |
| `backend/arche/delivery_room.py` | `backend/arche/delivery_primitives/` |
| `backend/arche/governance.py` | `backend/arche/governance_primitives/` |
| `backend/arche/continuity.py` | continuity packet helper modules |
| `backend/arche/judgment.py` | `backend/arche/chamber.py` |

---

## Completed Splits

```text
packet.py        -> packets/
meaning.py       -> meaning_primitives/
attention.py     -> observation/
chamber.py       -> chamber_primitives/
delivery_room.py -> delivery_primitives/
governance.py    -> governance_primitives/
```

All completed splits must preserve backwards-compatible imports through the facade file and must keep pytest green.

---

## Active Wiring Helpers

```text
observation -> chamber:              backend/arche/chamber_primitives/observation_handoff.py
chamber -> pressure:                 backend/arche/pressure_from_chamber.py
pressure -> whisperers:              backend/arche/whisperers_from_pressure.py
pressure -> tribunal:                backend/arche/tribunal_from_pressure.py
state -> tribunal authority:         backend/arche/tribunal_from_state.py
tribunal authority -> verdict:       backend/arche/verdict_from_authority.py
tribunal -> core:                    backend/arche/core_from_tribunal.py
core -> trust:                       backend/arche/trust_from_core.py
trust -> model:                      backend/arche/model_from_trust.py
model -> delivery:                   backend/arche/delivery_from_model.py
delivery -> archive:                 backend/arche/archive_from_delivery.py
archive -> meaning:                  backend/arche/meaning_from_archive.py
meaning -> myth:                     backend/arche/myth_from_meaning.py
myth -> seed:                        backend/arche/seed_from_myth.py
seed trace -> archive trace:         backend/arche/trace_archive_bridge.py
chronology event chain -> timeline:  backend/arche/chronology/timeline.py
consequence record -> chain:         backend/arche/consequence/consequence_chain.py
consequence chain -> timeline:       backend/arche/consequence/timeline.py
spine -> continuity packet:          backend/arche/continuity_packet_from_state.py
state authority -> continuity packet: backend/arche/continuity_packet_compose.py
continuity packet -> read surface:   backend/arche/continuity_packet_surface.py
continuity packet -> consumer view:  backend/arche/continuity_consumer.py
continuity helpers -> facade:        backend/arche/continuity.py
```

---

## Planned Packages

```text
```

Chronology is active for ARCHE-owned event, event-chain, and timeline primitives. Consequence is active for inert consequence records, chains, and read-only consequence timelines.

---

## Remaining Watchlist

Do not split these automatically. Watch them as they grow.

| File | Reason to Watch |
|---|---|
| `backend/arche/whisperers.py` | Multiple Whisperer types may eventually need separate homes. |
| `backend/arche/pressure.py` | Pressure packets and pressure computation may diverge. |
| `backend/arche/core.py` | COREdinator logic must not become a god file. |
| `backend/arche/trust_balancer.py` | Resource/model governance may need submodules later. |
| `backend/arche/routing_bridge.py` | FREEMAP and routing may need stricter boundaries. |
| `backend/arche/seeds.py` | Seed primitives may eventually need a split package if lifecycle behavior grows. |
| `backend/arche/continuity_packet_from_state.py` | Must remain transport only; chronology building belongs in `backend/arche/chronology/`. |
| `backend/arche/continuity_packet_compose.py` | Must pass through timeline only; no chronology construction or consequence inference. |
| `backend/arche/consequence/consequence.py` | Must remain inert record shape until consequence inference is explicitly designed. |
| `backend/arche/consequence/consequence_chain.py` | Must preserve order only; do not infer or score records here. |
| `backend/arche/consequence/timeline.py` | Must render only; do not infer, score, or wire records into runtime. |

---

## Architectural Mapping

```text
RAW INPUT / EXPERIENCE
        ↓
MDSA / Observation
        ↓
Packet Broker / Packet Families
        ↓
Attention / Sniffers / Triage
        ↓
Chamber / Lords
        ↓
Judgment + Pressure + Whisperers
        ↓
Tribunal + Governance
        ↓
Core / COREdinator
        ↓
Trust Balancer / Quartermaster / Routing Bridge
        ↓
Model Candidate
        ↓
Delivery Room
        ↓
Archive / Myth / Seeds
        ↓
Chronology / Event Timeline
        ↓
Consequence Engine / Consequence Timeline
        ↓
Continuity Handoff Packet
        ↓
Continuity Public API Boundary
        ↓
Continuity Consumer View
```

CHIMERA / PCE is adjacent to this runtime map. It creates persona profiles and cartridges; ARCHEngine governs runtime continuity and delivery.

---

## Working Rule

```text
Organize before adding behavior.
Stabilize before wiring execution.
Verify after every clump.
```
