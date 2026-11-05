var NODE_TYPES = {
  artifact: "artifact",
  evidence: "evidence",
  finding: "finding",
  contradiction: "contradiction",
  recommendation: "recommendation",
  conclusion: "conclusion",
  question: "question",
  specialist: "specialist"
};

var RELATIONSHIP_TYPES = {
  supports: "supports",
  conflicts: "conflicts",
  generated: "generated",
  derived_from: "derived_from",
  answered_by: "answered_by",
  produced_by: "produced_by",
  references: "references"
};

var VALID_EDGES = {};
VALID_EDGES[NODE_TYPES.evidence + "->" + NODE_TYPES.finding] = { forward: "supports", reverse: "references" };
VALID_EDGES[NODE_TYPES.evidence + "->" + NODE_TYPES.finding + "_conflict"] = { forward: "conflicts", reverse: "references" };
VALID_EDGES[NODE_TYPES.finding + "->" + NODE_TYPES.contradiction] = { forward: "derived_from", reverse: "generated" };
VALID_EDGES[NODE_TYPES.evidence + "->" + NODE_TYPES.contradiction] = { forward: "supports", reverse: "references" };
VALID_EDGES[NODE_TYPES.finding + "->" + NODE_TYPES.recommendation] = { forward: "derived_from", reverse: "generated" };
VALID_EDGES[NODE_TYPES.evidence + "->" + NODE_TYPES.recommendation] = { forward: "supports", reverse: "references" };
VALID_EDGES[NODE_TYPES.finding + "->" + NODE_TYPES.conclusion] = { forward: "derived_from", reverse: "references" };
VALID_EDGES[NODE_TYPES.evidence + "->" + NODE_TYPES.conclusion] = { forward: "supports", reverse: "references" };
VALID_EDGES[NODE_TYPES.finding + "->" + NODE_TYPES.question] = { forward: "generated", reverse: "answered_by" };
VALID_EDGES[NODE_TYPES.contradiction + "->" + NODE_TYPES.question] = { forward: "generated", reverse: "answered_by" };
VALID_EDGES[NODE_TYPES.conclusion + "->" + NODE_TYPES.question] = { forward: "generated", reverse: "answered_by" };
VALID_EDGES[NODE_TYPES.specialist + "->" + NODE_TYPES.finding] = { forward: "produced_by", reverse: "generated" };
VALID_EDGES[NODE_TYPES.specialist + "->" + NODE_TYPES.contradiction] = { forward: "produced_by", reverse: "generated" };
VALID_EDGES[NODE_TYPES.specialist + "->" + NODE_TYPES.recommendation] = { forward: "produced_by", reverse: "generated" };

var EDGE_ID_COUNTER = 0;

function resetEdgeCounter() {
  EDGE_ID_COUNTER = 0;
}

function nextEdgeId() {
  return "edge:" + String(++EDGE_ID_COUNTER);
}

function nodeId(prefix, id) {
  if (!id) return prefix + ":unknown";
  if (id.indexOf(":") !== -1) return id;
  return prefix + ":" + id;
}

function makeNode(type, id, label, status, source, metadata) {
  return {
    id: nodeId(type, id),
    type: type,
    label: label || "",
    status: status || "active",
    source: source || null,
    metadata: metadata || {}
  };
}

function makeEdge(from, to, relationship, metadata) {
  return {
    id: nextEdgeId(),
    from: from,
    to: to,
    relationship: relationship,
    metadata: metadata || {}
  };
}

export function resetGraphState() {
  resetEdgeCounter();
}

