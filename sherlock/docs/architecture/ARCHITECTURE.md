# SHERLOCK — Architecture

The production ingestion lifecycle and authoritative stage contract are documented in `../lifecycle/INGESTION_LIFECYCLE.md`. Chronos terminal-state, retry, lease, and recovery semantics are documented in `../lifecycle/CHRONOS_LIFECYCLE.md`. The source-backed investigation plan, drawer, specialist, finding, and brief contract is documented in `../investigation/INVESTIGATION_WORKSPACE.md`. Canonical reconstruction, streamed ZIP packaging, provenance manifests, and temporary export cleanup are documented in `../operations/ARCHIVE_EXPORT.md`. The progressive investigation lifecycle is documented in `../lifecycle/INVESTIGATION_LIFECYCLE.md`. The persisted Firestore inventory is documented in `./DATA_MODEL.md`.

This document is the constitutional reference for SHERLOCK.
All architectural decisions must remain consistent with it.

---

## 1. Vision

SHERLOCK is an evidence engine.

It exists to transform scattered AI conversation history into structured, searchable institutional memory. When a user uploads their AI archive—ChatGPT exports, Claude conversations, code sessions, documents—SHERLOCK ingests canonical evidence, populates deterministic cognitive state over it, compresses that state into persistent temporal summaries, and returns grounded answers backed by inspectable sources.

SHERLOCK is not a chatbot. It is a forensic reconstruction system that uses AI models as tools, not as authorities. Every conclusion is traceable to evidence. Every citation is verifiable.

### 1.1 System boundary — SHERLOCK, ERIE, Chronos

SHERLOCK is the application and demo. It hosts two prototyped architectures inside it:

- **ERIE** — the epistemic/cognitive architecture being prototyped inside SHERLOCK. In this codebase ERIE manages **evidence-backed epistemic state and purposeful investigation**: it deterministically derives events, projections, known unknowns, contradictions, supersession, dependencies, causality, targets, criteria, and commitments from canonical evidence, and exposes that state to investigation.
- **Chronos** — the persistent historical/cognitive memory architecture being prototyped inside SHERLOCK. In this codebase Chronos spans ingestion-time population (nouns, events, projections), deterministic narrative reconstruction, and the persistent temporal summary hierarchy (DAY → WEEK → MONTH → YEAR).

The SHERLOCK prototype is **not** the permanent ERIE implementation, and SHERLOCK does **not** own the final Chronos architecture. They are demonstrations of those architectures running inside SHERLOCK's evidence engine.

---

## 2. Design Philosophy

**Evidence before inference.**
An answer without sources is an opinion. SHERLOCK does not produce opinions.

**Provenance matters.**
Every artifact carries its origin. Timestamps are weighted by authority. Sources are preserved, not summarized away.

**Trust through transparency.**
The reasoning behind every conclusion is visible. Agent decisions are logged. Model routing choices are recorded. Deterministic epistemic state is observable. The user sees the investigation, not just the result.

**Deterministic processing where possible.**
Lestrade and Wiggins perform deterministic specialist analysis, Mycroft coordinates the investigation, Chronos populates deterministic cognition, ERIE derives epistemic state, and the temporal-summary hierarchy compresses populated history — all without calling language models. These stages operate on rules, patterns, and structural analysis, making their work auditable and reproducible.

**Existence precedes understanding.**
Nouns establish what has been observed before anything is interpreted. Existence is universal; materialization is earned (see §7.2).

**Population before summarization.**
Chronos population establishes deterministic cognitive state before temporal summarization begins. Higher temporal resolutions are built from lower temporal resolutions rather than repeatedly rereading the raw artifact corpus.

**Summaries guide investigation. Evidence proves conclusions.**
Investigation starts at the highest relevant summary resolution and descends toward events and canonical evidence only when more resolution or proof is required.

**AI assists, evidence decides.**
Language models are used for synthesis, chat, question generation, claim reasoning, and paid report generation. They never fabricate citations. They never determine canonical truth. They work within evidence windows extracted from real artifacts and bounded deterministic state.

---

## 3. Core Principles

| Principle | Meaning |
|-----------|---------|
| **Source-backed answers** | Every claim must trace to a specific artifact, conversation, or document. |
| **Reproducibility** | Given the same inputs, SHERLOCK produces the same investigation. |
| **Recoverability** | Every milestone, every state, every decision can be recovered and verified. |
| **Explainability** | The user can inspect why a conclusion was reached, which agents contributed, and what evidence was used. |
| **Modularity** | Each subsystem has a single responsibility. Components can be tested, replaced, or extended independently. |
| **Provider discipline** | Model routing is capability-based, but the active execution path is Vertex AI Gemini (see §10). |
| **Graceful degradation** | When a component fails—provider outage, stalled job, malformed input—the system retries, falls back, or reports the failure without corrupting the investigation. |
| **ERIE owns epistemic state** | Deterministic cognition is authoritative for what is known, unknown, conflicted, or incomplete. Agents investigate; they do not own truth. |
| **Summary absence is not evidence absence** | A missing fact in a summary is not proof the evidence lacks it; the system descends or falls through to lower-resolution retrieval. |
| **Canonical evidence is authoritative** | Summaries compress, route, and orient investigation. They never replace canonical evidence, and agents/models never rewrite source evidence. |

---

## 4. System Overview

SHERLOCK runs on Firebase:

