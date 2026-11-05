export const TEMPUS_TIERS = ["year", "month", "week", "day"];

export function isCanonicalSummary(summary) {
  return Boolean(summary && summary.chronosSummary === true && TEMPUS_TIERS.includes(summary.tier));
}

export function summaryLabel(summary) {
  if (!summary) return "Unavailable summary";
  return `${String(summary.tier || "summary").toUpperCase()} ${summary.dateKey || summary.summaryId || "Unknown"}`;
}

export function summaryChildren(summary) {
  if (!summary || summary.tier === "day") return [];
  const ids = Array.isArray(summary.childSummaryIds)
    ? summary.childSummaryIds
    : summary.derivedFrom?.summaryIds;
  return [...new Set((Array.isArray(ids) ? ids : []).filter((id) => typeof id === "string" && id.trim()))];
}

export function summaryEvidence(summary) {
  if (!summary || summary.tier !== "day") return [];
  const ids = Array.isArray(summary.evidenceIds)
    ? summary.evidenceIds
    : summary.derivedFrom?.evidenceIds;
  return [...new Set((Array.isArray(ids) ? ids : []).filter((id) => typeof id === "string" && id.trim()))];
}

export function orderedSummaries(summaries) {
  return [...summaries].sort((a, b) => {
    const aKey = a?.periodStart || a?.dateKey || "";
    const bKey = b?.periodStart || b?.dateKey || "";
    return bKey.localeCompare(aKey) || String(a?.summaryId || "").localeCompare(String(b?.summaryId || ""));
  });
}

export function displaySections(summary) {
  const sections = summary?.sections && typeof summary.sections === "object" ? summary.sections : {};
  return Object.entries(sections)
    .filter(([, value]) => Array.isArray(value) && value.length)
    .map(([key, values]) => ({
      key,
      label: key.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/^./, (letter) => letter.toUpperCase()),
      values: values.map(String)
    }));
}

export function confidenceLabel(confidence) {
  const value = Number(confidence);
  return Number.isFinite(value) ? `${Math.round(value * 100)}%` : "Not recorded";
}

export function monthKey(date) {
  const year = date.getFullYear();
  return `${year}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

export function monthCalendarCells(year, monthIndex) {
  const firstWeekday = new Date(year, monthIndex, 1).getDay();
  const daysInMonth = new Date(year, monthIndex + 1, 0).getDate();
  const previousMonthDays = new Date(year, monthIndex, 0).getDate();
  return Array.from({ length: 42 }, (_, index) => {
    const relativeDay = index - firstWeekday + 1;
    const date = new Date(year, monthIndex, relativeDay);
    return {
      date,
      day: relativeDay < 1 ? previousMonthDays + relativeDay : relativeDay > daysInMonth ? relativeDay - daysInMonth : relativeDay,
      inMonth: relativeDay >= 1 && relativeDay <= daysInMonth,
      dateKey: `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`
    };
  });
}

export function dayIndicators(summary) {
  if (!summary) return [];
  const sections = summary.sections || {};
  const indicators = [];
  const counted = (count, singular, plural = `${singular}s`) => `${count} ${Number(count) === 1 ? singular : plural}`;
  if (Number(summary.evidenceCount) > 0) indicators.push(counted(summary.evidenceCount, "Evidence", "Evidence"));
  if (Number(summary.conversationCount) > 0) indicators.push(counted(summary.conversationCount, "Conversation"));
  if (Number(summary.investigationCount) > 0) indicators.push(counted(summary.investigationCount, "Investigation"));
  if (Array.isArray(sections.decisionsMade) && sections.decisionsMade.length) indicators.push(counted(sections.decisionsMade.length, "Decision"));
  if (Array.isArray(sections.milestones) && sections.milestones.length) indicators.push(counted(sections.milestones.length, "Milestone"));
  return indicators;
}
