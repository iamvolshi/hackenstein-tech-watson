# ERIE Vision

## The North Star

ERIE is the Epistemic Retrieval & Intelligence Engine: an independently reusable engine that applications integrate through stable interfaces and MCP.

Applications come and go. ERIE remains.

## What ERIE Will Be

- A durable engine that outlives any single application.
- Consumed through stable public contracts and MCP.
- Reusable by applications, enterprises, MCP clients, other AI systems, and future commercial licensees.
- Domain-agnostic: domains live in applications, never in the engine.
- Vendor-neutral: providers are swappable through adapters.
- Evidence-grounded: every conclusion is traceable to source evidence.
- Target-directed: retrieval begins from what the system needs to establish, not generic similarity.
- Conservative by structure: contradiction, staleness, ambiguity, missing discriminators, and insufficient evidence block unsupported answering.

## The Core Promise

Evidence precedes reasoning. Reasoning precedes generation. Generation never invents evidence.

Every conclusion is explainable. Every piece of evidence is traceable. Provenance is a property of the engine, not an optional feature.

ERIE is not satisfied when it finds a related chunk.

ERIE is satisfied only when the evidence path is strong enough to support the next state.

## Current Evidence-Grounded Pipeline

The current ERIE retrieval and answer-readiness stack is:

```text
Target
  ↓
Satisfaction Criteria
  ↓
Retrieval Plan
  ↓
Retrieval Run
  ↓
Evidence Candidates
  ↓
Evidence Bindings
  ↓
Sufficiency Evaluation
  ↓
Understanding Report
  ↓
Retrieval Understanding Seed
  ↓
Answer Readiness Packet
```

This pipeline creates a hard boundary between retrieving evidence and generating an answer.

The answer-readiness packet decides whether a future answer layer may proceed.

## What ERIE Will Never Be

ERIE is not Sherlock, and it is not any other single product. It is not:

- a chatbot
- a domain-specific investigation application
- a legal, medical, or finance product
- a UI or web application
- a vendor-specific integration
- a final prose generator that bypasses evidence

Anything application-specific or domain-specific belongs in an application that consumes ERIE.

## Success Criteria

ERIE is successful when:

- multiple unrelated applications integrate it without engine changes
- a consumer replaces any provider — model, embeddings, store, source — without an architectural change
- MCP is the default integration surface
- the public contract surface remains stable across versions
- provenance is available for every meaningful artifact by default
- target-directed retrieval can explain why each search happened
- evidence candidates remain traceable to criteria
- sufficiency judgments remain separate from evidence
- understanding reports remain separate from final answers
- answer readiness blocks unsupported generation
- the repository stays small, modular, and maintainable
- licensing enables commercial adoption while protecting the engine

## Relationship to Sherlock

Sherlock is the first application, not the product. Sherlock consumes ERIE. When a decision would favor one over the other, the decision favors ERIE. If a need is Sherlock-specific, it belongs in Sherlock.

## Long-Term Posture

The repository owner is willing to invest more time now to avoid years of architectural debt later. Speed is never traded against architecture. The engine is built to be integrated, replaced, and extended for years to come.
