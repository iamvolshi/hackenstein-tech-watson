import { test } from "node:test";
import assert from "node:assert/strict";
import {
  TEMPUS_MONTHS,
  TEMPUS_QUARTER_ENDS,
  TEMPUS_YEAR_META_FILES,
  TEMPUS_MONTH_META_FILES,
  buildStorageKey,
  constructionDurationMs,
  currentYear,
  deriveMetaStatus,
  deriveMonthFolderState,
  deriveYearFolderState,
  emptyMonthStates,
  isTempusFolderState,
  monthIndexFromKey,
  monthKey,
  monthKeyFromDate,
  tempusConstructionSchedule
} from "../src/tempusLivingExplorerModel.js";

test("currentYear returns the running calendar year", () => {
  assert.equal(currentYear(), new Date().getFullYear());
  assert.equal(currentYear(new Date(2030, 5, 15)), 2030);
});

test("monthKey and monthLabel align with TEMPUS_MONTHS", () => {
  assert.equal(monthKey(2026, 0), "2026-01");
  assert.equal(monthKey(2026, 11), "2026-12");
  assert.equal(TEMPUS_MONTHS.length, 12);
  assert.equal(TEMPUS_MONTHS[0], "January");
  assert.equal(TEMPUS_MONTHS[11], "December");
});

test("TEMPUS_QUARTER_ENDS marks March, June, September", () => {
  assert.deepEqual(TEMPUS_QUARTER_ENDS, [2, 5, 8]);
});

test("placeholder metadata files are frontend-only placeholders", () => {
  assert.deepEqual(TEMPUS_YEAR_META_FILES, ["_year-summary.md", "_year-index.json", "_integrity.json"]);
  assert.deepEqual(TEMPUS_MONTH_META_FILES, ["_month-summary.md", "_month-index.json", "_status.json"]);
});

test("tempusConstructionSchedule starts with year, reveals all 12 months, then metadata and ready", () => {
  const schedule = tempusConstructionSchedule(2026);
  const types = schedule.map((step) => step.type);
  assert.equal(types[0], "year");
  assert.deepEqual(types.slice(1, 13), Array(12).fill("month"));
  assert.deepEqual(types.slice(-2), ["metadata", "ready"]);

  const monthSteps = schedule.filter((step) => step.type === "month");
  assert.equal(monthSteps.length, 12);
  assert.equal(monthSteps[0].index, 0);
  assert.equal(monthSteps[11].monthKey, "2026-12");

  const yearStep = schedule.find((step) => step.type === "year");
  assert.equal(yearStep.at, 0);
  assert.equal(yearStep.year, 2026);
});

test("construction schedule honors quarter pauses after March, June, September", () => {
  const schedule = tempusConstructionSchedule(2026, { monthStep: 200 });
  const monthSteps = schedule.filter((step) => step.type === "month");
  const gaps = [];
  for (let i = 1; i < monthSteps.length; i += 1) {
    gaps.push(monthSteps[i].at - monthSteps[i - 1].at);
  }
  // Between April and March (index 2 -> 3), July and June (5 -> 6), October and September (8 -> 9)
  assert.equal(gaps[2], 200 + 450);
  assert.equal(gaps[5], 200 + 450);
  assert.equal(gaps[8], 200 + 450);
  assert.equal(gaps[0], 200);
  assert.equal(gaps[1], 200);
});

test("construction completes within the 4-6 second window by default", () => {
  const schedule = tempusConstructionSchedule(new Date().getFullYear());
  const total = constructionDurationMs(schedule);
  assert.ok(total >= 4000, `expected >= 4000ms, got ${total}`);
  assert.ok(total <= 6000, `expected <= 6000ms, got ${total}`);
});

test("monthKeyFromDate derives month keys from dates and timestamps", () => {
  assert.equal(monthKeyFromDate(new Date(2026, 2, 5)), "2026-03");
  assert.equal(monthKeyFromDate({ toDate: () => new Date(2026, 11, 20) }), "2026-12");
  assert.equal(monthKeyFromDate(null), null);
  assert.equal(monthKeyFromDate("garbage"), null);
});

test("monthIndexFromKey maps month keys back to 0-based indices", () => {
  assert.equal(monthIndexFromKey("2026-01"), 0);
  assert.equal(monthIndexFromKey("2026-12"), 11);
  assert.equal(monthIndexFromKey("garbage"), -1);
});

test("deriveMonthFolderState maps evidence and job status to folder states", () => {
  assert.equal(deriveMonthFolderState(null, null), "empty");
  assert.equal(deriveMonthFolderState(null, "processing"), "processing");
  assert.equal(deriveMonthFolderState(null, "queued"), "processing");
  assert.equal(deriveMonthFolderState(null, "failed"), "warning");
  assert.equal(deriveMonthFolderState({ evidenceCount: 0 }, "complete"), "empty");
  assert.equal(deriveMonthFolderState({ evidenceCount: 3 }, "complete"), "populated");
  assert.equal(deriveMonthFolderState({ evidenceCount: 3, chronosSummary: true }, "complete"), "verified");
  assert.equal(deriveMonthFolderState({ evidenceCount: 3 }, null), "populated");
  assert.equal(deriveMonthFolderState({ evidenceCount: 3, chronosSummary: true, verified: true }, null), "verified");
});

test("deriveYearFolderState aggregates month states", () => {
  assert.equal(deriveYearFolderState([]), "empty");
  assert.equal(deriveYearFolderState(["empty", "empty"]), "empty");
  assert.equal(deriveYearFolderState(["empty", "populated"]), "populated");
  assert.equal(deriveYearFolderState(["empty", "verified"]), "verified");
  assert.equal(deriveYearFolderState(["empty", "processing"]), "processing");
});

test("deriveMetaStatus reflects PENDING/BUILDING/READY lifecycle", () => {
  assert.equal(deriveMetaStatus("empty"), "PENDING");
  assert.equal(deriveMetaStatus("processing"), "BUILDING");
  assert.equal(deriveMetaStatus("populated"), "BUILDING");
  assert.equal(deriveMetaStatus("verified"), "READY");
  assert.equal(deriveMetaStatus("warning"), "PENDING");
});

test("emptyMonthStates builds 12 empty months with keys and labels", () => {
  const months = emptyMonthStates(2026);
  assert.equal(months.length, 12);
  assert.equal(months[0].key, "2026-01");
  assert.equal(months[0].label, "January");
  assert.equal(months[11].key, "2026-12");
  for (const month of months) {
    assert.equal(month.state, "empty");
    assert.equal(month.count, 0);
    assert.equal(month.meta, "PENDING");
  }
});

test("isTempusFolderState validates data-state values", () => {
  assert.equal(isTempusFolderState("empty"), true);
  assert.equal(isTempusFolderState("processing"), true);
  assert.equal(isTempusFolderState("populated"), true);
  assert.equal(isTempusFolderState("verified"), true);
  assert.equal(isTempusFolderState("warning"), true);
  assert.equal(isTempusFolderState("bogus"), false);
});

test("buildStorageKey scopes replay flags per project and year", () => {
  assert.equal(buildStorageKey("proj-a", 2026), "sherlock.tempus.built.proj-a.2026");
});
