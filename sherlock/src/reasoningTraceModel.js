import { buildInvestigationGraph, resetGraphState } from "./investigationGraph.js";
import { createGraphService } from "./investigationGraphService.js";

var cacheStore = {};

export function createTraceCache() {
  var cached = null;

  function build(synthesis, findings) {
    if (cached && cached.synthesisRef === synthesis) return cached.svc;
    resetGraphState();
    var graph = buildInvestigationGraph(synthesis, findings);
    var svc = createGraphService(graph);
    cached = { synthesisRef: synthesis, svc: svc };
    return svc;
  }

  function invalidate() {
    cached = null;
  }

  function getService() {
    return cached ? cached.svc : null;
  }

  function hasStructuredFindings() {
    if (!cached) return false;
    const svc = cached.svc;
    if (!svc) return false;
    return svc.getFindings().length > 0;
  }

  function hasStructuredContradictions() {
    if (!cached) return false;
    const svc = cached.svc;
    if (!svc) return false;
    return svc.getContradictions().length > 0;
  }

  function hasStructuredRecommendations() {
    if (!cached) return false;
    const svc = cached.svc;
    if (!svc) return false;
    return svc.getRecommendations().length > 0;
  }

  function hasConclusionTrace() {
    if (!cached) return false;
    const svc = cached.svc;
    if (!svc) return false;
    return svc.getConclusions().length > 0;
  }

  function getFindingTraceId(findingId) {
    if (!cached) return null;
    const svc = cached.svc;
    if (!svc) return null;
    const finding = svc.getFinding(findingId);
    return finding ? finding.id : null;
  }

  function getContradictionTraceId(contradictionId) {
    if (!cached) return null;
    const svc = cached.svc;
    if (!svc) return null;
    const contradiction = svc.getContradiction(contradictionId);
    return contradiction ? contradiction.id : null;
  }

  function getRecommendationTraceId(recommendationId) {
    if (!cached) return null;
    const svc = cached.svc;
    if (!svc) return null;
    const rec = svc.getRecommendation(recommendationId);
    return rec ? rec.id : null;
  }

  return {
    build: build,
    invalidate: invalidate,
    getService: getService,
    hasStructuredFindings: hasStructuredFindings,
    hasStructuredContradictions: hasStructuredContradictions,
    hasStructuredRecommendations: hasStructuredRecommendations,
    hasConclusionTrace: hasConclusionTrace,
    getFindingTraceId: getFindingTraceId,
    getContradictionTraceId: getContradictionTraceId,
    getRecommendationTraceId: getRecommendationTraceId
  };
}

export function clearAllCaches() {
  cacheStore = {};
}

/* ─── Trace builders ─── */

export function buildConclusionTrace(svc, conclusionId) {
  if (!svc) return unavailableTrace("conclusion", conclusionId);
  var concl = svc.getConclusion(conclusionId);
  if (!concl) return unavailableTrace("conclusion", conclusionId);

  var supportingEvidenceIds = svc.getSupportingEvidence(concl.id);
  var conflictingEvidenceIds = svc.getConflictingEvidence(concl.id);

  var relatingFindings = svc.getConclusionsForFinding(concl.id);
  if (relatingFindings.length === 0) relatingFindings = reversed(svc.edgesTo(concl.id)).filter(function(e) {
    return e.relationship === "derived_from";
  }).map(function(e) { return svc.node(e.from); }).filter(function(n) { return n && n.type === "finding"; });

  var specialistIds = collectSpecialists(svc, relatingFindings);

  var questions = reversed(svc.edgesFrom(concl.id)).filter(function(e) {
    return e.relationship === "generated";
  }).map(function(e) { return svc.node(e.to); }).filter(function(n) { return n && n.type === "question"; });

  return {
    subject: { id: concl.id, type: "conclusion", label: concl.label || "Investigation conclusion", status: concl.status },
    summary: {
      supportingEvidenceCount: supportingEvidenceIds.length,
      conflictingEvidenceCount: conflictingEvidenceIds.length,
      findingCount: relatingFindings.length,
      specialistCount: specialistIds.length,
      unresolvedQuestionCount: questions.filter(function(q) { return q.status === "unresolved"; }).length
    },
    findings: relatingFindings.map(wrap).sort(byLabel),
    supportingEvidence: supportingEvidenceIds.map(function(id) { return wrap(svc.node(id)); }).filter(Boolean).sort(byLabel),
    conflictingEvidence: conflictingEvidenceIds.map(function(id) { return wrap(svc.node(id)); }).filter(Boolean).sort(byLabel),
    specialists: specialistIds.map(function(id) { return wrap(svc.node(id)); }).filter(Boolean).sort(byLabel),
    unresolvedQuestions: questions.filter(function(q) { return q.status === "unresolved"; }).map(wrap).sort(byLabel),
    pathAvailable: relatingFindings.length > 0 || supportingEvidenceIds.length > 0,
    traceable: relatingFindings.length > 0 && supportingEvidenceIds.length > 0
  };
}

