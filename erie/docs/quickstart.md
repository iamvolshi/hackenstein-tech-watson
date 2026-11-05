# ERIE Quickstart — Asking a Question

This guide shows how to use ERIE **from outside the engine**: submit a real
question, get back either a supported answer or an explicit cannot-answer,
always with provenance.

ERIE is consumed through three public surfaces:

| Surface | What you get |
|---|---|
| `erie.application` | the composed execution entry points (`execute_question`, `execute_target`) and their result surface (`QuestionExecution`) |
| `erie.api` | contracts: `Evidence`, `EvidenceReference`, `EvidenceSet`, `EvidenceStore` |
| `erie.target` + `erie.target.retrieval` | the target-centered question→answer pipeline |
| `erie.adapters` + `erie.docket` | a ready-to-use evidence store and provenance closure |

You do not need to know anything about ERIE's internal package architecture.
Everything below imports only package-level public names.

`erie.application` is reached by name rather than re-exported from the root
`erie` package: ERIE's top-level surface is the stable `erie.api` contracts
only, and the suite enforces that no subsystem leaks into `erie.__all__`.

## Requirements

- Python ≥ 3.11
- The ERIE package importable (`pip install -e .` from the repository root)

## 1. Prepare evidence

ERIE reasons over evidence you place in a store. For a quick start, use a JSON
file of records — see [`examples/evidence.sample.json`](../examples/evidence.sample.json):

```json
[
  {
    "source_id": "acme-interview",
    "location": "transcript/42",
    "content": "Acme signed the contract on June 4.",
    "acquired_at": "2026-01-01T12:00:00"
  }
]
```

- `source_id` + `location` + `acquired_at` form the evidence's stable identity.
- `content` is the text ERIE will cite.
- `asserts` (optional) is the provider's declaration that this record
  establishes the step's proposition. ERIE counts a candidate as
  *supporting* only when the provider explicitly asserts the claim (and the
  candidate carries the expected evidence kind); records without `asserts`
  stay **retrieved** — inspectable research material — but never become
  support. Never write an `asserts` value your source material does not
  positively state: ERIE refuses rather than accept subject overlap as
  proof.

## 2. Submit a question

The reference consumer is a runnable CLI at
[`examples/erie_consumer.py`](../examples/erie_consumer.py) — it drives ERIE's
engine and adds only provider selection and presentation, with no engine
internals:

```sh
python examples/erie_consumer.py ask --store examples/evidence.sample.json "Who signed the contract?"
```

Sufficient evidence → a supported answer (evidence items shown one per line):

```json
{
  "question": "Who signed the contract?",
  "state": "answered",
  "readiness": "ready",
  "text": "Sufficient",
  "docket_id": "docket_ad9416758777d661",
  "source_references": ["acme-interview"],
  "evidence_ids": ["acme-interview|transcript/42|2026-01-01T12:00:00"],
  "unresolved_gaps": [],
  "answer_id": "rans_259aabc9b7264638",
  "trace_id": "atexp_aa424ab89f7a66be",
  "provider_failures": [],
  "evidence": [
    {"candidate_id": "rcand_358a1c5f5f9a9ff2", "source_reference": "acme-interview",
     "content_reference": "acme-interview|transcript/42|2026-01-01T12:00:00",
     "excerpt": "Acme signed the contract on June 4.",
     "provenance": "evidence_store", "evidence_kind": "evidence"}
  ],
  "retrieved_evidence": [
    {"candidate_id": "rcand_358a1c5f5f9a9ff2", "source_reference": "acme-interview",
     "content_reference": "acme-interview|transcript/42|2026-01-01T12:00:00",
     "excerpt": "Acme signed the contract on June 4.",
     "provenance": "evidence_store", "evidence_kind": "evidence"}
  ]
}
```

Insufficient evidence → ERIE preserves the gap instead of manufacturing
support, and reports no evidence for a conclusion it declined to draw:

```json
{
  "question": "Who authored the memo?",
  "state": "cannot_answer",
  "readiness": "blocked_insufficient_evidence",
  "text": "Cannot answer from the available evidence: No evidence candidates bound to this criterion. Missing: unknown.",
  "docket_id": "docket_7ed05edb73366a6b",
  "source_references": [],
  "evidence_ids": [],
  "unresolved_gaps": ["criterion_e8c11a416738ba14"],
  "answer_id": "rans_107fa8e7cfb8ddec",
  "trace_id": "atexp_5e4794f8e3e2daff",
  "provider_failures": [],
  "evidence": [],
  "retrieved_evidence": []
}
```

