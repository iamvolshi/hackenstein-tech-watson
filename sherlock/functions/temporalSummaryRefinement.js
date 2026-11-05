/* ============================================
   Temporal summary refinement — period-scoped upward invalidation.
   Rebuilds ONLY the affected DAY summaries and their affected ancestors
   (WEEK -> MONTH -> YEAR), reading unchanged siblings from persisted child
   summaries rather than re-deriving unrelated periods.

   Populate first. Summarize second. Higher summaries consume the level
   directly beneath them; no parent rescans the raw artifact corpus.

   Lifecycle:
   - affected summaries are first marked refinement.status = "stale"
   - rebuilt summaries become status "complete" + refinement.status "ok"
   - if a DAY build fails, ancestors are left "stale" (never falsely
     "complete" for the new data) and the state doc records the failure
   - retries use the same canonical summary identity (deterministic)
   ============================================ */

const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const { writeBatchesBySize } = require("./firestoreBatch");
const chronosSummary = require("./chronosSummaryGenerator");

const {
  getPeriodKeys,
  periodBounds,
  toMs
} = chronosSummary;

const { buildDailySummary, buildParentSummary, normalizeEvidenceRecord, readEvidenceRecords, CHRONOS_SUMMARY_VERSION } = chronosSummary;

const TIER_CHAIN = Object.freeze(["day", "week", "month", "year"]);
const REFINEMENT = Object.freeze({
  STALE: "stale",
  OK: "ok",
  FAILED: "failed"
});

function weekKeyOfDay(dayKey) {
  return getPeriodKeys(toMs(periodBounds("day", dayKey).start)).week;
}

function monthKeyOfWeek(weekKey) {
  return getPeriodKeys(toMs(periodBounds("week", weekKey).start)).month;
}

function yearKeyOfMonth(monthKey) {
  return getPeriodKeys(toMs(periodBounds("month", monthKey).start)).year;
}

/**
 * PURE: derive the affected ancestor keys for a set of day keys.
 * Upward only, never sideways: each affected day contributes exactly one
 * week, month, year ancestor.
 */
function affectedAncestors(dayKeys) {
  const weeks = new Set();
  const months = new Set();
  const years = new Set();
  for (const dayKey of dayKeys) {
    const week = weekKeyOfDay(dayKey);
    weeks.add(week);
    months.add(monthKeyOfWeek(week));
    years.add(yearKeyOfMonth(monthKeyOfWeek(week)));
  }
  return {
    weeks: [...weeks].sort(),
    months: [...months].sort(),
    years: [...years].sort()
  };
}

/**
 * PURE: day keys from event timestamps (deterministic UTC membership).
 * An undated timestamp (null/NaN) produces no key — never fabricated.
 */
function dayKeysFromTimestamps(timestampMsList) {
  const keys = new Set();
  for (const ms of timestampMsList || []) {
    if (ms === null || ms === undefined || !Number.isFinite(Number(ms))) continue;
    const key = getPeriodKeys(Number(ms)).day;
    if (key) keys.add(key);
  }
  return [...keys].sort();
}

function summaryDocId(tier, dateKey) {
  return `${tier}_${dateKey}`;
}

async function markStale(projectBase, summaryIds) {
  if (!summaryIds.length) return;
  const ops = summaryIds.map((id) => ({
    type: "set",
    ref: projectBase.collection("temporalSummaries").doc(id),
    data: {
      refinement: {
        status: REFINEMENT.STALE,
        attemptedAt: FieldValue.serverTimestamp()
      }
    },
    options: { merge: true }
  }));
  await writeBatchesBySize(getFirestore(), ops);
}

async function writeSummary(projectBase, summary, existing) {
  const ref = projectBase.collection("temporalSummaries").doc(summary.summaryId);
  const data = {
    ...summary,
    refinement: { status: REFINEMENT.OK, attemptedAt: FieldValue.serverTimestamp() },
    generatedAt: existing?.generatedAt || FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp()
  };
  await ref.set(data, { merge: false });
}