```
┌─────────────────────────────────────────────────────────────┐
│                        CLIENT                               │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ Landing   │  │ About Page   │  │ Mission Control      │  │
│  │ (/)       │  │ (/about)     │  │ (/app)               │  │
│  │           │  │              │  │                      │  │
│  │ Splash    │  │ Marketing    │  │ ┌────────────────┐   │  │
│  │ entry     │  │ + CTA        │  │ │ Welcome Modal  │   │  │
│  └──────────┘  └──────────────┘  │ │ (Privacy Gate) │   │  │
│                                   │ └────────────────┘   │  │
│                                   │ ┌────────────────┐   │  │
│                                   │ │ Header / Nav   │   │  │
│                                   │ └────────────────┘   │  │
│                                   │ ┌────────────────┐   │  │
│                                   │ │ View Panes     │   │  │
│                                   │ │ - Dashboard    │   │  │
│                                   │ │ - Pocket Watch │   │  │
│                                   │ │ - Chambers     │   │  │
│                                   │ │ - Settings     │   │  │
│                                   │ └────────────────┘   │  │
│                                   └──────────────────────┘  │
│                                     Vanilla JS + Firebase SDK│
└─────────────────────────┬───────────────────────────────────┘
                          │ Firestore onSnapshot / Storage
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                      FIREBASE                                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ Firestore     │  │ Storage      │  │ Cloud Functions  │  │
│  │               │  │              │  │                  │  │
│  │ Artifacts     │  │ User files   │  │ Ingestion        │  │
│  │ Investigations│  │ Archives     │  │ Agents           │  │
│  │ Timeline      │  │ Sources      │  │ Chronos          │  │
│  │ ERIE state    │  │              │  │ ERIE             │  │
│  │ Temporal sums │  │              │  │ Mycroft          │  │
│  │ Noun summaries│  │              │  │ WATSON reports   │  │
│  │ Telemetry     │  │              │  │                  │  │
│  │ Users         │  │              │  │                  │  │
│  └──────────────┘  └──────────────┘  └──────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

---

## 5. Major Components

### 5.1 Upload Pipeline

**Entry point:** Client-side upload to Firebase Storage, then Firestore job creation.

The pipeline receives user files—archives, conversation exports, documents, images—and produces normalized artifacts. Files are downloaded from Storage, inspected by magic bytes, classified by extension, and processed according to type. Archives are extracted. Conversations are parsed. Text is tokenized. Every output artifact receives a deterministic ID based on content checksum.

The pipeline is append-oriented. Uploads never overwrite existing data. New artifacts are added to the user's project scope.

**Key constraint:** Maximum 500 conversations, 200 messages per conversation, 10 million extracted characters, 1 GB archive size.

### 5.2 Evidence Classifier

Every artifact is classified into one of three evidence classes:

| Class | Meaning |
|-------|---------|
| **Primary** | Original user-created content: conversations, documents, code, images, media |
| **Secondary** | Derived artifacts: thumbnails, OCR output, transcriptions, summaries, previews |
| **System** | Non-evidence operational files: manifests, OS metadata, internally generated records |

Classification is rule-based and deterministic. The classifier applies eleven priority rules, from known system filenames down to content-based heuristics. System-class artifacts are filtered from evidence presentation and investigation pipelines.

### 5.3 Chronos — Population and Temporal Compression

**Purpose:** Persistent historical cognition over canonical evidence.

Chronos is no longer only timeline reconstruction. It is the prototyped persistent historical/cognitive memory layer, and it operates in two ordered phases:

1. **Population** — deterministic cognitive state is established from canonical evidence during and after ingestion (see §6).
2. **Temporal compression** — the populated history is compressed into a persistent DAY → WEEK → MONTH → YEAR summary hierarchy (see §8).

Population happens **before** summarization begins. The two phases are separate; raw uploads are never summarized directly into temporal summaries.

Chronos still includes the earlier deterministic capabilities:

**Timestamp Authority Levels:**

| Level | Meaning | Example |
|-------|---------|---------|
| **L1** | Source-native timestamps | Conversation `created_at` field from the AI provider |
| **L2** | Source-level inferred | File export timestamp, archive creation date |
| **L3** | Ingestion-based | When SHERLOCK processed the artifact |

L1 timestamps are most trustworthy. L3 timestamps reflect processing order, not activity order. Temporal placement uses legitimate evidence/event time only; ingestion/processing/write time is never used as historical time, and undated material is preserved as temporally unresolved rather than forced into a fabricated day.

**Session Detection:** Chronos groups events into candidate sessions using a 45-minute gap threshold. Activity within a session is contiguous; gaps between sessions indicate separate work periods.

### 5.3.1 Narrative Reconstruction

After Chronos selects the canonical artifact set, the Narrative Reconstruction Engine builds normalized transcripts, stable project identities, typed evidence-backed events, project arcs, and an overall journey summary. Narrative events are projected into Pocket Watch while retaining direct artifact, conversation, transcript, and source references.

Each conclusion is explicitly labeled `confirmed`, `inferred`, or `unresolved`. The engine never upgrades inference to confirmed fact merely because multiple derived records repeat it. See `./NARRATIVE_RECONSTRUCTION.md`.

### 5.4 Chambers

**Purpose:** Evidence workspace for browsing, inspecting, and interacting with ingested artifacts.

Chambers is the forensic examination room. It presents the user's artifacts organized by type, evidence class, and source. It supports filtering, inspection, and direct artifact examination.

The Chambers view renders in real-time via Firestore `onSnapshot` listeners. No polling. No refresh required.

### 5.5 Investigation Engine

**Purpose:** Orchestrates multi-agent investigation, both user-triggered and epistemic-state-triggered.

When a user asks SHERLOCK a question, the investigation engine:

1. Determines whether the question has a temporal scope
2. Searches the relevant summary surfaces first (summary-first retrieval)
3. Descends toward events and canonical evidence only when more resolution or proof is required
4. Falls back to bounded artifact retrieval when summaries do not match
5. Builds an investigation plan via Mycroft (where used)
6. Dispatches specialist agents
7. Collects findings
8. Synthesizes a grounded conclusion

Separately, the engine dispatches **ERIE-driven investigations**: deterministic epistemic state (known unknowns, contradictions) is translated into investigative opportunities that existing agents work through the existing task system (see §9.3).

### 5.6 Lestrade — Evidence Integrity Specialist

**Responsibility:** Evidence integrity verification.

Lestrade verifies evidence integrity, provenance, source quality, and contradictions. The stable internal identifier remains `smith` for historical compatibility.

**Decisions:** `ACCEPT_EVIDENCE`, `FLAG_EVIDENCE`, `REJECT_EVIDENCE`

**Constraint:** Lestrade never reconstructs chronology, infers intent, or calls language models. It is deterministic.

### 5.7 Wiggins — Evidence Association Specialist

**Responsibility:** Structural logic, relationship discovery, and ERIE-driven investigation.

Wiggins identifies related evidence structures, source groupings, and connections between artifacts. It organizes conversations, files, and attachments into meaningful structures before SHERLOCK reasons over them.

Wiggins additionally performs **ERIE-driven investigations**: when ERIE state contains an unresolved known unknown or contradiction, Wiggins receives a `relationship_discovery` task carrying bounded ERIE context (subject, relation, unresolved field, opportunity identity) and searches existing canonical evidence through the bounded retrieval path, classifying the result as `evidence_found`, `no_evidence_found`, `ambiguous`, or `conflicting`. Wiggins **never** declares canonical truth, never mutates ERIE state, and never fills an unknown by inference. No evidence found means the unknown remains unknown; ambiguity remains ambiguity; conflict remains conflict.

**Constraint:** Wiggins never calls models. Its ERIE-driven investigations use **zero model calls** — opportunity derivation and result classification are fully deterministic.

### 5.8 Internal Reconstruction Worker

**Responsibility:** Historical reconstruction from validated evidence.

The legacy `watson` worker performs chronological reconstruction, detects temporal gaps, identifies milestones, and assesses evidence quality under Mycroft's coordination. It depends on findings from both Lestrade and Wiggins and is not a separate user-facing canon identity.

**Constraint:** The reconstruction worker never calls models, produces narrative, identifies structure, or assesses integrity. It is deterministic.

### 5.9 Mycroft — Investigation Coordinator

**Responsibility:** Plan management, task dispatch, dependency tracking, stall recovery.

Mycroft validates investigation plans, creates specialist assignments, dispatches work while respecting dependency chains, monitors progress, and signals when synthesis is ready. The stable internal identifier and orchestration module name remain `theco`.

**Constraint:** Mycroft never interprets evidence, answers users, chooses models, or produces narrative. Coordination is deterministic and auditable.

### 5.10 Canonical investigative hierarchy

| Canon Name | Role |
|------------|------|
| Lestrade | Evidence Integrity Specialist |
| Wiggins | Evidence Association Specialist |
| Mycroft | Investigation Coordinator |
| SHERLOCK | Investigative Conclusion |
| WATSON | Reconstruction worker + paid premium report generation |
| Chronos | Population and temporal compression cognition |

Legacy identifiers such as `smith`, `theco`, `watson`, and `47` remain in storage, telemetry, deployed callable names, and module names where changing them would break historical investigations or integrations. Active presentation resolves them through the canonical display-name mapping.

Additional implemented specialist: the **reasoning specialist** (`reasoning_specialist`) — a model-backed challenge engine that reasons about individual claims on demand (hypotheses and assumptions are deterministic; the critique is model-generated).

### 5.11 SHERLOCK Synthesis

**Responsibility:** Aggregates specialist findings into a grounded conclusion.

After Lestrade and Wiggins complete specialist work and Mycroft completes coordination, synthesis aggregates findings, detects contradictions, evaluates confidence levels, and generates SHERLOCK's final investigation conclusion using a language model.

Synthesis is one of several model callers (see §10.1). The model works within evidence windows extracted from real artifacts. It does not search the internet. It does not fabricate citations.

### 5.12 Model Routing

**Purpose:** Capability-based model selection with a single active execution path.

Callers request a capability tier (fast, balanced, reasoning). The `modelRouter`/`costBoss` layer normalizes requests and gates strategy, and the `modelExecutor` executes **Vertex AI Gemini** (`gemini-3.7-flash`, project `sherlock-xprize`, location `global`, ADC authentication). The registry also declares OpenRouter model entries, but the active executor always calls Gemini — OpenRouter is not an active fallback path in the current implementation. There is no API-key dependency; ADC is used.

Every model call is recorded in `investigations/{id}/llmCalls/{callId}` with provider, model, purpose, latency, token counts, and estimated cost.

---

## 6. Chronos Population

Population establishes deterministic cognitive state from canonical evidence. Everything listed here is implemented and persisted; nothing is a model output.

### 6.1 Noun existence

Nouns are deterministically extracted from canonical evidence during population. They answer *what exists* in the case. Noun existence is indexed before any interpretation:

- `nounManifests` — existence shards: which nouns exist and in which artifacts (existence layer is complete; no top-N truncation).
- `nounSummaries` — the materialized subset with scoring metadata (see §7).
- `state/nounSummary` — build state and counts (`discoveredNounCount`, `existenceNounCount`, `materializedNounCount`).

Existence is universal; materialization is earned. A noun's existence must never disappear merely because it has low frequency.

### 6.2 Events

Deterministic event extraction (pattern-based, model-free) records typed historical events from artifact content — e.g. `works_for`, `selected`, `rejected`, hiring/joining/decision classes — each with a canonical identity (`ev_{hash}`), subject, values, temporal signal (early/late/current where the sentence supports it), weekday, and bounded evidence references (`evidenceRefs: [{artifactId, recordIndex, occurrenceIndex, sentence}]`).

### 6.3 Projections (relationships)

ERIE projections represent derived epistemic state about a relationship between a subject and an object: `works_for`, `selected`, `rejected`. A projection's object is in one of three deterministic states:

- `known` — an established value (optionally multi-valued),
- `known_unknown` — an explicitly preserved unresolved value,
- `conflicted` — multiple supported candidates with no winner.

Projection identity is deterministic (`proj_{hash(caseId, subject, relation)}`); rebuilding produces the same identities.

### 6.4 Known unknowns

An unresolved value is preserved as unresolved. Conceptually:

```
Alice
works_for
______
```

The blank is valid epistemic state, not invalid knowledge. It is stored as `object.state === "known_unknown"` on the projection. Resolution happens only through deterministic cognition over legitimate evidence paths — never by agent assertion or model inference.

### 6.5 Contradictions

Conflicting evidence produces a `conflicted` projection with its supported candidates and provenance. The system **preserves** the conflict rather than forcing a resolution. There is no automated conflict resolution by agents or models; resolution may emerge only from deterministic evaluation of evidence that establishes a legitimate transition.

### 6.6 Supersession

When later evidence establishes a new value for a relationship, the current projection changes while the earlier state remains a historical record: `resolutionHistory` records superseded stages (`superseded`, `resolved_from_conflict`). Historical truth is never rewritten — the current projected state is distinguished from the historical record.

### 6.7 Dependencies and causality

Evidence-backed event dependencies are persisted with deterministic identity (`dep_{hash}`): `precedes`, `connected_to`, `contributes_to`, `causes`, each with its temporal/causal basis and evidence references. Chain traversal is bounded. Causal links are deterministic and evidence-backed; models never create canonical causal links.

### 6.8 Targets and criteria

Investigation targets are derived deterministically with satisfaction state (`unknown`, `partial`, `satisfied`, `unsatisfied`, `conflicted`), criteria completeness, and satisfaction history. Criteria carry requirement strength and their own state + evidence refs. Satisfaction is evaluated deterministically; it is never recomputed or declared by agents or models.

### 6.9 Commitments

Where the evidence genuinely supports it, commitments are admitted with a strict deterministic admission gate (role-label speakers, negation, conditionals, and contracted pronouns are rejected; the demo corpus legitimately contains zero defensible commitments). Fulfillment state (`open`, `fulfilled`, `unfulfilled`, `conflicted`, `unknown`) is evaluated deterministically with an `evaluationReason`.

### 6.10 Population completion boundary

Noun summary build and ERIE ledger build run from `onSourceSignalCompleted` when all source signals are complete. Temporal summarization runs **after** population at the same boundary (idempotent, diffed). ERIE-driven agent dispatch also runs from this boundary.

---

## 7. Noun Summaries (SHERLOCK prototype)

Noun summaries answer *what exists* with deterministic scoring. They are **not** the temporal summary system.

- **Canonical source:** deterministic extraction from canonical artifacts.
- **Persistence:** `nounSummaries` (materialized subset) + `nounManifests` (existence shards) + `state/nounSummary` (state and counts).
- **Per-noun fields:** `occurrenceCount` (observed occurrences), `evidenceCount` (distinct artifacts), `evidenceRefs`, `sumScore`, `novelScore`.

**SUM and NOVEL are independent dimensions — not a combined master score.**

- `sumScore = round4(0.5 * (occurrenceCount / maxOccurrence) + 0.5 * (evidenceCount / N))` — range [0, 1]
- `novelScore = round4(log((N + 1) / (evidenceCount + 1)))`

**Worthiness-based materialization** (as implemented, derived from measured live distributions):

- SUM-qualified: `sumScore >= P95(sumScore)` over the case.
- NOVEL-qualified: `novelScore > 0` AND `occurrenceCount >= 2` AND `occurrenceCount >= 2 * evidenceCount` (observed at least twice, concentrated in few artifacts).

`existenceNounCount == discoveredNounCount` always; `materializedNounCount <= discoveredNounCount` by design. Lookup: when chat retrieval finds no windows, the noun layer descends through `nounSummaries`/`nounManifests` evidence refs to artifacts. All of this is deterministic — noun extraction and scoring never use a model.

---

## 8. Temporal Summaries

Temporal summaries are persistent Chronos prototype objects that answer *what was happening during this period*. They are **not** transient chat context and **not** merely generated reports — they form a resolution hierarchy over historical state with downward provenance:

```
YEAR
  ↓
