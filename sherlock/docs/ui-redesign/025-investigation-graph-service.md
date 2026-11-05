# Investigation Graph Service

## Executive Summary

Created `src/investigationGraphService.js` — a service layer wrapping the Investigation Knowledge Graph (Assignment 024) with indexed lookups, query APIs, traversal helpers, consistency diagnostics, influence metrics, and graph health assessment. The service encapsulates all graph traversal so consumers never interact with raw nodes and edges. Supports legacy investigations, malformed graphs, and deterministic ordering. 59 focused tests covering all 40+ service methods.

## Service Audit

The Assignment 024 graph module provides: graph builder, validation, serialization, and basic adapters (`getNodesByType`, `getEdgesByNode`). The service layer adds indexed O(1) lookups via `byId`, `byType`, `bySource`, `adjOut` (outgoing edges), and `adjIn` (incoming edges) maps built once at construction.

## Graph Service API

`createGraphService(graph)` returns a service object with:

### Internal Helpers
| Method | Description |
|--------|-------------|
| `node(id)` | O(1) node lookup by ID |
| `exists(id)` | Boolean existence check |
| `edgesFrom(id)` | Outgoing edges from a node |
| `edgesTo(id)` | Incoming edges to a node |
| `connected(from, to)` | Whether two nodes share an edge |

### Evidence Queries
| Method | Returns |
|--------|---------|
| `getEvidenceForFinding(id)` | Supporting + conflicting evidence IDs (sorted) |
| `getEvidenceForConclusion(id)` | Evidence IDs for a conclusion |
| `getSupportingEvidence(id)` | Evidence IDs with `supports` relationship |
| `getConflictingEvidence(id)` | Evidence IDs with `conflicts` relationship |
| `getRelatedEvidence(id)` | All evidence adjacent to a node |

### Finding Queries
| Method | Returns |
|--------|---------|
| `getFinding(id)` | Single finding node or null |
| `getFindings()` | All findings sorted by ID |
| `getFindingsForSpecialist(id)` | Findings produced by a specialist |
| `getUnsupportedFindings()` | Findings with zero evidence |
| `getContestedFindings()` | Findings with conflicting evidence |
| `getLegacyFindings()` | Legacy items (no evidence, no specialist) |

### Recommendation & Conclusion Queries
| Method | Returns |
|--------|---------|
| `getRecommendations()` | All recommendations sorted |
| `getRecommendationsForFinding(id)` | Recommendations linked to finding |
| `getRecommendationsForConclusion(id)` | Recommendations linked to conclusion |
| `getConclusion(id)` | Single conclusion node or first available |
| `getConclusions()` | All conclusions sorted |
| `getConclusionsForEvidence(id)` | Conclusions referencing evidence |
| `getConclusionsForFinding(id)` | Conclusions derived from finding |

### Specialist & Question Queries
| Method | Returns |
|--------|---------|
| `getSpecialists()` | All specialists sorted |
| `getWorkBySpecialist(id)` | All nodes produced by specialist |
| `getEvidenceProducedBy(id)` | Evidence IDs produced (deduplicated) |
| `getFindingsProducedBy(id)` | Findings produced |
| `getRecommendationsProducedBy(id)` | Recommendations produced |
| `getQuestions()` | All question nodes |
| `getOpenQuestions()` | Unresolved questions |
| `getResolvedQuestions()` | Non-unresolved questions |
| `getQuestionsForFinding(id)` | Questions linked to finding |

### Traversal
| Method | Returns |
|--------|---------|
| `traceEvidenceToConclusion(id)` | Paths from evidence → conclusion (BFS, depth-limited) |
| `traceConclusionToEvidence(id)` | Reverse BFS levels from conclusion |
| `traceFindingChain(id)` | Forward chain finding → ... → conclusion (up to 10 depth) |
| `traceRecommendationChain(id)` | Bidirectional chain around a recommendation |

### Diagnostics
| Method | Description |
|--------|-------------|
| `findDisconnectedNodes()` | Nodes with no edges |
| `findOrphanEvidence()` | Evidence with no outgoing edges |
| `findUnusedEvidence()` | Evidence with no incoming or outgoing edges |
| `findDanglingRecommendations()` | Recommendations without `derived_from` edge |
| `findContradictionsWithoutEvidence()` | Contradictions with zero evidence edges |