### Reading the result

| Field | Meaning |
|---|---|
| `state` | `answered` or `cannot_answer` |
| `readiness` | `ready` when support is sufficient; otherwise a blocking state such as `blocked_insufficient_evidence` |
| `text` | the rendered answer text |
| `docket_id` | provenance record binding the answer to its evidence and gaps |
| `source_references` | the sources the rendered answer cites — on a refusal, the sources relevant to why ERIE refused |
| `evidence_ids` | the evidence records the execution's Docket compiles |
| `unresolved_gaps` | criteria ERIE could not support — never silently dropped |
| `answer_id` / `trace_id` | deterministic identities for the answer and its exported trace |
| `provider_failures` | retrieval steps that FAILED — provider trouble, never confused with "the source knows nothing" |
| `evidence` | the evidence behind the answer: each item's candidate id, source and content reference, the provider's excerpt, and the provider's provenance string |
| `retrieved_evidence` | everything retrieval returned, including items that did not support the answer; empty when the source had nothing, or when retrieval never returned anything — `provider_failures` tells those apart |

Every identity is deterministic: asking the same question over the same
evidence reproduces them.

### The evidence behind a result

An application never has to walk retrieval steps or candidate lists to show
what a result rests on:

- `evidence` (the `supporting_evidence` property) is the set ERIE's readiness
  gate attributed to the answer — the very evidence the rendered answer cites,
  so its sources match `source_references` and its records are among
  `evidence_ids`.
- `retrieved_evidence` is the raw retrieval result, so "found nothing" and
  "found things that do not support the answer" stay distinguishable.

A refusal reports **no** `evidence`, by construction: not answering means there
is no answer for evidence to support. A refusal can still rest on evidence ERIE
did find — one criterion satisfied alongside a blocking one — and that partial
picture stays visible as `retrieved_evidence` plus the blocking details in the
readiness packet, rather than being reported as support for a conclusion ERIE
declined to draw.

`source_references` is a separate thing: ERIE attaches to a refusal the sources
relevant to why it refused, so a blocked result may name sources while reporting
no supporting evidence.

## 3. Use ERIE from your own code

ERIE's engine is one call — the whole path is composed inside ERIE:

```python
from erie.application import execute_question
from examples.erie_consumer import (
    StoreRetrievalAdapter, load_assertions, load_evidence_store,
)

execution = execute_question(
    "Who signed the contract?",
    StoreRetrievalAdapter(
        load_evidence_store("evidence.json"),
        assertions=load_assertions("evidence.json"),
    ),
)

print(execution.state, execution.text)                     # answered Sufficient
print(execution.docket_id, execution.trace_id)
for item in execution.supporting_evidence:                 # the evidence behind it
    print(item.source_reference, item.content_reference, item.excerpt)
print(execution.unresolved_gaps, execution.retrieval_failures)
```

`execute_question(question, adapter)` returns a `QuestionExecution` carrying
the artifacts ERIE's stages produced (`run`, `understanding`, `readiness`,
`answer`, `trace`, `docket`, `docketed`) together with the result surface an
application reads:

| Member | Meaning |
|---|---|
| `state` / `readiness_state` / `text` | what ERIE concluded |
| `supporting_evidence` | the retrieved candidates whose providers declared them establishing the answer's criteria — a justified subset of what was retrieved; empty on refusal |
| `retrieved_evidence` | every candidate retrieval returned, including material that discussed the subject without supporting the proposition |
| `source_references` / `evidence_ids` | where that evidence came from |
| `criterion_support` | each criterion's own outcome — state, its evidence, why unresolved |
| `supported_criteria` / `unresolved_criteria` / `blockers` | criterion-level readiness, and what blocked it |
| `unresolved_gaps` | what stayed unresolved |
| `retrieval_failures` | retrieval steps that FAILED |
| `target_id` / `answer_id` / `trace_id` / `docket_id` | which execution this was |

Every evidence item is the candidate the run retrieved — ERIE's own object,
carrying `candidate_id`, `source_reference`, `content_reference`, `excerpt`,
`provenance`, `evidence_kind`, and `metadata` — never a copy or a re-derivation.