MONTH
  ↓
WEEK
  ↓
DAY
  ↓
EVENT
  ↓
EVIDENCE
```

### 8.1 Identity and semantics

- Deterministic identity per case, level, and period: `day_2026-08-14`, `week_2026-W33`, `month_2026-08`, `year_2026`. Rebuilding the same period updates the same identity — never a duplicate.
- Calendar semantics: DAY = calendar date; WEEK = ISO-8601 week (Jan-4 rule); MONTH = calendar month; YEAR = calendar year. Bucketing is UTC.
- Source time: canonical event/artifact time only. Undated evidence is excluded from the hierarchy — never assigned a fabricated date.

### 8.2 Build order and provenance

- DAY is built from populated evidence for that day (deterministic membership).
- WEEK consumes DAY summaries.
- MONTH consumes WEEK summaries (and lower summaries; never a raw corpus rescan).
- YEAR consumes MONTH summaries.

Parents never reread the raw artifact corpus. Each summary preserves downward provenance: DAY carries `evidenceIds`/`derivedFrom`, parents carry `childSummaryIds`/`derivedFrom.tier`, and `sourceHash` makes content deterministic and diffable.

### 8.3 Lifecycle and incremental refinement

- Summaries carry `status: complete` plus `refinement.status` (ok/stale). `state/chronosSummaryGeneration` records build status (complete/partial), counts, and failed periods.
- **Upward invalidation:** a new event on a day dirties that DAY and only its affected WEEK → MONTH → YEAR ancestors. Unrelated periods are never rebuilt.
- **Idempotency:** repeated builds diff by `sourceHash` and write nothing for unchanged periods; no duplicated summaries, child refs, or event refs.
- **Failure behavior:** a failed DAY aborts ancestor rebuild; affected ancestors are marked stale and never appear falsely ready; the state doc records the failure; retry uses the same canonical identities.

### 8.4 Summary-first investigation

Investigation prefers the highest relevant summary resolution:

```
QUESTION
  ↓