export function buildFindingTrace(svc, findingId) {
  if (!svc) return unavailableTrace("finding", findingId);
  var finding = svc.getFinding(findingId);
  if (!finding) return unavailableTrace("finding", findingId);

  var supportingEvIds = svc.getSupportingEvidence(finding.id);
  var conflictingEvIds = svc.getConflictingEvidence(finding.id);
  var specialistId = finding.source || null;
  var conclusions = svc.getConclusionsForFinding(finding.id);

  var recommendations = reversed(svc.edgesFrom(finding.id)).filter(function(e) {
    return e.relationship === "derived_from";
  }).map(function(e) { return svc.node(e.to); }).filter(function(n) { return n && n.type === "recommendation"; });

  var questions = reversed(svc.edgesFrom(finding.id)).filter(function(e) {
    return e.relationship === "generated";
  }).map(function(e) { return svc.node(e.to); }).filter(function(n) { return n && n.type === "question"; });

  var status = "No linked evidence";
  if (supportingEvIds.length > 0 && conflictingEvIds.length > 0) status = "Contested";
  else if (supportingEvIds.length > 0) status = "Evidence supported";
  if (finding.metadata && finding.metadata.legacy) status = "Legacy item";

  return {
    subject: { id: finding.id, type: "finding", label: finding.label || finding.id, status: status },
    summary: {
      supportingEvidenceCount: supportingEvIds.length,
      conflictingEvidenceCount: conflictingEvIds.length,
      conclusionCount: conclusions.length,
      recommendationCount: recommendations.length,
      specialistCount: specialistId ? 1 : 0,
      unresolvedQuestionCount: questions.filter(function(q) { return q.status === "unresolved"; }).length
    },
    supportingEvidence: supportingEvIds.map(function(id) { return wrap(svc.node(id)); }).filter(Boolean).sort(byLabel),
    conflictingEvidence: conflictingEvIds.map(function(id) { return wrap(svc.node(id)); }).filter(Boolean).sort(byLabel),
    specialist: specialistId ? wrap(svc.node("specialist:" + specialistId)) : null,
    conclusions: conclusions.map(wrap).sort(byLabel),
    recommendations: recommendations.map(wrap).sort(byLabel),
    unresolvedQuestions: questions.filter(function(q) { return q.status === "unresolved"; }).map(wrap).sort(byLabel),
    pathAvailable: supportingEvIds.length > 0 || specialistId !== null || conclusions.length > 0,
    traceable: supportingEvIds.length > 0
  };
}

export function buildContradictionTrace(svc, contradictionId) {
  if (!svc) return unavailableTrace("contradiction", contradictionId);
  var node = svc.node(contradictionId);
  if (!node || node.type !== "contradiction") return unavailableTrace("contradiction", contradictionId);

  var allEvidence = svc.getEvidenceForFinding(contradictionId);
  var specialists = reversed(svc.edgesTo(contradictionId)).filter(function(e) {
    return e.relationship === "produced_by";
  }).map(function(e) { return svc.node(e.from); }).filter(function(n) { return n && n.type === "specialist"; });

  var questions = reversed(svc.edgesFrom(contradictionId)).filter(function(e) {
    return e.relationship === "generated";
  }).map(function(e) { return svc.node(e.to); }).filter(function(n) { return n && n.type === "question"; });

  var supportingEvIds = svc.getSupportingEvidence(contradictionId);
  var conflictingEvIds = svc.getConflictingEvidence(contradictionId);

  return {
    subject: { id: contradictionId, type: "contradiction", label: node.label || "Contradiction", status: node.status },
    summary: {
      supportingEvidenceCount: supportingEvIds.length,
      conflictingEvidenceCount: conflictingEvIds.length,
      specialistCount: specialists.length,
      unresolvedQuestionCount: questions.filter(function(q) { return q.status === "unresolved"; }).length
    },
    sideA: {
      label: "Evidence for claim",
      evidence: supportingEvIds.map(function(id) { return wrap(svc.node(id)); }).filter(Boolean).sort(byLabel)
    },
    sideB: {
      label: "Evidence against claim",
      evidence: conflictingEvIds.map(function(id) { return wrap(svc.node(id)); }).filter(Boolean).sort(byLabel)
    },
    specialists: specialists.map(wrap).sort(byLabel),
    unresolvedQuestions: questions.filter(function(q) { return q.status === "unresolved"; }).map(wrap).sort(byLabel),
    pathAvailable: allEvidence.length > 0,
    traceable: supportingEvIds.length > 0 || conflictingEvIds.length > 0
  };
}