**The retrieval adapter** is the only integration seam you own. ERIE's
`RetrievalAdapter` is a protocol, so any object with
`retrieve(step) -> list[EvidenceCandidate]` works:

```python
from examples.erie_consumer import StoreRetrievalAdapter
```

**The consumer wrapper** (optional) picks the provider and presents the
result; it contains no cognition logic:

```python
from examples.erie_consumer import ERIEAnswerEngine, load_assertions, load_evidence_store

engine = ERIEAnswerEngine(
    load_evidence_store("evidence.json"),
    assertions=load_assertions("evidence.json"),
)
result = engine.ask("Who signed the contract?")
print(result.state, result.docket_id, result.evidence_ids)
```

### What ERIE does inside `execute_question()`

```text
target/criteria  →  plan  →  retrieve (via your adapter)  →  bindings
  →  sufficiency  →  understanding  →  readiness  →  draft
  →  rendered answer  →  trace export  →  docket  →  QuestionExecution
```

That sequence is ERIE's: `erie.application` composes it from `erie.target`,
`erie.target.retrieval`, and `erie.docket`, and your code never reproduces it.
It never fabricates support: a criterion without evidence surfaces in
`unresolved_gaps` and the answer is a `cannot_answer`.

## 4. Executing a target you already hold

`execute_question` is the convenience path — it derives a one-criterion target
from the question. To execute a target you built yourself (any number of
criteria, with ERIE's own `create_target`), use `execute_target`. Both share
one composition path inside ERIE; the target you pass is executed exactly as
supplied — never reconstructed, and its criterion identities are the ones
every downstream artifact carries:

```python
from erie.application import execute_target
from erie.target import create_intent, create_target

contract = "Who signed the contract?"
memo = "Who authored the memo?"
target = create_target(create_intent("Contract provenance"), (contract, memo))

result = execute_target(target, my_adapter)

result.state                  # cannot_answer when any required criterion fails
result.criterion_support      # each criterion's own outcome:
for support in result.criterion_support:
    print(support.description, support.state.value,
          len(support.supporting_evidence), support.unresolved_reason)
result.unresolved_gaps
result.retrieval_failures
```

Multi-criterion targets are first-class. ERIE plans one retrieval step per
unsatisfied criterion, attributes evidence per criterion, and gates readiness
over the whole set — so partial support stays visible while the overall answer
is blocked:

- **All supported** → `answered` / `ready`, every criterion in
  `criterion_support` carrying its own evidence.
- **Partial support** → `cannot_answer` / `blocked_insufficient_evidence`,
  yet the supported criterion keeps its evidence in `criterion_support` and
  appears in `supported_criteria`; the unresolved one appears in
  `unresolved_criteria` and `unresolved_gaps` with its reason. Support for A
  is never reported as support for B or for the blocked final answer.
- **No support** → `cannot_answer`, all criteria unresolved, gaps preserved.
- **Provider failure** → same cannot-answer shape, with the FAILED steps in
  `retrieval_failures` — provider trouble is never confused with
  "the source knows nothing".

Every identity in the result is deterministic, including for a pre-built
target: executing the same target twice over the same evidence reproduces
identical ids.

## 5. Persist an execution, load it later

A completed execution is a record you can keep: save it under its
deterministic identity, then load it in the same process or a later one —
with no retrieval provider, no evidence store, and no recomputation.
Loading reads history; it never re-asks the question.

```python
from erie.application import (
    FileExecutionRepository,
    execute_question,
    load_execution,
    persist_execution,
)

repository = FileExecutionRepository("erie.executions.json")
result = execute_question("Who signed the contract?", my_adapter)

execution_id = persist_execution(result, repository)   # == result.answer_id

# later — in another process, with no provider available at all:
historical = load_execution(execution_id, repository)

historical.state                 # identical to what ERIE concluded then
historical.text
historical.criterion_support     # per-criterion outcome, evidence, reasons
historical.retrieved_evidence    # the retrieved excerpts and provenance
historical.unresolved_gaps       # preserved gaps
historical.retrieval_failures    # provider trouble, still distinguishable
historical.docket_id             # same docket/trace/answer identities
```

The loaded result exposes exactly the result surface the original did —
nothing is recomputed and no identity is re-derived on load. What ERIE
established then stays established, even if your source would answer
differly now.

- The record holds the canonical artifacts the stages produced (target,
  run with its excerpts and provider metadata, understanding, readiness,
  answer, trace, docket), each serialized by the ERIE package that owns it.
- Saving is idempotent and never overwrites: the same execution saved twice
  is a no-op; different content under an existing id is a conflict error.
- A corrupted or forged store file fails clearly on open, never silently
  repairing itself into a different history.

## 6. Retrieve real material: the Wikipedia reference provider

The store adapter above reads evidence **you** already hold. To retrieve
actual external source material, use the first-party reference provider at
[`examples/wikipedia_provider.py`](../examples/wikipedia_provider.py) — it
implements the same public `RetrievalAdapter` contract over Wikipedia's
public MediaWiki API (no credentials, no new dependency), and ERIE decides
what the retrieved material establishes.

As a one-off CLI:

```sh
python examples/wikipedia_provider.py ask "Who wrote the novel Moby-Dick?"
```

From your own code:

```python
from examples.wikipedia_provider import WikipediaRetrievalAdapter
from examples.erie_consumer import ERIEAnswerEngine

engine = ERIEAnswerEngine(
    retrieval_adapter=WikipediaRetrievalAdapter(),  # live public API
)
result = engine.ask("Who wrote the novel Moby-Dick?")
print(result.state, result.text)          # answered Sufficient
for item in result.evidence:              # the evidence behind the answer
    print(item.source_reference, item.metadata["title"], item.metadata["url"])
    print(item.excerpt[:100])
```

Every candidate carries explicit provenance: `metadata["title"]` (the article
title the API returned), `metadata["url"]` (derived mechanically from that
title), and a bounded `excerpt` (at most 280 characters of the article's own
intro text). No dates, authors, revisions, or confidence values are invented.

The provider is bounded by construction: a 10-second per-request HTTP timeout
(configurable via `WikipediaRetrievalAdapter(timeout=...)`), at most 5
candidates per retrieval step (`max_candidates=...`), and stable candidate
ordering that follows the API's own search rank for identical responses.

**What the provider does not do:** it does not judge sufficiency. Relevant
material that does not establish the requested proposition still produces a
cannot-answer; ERIE's readiness gate remains the only authority. And when the
provider itself fails — network down, HTTP error, malformed response — the
failure surfaces as `provider_failures` on an otherwise normal cannot-answer:

```json
{
  "state": "cannot_answer",
  "readiness": "blocked_insufficient_evidence",
  "provider_failures": ["wikipedia: connection failure: timed out"],
  "evidence_ids": [],
  "unresolved_gaps": ["criterion_e68ad2df5f29fac1"]
}
```

`provider_failures` non-empty means "retrieval did not complete"; empty means
retrieval completed and the source genuinely had nothing (or nothing relevant)
to offer. An empty result is never disguised as a failure, and a failure is
never disguised as an honest empty.

Through MCP, pass the same adapter to the server:

```python
from erie.mcp import run_stdio_server
from examples.wikipedia_provider import WikipediaRetrievalAdapter

run_stdio_server(WikipediaRetrievalAdapter())
```

The `erie.ask` tool then returns the identical epistemic result — same state,
same evidence, same deterministic identities — over the wire. The full
walkthrough, including real captured outputs, is
[`docs/reference-provider.md`](reference-provider.md).

## Rules of the boundary

1. **Public names only.** Import from `erie.application`, `erie.api`,
   `erie.target`, `erie.target.retrieval`, `erie.adapters`, `erie.docket` —
   never from `src/erie` domain submodules.
2. **Let ERIE derive identities.** Pass criterion descriptions; do not
   pre-build criterion objects with your own ids (ERIE will reject them —
   identities are deterministic from the target).
3. **Your adapter owns honesty.** ERIE trusts the candidates your adapter
   returns. Filter generic tokens; a query term like `"the"` matches
   everything. The seam is yours; the sufficiency judgment is ERIE's.
4. **Stores are interchangeable.** `MemoryEvidenceStore` here; `FileEvidenceStore`
   or a registered backend works the same way through the same `EvidenceStore`
   contract.
5. **Read the result, not the stages.** Everything an application presents comes
   off `QuestionExecution`; `run`, `readiness`, and the other stage artifacts are
   there when you need criterion-level detail, not to reassemble the basics.

## Testing your integration

`tests/test_external_engine.py` runs this exact consumer as an external
process and pins both cases (sufficient → supported; insufficient →
cannot-answer with the gap preserved). Use it as a template for your own
integration tests.
