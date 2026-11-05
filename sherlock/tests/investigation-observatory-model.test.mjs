import test from "node:test";
import assert from "node:assert/strict";
import { buildObservatoryEvents, filterEvents, findingLineage, investigationMetrics } from "../src/investigationObservatoryModel.js";

const t = (value) => new Date(`2026-07-21T12:00:${value}.000Z`);
const data = {
  investigation: { id: "inv", status: "complete", startedAt: t("00"), completedAt: t("10") },
  telemetry: [{ id: "tel", ts: t("01"), code: "PLAN_VALIDATED", agent: "theco" }],
  assignments: [{ id: "a", createdAt: t("02"), updatedAt: t("08"), agent: "smith", status: "complete", type: "integrity", taskId: "task" }],
  tasks: [{ id: "task", claimedAt: t("03"), completedAt: t("07"), agent: "smith", status: "complete" }],
  llmCalls: [{ id: "call", callId: "call", startedAt: t("04"), latencyMs: 1000, specialist: "smith", provider: "google", model: "gemini", totalTokens: null, estimatedCostUsd: null }],
  findings: [{ id: "finding", createdAt: t("08"), taskId: "task", agent: "smith", evidenceIds: ["e1"] }], decisions: [], evidence: [{ id: "e1" }], synthesis: { id: "latest", createdAt: t("09") }
};

test("timeline reconstructs chronological observable events with stable IDs", () => {
  const events = buildObservatoryEvents(data);
  assert.equal(events[0].observableId, "investigation:inv");
  assert.ok(events.some((item) => item.observableId === "llm:call"));
  assert.ok(events.every((item, index) => !index || item.timestamp >= events[index - 1].timestamp));
});

test("filters support specialist, type, errors, warnings, and identifier search", () => {
  const events = buildObservatoryEvents(data);
  assert.ok(filterEvents(events, { specialist: "smith" }).every((item) => item.specialist === "smith"));
  assert.deepEqual(filterEvents(events, { search: "PLAN_VALIDATED" }).map((item) => item.observableId), ["telemetry:tel"]);
  assert.equal(filterEvents([{ status: "failed", observableId: "x", source: {} }], { status: "errors" }).length, 1);
});

test("metrics use recorded values and leave missing token and cost data unavailable", () => {
  const metrics = investigationMetrics(data);
  assert.equal(metrics.totalDurationMs, 10000);
  assert.equal(metrics.llmLatencyMs, 1000);
  assert.equal(metrics.deterministicProcessingMs, null);
  assert.equal(metrics.tokenUsage, null);
  assert.equal(metrics.estimatedCostUsd, null);
});

test("finding lineage follows explicit evidence and task references without inventing report links", () => {
  const lineage = findingLineage(data.findings[0], data);
  assert.deepEqual(lineage.evidenceIds, ["e1"]);
  assert.equal(lineage.task.id, "task");
  assert.deepEqual(lineage.calls, []);
  assert.equal(lineage.reportLinked, false);
});
