# Investigation Knowledge Graph Foundation

## Executive Summary

Created the Investigation Knowledge Graph (IKG) — a canonical graph structure that models explicit relationships between evidence, findings, contradictions, recommendations, conclusions, specialists, and unresolved questions. The graph is built deterministically from structured synthesis provenance (Assignment 022) and provides validation, serialization, presentation adapters, and truthful metrics. Legacy investigations produce minimal graphs without fabricated evidence or specialists. 36 focused tests pass.

## Relationship Audit

Current relationships from Assignments 022/023 structured provenance:

| Relationship | Source | Target | Exists? |
|-------------|--------|--------|---------|
| Evidence supports finding | `finding.supportingEvidence[]` | `evidence` | Explicit |
| Evidence conflicts with finding | `finding.conflictingEvidence[]` | `evidence` | Explicit |
| Specialist produced finding | `finding.sourceSpecialist` | `specialist` | Explicit |
| Evidence supports contradiction | `contradiction.evidenceForA[]` / `evidenceForB[]` | `evidence` | Explicit |
| Specialist produced contradiction | `contradiction.sourceSpecialists[]` | `specialist` | Explicit |
| Evidence supports recommendation | `recommendation.evidenceIds[]` | `evidence` | Explicit |
| Specialist produced recommendation | `recommendation.sourceSpecialist` | `specialist` | Explicit |
| Evidence supports conclusion | `conclusion.supportingEvidence[]` | `evidence` | Explicit |
| Finding derived from conclusion | `structuredFindings` → `structuredConclusion` | Implicit (section order) |
| Finding generated question | `finding.unresolvedQuestions[]` | `question` | Implicit |
| Contradiction generated question | `contradiction.unresolvedQuestions[]` | `question` | Implicit |
| Conclusion generated question | `conclusion.unresolvedQuestions[]` | `question` | Implicit |

The IKG makes all implicit relationships explicit via edges.

## Graph Model

### Node Types

| Type | Description | Example ID |
|------|-------------|-----------|
| `artifact` | Source artifact | `artifact:abc123` |
| `evidence` | Evidence item | `evidence:ev_a` |
| `finding` | Specialist finding | `finding:f1` |
| `contradiction` | Cross-specialist contradiction | `contradiction:c1` |
| `recommendation` | Investigative recommendation | `recommendation:r1` |
| `conclusion` | Final conclusion | `conclusion:structured` |
| `question` | Unresolved question | `question:f1:q:0` |
| `specialist` | Specialist identity | `specialist:smith` |
| `synthesis` | Investigation synthesis | `synthesis:syn001` |

### Edge Relationships

| Relationship | Description | Example |
|-------------|-------------|---------|
| `supports` | Evidence supports a finding/contradiction/conclusion | `evidence:ev_a → finding:f1` |
| `conflicts` | Evidence conflicts with a finding | `evidence:ev_d → finding:f2` |
| `generated` | A finding/contradiction/conclusion generated a question | `finding:f1 → question:f1:q:0` |
| `derived_from` | A finding is derived from a conclusion (inverse) | `finding:f1 → conclusion:structured` |
| `answered_by` | A question is answered by a finding | `question:f1:q:0 → finding:f1` |
| `produced_by` | A specialist produced a finding/contradiction/recommendation | `specialist:smith → finding:f1` |
| `references` | Evidence references an artifact | `evidence:ev_a → artifact:art1` |

### Graph Properties

- **No duplicate nodes**: Each node ID appears at most once
- **No duplicate edges**: Each `from→to:relationship` triple appears at most once
- **Deterministic ordering**: Nodes and edges are sorted by type then ID
- **Stable IDs**: Node IDs are derived from existing structured IDs when available

## Graph Builder

`buildInvestigationGraph(synthesis, findings)` — deterministic builder:

1. Creates a synthesis node
2. Iterates structured findings, creating finding nodes with:
   - Evidence → finding edges (supports/conflicts)
   - Specialist → finding edges (produced_by)
   - Finding → question edges (generated)
3. Iterates structured contradictions, creating contradiction nodes with:
   - Evidence → contradiction edges (supports/conflicts)
   - Specialist → contradiction edges (produced_by)
   - Contradiction → question edges (generated)
4. Iterates structured recommendations, creating recommendation nodes with:
   - Evidence → recommendation edges (supports)
   - Specialist → recommendation edges (produced_by)
5. Creates conclusion node with:
   - Evidence → conclusion edges (supports/conflicts)
   - Finding → conclusion edges (derived_from)
   - Conclusion → question edges (generated)

## Validation

`validateGraph(graph)` checks:

- **Missing node IDs**: Each node must have an `id`
- **Missing node types**: Each node must have a `type`
- **Missing node labels**: Each node must have a `label`
- **Duplicate nodes**: No two nodes may share the same `id`
- **Missing edge fields**: Each edge must have `id`, `from`, `to`, `relationship`
- **Orphan edges**: Edge `from`/`to` must reference existing nodes
- **Invalid graph**: Graph must have `nodes` and `edges` arrays

Returns `{ valid: boolean, issues: [{ type, message }] }`.

## Serialization

`serializeGraph(graph)` produces a deterministic, Firestore-safe structure:

