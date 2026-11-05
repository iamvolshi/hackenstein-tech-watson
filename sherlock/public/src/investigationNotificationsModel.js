export function completedReports(records) {
  return (records || [])
    .filter((record) => record?.status === "complete" && (!record?.progressivePhase || record?.progressivePhase === "completed") && record?.completionNotification?.eventId)
    .sort((a, b) => timestampMs(b.completionNotification.readyAt || b.completedAt) - timestampMs(a.completionNotification.readyAt || a.completedAt));
}

export function unreadReportCount(records) {
  return completedReports(records).filter((record) => !record.completionNotification.viewedAt).length;
}

export function reportDeepLink(investigationId, origin = "") {
  return `${origin}/app?view=reports&report=${encodeURIComponent(investigationId)}`;
}

export function shouldNotify({ previousEventIds, report, browserEnabled, permission }) {
  return browserEnabled === true
    && permission === "granted"
    && Boolean(report?.completionNotification?.eventId)
    && !previousEventIds.has(report.completionNotification.eventId)
    && !report.completionNotification.viewedAt;
}

function timestampMs(value) {
  if (!value) return 0;
  if (typeof value.toMillis === "function") return value.toMillis();
  if (typeof value.toDate === "function") return value.toDate().getTime();
  return new Date(value).getTime() || 0;
}
