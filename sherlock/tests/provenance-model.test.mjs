import { describe, it } from "node:test";
import assert from "node:assert/strict";
import {
  resetProvenanceCounter, normalizeFinding, normalizeContradiction,
  normalizeRecommendation, normalizeConclusion, buildEvidenceCounts,
  buildProvenanceSummary, deduplicateIds, isStructuredSynthesis,
  synthesizeProvenance, buildEvidenceReference, validateStructuredItem,
  validateSerialization, getEvidenceLabel, shouldShowEvidenceActions,
  getContradictionSummary, isLegacyItem, provenanceStatusLabel
} from "../src/provenanceModel.js";

function reset() {
  resetProvenanceCounter();
}

it("normalizes a legacy string finding", function() {
  reset();
  var result = normalizeFinding("The evidence supports the timeline.", 0);
  assert.ok(result);
  assert.equal(result.type, "finding");
  assert.equal(result.statement, "The evidence supports the timeline.");
  assert.equal(result.sourceSpecialist, null);
  assert.deepEqual(result.supportingEvidence, []);
  assert.deepEqual(result.conflictingEvidence, []);
  assert.equal(result.legacyText, "The evidence supports the timeline.");
});

it("normalizes a structured finding with evidence and specialist", function() {
  reset();
  var result = normalizeFinding({
    summary: "Timeline confirmed",
    agent: "smith",
    evidenceIds: ["ev1", "ev2"],
    confidence: 0.85
  }, 0);
  assert.ok(result);
  assert.equal(result.statement, "Timeline confirmed");
  assert.equal(result.sourceSpecialist, "smith");
  assert.deepEqual(result.supportingEvidence, ["ev1", "ev2"]);
  assert.equal(result.confidence, 0.85);
  assert.equal(result.evidenceSufficiency, "unknown");
});

it("normalizes structured finding with finding key", function() {
  reset();
  var result = normalizeFinding({
    finding: "Structured finding text",
    evidenceIds: ["ev1"]
  }, 0);
  assert.equal(result.statement, "Structured finding text");
});

it("returns null for null input", function() {
  assert.equal(normalizeFinding(null, 0), null);
});

it("returns null for undefined input", function() {
  assert.equal(normalizeFinding(undefined, 0), null);
});

it("normalizes legacy contradiction string", function() {
  reset();
  var result = normalizeContradiction("Two specialists disagree on evidence quality.", 0);
  assert.ok(result);
  assert.equal(result.statement, "Two specialists disagree on evidence quality.");
  assert.deepEqual(result.evidenceForA, []);
  assert.deepEqual(result.evidenceForB, []);
  assert.deepEqual(result.sourceSpecialists, []);
  assert.equal(result.status, "unresolved");
});

it("normalizes structured contradiction with agents", function() {
  reset();
  var result = normalizeContradiction({
    description: "Disagreement on timeline",
    agents: ["smith", "watson"],
    status: "resolved"
  }, 0);
  assert.equal(result.statement, "Disagreement on timeline");
  assert.deepEqual(result.sourceSpecialists, ["smith", "watson"]);
  assert.equal(result.status, "resolved");
});

it("normalizes legacy recommendation string", function() {
  reset();
  var result = normalizeRecommendation("Review additional evidence.", 0);
  assert.ok(result);
  assert.equal(result.statement, "Review additional evidence.");
  assert.equal(result.basis, "unknown");
  assert.deepEqual(result.evidenceIds, []);
  assert.equal(result.sourceSpecialist, null);
});

it("normalizes structured recommendation with basis", function() {
  reset();
  var result = normalizeRecommendation({
    recommendation: "Investigate further",
    basis: "contradiction",
    evidenceIds: ["ev1"]
  }, 0);
  assert.equal(result.statement, "Investigate further");
  assert.equal(result.basis, "contradiction");
  assert.deepEqual(result.evidenceIds, ["ev1"]);
});

it("normalizes legacy conclusion string", function() {
  reset();
  var result = normalizeConclusion("The investigation is complete.");
  assert.ok(result);
  assert.equal(result.statement, "The investigation is complete.");
  assert.equal(result.evidenceSufficiency, "unknown");
});

