const { getFirestore } = require("firebase-admin/firestore");
const { resolveTextPayload } = require("./artifactPayload");
const {
  readProjectArtifacts,
  recordCompatibilityUsage
} = require("../artifactReader");

function tokenize(text) {
  return text.toLowerCase().split(/\s+/).filter(Boolean);
}

function scoreText(text, terms) {
  if (!text) return 0;
  let score = 0;
  for (const term of terms) {
    score += matchCount(text, term) * (term.length > 3 ? 2 : 1);
  }
  return score;
}

// Phrases that signal questions about when work on a project began. Kept
// lowercase; matched as substrings so "started working" also matches
// "started working on the ARC" and "I first started working there".
const PROJECT_HISTORY_PHRASES = [
  "started working",
  "began working",
  "first started",
  "started over",
  "built the wrong way",
  "started the project",
  "started building",
  "started on",
  "began on",
  "began the project",
  "project start",
  "start date",
  "start of the project",
  "when did i start",
  "new repo",
  "original repo",
  "created the repo",
  "working on"
];

const QUERY_STOPWORDS = new Set([
  "when", "what", "which", "who", "whom", "whose", "where", "why", "how",
  "did", "does", "was", "were", "are", "have", "has", "had", "will", "can",
  "could", "would", "should", "the", "and", "but", "you", "your", "yours",
  "about", "please", "tell", "show", "find", "help"
]);

// Recognized project/entity tokens. Alias expansion runs ONLY on these —
// never on temporal words like "start" or "working".
const KNOWN_ENTITY_NAMES = ["arc", "arca", "arche", "archetron", "archepersona"];

// Short entity tokens that must match as WHOLE WORDS. "arc" inside
// "architecture" or "arca" inside "Arcadia" is a false positive, never ARC
// evidence. Multi-word aliases ("arc engine", "arche repo") are precise by
// construction and keep substring matching.
const PRECISE_ENTITY_TERMS = new Set(["arc", "arca", "arche", "archetron", "archepersona"]);

