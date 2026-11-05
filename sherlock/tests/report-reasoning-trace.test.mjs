import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { buildInvestigationGraph, resetGraphState } from "../src/investigationGraph.js";
import { createGraphService } from "../src/investigationGraphService.js";
import { buildConclusionTrace, buildFindingTrace, buildContradictionTrace, buildRecommendationTrace, graphHealthToUserSafe } from "../src/reasoningTraceModel.js";

function makeStructuredSyn() {
  return {
    synthesisId: "syn001",
    status: "complete",
    structuredFindings: [
      { id: "f1", finding: "Timeline confirmed", evidenceIds: ["ev_a", "ev_b"], agent: "smith", confidence: 0.85, evidenceSufficiency: "sufficient", unresolvedQuestions: ["What caused the delay?"] },
      { id: "f2", finding: "Evidence integrity verified", evidenceIds: ["ev_c"], agent: "watson", confidence: 0.92, conflictingEvidence: ["ev_d"] }
    ],
    structuredContradictions: [
      { id: "c1", description: "Disagreement on timeline", agents: ["smith", "watson"], evidenceForA: ["ev_a"], evidenceForB: ["ev_c"], status: "unresolved" }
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

function makeLegacySyn() {
  return {
    keyFindings: ["Legacy finding 1", "Legacy finding 2"],
    contradictions: ["Legacy contradiction"],
    recommendations: ["Legacy recommendation"],
    conclusion: "Legacy conclusion"
  };
}

function buildSvc(syn) {
  resetGraphState();
  var graph = buildInvestigationGraph(syn, []);
  return createGraphService(graph);
}

/* ─── Report trace construction helpers ─── */

function createReportTrace(svc, itemType, itemId) {
  if (itemType === "conclusion") return buildConclusionTrace(svc, itemId || "conclusion:structured");
  if (itemType === "finding") return buildFindingTrace(svc, itemId);
  if (itemType === "contradiction") return buildContradictionTrace(svc, itemId);
  if (itemType === "recommendation") return buildRecommendationTrace(svc, itemId);
  return null;
}

it("createReportTrace returns conclusion trace", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = createReportTrace(svc, "conclusion", "conclusion:structured");
  assert.ok(trace);
  assert.equal(trace.subject.type, "conclusion");
  assert.ok(trace.pathAvailable);
});

it("createReportTrace returns finding trace", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = createReportTrace(svc, "finding", "finding:f1");
  assert.ok(trace);
  assert.equal(trace.subject.type, "finding");
  assert.ok(trace.supportingEvidence.length > 0);
});

it("createReportTrace returns contradiction trace", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = createReportTrace(svc, "contradiction", "contradiction:c1");
  assert.ok(trace);
  assert.equal(trace.subject.type, "contradiction");
  assert.ok(trace.sideA.evidence.length > 0);
});

it("createReportTrace returns recommendation trace", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = createReportTrace(svc, "recommendation", "recommendation:r1");
  assert.ok(trace);
  assert.equal(trace.subject.type, "recommendation");
  assert.ok(trace.evidence.length > 0);
});

it("createReportTrace returns null for unknown type", function() {
  var svc = buildSvc(makeStructuredSyn());
  assert.equal(createReportTrace(svc, "bogus", "x"), null);
});

it("createReportTrace returns unavailable trace for null service", function() {
  var trace = createReportTrace(null, "finding", "f1");
  assert.ok(trace);
  assert.equal(trace.pathAvailable, false);
  assert.ok(trace.warnings);
});

/* ─── Report trace row content (model-level, not DOM) ─── */

it("conclusion trace has derived from row", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildConclusionTrace(svc, "conclusion:structured");
  assert.ok(trace.findings.length > 0);
});

it("conclusion trace has supporting evidence count", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildConclusionTrace(svc, "conclusion:structured");
  assert.ok(trace.summary.supportingEvidenceCount > 0);
  assert.equal(trace.supportingEvidence.length, trace.summary.supportingEvidenceCount);
});

it("finding trace has support/challenge counts", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildFindingTrace(svc, "finding:f1");
  assert.ok(trace.summary.supportingEvidenceCount > 0);
  assert.equal(trace.summary.conflictingEvidenceCount, 0);
});

it("finding trace contested has challenge count", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildFindingTrace(svc, "finding:f2");
  assert.ok(trace.summary.conflictingEvidenceCount > 0);
});

it("finding trace has specialist", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildFindingTrace(svc, "finding:f1");
  assert.ok(trace.specialist);
  assert.ok(trace.specialist.label);
});

it("finding trace has unresolved questions", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildFindingTrace(svc, "finding:f1");
  assert.ok(trace.unresolvedQuestions.length > 0);
});

it("contradiction trace has side A evidence", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildContradictionTrace(svc, "contradiction:c1");
  assert.ok(trace.sideA.evidence.length > 0);
});

it("contradiction trace has side B evidence", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildContradictionTrace(svc, "contradiction:c1");
  assert.ok(trace.sideB.evidence.length > 0);
});

it("contradiction trace has specialists", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildContradictionTrace(svc, "contradiction:c1");
  assert.ok(trace.specialists.length >= 2);
});