it("normalizes structured conclusion", function() {
  reset();
  var result = normalizeConclusion({
    conclusion: "Evidence supports the claim",
    evidenceIds: ["ev1", "ev2"],
    evidenceSufficiency: "sufficient",
    unresolvedQuestions: ["What caused the anomaly?"]
  });
  assert.equal(result.statement, "Evidence supports the claim");
  assert.deepEqual(result.supportingEvidence, ["ev1", "ev2"]);
  assert.equal(result.evidenceSufficiency, "sufficient");
  assert.deepEqual(result.unresolvedQuestions, ["What caused the anomaly?"]);
});

it("builds evidence counts from provenance items", function() {
  var items = [
    { supportingEvidence: ["a", "b"], conflictingEvidence: ["c"] },
    { supportingEvidence: ["d"], conflictingEvidence: [] }
  ];
  var counts = buildEvidenceCounts(items);
  assert.equal(counts.supporting, 3);
  assert.equal(counts.conflicting, 1);
});

it("builds provenance summary from structured findings", function() {
  var findings = [
    { supportingEvidence: ["a"], conflictingEvidence: [], evidenceSufficiency: "sufficient", sourceSpecialist: "smith" },
    { supportingEvidence: ["b"], conflictingEvidence: ["c"], evidenceSufficiency: "partial", sourceSpecialist: "watson" },
    { supportingEvidence: [], conflictingEvidence: [], evidenceSufficiency: "insufficient", sourceSpecialist: "sherlock" }
  ];
  var contradictions = [
    { status: "unresolved" }
  ];
  var summary = buildProvenanceSummary(findings, contradictions);
  assert.equal(summary.total, 3);
  assert.equal(summary.evidenceSupported, 2);
  assert.equal(summary.contested, 1);
  assert.equal(summary.specialistCount, 3);
});

it("deduplicates evidence IDs", function() {
  var result = deduplicateIds(["a", "b", "a", "c", "b"]);
  assert.deepEqual(result, ["a", "b", "c"]);
});

it("handles non-array IDs gracefully", function() {
  assert.deepEqual(deduplicateIds(null), []);
  assert.deepEqual(deduplicateIds(undefined), []);
  assert.deepEqual(deduplicateIds("string"), []);
});

it("isStructuredSynthesis detects structured synthesis", function() {
  assert.ok(isStructuredSynthesis({ structuredFindings: [] }));
  assert.ok(!isStructuredSynthesis({ keyFindings: ["a"] }));
  assert.ok(!isStructuredSynthesis(null));
  assert.ok(!isStructuredSynthesis({}));
});

it("synthesizeProvenance returns structured data when available", function() {
  reset();
  var result = synthesizeProvenance({
    structuredFindings: [{ finding: "Structured finding", evidenceIds: ["ev1"], agent: "smith" }],
    structuredContradictions: [{ description: "Contradiction", agents: ["smith", "watson"] }],
    structuredRecommendations: [{ recommendation: "Do more", basis: "evidence" }],
    structuredConclusion: { statement: "Conclusion", evidenceSufficiency: "sufficient" }
  }, []);
  assert.equal(result.findings.length, 1);
  assert.equal(result.findings[0].statement, "Structured finding");
  assert.deepEqual(result.findings[0].supportingEvidence, ["ev1"]);
  assert.equal(result.contradictions.length, 1);
  assert.equal(result.recommendations.length, 1);
  assert.ok(result.conclusion);
});

it("synthesizeProvenance wraps legacy strings with enrichment", function() {
  reset();
  var result = synthesizeProvenance({
    keyFindings: ["Legacy finding"],
    contradictions: ["Legacy contradiction"],
    recommendations: ["Legacy recommendation"],
    conclusion: "Legacy conclusion"
  }, []);
  assert.equal(result.findings.length, 1);
  assert.equal(result.findings[0].statement, "Legacy finding");
  assert.equal(result.contradictions.length, 1);
  assert.equal(result.recommendations.length, 1);
  assert.ok(result.conclusion);
});