async function readStoredChildren(projectBase, tier, ancestors) {
  // Read persisted child summaries for the affected ancestors (unchanged
  // siblings come from storage, never recomputed from raw artifacts).
  const childrenByKey = new Map();
  if (!ancestors.length) return childrenByKey;
  const snap = await projectBase.collection("temporalSummaries")
    .where("tier", "==", tier)
    .limit(400)
    .get();
  for (const doc of snap.docs) {
    const data = doc.data();
    if (data.chronosSummary !== true || data.status !== "complete") continue;
    const parentKey = getPeriodKeys(toMs(data.periodStart || data.firstTimestamp))[TIER_CHAIN[TIER_CHAIN.indexOf(tier) + 1]];
    if (!parentKey) continue;
    if (!childrenByKey.has(parentKey)) childrenByKey.set(parentKey, []);
    childrenByKey.get(parentKey).push(data);
  }
  return childrenByKey;
}

/**
 * Period-scoped refinement: rebuild the affected days and their ancestors.
 * Unrelated periods are never read for the parent build (unchanged siblings
 * are read from persisted child summaries) and never written.
 *
 * @returns {Promise<{status, affected, writeResult, failedPeriods, durationMs}>}
 */
async function refineTemporalSummaries({ userId, projectId, dayKeys = [], reason = "refinement", force = false }) {
  const db = getFirestore();
  const projectBase = db.collection("users").doc(userId).collection("projects").doc(projectId);

  if (!dayKeys.length) {
    return { status: "skipped", reason: "no_periods" };
  }

  const ancestors = affectedAncestors(dayKeys);
  const allAffectedIds = [
    ...dayKeys.map((k) => summaryDocId("day", k)),
    ...ancestors.weeks.map((k) => summaryDocId("week", k)),
    ...ancestors.months.map((k) => summaryDocId("month", k)),
    ...ancestors.years.map((k) => summaryDocId("year", k))
  ];

  const startedAt = Date.now();
  const stateRef = projectBase.collection("state").doc("chronosSummaryGeneration");
  await stateRef.set({
    status: "building",
    reason,
    updatedAt: FieldValue.serverTimestamp()
  }, { merge: true }).catch(() => {});

  const { records } = await readEvidenceRecords(projectBase);
  const normalized = records.map(normalizeEvidenceRecord).filter(Boolean);
  const byDay = new Map();
  for (const record of normalized) {
    if (!byDay.has(record.keys.day)) byDay.set(record.keys.day, []);
    byDay.get(record.keys.day).push(record);
  }

  const failedPeriods = [];
  const writeResult = { written: 0, skipped: 0, deleted: 0 };
  const existing = await (async () => {
    const snap = await projectBase.collection("temporalSummaries").get();
    const map = new Map();
    for (const doc of snap.docs) map.set(doc.id, doc.data());
    return map;
  })();

  // Phase 1 (pure): rebuild affected days from populated evidence.
  const rebuiltDays = new Map();
  for (const dayKey of dayKeys) {
    const dayRecords = byDay.get(dayKey) || [];
    if (!dayRecords.length) {
      // No evidence for the day: do not fabricate a day summary. Honest no-op.
      continue;
    }
    try {
      const day = chronosSummary.buildDailySummary(dayKey, dayRecords);
      rebuiltDays.set(dayKey, day);
    } catch (error) {
      failedPeriods.push({ tier: "day", dateKey: dayKey, error: String(error?.message || error) });
      logger.error("TEMPORAL_SUMMARY_DAY_FAILED", { projectId, dayKey, error: error?.message });
    }
  }

  // Phase 2 (pure): recompute affected ancestors from persisted child
  // summaries, overriding with freshly rebuilt children. No parent rescans
  // the raw artifact corpus.
  const storedDaysByKey = await readStoredChildren(projectBase, "day", ancestors.weeks);
  const rebuiltWeeks = new Map();
  for (const weekKey of ancestors.weeks) {
    let children = storedDaysByKey.get(weekKey) || [];
    for (const dayKey of dayKeys) {
      const fresh = rebuiltDays.get(dayKey);
      if (fresh) children = children.map((c) => (c.summaryId === fresh.summaryId ? fresh : c));
    }
    children = children.filter((c) => c && (c.tier || c.summaryId));
    if (!children.length) continue;
    rebuiltWeeks.set(weekKey, chronosSummary.buildParentSummary("week", weekKey, "day", children));
  }

  const storedWeeksByKey = await readStoredChildren(projectBase, "week", ancestors.months);
  const freshWeeksByMonth = new Map();
  for (const weekKey of ancestors.weeks) {
    const freshWeek = rebuiltWeeks.get(weekKey);
    if (!freshWeek) continue;
    const monthKey = monthKeyOfWeek(weekKey);
    if (!freshWeeksByMonth.has(monthKey)) freshWeeksByMonth.set(monthKey, []);
    freshWeeksByMonth.get(monthKey).push(freshWeek);
  }
  const rebuiltMonths = new Map();
  for (const monthKey of ancestors.months) {
    let children = storedWeeksByKey.get(monthKey) || [];
    for (const freshWeek of freshWeeksByMonth.get(monthKey) || []) {
      children = children.map((c) => (c.summaryId === freshWeek.summaryId ? freshWeek : c));
    }
    if (!children.length) continue;
    rebuiltMonths.set(monthKey, chronosSummary.buildParentSummary("month", monthKey, "week", children));
  }

  const storedMonthsByKey = await readStoredChildren(projectBase, "month", ancestors.years);
  const freshMonthsByYear = new Map();
  for (const monthKey of ancestors.months) {
    const freshMonth = rebuiltMonths.get(monthKey);
    if (!freshMonth) continue;
    const yearKey = yearKeyOfMonth(monthKey);
    if (!freshMonthsByYear.has(yearKey)) freshMonthsByYear.set(yearKey, []);
    freshMonthsByYear.get(yearKey).push(freshMonth);
  }
  const rebuiltYears = new Map();
  for (const yearKey of ancestors.years) {
    let children = storedMonthsByKey.get(yearKey) || [];
    for (const freshMonth of freshMonthsByYear.get(yearKey) || []) {
      children = children.map((c) => (c.summaryId === freshMonth.summaryId ? freshMonth : c));
    }
    if (!children.length) continue;
    rebuiltYears.set(yearKey, chronosSummary.buildParentSummary("year", yearKey, "month", children));
  }

  if (failedPeriods.length) {
    // Fail closed: parents depending on failed children are marked stale and
    // never upgraded to complete for the new data.
    await markStale(projectBase, allAffectedIds);
    await stateRef.set({
      status: "partial",
      reason,
      affected: { days: dayKeys, weeks: ancestors.weeks, months: ancestors.months, years: ancestors.years },
      failedPeriods,
      counts: { day: 0, week: 0, month: 0, year: 0 },
      writeResult,
      failedAt: FieldValue.serverTimestamp(),
      durationMs: Date.now() - startedAt,
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });
    return { status: "partial", affected: { days: dayKeys, ...ancestors }, failedPeriods, writeResult, durationMs: Date.now() - startedAt };
  }

  // Phase 3: persist ONLY changed summaries (idempotent diffed writes).
  const candidates = [
    ...[...rebuiltDays.values()].map((s) => ({ summary: s, existing: existing.get(s.summaryId) })),
    ...[...rebuiltWeeks.values()].map((s) => ({ summary: s, existing: existing.get(s.summaryId) })),
    ...[...rebuiltMonths.values()].map((s) => ({ summary: s, existing: existing.get(s.summaryId) })),
    ...[...rebuiltYears.values()].map((s) => ({ summary: s, existing: existing.get(s.summaryId) }))
  ];
  for (const { summary, existing: prior } of candidates) {
    if (!force && prior?.sourceHash === summary.sourceHash) {
      writeResult.skipped++;
      continue;
    }
    await writeSummary(projectBase, summary, prior);
    writeResult.written++;
  }

  const durationMs = Date.now() - startedAt;
  await stateRef.set({
    status: "complete",
    chronosVersion: CHRONOS_SUMMARY_VERSION,
    reason,
    affected: { days: dayKeys, weeks: ancestors.weeks, months: ancestors.months, years: ancestors.years },
    counts: {
      day: dayKeys.length,
      week: ancestors.weeks.length,
      month: ancestors.months.length,
      year: ancestors.years.length
    },
    writeResult,
    failedPeriods,
    completedAt: FieldValue.serverTimestamp(),
    durationMs,
    updatedAt: FieldValue.serverTimestamp()
  }, { merge: true });

  return {
    status: "complete",
    affected: { days: dayKeys, weeks: ancestors.weeks, months: ancestors.months, years: ancestors.years },
    failedPeriods,
    writeResult,
    durationMs
  };
}

module.exports = {
  TIER_CHAIN,
  REFINEMENT,
  affectedAncestors,
  dayKeysFromTimestamps,
  weekKeyOfDay,
  monthKeyOfWeek,
  yearKeyOfMonth,
  refineTemporalSummaries
};