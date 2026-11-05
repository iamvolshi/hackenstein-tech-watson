import { test } from "node:test";
import assert from "node:assert/strict";
import {
  REPORT_STATES,
  getReportLifecycleState,
  getAvailableReportSections,
  formatConfidenceSummary,
  formatCitations
} from "../src/reportMaterializationModel.js";

test("getReportLifecycleState identifies report states correctly", () => {
  assert.equal(getReportLifecycleState(null, null), REPORT_STATES.WAITING);

  assert.equal(getReportLifecycleState({ status: "active", progressivePhase: "investigating" }, null), REPORT_STATES.WAITING);

  assert.equal(getReportLifecycleState({ status: "active", progressivePhase: "synthesizing" }, null), REPORT_STATES.BUILDING);

  assert.equal(getReportLifecycleState({ status: "active", progressivePhase: "synthesizing" }, { keyFindings: ["Finding 1"] }), REPORT_STATES.FINAL_REVIEW);

  assert.equal(getReportLifecycleState({ status: "complete" }, { summary: "Executive Summary" }), REPORT_STATES.COMPLETE);

  assert.equal(getReportLifecycleState({ status: "complete" }, { status: "failed" }), REPORT_STATES.FAILED);
});

test("getAvailableReportSections lists sections and flags available content", () => {
  const synthesis = {
    summary: "Investigation summary",
    keyFindings: ["Finding A", "Finding B"],
    conclusion: "Final conclusion"
  };

  const sections = getAvailableReportSections(synthesis);
  assert.equal(sections.length, 6);

  const summarySec = sections.find(s => s.id === "summary");
  assert.equal(summarySec.available, true);
  assert.equal(summarySec.items[0], "Investigation summary");

  const findingsSec = sections.find(s => s.id === "findings");
  assert.equal(findingsSec.available, true);
  assert.equal(findingsSec.count, 2);

  const contradictionsSec = sections.find(s => s.id === "contradictions");
  assert.equal(contradictionsSec.available, false);
});

test("formatConfidenceSummary formats confidence tiers accurately", () => {
  const high = formatConfidenceSummary("High", "Verifiable Primary Sources");
  assert.equal(high.level, "verified");
  assert.equal(high.text, "Confidence: High · Evidence Quality: Verifiable Primary Sources");

  const low = formatConfidenceSummary("Low", "Unverified");
  assert.equal(low.level, "contradiction");
});

test("formatCitations cleans raw evidence IDs into user friendly labels", () => {
  const citations = formatCitations(["evidence:source_001", "a1b2c3d4e5f6789012345678"]);
  assert.equal(citations.length, 2);
  assert.equal(citations[0].label, "Source source_001");
  assert.equal(citations[1].label, "Source #2");
});