function escapeRegex(text) {
  return String(text).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * Count matches of a term in text. Single-word entity terms match only at
 * word boundaries; everything else (intent tokens, phrases) keeps substring
 * matching so "start" still finds "started" and "arc engine" still matches
 * the phrase.
 */
function matchCount(text, term) {
  const lower = String(text || "").toLowerCase();
  if (!term) return 0;
  if (PRECISE_ENTITY_TERMS.has(term)) {
    const re = new RegExp(`\\b${escapeRegex(term)}\\b`, "g");
    let count = 0;
    while (re.exec(lower) !== null) count++;
    return count;
  }
  return lower.split(term).length - 1;
}

/**
 * First match position of a term in text, honoring whole-token matching for
 * entity terms (used for snippet centering).
 */
function firstMatchIndex(text, term) {
  const lower = String(text || "").toLowerCase();
  if (!term) return -1;
  if (PRECISE_ENTITY_TERMS.has(term)) {
    const re = new RegExp(`\\b${escapeRegex(term)}\\b`);
    const match = re.exec(lower);
    return match ? match.index : -1;
  }
  return lower.indexOf(term);
}

// Alias drift map keyed by lowercase canonical entity token.
const ENTITY_ALIAS_MAP = {
  arc: ["arca", "arche", "archetron", "archepersona", "arc engine", "arca engine", "arche engine",
    "arc repo", "arche repo", "arc intelligence", "archetron intelligence"],
  arca: ["arc", "arche", "archetron", "archepersona", "arca engine", "arc engine", "arche engine"],
  arche: ["arc", "arca", "archetron", "archepersona", "arche repo", "arc repo", "arche engine"],
  archetron: ["arc", "arca", "arche", "archepersona", "archetron intelligence"],
  archepersona: ["arc", "arca", "arche", "archetron", "archepersona"]
};

// Curated human-readable alias list for diagnostics, ordered so the primary
// entity and its canonical drift forms surface first.
const ENTITY_DISPLAY_ALIASES = {
  arc: ["ARC", "ARCA", "Arca", "ARCA engine", "Arca engine", "ARCHE", "ARCHE repo",
    "Arche", "ARCHETRON", "Archetron", "ARCHETRON Intelligence", "Archetron Intelligence",
    "ARC engine", "Arc engine", "ARC repo", "Arc repo", "ARC intelligence",
    "Arc intelligence", "ARCHE engine", "Arche engine"],
  arca: ["ARCA", "Arca", "ARC", "ARCHE", "ARCHETRON", "ARCA engine", "Arca engine",
    "ARC engine", "Arc engine"],
  arche: ["ARCHE", "Arche", "ARC", "ARCA", "ARCHETRON", "ARCHE repo", "Arche repo",
    "ARC repo", "Arc repo", "ARCHE engine", "Arche engine"],
  archetron: ["ARCHETRON", "Archetron", "ARC", "ARCA", "ARCHE",
    "ARCHETRON Intelligence", "Archetron Intelligence"],
  archepersona: ["ArchePersona", "ARCHEPERSONA", "ARC", "ARCA", "ARCHE", "ARCHETRON"]
};

/**
 * Recognize project/entity tokens from the RAW query, before punctuation or
 * lowercase normalization destroys them. All-caps acronyms survive via word
 * boundaries ("ARC?" -> "ARC"), and mixed/lowercase known entity names
 * ("Arca", "arc") are recognized as whole words.
 *
 * @returns {string[]} lowercase canonical entity keys, e.g. ["arc"]
 */
function extractEntityTokens(rawQuery) {
  const keys = [];
  const add = (key) => {
    if (KNOWN_ENTITY_NAMES.includes(key) && !keys.includes(key)) keys.push(key);
  };
  const allCaps = String(rawQuery || "").match(/\b[A-Z]{2,}\b/g) || [];
  for (const token of allCaps) add(token.toLowerCase());
  const words = String(rawQuery || "").toLowerCase().replace(/[^\w\s]/g, " ").split(/\s+/).filter(Boolean);
  for (const word of words) add(word);
  return keys;
}

/**
 * Human-readable alias display list for diagnostics: the primary entity first
 * ("ARC"), then its canonical drift forms ("ARCA", "Arca", "ARCA engine",
 * "Arca engine", "ARCHE", "ARCHE repo", "ARCHETRON", ...).
 */
function entityDisplayVariants(entityKeys) {
  const seen = new Set();
  const out = [];
  for (const key of entityKeys) {
    for (const value of ENTITY_DISPLAY_ALIASES[key] || []) {
      if (!seen.has(value)) {
        seen.add(value);
        out.push(value);
      }
    }
  }
  return out;
}

/**
 * Lowercase matching terms for entity tokens and their aliases.
 */
function entityMatchTerms(entityKeys) {
  const out = new Set();
  for (const key of entityKeys) {
    out.add(key);
    for (const alias of ENTITY_ALIAS_MAP[key] || []) out.add(alias);
  }
  return [...out];
}

// Multi-word intent phrases for queries asking about a decision/choice/naming
// (Phase 3: explicit-decision retrieval). Generic decision vocabulary only —
// never entity-specific terms. Added to retrieval when the question itself
// has decision intent, so "Okay, decided: Second Rise it is" style evidence
// is searchable without knowing the answer in advance.
const DECISION_QUESTION_RE = /\b(decide|decided|decision|choose|chose|chosen|choice|pick|picked|select|selected|selection|settle|settled|name|named|naming|call|called|calling|going with|went with|end(ed)? up|favor(ite)?|prefer(red)?|reject(ed)?|final)\b/i;
const DECISION_INTENT_TERMS = [
  "decided", "deciding", "decide", "decision",
  "chose", "choose", "chosen", "choice",
  "picked", "pick", "selected", "select", "selection",
  "settled", "settle",
  "named", "naming", "called", "calling",
  "rejected", "reject",
  "favorite", "preferred", "final"
];
const DECISION_INTENT_PHRASES = [
  "going with", "went with", "decided on", "decided to go with",
  "settled on", "settled for", "ended up with", "ended up choosing",
  "chose to go with", "picked as", "selected as",
  "final choice", "final decision", "final name",
  "instead of", "not going with", "rejected by", "over",
  "decided it is", "it is"
];

function hasDecisionIntent(rawQuery) {
  return DECISION_QUESTION_RE.test(String(rawQuery || ""));
}

/**
 * Expand a user query into query intent terms, temporal phrases, and entity
 * aliases. A query like "When did I start working on the ARC?" produces:
 * - terms: ["start", "working", "arc"] — query intent tokens
 * - temporalPhrases: ["started working", "first started", ...]
 * - entityAliases/variants: ["ARC", "ARCA", "ARCHE", "ARCHETRON", ...]
 *   (only from recognized project/entity tokens — never fabricated from
 *   temporal words like "start" or "working")
 * - expandedTerms: intent terms + lowercase entity aliases, for matching
 *
 * Queries with decision/choice intent additionally produce:
 * - decisionTerms / decisionPhrases: generic decision vocabulary
 *   ("decided", "going with", "settled on", ...), never entity-specific.
 *
 * @returns {{ terms: string[], phrases: string[], temporalPhrases: string[],
 *   variants: string[], entityAliases: string[], entityTerms: string[],
 *   expandedTerms: string[], decisionTerms: string[],
 *   decisionPhrases: string[] }}
 */
function expandQueryTerms(rawQuery) {
  const raw = String(rawQuery || "");

  // 1) Preserve recognized project/entity tokens before normalization.
  const entityKeys = extractEntityTokens(raw);

  // 2) Query intent terms from the sanitized lowercase query.
  const cleaned = raw.toLowerCase()
    .replace(/[^\w\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  const words = cleaned.split(/\s+/).filter((w) => w.length > 1);

  const terms = [];
  for (const word of words) {
    if (word.length >= 3 && !QUERY_STOPWORDS.has(word)) terms.push(word);
  }

  // 3) Natural multi-word phrases from the query + temporal start-history
  //    phrases, kept separate from entity aliases for diagnostics.
  const naturalPhrases = [];
  for (let i = 0; i < words.length; i++) {
    for (let len = 2; len <= Math.min(4, words.length - i); len++) {
      const phrase = words.slice(i, i + len).join(" ");
      if (phrase.length >= 6) naturalPhrases.push(phrase);
    }
  }
  const temporalPhrases = [...PROJECT_HISTORY_PHRASES];
  const phrases = [...new Set([...naturalPhrases, ...temporalPhrases])];

  // 3b) Decision/choice intent expansion (generic vocabulary only).
  const decisionIntent = hasDecisionIntent(raw);
  const decisionTerms = decisionIntent ? [...DECISION_INTENT_TERMS] : [];
  const decisionPhrases = decisionIntent ? [...DECISION_INTENT_PHRASES] : [];

  // 4) Alias expansion ONLY for recognized project/entity tokens.
  const entityAliases = entityDisplayVariants(entityKeys);
  const entityTerms = entityMatchTerms(entityKeys);
  const expandedTerms = [...new Set([...terms, ...entityTerms])];

  return {
    terms: [...new Set(terms)],
    phrases,
    temporalPhrases: [...temporalPhrases],
    variants: entityAliases,
    entityAliases,
    entityTerms,
    decisionTerms,
    decisionPhrases,
    expandedTerms
  };
}

/**
 * Score a haystack against multi-word phrases ("started working on the ARC").
 * Phrase matches are strong signals for history/start-date questions.
 */
function scorePhrases(text, phrases) {
  if (!text || !phrases || !phrases.length) return 0;
  const lower = text.toLowerCase();
  let score = 0;
  for (const phrase of phrases) {
    if (phrase.length < 4) continue;
    const count = lower.split(phrase).length - 1;
    if (count > 0) score += count * (4 + Math.min(phrase.length / 4, 4));
  }
  return score;
}

/**
 * Collect the min/max timestamp across evidence records (ISO strings).
 */
function collectDateRange(records) {
  let from = null;
  let to = null;
  for (const { data } of records) {
    for (const key of ["createdAt", "occurredAt", "timestamp", "lastUpdated", "processedAt"]) {
      const v = data[key];
      if (!v) continue;
      let iso = null;
      if (v instanceof Date) iso = v.toISOString();
      else if (typeof v === "string") iso = v;
      else if (typeof v.toDate === "function") {
        try { iso = v.toDate().toISOString(); } catch (e) { iso = null; }
      }
      if (!iso) continue;
      if (!from || iso < from) from = iso;
      if (!to || iso > to) to = iso;
    }
  }
  return from && to ? { from, to } : null;
}

function artifactEvidenceContent(artifact = {}) {
  return artifact.searchableContent || artifact.matchedContent || artifact.extractedContent ||
    artifact.previewText || artifact.preview || "";
}

function extractRelevantSnippet(content, terms, maxChars = 5000) {
  if (!content) return "";
  let bestIdx = -1;
  let bestScore = 0;
  for (const term of terms) {
    const idx = firstMatchIndex(content, term);
    if (idx >= 0) {
      // Prefer matches closer to the center of the content
      const proximity = Math.max(0, 100 - Math.abs(idx - content.length / 2) / (content.length || 1) * 100);
      if (proximity > bestScore) { bestScore = proximity; bestIdx = idx; }
    }
  }
  if (bestIdx < 0) return content.slice(0, maxChars);
  const contextChars = Math.floor(maxChars / 2);
  const start = Math.max(0, bestIdx - contextChars / 2);
  const end = Math.min(content.length, bestIdx + contextChars);
  let snippet = content.slice(start, end);
  if (start > 0) snippet = `[...] ${snippet}`;
  if (end < content.length) snippet = `${snippet} [...]`;
  return snippet.slice(0, maxChars + 100);
}

async function loadSourceContent(uid, projectId, sourceIds) {
  const db = getFirestore();
  const projectBase = db.collection("users").doc(uid).collection("projects").doc(projectId);
  const result = {};
  for (const sourceId of sourceIds) {
    const artifacts = await readProjectArtifacts(projectBase, { sourceId }).catch(() => []);
    if (artifacts.length) {
      result[sourceId] = artifacts
        .map(({ data }) => data.extractedContent || data.searchableContent || data.preview || "")
        .filter(Boolean)
        .join("\n\n");
      await recordCompatibilityUsage(projectBase, "artifact_search_content", {
        artifactRecordCount: artifacts.length,
        compatibilitySourceIds: []
      });
      continue;
    }

    const snap = await projectBase.collection("scanResults").doc(sourceId).get().catch(() => null);
    if (snap?.exists) {
      result[sourceId] = await resolveTextPayload(snap.data(), { fieldName: "extractedContent" });
      await recordCompatibilityUsage(projectBase, "artifact_search_content", {
        compatibilitySourceIds: [sourceId]
      });
    } else {
      await recordCompatibilityUsage(projectBase, "artifact_search_content", {
        compatibilitySourceIds: []
      }, {
        failedFallbacks: 1
      });
    }
  }
  return result;
}

async function searchArtifacts({ uid, projectId, query, maxResults = 8, maxContentPerArtifact = 5000, expandedQuery = null }) {
  const db = getFirestore();
  const expansion = expandedQuery && expandedQuery.expandedTerms && expandedQuery.expandedTerms.length
    ? expandedQuery
    : expandQueryTerms(query);
  const matchTerms = expansion.expandedTerms;
  const entityTerms = expansion.entityTerms || [];
  const intentTerms = expansion.terms || [];
  const decisionTerms = expansion.decisionTerms || [];
  const decisionPhrases = expansion.decisionPhrases || [];
  const phrases = expansion.phrases || [];
  if (!matchTerms.length && !decisionTerms.length) return { artifacts: [], searchedCount: 0 };
  if (!projectId || typeof projectId !== "string" || !projectId.trim()) {
    return { artifacts: [], searchedCount: 0 };
  }

  const projectBase = db.collection("users").doc(uid).collection("projects").doc(projectId);
  const artifactRecords = await readProjectArtifacts(projectBase);
  const canonicalSourceIds = new Set(artifactRecords.map(({ data }) => data.sourceId).filter(Boolean));
  await recordCompatibilityUsage(projectBase, "artifact_search_metadata", {
    artifactRecordCount: artifactRecords.length,
    compatibilitySourceIds: []
  });

  const scored = [];
  const candidateSourceIds = new Set();
  // Entity aliases drive raw artifact/message search first; intent terms and
  // temporal phrases support them. Artifacts that match an entity alias are
  // tiered above intent-only matches, so temporal words never displace the
  // primary entity.
  const ENTITY_WEIGHT = 3;
  let rawArtifactHits = 0;
  let messageBodyHits = 0;

  for (const record of artifactRecords) {
    const a = { artifactId: record.id, ...record.data };
    // Search surfaces: conversation titles, message bodies, extracted text,
    // previews, filenames, conversation ids, artifact types and metadata.
    const searchable = [a.title, a.displayName, a.fileName, a.originalFileName, a.preview,
      a.searchableContent, a.matchedContent, a.extractedContent, a.conversationId, a.type,
      a.sourceFileName, a.evidenceClass].filter(Boolean).join(" ");
    const bodyText = [a.preview, a.searchableContent, a.matchedContent, a.extractedContent].filter(Boolean).join(" ");

    const entityScore = entityTerms.length ? scoreText(searchable, entityTerms) : 0;
    const intentScore = scoreText(searchable, intentTerms) + scorePhrases(searchable, phrases);
    // Decision vocabulary contributes to artifact retrieval for decision
    // questions, but never displaces entity-first ranking.
    const decisionScore = decisionTerms.length
      ? scoreText(searchable, decisionTerms) + scorePhrases(searchable, decisionPhrases)
      : 0;
    let score = entityScore * ENTITY_WEIGHT + intentScore + decisionScore;
    const bodyMatched = (scoreText(bodyText, [...matchTerms, ...decisionTerms]) + scorePhrases(bodyText, [...phrases, ...decisionPhrases])) > 0;

    if (score > 0) {
      rawArtifactHits++;
      if (bodyMatched) messageBodyHits++;
      // Boost exact title/name matches — conversations are identified by title
      if (a.title) {
        const titleScore = scoreText(a.title, matchTerms) + scorePhrases(a.title, phrases);
        if (titleScore > 0) score += titleScore * 5; // title match is highly relevant
      }
      if (a.fileName) {
        const fnScore = scoreText(a.fileName, matchTerms);
        if (fnScore > 0) score += fnScore * 3;
      }
      if (a.originalFileName) {
        const ofnScore = scoreText(a.originalFileName, matchTerms);
        if (ofnScore > 0) score += ofnScore * 3;
      }
      scored.push({ artifact: a, score, hasEntity: entityScore > 0 });
      if (a.sourceId) candidateSourceIds.add(a.sourceId);
    }
  }

  // Entity-first: any artifact matching an entity alias outranks intent-only
  // matches; within the same tier, evidence-driven score decides.
  scored.sort((a, b) => (b.hasEntity - a.hasEntity) || (b.score - a.score));
  const topArtifacts = scored.slice(0, maxResults).map((s) => ({
    ...s.artifact,
    _score: s.score,
    _hasEntity: s.hasEntity ? 1 : 0
  }));

  // Load content for top matched sources (deduplicated)
  const sourceIds = [...candidateSourceIds].slice(0, 3);
  const contentMap = await loadSourceContent(uid, projectId, sourceIds);

  // Attach content excerpts (first artifact per source only, to avoid duplication)
  const sourcesWithContent = new Set();
  for (const a of topArtifacts) {
    if (a.sourceId && contentMap[a.sourceId] && !sourcesWithContent.has(a.sourceId)) {
      sourcesWithContent.add(a.sourceId);
      const snippet = extractRelevantSnippet(contentMap[a.sourceId], [...matchTerms, ...decisionTerms], maxContentPerArtifact);
      if (snippet.length > (a.preview || "").length) {
        a._fullContent = snippet;
      }
    }
  }

  // Compatibility: search only scan results whose source has no canonical artifacts.
  if (topArtifacts.length < maxResults) {
    const recentSnap = await projectBase
      .collection("scanResults")
      .orderBy("processedAt", "desc")
      .limit(5)
      .get();

    const fallbackSourceIds = [];
    let legacyOnlyCandidates = 0;
    for (const doc of recentSnap.docs) {
      const sourceId = doc.data().sourceId || doc.id;
      if (canonicalSourceIds.has(sourceId)) continue;
      legacyOnlyCandidates++;
      const rawContent = await resolveTextPayload(doc.data(), { fieldName: "extractedContent" });
      const entityScore = entityTerms.length ? scoreText(rawContent, entityTerms) : 0;
      const legacyScore = entityScore * ENTITY_WEIGHT +
        scoreText(rawContent, intentTerms) + scorePhrases(rawContent, phrases);
      if (legacyScore > 0) {
        const snippet = extractRelevantSnippet(rawContent, matchTerms, maxContentPerArtifact * 2);
        topArtifacts.push({
          artifactId: `scan:${doc.id}`,
          sourceId,
          title: "Matched content from historical evidence",
          type: "content_match",
          _fullContent: snippet,
          _score: legacyScore,
          _hasEntity: entityScore > 0 ? 1 : 0
        });
        rawArtifactHits++;
        messageBodyHits++;
        fallbackSourceIds.push(sourceId);
      }
    }
    if (legacyOnlyCandidates) {
      await recordCompatibilityUsage(projectBase, "artifact_search_legacy", {
        compatibilitySourceIds: fallbackSourceIds
      }, {
        failedFallbacks: fallbackSourceIds.length ? 0 : 1
      });
    }
    // Preserve entity-first tiering while re-ranking after fallback additions
    topArtifacts.sort((a, b) => (b._hasEntity || 0) - (a._hasEntity || 0) || ((b._score || 0) - (a._score || 0)));
  }

  // Clean internal fields
  const result = topArtifacts.slice(0, maxResults).map(({ _score, _hasEntity, _fullContent, ...rest }) => ({
    ...rest,
    matchedContent: _fullContent || null
  }));

  return {
    artifacts: result,
    searchedCount: artifactRecords.length,
    queryInfo: {
      terms: expansion.terms,
      phrases: expansion.phrases,
      temporalPhrases: expansion.temporalPhrases,
      variants: expansion.variants,
      entityAliases: expansion.entityAliases,
      entityTerms: expansion.entityTerms,
      expandedTerms: expansion.expandedTerms
    },
    dateRangeSearched: collectDateRange(artifactRecords),
    stats: {
      rawArtifactHits,
      messageBodyHits
    }
  };
}

/**
 * Extract scored evidence windows from content around query term matches.
 *
 * @param {string} content - text content to search within
 * @param {string[]} terms - query terms to match
 * @param {object} [opts]
 * @param {number} [opts.contextChars=500] - chars of context on each side
 * @param {number} [opts.maxWindows=8] - max windows to return
 * @param {string[]} [opts.phrases=[]] - multi-word phrases to match as well
 * @param {boolean} [opts.boostStartHistory=false] - boost windows that contain
 *   project-history language ("started working", "first started", ...)
 * @returns {object[]} scored evidence windows sorted by relevance
 */
function extractEvidenceWindows(content, terms, opts = {}) {
  const contextChars = opts.contextChars ?? 500;
  const maxWindows = opts.maxWindows ?? 8;
  const phrases = opts.phrases || [];
  // Decision vocabulary for decision-intent questions: contributes match
  // positions and scoring, but is excluded from the coverage denominator so
  // it never dilutes windows that match the user's own query terms.
  const decisionTerms = opts.decisionTerms || [];
  const decisionPhrases = opts.decisionPhrases || [];
  const allTerms = [...terms, ...decisionTerms];
  const allPhrases = [...phrases, ...decisionPhrases];
  if (!content || !allTerms.length) return [];

  const lower = content.toLowerCase();
  const windows = [];

  // Start-history language detection for the boost pass
  const historyHit = (text) => (opts.boostStartHistory === true
    ? PROJECT_HISTORY_PHRASES.filter((p) => text.includes(p)).length
    : 0);

/**
 * Match positions of a term in lowercased text, honoring whole-token
 * matching for precise entity terms ("arc" must never match inside
 * "architecture" or "Arcadia").
 */
function termPositions(lower, term) {
  const positions = [];
  if (PRECISE_ENTITY_TERMS.has(term)) {
    const re = new RegExp(`\\b${escapeRegex(term)}\\b`, "g");
    let match;
    while ((match = re.exec(lower)) !== null) positions.push(match.index);
  } else {
    let pos = -1;
    while ((pos = lower.indexOf(term, pos + 1)) !== -1) positions.push(pos);
  }
  return positions;
}

  for (const term of allTerms) {
    if (term.length < 2) continue;
    const positions = termPositions(lower, term);
    for (const pos of positions) {
      const start = Math.max(0, pos - contextChars);
      const end = Math.min(content.length, pos + term.length + contextChars);
      const excerpt = content.slice(start, end);
      const windowLower = excerpt.toLowerCase();

      // Count matched terms within this window (whole-token for entities);
      // decision terms score higher because explicit-decision language is
      // high-precision evidence for decision questions.
      let score = 0;
      const termHits = [];
      for (const t of terms) {
        const count = matchCount(windowLower, t);
        if (count > 0) {
          termHits.push(t);
          score += count * (t.length > 3 ? 2 : 1);
        }
      }
      for (const t of decisionTerms) {
        const count = matchCount(windowLower, t);
        if (count > 0) {
          termHits.push(t);
          score += count * 3;
        }
      }

      // Multi-word phrases are stronger signals than isolated terms
      const phraseHits = [];
      for (const phrase of allPhrases) {
        const count = (windowLower.split(phrase).length - 1);
        if (count > 0) {
          phraseHits.push(phrase);
          score += count * (4 + Math.min(phrase.length / 4, 4));
        }
      }

      // Coverage multiplier: favor windows containing the user's own query
      // terms. The denominator is the query term set only — decision terms
      // never dilute it.
      const foundTerms = [...phraseHits, ...termHits];
      const denominator = Math.max(1, terms.length);
      const coverage = foundTerms.length / denominator;
      score = score * coverage * coverage;

      // Phrase proximity bonus: all terms within ~20 words → concept match
      if (foundTerms.length === terms.length && terms.length >= 2) {
        const positionsInWindow = foundTerms.map((t) => firstMatchIndex(windowLower, t)).filter((p) => p >= 0);
        if (positionsInWindow.length === terms.length) {
          const span = Math.max(...positionsInWindow) - Math.min(...positionsInWindow);
          if (span / 5 < 20) score += 10;
        }
      }

      // Start-history language boost: "started working on the ARC" outranks
      // arbitrary early excerpts mentioning "ARC"
      const historyCount = historyHit(windowLower);
      if (historyCount > 0) score += 15 * historyCount;

      // Label the window with the strongest signals first: start-history
      // phrases, then longer multi-word phrases, then isolated terms.
      const historyPhraseHits = phraseHits.filter((p) => PROJECT_HISTORY_PHRASES.includes(p));
      const otherPhraseHits = phraseHits.filter((p) => !PROJECT_HISTORY_PHRASES.includes(p))
        .sort((a, b) => b.length - a.length);
      const matchedTerms = [...new Set([
        ...historyPhraseHits,
        ...otherPhraseHits,
        ...termHits
      ])].slice(0, 8);

      windows.push({
        excerpt,
        matchedTerms,
        score,
        startOffset: start,
        endOffset: end
      });
    }
  }

  // Deduplicate by content overlap within the same artifact
  windows.sort((a, b) => b.score - a.score);
  const unique = [];
  for (const w of windows) {
    let overlap = false;
    for (const u of unique) {
      const overlapStart = Math.max(w.startOffset, u.startOffset);
      const overlapEnd = Math.min(w.endOffset, u.endOffset);
      if (overlapStart < overlapEnd) {
        const overlapLen = overlapEnd - overlapStart;
        const wLen = w.endOffset - w.startOffset;
        const uLen = u.endOffset - u.startOffset;
        if (overlapLen / Math.min(wLen, uLen) > 0.5) { overlap = true; break; }
      }
    }
    if (!overlap) unique.push(w);
  }

  return unique.slice(0, maxWindows).sort((a, b) => b.score - a.score);
}

/**
 * Compute retrieval confidence from a set of evidence windows.
 */
function computeConfidence(windows) {
  if (!windows || windows.length === 0) {
    return { level: "low", reason: "No matching evidence windows found." };
  }

  const topScore = windows[0]?.score || 0;
  const sourceCount = new Set(windows.map((w) => w.artifactId)).size;
  const totalScore = windows.reduce((s, w) => s + w.score, 0);
  const corroboratingPairs = windows.filter((w) => w.score >= 5).length;

  // High confidence: strong corroboration across independent sources
  if (sourceCount >= 3 && corroboratingPairs >= 3) {
    return { level: "high", reason: `Corroborated across ${sourceCount} independent recovered conversations.` };
  }
  if (topScore >= 10 && sourceCount >= 2 && windows.length >= 3) {
    return { level: "high", reason: `${windows.length} evidence windows across ${sourceCount} recovered conversations.` };
  }

  // Medium: single strong source, or multiple weak sources
  if (sourceCount >= 2 && windows.length >= 2) {
    return { level: "medium", reason: `${sourceCount} recovered conversations mention the topic.` };
  }
  if (topScore >= 5 && windows.length >= 1) {
    return { level: "medium", reason: `Evidence found in ${sourceCount} recovered conversation(s).` };
  }

  return { level: "low", reason: "Limited matching evidence found." };
}

module.exports = {
  searchArtifacts,
  loadSourceContent,
  extractRelevantSnippet,
  extractEvidenceWindows,
  computeConfidence,
  scoreText,
  scorePhrases,
  tokenize,
  expandQueryTerms,
  artifactEvidenceContent,
  PROJECT_HISTORY_PHRASES
};