export function buildInvestigationGraph(synthesis, findings) {
  resetGraphState();
  var nodes = [];
  var edges = [];
  var seenNodes = {};
  var seenEdges = {};

  function addNode(node) {
    if (seenNodes[node.id]) return;
    seenNodes[node.id] = true;
    nodes.push(node);
  }

  function addEdge(edge) {
    var key = edge.from + "->" + edge.to + ":" + edge.relationship;
    if (seenEdges[key]) return;
    seenEdges[key] = true;
    edges.push(edge);
  }

  if (!synthesis) return { nodes: nodes, edges: edges, metrics: computeMetrics(nodes, edges) };

  addNode(makeNode("synthesis", synthesis.synthesisId || "latest", "Investigation Synthesis", synthesis.status || "complete", "sherlock"));

  var structuredFindings = Array.isArray(synthesis.structuredFindings) ? synthesis.structuredFindings : [];
  var structuredContradictions = Array.isArray(synthesis.structuredContradictions) ? synthesis.structuredContradictions : [];
  var structuredRecommendations = Array.isArray(synthesis.structuredRecommendations) ? synthesis.structuredRecommendations : [];
  var structuredConclusion = synthesis.structuredConclusion || null;

  var specialistSet = {};

  for (var i = 0; i < structuredFindings.length; i++) {
    var sf = structuredFindings[i];
    var fId = "finding:" + (sf.id || "structured:" + i);
    var fLabel = sf.finding || sf.summary || sf.type || "Finding " + (i + 1);
    var fSpecialist = sf.agent || sf.sourceSpecialist || null;
    var fEvidenceIds = Array.isArray(sf.evidenceIds) ? sf.evidenceIds : [];
    var fConflicting = Array.isArray(sf.conflictingEvidence) ? sf.conflictingEvidence : [];
    var fQuestions = Array.isArray(sf.unresolvedQuestions) ? sf.unresolvedQuestions : [];

    addNode(makeNode("finding", fId, truncate(fLabel, 80), "active", fSpecialist, { confidence: sf.confidence, evidenceSufficiency: sf.evidenceSufficiency }));

    if (fSpecialist) {
      var specId = nodeId("specialist", fSpecialist);
      addNode(makeNode("specialist", fSpecialist, fSpecialist, "active", null));
      addEdge(makeEdge(specId, fId, "produced_by"));
      specialistSet[fSpecialist] = true;
    }

    for (var ei = 0; ei < fEvidenceIds.length; ei++) {
      var evId = nodeId("evidence", fEvidenceIds[ei]);
      addNode(makeNode("evidence", fEvidenceIds[ei], "Evidence " + ei, "active", null));
      addEdge(makeEdge(evId, fId, "supports"));
    }

    for (var ci = 0; ci < fConflicting.length; ci++) {
      var cevId = nodeId("evidence", fConflicting[ci]);
      addNode(makeNode("evidence", fConflicting[ci], "Evidence " + ci, "active", null));
      addEdge(makeEdge(cevId, fId, "conflicts"));
    }

    for (var qi = 0; qi < fQuestions.length; qi++) {
      var qId = nodeId("question", fId + ":q:" + qi);
      addNode(makeNode("question", qId, truncate(fQuestions[qi], 60), "unresolved", null));
      addEdge(makeEdge(fId, qId, "generated"));
    }
  }

  for (var j = 0; j < structuredContradictions.length; j++) {
    var sc = structuredContradictions[j];
    var cId = "contradiction:" + (sc.id || "structured:" + j);
    var cLabel = sc.description || sc.statement || "Contradiction " + (j + 1);
    var cSpecialists = Array.isArray(sc.agents) ? sc.agents : (Array.isArray(sc.sourceSpecialists) ? sc.sourceSpecialists : []);
    var cEvForA = Array.isArray(sc.evidenceForA) ? sc.evidenceForA : [];
    var cEvForB = Array.isArray(sc.evidenceForB) ? sc.evidenceForB : [];
    var cQuestions = Array.isArray(sc.unresolvedQuestions) ? sc.unresolvedQuestions : [];

    addNode(makeNode("contradiction", cId, truncate(cLabel, 80), sc.status || "unresolved", null));

    for (var si = 0; si < cSpecialists.length; si++) {
      var specId = nodeId("specialist", cSpecialists[si]);
      addNode(makeNode("specialist", cSpecialists[si], cSpecialists[si], "active", null));
      addEdge(makeEdge(specId, cId, "produced_by"));
      specialistSet[cSpecialists[si]] = true;
    }

    var allEvForC = [];
    for (var ea = 0; ea < cEvForA.length; ea++) {
      var evIdA = nodeId("evidence", cEvForA[ea]);
      addNode(makeNode("evidence", cEvForA[ea], "Evidence", "active", null));
      addEdge(makeEdge(evIdA, cId, "supports"));
      if (allEvForC.indexOf(cEvForA[ea]) === -1) allEvForC.push(cEvForA[ea]);
    }
    for (var eb = 0; eb < cEvForB.length; eb++) {
      var evIdB = nodeId("evidence", cEvForB[eb]);
      addNode(makeNode("evidence", cEvForB[eb], "Evidence", "active", null));
      addEdge(makeEdge(evIdB, cId, "conflicts"));
      if (allEvForC.indexOf(cEvForB[eb]) === -1) allEvForC.push(cEvForB[eb]);
    }

    for (var qj = 0; qj < cQuestions.length; qj++) {
      var qId = nodeId("question", cId + ":q:" + qj);
      addNode(makeNode("question", qId, truncate(cQuestions[qj], 60), "unresolved", null));
      addEdge(makeEdge(cId, qId, "generated"));
    }
  }

  for (var k = 0; k < structuredRecommendations.length; k++) {
    var sr = structuredRecommendations[k];
    var rId = "recommendation:" + (sr.id || "structured:" + k);
    var rLabel = sr.recommendation || sr.description || "Recommendation " + (k + 1);
    var rSpecialist = sr.specialist || sr.sourceSpecialist || null;
    var rEvidenceIds = Array.isArray(sr.evidenceIds) ? sr.evidenceIds : [];

    addNode(makeNode("recommendation", rId, truncate(rLabel, 80), "active", rSpecialist, { basis: sr.basis }));

    if (rSpecialist) {
      var specId = nodeId("specialist", rSpecialist);
      addNode(makeNode("specialist", rSpecialist, rSpecialist, "active", null));
      addEdge(makeEdge(specId, rId, "produced_by"));
      specialistSet[rSpecialist] = true;
    }

    for (var ri = 0; ri < rEvidenceIds.length; ri++) {
      var evIdR = nodeId("evidence", rEvidenceIds[ri]);
      addNode(makeNode("evidence", rEvidenceIds[ri], "Evidence", "active", null));
      addEdge(makeEdge(evIdR, rId, "supports"));
    }
  }

  if (structuredConclusion && (structuredConclusion.statement || structuredConclusion.conclusion)) {
    var conclId = "conclusion:structured";
    var conclStatement = structuredConclusion.statement || structuredConclusion.conclusion || "";
    var conclEvIds = Array.isArray(structuredConclusion.evidenceIds) ? structuredConclusion.evidenceIds : [];
    var conclConflicting = Array.isArray(structuredConclusion.conflictingEvidence) ? structuredConclusion.conflictingEvidence : [];
    var conclQuestions = Array.isArray(structuredConclusion.unresolvedQuestions) ? structuredConclusion.unresolvedQuestions : [];

    addNode(makeNode("conclusion", conclId, truncate(conclStatement, 80), "active", null, { evidenceSufficiency: structuredConclusion.evidenceSufficiency }));

    for (var cei = 0; cei < conclEvIds.length; cei++) {
      var evId = nodeId("evidence", conclEvIds[cei]);
      addNode(makeNode("evidence", conclEvIds[cei], "Evidence", "active", null));
      addEdge(makeEdge(evId, conclId, "supports"));
    }

    for (var cci = 0; cci < conclConflicting.length; cci++) {
      var evIdC = nodeId("evidence", conclConflicting[cci]);
      addNode(makeNode("evidence", conclConflicting[cci], "Evidence", "active", null));
      addEdge(makeEdge(evIdC, conclId, "conflicts"));
    }

    for (var cqi = 0; cqi < conclQuestions.length; cqi++) {
      var qId = nodeId("question", conclId + ":q:" + cqi);
      addNode(makeNode("question", qId, truncate(conclQuestions[cqi], 60), "unresolved", null));
      addEdge(makeEdge(conclId, qId, "generated"));
    }

    // Link findings to conclusion
    for (var fi = 0; fi < structuredFindings.length; fi++) {
      var sfId = "finding:" + (structuredFindings[fi].id || "structured:" + fi);
      if (seenNodes[sfId]) {
        addEdge(makeEdge(sfId, conclId, "derived_from"));
      }
    }
  }

  // Handle legacy string-only data (when no structured findings exist, or in addition to structured)
  var hasStructured = Array.isArray(synthesis.structuredFindings) && synthesis.structuredFindings.length > 0;
  if (!hasStructured && Array.isArray(synthesis.keyFindings)) {
    for (var li = 0; li < synthesis.keyFindings.length; li++) {
      var lId = "finding:legacy:" + li;
      addNode(makeNode("finding", lId, truncate(synthesis.keyFindings[li], 80), "active", null, { legacy: true }));
    }
    if (synthesis.conclusion) {
      addNode(makeNode("conclusion", "conclusion:legacy", truncate(synthesis.conclusion, 80), "active", null, { legacy: true }));
      if (synthesis.keyFindings.length > 0) {
        addEdge(makeEdge("finding:legacy:0", "conclusion:legacy", "derived_from"));
      }
    }
  }

  return {
    nodes: nodes,
    edges: edges,
    metrics: computeMetrics(nodes, edges)
  };
}

