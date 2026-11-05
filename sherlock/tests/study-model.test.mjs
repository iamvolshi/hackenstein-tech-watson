import test from "node:test";
import assert from "node:assert/strict";
import { buildStudyEvents, filterStudyEvents, humanPurpose } from "../src/studyModel.js";

const at = (second) => new Date(`2026-07-21T12:00:${second}.000Z`);
const data = {
  investigation: { id: "inv", createdAt: at("00"), completedAt: at("09"), status: "complete" },
  plans: [{ id: "plan", createdAt: at("01"), question: "Did these messages refer to the same person?", status: "approved" }],
  evidence: [{ id: "e1", createdAt: at("02"), artifactId: "a1" }],
  assignments: [{ id: "a", taskId: "task", createdAt: at("03"), updatedAt: at("07"), agent: "smith", type: "integrity_scan", status: "complete", evidenceIds: ["e1"] }],
  tasks: [{ id: "task", claimedAt: at("03"), completedAt: at("07"), evidenceIds: ["e1"] }],
  llmCalls: [{ id: "call", callId: "call", startedAt: at("04"), completedAt: at("05"), specialist: "sherlock", purpose: "investigation_synthesis", status: "complete", provider: "google", model: "gemini", totalTokens: 20 }],
  findings: [{ id: "f", createdAt: at("06"), agent: "smith", summary: "The dates are consistent.", evidenceIds: ["e1"] }],
  decisions: [], telemetry: [], synthesis: { id: "latest", createdAt: at("08"), summary: "The evidence supports the timeline." }
};

test("Study translates records into a human-first live investigation sequence", () => {
  const events = buildStudyEvents(data);
  assert.ok(events.some((item) => item.title === "Question" && item.message.includes("same person")));
  assert.ok(events.some((item) => item.title === "Evidence selected"));
  assert.ok(events.some((item) => item.title === "LLM request"));
  assert.ok(events.some((item) => item.title === "LLM response received"));
  assert.ok(events.some((item) => item.title === "Report updated"));
  assert.equal(events.at(-1).title, "Investigation completed");
});

test("technical identifiers remain metadata rather than primary event content", () => {
  const finding = buildStudyEvents(data).find((item) => item.title === "Finding");
  assert.equal(finding.message, "The dates are consistent.");
  assert.deepEqual(finding.technical.evidenceIds, ["e1"]);
});

test("filters and search cover event families and technical metadata", () => {
  const events = buildStudyEvents(data);
  assert.ok(filterStudyEvents(events, { category: "llm" }).every((item) => item.category === "llm"));
  assert.ok(filterStudyEvents(events, { search: "gemini" }).some((item) => item.title.includes("LLM")));
  assert.ok(filterStudyEvents(events, { search: "e1" }).length > 0);
});

test("specialist work is described by purpose rather than implementation", () => {
  assert.equal(humanPurpose("timeline_anchor_search"), "Looking for dates that establish the order of events.");
});
