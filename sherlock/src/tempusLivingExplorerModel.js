export const TEMPUS_MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December"
];

export const TEMPUS_QUARTER_ENDS = [2, 5, 8];

export const TEMPUS_YEAR_META_FILES = ["_year-summary.md", "_year-index.json", "_integrity.json"];

export const TEMPUS_MONTH_META_FILES = ["_month-summary.md", "_month-index.json", "_status.json"];

const FOLDER_STATES = ["empty", "processing", "populated", "verified", "warning"];

export function isTempusFolderState(value) {
  return FOLDER_STATES.includes(value);
}

export function currentYear(date = new Date()) {
  return date.getFullYear();
}

export function monthLabel(index) {
  return TEMPUS_MONTHS[index] || String(index + 1);
}

export function monthKey(year, index) {
  return `${year}-${String(index + 1).padStart(2, "0")}`;
}

export function yearIndexKey(year) {
  return `year_${year}`;
}

/**
 * Pure construction timeline for the current calendar year.
 * Returns absolute (ms) steps:
 *  - { type: "year", at }        year folder revealed
 *  - { type: "month", index, at }  month folder revealed
 *  - { type: "metadata", at }      placeholder metadata revealed
 *  - { type: "ready", at }         TEMPUS READY FOR INGESTION
 *
 * Year appears immediately; a 400-600ms pause follows; months reveal every
 * 180-300ms with a longer pause after each quarter (Mar/Jun/Sep); metadata
 * lands after the folders. Defaults land in the 4-6s window.
 */
export function tempusConstructionSchedule(year, opts = {}) {
  const postYearPause = opts.postYearPause ?? 500;
  const monthStep = opts.monthStep ?? 240;
  const quarterExtra = opts.quarterExtra ?? 450;
  const metaPause = opts.metaPause ?? 400;
  const readyDelay = opts.readyDelay ?? 200;

  const steps = [];
  let at = 0;
  steps.push({ type: "year", at, year });
  at += postYearPause;
  for (let index = 0; index < 12; index += 1) {
    steps.push({ type: "month", index, monthKey: monthKey(year, index), at });
    at += monthStep;
    if (TEMPUS_QUARTER_ENDS.includes(index)) at += quarterExtra;
  }
  at += metaPause;
  steps.push({ type: "metadata", at });
  at += readyDelay;
  steps.push({ type: "ready", at });
  return steps;
}

export function constructionDurationMs(schedule = []) {
  if (!schedule.length) return 0;
  return schedule[schedule.length - 1].at;
}

export function deriveMonthFolderState(summary, jobStatus) {
  const status = String(jobStatus || "").toLowerCase();
  if (status === "failed" || status === "error") return "warning";
  if (status === "queued" || status === "processing" || status === "running") return "processing";
  const evidenceCount = Number(summary?.evidenceCount || 0);
  if (evidenceCount > 0) {
    const verified = summary?.chronosSummary === true
      && (status === "complete" || summary?.verified === true || summary?.status === "verified");
    return verified ? "verified" : "populated";
  }
  return "empty";
}

export function deriveYearFolderState(monthStates) {
  if (!Array.isArray(monthStates) || !monthStates.length) return "empty";
  if (monthStates.includes("processing")) return "processing";
  if (monthStates.includes("verified")) return "verified";
  if (monthStates.includes("populated")) return "populated";
  if (monthStates.includes("warning")) return "warning";
  return "empty";
}

export function deriveMetaStatus(state) {
  if (state === "processing") return "BUILDING";
  if (state === "populated") return "BUILDING";
  if (state === "verified") return "READY";
  if (state === "warning") return "PENDING";
  return "PENDING";
}

export function emptyMonthStates(year) {
  return TEMPUS_MONTHS.map((_, index) => ({
    key: monthKey(year, index),
    label: monthLabel(index),
    state: "empty",
    count: 0,
    meta: "PENDING"
  }));
}

export function buildStorageKey(projectId, year) {
  return `sherlock.tempus.built.${projectId}.${year}`;
}

export function monthKeyFromDate(value) {
  if (value === null || value === undefined) return null;
  const date = typeof value?.toDate === "function" ? value.toDate() : new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return monthKey(date.getFullYear(), date.getMonth());
}

export function monthIndexFromKey(key) {
  const match = /^(\d{4})-(\d{2})$/.exec(String(key || ""));
  if (!match) return -1;
  return Number(match[2]) - 1;
}
