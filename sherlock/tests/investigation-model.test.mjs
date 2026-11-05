import test from "node:test";
import assert from "node:assert/strict";
import {
  boundedFindings,
  findingEvidenceIds,
  investigationPhase,
  readableConfidence
} from "../src/investigationModel.js";

test("drawer maps authoritative lifecycle without elapsed-time inference", () => {
  assert.equal(investigationPhase("ready_for_review"), "PLAN_REVIEW");
  assert.equal(investigationPhase("active"), "ACTIVE");
  assert.equal(investigationPhase("complete_with_warnings"), "COMPLETE_WITH_WARNINGS");
  assert.equal(investigationPhase("failed"), "FAILED");
  assert.equal(investigationPhase("cancelled"), "CANCELLED");
});

test("real assignment state can activate the drawer", () => {
  assert.equal(investigationPhase("approved", [{ status: "running" }]), "QUEUED");
  assert.equal(investigationPhase(null, [{ status: "dispatched" }]), "ACTIVE");
});

test("finding evidence resolves canonical artifact references and remains bounded", () => {
  const ids = findingEvidenceIds({
    artifactIds: ["a", "a"],
    assessments: [{ artifactId: "b" }],
    findings: [{ artifactIds: ["c"] }]
  });
  assert.deepEqual(ids, ["a", "c", "b"]);
  assert.deepEqual(findingEvidenceIds({ evidenceIds: ["ev-a"] }, { "ev-a": "canonical-a" }), ["canonical-a"]);
  assert.equal(findingEvidenceIds({ evidenceIds: ["legacy-evidence"] }).length, 0);
  assert.equal(boundedFindings(Array.from({ length: 80 }, (_, index) => index)).length, 50);
});

test("confidence and evidence quality remain separate presentation fields", () => {
  assert.equal(readableConfidence(0.8), "High");
  assert.equal(readableConfidence(0.5), "Moderate");
  assert.equal(readableConfidence(0.2), "Low");
  assert.equal(readableConfidence(undefined), "Not rated");
});