TEMPORAL SCOPE RESOLUTION (deterministic: year/month/week/day)
  ↓
HIGHEST RELEVANT SUMMARY
  ├── sufficient → answer from summaries (bounded context)
  └── insufficient → descend via childSummaryIds → next tier → events → evidence
```

- Ask Sherlock resolves a temporal scope deterministically (`in 2025` → year, `August` → month, `2026-08-14` → day, `week of ...` → week) and starts retrieval at that tier, descending one level only when the scoped summary does not match; no-scope history questions use the existing summary-first surfaces (temporal summaries, timeline events, Wiggins structure, synthesis), with a bounded raw artifact fallback.
- **Stop rule:** a sufficient broad summary is used without descending. **Descent rule:** descend for detail, provenance, WHY questions, contradictions, or when the summary exposes unresolved state.
- **Summary absence is not evidence absence.** A missing fact in a summary is never treated as proof the evidence lacks it; the system descends or falls through to existing retrieval. This is the epistemic invariant that came out of the Bret synthetic case.
- **Evidence authority:** summaries navigate and compress; events/cognitive state represent deterministically; canonical evidence proves. A summary never becomes an epistemic dead end.

---

## 9. ERIE-Driven Investigation

ERIE knows what is known, unknown, conflicted, or incomplete. Agents use that state to decide what to investigate next — and they do not own truth.

### 9.1 The loop

```
ERIE EPISTEMIC STATE (known unknown / contradiction)
  ↓
DETERMINISTIC INVESTIGATIVE OPPORTUNITY (derived, not persisted as a ledger)
  ↓
EXISTING TASK SYSTEM (one active task per opportunity)
  ↓
WIGGINS (relationship_discovery task; bounded ERIE context only)
  ↓
BOUNDED EVIDENCE SEARCH (existing retrieval, ≤6 artifacts, ≤4000 chars each)
  ↓
AGENT DECISION (ERIE_UNKNOWN_INVESTIGATED; result recorded in the decision ledger)
  ↓
