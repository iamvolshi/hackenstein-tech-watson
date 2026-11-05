/**
 * SHERLOCK retrieval answer formatting — Ask Sherlock response shapes.
 * Factored out of index.js so the no-answer diagnostic format and the
 * confidence conventions are unit-testable without booting the function graph.
 */

/**
 * Build the no-answer response for Ask Sherlock. Always honest diagnostics:
 * what was searched, the covered date range, the query variants searched, the
 * hit count, and a confidence of "insufficient evidence". Never claims high
 * confidence from the absence of matches, and never emits a bare "Sources:
 * none" style non-answer.
 *
 * @param {object} opts
 * @param {number} [opts.searchedCount=0] artifacts searched
 * @param {{from: string, to: string}|null} [opts.dateRangeSearched=null]
 * @param {string[]} [opts.variants=[]] expanded query variants
 * @returns {{ response: string, confidence: { level: string, reason: string } }}
 */
function buildNoEvidenceResponse({ searchedCount = 0, dateRangeSearched = null, variants = [] } = {}) {
  const searchedLabel = searchedCount > 0
    ? `${searchedCount} artifact${searchedCount === 1 ? "" : "s"}`
    : "the active case record";
  const dateRangeLabel = dateRangeSearched && dateRangeSearched.from && dateRangeSearched.to
    ? ` covering ${dateRangeSearched.from.slice(0, 10)} to ${dateRangeSearched.to.slice(0, 10)}`
    : "";
  const variantsLabel = Array.isArray(variants) && variants.length
    ? ` Query variants searched: ${variants.slice(0, 12).join(", ")}.`
    : "";
  return {
    response: `I searched ${searchedLabel}${dateRangeLabel} in the active case record but did not find evidence for that.${variantsLabel} Retrieved hits: 0. Confidence: insufficient evidence.`,
    confidence: {
      level: "insufficient",
      reason: "Retrieval returned no matching evidence after query expansion."
    }
  };
}

// Leading sentences that expose internal reasoning ("We need to answer...",
// "Let's examine...", "The user is...", "Evidence [1]...") rather than the
// final answer. Stripped conservatively: only while the leading sentences
// match, and never more than 6 sentences.
const REASONING_PREAMBLE_RE = /^(we need to|we should|we have to|we can|we want to|let'?s (examine|look|check|think|consider|start|begin|see|review|go through|compute|find|identify|determine|figure|calculate|estimate|trace|analyze|walk|work|understand)|first[,:]?|okay[,:]?|so[,:]?|alright[,:]?|to (answer|figure|determine|understand|solve|address|investigate|find|identify) (this|the|that|your|whether|when|how)|before (we|i)|i (need|want|'ll|will|would) (to )?(think|figure|determine|understand|check|look|start|begin|compute|calculate)|let me (think|start|begin|check|look|see|review|go through|re-?examine|reconsider|compute|calculate|trace)|my (analysis|assessment|thinking|process|approach|reasoning)|the (question|query) (is|asks|was|is asking)|the user('?s)? (is|was|asked|wants|would|says|stated|mentioned|requested|is asking|is referring|is looking|has asked|asked about|seems to be asking)|evidence\s*\[|as an ai|as a language model|here'?s what i (think|found|know))/i;

// "Based on the evidence, X" carries the answer in the same sentence — it must
// be rewritten, not dropped. Only a bare framing prefix is removed, keeping X.
const BASED_ON_PREFIX_RE = /^based on (the )?(indexed )?(evidence|records|artifacts|recovered (material|evidence|files|conversations|messages)|available (evidence|records|information|data))[,:]?\s+/i;

/**
 * Strip leading internal-reasoning preamble from a model answer so the user
 * receives only the final answer. Conservative: drops up to 6 leading
 * sentences that match known reasoning-openers and stops at the first
 * sentence that does not. If nothing remains, the original text is returned.
 */
function stripReasoningPreamble(text) {
  const source = String(text || "").trim();
  if (!source) return source;
  const sentences = source.split(/(?<=[.!?])\s+/);
  let keepFrom = 0;
  let stripped = 0;
  for (let i = 0; i < sentences.length && i < 6; i++) {
    const candidate = sentences[i].trim();
    if (candidate && REASONING_PREAMBLE_RE.test(candidate)) {
      stripped++;
      keepFrom = i + 1;
    } else {
      break;
    }
  }
  if (stripped === 0) {
    // Remove the forbidden "Based on the evidence, ..." prefix and re-capitalize
    // the remaining answer — never re-emit the sentence's own text.
    const cleaned = source.replace(BASED_ON_PREFIX_RE, "").trim();
    return cleaned ? cleaned.charAt(0).toUpperCase() + cleaned.slice(1) : source;
  }
  const remainder = sentences.slice(keepFrom).join(" ").trim();
  return remainder.length >= 10 ? remainder : source;
}

const MAX_ANSWER_SENTENCES = 3;
const MAX_ANSWER_CHARS = 700;

