# OCME-006 — Handoff Sheet: Durable Persistence Behind the Existing Boundary

**Status:** PROPOSED (not yet approved — nothing in `src/` changes until this sheet is accepted)
**Scope:** a second `DevelopmentalHistoryStore` implementation plus explicit mappers. No changes to the boundary ABCs or the in-memory reference store.
**Traceability:** receipt "Persistence" section; GRAYs: persistence technology, exact persistence contracts, domain serialization technology, exact Parcel/Gossip/Rule persistent-storage schemas.

---

## 1. The gap

`persistence/boundary.py` defines the append-only contract and one reference implementation (`InMemoryDevelopmentalHistoryStore`). Everything the engine learns dies with the process. A durable store is the next product capability — but it touches **five separate GRAYs at once** (technology, contracts, serialization, and the exact Parcel/Gossip/Rule storage schemas), so this sheet scopes carefully.

## 2. What any accepted shape must preserve

1. **The boundary stays ELLE-owned and technology-blind.** The ABCs do not grow technology-specific methods; the new store implements them as-is.
2. **Append-only semantics are absolute.** No update-in-place, no delete. Revisions are new records.
3. **Serialization is an explicit mapper layer, not implicit.** The mappers ARE the "domain serialization technology" GRAY boundary — the core never sees a storage format.
4. **Schema tolerance.** The exact Parcel/Gossip/Rule schemas are unresolved; any serialized form must be versioned/tolerant so later schema decisions don't invalidate stored history.

## 3. Candidate shapes (the approver picks one)

### Shape A: append-only JSONL event log (file-based)

One file per entity type (or one file total); each append writes one JSON line; loads reconstruct by replay.

- **Why attractive:** the most *mechanical* mapping to the established append-only semantics; human-auditable (aligns with "auditable emergence"); no schema freeze (each line carries its own keys); trivially versionable.
- **Deliverable:** `JsonlDevelopmentalHistoryStore` + mappers + round-trip tests against the same contract tests the in-memory store passes.

### Shape B: SQLite

Single-file database, one table per entity, insert-only enforced.

- **Why attractive:** queryable (`get_rules(scope=...)` becomes a query, not a scan); still zero-deployment.
- **Why weaker:** the receipt lists "SQLite, relational databases" among technologies not to select unless an authoritative requirement makes the choice mechanical — nothing does. It also tempts schema freezing (columns) while the exact schemas remain GRAYs.

### Shape C: seam-only — contract test kit, no second store

Extract the implicit contract the in-memory store satisfies into an explicit, reusable **store conformance test suite**, so any future store (any technology) can be proven against the boundary without this repo shipping one.

- **Why attractive:** zero GRAY contact; immediately useful; makes Shape A/B cheaper later.
- **Why weaker:** delivers no durability.

## 4. Open questions for the approver

1. Shape A, B, or C (or C now, A later)?
2. Durability bar: plain writes, or fsync-per-append?
3. Single process assumed, or must concurrent readers be correct from day one?
4. Do provenance traces serialize fully (they can be large), or by reference with lazy load?

## 5. Acceptance criteria

1. Existing suite passes unchanged; the in-memory store is not modified.
2. The new store passes the same behavioral tests as the in-memory one (via the conformance kit from Shape C, which lands first in every variant).
3. No technology identifier appears outside the new store module and `pyproject` optional-dependency entry.
4. Kill-and-reopen round trip: everything appended before restart is queryable after, byte-equal.

## 6. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Serialized schema freezes an unresolved GRAY | High if implicit | Mappers are explicit, versioned, and the only place formats exist |
| Large provenance traces bloat the log | Medium | Trace-by-reference option (open question 4) |
| Concurrency corruption | Low (single-process engine today) | Document single-writer assumption; file locking only if approver requires it |