function truncate(str, max) {
  if (!str) return "";
  return String(str).length > max ? String(str).slice(0, max) + "..." : String(str);
}

function computeMetrics(nodes, edges) {
  var counts = {};
  var disconnected = 0;
  var connectedNodes = {};

  for (var i = 0; i < edges.length; i++) {
    connectedNodes[edges[i].from] = true;
    connectedNodes[edges[i].to] = true;
  }

  for (var j = 0; j < nodes.length; j++) {
    var type = nodes[j].type;
    counts[type] = (counts[type] || 0) + 1;
    if (!connectedNodes[nodes[j].id]) disconnected++;
  }

  return {
    totalNodes: nodes.length,
    totalEdges: edges.length,
    byType: counts,
    disconnected: disconnected,
    hasDisconnected: disconnected > 0
  };
}

export function validateGraph(graph) {
  var issues = [];
  if (!graph || !graph.nodes || !graph.edges) {
    return { valid: false, issues: [{ type: "invalid_graph", message: "Graph must have nodes and edges arrays" }] };
  }

  var nodeMap = {};
  for (var i = 0; i < graph.nodes.length; i++) {
    var n = graph.nodes[i];
    if (!n.id) issues.push({ type: "missing_node_id", message: "Node at index " + i + " has no id" });
    else if (nodeMap[n.id]) issues.push({ type: "duplicate_node", message: "Duplicate node id: " + n.id });
    else nodeMap[n.id] = n;

    if (!n.type) issues.push({ type: "missing_node_type", message: "Node " + (n.id || i) + " has no type" });
    if (!n.label && n.label !== "") issues.push({ type: "missing_node_label", message: "Node " + (n.id || i) + " has no label" });
  }

  for (var j = 0; j < graph.edges.length; j++) {
    var e = graph.edges[j];
    if (!e.id) issues.push({ type: "missing_edge_id", message: "Edge at index " + j + " has no id" });
    if (!e.from) issues.push({ type: "missing_edge_from", message: "Edge " + (e.id || j) + " has no from" });
    if (!e.to) issues.push({ type: "missing_edge_to", message: "Edge " + (e.id || j) + " has no to" });
    if (!e.relationship) issues.push({ type: "missing_edge_relationship", message: "Edge " + (e.id || j) + " has no relationship" });

    if (e.from && !nodeMap[e.from]) issues.push({ type: "orphan_edge_from", message: "Edge " + (e.id || j) + " references missing node: " + e.from });
    if (e.to && !nodeMap[e.to]) issues.push({ type: "orphan_edge_to", message: "Edge " + (e.id || j) + " references missing node: " + e.to });
  }

  return { valid: issues.length === 0, issues: issues };
}

