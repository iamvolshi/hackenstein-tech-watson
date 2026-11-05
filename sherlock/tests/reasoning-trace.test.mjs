import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { buildInvestigationGraph, resetGraphState } from "../src/investigationGraph.js";
import { createGraphService } from "../src/investigationGraphService.js";
import { createTraceCache, buildConclusionTrace, buildFindingTrace, buildContradictionTrace, buildRecommendationTrace, clearAllCaches } from "../src/reasoningTraceModel.js";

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

/* ─── Trace Cache ─── */
it("trace cache builds service from synthesis", function() {
  var cache = createTraceCache();
  var svc1 = cache.build(makeStructuredSyn(), []);
  assert.ok(svc1);
  assert.ok(svc1.getFindings().length > 0);
});

it("trace cache reuses service for same synthesis reference", function() {
  var cache = createTraceCache();
  var syn = makeStructuredSyn();
  var svc1 = cache.build(syn, []);
  var svc2 = cache.build(syn, []);
  assert.equal(svc1, svc2);
});

it("trace cache creates new service for different synthesis", function() {
  var cache = createTraceCache();
  var svc1 = cache.build(makeStructuredSyn(), []);
  var svc2 = cache.build(makeLegacySyn(), []);
  assert.notEqual(svc1, svc2);
});

it("trace cache invalidate discards cached service", function() {
  var cache = createTraceCache();
  cache.build(makeStructuredSyn(), []);
  assert.ok(cache.getService());
  cache.invalidate();
  assert.equal(cache.getService(), null);
});

it("trace cache returns null getService before build", function() {
  var cache = createTraceCache();
  assert.equal(cache.getService(), null);
});

/* ─── Conclusion Trace ─── */
it("conclusion trace returns subject", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildConclusionTrace(svc, "conclusion:structured");
  assert.equal(trace.subject.type, "conclusion");
  assert.ok(trace.pathAvailable);
});

it("conclusion trace returns evidence counts", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildConclusionTrace(svc, "conclusion:structured");
  assert.ok(trace.summary.supportingEvidenceCount > 0);
});

it("conclusion trace returns supported by evidence", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildConclusionTrace(svc, "conclusion:structured");
  assert.ok(trace.supportingEvidence.length > 0);
});

it("conclusion trace returns traceable flag", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildConclusionTrace(svc, "conclusion:structured");
  assert.equal(typeof trace.traceable, "boolean");
});

it("conclusion trace returns null service fallback", function() {
  var trace = buildConclusionTrace(null, "whatever");
  assert.equal(trace.pathAvailable, false);
  assert.ok(trace.warnings);
});

/* ─── Finding Trace ─── */
it("finding trace returns subject", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildFindingTrace(svc, "finding:f1");
  assert.equal(trace.subject.type, "finding");
});

it("finding trace returns supporting evidence", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildFindingTrace(svc, "finding:f1");
  assert.ok(trace.supportingEvidence.length > 0);
});

it("finding trace returns specialist", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildFindingTrace(svc, "finding:f1");
  assert.ok(trace.specialist);
});

it("finding trace marks contested", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildFindingTrace(svc, "finding:f2");
  assert.ok(trace.conflictingEvidence.length > 0);
});

it("finding trace returns unresolved questions", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildFindingTrace(svc, "finding:f1");
  assert.ok(trace.unresolvedQuestions.length > 0);
});

it("finding trace returns conclusions", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildFindingTrace(svc, "finding:f1");
  assert.ok(trace.conclusions.length > 0);
});

it("finding trace for legacy finding has no evidence", function() {
  var svc = buildSvc(makeLegacySyn());
  var trace = buildFindingTrace(svc, "finding:legacy:0");
  assert.equal(trace.supportingEvidence.length, 0);
  assert.equal(trace.specialist, null);
});

it("finding trace unavailable for nonexistent", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildFindingTrace(svc, "fake");
  assert.equal(trace.pathAvailable, false);
});

/* ─── Contradiction Trace ─── */
it("contradiction trace returns subject", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildContradictionTrace(svc, "contradiction:c1");
  assert.equal(trace.subject.type, "contradiction");
  assert.ok(trace.pathAvailable);
});

it("contradiction trace returns side A evidence", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildContradictionTrace(svc, "contradiction:c1");
  assert.ok(trace.sideA.evidence.length > 0);
});

it("contradiction trace returns side B evidence", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildContradictionTrace(svc, "contradiction:c1");
  assert.ok(trace.sideB.evidence.length > 0);
});

it("contradiction trace returns specialists", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildContradictionTrace(svc, "contradiction:c1");
  assert.ok(trace.specialists.length > 0);
});

it("contradiction trace for nonexistent returns unavailable", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildContradictionTrace(svc, "fake");
  assert.equal(trace.pathAvailable, false);
});

