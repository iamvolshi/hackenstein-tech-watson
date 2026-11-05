/* ============================================
   Temporal hierarchy retrieval — SUMMARY-FIRST investigation.
   Starts at the highest relevant summary resolution determined by the
   temporal scope, and descends (via stored childSummaryIds provenance)
   only when the scoped summary does not match the question.

   Canonical evidence remains authoritative; summaries are a navigation /
   compression surface. Summary absence is never evidence absence — callers
   fall back to existing retrieval when this returns no windows.
   ============================================ */

const { scoreText, scorePhrases, extractRelevantSnippet } = require("./ingestion/artifactSearch");

function summaryText(summary) {
  const parts = [];
  if (summary.tier) parts.push(`tier:${summary.tier}`);
  if (summary.dateKey) parts.push(`date:${summary.dateKey}`);
  if (summary.narrative) parts.push(summary.narrative);
  const sections = summary.sections || {};
  for (const value of Object.values(sections)) {
    if (Array.isArray(value)) parts.push(value.filter((v) => typeof v === "string").join(", "));
    else if (typeof value === "string") parts.push(value);
  }
  if (Array.isArray(summary.evidenceIds)) parts.push(summary.evidenceIds.join(" "));
  if (Array.isArray(summary.sourceIds)) parts.push(summary.sourceIds.join(" "));
  return parts.filter(Boolean).join(" ");
}

function matchedTermsInText(text, terms) {
  const lower = text.toLowerCase();
  return [...new Set(terms.filter((t) => t.length >= 2 && lower.includes(t)))].slice(0, 6);
}

function makeWindow(id, data, score, text, terms) {
  const snippet = extractRelevantSnippet(text, terms, 1000);
  return {
    excerpt: snippet,
    snippet: snippet.slice(0, 400),
    matchedTerms: matchedTermsInText(text, terms),
    score,
    artifactId: `summary:${id}`,
    conversationTitle: `${data.tier || "summary"} summary ${data.dateKey || id}`,
    sourceId: (data.sourceIds || [])[0] || null,
    type: "summary",
    startOffset: 0,
    endOffset: snippet.length
  };
}

async function fetchDoc(projectBase, id) {
  try {
    const snap = await projectBase.collection("temporalSummaries").doc(id).get();
    if (!snap.exists) return null;
    const data = snap.data();
    return { id: snap.id, data };
  } catch (_) {
    return null;
  }
}

async function fetchScopedDocs(projectBase, scope) {
  if (scope.summaryId) {
    const doc = await fetchDoc(projectBase, scope.summaryId);
    return doc ? [doc] : [];
  }
  if (scope.dateKeySuffix && scope.level) {
    const snap = await projectBase.collection("temporalSummaries")
      .where("tier", "==", scope.level)
      .limit(200)
      .get();
    return snap.docs
      .map((d) => ({ id: d.id, data: d.data() }))
      .filter((d) => d.data.chronosSummary === true && d.data.dateKey && String(d.data.dateKey).endsWith(scope.dateKeySuffix));
  }
  return [];
}

/**
 * Read the temporal summary hierarchy at a resolved scope, descending one
 * level (via childSummaryIds) only when the scoped summary does not match.
 *
 * @param {Object} args { db, uid, projectId, scope, expandedQuery }
 * @returns {Promise<{windows, level, descended, summariesRead, childSummariesRead}>}
 */
async function readSummaryHierarchyAtScope({ db, uid, projectId, scope, expandedQuery }) {
  const report = {
    windows: [],
    level: scope.level,
    descended: false,
    summariesRead: 0,
    childSummariesRead: 0
  };
  if (!uid || !projectId || !scope) return report;

  const projectBase = db.collection("users").doc(uid).collection("projects").doc(projectId);
  const terms = expandedQuery.expandedTerms || [];
  const phrases = expandedQuery.phrases || [];

  const scopedDocs = (await fetchScopedDocs(projectBase, scope))
    .filter((d) => d.data.status === "complete" && d.data.chronosSummary === true);
  report.summariesRead = scopedDocs.length;

  for (const d of scopedDocs) {
    const text = summaryText(d.data);
    const score = scoreText(text, terms) + scorePhrases(text, phrases);
    if (score <= 0) continue;
    report.windows.push(makeWindow(d.id, d.data, score, text, terms));
  }
  if (report.windows.length) return report;

  // Descent: only for parent tiers, via stored downward provenance.
  if (scope.level !== "day") {
    const children = [];
    for (const d of scopedDocs) {
      for (const childId of d.data.childSummaryIds || []) {
        const child = await fetchDoc(projectBase, childId);
        if (child && child.data.status === "complete") children.push(child);
      }
    }
    report.childSummariesRead = children.length;
    for (const c of children) {
      const text = summaryText(c.data);
      const score = (scoreText(text, terms) + scorePhrases(text, phrases)) * 0.9;
      if (score <= 0) continue;
      report.windows.push(makeWindow(c.id, c.data, score, text, terms));
    }
    if (report.windows.length) {
      report.descended = true;
      report.level = (children[0]?.data?.tier) || scope.level;
    }
  }

  return report;
}

module.exports = {
  readSummaryHierarchyAtScope,
  summaryText,
  makeWindow
};