it("synthesizeProvenance enriches legacy findings from existing findings", function() {
  reset();
  var existingFindings = [
    { summary: "Timeline evidence", evidenceIds: ["ev1", "ev2"], agent: "smith" }
  ];
  var result = synthesizeProvenance({
    keyFindings: ["Timeline evidence was found"]
  }, existingFindings);
  assert.equal(result.findings.length, 1);
});

it("handles empty synthesis gracefully", function() {
  var result = synthesizeProvenance(null, []);
  assert.equal(result.findings.length, 0);
  assert.equal(result.contradictions.length, 0);
  assert.equal(result.recommendations.length, 0);
  assert.equal(result.conclusion, null);
});

it("preserves specialist identity in structured finding", function() {
  reset();
  var result = normalizeFinding({
    type: "integrity_check",
    summary: "Evidence is authentic",
    agent: "watson",
    evidenceIds: ["ev_a"],
    confidence: 0.92
  }, 0);
  assert.equal(result.sourceSpecialist, "watson");
  assert.equal(result.confidence, 0.92);
});

it("preserves unresolved questions in structured finding", function() {
  reset();
  var result = normalizeFinding({
    summary: "Data incomplete",
    unresolvedQuestions: ["Was there a backup?"]
  }, 0);
  assert.deepEqual(result.unresolvedQuestions, ["Was there a backup?"]);
});

it("deduplicates evidence IDs in normalizeFinding", function() {
  reset();
  var result = normalizeFinding({
    summary: "Test",
    evidenceIds: ["a", "b", "a", "c"]
  }, 0);
  assert.deepEqual(result.supportingEvidence, ["a", "b", "c"]);
});

it("builds evidence reference with available fields", function() {
  var ref = buildEvidenceReference("ev1", "art1", "Test document", "test.txt");
  assert.equal(ref.evidenceId, "ev1");
  assert.equal(ref.artifactId, "art1");
  assert.equal(ref.title, "Test document");
  assert.equal(ref.relationship, "supports");
});

it("builds evidence reference with null fields", function() {
  var ref = buildEvidenceReference(null, null, null, null);
  assert.equal(ref.evidenceId, null);
  assert.equal(ref.artifactId, null);
  assert.equal(ref.relationship, "supports");
});

it("produces stable IDs for structured items", function() {
  reset();
  var f1 = normalizeFinding({ id: "finding:abc", summary: "First" }, 0);
  var f2 = normalizeFinding({ id: "finding:abc", summary: "First (duplicate)" }, 1);
  assert.equal(f1.id, "finding:abc");
  assert.equal(f2.id, "finding:abc");
});

it("deduplicates evidence IDs in normalizeContradiction", function() {
  reset();
  var result = normalizeContradiction({
    description: "Conflict",
    evidenceForA: ["a", "a", "b"]
  }, 0);
  assert.deepEqual(result.evidenceForA, ["a", "b"]);
});

it("handles malformed inputs without throwing", function() {
  assert.doesNotThrow(function() { normalizeFinding({}, 0); });
  assert.doesNotThrow(function() { normalizeContradiction({}, 0); });
  assert.doesNotThrow(function() { normalizeRecommendation({}, 0); });
  assert.doesNotThrow(function() { normalizeConclusion({}); });
  assert.doesNotThrow(function() { buildEvidenceCounts(null); });
  assert.doesNotThrow(function() { buildProvenanceSummary(null, null); });
});

it("handles unexpected input types without throwing", function() {
  assert.doesNotThrow(function() { normalizeFinding(123, 0); });
  assert.doesNotThrow(function() { normalizeFinding(true, 0); });
  assert.doesNotThrow(function() { normalizeContradiction(456, 0); });
  assert.doesNotThrow(function() { normalizeRecommendation(true, 0); });
  assert.doesNotThrow(function() { normalizeConclusion(789); });
});