/* ─── Recommendation Trace ─── */
it("recommendation trace returns subject", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildRecommendationTrace(svc, "recommendation:r1");
  assert.equal(trace.subject.type, "recommendation");
});

it("recommendation trace returns basis", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildRecommendationTrace(svc, "recommendation:r1");
  assert.equal(trace.basis, "contradiction");
});

it("recommendation trace returns evidence", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildRecommendationTrace(svc, "recommendation:r1");
  assert.ok(trace.evidence.length > 0);
});

it("recommendation trace returns specialist", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildRecommendationTrace(svc, "recommendation:r1");
  assert.ok(trace.specialist);
});

/* ─── Legacy ─── */
it("legacy conclusion trace has no evidence", function() {
  var svc = buildSvc(makeLegacySyn());
  var trace = buildConclusionTrace(svc, "conclusion:legacy");
  assert.equal(trace.supportingEvidence.length, 0);
  assert.equal(trace.summary.supportingEvidenceCount, 0);
});

it("legacy finding trace has no evidence or specialist", function() {
  var svc = buildSvc(makeLegacySyn());
  var trace = buildFindingTrace(svc, "finding:legacy:0");
  assert.equal(trace.supportingEvidence.length, 0);
  assert.equal(trace.specialist, null);
});

/* ─── Truthfulness ─── */
it("never claims supported without evidence", function() {
  var svc = buildSvc(makeLegacySyn());
  var trace = buildFindingTrace(svc, "finding:legacy:0");
  assert.equal(trace.summary.supportingEvidenceCount, 0);
});

it("never claims contested without conflict", function() {
  var svc = buildSvc(makeStructuredSyn());
  var trace = buildFindingTrace(svc, "finding:f1");
  assert.equal(trace.conflictingEvidence.length, 0);
});

it("never invents specialist", function() {
  var svc = buildSvc(makeLegacySyn());
  var trace = buildFindingTrace(svc, "finding:legacy:0");
  assert.equal(trace.specialist, null);
});

it("never claims traceable without complete path", function() {
  var svc = buildSvc(makeLegacySyn());
  var trace = buildConclusionTrace(svc, "conclusion:legacy");
  assert.equal(trace.traceable, false);
});

/* ─── Deterministic Ordering ─── */
it("finding supporting evidence order is deterministic", function() {
  var svc = buildSvc(makeStructuredSyn());
  var t1 = buildFindingTrace(svc, "finding:f1");
  var t2 = buildFindingTrace(svc, "finding:f1");
  assert.deepEqual(t1.supportingEvidence.map(function(e) { return e.id; }), t2.supportingEvidence.map(function(e) { return e.id; }));
});

it("conclusion findings order is deterministic", function() {
  var svc = buildSvc(makeStructuredSyn());
  var t1 = buildConclusionTrace(svc, "conclusion:structured");
  var t2 = buildConclusionTrace(svc, "conclusion:structured");
  assert.deepEqual(t1.findings.map(function(f) { return f.id; }), t2.findings.map(function(f) { return f.id; }));
});

/* ─── Duplicate Suppression ─── */
it("same evidence not duplicated in supporting list", function() {
  var syn = makeStructuredSyn();
  syn.structuredFindings[0].evidenceIds = ["ev_a", "ev_a"];
  var svc = buildSvc(syn);
  var trace = buildFindingTrace(svc, "finding:f1");
  var ids = trace.supportingEvidence.map(function(e) { return e.id; });
  var unique = ids.filter(function(v, i, a) { return a.indexOf(v) === i; });
  assert.equal(ids.length, unique.length);
});

/* ─── Case Isolation ─── */
it("trace cache isolates cases", function() {
  var cache1 = createTraceCache();
  var cache2 = createTraceCache();
  var svc1 = cache1.build(makeStructuredSyn(), []);
  var svc2 = cache2.build(makeLegacySyn(), []);
  assert.notEqual(svc1, svc2);
  assert.equal(svc1.getFindings().length, 2);
  assert.equal(svc2.getFindings().length, 2);
  assert.equal(svc1.getEvidenceForFinding("finding:f1").length, 2);
  assert.equal(svc2.getEvidenceForFinding("finding:legacy:0").length, 0);
});

/* ─── Null Service ─── */
it("trace functions handle null service", function() {
  var ct = buildConclusionTrace(null, "c");
  assert.equal(ct.pathAvailable, false);
  var ft = buildFindingTrace(null, "f");
  assert.equal(ft.pathAvailable, false);
  var cot = buildContradictionTrace(null, "c");
  assert.equal(cot.pathAvailable, false);
  var rt = buildRecommendationTrace(null, "r");
  assert.equal(rt.pathAvailable, false);
});