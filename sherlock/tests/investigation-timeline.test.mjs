import { test } from "node:test";
import assert from "node:assert/strict";
import {
  toMillis,
  isMilestone,
  isGroupable,
  sortTimelineEvents,
  groupTimelineEvents,
  getNewestEventIndex,
  getCategoryMeta
} from "../src/investigationTimelineModel.js";

test("toMillis converts Firestore Timestamps, ISO strings, dates, numbers, and handles malformed input", () => {
  assert.equal(toMillis(1700000000000), 1700000000000);
  assert.equal(toMillis({ toMillis: () => 1600000000000 }), 1600000000000);
  assert.equal(toMillis({ toDate: () => new Date(1500000000000) }), 1500000000000);
  assert.equal(toMillis("2026-07-21T00:00:00.000Z"), new Date("2026-07-21T00:00:00.000Z").getTime());
  assert.equal(toMillis(null), 0);
  assert.equal(toMillis(undefined), 0);
  assert.equal(toMillis("invalid-date-string"), 0);
});

test("isMilestone accurately identifies milestone events and excludes routine events", () => {
  assert.equal(isMilestone({ title: "Investigation started", category: "lifecycle" }), true);
  assert.equal(isMilestone({ title: "Phase: Completed", category: "lifecycle" }), true);
  assert.equal(isMilestone({ category: "reports", status: "complete" }), true);
  assert.equal(isMilestone({ title: "Report updated", category: "reports" }), true);
  assert.equal(isMilestone({ status: "failed", title: "Specialist failed" }), true);

  // Routine events
  assert.equal(isMilestone({ title: "Evidence selected", category: "evidence", status: "selected" }), false);
  assert.equal(isMilestone({ title: "LLM request", category: "llm", status: "sent" }), false);
});

test("isGroupable correctly excludes milestones, errors, warnings, phase transitions, and trust events", () => {
  assert.equal(isGroupable({ title: "Evidence selected", category: "evidence", status: "selected" }), true);
  assert.equal(isGroupable({ title: "Question answered", category: "questions", status: "answered" }), true);

  // Exclusions
  assert.equal(isGroupable({ title: "Investigation started", category: "lifecycle" }), false);
  assert.equal(isGroupable({ title: "LLM request failed", category: "errors", status: "failed" }), false);
  assert.equal(isGroupable({ title: "Warning event", category: "evidence", status: "warning" }), false);
  assert.equal(isGroupable({ title: "Phase: Synthesizing", category: "lifecycle" }), false);
  assert.equal(isGroupable({ title: "Specialist assigned", category: "specialists", status: "assigned" }), false);
  assert.equal(isGroupable({ title: "Trust score updated", category: "trust" }), false);
});

test("sortTimelineEvents handles newest and oldest sort order", () => {
  const events = [
    { id: 1, timestamp: 100 },
    { id: 2, timestamp: 300 },
    { id: 3, timestamp: 200 }
  ];

  const newest = sortTimelineEvents(events, "newest");
  assert.deepEqual(newest.map(e => e.id), [2, 3, 1]);

  const oldest = sortTimelineEvents(events, "oldest");
  assert.deepEqual(oldest.map(e => e.id), [1, 3, 2]);
});

test("groupTimelineEvents merges consecutive similar events within 2 minutes and preserves exclusions", () => {
  const events = [
    { title: "Evidence selected", category: "evidence", timestamp: 1000 },
    { title: "Evidence selected", category: "evidence", timestamp: 5000 },
    { title: "Evidence selected", category: "evidence", timestamp: 10000 },
    { title: "Investigation started", category: "lifecycle", timestamp: 12000 }, // milestone
    { title: "Evidence selected", category: "evidence", timestamp: 15000 }
  ];

  const grouped = groupTimelineEvents(events, 120000);

  // Expected: 1 group of 3 evidence events, 1 milestone event, 1 single evidence event
  assert.equal(grouped.length, 3);
  assert.equal(grouped[0].isGroup, true);
  assert.equal(grouped[0].events.length, 3);
  assert.equal(grouped[1].title, "Investigation started");
  assert.equal(grouped[2].title, "Evidence selected");
  assert.equal(grouped[2].isGroup, undefined);
});

test("getNewestEventIndex locates newest event in newest and oldest sorted arrays", () => {
  const newestFirst = [{ id: "newest" }, { id: "middle" }, { id: "oldest" }];
  const oldestFirst = [{ id: "oldest" }, { id: "middle" }, { id: "newest" }];

  assert.equal(getNewestEventIndex(newestFirst, "newest"), 0);
  assert.equal(getNewestEventIndex(oldestFirst, "oldest"), 2);
  assert.equal(getNewestEventIndex([]), -1);
});

test("getCategoryMeta returns proper icons, labels, and variants", () => {
  const meta = getCategoryMeta("findings");
  assert.equal(meta.label, "Findings");
  assert.equal(meta.variant, "verified");
  assert.ok(meta.icon.includes("fa-magnifying-glass"));
});
