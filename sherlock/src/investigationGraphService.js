import { NODE_TYPES, RELATIONSHIP_TYPES } from "./investigationGraph.js";

var EMPTY_GRAPH = { nodes: [], edges: [], metrics: { totalNodes: 0, totalEdges: 0, byType: {}, disconnected: 0, hasDisconnected: false } };

export function createGraphService(graph) {
  if (!graph || !graph.nodes || !graph.edges) graph = EMPTY_GRAPH;
  graph = normalizeGraph(graph);

  var byId = {};
  var byType = {};
  var bySource = {};
  var adjOut = {};
  var adjIn = {};
  var edgeIds = {};

  for (var i = 0; i < graph.nodes.length; i++) {
    var n = graph.nodes[i];
    if (!n || !n.id) continue;
    byId[n.id] = n;
    if (!byType[n.type]) byType[n.type] = {};
    byType[n.type][n.id] = n;
    if (n.source && n.source !== n.id) {
      if (!bySource[n.source]) bySource[n.source] = {};
      bySource[n.source][n.id] = n;
    }
    adjOut[n.id] = [];
    adjIn[n.id] = [];
  }

  for (var j = 0; j < graph.edges.length; j++) {
    var e = graph.edges[j];
    if (!e || !e.from || !e.to) continue;
    if (!adjOut[e.from]) adjOut[e.from] = [];
    if (!adjIn[e.to]) adjIn[e.to] = [];
    adjOut[e.from].push(e);
    adjIn[e.to].push(e);
  }

  function node(id) { return byId[id] || null; }
  function exists(id) { return byId.hasOwnProperty(id); }

  function edgesFrom(id) { return adjOut[id] || []; }
  function edgesTo(id) { return adjIn[id] || []; }
  function edgesBetween(from, to) {
    return edgesFrom(from).filter(function(e) { return e.to === to; });
  }

  function connected(from, to) { return edgesBetween(from, to).length > 0; }

  function nodesByType(type) { return Object.values(byType[type] || {}); }

  function edgesByRel(fromId, rel) {
    return edgesFrom(fromId).filter(function(e) { return e.relationship === rel; });
  }
  function edgesToByRel(toId, rel) {
    return edgesTo(toId).filter(function(e) { return e.relationship === rel; });
  }

  /* ─── Evidence ─── */
  function getEvidenceForFinding(findingId) {
    var ids = {};
    edgesFrom(findingId).concat(edgesTo(findingId)).forEach(function(e) {
      if (e.to === findingId && (e.relationship === "supports" || e.relationship === "conflicts")) ids[e.from] = true;
    });
    return sortedIds(ids);
  }

  function getEvidenceForConclusion(conclusionId) {
    var ids = {};
    edgesTo(conclusionId).forEach(function(e) {
      if (e.relationship === "supports" || e.relationship === "conflicts") ids[e.from] = true;
    });
    return sortedIds(ids);
  }

  function getSupportingEvidence(targetId) {
    var ids = {};
    edgesTo(targetId).forEach(function(e) {
      if (e.relationship === "supports") ids[e.from] = true;
    });
    return sortedIds(ids);
  }

  function getConflictingEvidence(targetId) {
    var ids = {};
    edgesTo(targetId).forEach(function(e) {
      if (e.relationship === "conflicts") ids[e.from] = true;
    });
    return sortedIds(ids);
  }

  function getRelatedEvidence(targetId) {
    var ids = {};
    edgesFrom(targetId).concat(edgesTo(targetId)).forEach(function(e) {
      if (e.relationship === "supports" || e.relationship === "conflicts" || e.relationship === "references") {
        if (e.from !== targetId) ids[e.from] = true;
        if (e.to !== targetId) ids[e.to] = true;
      }
    });
    return sortedIds(ids);
  }

  /* ─── Findings ─── */
  function getFinding(id) { return node(id) && node(id).type === "finding" ? node(id) : null; }
  function getFindings() {
    return nodesByType("finding").sort(function(a, b) { return a.id < b.id ? -1 : 1; });
  }

  function getFindingsForSpecialist(specialistId) {
    return edgesByRel(specialistId, "produced_by").map(function(e) { return node(e.to); }).filter(function(n) { return n && n.type === "finding"; });
  }

  function getUnsupportedFindings() {
    return getFindings().filter(function(f) {
      return getSupportingEvidence(f.id).length === 0 && getConflictingEvidence(f.id).length === 0;
    });
  }

  function getContestedFindings() {
    return getFindings().filter(function(f) {
      return getConflictingEvidence(f.id).length > 0;
    });
  }

  function getLegacyFindings() {
    return getFindings().filter(function(f) {
      return (f.metadata && f.metadata.legacy) || f.id.indexOf("legacy") !== -1;
    });
  }

  /* ─── Contradictions ─── */
  function getContradiction(id) { return node(id) && node(id).type === "contradiction" ? node(id) : null; }
  function getContradictions() {
    return nodesByType("contradiction").sort(function(a, b) { return a.id < b.id ? -1 : 1; });
  }

  /* ─── Recommendations ─── */
  function getRecommendation(id) { return node(id) && node(id).type === "recommendation" ? node(id) : null; }
  function getRecommendations() { return nodesByType("recommendation").sort(function(a, b) { return a.id < b.id ? -1 : 1; }); }
  function getRecommendationsForFinding(findingId) {
    return edgesFrom(findingId).filter(function(e) { return e.relationship === "derived_from"; }).map(function(e) { return node(e.to); }).filter(function(n) { return n && n.type === "recommendation"; });
  }
  function getRecommendationsForConclusion(conclusionId) {
    return edgesTo(conclusionId).filter(function(e) { return e.relationship === "derived_from"; }).map(function(e) { return node(e.from); }).filter(function(n) { return n && n.type === "recommendation"; });
  }

  /* ─── Conclusions ─── */
  function getConclusion(id) { return node(id) && node(id).type === "conclusion" ? node(id) : nodesByType("conclusion")[0] || null; }
  function getConclusions() { return nodesByType("conclusion").sort(function(a, b) { return a.id < b.id ? -1 : 1; }); }

  function getConclusionsForEvidence(evidenceId) {
    return edgesFrom(evidenceId).filter(function(e) { return e.relationship === "supports" || e.relationship === "conflicts"; }).map(function(e) { return node(e.to); }).filter(function(n) { return n && n.type === "conclusion"; });
  }

  function getConclusionsForFinding(findingId) {
    return edgesFrom(findingId).filter(function(e) { return e.relationship === "derived_from"; }).map(function(e) { return node(e.to); }).filter(function(n) { return n && n.type === "conclusion"; });
  }

  /* ─── Specialists ─── */
  function getSpecialists() { return nodesByType("specialist").sort(function(a, b) { return a.id < b.id ? -1 : 1; }); }

  function getWorkBySpecialist(specialistId) {
    return edgesByRel(specialistId, "produced_by").map(function(e) { return node(e.to); }).filter(Boolean);
  }

  function getEvidenceProducedBy(specialistId) {
    var produced = getWorkBySpecialist(specialistId);
    var evidenceIds = {};
    for (var i = 0; i < produced.length; i++) {
      getEvidenceForFinding(produced[i].id).forEach(function(evId) { evidenceIds[evId] = true; });
    }
    return sortedIds(evidenceIds);
  }

  function getFindingsProducedBy(specialistId) {
    return getWorkBySpecialist(specialistId).filter(function(n) { return n.type === "finding"; });
  }

  function getRecommendationsProducedBy(specialistId) {
    return getWorkBySpecialist(specialistId).filter(function(n) { return n.type === "recommendation"; });
  }

  /* ─── Questions ─── */
  function getQuestions() { return nodesByType("question").sort(function(a, b) { return a.id < b.id ? -1 : 1; }); }
  function getOpenQuestions() {
    return getQuestions().filter(function(q) { return q.status === "unresolved"; });
  }
  function getResolvedQuestions() {
    return getQuestions().filter(function(q) { return q.status !== "unresolved"; });
  }
  function getQuestionsForFinding(findingId) {
    return edgesFrom(findingId).filter(function(e) { return e.relationship === "generated"; }).map(function(e) { return node(e.to); }).filter(function(n) { return n && n.type === "question"; });
  }

  /* ─── Traversal ─── */
  function path(via) { return via.filter(function(id) { return exists(id); }); }

  function traceEvidenceToConclusion(evidenceId) {
    var seen = {};
    var levels = [];
    var frontier = [evidenceId];
    seen[evidenceId] = true;
    while (frontier.length > 0) {
      levels.push(frontier.slice());
      var next = [];
      for (var i = 0; i < frontier.length; i++) {
        edgesFrom(frontier[i]).forEach(function(e) {
          if (!seen[e.to] && (e.relationship === "supports" || e.relationship === "conflicts" || e.relationship === "derived_from")) {
            seen[e.to] = true;
            next.push(e.to);
          }
        });
      }
      frontier = next;
      if (frontier.some(function(id) { return node(id) && node(id).type === "conclusion"; })) break;
    }
    var paths = gatherPaths(evidenceId, [], seen, 0);
    return paths.length ? paths : levels;
  }

  function traceConclusionToEvidence(conclusionId) {
    var seen = {};
    var frontier = [conclusionId];
    seen[conclusionId] = true;
    var levels = [];
    while (frontier.length > 0) {
      levels.push(frontier.slice());
      var next = [];
      for (var i = 0; i < frontier.length; i++) {
        edgesTo(frontier[i]).forEach(function(e) {
          if (!seen[e.from] && (e.relationship === "supports" || e.relationship === "conflicts" || e.relationship === "derived_from")) {
            seen[e.from] = true;
            next.push(e.from);
          }
        });
      }
      frontier = next;
    }
    return levels;
  }

  function traceFindingChain(findingId) {
    var chain = [findingId];
    var current = findingId;
    for (var depth = 0; depth < 10; depth++) {
      var nextNodes = edgesFrom(current).filter(function(e) { return e.relationship === "derived_from" || e.relationship === "generated"; }).map(function(e) { return e.to; });
      if (nextNodes.length === 0) break;
      current = nextNodes[0];
      if (chain.indexOf(current) !== -1) break;
      chain.push(current);
    }
    return chain;
  }

  function traceRecommendationChain(recommendationId) {
    var chain = [recommendationId];
    var current = recommendationId;
    for (var depth = 0; depth < 10; depth++) {
      var prev = edgesTo(current).filter(function(e) { return e.relationship === "derived_from"; }).map(function(e) { return e.from; });
      var next = edgesFrom(current).filter(function(e) { return e.relationship === "derived_from" || e.relationship === "generated"; }).map(function(e) { return e.to; });
      var before = prev.length > 0 ? prev : [];
      var after = next.length > 0 ? next : [];
      if (before.length === 0 && after.length === 0) break;
      for (var i = 0; i < before.length; i++) {
        if (chain.indexOf(before[i]) === -1) chain.unshift(before[i]);
      }
      for (var j = 0; j < after.length; j++) {
        if (chain.indexOf(after[j]) === -1) chain.push(after[j]);
      }
      current = after.length > 0 ? after[0] : before[0];
      if (chain.indexOf(current) !== -1) break;
    }
    return chain;
  }

  function gatherPaths(from, visited, reachable, depth) {
    if (depth > 15) return [];
    var ns = [];
    edgesFrom(from).forEach(function(e) {
      var nid = e.to;
      if (visited.indexOf(nid) !== -1) return;
      var n = node(nid);
      if (!n) return;
      var newVisited = visited.concat([nid]);
      ns.push({ node: n, path: [from].concat(newVisited) });
    });
    return ns.length ? ns : [];
  }

  /* ─── Diagnostics ─── */
  function findDisconnectedNodes() {
    var connected = {};
    for (var i = 0; i < graph.edges.length; i++) {
      connected[graph.edges[i].from] = true;
      connected[graph.edges[i].to] = true;
    }
    return graph.nodes.filter(function(n) { return n && n.id && !connected[n.id]; });
  }

  function findOrphanEvidence() {
    return nodesByType("evidence").filter(function(ev) {
      return edgesFrom(ev.id).length === 0;
    });
  }

  function findUnusedEvidence() {
    return nodesByType("evidence").filter(function(ev) {
      return edgesFrom(ev.id).length === 0 && edgesTo(ev.id).length === 0;
    });
  }

  function findDanglingRecommendations() {
    return nodesByType("recommendation").filter(function(r) {
      return edgesTo(r.id).filter(function(e) { return e.relationship === "derived_from"; }).length === 0;
    });
  }

  function findContradictionsWithoutEvidence() {
    return nodesByType("contradiction").filter(function(c) {
      return getEvidenceForFinding(c.id).length === 0;
    });
  }

  /* ─── Influence Metrics ─── */
  function mostReferencedEvidence(limit) {
    limit = limit || 5;
    var refs = {};
    for (var i = 0; i < graph.edges.length; i++) {
      var e = graph.edges[i];
      if (e.relationship === "supports" || e.relationship === "conflicts") {
        refs[e.from] = (refs[e.from] || 0) + 1;
      }
    }
    return Object.keys(refs).filter(function(id) { return node(id) && node(id).type === "evidence"; }).sort(function(a, b) { return refs[b] - refs[a] || (a < b ? -1 : 1); }).slice(0, limit).map(function(id) { return { id: id, node: node(id), count: refs[id] }; });
  }

  function mostConnectedFindings(limit) {
    limit = limit || 5;
    var connections = {};
    for (var i = 0; i < graph.edges.length; i++) {
      var e = graph.edges[i];
      connections[e.from] = (connections[e.from] || 0) + 1;
      connections[e.to] = (connections[e.to] || 0) + 1;
    }
    return getFindings().map(function(f) { return { id: f.id, node: f, connections: connections[f.id] || 0 }; }).sort(function(a, b) { return b.connections - a.connections || (a.id < b.id ? -1 : 1); }).slice(0, limit);
  }

  function mostActiveSpecialist(limit) {
    limit = limit || 5;
    var counts = {};
    for (var i = 0; i < graph.edges.length; i++) {
      var e = graph.edges[i];
      if (e.relationship === "produced_by") counts[e.from] = (counts[e.from] || 0) + 1;
    }
    return getSpecialists().map(function(s) { return { id: s.id, node: s, produced: counts[s.id] || 0 }; }).sort(function(a, b) { return b.produced - a.produced || (a.id < b.id ? -1 : 1); }).slice(0, limit);
  }

  function largestConclusionChain() {
    var conclusions = getConclusions();
    var maxChain = { conclusionId: null, evidenceCount: 0 };
    for (var i = 0; i < conclusions.length; i++) {
      var ev = getEvidenceForConclusion(conclusions[i].id);
      if (ev.length > maxChain.evidenceCount) {
        maxChain = { conclusionId: conclusions[i].id, evidenceCount: ev.length };
      }
    }
    return maxChain;
  }

  function disconnectedComponents() {
    var unvisited = {};
    for (var i = 0; i < graph.nodes.length; i++) {
      if (graph.nodes[i] && graph.nodes[i].id) unvisited[graph.nodes[i].id] = true;
    }
    var components = [];
    var keys = Object.keys(unvisited);
    while (keys.length > 0) {
      var start = keys[0];
      var comp = [];
      var q = [start];
      delete unvisited[start];
      while (q.length > 0) {
        var cur = q.shift();
        comp.push(cur);
        edgesFrom(cur).concat(edgesTo(cur)).forEach(function(e) {
          var neighbor = e.from === cur ? e.to : e.from;
          if (unvisited[neighbor]) {
            delete unvisited[neighbor];
            q.push(neighbor);
          }
        });
      }
      components.push(comp);
      keys = Object.keys(unvisited);
    }
    return components;
  }

  /* ─── Graph Health ─── */
  function getGraphHealth() {
    var issues = [];
    var warnings = [];

    var disconnected = findDisconnectedNodes();
    if (disconnected.length > 0) warnings.push(disconnected.length + " disconnected node(s)");

    var orphans = findOrphanEvidence();
    if (orphans.length > 0) warnings.push(orphans.length + " orphan evidence node(s)");

    var dangling = findDanglingRecommendations();
    if (dangling.length > 0) warnings.push(dangling.length + " dangling recommendation(s)");

    var noEvidence = findContradictionsWithoutEvidence();
    if (noEvidence.length > 0) warnings.push(noEvidence.length + " contradiction(s) without evidence");

    var dupNodes = findDuplicateNodes();
    if (dupNodes.length > 0) issues.push(dupNodes.length + " duplicate node(s)");

    var orphanEdges = findOrphanEdges();
    if (orphanEdges.length > 0) issues.push(orphanEdges.length + " edge(s) referencing nonexistent nodes");

    if (!graph.nodes.length) return { status: "Empty", issues: issues, warnings: warnings };

    if (issues.length > 0) return { status: "Errors", issues: issues, warnings: warnings };
    if (warnings.length > 0) return { status: "Warnings", issues: issues, warnings: warnings };
    return { status: "Healthy", issues: issues, warnings: warnings };
  }

  function findDuplicateNodes() {
    var seen = {};
    var dups = [];
    for (var i = 0; i < graph.nodes.length; i++) {
      var id = graph.nodes[i] && graph.nodes[i].id;
      if (!id) continue;
      if (seen[id]) dups.push(id);
      else seen[id] = true;
    }
    return dups;
  }

  function findOrphanEdges() {
    return graph.edges.filter(function(e) {
      return e && e.from && e.to && (!exists(e.from) || !exists(e.to));
    });
  }

  /* ─── Utilities ─── */
  function sortedIds(obj) {
    return Object.keys(obj).sort();
  }

  function normalizeGraph(g) {
    return {
      nodes: Array.isArray(g.nodes) ? g.nodes : [],
      edges: Array.isArray(g.edges) ? g.edges : [],
      metrics: g.metrics || computeMetrics(g.nodes || [], g.edges || [])
    };
  }

  function computeMetrics(nodes, edges) {
    var counts = {};
    var connected = {};
    var disconnected = 0;
    for (var i = 0; i < edges.length; i++) {
      connected[edges[i].from] = true;
      connected[edges[i].to] = true;
    }
    for (var j = 0; j < nodes.length; j++) {
      var type = nodes[j].type;
      counts[type] = (counts[type] || 0) + 1;
      if (!connected[nodes[j].id]) disconnected++;
    }
    return {
      totalNodes: nodes.length,
      totalEdges: edges.length,
      byType: counts,
      disconnected: disconnected,
      hasDisconnected: disconnected > 0
    };
  }

  return {
    graph: graph,
    node: node,
    exists: exists,
    edgesFrom: edgesFrom,
    edgesTo: edgesTo,
    connected: connected,
    nodesByType: nodesByType,

    getEvidenceForFinding: getEvidenceForFinding,
    getEvidenceForConclusion: getEvidenceForConclusion,
    getSupportingEvidence: getSupportingEvidence,
    getConflictingEvidence: getConflictingEvidence,
    getRelatedEvidence: getRelatedEvidence,

    getFinding: getFinding,
    getFindings: getFindings,
    getFindingsForSpecialist: getFindingsForSpecialist,
    getUnsupportedFindings: getUnsupportedFindings,
    getContestedFindings: getContestedFindings,
    getLegacyFindings: getLegacyFindings,

    getContradiction: getContradiction,
    getContradictions: getContradictions,

    getRecommendation: getRecommendation,
    getRecommendations: getRecommendations,
    getRecommendationsForFinding: getRecommendationsForFinding,
    getRecommendationsForConclusion: getRecommendationsForConclusion,

    getConclusion: getConclusion,
    getConclusions: getConclusions,
    getConclusionsForEvidence: getConclusionsForEvidence,
    getConclusionsForFinding: getConclusionsForFinding,

    getSpecialists: getSpecialists,
    getWorkBySpecialist: getWorkBySpecialist,
    getEvidenceProducedBy: getEvidenceProducedBy,
    getFindingsProducedBy: getFindingsProducedBy,
    getRecommendationsProducedBy: getRecommendationsProducedBy,

    getQuestions: getQuestions,
    getOpenQuestions: getOpenQuestions,
    getResolvedQuestions: getResolvedQuestions,
    getQuestionsForFinding: getQuestionsForFinding,

    traceEvidenceToConclusion: traceEvidenceToConclusion,
    traceConclusionToEvidence: traceConclusionToEvidence,
    traceFindingChain: traceFindingChain,
    traceRecommendationChain: traceRecommendationChain,

    findDisconnectedNodes: findDisconnectedNodes,
    findOrphanEvidence: findOrphanEvidence,
    findUnusedEvidence: findUnusedEvidence,
    findDanglingRecommendations: findDanglingRecommendations,
    findContradictionsWithoutEvidence: findContradictionsWithoutEvidence,

    mostReferencedEvidence: mostReferencedEvidence,
    mostConnectedFindings: mostConnectedFindings,
    mostActiveSpecialist: mostActiveSpecialist,
    largestConclusionChain: largestConclusionChain,
    disconnectedComponents: disconnectedComponents,
    getGraphHealth: getGraphHealth
  };
}