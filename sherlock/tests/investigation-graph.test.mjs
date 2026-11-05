import { describe, it } from "node:test";
import assert from "node:assert/strict";
import {
  buildInvestigationGraph, validateGraph, serializeGraph, deserializeGraph,
  graphToMetrics, graphToSummary, getNodesByType, getEdgesByNode,
  resetGraphState, NODE_TYPES, RELATIONSHIP_TYPES
} from "../src/investigationGraph.js";

function reset() {
  resetGraphState();
}

function makeStructuredSynthesis() {
  return {
    synthesisId: "syn001",
    status: "complete",
    structuredFindings: [
      { id: "f1", finding: "Timeline confirmed", evidenceIds: ["ev_a", "ev_b"], agent: "smith", confidence: 0.85, evidenceSufficiency: "sufficient", unresolvedQuestions: ["What caused the delay?"] },
      { id: "f2", finding: "Evidence integrity verified", evidenceIds: ["ev_c"], agent: "watson", confidence: 0.92, conflictingEvidence: ["ev_d"] }
    ],
    structuredContradictions: [
      { id: "c1", description: "Disagreement on timeline", agents: ["smith", "watson"], evidenceForA: ["ev_a"], evidenceForB: ["ev_c", "ev_d"], status: "unresolved" }
    ],
    structuredRecommendations: [
      { id: "r1", recommendation: "Review additional sources", basis: "contradiction", evidenceIds: ["ev_b"], specialist: "sherlock" }
    ],
    structuredConclusion: {
      statement: "The investigation supports the timeline.",
      evidenceIds: ["ev_a", "ev_c"],
      evidenceSufficiency: "partial",
      unresolvedQuestions: ["Who was responsible?"]
    }
  };
}

it("builds graph from structured synthesis", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  assert.ok(graph.nodes.length > 0);
  assert.ok(graph.edges.length > 0);
  assert.ok(graph.metrics);
});

it("includes all node types", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var types = {};
  graph.nodes.forEach(function(n) { types[n.type] = true; });
  assert.ok(types.finding);
  assert.ok(types.evidence);
  assert.ok(types.contradiction);
  assert.ok(types.recommendation);
  assert.ok(types.conclusion);
  assert.ok(types.specialist);
  assert.ok(types.question);
});

it("preserves specialist nodes", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var specialists = getNodesByType(graph, "specialist");
  assert.ok(specialists.length >= 2);
  var names = specialists.map(function(s) { return s.label; });
  assert.ok(names.indexOf("smith") !== -1);
  assert.ok(names.indexOf("watson") !== -1);
});

it("preserves evidence nodes", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var evidence = getNodesByType(graph, "evidence");
  assert.ok(evidence.length >= 2);
});

it("creates finding-to-conclusion edges", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var derivedEdges = graph.edges.filter(function(e) { return e.relationship === "derived_from" && e.to === "conclusion:structured"; });
  assert.ok(derivedEdges.length > 0);
});

it("creates produces edges for specialists", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var producedEdges = graph.edges.filter(function(e) { return e.relationship === "produced_by"; });
  assert.ok(producedEdges.length > 0);
});

it("creates supports edges from evidence to findings", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var supportEdges = graph.edges.filter(function(e) { return e.relationship === "supports"; });
  assert.ok(supportEdges.length > 0);
});

it("creates conflicts edges from evidence to findings", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var conflictEdges = graph.edges.filter(function(e) { return e.relationship === "conflicts"; });
  assert.ok(conflictEdges.length > 0);
});

it("creates question nodes for unresolved questions", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var questions = getNodesByType(graph, "question");
  assert.ok(questions.length > 0);
});

it("builds minimal graph from legacy string-only synthesis", function() {
  reset();
  var legacy = {
    keyFindings: ["Legacy finding 1", "Legacy finding 2"],
    contradictions: ["Legacy contradiction"],
    recommendations: ["Legacy recommendation"],
    conclusion: "Legacy conclusion"
  };
  var graph = buildInvestigationGraph(legacy, []);
  assert.ok(graph.nodes.length > 0);
  assert.ok(getNodesByType(graph, "finding").length >= 2);
  assert.ok(getNodesByType(graph, "conclusion").length >= 1);
});

