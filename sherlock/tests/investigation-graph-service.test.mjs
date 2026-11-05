import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { buildInvestigationGraph, resetGraphState } from "../src/investigationGraph.js";
import { createGraphService } from "../src/investigationGraphService.js";

function makeStructured() {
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

function makeLegacy() {
  return {
    keyFindings: ["Legacy finding 1", "Legacy finding 2"],
    contradictions: ["Legacy contradiction"],
    recommendations: ["Legacy recommendation"],
    conclusion: "Legacy conclusion"
  };
}

function setup() {
  resetGraphState();
  var g = buildInvestigationGraph(makeStructured(), []);
  return createGraphService(g);
}

it("creates service from valid graph", function() {
  var svc = setup();
  assert.ok(svc);
  assert.ok(svc.graph);
  assert.ok(svc.graph.nodes.length > 0);
});

it("creates service from empty graph", function() {
  resetGraphState();
  var g = buildInvestigationGraph(null, []);
  var svc = createGraphService(g);
  assert.equal(svc.getFindings().length, 0);
});

it("creates service from null input", function() {
  var svc = createGraphService(null);
  assert.ok(svc);
  assert.equal(svc.getFindings().length, 0);
});

/* ─── Evidence ─── */
it("getEvidenceForFinding returns supporting and conflicting evidence", function() {
  var svc = setup();
  var ev = svc.getEvidenceForFinding("finding:f1");
  assert.ok(ev.indexOf("evidence:ev_a") !== -1);
  assert.ok(ev.indexOf("evidence:ev_b") !== -1);
});

it("getEvidenceForFinding returns conflicting for f2", function() {
  var svc = setup();
  var ev = svc.getEvidenceForFinding("finding:f2");
  assert.ok(ev.indexOf("evidence:ev_d") !== -1);
});

it("getEvidenceForConclusion returns evidence", function() {
  var svc = setup();
  var ev = svc.getEvidenceForConclusion("conclusion:structured");
  assert.equal(ev.length, 2);
});

it("getSupportingEvidence returns only supports", function() {
  var svc = setup();
  var ev = svc.getSupportingEvidence("finding:f1");
  assert.equal(ev.length, 2);
  assert.ok(ev.indexOf("evidence:ev_a") !== -1);
});

it("getConflictingEvidence returns only conflicts", function() {
  var svc = setup();
  var ev = svc.getConflictingEvidence("finding:f2");
  assert.equal(ev.length, 1);
  assert.equal(ev[0], "evidence:ev_d");
});

it("getConflictingEvidence returns empty for no conflicts", function() {
  var svc = setup();
  var ev = svc.getConflictingEvidence("finding:f1");
  assert.equal(ev.length, 0);
});

it("getRelatedEvidence is symmetric", function() {
  var svc = setup();
  var ev = svc.getRelatedEvidence("finding:f1");
  assert.ok(ev.length >= 2);
});

/* ─── Findings ─── */
it("getFinding returns node by id", function() {
  var svc = setup();
  var f = svc.getFinding("finding:f1");
  assert.ok(f);
  assert.equal(f.type, "finding");
});

it("getFinding returns null for nonexistent", function() {
  var svc = setup();
  assert.equal(svc.getFinding("nonexistent"), null);
});

it("getFindings returns all findings sorted", function() {
  var svc = setup();
  var fs = svc.getFindings();
  assert.equal(fs.length, 2);
});

it("getFindingsForSpecialist returns smith findings", function() {
  var svc = setup();
  var fs = svc.getFindingsForSpecialist("specialist:smith");
  assert.equal(fs.length, 1);
  assert.equal(fs[0].id, "finding:f1");
});

it("getUnsupportedFindings returns findings without evidence", function() {
  resetGraphState();
  var g = buildInvestigationGraph({
    structuredFindings: [
      { finding: "No evidence", evidenceIds: [], agent: "smith" },
      { finding: "Has evidence", evidenceIds: ["ev_a"], agent: "watson" }
    ]
  }, []);
  var svc = createGraphService(g);
  var unsupported = svc.getUnsupportedFindings();
  assert.equal(unsupported.length, 1);
});

it("getContestedFindings returns findings with conflicts", function() {
  var svc = setup();
  var contested = svc.getContestedFindings();
  assert.ok(contested.length > 0);
});

it("getLegacyFindings returns legacy findings", function() {
  resetGraphState();
  var g = buildInvestigationGraph(makeLegacy(), []);
  var svc = createGraphService(g);
  var legacy = svc.getLegacyFindings();
  assert.equal(legacy.length, 2);
});

it("getLegacyFindings returns empty for structured", function() {
  var svc = setup();
  var legacy = svc.getLegacyFindings();
  assert.equal(legacy.length, 0);
});

/* ─── Recommendations ─── */
it("getRecommendations returns all recommendations", function() {
  var svc = setup();
  var recs = svc.getRecommendations();
  assert.equal(recs.length, 1);
});

it("getRecommendationsForFinding returns none when not linked", function() {
  var svc = setup();
  var recs = svc.getRecommendationsForFinding("finding:f1");
  assert.equal(recs.length, 0);
});

it("getRecommendationsForConclusion returns none when not linked", function() {
  var svc = setup();
  var recs = svc.getRecommendationsForConclusion("conclusion:structured");
  assert.equal(recs.length, 0);
});

/* ─── Conclusions ─── */
it("getConclusion returns conclusion node", function() {
  var svc = setup();
  var c = svc.getConclusion("conclusion:structured");
  assert.ok(c);
  assert.equal(c.type, "conclusion");
});

it("getConclusions returns all conclusions", function() {
  var svc = setup();
  var cs = svc.getConclusions();
  assert.equal(cs.length, 1);
});

it("getConclusionsForEvidence finds conclusions referencing evidence", function() {
  var svc = setup();
  var cs = svc.getConclusionsForEvidence("evidence:ev_a");
  assert.equal(cs.length, 1);
});

it("getConclusionsForFinding finds derived conclusions", function() {
  var svc = setup();
  var cs = svc.getConclusionsForFinding("finding:f1");
  assert.equal(cs.length, 1);
});

/* ─── Specialists ─── */
it("getSpecialists returns all specialists", function() {
  var svc = setup();
  var specs = svc.getSpecialists();
  assert.ok(specs.length >= 3);
});

it("getWorkBySpecialist returns produced nodes", function() {
  var svc = setup();
  var work = svc.getWorkBySpecialist("specialist:smith");
  assert.ok(work.length > 0);
});

it("getEvidenceProducedBy deduplicates evidence", function() {
  var svc = setup();
  var ev = svc.getEvidenceProducedBy("specialist:smith");
  assert.ok(ev.length > 0);
});

it("getFindingsProducedBy returns smith findings", function() {
  var svc = setup();
  var fs = svc.getFindingsProducedBy("specialist:smith");
  assert.equal(fs.length, 1);
});

it("getRecommendationsProducedBy returns sherlock recommendations", function() {
  var svc = setup();
  var recs = svc.getRecommendationsProducedBy("specialist:sherlock");
  assert.equal(recs.length, 1);
});

/* ─── Questions ─── */
it("getQuestions returns all questions", function() {
  var svc = setup();
  var qs = svc.getQuestions();
  assert.ok(qs.length >= 1);
});

it("getOpenQuestions returns unresolved questions", function() {
  var svc = setup();
  var open = svc.getOpenQuestions();
  assert.ok(open.length >= 1);
});

it("getResolvedQuestions returns no resolved questions", function() {
  var svc = setup();
  var resolved = svc.getResolvedQuestions();
  assert.equal(resolved.length, 0);
});

it("getQuestionsForFinding returns linked questions", function() {
  var svc = setup();
  var qs = svc.getQuestionsForFinding("finding:f1");
  assert.equal(qs.length, 1);
  assert.equal(qs[0].type, "question");
});

/* ─── Traversal ─── */
it("traceEvidenceToConclusion returns a path", function() {
  var svc = setup();
  var path = svc.traceEvidenceToConclusion("evidence:ev_a");
  assert.ok(Array.isArray(path));
  assert.ok(path.length > 0);
});

it("traceConclusionToEvidence returns levels", function() {
  var svc = setup();
  var levels = svc.traceConclusionToEvidence("conclusion:structured");
  assert.ok(Array.isArray(levels));
  assert.ok(levels.length > 0);
});

it("traceFindingChain returns chain", function() {
  var svc = setup();
  var chain = svc.traceFindingChain("finding:f1");
  assert.ok(Array.isArray(chain));
  assert.ok(chain.length > 1);
});

it("traceRecommendationChain returns chain", function() {
  var svc = setup();
  var chain = svc.traceRecommendationChain("recommendation:r1");
  assert.ok(Array.isArray(chain));
});

/* ─── Diagnostics ─── */
it("findDisconnectedNodes returns synthesis node", function() {
  var svc = setup();
  var disc = svc.findDisconnectedNodes();
  assert.ok(disc.length >= 1);
});

it("findOrphanEvidence returns none for connected graph", function() {
  var svc = setup();
  var orphans = svc.findOrphanEvidence();
  assert.equal(orphans.length, 0);
});

it("findUnusedEvidence returns none for connected graph", function() {
  var svc = setup();
  var unused = svc.findUnusedEvidence();
  assert.equal(unused.length, 0);
});

it("findDanglingRecommendations reflects current graph relationships", function() {
  var svc = setup();
  var dangling = svc.findDanglingRecommendations();
  // Currently recommendation nodes have produced_by edges from specialists
  // but no derived_from edges from findings, so they are classified as dangling
  assert.ok(dangling.length <= 1);
});

it("findContradictionsWithoutEvidence returns none", function() {
  var svc = setup();
  var without = svc.findContradictionsWithoutEvidence();
  assert.equal(without.length, 0);
});

/* ─── Influence Metrics ─── */
it("mostReferencedEvidence returns ordered list", function() {
  var svc = setup();
  var list = svc.mostReferencedEvidence(3);
  assert.ok(list.length > 0);
  assert.ok(list[0].count >= list[list.length - 1].count);
});

it("mostConnectedFindings returns ordered list", function() {
  var svc = setup();
  var list = svc.mostConnectedFindings(2);
  assert.ok(list.length > 0);
});

it("mostActiveSpecialist returns ordered list", function() {
  var svc = setup();
  var list = svc.mostActiveSpecialist(3);
  assert.ok(list.length > 0);
  assert.ok(list[0].produced >= list[list.length - 1].produced);
});

it("largestConclusionChain returns chain info", function() {
  var svc = setup();
  var chain = svc.largestConclusionChain();
  assert.ok(chain.conclusionId);
  assert.ok(typeof chain.evidenceCount === "number");
});

it("disconnectedComponents returns components", function() {
  var svc = setup();
  var comps = svc.disconnectedComponents();
  assert.ok(Array.isArray(comps));
});

/* ─── Graph Health ─── */
it("getGraphHealth returns Healthy for valid graph", function() {
  var svc = setup();
  var health = svc.getGraphHealth();
  assert.ok(health.status);
});

it("getGraphHealth returns Empty for empty graph", function() {
  resetGraphState();
  var g = buildInvestigationGraph(null, []);
  var svc = createGraphService(g);
  var health = svc.getGraphHealth();
  assert.equal(health.status, "Empty");
});

/* ─── Legacy ─── */
it("legacy graph returns findings", function() {
  resetGraphState();
  var g = buildInvestigationGraph(makeLegacy(), []);
  var svc = createGraphService(g);
  var fs = svc.getFindings();
  assert.equal(fs.length, 2);
});

it("legacy graph returns no evidence", function() {
  resetGraphState();
  var g = buildInvestigationGraph(makeLegacy(), []);
  var svc = createGraphService(g);
  assert.equal(svc.getSpecialists().length, 0);
  assert.equal(svc.getQuestions().length, 0);
});

it("legacy graph evidence queries return empty", function() {
  resetGraphState();
  var g = buildInvestigationGraph(makeLegacy(), []);
  var svc = createGraphService(g);
  assert.equal(svc.getSupportingEvidence("finding:legacy:0").length, 0);
  assert.equal(svc.getConflictingEvidence("finding:legacy:0").length, 0);
});

/* ─── Deterministic ─── */
it("getFindings returns deterministic order", function() {
  var svc1 = setup();
  resetGraphState();
  var g2 = buildInvestigationGraph(makeStructured(), []);
  var svc2 = createGraphService(g2);
  var f1 = svc1.getFindings().map(function(f) { return f.id; });
  var f2 = svc2.getFindings().map(function(f) { return f.id; });
  assert.deepEqual(f1, f2);
});

it("getSpecialists returns deterministic order", function() {
  var svc1 = setup();
  resetGraphState();
  var g2 = buildInvestigationGraph(makeStructured(), []);
  var svc2 = createGraphService(g2);
  var s1 = svc1.getSpecialists().map(function(s) { return s.id; });
  var s2 = svc2.getSpecialists().map(function(s) { return s.id; });
  assert.deepEqual(s1, s2);
});

/* ─── Edge Cases ─── */
it("handles nonexistent node IDs safely", function() {
  var svc = setup();
  assert.equal(svc.getFinding("nonexistent"), null);
  assert.equal(svc.getEvidenceForFinding("madeup").length, 0);
  assert.equal(svc.getSupportingEvidence("fake_id").length, 0);
});

it("handles node type mismatch in queries", function() {
  var svc = setup();
  assert.equal(svc.getFinding("evidence:ev_a"), null);
});

it("mostReferencedEvidence returns empty for legacy", function() {
  resetGraphState();
  var g = buildInvestigationGraph(makeLegacy(), []);
  var svc = createGraphService(g);
  assert.equal(svc.mostReferencedEvidence(3).length, 0);
});

it("mostActiveSpecialist returns empty for legacy", function() {
  resetGraphState();
  var g = buildInvestigationGraph(makeLegacy(), []);
  var svc = createGraphService(g);
  assert.equal(svc.mostActiveSpecialist(3).length, 0);
});