it("bounded unresolved questions in normalizeFinding", function() {
  reset();
  var longList = [];
  for (var i = 0; i < 20; i++) longList.push("Question " + i);
  var result = normalizeFinding({
    summary: "Test",
    unresolvedQuestions: longList
  }, 0);
  assert.equal(result.unresolvedQuestions.length, 10);
});

it("no confidence is invented when not present", function() {
  reset();
  var result = normalizeFinding("Legacy text only", 0);
  assert.equal(result.confidence, undefined);
});

it("no specialist is invented when not present", function() {
  reset();
  var result = normalizeFinding("No specialist", 0);
  assert.equal(result.sourceSpecialist, null);
});

it("counts supporting and conflicting separately in buildEvidenceCounts", function() {
  var items = [
    { supportingEvidence: ["a"], conflictingEvidence: ["b", "c"] },
    { supportingEvidence: ["d", "e"], conflictingEvidence: [] },
    null
  ];
  var counts = buildEvidenceCounts(items);
  assert.equal(counts.supporting, 3);
  assert.equal(counts.conflicting, 2);
});

it("buildProvenanceSummary handles null items", function() {
  var summary = buildProvenanceSummary(null, null);
  assert.equal(summary.total, 0);
  assert.equal(summary.evidenceSupported, 0);
});

it("isStructuredSynthesis handles edge cases", function() {
  assert.ok(!isStructuredSynthesis(undefined));
  assert.ok(!isStructuredSynthesis("string"));
  assert.ok(!isStructuredSynthesis(123));
  assert.ok(!isStructuredSynthesis([]));
});

// Phase 1: Provenance Validation
it("validateStructuredItem rejects null", function() {
  var result = validateStructuredItem(null);
  assert.equal(result.valid, false);
});

it("validateStructuredItem rejects missing id", function() {
  var result = validateStructuredItem({ statement: "test" });
  assert.equal(result.valid, false);
});

it("validateStructuredItem accepts valid item", function() {
  var result = validateStructuredItem({ id: "f1", statement: "test" });
  assert.equal(result.valid, true);
});

it("validateSerialization preserves arrays", function() {
  var item = { id: "f1", statement: "test", supportingEvidence: ["a", "b"] };
  var result = validateSerialization(item);
  assert.equal(result.valid, true);
});

it("validateSerialization rejects unserializable", function() {
  var item = { id: "f1", statement: "test", circular: {} };
  item.circular.self = item;
  var result = validateSerialization(item);
  assert.equal(result.valid, false);
});

// Phase 2: Evidence Label
it("getEvidenceLabel returns counts when supporting exists", function() {
  var label = getEvidenceLabel({ supportingEvidence: ["a", "b"], conflictingEvidence: ["c"] });
  assert.match(label, /2 supporting/);
  assert.match(label, /1 conflicting/);
});

it("getEvidenceLabel returns no evidence when empty", function() {
  var label = getEvidenceLabel({});
  assert.equal(label, "No linked evidence available.");
});

it("getEvidenceLabel returns no evidence for null", function() {
  assert.equal(getEvidenceLabel(null), "No linked evidence available.");
});

// Phase 2: shouldShowEvidenceActions
it("shouldShowEvidenceActions returns true when evidence exists", function() {
  assert.ok(shouldShowEvidenceActions({ supportingEvidence: ["a"] }));
  assert.ok(shouldShowEvidenceActions({ conflictingEvidence: ["b"] }));
});

it("shouldShowEvidenceActions returns false when no evidence", function() {
  assert.ok(!shouldShowEvidenceActions({}));
  assert.ok(!shouldShowEvidenceActions(null));
});

// Phase 6: getContradictionSummary
it("getContradictionSummary returns counts for both sides", function() {
  var summary = getContradictionSummary({ evidenceForA: ["a", "b"], evidenceForB: ["c"] });
  assert.equal(summary.forA, 2);
  assert.equal(summary.forB, 1);
  assert.equal(summary.total, 3);
  assert.equal(summary.bothSides, true);
});

it("getContradictionSummary returns false for bothSides when only one side", function() {
  var summary = getContradictionSummary({ evidenceForA: ["a"] });
  assert.equal(summary.bothSides, false);
});

