import { test } from "node:test";
import assert from "node:assert/strict";
import {
  formatRelativeTime,
  getCaseStatusPresentation,
  getPrimaryAction,
  getActiveSpecialistPresentation,
  getLatestMeaningfulActivity,
  sortCases,
  filterCases
} from "../src/workspacePresentationModel.js";

test("formatRelativeTime formats timestamps into human readable strings", () => {
  const now = 1700000000000;
  assert.equal(formatRelativeTime(now - 5000, now), "just now");
  assert.equal(formatRelativeTime(now - 30000, now), "30s ago");
  assert.equal(formatRelativeTime(now - 120000, now), "2m ago");
  assert.equal(formatRelativeTime(now - 7200000, now), "2h ago");
  assert.equal(formatRelativeTime(now - 172800000, now), "2d ago");
  assert.equal(formatRelativeTime(null, now), "—");
});

test("getCaseStatusPresentation maps active, terminal, warning, failed, and missing states correctly", () => {
  assert.equal(getCaseStatusPresentation({ status: "failed" }).key, "FAILED");
  assert.equal(getCaseStatusPresentation({ progressivePhase: "failed" }).isError, true);

  assert.equal(getCaseStatusPresentation({ status: "cancelled" }).key, "CANCELLED");

  assert.equal(getCaseStatusPresentation({ status: "complete", hasWarnings: true }).key, "COMPLETE_WITH_WARNINGS");
  assert.equal(getCaseStatusPresentation({ status: "complete" }).key, "COMPLETE");

  assert.equal(getCaseStatusPresentation({ progressivePhase: "synthesizing" }).label, "Synthesising findings");
  assert.equal(getCaseStatusPresentation({ status: "active" }).variant, "active");

  assert.equal(getCaseStatusPresentation(null).key, "NOT_STARTED");
});

test("getPrimaryAction selects state-aware action buttons and routes", () => {
  const failedAction = getPrimaryAction({ status: "failed" });
  assert.equal(failedAction.label, "Inspect Failure");
  assert.equal(failedAction.targetView, "view-study");

  const reportAction = getPrimaryAction({ status: "complete", hasReport: true });
  assert.equal(reportAction.label, "View Report");
  assert.equal(reportAction.targetView, "view-reports");

  const findingsAction = getPrimaryAction({ status: "complete" });
  assert.equal(findingsAction.label, "Review Findings");

  const liveAction = getPrimaryAction({ status: "active" });
  assert.equal(liveAction.label, "View Live Investigation");

  const defaultAction = getPrimaryAction({});
  assert.equal(defaultAction.label, "Open Case");
});

test("getActiveSpecialistPresentation returns canonical specialist identity and task", () => {
  const spec = getActiveSpecialistPresentation({ currentSpecialist: "smith", currentQuestion: "Analyzing files" });
  assert.equal(spec.identity.displayName, "Lestrade");
  assert.equal(spec.task, "Analyzing files");
});

test("getLatestMeaningfulActivity extracts high-priority events, milestones, or failure notices", () => {
  const failedActivity = getLatestMeaningfulActivity({ status: "failed", failureReason: "Network timeout" });
  assert.equal(failedActivity.title, "Investigation Halted");
  assert.equal(failedActivity.variant, "contradiction");

  const events = [
    { title: "Report updated", category: "reports", status: "complete" },
    { title: "Routine check", category: "llm" }
  ];
  const milestoneActivity = getLatestMeaningfulActivity({}, events);
  assert.equal(milestoneActivity.title, "Report updated");
  assert.equal(milestoneActivity.isMilestone, true);
});

test("sortCases and filterCases sort and filter lists deterministically", () => {
  const cases = [
    { id: "1", title: "Alpha", updatedAt: 100, status: "complete" },
    { id: "2", title: "Beta", updatedAt: 300, status: "active" },
    { id: "3", title: "Gamma", updatedAt: 200, status: "failed" }
  ];

  const sortedRecent = sortCases(cases, "recent");
  assert.deepEqual(sortedRecent.map(c => c.id), ["2", "3", "1"]);

  const sortedName = sortCases(cases, "name");
  assert.deepEqual(sortedName.map(c => c.title), ["Alpha", "Beta", "Gamma"]);

  const filtered = filterCases(cases, { search: "alpha" });
  assert.equal(filtered.length, 1);
  assert.equal(filtered[0].title, "Alpha");
});