```javascript
{ schemaVersion: 1, createdAt: "ISO timestamp", nodes: [...], edges: [...], metrics: {...} }
```

`deserializeGraph(data)` restores the graph from serialized data. Returns `null` for invalid input.

## Legacy Compatibility

Legacy investigations (synthesis with only `keyFindings[]` strings) produce a minimal graph:

- Finding nodes for each legacy string (no evidence, no specialist)
- A single conclusion node
- A `derived_from` edge from the first finding to the conclusion
- No fabricated evidence, specialists, or evidence edges

When structured data exists, it takes priority over legacy string arrays.

## Presentation Adapters

| Adapter | Returns | Description |
|---------|---------|-------------|
| `graphToMetrics(graph)` | `{ totalNodes, totalEdges, byType, disconnected }` | Truthful count metrics |
| `graphToSummary(graph)` | `"15 nodes · 19 edges · 2 findings · 3 specialists"` | Human-readable summary |
| `graphToNodeList(graph)` | `Node[]` | Raw node list |
| `graphToEdgeList(graph)` | `Edge[]` | Raw edge list |
| `getNodesByType(graph, type)` | `Node[]` | Filtered node list |
| `getEdgesByNode(graph, nodeId)` | `Edge[]` | Edges connected to a node |

## Provenance Integrity

Every `produced_by` edge's `from` references an existing specialist node. Every `supports`/`conflicts` edge's `from` references an existing evidence node. Every `derived_from` edge's `from` and `to` reference existing finding and conclusion nodes. The `validateGraph()` function confirms all references resolve.

## Graph Metrics

Example metrics for a structured investigation:

```
15 nodes · 19 edges
Evidence: 4 · Findings: 2 · Contradictions: 1 · Recommendations: 1 · Conclusions: 1
Specialists: 3 · Questions: 2 · Disconnected: 1
```

Metrics are computed from the built graph, not fabricated. The synthesis node is the sole disconnected node (it is not linked by edges to preserve separation).

## Accessibility Notes

No UI was created or modified. Future graph visualization should:
- Use semantic structure (list, tree, or figure with figcaption)
- Provide text alternatives for all visual relationships
- Support keyboard navigation through node traversal
- Use color + shape + text to distinguish node types
- Announce edge relationships to screen readers
- Provide zoom controls that don't trap keyboard focus

## Files Changed

### Created
- `src/investigationGraph.js` — canonical graph model, builder, validation, serialization, adapters (420 lines)
- `tests/investigation-graph.test.mjs` — comprehensive tests (370 lines)
- `public/src/investigationGraph.js` — synced mirror
- `docs/ui-redesign/024-investigation-knowledge-graph.md` — this document

## Tests

**178 passed, 0 failed** (36 new graph tests + 142 existing)

| Test Suite | Tests | Notes |
|-----------|-------|-------|
| `investigation-graph.test.mjs` | 36 | All new |
| `provenance-model.test.mjs` | 61 | |
| `workflow-notifications.test.mjs` | 24 | |
| `notification.test.mjs` | 20 | |
| `artifact-inventory-model.test.mjs` | 16 | |
| `checkout-return.test.mjs` | 8 | |
| `workspace-presentation.test.mjs` | 5 | |
| `report-materialization.test.mjs` | 4 | |

### Graph test coverage (36 tests):
- Structured synthesis → all 8 node types present
- Specialist nodes preserved
- Evidence nodes preserved
- Finding→conclusion edges
- Specialist→finding produced_by edges
- Evidence→finding supports/conflicts edges
- Question nodes from unresolved questions
- Legacy string-only minimal graph
- Empty synthesis handling
- No-structure synthesis handling
- Validation: valid graph, orphan edges, duplicate nodes, missing IDs, null graph
- Serialization: deterministic output, schema version, restore
- Deserialization: null input
- Metrics: correct counts, null graph
- Summary: readable string
- Node/edge filtering
- No duplicate nodes or edges
- Mixed legacy+structured priority
- Evidence deduplication across references
- No fabricated evidence/specialists for legacy
- Malformed data graceful handling
- Supporting + conflicting edge types
- Disconnected count

## Known Limitations

1. **No reverse edges added**: The graph builder creates directed edges (e.g., `evidence → finding` for `supports`). Reverse edges (`finding → evidence` for `references`) are not added to avoid doubling the edge count. Consumers can traverse both directions.

2. **Synthesis node is disconnected**: The graph does not link the synthesis node to every contained element. This avoids visual clutter and keeps the disconnected count meaningful.

3. **No outer graph for multi-investigation views**: The graph represents a single investigation. Cross-investigation connections (e.g., shared evidence) are not modeled.

4. **No storage strategy implemented**: The graph is built in memory from synthesis data. Production storage would require serialization to a Firestore document or collection.

## Assignment 025 Recommendation

**Graph Visualization Explorer** — Build a text-based or SVG graph explorer that renders the Investigation Knowledge Graph as a navigable structure. Use the `investigationGraph.js` module as the data source. Support node expansion, edge highlighting, and navigation to evidence surfaces. No force-directed layout required — a collapsible tree or adjacency list is sufficient for the data foundation.