it("handles empty synthesis", function() {
  reset();
  var graph = buildInvestigationGraph(null, []);
  assert.equal(graph.nodes.length, 0);
  assert.equal(graph.edges.length, 0);
  assert.equal(graph.metrics.totalNodes, 0);
});

it("handles synthesis with no structured data", function() {
  reset();
  var graph = buildInvestigationGraph({ status: "complete" }, []);
  assert.ok(graph);
  assert.equal(graph.nodes.length, 1);
  assert.equal(graph.nodes[0].type, "synthesis");
});

it("validation passes for valid graph", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var result = validateGraph(graph);
  assert.equal(result.valid, true);
});

it("validation detects missing node references", function() {
  var badGraph = {
    nodes: [{ id: "a", type: "finding", label: "A" }],
    edges: [{ id: "e1", from: "a", to: "nonexistent", relationship: "supports" }]
  };
  var result = validateGraph(badGraph);
  assert.equal(result.valid, false);
  var orphanIssues = result.issues.filter(function(i) { return i.type === "orphan_edge_to"; });
  assert.ok(orphanIssues.length > 0);
});

it("validation detects duplicate nodes", function() {
  var badGraph = {
    nodes: [
      { id: "a", type: "finding", label: "A" },
      { id: "a", type: "finding", label: "A duplicate" }
    ],
    edges: []
  };
  var result = validateGraph(badGraph);
  assert.equal(result.valid, false);
  var dupIssues = result.issues.filter(function(i) { return i.type === "duplicate_node"; });
  assert.ok(dupIssues.length > 0);
});

it("validation detects missing node ids", function() {
  var badGraph = {
    nodes: [{ type: "finding", label: "No ID" }],
    edges: []
  };
  var result = validateGraph(badGraph);
  assert.equal(result.valid, false);
});

it("validation rejects null graph", function() {
  var result = validateGraph(null);
  assert.equal(result.valid, false);
});

it("serialization produces deterministic output", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var serialized1 = serializeGraph(graph);
  var serialized2 = serializeGraph(graph);
  // Compare nodes and edges only (createdAt will differ)
  assert.equal(serialized1.nodes.length, serialized2.nodes.length);
  assert.equal(serialized1.edges.length, serialized2.edges.length);
  assert.equal(serialized1.schemaVersion, serialized2.schemaVersion);
  assert.deepEqual(serialized1.metrics, serialized2.metrics);
});

it("serialization includes schema version", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var serialized = serializeGraph(graph);
  assert.equal(serialized.schemaVersion, 1);
});

it("deserialization restores graph", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var serialized = serializeGraph(graph);
  var restored = deserializeGraph(serialized);
  assert.equal(restored.nodes.length, graph.nodes.length);
  assert.equal(restored.edges.length, graph.edges.length);
});

it("deserialization handles null input", function() {
  var result = deserializeGraph(null);
  assert.equal(result, null);
});

it("graphToMetrics returns correct counts", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var metrics = graphToMetrics(graph);
  assert.equal(metrics.totalNodes, graph.nodes.length);
  assert.equal(metrics.totalEdges, graph.edges.length);
  assert.ok(metrics.byType.finding > 0);
  assert.ok(metrics.byType.evidence > 0);
});

it("graphToMetrics returns zeros for null graph", function() {
  var metrics = graphToMetrics(null);
  assert.equal(metrics.totalNodes, 0);
  assert.equal(metrics.totalEdges, 0);
});

it("graphToSummary produces readable string", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var summary = graphToSummary(graph);
  assert.ok(summary.length > 0);
  assert.match(summary, /nodes/);
  assert.match(summary, /edges/);
});

it("getNodesByType filters correctly", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var findings = getNodesByType(graph, "finding");
  assert.ok(findings.every(function(n) { return n.type === "finding"; }));
});

