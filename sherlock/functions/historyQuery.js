/**
 * History/date question detection for Ask Sherlock.
 *
 * History questions ("when did I start working on the ARC?", "what was the
 * first commit date?", "when did the project begin?") use fast summary-first
 * retrieval: temporal summaries, timeline events, Wiggins case-level threads,
 * and the synthesis summary, with raw artifact scanning only as a bounded
 * fallback — so a transcript scan can never cause the function deadline.
 */

const HISTORY_QUESTION_RE = /\b(when|dates?|date|start(ed|ing)?|began|begin|origin|history|timeline|chronolog|initial(ly)?|first|earliest)\b/i;

function isHistoryQuestion(message) {
  return HISTORY_QUESTION_RE.test(String(message || ""));
}

module.exports = {
  HISTORY_QUESTION_RE,
  isHistoryQuestion
};