ERIE REEVALUATION / PRESERVED STATE (no direct mutation by the agent)
```

### 9.2 Investigative opportunities

- Derivation is deterministic from existing ERIE projections: `known_unknown` → `opp_unknown_{projId}`, `contradiction` → `opp_conflict_{projId}`. Same unresolved state → same opportunity identity; resolved state → no opportunity.
- Opportunities are **derived**, not persisted in a new ledger — the task system is the only persistence boundary.
- **Deduplication:** same opportunity → one active task (`metadata.opportunityId`); terminal open, refresh, unchanged rebuild, and repeated orchestration create nothing; completed investigations are never auto-recreated (no autonomous retry scheduling; re-dispatch is a deliberate human action via the `dispatchErieOpportunities` callable).
- Agent selection: Wiggins (`evidence_association_specialist`), the evidence **association** specialist — an unresolved `subject relation ______` is an unresolved association.

### 9.3 Boundaries (verified in code and tests)

- Agent input is bounded ERIE context: subject, relation, unresolved field, candidates, opportunity identity — never the corpus or the whole ERIE world.
- Agents **never** directly mutate ERIE projections, events, targets, criteria, or commitments.
- Gemini never creates opportunities, never determines whether an unknown exists, and never resolves unknowns or contradictions.
- No evidence found → unknown remains unknown. Ambiguous evidence → uncertainty preserved. Conflicting evidence → conflict preserved (more contradiction is a valid investigative result, not a failure).
- Canonical truth changes only through existing deterministic cognition over legitimate evidence paths.

---

## 10. Model Boundaries

### 10.1 Where Gemini is actually used

Model calls (all via Vertex AI, `gemini-3.7-flash`, ADC):

| Caller | Purpose |
|--------|---------|
| `sherlockChat` (Ask Sherlock) | Answering user questions from retrieved evidence windows + bounded ERIE/temporal context |
| `sherlockSynthesis` | Investigation synthesis and conclusions |
| `questionGenerator` | Follow-up question generation in progressive investigations |
| `reasoningSpecialist` | On-demand claim challenge/critique |
| `watsonReportGeneration` | Paid premium WATSON reports |

### 10.2 Deterministic subsystems (no model calls)

Ingestion, artifact classification, noun extraction and SUM/NOVEL scoring, noun materialization, narrative reconstruction, ERIE event extraction, projections, dependencies, targets, criteria, commitment admission and fulfillment, temporal summary generation, case-level decisions, Lestrade/Wiggins/WATSON-worker analysis, Mycroft coordination, opportunity derivation, and Wiggins ERIE-driven investigation are all deterministic.

### 10.3 Canonical truth boundary

Gemini may summarize, synthesize, organize, and produce readable prose. Gemini may **not** establish canonical truth, resolve contradictions, fill known unknowns, establish causality, create commitments, declare target satisfaction, choose temporal membership, or invent evidence. Deterministic cognition is authoritative for epistemic state.

---

## 11. Observability

### 11.1 Agent Decisions terminal

The **AGENT DECISIONS** terminal is the observable cognition surface. It is an observability projection/interface — **not** a canonical ledger. It exposes:

- **AGENT records** — operational/investigative decisions from the existing decision ledger (`investigations/{id}/decisions`, `tasks`, `claims`, `evidence`, `synthesis`), including ERIE-driven investigation decisions (`ERIE_UNKNOWN_INVESTIGATED`).
- **ERIE records** — a bounded projection of deterministic cognition: NOUN, EVENT, UNKNOWN, CONTRADICTION, SUPERSESSION, PROJECTION, CAUSALITY, DEPENDENCY, TARGET, CRITERION, COMMITMENT, and CHRONOS (temporal hierarchy counts).
- **Source filters** — ALL / AGENT / ERIE, presentation-only (never recomputes cognition).
- **Provenance expansion** — per-record canonical refs and evidence refs; ERIE records carry no fabricated timestamps.
- **Task/decision visibility** — the tasks and decisions streams render the actual persisted records, including `relationship_discovery` tasks and their results.

---

## 12. WATSON Reports (append-only)

WATSON premium report generation is **append-only**, not a singleton:

- **Per-run identity:** every run has its own immutable `generationId`; `generationId == reportId == exportId` (one-to-one immutable run identity).
- **Paths:** `users/{uid}/watsonReportGenerations/{generationId}`, `users/{uid}/watsonReports/{caseId}/reports/{generationId}`, `users/{uid}/watsonExports/{generationId}`.
- **Latest pointer:** the entitlement record holds `latestGenerationId`; "RUN WATSON AGAIN" creates a new immutable generation rather than overwriting the previous one.
- **Active-run guard:** a duplicate submission while the latest run is active returns the existing run instead of starting a second one.
- **Idempotency:** repeated submissions with the same identity do not duplicate runs.
- **Legacy preservation:** pre-append-only singleton paths (`watsonReportGenerations/{caseId}`, `watsonReports/{caseId}/reports/current`, `watsonExports/{caseId}`) remain **read-only for compatibility** and are never overwritten.
- **PDF identity:** exports (including PDFs) are keyed by the immutable generation identity; history is preserved per run.

---

## 13. Data Flow

The exact Firestore paths, ownership, classifications, and retirement
conditions are defined in `./DATA_MODEL.md`. `./IDENTITY_RELATIONSHIPS.md` defines
the versioned identity contract. Product terminology is case-centric; new cases
use a required, immutable project parent with `projectId == caseId`. Historical
`project_sherlock_live` data may predate that parent.

### 13.1 Complete Lifecycle

```
SOURCE
  │  User uploads file to drop zone
  │  uploader.js → Firebase Storage → Firestore source doc + job doc
  ▼
INGESTION
  │  worker.js triggered by Firestore job write
  │  Downloads from Storage, inspects by magic bytes
  ▼
CANONICAL EVIDENCE
  │  Archives extracted, conversations parsed, text tokenized
  │  Deterministic artifact identities (SHA-256 checksums) + evidence classes
  ▼
CHRONOS / ERIE POPULATION
  │  Nouns (existence + SUM/NOVEL) · events · projections
  │  known unknowns · contradictions · supersession
  │  dependencies · causality · targets · criteria · commitments
  ▼
TEMPORAL COMPRESSION
  │  DAY summaries → WEEK summaries → MONTH summaries → YEAR summaries
  │  (each level consumes the level beneath; no raw corpus rescan)
  ▼
INVESTIGATION
  │  User question → temporal scope → highest relevant summary
  │  ERIE state → investigative opportunity → existing agent (Wiggins)
  ▼
SELECTIVE DESCENT
  │  Summary → child summaries → events → canonical evidence
  │  (only when more resolution or proof is required)
  ▼
CITED ANSWER / REPORT
     Grounded conclusion with inspectable citations; append-only WATSON runs
```

### 13.2 Real-Time Sync

The frontend uses Firestore `onSnapshot` listeners for live persisted updates.
Its workspace state is a projection of snapshots plus local interaction state;
it is not persisted as one canonical workspace document. There is no polling
for the primary dashboard feeds. When an agent completes work, mirrored
telemetry makes the result visible immediately.

Agent telemetry is mirrored from the investigation subsystem to the user's project scope, providing a live operational view of agent activity.

---

## 14. Investigation Pipeline

### 14.1 Agent Dependency Graph

```
User Question
    │
    ▼