export function buildRecommendationTrace(svc, recommendationId) {
  if (!svc) return unavailableTrace("recommendation", recommendationId);
  var node = svc.node(recommendationId);
  if (!node || node.type !== "recommendation") return unavailableTrace("recommendation", recommendationId);

  var evidenceIds = svc.getEvidenceForFinding(recommendationId);
  var specialist = node.source ? wrap(svc.node("specialist:" + node.source)) : null;
  var basis = (node.metadata && node.metadata.basis) || "Unknown";

  return {
    subject: { id: recommendationId, type: "recommendation", label: node.label || "Recommendation", status: node.status },
    summary: {
      evidenceCount: evidenceIds.length,
      specialistCount: specialist ? 1 : 0,
      supportingEvidenceCount: evidenceIds.length
    },
    basis: basis,
    evidence: evidenceIds.map(function(id) { return wrap(svc.node(id)); }).filter(Boolean).sort(byLabel),
    specialist: specialist,
    pathAvailable: evidenceIds.length > 0 || specialist !== null,
    traceable: evidenceIds.length > 0
  };
}

/* ─── Helpers ─── */

function unavailableTrace(type, id) {
  return {
    subject: { id: id || "unknown", type: type, label: "Item unavailable", status: "unknown" },
    summary: { supportingEvidenceCount: 0, conflictingEvidenceCount: 0, findingCount: 0, specialistCount: 0, unresolvedQuestionCount: 0 },
    findings: [],
    supportingEvidence: [],
    conflictingEvidence: [],
    specialists: [],
    recommendations: [],
    unresolvedQuestions: [],
    pathAvailable: false,
    traceable: false,
    warnings: ["Reasoning path unavailable"]
  };
}

function wrap(node) {
  if (!node) return null;
  return { id: node.id, type: node.type, label: node.label || "", status: node.status || "active", source: node.source || null };
}

function byLabel(a, b) {
  if (a.label !== b.label) return a.label < b.label ? -1 : 1;
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
}

function reversed(arr) {
  return arr ? arr.slice().reverse() : [];
}

function collectSpecialists(svc, nodes) {
  var seen = {};
  for (var i = 0; i < nodes.length; i++) {
    var s = nodes[i] && nodes[i].source;
    if (s) seen[s] = true;
  }
  return Object.keys(seen).sort();
}

/* ─── Graph health translation ─── */

export function getReasoningHealth(svc) {
  if (!svc) return { status: "Limited", summary: "This investigation uses legacy synthesis data.", details: {} };
  var health = svc.getGraphHealth();
  var allFindings = svc.getFindings();
  var withEvidence = allFindings.filter(function(f) {
    return svc.getSupportingEvidence(f.id).length > 0;
  });
  var conclusions = svc.getConclusions();
  var traceableConclusions = conclusions.filter(function(c) {
    return svc.getConclusionsForFinding(c.id).length > 0 || svc.getSupportingEvidence(c.id).length > 0;
  });

  var openQuestions = svc.getOpenQuestions();
  var discNodes = svc.findDisconnectedNodes();

  var statusMap = { Healthy: "Healthy", Warnings: "Warnings", Errors: "Errors", Empty: "Limited" };

  var summaryParts = [];
  if (conclusions.length > 0) summaryParts.push(traceableConclusions.length + " of " + conclusions.length + " conclusions traceable");
  if (allFindings.length > 0) summaryParts.push(withEvidence.length + " of " + allFindings.length + " findings linked to evidence");
  var contested = svc.getContestedFindings();
  if (contested.length > 0) summaryParts.push(contested.length + " contested finding" + (contested.length !== 1 ? "s" : ""));
  if (openQuestions.length > 0) summaryParts.push(openQuestions.length + " open question" + (openQuestions.length !== 1 ? "s" : ""));
  var disconnected = discNodes.length;
  if (disconnected > 0) summaryParts.push(disconnected + " disconnected item" + (disconnected !== 1 ? "s" : ""));

  return {
    status: statusMap[health.status] || "Limited",
    summary: summaryParts.length > 0 ? summaryParts.join("\n") : (health.status === "Limited" ? "Legacy synthesis data." : "Reasoning relationships are connected."),
    details: {
      totalConclusions: conclusions.length,
      traceableConclusions: traceableConclusions.length,
      totalFindings: allFindings.length,
      findingsWithEvidence: withEvidence.length,
      contestedFindings: contested.length,
      openQuestions: openQuestions.length,
      disconnectedNodes: disconnected
    }
  };
}

export function graphHealthToUserSafe(health) {
  if (!health) return { status: "Limited", description: "Reasoning data unavailable." };
  var descriptions = {
    Healthy: "Reasoning relationships are connected.",
    Warnings: "Some reasoning links are incomplete.",
    Errors: "Some reasoning references are invalid.",
    Limited: "This investigation uses legacy synthesis data."
  };
  return { status: health.status, description: descriptions[health.status] || descriptions.Limited };
}