it("getEdgesByNode returns edges for a node", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var edges = getEdgesByNode(graph, "conclusion:structured");
  assert.ok(edges.length > 0);
});

it("no duplicate nodes in graph", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var ids = {};
  var hasDup = false;
  graph.nodes.forEach(function(n) {
    if (ids[n.id]) hasDup = true;
    ids[n.id] = true;
  });
  assert.equal(hasDup, false);
});

it("no duplicate edges in graph", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var keys = {};
  var hasDup = false;
  graph.edges.forEach(function(e) {
    var key = e.from + "->" + e.to + ":" + e.relationship;
    if (keys[key]) hasDup = true;
    keys[key] = true;
  });
  assert.equal(hasDup, false);
});

it("handles mixed legacy and structured data", function() {
  reset();
  var mixed = {
    keyFindings: ["Legacy finding"],
    structuredFindings: [
      { finding: "Structured finding", evidenceIds: ["ev1"], agent: "smith" }
    ],
    conclusion: "Mixed conclusion"
  };
  var graph = buildInvestigationGraph(mixed, []);
  var findings = getNodesByType(graph, "finding");
  // Structured data takes priority; legacy findings are only used when no structured data exists
  assert.equal(findings.length, 1);
  assert.equal(findings[0].label, "Structured finding");
});

it("deduplicates evidence nodes across multiple references", function() {
  reset();
  var syn = {
    structuredFindings: [
      { finding: "F1", evidenceIds: ["ev_same"], agent: "smith" },
      { finding: "F2", evidenceIds: ["ev_same"], agent: "watson" }
    ]
  };
  var graph = buildInvestigationGraph(syn, []);
  var evidence = getNodesByType(graph, "evidence");
  assert.equal(evidence.length, 1);
});

it("no fabricated evidence for legacy findings", function() {
  reset();
  var legacy = {
    keyFindings: ["Legacy finding 1", "Legacy finding 2"],
    conclusion: "Legacy conclusion"
  };
  var graph = buildInvestigationGraph(legacy, []);
  var evidence = getNodesByType(graph, "evidence");
  assert.equal(evidence.length, 0);
});

it("no fabricated specialists for legacy findings", function() {
  reset();
  var legacy = {
    keyFindings: ["Legacy finding"],
    conclusion: "Legacy conclusion"
  };
  var graph = buildInvestigationGraph(legacy, []);
  var specialists = getNodesByType(graph, "specialist");
  assert.equal(specialists.length, 0);
});

it("handles malformed structured data gracefully", function() {
  reset();
  var malformed = {
    structuredFindings: "not_an_array",
    structuredContradictions: null,
    structuredRecommendations: undefined,
    structuredConclusion: {}
  };
  var graph = buildInvestigationGraph(malformed, []);
  assert.ok(graph);
  assert.equal(graph.nodes.length, 1);
});

it("contains both supporting and conflicting edges", function() {
  reset();
  var syn = {
    structuredFindings: [
      { finding: "F1", evidenceIds: ["ev_support"], conflictingEvidence: ["ev_conflict"], agent: "smith" }
    ]
  };
  var graph = buildInvestigationGraph(syn, []);
  var supports = graph.edges.filter(function(e) { return e.relationship === "supports"; });
  var conflicts = graph.edges.filter(function(e) { return e.relationship === "conflicts"; });
  assert.ok(supports.length > 0);
  assert.ok(conflicts.length > 0);
});

it("metrics has disconnected count", function() {
  reset();
  var graph = buildInvestigationGraph(makeStructuredSynthesis(), []);
  assert.ok(typeof graph.metrics.disconnected === "number");
});

it("resetting graph state produces deterministic edge IDs", function() {
  reset();
  var g1 = buildInvestigationGraph(makeStructuredSynthesis(), []);
  var firstEdgeId = g1.edges[0].id;
  reset();
  var g2 = buildInvestigationGraph(makeStructuredSynthesis(), []);
  // After reset, both should produce the same start edge ID (deterministic)
  assert.equal(g2.edges[0].id, firstEdgeId);
});