### Influence Metrics
| Method | Returns |
|--------|---------|
| `mostReferencedEvidence(n)` | Top-n evidence by edge count |
| `mostConnectedFindings(n)` | Top-n findings by total edge count |
| `mostActiveSpecialist(n)` | Top-n specialists by `produced_by` count |
| `largestConclusionChain()` | Conclusion with most evidence references |
| `disconnectedComponents()` | Array of connected component node ID groups |

### Graph Health
`getGraphHealth()` returns `{ status, issues, warnings }`:

| Status | Criteria |
|--------|----------|
| `Empty` | No graph nodes |
| `Errors` | Duplicate nodes, orphan edges (broken references) |
| `Warnings` | Disconnected nodes, orphan evidence, dangling recommendations, contradictions without evidence |
| `Healthy` | No issues or warnings |

## Performance

The service builds indexes once at construction time (O(N+E)). All query methods operate on pre-built indexes:

- `node(id)`: O(1)
- `exists(id)`: O(1)
- `edgesFrom(id)`, `edgesTo(id)`: O(1) array access + O(deg) traversal
- `nodesByType(type)`: O(1) map access
- All evidence/finding/specialist queries: O(deg) where deg is the node's degree
- Traversal: O(V+E) for BFS-limited searches
- Diagnostics: O(V+E) for full-graph scans

## Backward Compatibility

Legacy investigations (no structured data) return:
- Empty evidence arrays from all evidence queries
- Empty specialist/contradiction/recommendation arrays
- Empty influence metric lists
- Findings and conclusions from string arrays

No fabricated evidence, specialists, or metrics.

## Files Changed

### Created
- `src/investigationGraphService.js` — service layer (390 lines)
- `tests/investigation-graph-service.test.mjs` — 59 focused tests (370 lines)
- `public/src/investigationGraphService.js` — synced mirror
- `docs/ui-redesign/025-investigation-graph-service.md` — this document

## Tests

**237 passed, 0 failed** (59 new service tests + 178 existing)

| Test Suite | Tests |
|-----------|-------|
| `investigation-graph-service.test.mjs` | 59 |
| `investigation-graph.test.mjs` | 36 |
| `provenance-model.test.mjs` | 61 |
| `workflow-notifications.test.mjs` | 24 |
| `notification.test.mjs` | 20 |
| `artifact-inventory-model.test.mjs` | 16 |
| `checkout-return.test.mjs` | 8 |
| `workspace-presentation.test.mjs` | 5 |
| `report-materialization.test.mjs` | 4 |

### Service test coverage (59 tests):
- Service construction (valid, empty, null)
- Evidence: 7 tests (for finding, for conclusion, supporting, conflicting, related, symmetric)
- Findings: 8 tests (by id, all, for specialist, unsupported, contested, legacy)
- Recommendations: 3 tests (all, for finding, for conclusion)
- Conclusions: 4 tests (by id, all, for evidence, for finding)
- Specialists: 6 tests (all, work by, evidence produced, findings, recommendations)
- Questions: 4 tests (all, open, resolved, for finding)
- Traversal: 4 tests (evidence→conclusion, conclusion→evidence, finding chain, rec chain)
- Diagnostics: 6 tests (disconnected, orphan, unused, dangling, contradictions)
- Metrics: 5 tests (most referenced, most connected, most active, largest chain, components)
- Health: 2 tests (healthy, empty)
- Legacy: 3 tests
- Deterministic: 2 tests
- Edge cases: 5 tests (nonexistent IDs, type mismatch, legacy metrics)

## Known Limitations

1. **Traversal uses BFS with depth limit 15**: Very deep investigation chains may be truncated.
2. **No recommendation→finding inverse edge**: The graph builder does not create `derived_from` edges FROM findings TO recommendations. `getRecommendationsForFinding` always returns empty.
3. **No graph mutation methods**: The service is a read-only wrapper. Graph updates require rebuilding via `buildInvestigationGraph`.
4. **Service doesn't cache traversal results**: Each traversal call recomputes the path. For repetitive use, consumers should cache.

## Assignment 026 Recommendation

**Investigation Dashboard Graph Widget** — Build a dashboard widget using the graph service to display key graph metrics (evidence connectedness, specialist activity, unresolved count) as digestible summary cards on the investigation workspace. Use `graphToMetrics` and `getGraphHealth` as data sources.