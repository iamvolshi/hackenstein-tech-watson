import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import {
  confidenceLabel,
  dayIndicators,
  displaySections,
  isCanonicalSummary,
  monthCalendarCells,
  monthKey,
  orderedSummaries,
  summaryChildren,
  summaryEvidence
} from "../src/tempusExplorerModel.js";

test("only canonical CHRONOS hierarchy documents are exposed", () => {
  assert.equal(isCanonicalSummary({ chronosSummary: true, tier: "year" }), true);
  assert.equal(isCanonicalSummary({ chronosSummary: false, tier: "year" }), false);
  assert.equal(isCanonicalSummary({ chronosSummary: true, tier: "hour" }), false);
});

test("month calendar creates a familiar six-week Sunday-first grid", () => {
  const cells = monthCalendarCells(2026, 6);
  assert.equal(cells.length, 42);
  assert.equal(cells[0].dateKey, "2026-06-28");
  assert.equal(cells[3].dateKey, "2026-07-01");
  assert.equal(cells[41].dateKey, "2026-08-08");
  assert.equal(monthKey(new Date(2026, 6, 21)), "2026-07");
});

test("day indicators expose only counts already stored by TEMPUS", () => {
  assert.deepEqual(dayIndicators({
    evidenceCount: 14,
    conversationCount: 2,
    sections: { decisionsMade: ["a", "b"], milestones: ["done"], openQuestions: ["ignored"] }
  }), ["14 Evidence", "2 Conversations", "2 Decisions", "1 Milestone"]);
  assert.deepEqual(dayIndicators({ sections: {} }), []);
});

test("existing hierarchy relationships are deduplicated without invention", () => {
  assert.deepEqual(summaryChildren({ tier: "month", childSummaryIds: ["week_1", "week_1", "week_2"] }), ["week_1", "week_2"]);
  assert.deepEqual(summaryChildren({ tier: "day", childSummaryIds: ["invalid"] }), []);
  assert.deepEqual(summaryEvidence({ tier: "day", derivedFrom: { evidenceIds: ["a", "a", "b"] } }), ["a", "b"]);
});

test("summaries are ordered newest first", () => {
  assert.deepEqual(orderedSummaries([
    { summaryId: "old", periodStart: "2025-01-01" },
    { summaryId: "new", periodStart: "2026-01-01" }
  ]).map((item) => item.summaryId), ["new", "old"]);
});

test("stored section names and values are presented without generated content", () => {
  assert.deepEqual(displaySections({ sections: { decisionsMade: ["Approved"], empty: [], scalar: "ignored" } }), [
    { key: "decisionsMade", label: "Decisions Made", values: ["Approved"] }
  ]);
  assert.equal(confidenceLabel(0.87), "87%");
  assert.equal(confidenceLabel(undefined), "Not recorded");
});

test("explorer is wired as a read-only lazy TEMPUS consumer", async () => {
  const [controller, app, html] = await Promise.all([
    readFile(new URL("../src/tempusExplorer.js", import.meta.url), "utf8"),
    readFile(new URL("../src/app.js", import.meta.url), "utf8"),
    readFile(new URL("../src/index.html", import.meta.url), "utf8")
  ]);
  assert.match(controller, /"temporalSummaries"/);
  assert.match(controller, /where\("tier", "==", "year"\)/);
  assert.match(controller, /getDoc\(doc\(base\(\), id\)\)/);
  assert.doesNotMatch(controller, /\b(addDoc|setDoc|updateDoc|deleteDoc|writeBatch)\b/);
  assert.match(app, /createTempusLivingExplorer/);
  assert.match(controller, /month_\$\{key\}/);
  assert.match(controller, /Previous month/);
});