it("getContradictionSummary handles null", function() {
  var summary = getContradictionSummary(null);
  assert.equal(summary.total, 0);
});

// Phase 7: Legacy detection
it("isLegacyItem detects legacy finding", function() {
  var item = normalizeFinding("Legacy text", 0);
  assert.ok(isLegacyItem(item));
});

it("isLegacyItem returns false for structured item", function() {
  var item = normalizeFinding({ summary: "Structured", evidenceIds: ["e1"] }, 0);
  assert.ok(!isLegacyItem(item));
});

it("isLegacyItem handles null", function() {
  assert.ok(!isLegacyItem(null));
});

// Phase 9: provenanceStatusLabel
it("provenanceStatusLabel returns Legacy for legacy items", function() {
  var item = normalizeFinding("Old finding", 0);
  assert.equal(provenanceStatusLabel(item), "Legacy");
});

it("provenanceStatusLabel returns Evidence-supported for sufficient", function() {
  var item = normalizeFinding({ summary: "Test", evidenceSufficiency: "sufficient" }, 0);
  assert.equal(provenanceStatusLabel(item), "Evidence-supported");
});

it("provenanceStatusLabel returns Contested for partial", function() {
  var item = normalizeFinding({ summary: "Test", evidenceSufficiency: "partial" }, 0);
  assert.equal(provenanceStatusLabel(item), "Contested");
});

it("provenanceStatusLabel returns Unresolved for insufficient", function() {
  var item = normalizeFinding({ summary: "Test", evidenceSufficiency: "insufficient" }, 0);
  assert.equal(provenanceStatusLabel(item), "Unresolved");
});

it("provenanceStatusLabel returns Unknown for null", function() {
  assert.equal(provenanceStatusLabel(null), "Unknown");
});

// Phase 13: Cross-surface consistency (simulate all surfaces consuming same data)
it("consistent provenance across surfaces", function() {
  reset();
  var structured = {
    structuredFindings: [
      { finding: "Timeline confirmed", evidenceIds: ["ev1", "ev2"], agent: "smith", confidence: 0.85 }
    ],
    structuredContradictions: [
      { description: "Disagreement on timing", agents: ["smith", "watson"], status: "unresolved" }
    ],
    structuredRecommendations: [
      { recommendation: "Review additional sources", basis: "contradiction" }
    ],
    structuredConclusion: { statement: "Conclusion", evidenceIds: ["ev1"], evidenceSufficiency: "partial" }
  };

  // Drawer would show these
  var drawerProvenance = synthesizeProvenance(structured, []);
  assert.equal(drawerProvenance.findings.length, 1);
  assert.equal(drawerProvenance.findings[0].sourceSpecialist, "smith");
  assert.deepEqual(drawerProvenance.findings[0].supportingEvidence, ["ev1", "ev2"]);

  // Report would show these
  var reportCounts = buildEvidenceCounts(drawerProvenance.findings);
  assert.equal(reportCounts.supporting, 2);

  // Summary counts are consistent
  var summary = buildProvenanceSummary(drawerProvenance.findings, drawerProvenance.contradictions);
  assert.equal(summary.total, 1);
  assert.equal(summary.evidenceSupported, 1);
});

// Phase 14: Truthfulness
it("never invents specialist for legacy items", function() {
  reset();
  var result = synthesizeProvenance({ keyFindings: ["A finding"] }, []);
  assert.equal(result.findings[0].sourceSpecialist, null);
});

it("never invents evidence for legacy items", function() {
  reset();
  var result = synthesizeProvenance({ keyFindings: ["A finding"] }, []);
  assert.equal(result.findings[0].supportingEvidence.length, 0);
  assert.equal(result.findings[0].conflictingEvidence.length, 0);
});

it("never claims resolved when unresolved exists", function() {
  reset();
  var item = normalizeContradiction("Test contradiction", 0);
  assert.equal(item.status, "unresolved");
});

it("never invents confidence for legacy items", function() {
  reset();
  var item = normalizeFinding("No confidence", 0);
  assert.equal(item.confidence, undefined);
});