Temporal scope resolution → summary-first retrieval → descent
    │
    ▼
Mycroft creates investigation plan
    │
    ├──→ Lestrade (integrity_scan)       ──┐
    │                                       ├── Parallel, no dependencies
    └──→ Wiggins (structure_scan)       ──┘
                    │
                    ▼  (both must complete)
               Reconstruction worker      ── Depends on Lestrade + Wiggins
                    │
                    ▼
               SHERLOCK Synthesis          ── Aggregates all findings
                    │
                    ▼
               Grounded Answer             ── Response to user
```

Separately, epistemic-state-driven dispatch runs without a user question:

```
ERIE known unknown / contradiction
    │
    ▼
deriveOpportunities (deterministic identity + priority)
    │
    ▼
existing task system (relationship_discovery; deduplicated)
    │
    ▼
Wiggins bounded evidence search → classified result
    │
    ▼
decision recorded → ERIE state preserved or reevaluated
```

### 14.2 Assignment Lifecycle

```
pending → eligible → dispatched → running → complete
                                          → failed → (retry) → pending
                                          → escalated
```

Mycroft enforces:
- Maximum 10 assignments per plan
- Circular dependency detection
- Agent/type capability validation (Lestrade only does integrity scans, etc.)
- Stall detection (10-minute timeout)
- Retry budget (3 attempts, then hard-fail)

### 14.3 Task Execution

Tasks use Firestore transactions for atomic claiming. This prevents double-dispatch. A task can only be claimed by one worker at a time.

Each worker calls `processTask(investigationId, taskId)` to claim and execute. Findings are written to `investigations/{id}/findings/` and decisions to `investigations/{id}/decisions/`. ERIE-driven tasks carry bounded opportunity metadata (`metadata.opportunityId`, `metadata.erieProjectionId`, `metadata.subjectNoun`, `metadata.relation`) and write their result to the task record.

---

## 15. Evidence Model

### 15.1 Evidence Classes

| Class | Purpose | Filtered From |
|-------|---------|---------------|
| **Primary** | Original user content | Nothing — always visible |
| **Secondary** | Derived artifacts | Investigation pipeline (by default) |
| **System** | Operational files | Evidence presentation, investigation pipeline |

### 15.2 Artifact Identity

Every artifact receives a deterministic ID generated from:
- Source ID (which upload produced it)
- Content checksum (SHA-256, truncated to 16 hex characters)
- Position within the source (for multi-file archives)

Artifact IDs are reproducible. The same file uploaded twice produces the same artifact ID. This prevents duplication and enables deduplication.

### 15.3 Timestamp Authority

| Level | Source | Trust |
|-------|--------|-------|
| **L1** | Provider-native timestamps (e.g., `created_at` in conversation export) | Highest |
| **L2** | Source-level metadata (e.g., file export date, archive timestamp) | Medium |
| **L3** | Ingestion timestamp (when SHERLOCK processed the artifact) | Lowest |

Authority levels are surfaced in the UI and used by Chronos for temporal bucketing.

### 15.4 Evidence Windows

When searching for relevant evidence, SHERLOCK extracts contextual snippets (evidence windows) around term matches. Windows are scored by:
- Term frequency within the window
- Title/filename proximity (3-5x boost)
- Coverage (how many query terms appear)
- Proximity (how close terms are to each other)

Confidence is computed from the number and quality of corroborating sources.

### 15.5 Citation Strategy

Every claim in a SHERLOCK response must trace to a specific artifact. Citations reference:
- Artifact ID
- Source file
- Conversation or document context
- Evidence window (the specific text snippet)

The user can inspect any citation to verify the source material.

---

## 16. Storage Model

### 16.1 Firestore Collections

The complete inventory — including ERIE state, noun summaries, temporal summaries, WATSON generations, and investigation subcollections — is documented in `./DATA_MODEL.md`. The principal scopes are:

```
/
├── jobs/{jobId}                               Global job queue
│
├── users/{userId}/
│   ├── projects/{projectId}/
│   │   ├── sources/{sourceId}                 Uploaded file metadata
│   │   ├── scanResults/{resultId}             Historical compatibility only
│   │   ├── artifacts/{artifactId}             Canonical artifact records
│   │   ├── nounManifests/{noun}               Noun existence shards
│   │   ├── nounSummaries/{noun}               Materialized noun summaries (SUM/NOVEL)
│   │   ├── erieEvents/{eventId}               Deterministic events
│   │   ├── erieProjections/{projectionId}     Epistemic projections (known/unknown/conflicted)
│   │   ├── erieEventDependencies/{depId}      Evidence-backed dependencies/causality
│   │   ├── erieTargets/{targetId}             Investigation targets + satisfaction state
│   │   ├── erieCriteria/{criterionId}         Target criteria + state
│   │   ├── erieCommitments/{commitmentId}     Admitted commitments + fulfillment
│   │   ├── temporalSummaries/{summaryId}      DAY/WEEK/MONTH/YEAR hierarchy
│   │   ├── timelineEvents/{eventId}           Reconstructed timeline events
│   │   ├── state/erieLedger                   ERIE build state
│   │   ├── state/nounSummary                  Noun build state and counts
│   │   ├── state/chronosSummaryGeneration     Temporal summary build state
│   │   └── agentTelemetry/{telemetryId}       Agent activity logs
│   ├── watsonReportGenerations/{generationId} Append-only WATSON run records
│   ├── watsonReports/{caseId}/reports/{genId} Immutable per-run reports
│   ├── watsonExports/{generationId}           Per-run exports (incl. PDFs)
│   └── cases/{caseId}                         User-created investigation cases
│
└── investigations/{investigationId}/
    ├── plans/{planId}                         Mycroft investigation plans
    ├── assignments/{assignmentId}             Agent assignments
    ├── tasks/{taskId}                         Worker tasks (incl. ERIE-driven)
    ├── findings/{findingId}                   Agent findings
    ├── decisions/{decisionId}                 Agent decisions (incl. ERIE_UNKNOWN_INVESTIGATED)
    ├── evidence/{evidenceId}                  Investigation evidence docs
    ├── llmCalls/{callId}                      Model call audit
    └── synthesis/latest                       Final synthesis result
