/**
 * SHERLOCK ERIE PROTOTYPE — event vocabulary discovery diagnostics.
 *
 * Pure, deterministic helpers that let the UNKNOWN commitment population
 * reveal which event cognition is actually missing. No LLM, no embeddings,
 * no semantic merging: the leading action of an obligation is the first
 * non-filler token, and `fix` is never merged with `repair`.
 *
 * UNKNOWN IS DIAGNOSTIC INFORMATION. The distribution and cumulative
 * coverage curve determine whether new event classes are justified — or
 * whether the vocabulary is too fragmented to expand honestly.
 */

// Discourse fillers skipped when locating the leading action. Closed set:
// articles, pronouns, auxiliaries, discourse particles. No verbs merged.
const ACTION_FILLER = new Set((
  "just well yeah ok okay actually probably definitely still also then now so maybe " +
  "you an a the as his her their through over around up down in on at to for with from by " +
  "of and or but if need have has had do does did get got going go wanna want would will " +
  "can could should shall might must really pretty quite very too much more most some any " +
  "all both each few other another this that these those there here it its them him she he " +
  "we they my your our their me us i let lets like right fine good great sure hmm oh uh um " +
  "im i'm ill i'll it's its youre you're youre your's we're were where when why how what " +
  "who whom whose"
).split(/\s+/));

/**
 * Deterministic leading action of an obligation: the first non-filler token,
 * lowercased, punctuation stripped. Never guesses, never merges verbs.
 * Returns null when no actionable token exists.
 */
function extractLeadingAction(obligation) {
  const tokens = String(obligation || "").toLowerCase().split(/\s+/)
    .map((w) => w.replace(/[^a-z0-9/-]/g, ""))
    .filter(Boolean);
  for (const token of tokens) {
    if (ACTION_FILLER.has(token)) continue;
    return token;
  }
  return null;
}

/**
 * Deterministic distribution of unknown obligations by leading action.
 * @returns {Array<{action, count, pct, exampleObligations, exampleCommitmentIds, cumulativeCount, cumulativePct}>}
 *   sorted by count desc (ties by action asc), with cumulative coverage.
 */
function buildUnknownActionDistribution(commitments, unknownState = "unknown") {
  const unknown = (commitments || []).filter((c) => c.state === unknownState);
  const dist = new Map();
  const examples = new Map();
  const ids = new Map();
  for (const c of unknown) {
    const action = extractLeadingAction(c.obligation) || "(empty)";
    if (!dist.has(action)) dist.set(action, 0);
    dist.set(action, dist.get(action) + 1);
    if (!examples.has(action)) examples.set(action, []);
    if (examples.get(action).length < 3) examples.get(action).push(String(c.obligation || "").slice(0, 70));
    if (!ids.has(action)) ids.set(action, []);
    if (ids.get(action).length < 3) ids.get(action).push(String(c.commitmentId || "").slice(0, 14));
  }
  const sorted = [...dist.entries()].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1));
  let cumulativeCount = 0;
  return sorted.map(([action, count]) => {
    cumulativeCount += count;
    return {
      action,
      count,
      pct: unknown.length ? Math.round((count / unknown.length) * 1000) / 10 : 0,
      exampleObligations: examples.get(action),
      exampleCommitmentIds: ids.get(action),
      cumulativeCount,
      cumulativePct: unknown.length ? Math.round((cumulativeCount / unknown.length) * 1000) / 10 : 0
    };
  });
}

/**
 * Deterministic cumulative coverage of the top N actions.
 * @returns {Array<{topN, covered, pct}>}
 */
function cumulativeCoverage(distribution, topNs = [1, 2, 3, 5, 10]) {
  const total = distribution.reduce((s, d) => s + d.count, 0);
  return topNs.map((topN) => {
    const covered = distribution.slice(0, topN).reduce((s, d) => s + d.count, 0);
    return { topN, covered, pct: total ? Math.round((covered / total) * 1000) / 10 : 0 };
  });
}

/**
 * Event-class admission assessment per the discovery rule:
 * material occurrence, actionable verb, and coverage contribution.
 * Returns the candidates that clear the materiality bar (default >= 4).
 */
function assessEventClassCandidates(distribution, minCount = 4) {
  return distribution.filter((d) => d.count >= minCount);
}

module.exports = {
  ACTION_FILLER,
  extractLeadingAction,
  buildUnknownActionDistribution,
  cumulativeCoverage,
  assessEventClassCandidates
};