// Model responses that ignore the answer format sometimes arrive as numbered
// section lists — with newline labels, not colons:
//   "1. Answer\nBret, ... 2. Supporting evidence\n... 3. Confidence level\nHigh."
// Those labels are internal scaffolding, never user-visible content. Normalize
// the newline form into inline "Label: " form, then strip the labels and their
// markers.
const SECTION_LABELS = "answer|support|supporting evidence|confidence|confidence level|limitations|limitation|summary|finding|findings|conclusion|uncertainty|evidence|sources|source";
const SECTION_LABEL_RE = new RegExp(`^\\s*\\d+[.)]\\s*(${SECTION_LABELS})\\s*:\\s*`, "i");
const SECTION_LABEL_BARE_RE = new RegExp(`^\\s*(${SECTION_LABELS})\\s*:\\s*`, "i");
const SECTION_LABEL_ONLY_RE = new RegExp(`^\\s*(\\d+[.)]\\s*)?(${SECTION_LABELS})\\s*$`, "i");
const ENUMERATION_MARKER_RE = /^\s*\d+[.)]\s*$/;
const BULLET_MARKER_RE = /^\s*[-•*]\s*$/;
const CITATION_LINE_RE = /^[\w ,'&()-]{1,80}\s*\[\d+\]\s*$/;
const CONFIDENCE_RESIDUE_RE = /^(very )?(high|medium|low|moderate|strong|weak)\s*\.?$/i;

/**
 * Normalize the model's numbered-newline scaffolding into inline labels:
 * "1. Answer\nBret, ..." -> "Answer: Bret, ...". Only line-leading "N. Label"
 * followed by a newline is touched — the conservative shape the model actually
 * emits — so conversational content is never rewritten.
 */
function normalizeNumberedScaffolding(source) {
  return String(source)
    .replace(/\n\s*\d+[.)]\s+([A-Za-z][A-Za-z ]{1,30})\s*\n/g, "\n$1: ")
    .replace(/^\s*\d+[.)]\s+([A-Za-z][A-Za-z ]{1,30})\s*\n/, "$1: ")
    .replace(/\n{2,}/g, "\n");
}

/**
 * Split a model answer into sentence units. The model's numbered sections are
 * newline-delimited, so line boundaries are unit boundaries too; each line is
 * then sentence-split. A leading enumeration marker ("1.", "2.", "•") is
 * merged into the following sentence — it is never a sentence of its own —
 * and a trailing dangling marker is dropped outright.
 */
function splitSentenceUnits(source) {
  const fragments = [];
  for (const line of String(source).split(/\n+/)) {
    if (!line.trim()) continue;
    fragments.push(...line.split(/(?<=[.!?])\s+/));
  }
  const units = [];
  let pending = "";
  for (const fragment of fragments) {
    const trimmed = fragment.trim();
    if (ENUMERATION_MARKER_RE.test(trimmed) || BULLET_MARKER_RE.test(trimmed)) {
      pending += trimmed + " ";
      continue;
    }
    units.push((pending + trimmed).trim());
    pending = "";
  }
  // A trailing dangling marker is never emitted as content.
  return units.filter(Boolean);
}

/**
 * Remove numbered/list section scaffolding and internal field labels from a
 * sentence so "1. Answer: X" renders as "X" (Phase 6 output contract).
 * Returns "" for a unit that is only scaffolding (never content).
 */
function stripSectionLabels(sentence) {
  let cleaned = sentence;
  for (let guard = 0; guard < 3; guard++) {
    if (SECTION_LABEL_RE.test(cleaned)) {
      cleaned = cleaned.replace(SECTION_LABEL_RE, "");
    } else if (SECTION_LABEL_BARE_RE.test(cleaned)) {
      cleaned = cleaned.replace(SECTION_LABEL_BARE_RE, "");
    } else if (SECTION_LABEL_ONLY_RE.test(cleaned)) {
      return "";
    } else {
      break;
    }
  }
  return cleaned.trim();
}

/**
 * Compress a model answer to the short answer format: direct answer first,
 * one support sentence, and at most one uncertainty sentence. Anything longer
 * (evidence walkthroughs, chain analysis, process traces) is dropped, and
 * internal "Evidence [n]..." enumerations are skipped wherever they appear —
 * the answer-first directive guarantees the first sentences carry the finding.
 * Never truncates at an arbitrary character boundary: only complete sentence
 * units are kept, internal numbered scaffolding is removed, and dangling
 * enumeration markers are never emitted. Returns the original when
 * compression would leave nothing usable.
 */
function compactSherlockAnswer(text) {
  const source = String(text || "").trim();
  if (!source) return source;
  const normalized = normalizeNumberedScaffolding(source);
  const units = splitSentenceUnits(normalized).map(stripSectionLabels);
  const meaningful = units.filter((s) => !/^evidence\s*\[/i.test(s))
    .filter((s) => !CITATION_LINE_RE.test(s))
    .filter((s) => !CONFIDENCE_RESIDUE_RE.test(s));
  if (meaningful.length === units.length &&
      units.length <= MAX_ANSWER_SENTENCES &&
      source.length <= MAX_ANSWER_CHARS) {
    return units.length ? units.join(" ").trim() : "";
  }

  const kept = [];
  let chars = 0;
  for (const sentence of meaningful) {
    if (kept.length >= MAX_ANSWER_SENTENCES) break;
    if (kept.length > 0 && chars + sentence.length + 1 > MAX_ANSWER_CHARS) break;
    kept.push(sentence);
    chars += sentence.length + 1;
  }
  const result = kept.join(" ").trim();
  return result.length >= 10 ? result : source;
}

module.exports = { buildNoEvidenceResponse, stripReasoningPreamble, compactSherlockAnswer };
