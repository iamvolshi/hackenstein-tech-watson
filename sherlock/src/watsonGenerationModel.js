/* ============================================
   WATSON generation progress model (pure).
   Maps generation status to readable stages and
   computes elapsed / last-update / staleness for
   the WATSON report panel and wait modal.
   ============================================ */

export const WATSON_STAGE_LABELS = Object.freeze({
  requested: "REQUESTED",
  queued: "QUEUED",
  generating: "BUILDING REPORT",
  writing_export: "WRITING EXPORT",
  complete: "READY",
  completed: "READY",
  failed: "FAILED",
  none: "NOT ACTIVATED"
});

export const WATSON_ACTIVE_STATUSES = Object.freeze([
  "requested", "queued", "generating", "writing_export"
]);

export const WATSON_STALE_AFTER_MS = 5 * 60 * 1000;

function toMillis(value) {
  if (!value) return 0;
  if (typeof value === "number") return value;
  if (typeof value.toMillis === "function") return value.toMillis();
  if (typeof value.getTime === "function") return value.getTime();
  const parsed = Date.parse(String(value));
  return Number.isFinite(parsed) ? parsed : 0;
}

export function watsonStageLabel(status) {
  const key = String(status || "").toLowerCase();
  return WATSON_STAGE_LABELS[key] || (key ? key.toUpperCase() : "NOT ACTIVATED");
}

export function watsonActiveStatus(status) {
  return WATSON_ACTIVE_STATUSES.includes(String(status || "").toLowerCase());
}

export function watsonElapsedLabel(startedAt, now = Date.now()) {
  const start = toMillis(startedAt);
  if (!start) return "00:00";
  const seconds = Math.max(0, Math.floor((now - start) / 1000));
  const mm = String(Math.floor(seconds / 60)).padStart(2, "0");
  const ss = String(seconds % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}

export function watsonLastUpdateLabel(updatedAt, now = Date.now()) {
  const updated = toMillis(updatedAt);
  if (!updated) return "unknown";
  const minutes = Math.max(0, Math.floor((now - updated) / 60000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? "" : "s"} ago`;
  const hours = Math.floor(minutes / 60);
  return `${hours} hour${hours === 1 ? "" : "s"} ago`;
}

export function watsonIsStale(updatedAt, now = Date.now(), thresholdMs = WATSON_STALE_AFTER_MS) {
  const updated = toMillis(updatedAt);
  if (!updated) return true;
  return now - updated > thresholdMs;
}