export function serializeGraph(graph) {
  if (!graph) return null;
  return {
    schemaVersion: 1,
    createdAt: new Date().toISOString(),
    nodes: sortNodes(graph.nodes || []),
    edges: sortEdges(graph.edges || []),
    metrics: graph.metrics || computeMetrics(graph.nodes || [], graph.edges || [])
  };
}

export function deserializeGraph(data) {
  if (!data || !data.nodes || !data.edges) return null;
  return {
    nodes: data.nodes,
    edges: data.edges,
    metrics: data.metrics || computeMetrics(data.nodes, data.edges)
  };
}

function sortNodes(nodes) {
  return nodes.slice().sort(function(a, b) {
    if (a.type !== b.type) return a.type < b.type ? -1 : 1;
    return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
  });
}

function sortEdges(edges) {
  return edges.slice().sort(function(a, b) {
    if (a.from !== b.from) return a.from < b.from ? -1 : 1;
    if (a.to !== b.to) return a.to < b.to ? -1 : 1;
    return a.relationship < b.relationship ? -1 : a.relationship > b.relationship ? 1 : 0;
  });
}

export function graphToMetrics(graph) {
  if (!graph) return { totalNodes: 0, totalEdges: 0, byType: {}, disconnected: 0, hasDisconnected: false };
  return graph.metrics || computeMetrics(graph.nodes || [], graph.edges || []);
}

export function graphToSummary(graph) {
  var metrics = graphToMetrics(graph);
  var parts = [];
  parts.push(metrics.totalNodes + " node" + (metrics.totalNodes !== 1 ? "s" : ""));
  parts.push(metrics.totalEdges + " edge" + (metrics.totalEdges !== 1 ? "s" : ""));
  if (metrics.byType.finding) parts.push(metrics.byType.finding + " finding" + (metrics.byType.finding !== 1 ? "s" : ""));
  if (metrics.byType.contradiction) parts.push(metrics.byType.contradiction + " contradiction" + (metrics.byType.contradiction !== 1 ? "s" : ""));
  if (metrics.byType.recommendation) parts.push(metrics.byType.recommendation + " recommendation" + (metrics.byType.recommendation !== 1 ? "s" : ""));
  if (metrics.byType.evidence) parts.push(metrics.byType.evidence + " evidence reference" + (metrics.byType.evidence !== 1 ? "s" : ""));
  if (metrics.disconnected > 0) parts.push(metrics.disconnected + " disconnected");
  return parts.join(" · ");
}

export function graphToNodeList(graph) {
  if (!graph) return [];
  return (graph.nodes || []).slice();
}

export function graphToEdgeList(graph) {
  if (!graph) return [];
  return (graph.edges || []).slice();
}

export function getNodesByType(graph, type) {
  if (!graph || !graph.nodes) return [];
  return graph.nodes.filter(function(n) { return n.type === type; });
}

export function getEdgesByNode(graph, nodeId) {
  if (!graph || !graph.edges) return [];
  return graph.edges.filter(function(e) { return e.from === nodeId || e.to === nodeId; });
}

export { NODE_TYPES, RELATIONSHIP_TYPES };