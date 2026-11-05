/* ============================================
   Temporal-origin intent — PURE deterministic classifier.
   Recognizes two question classes:
     first_mention: "when did i first mention arc?" — the earliest canonical
                    occurrence can directly answer the question.
     origin:        "when did i start working on the arc?" — the earliest
                    occurrence is the INVESTIGATION STARTING POINT, not
                    automatically the start date.
   No model calls; no semantic guessing.
   ============================================ */

const INTENT_FIRST_MENTION = "first_mention";
const INTENT_ORIGIN = "origin";

const FIRST_MENTION_PATTERNS = [
  /\bfirst\s+mention(?:ed|ing)?\b/i,
  /\bearliest\s+mention(?:ed|ing)?\b/i,
  /\bearliest\s+reference\b/i,
  /\bfirst\s+referenced?\b/i,
  /\bwhen\s+did\b[^?]*\bfirst\s+appear\b/i,
  /\bwhen\s+(?:was|were)\b[^?]*\bfirst\s+(?:mention(?:ed)?|talk(?:ed|ing)?|referenced?|discussed?|brought\s+up)\b/i
];

const ORIGIN_PATTERNS = [
  /\bwhen\s+did\b[^?]*\b(?:start|begin)\b/i,
  /\bwhen\s+(?:did|does)\b[^?]*\b(?:start|begin)\b/i,
  /\bwhen\s+was\b[^?]*\b(?:started|begun|created|initiated|launched|founded|set\s+up)\b/i,
  /\bwhen\s+(?:did|does)\b[^?]*\bfirst\s+show\s+up\b/i,
  /\bwhen\s+did\b[^?]*\bstart\s+working\b/i,
  /\bwhen\s+(?:did|does)\b[^?]*\b(?:begin|start)\s+working\b/i
];

const STOPWORDS = new Set([
  "when", "did", "does", "do", "i", "we", "you", "he", "she", "it", "they",
  "start", "started", "begin", "began", "beginning", "working", "work",
  "on", "the", "a", "an", "of", "in", "at", "with", "about", "for", "to",
  "and", "or", "first", "earliest", "mention", "mentioned", "reference",
  "referenced", "appear", "appeared", "show", "up", "was", "were", "is",
  "are", "my", "our", "your", "me", "us", "what", "where", "why", "how",
  "ever", "actually", "really", "exactly", "just", "this", "that", "there"
]);

/**
 * PURE: detect temporal-origin intent. first_mention outranks origin.
 * Returns null for non-origin questions.
 */
function detectTemporalOriginIntent(message) {
  const text = String(message || "").replace(/\s+/g, " ").trim();
  if (!text) return null;
  for (const re of FIRST_MENTION_PATTERNS) {
    if (re.test(text)) {
      const subject = extractOriginSubject(text);
      return subject
        ? { intent: INTENT_FIRST_MENTION, subject, subjectTerms: subjectTermsFor(subject), aliases: [] }
        : null;
    }
  }
  for (const re of ORIGIN_PATTERNS) {
    if (re.test(text)) {
      const subject = extractOriginSubject(text);
      return subject
        ? { intent: INTENT_ORIGIN, subject, subjectTerms: subjectTermsFor(subject), aliases: [] }
        : null;
    }
  }
  return null;
}

/**
 * PURE: deterministic subject extraction. Prefers the token that follows a
 * topic preposition or origin trigger ("working on X", "discussing X",
 * "mention of X", "X started/began"), falling back to the last non-stopword
 * non-question token. Normalized to lowercase.
 */
function extractOriginSubject(message) {
  const text = String(message || "").replace(/\s+/g, " ").trim();
  if (!text) return null;
  const tokens = text.replace(/[?.,!]/g, " ").split(/\s+/).filter(Boolean).map((t) => t.toLowerCase());

  const following = [
    /\bworking\s+on\b/, /\bwork\s+on\b/, /\bdiscussing?\b/, /\btalking?\s+about\b/,
    /\bmention(?:ed|ing)?\s+of\b/, /\breferences?\s+to\b/, /\bstart(?:ed|ing)?\s+on\b/
  ];
  for (const re of following) {
    const m = text.match(re);
    if (m && m.index !== undefined) {
      const rest = text.slice(m.index + m[0].length).replace(/[?.,!]/g, " ").split(/\s+/).filter(Boolean);
      for (const token of rest) {
        if (!STOPWORDS.has(token.toLowerCase())) return token.toLowerCase();
      }
    }
  }

  // "when did <subject> start?" / "when was <subject> created?"
  const preceding = text.match(/\bwhen\s+(?:did|does|was|were)\s+([a-z0-9._'-]+)/i);
  if (preceding) {
    const candidate = preceding[1].toLowerCase();
    if (!STOPWORDS.has(candidate) && candidate !== "i" && candidate !== "we") return candidate;
  }

  // Fallback: last non-stopword token.
  for (let i = tokens.length - 1; i >= 0; i--) {
    const token = tokens[i];
    if (token.length >= 2 && !STOPWORDS.has(token)) return token;
  }
  return null;
}

/**
 * PURE: the lexical search terms for the subject. Lowercase canonical form;
   aliases may be appended by the caller from existing deterministic expansion.
 */
function subjectTermsFor(subject) {
  return [String(subject || "").toLowerCase()];
}

module.exports = {
  INTENT_FIRST_MENTION,
  INTENT_ORIGIN,
  FIRST_MENTION_PATTERNS,
  ORIGIN_PATTERNS,
  detectTemporalOriginIntent,
  extractOriginSubject,
  subjectTermsFor
};