it("recommendation trace has basis", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildRecommendationTrace(svc, "recommendation:r1");
  assert.equal(trace.basis, "contradiction");
});

it("recommendation trace has evidence", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildRecommendationTrace(svc, "recommendation:r1");
  assert.ok(trace.evidence.length > 0);
});

it("recommendation trace has specialist", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildRecommendationTrace(svc, "recommendation:r1");
  assert.ok(trace.specialist);
  assert.ok(trace.specialist.label);
});

/* ─── Legacy ─── */
it("legacy conclusion trace has no evidence", function() {
  var svc = buildSvc(makeLegacySyn());
  var trace = buildConclusionTrace(svc, "conclusion:legacy");
  assert.equal(trace.supportingEvidence.length, 0);
});

it("legacy finding trace has no evidence", function() {
  var svc = buildSvc(makeLegacySyn());
  var trace = buildFindingTrace(svc, "finding:legacy:0");
  assert.equal(trace.supportingEvidence.length, 0);
  assert.equal(trace.specialist, null);
});

/* ─── Graph Health ─── */
it("graphHealthToUserSafe returns mapped status", function() {
  var svc = buildSvc(makeStructuredSyn());
  var health = svc.getGraphHealth();
  var safe = graphHealthToUserSafe(health);
  assert.ok(safe.status);
  assert.ok(safe.description);
});

it("graphHealthToUserSafe returns Limited for empty graph", function() {
  var health = { status: "Limited" };
  var safe = graphHealthToUserSafe(health);
  assert.equal(safe.status, "Limited");
});

it("graphHealthToUserSafe handles null", function() {
  var safe = graphHealthToUserSafe(null);
  assert.equal(safe.status, "Limited");
});

/* ─── Cross-surface consistency ─── */
it("report conclusion trace matches drawer conclusion trace", function() {
  var svc = buildSvc(makeStructuredSyn());
  var drawerTrace = buildConclusionTrace(svc, "conclusion:structured");
  var reportTrace = createReportTrace(svc, "conclusion", "conclusion:structured");
  assert.equal(reportTrace.summary.supportingEvidenceCount, drawerTrace.summary.supportingEvidenceCount);
  assert.equal(reportTrace.summary.conflictingEvidenceCount, drawerTrace.summary.conflictingEvidenceCount);
});

it("report finding trace matches drawer finding trace", function() {
  var svc = buildSvc(makeStructuredSyn());
  var drawerTrace = buildFindingTrace(svc, "finding:f1");
  var reportTrace = createReportTrace(svc, "finding", "finding:f1");
  assert.equal(reportTrace.supportingEvidence.length, drawerTrace.supportingEvidence.length);
  assert.equal(reportTrace.unresolvedQuestions.length, drawerTrace.unresolvedQuestions.length);
  if (reportTrace.specialist && drawerTrace.specialist) {
    assert.equal(reportTrace.specialist.label, drawerTrace.specialist.label);
  }
});

it("report contradiction trace matches drawer contradiction trace", function() {
  var svc = buildSvc(makeStructuredSyn());
  var drawerTrace = buildContradictionTrace(svc, "contradiction:c1");
  var reportTrace = createReportTrace(svc, "contradiction", "contradiction:c1");
  assert.equal(reportTrace.specialists.length, drawerTrace.specialists.length);
  assert.equal(reportTrace.sideA.evidence.length, drawerTrace.sideA.evidence.length);
});

/* ─── Truthfulness ─── */
it("report never claims supported without evidence", function() {
  var svc = buildSvc(makeLegacySyn());
  var trace = createReportTrace(svc, "finding", "finding:legacy:0");
  assert.ok(trace);
  assert.equal(trace.summary.supportingEvidenceCount, 0);
  assert.ok(!trace.pathAvailable || trace.supportingEvidence.length === 0);
});

it("report never claims specialist without attribution", function() {
  var svc = buildSvc(makeLegacySyn());
  var trace = createReportTrace(svc, "finding", "finding:legacy:0");
  assert.equal(trace.specialist, null);
  assert.equal((trace.specialists || []).length, 0);
});

it("report marking unavailable for missing path", function() {
  var svc = buildSvc(makeLegacySyn());
  var trace = createReportTrace(svc, "recommendation", "recommendation:legacy:0");
  assert.equal(trace.pathAvailable, false);
});

/* ─── Deterministic ordering ─── */
it("report trace deterministic across calls", function() {
  var svc = buildSvc(makeStructuredSyn());
  var t1 = createReportTrace(svc, "finding", "finding:f1");
  var t2 = createReportTrace(svc, "finding", "finding:f1");
  assert.equal(t1.supportingEvidence.length, t2.supportingEvidence.length);
  assert.equal(t1.unresolvedQuestions.length, t2.unresolvedQuestions.length);
});

/* ─── Historical report preservation ─── */
it("legacy synthesis trace returns empty but safe data", function() {
  var svc = buildSvc(makeLegacySyn());
  var trace = createReportTrace(svc, "conclusion", "conclusion:legacy");
  assert.ok(trace);
  assert.equal(typeof trace.pathAvailable, "boolean");
  assert.equal(typeof trace.traceable, "boolean");
});