```

`state/scanResultsCompatibility` is backend-written internal observability. It
records aggregate artifact reads, misses, successful/failed fallbacks,
relationship mode, subsystem, timestamps, and hashed source identifiers. It
contains no evidence text, filenames, tokens, or raw user identifiers. The
read-only developer report and objective retirement gates are defined in
`../../archive/migrations/SCANRESULTS_RETIREMENT_READINESS.md`.

### 16.2 Firebase Storage

```
users/{userId}/projects/{projectId}/sources/{sourceId}/{timestamp}_{fileName}
```

Original files are preserved. Ingestion never modifies source files.

### 16.3 Data Boundaries

- **User isolation:** All data scoped to `users/{uid}/projects/{projectId}/`. Users cannot access each other's data.
- **Project isolation:** Each project is an independent evidence scope.
- **Append-oriented:** Uploads add artifacts. They never overwrite or delete existing data.
- **Deletion:** Explicit user action via `deleteSourceData` or `deleteUserData`. Not triggered automatically.

### 16.4 Security Rules

- Users can only read/write their own `users/{uid}` subtree
- Jobs are readable by owner or admin
- Agent telemetry is readable by owner, writable by admin only
- Storage access restricted to the user's own path

---

## 17. Privacy & Security

### 17.1 User Ownership

Users own their data. SHERLOCK processes uploaded files to produce artifacts and investigations, but the original files and all derived data belong to the user.

### 17.2 Import Model

Import is append-oriented. Uploads add new artifacts without modifying existing data. The same file uploaded twice is deduplicated by artifact identity (content checksum).

### 17.3 Deletion

Users can delete individual sources or reset one selected case workspace.
Workspace Reset resolves and validates one immutable identity context before
mutation, then reuses that exact `uid`/`caseId`/`projectId` tuple through
evidence, investigations, telemetry, Chronos, Mission Control, and owner-scoped
Storage cleanup. Version 1 requires `projectId == caseId`. The only historical
mode is an unambiguous case with no relationship fields using
`project_sherlock_live`. Reset is idempotent for missing already-deleted
records and never broadens scope to include a sibling case.

### 17.4 Export

Users can access and export their artifacts, investigations, and synthesis results.

### 17.5 Data Boundaries

- Data is scoped to `users/{uid}/projects/{projectId}/`
- No cross-user data access
- No cross-project data access within a user scope (by default)
- Agent telemetry is readable by the data owner only
- Admin access is restricted to specific authenticated accounts

### 17.6 Trust Assumptions

- Firebase Authentication handles identity
- Firestore Security Rules enforce data boundaries
- Cloud Functions run in a trusted environment
- The client is untrusted — all sensitive operations happen server-side

---

## 18. Architectural Invariants

These rules should not be violated. They are constitutional.

| # | Invariant | Reason |
|---|-----------|--------|
| 1 | **Evidence is immutable.** Once an artifact is written, its content and metadata are not modified by subsequent processing. | Reproducibility. If evidence changes, past investigations become invalid. |
| 2 | **Answers are grounded.** Every claim in a SHERLOCK response must trace to a specific artifact. No exceptions. | Trust. An ungrounded answer is indistinguishable from a hallucination. |
| 3 | **AI never fabricates citations.** Citations reference real artifacts with verifiable evidence windows. | Integrity. Fabricated citations destroy user trust permanently. |
| 4 | **Import is append-oriented.** Uploads never overwrite existing data. | Safety. Users must not lose existing evidence through normal operations. |
| 5 | **Chronos summaries are reproducible.** Given the same artifacts, Chronos produces the same timeline and the same deterministic summary envelopes. | Auditability. Investigations must be verifiable. |
| 6 | **Population before summarization.** Temporal summaries are built only from populated deterministic state, and higher tiers consume the tier beneath them — never a raw corpus rescan. | Architecture. Summaries compress populated history; they do not bypass population. |
| 7 | **Specialist analysis and coordination are deterministic.** Lestrade, Wiggins (including ERIE-driven investigation), the reconstruction worker, Chronos population, ERIE cognition, noun scoring, and Mycroft's coordination do not call language models. | Auditability. Deterministic stages produce reproducible, verifiable work. |
| 8 | **Mycroft coordinates, it does not interpret.** The coordinator manages plans and dispatch. It never reads evidence or produces conclusions. | Separation of concerns. Coordination logic must not influence investigation results. |
| 9 | **ERIE owns epistemic state.** Agents investigate; they never declare canonical truth, resolve contradictions by assertion, fill known unknowns by inference, or mutate ERIE projections. Evidence drives resolution through existing deterministic cognition. | Trust. Agents must not become alternate owners of truth. |
| 10 | **Summary absence is not evidence absence.** A missing fact in a summary is never treated as proof the evidence lacks it; investigation descends or falls through to lower-resolution retrieval. | Epistemic integrity. Failure to find something at one retrieval layer is not proof of absence. |
| 11 | **Temporal membership is deterministic.** The model never decides which day/week/month/year an event belongs to, and undated material is never assigned a fabricated date. | Reproducibility. Chronology cannot depend on model judgment. |
| 12 | **WATSON runs are append-only.** Every generation has an immutable identity; reruns create new records, never overwrite history, and legacy singletons remain read-only compatibility paths. | Auditability. Report history must survive reruns. |
| 13 | **All data is scoped to the user.** No cross-user access. No shared state between users. | Privacy. User data must never leak across account boundaries. |
| 14 | **Every model call is recorded.** `llmCalls` captures provider, model, purpose, latency, and token counts. | Transparency. Users and auditors must be able to see where models were used. |

---

## 19. Repository Map

```
SHERLOCK/
├── README.md                 Project overview
├── firebase.json             Hosting config, rewrites, security rules
├── firestore.rules           Firestore access rules
├── storage.rules             Storage access rules
├── docs/                     Technical documentation
│   ├── architecture/         Architecture, contracts, data model
│   ├── lifecycle/            Ingestion / Chronos / investigation lifecycles
│   ├── investigation/        Investigation workspace, artifact recovery
│   ├── development/          Frontend rules, standards, milestones
│   └── operations/           Security, access, export, ownership
│
├── .opencode/                AI assistant configuration
│   └── STANDARDS.md          AI operating instructions
│
├── public/                   Frontend (served by Firebase Hosting)
│   ├── app.html              Mission Control — main application
│   ├── about.html            Public about page
│   ├── index.html            Landing page (splash entry)
│   ├── styles.css            Mission Control visual system
│   └── src/
│       ├── app.js            Application entry point
│       ├── auth.js           Google authentication
│       ├── navigation.js     Tab switching
│       ├── uploader.js       File upload pipeline
│       ├── ui.js             UI rendering (all view components)
│       ├── dashboardSync.js  Real-time Firestore subscriptions
│       ├── artifactStore.js  Artifact subscription management
│       ├── theme.js          Theme management
│       ├── firebaseClient.js Firebase initialization
│       ├── config.js         Application configuration
│       ├── tiers.js          Access tier resolution
│       └── consoleLayout.js  Resizable console panel
│
├── functions/                Cloud Functions (server-side)
│   ├── index.js              Central function router
│   ├── worker.js             Ingestion worker
│   ├── smithWorker.js        Lestrade (legacy-compatible module name)
│   ├── agent47Worker.js      Wiggins (legacy-compatible module name;
│   │                         includes ERIE-driven relationship_discovery
│   │                         investigations — deterministic, zero model calls)
│   ├── watsonWorker.js       WATSON reconstruction worker
│   ├── watsonReportGeneration.js  Append-only paid report generations
│   ├── theco.js              Mycroft coordinator (legacy-compatible module name)
│   ├── sherlockSynthesis.js  SHERLOCK synthesis
│   ├── sherlockPromptPrimer.js  Prompt assembly
│   ├── chronosMapper.js      Chronos population (timeline, buckets, signals)
│   ├── chronosSummaryGenerator.js  Temporal summary hierarchy (DAY→YEAR)
│   ├── chronosSummaryRefinement.js  Period-scoped upward refinement
│   ├── temporalScopeResolver.js     Deterministic question→temporal scope
│   ├── temporalHierarchyRetrieval.js  Summary-first scoped retrieval + descent
│   ├── nounSummary.js        Noun existence + SUM/NOVEL materialization
│   ├── erieLedger.js         ERIE events, projections, dependencies
│   ├── erieTargets.js        ERIE targets and criteria
│   ├── erieCommitments.js    ERIE commitments and fulfillment
│   ├── erieCommitmentAdmission.js  Deterministic commitment admission gate
│   ├── erieOpportunityDispatch.js  Deterministic ERIE-driven opportunity dispatch
│   ├── erieObservability*.js (mirrored)  Bounded ERIE observability projection
│   ├── geminiRouter.js       Vertex AI Gemini boundary (ADC)
│   ├── modelRouter.js        Capability routing interface
│   ├── modelExecutor.js      Provider execution boundary
│   ├── taskManager.js        Task lifecycle (Firestore transactions)
│   ├── dispatchAgents.js     Investigation creation
│   ├── telemetryMirror.js    Agent telemetry mirroring
│   ├── resiliencyWorker.js   Stalled job recovery
│   │
│   ├── ingestion/            Ingestion sub-modules
│   │   ├── fileDiscovery.js
│   │   ├── fileClassifier.js
│   │   ├── fileSignature.js
│   │   ├── artifactIdentity.js
│   │   ├── artifactWriter.js
│   │   ├── previewExtractor.js
│   │   ├── evidenceClassifier.js
│   │   └── artifactSearch.js
│   │
│   ├── theco/                Mycroft coordination sub-modules
│   │   ├── normalizePlan.js
│   │   ├── validatePlan.js
│   │   ├── assignmentManager.js
│   │   ├── assignmentTypes.js
│   │   ├── dispatchEngine.js
│   │   ├── investigationMonitor.js
│   │   └── telemetry.js
│   │
│   └── costBoss/             Capability routing sub-modules
│       ├── decisionEngine.js
│       ├── modelRegistry.js
│       ├── normalizeRequest.js
│       ├── reasonCodes.js
│       └── telemetry.js
│
├── archive/                  Historical material
│   ├── about-history/        Historical snapshot backups
│   ├── migrations/           Completed migrations and audit papers
│   ├── handoffs/             Project handoff sheets
│   └── repairs/              Repair and recovery notes
│
└── K0Q/                      Formal verification research
```

---

## 20. Glossary

| Term | Definition |
|------|------------|
| **SHERLOCK** | The investigation engine and user-facing system. Hosts the ERIE and Chronos prototypes. |
| **ERIE** | The epistemic/cognitive architecture prototyped inside SHERLOCK. Manages evidence-backed epistemic state and purposeful investigation. |
| **Chronos** | The persistent historical/cognitive memory architecture prototyped inside SHERLOCK: population plus temporal compression. |
| **Population** | The deterministic phase that derives cognitive state (nouns, events, projections, targets, commitments, etc.) from canonical evidence. |
| **Temporal summary** | A persistent DAY/WEEK/MONTH/YEAR compression of populated history with downward provenance. |
| **Known unknown** | A preserved unresolved value in an epistemic projection (e.g. `Alice works_for ______`). |
| **Projection** | Derived epistemic state about a relationship, with object state known / known_unknown / conflicted. |
| **Artifact** | A normalized, identified unit of evidence produced by the ingestion pipeline. |
| **Evidence** | Artifact content that has been classified as primary or secondary and is available for investigation. |
| **Case** | A user-created investigative context grouping related uploads and investigations. |
| **Source** | An uploaded file that has been registered in the system but may not yet be fully processed. |
| **Investigation** | A structured inquiry into user evidence, coordinated by Mycroft and executed by specialist workers, or driven by ERIE epistemic state. |
| **Lestrade** | Evidence Integrity Specialist (`smith`). Verifies evidence integrity, provenance, source quality, and contradictions. |
| **Wiggins** | Evidence Association Specialist (`evidence_association_specialist`). Identifies structures and performs deterministic ERIE-driven investigations. |
| **Reconstruction worker** | Internal legacy `watson` implementation. Builds chronological sequences, detects gaps, and identifies milestones under Mycroft's coordination. |
| **Mycroft** | Investigation Coordinator (`theco`). Coordinates the investigation plan, specialist assignments, and progression toward synthesis. |
| **Chambers** | The evidence workspace UI. Forensic examination room for browsing and inspecting artifacts. |
| **Grounded Answer** | A conclusion backed by specific artifacts, evidence windows, and verifiable citations. |
| **Evidence Window** | A contextual snippet extracted from an artifact, scored by relevance and proximity. |
| **Capability Tier** | An abstraction over model capabilities: fast, balanced, reasoning. |
| **Task** | A unit of work assigned to an agent, tracked through lifecycle states in Firestore. |
| **Finding** | An output produced by a specialist agent after processing evidence. |
| **Decision** | A specific conclusion made by an agent (e.g., ACCEPT_EVIDENCE, FLAG_EVIDENCE, ERIE_UNKNOWN_INVESTIGATED). |
| **Timestamp Authority** | The trustworthiness of a timestamp: L1 (source-native) > L2 (source-inferred) > L3 (ingestion-based). |
| **WATSON generation** | An immutable, append-only premium report run (`generationId == reportId == exportId`). |

---

*This document is the constitutional reference for SHERLOCK. It should be updated when the system's architecture changes in ways that affect its fundamental design or principles.*
