/**
 * SHERLOCK PROTOTYPE — noun summaries with worthiness-based materialization.
 *
 * Narrow Chronos prototype: canonical evidence → nouns → normalized noun
 * universe → SUM/NOVEL weights → two-layer persistence. Deliberately isolated
 * and replaceable; permanent Chronos belongs in ERIE.
 *
 * TWO-LAYER PERSISTENCE CONTRACT:
 *   EXISTENCE IS UNIVERSAL. Every discovered normalized noun is represented
 *   in a compact, sharded manifest (nounManifests) — never truncated by
 *   frequency, worthiness, or top-N.
 *   MATERIALIZATION IS EARNED. Only nouns that qualify through SUM OR NOVEL
 *   (or explicit demand) get full individual noun-summary documents with
 *   bounded evidence routing. An unmaterialized noun is NOT discarded.
 *
 * COUNT CONTRACT:
 *   occurrenceCount — observed noun occurrences across canonical evidence.
 *   evidenceCount   — distinct canonical artifacts where observed.
 *   Never mixed in one field; raw counts remain authoritative.
 *
 * DUAL-WEIGHT CONTRACT (SUM / NOVEL):
 *   sumScore  = round4( 0.5 * (occurrenceCount / maxOccurrence)
 *                     + 0.5 * (evidenceCount / N) )   — range [0, 1]
 *   novelScore = round4( log((N + 1) / (evidenceCount + 1)) )
 *   Independent fields. NO combined master score. NOVEL = statistical
 *   distinctiveness in this case, never "importance".
 *
 * WORTHINESS RULE (derived from measured live distributions — see report):
 *   SUM-qualified:  sumScore >= P95(sumScore) over the case.
 *   NOVEL-qualified: novelScore > 0 AND occurrenceCount >= 2 AND
 *       occurrenceCount >= 2 * evidenceCount (observed at least twice and
 *       recurring within its evidence region).
 *   measured on the live 41,892-noun case: the inverse-prevalence NOVEL
 *   distribution is a cliff (P50 == P99; 61% of nouns are single-evidence
 *   noise), so no percentile band can discriminate; the concentration floor
 *   is the smallest defensible distinctiveness rule that still auto-
 *   materializes narrow-region proper nouns (e.g. occurrence 2/evidence 1).
 *   worthy = SUM-qualified OR NOVEL-qualified. Never SUM + NOVEL.
 *
 * MATERIALIZATION REASONS (operational provenance, not importance):
 *   automatic_sum | automatic_novel | demand — recorded as an array.
 *   Demand-materialized nouns stay materialized while they continue to exist
 *   in canonical evidence (no usage counters, no maturity levels).
 *
 * COUNT/EXISTENCE INVARIANT at READY:
 *   existenceNounCount == discoveredNounCount.
 *   materializedNounCount <= discoveredNounCount by design.
 */

const crypto = require("crypto");
const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { readProjectArtifacts } = require("./artifactReader");
const { writeBatchesBySize } = require("./firestoreBatch");
const { evaluateSourceSignals } = require("./sherlockReadiness");

const TYPE = "sherlock_noun_summary_prototype";
const NOUN_SCHEMA_VERSION = 3;
const MANIFEST_SCHEMA_VERSION = 1;

const STATUS_NOT_STARTED = "not_started";
const STATUS_BUILDING = "building";
const STATUS_READY = "ready";
const STATUS_FAILED = "failed";

// Per-noun materialized evidence routing bound (identifiers only).
const EVIDENCE_REF_CAP = 20;
// Per-noun existence-manifest routing bound (identifiers only, compact).
const MANIFEST_REF_CAP = 2;
// Upper bound on question nouns resolved through the index per chat request.
const LOOKUP_NOUN_CAP = 8;
// Score precision: scores are rounded to 4 decimals so identical rebuilds
// never churn documents with meaningless floating-point drift.
const SCORE_PRECISION = 4;
// Existence manifest shard byte budget (Firestore doc limit is 1 MiB; this
// stays far below it while keeping shard reads cheap).
const MANIFEST_BYTE_BUDGET = 200000;
// Worthiness rule parameters (see header). Percentile band for SUM and the
// NOVEL concentration floor.
const SUM_PERCENTILE = 0.95;
const NOVEL_MIN_OCCURRENCE = 2;
const NOVEL_CONCENTRATION_FACTOR = 2;

const REASON_SUM = "automatic_sum";
const REASON_NOVEL = "automatic_novel";
const REASON_DEMAND = "demand";

// Function words excluded from common-noun extraction (closed set). Includes
// pronouns, determiners, prepositions, conjunctions, auxiliaries, and the
// most common verbs/adjectives — no ontology, no semantic merging.
const FUNCTION_WORDS = new Set(`
a an the this that these those my your his her its our their our your
i you he she we they me him us them who whom whose what which where when why how
is are was were be been being am do does did done doing have has had having
will would shall should can could may might must not no nor or and but if then else
of in on at to for from with by about into over under above below between among
through during before after up down out off again further once here there all
any both each few more most other some such only own same so than too very
just also not very much many lot lots thing things way ways time times
one two three day days week weeks month months year years get got getting
make makes made making know knows knew knowing say says said saying see sees
saw seeing think thinks thought thinking want wants wanted wanting go goes
going went gone come comes came coming take takes took taking tell tells told
use uses used using work works worked working start starts started starting
help helps helped helping look looks looked looking find finds found finding
give gives gave given need needs needed let put set ask asked asking
about above across after again against all almost alone along already also
although always among an and another any anybody anyone anything anywhere are
around as at away back be because been before being below between both but by
can cannot could course did different do does done down during each either else
end enough even ever every everyone everything everywhere few first for former
from further get go going got had has have he her here hers herself him himself
his how however if in into is it its itself just last least less like likely
lot made make many may me mean might more moreover most mostly much must my
near never new next no nobody none nor not nothing now nowhere of off often
old on once one only onto or other others our ours ourselves out over own per
perhaps quite rather really right same say says see seems seem seen several
shall she should since so some somebody someone something sometimes somewhere
still such sure than that the their theirs them themselves then there therefore
these they this those though through thus till to too toward towards under until
unto up upon us use used using usually very via want was we well were what
whatever when whence whenever where whereas wherever whether which while whither
who whoever whom whose why will with within without would yet you your yours
yourself yourselves yes maybe perhaps probably really actually basically
sherlock watson chronos theco lestrade smith wiggins watson
`.split(/\s+/).filter(Boolean));

// Words that look capitalized but are structural/noise.
const PROPER_NOUN_EXCLUSIONS = new Set(`
i okay ok yeah yes no hey hi oh uh um hm lol omg pls plz
the a an and or of in on at to for with from by
`.split(/\s+/).filter(Boolean));

const PROPER_PHRASE_MAX_WORDS = 4;
const COMMON_NOUN_MIN_LEN = 3;
const PROPER_NOUN_MIN_LEN = 2;

function roundScore(value) {
  return Math.round(Number(value) * 10 ** SCORE_PRECISION) / 10 ** SCORE_PRECISION;
}

function contentHash(value) {
  return crypto.createHash("sha256").update(JSON.stringify(value)).digest("hex").slice(0, 24);
}

/**
 * Extract nouns (common + proper) from a text deterministically.
 */
function extractNouns(text) {
  const source = String(text || "");
  const tokenMatches = [...source.matchAll(/[A-Za-z][A-Za-z'-]*/g)];
  const tokens = tokenMatches.map((m) => ({ token: m[0], index: m.index }));
  if (!tokens.length) return new Map();

  const out = new Map();
  const bump = (normalized, display, count = 1) => {
    const existing = out.get(normalized);
    if (existing) {
      existing.count += count;
      if (!existing.noun) existing.noun = display;
    } else {
      out.set(normalized, { noun: display, count });
    }
  };

  const gapIsClean = (a, b) => /^[\s'-]+$/.test(source.slice(a.index + a.token.length, b.index));

  let i = 0;
  while (i < tokens.length) {
    const { token } = tokens[i];
    const isCap = /^[A-Z]/.test(token);

    if (isCap && !PROPER_NOUN_EXCLUSIONS.has(token.toLowerCase())) {
      let phrase = [token];
      let j = i + 1;
      while (
        j < tokens.length &&
        phrase.length < PROPER_PHRASE_MAX_WORDS &&
        /^[A-Z]/.test(tokens[j].token) &&
        !PROPER_NOUN_EXCLUSIONS.has(tokens[j].token.toLowerCase()) &&
        gapIsClean(tokens[j - 1], tokens[j])
      ) {
        phrase.push(tokens[j].token);
        j++;
      }
      const phraseText = phrase.join(" ");
      const normalized = phraseText.toLowerCase();
      if (normalized.length >= PROPER_NOUN_MIN_LEN && !FUNCTION_WORDS.has(normalized)) {
        bump(normalized, phraseText);
        i = j;
        continue;
      }
    }

    const lower = token.toLowerCase();
    if (lower.length >= COMMON_NOUN_MIN_LEN && !FUNCTION_WORDS.has(lower)) {
      bump(lower, token);
    }
    i++;
  }
  return out;
}

/**
 * Normalize a user question into candidate nouns for index lookup.
 */
function resolveQuestionNouns(question) {
  const map = extractNouns(question);
  return [...map.entries()]
    .sort((a, b) => b[1].count - a[1].count)
    .slice(0, LOOKUP_NOUN_CAP)
    .map(([normalizedNoun, info]) => ({ normalizedNoun, noun: info.noun }));
}

/**
 * Pure aggregation: artifact records -> complete noun summary map with
 * independent SUM and NOVEL weights. No frequency admission ceiling.
 */
function aggregateNounSummary(records) {
  const perNoun = new Map();
  let totalOccurrences = 0;
  let processedRecords = 0;

  for (const record of records) {
    const data = record.data || {};
    const content = [data.extractedContent, data.searchableContent, data.preview]
      .filter(Boolean)
      .join("\n");
    if (!content.trim()) continue;
    processedRecords++;
    const nouns = extractNouns(content);
    if (!nouns.size) continue;
    for (const [normalizedNoun, info] of nouns) {
      let entry = perNoun.get(normalizedNoun);
      if (!entry) {
        entry = { noun: info.noun, occurrenceTotal: 0, perArtifact: new Map() };
        perNoun.set(normalizedNoun, entry);
      }
      entry.occurrenceTotal += info.count;
      entry.perArtifact.set(record.id, (entry.perArtifact.get(record.id) || 0) + info.count);
    }
    totalOccurrences += nouns.size ? [...nouns.values()].reduce((s, v) => s + v.count, 0) : 0;
  }

  const N = Math.max(1, processedRecords);
  let maxOccurrence = 0;
  for (const entry of perNoun.values()) {
    if (entry.occurrenceTotal > maxOccurrence) maxOccurrence = entry.occurrenceTotal;
  }

  const nouns = new Map();
  for (const [normalizedNoun, entry] of perNoun) {
    const evidenceCount = entry.perArtifact.size;
    const sumScore = roundScore(
      0.5 * (entry.occurrenceTotal / Math.max(1, maxOccurrence)) +
      0.5 * (evidenceCount / N)
    );
    const novelScore = roundScore(Math.log((N + 1) / (evidenceCount + 1)));
    const evidenceRefs = [...entry.perArtifact.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, EVIDENCE_REF_CAP)
      .map(([artifactId]) => artifactId);
    nouns.set(normalizedNoun, {
      noun: entry.noun,
      normalizedNoun,
      occurrenceCount: entry.occurrenceTotal,
      evidenceCount,
      sumScore,
      novelScore,
      evidenceRefs
    });
  }

  return {
    nouns,
    totalOccurrences,
    processedRecords,
    evidenceRecords: processedRecords,
    maxOccurrence
  };
}

/**
 * Corpus-relative worthiness classification. Returns the per-noun
 * materialization reasons and the derived SUM threshold.
 * worthy = SUM-qualified OR NOVEL-qualified (never combined).
 */
function classifyWorthiness(nouns) {
  const entries = [...nouns.values()];
  const sums = entries.map((n) => n.sumScore).sort((a, b) => a - b);
  const sumThreshold = sums.length
    ? sums[Math.min(sums.length - 1, Math.floor(sums.length * SUM_PERCENTILE))]
    : 0;
  const reasons = new Map();
  for (const noun of entries) {
    const list = [];
    // Strictly above the band floor: a degenerate corpus where many nouns tie
    // at the threshold must not admit them all through the SUM band.
    if (noun.sumScore > sumThreshold) list.push(REASON_SUM);
    if (
      noun.novelScore > 0 &&
      noun.occurrenceCount >= NOVEL_MIN_OCCURRENCE &&
      noun.occurrenceCount >= NOVEL_CONCENTRATION_FACTOR * noun.evidenceCount
    ) {
      list.push(REASON_NOVEL);
    }
    reasons.set(noun.normalizedNoun, list);
  }
  return { reasons, sumThreshold };
}

/**
 * Pack the complete noun universe into deterministic compact manifest shards.
 * Records: { n: normalized, d: display, o: occurrenceCount, e: evidenceCount,
 * r: [up to MANIFEST_REF_CAP best artifact ids] }. Shards are filled in
 * normalized-noun order up to the byte budget — deterministic given
 * deterministic content. Returns shard docs + a meta doc for binary-search
 * lookup.
 */
function buildExistenceManifests(nouns) {
  const sorted = [...nouns.entries()].sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
  const shards = [];
  let current = [];
  let currentBytes = 0;
  let count = 0;
  let firstNoun = null;

  const flush = () => {
    if (!current.length) return;
    const shardId = `shard_${String(shards.length).padStart(4, "0")}`;
    const payload = { records: current, schemaVersion: MANIFEST_SCHEMA_VERSION };
    shards.push({
      shard: shardId,
      first: firstNoun,
      last: current[current.length - 1].n,
      count,
      payload,
      hash: contentHash(payload)
    });
    current = [];
    currentBytes = 0;
    count = 0;
    firstNoun = null;
  };

  for (const [normalizedNoun, info] of sorted) {
    const record = {
      n: normalizedNoun,
      d: info.noun,
      o: info.occurrenceCount,
      e: info.evidenceCount,
      r: info.evidenceRefs.slice(0, MANIFEST_REF_CAP)
    };
    const bytes = Buffer.byteLength(JSON.stringify(record));
    if (current.length > 0 && currentBytes + bytes > MANIFEST_BYTE_BUDGET) flush();
    if (!current.length) firstNoun = normalizedNoun;
    current.push(record);
    currentBytes += bytes;
    count++;
  }
  flush();

  const metaPayload = { shards: shards.map((s) => ({ shard: s.shard, first: s.first, last: s.last, count: s.count })), schemaVersion: MANIFEST_SCHEMA_VERSION };
  return {
    shards,
    meta: { shards: metaPayload.shards, schemaVersion: MANIFEST_SCHEMA_VERSION, hash: contentHash(metaPayload) },
    existenceNounCount: sorted.length
  };
}

function stateRef(db, uid, projectId) {
  return db.collection("users").doc(uid).collection("projects").doc(projectId)
    .collection("state").doc("nounSummary");
}

function nounRef(db, uid, projectId, normalizedNoun) {
  return db.collection("users").doc(uid).collection("projects").doc(projectId)
    .collection("nounSummaries").doc(normalizedNoun);
}

function manifestRef(db, uid, projectId, shardId) {
  return db.collection("users").doc(uid).collection("projects").doc(projectId)
    .collection("nounManifests").doc(shardId);
}

async function readNounState(db, uid, projectId) {
  const snapshot = await stateRef(db, uid, projectId).get();
  return snapshot.exists ? snapshot.data() : null;
}

/**
 * Deterministic rebuild with worthiness-based materialization.
 * Persists: (1) the complete existence universe as compact shards, (2) full
 * noun documents only for SUM/NOVEL-qualified nouns, preserving
 * demand-materialized nouns while they exist. Unchanged shards/materialized
 * docs are not rewritten (content-hash comparison). Safe to rerun; never
 * accumulates. Refuses to build while sources are still indexing/failed.
 */
async function buildNounSummary({ db = getFirestore(), uid, projectId, caseId = null, signalStatuses = null }) {
  if (!uid || !projectId) {
    throw Object.assign(new Error("A project is required."), { code: "INVALID_PROJECT" });
  }
  const projectBase = db.collection("users").doc(uid).collection("projects").doc(projectId);
  const logger = require("firebase-functions").logger;

  let readiness;
  if (signalStatuses) {
    readiness = evaluateSourceSignals(signalStatuses);
  } else {
    const snapshot = await projectBase.collection("sourceSignals").limit(50).get().catch(() => null);
    readiness = evaluateSourceSignals((snapshot?.docs || []).map((doc) => ({ id: doc.id, ...doc.data() })));
  }
  if (!readiness.ready) {
    return { started: false, skipped: "not_ready", state: readiness.state };
  }

  const existing = await readNounState(db, uid, projectId);
  const buildingSince = existing?.status === STATUS_BUILDING && existing?.updatedAt
    ? (typeof existing.updatedAt.toMillis === "function" ? existing.updatedAt.toMillis() : 0)
    : 0;
  if (buildingSince && Date.now() - buildingSince < 120000) {
    return { started: false, skipped: "already_building", state: STATUS_BUILDING };
  }

  const startedAt = Date.now();
  await stateRef(db, uid, projectId).set({
    type: TYPE,
    status: STATUS_BUILDING,
    userId: uid,
    projectId,
    caseId: caseId || null,
    schemaVersion: NOUN_SCHEMA_VERSION,
    startedAt: new Date(),
    updatedAt: new Date()
  }, { merge: true });

  try {
    const artifactRecords = await readProjectArtifacts(projectBase);
    const { nouns, totalOccurrences, processedRecords, evidenceRecords, maxOccurrence } = aggregateNounSummary(artifactRecords);
    const discoveredNounCount = nouns.size;
    const { reasons, sumThreshold } = classifyWorthiness(nouns);
    const { shards, meta, existenceNounCount } = buildExistenceManifests(nouns);

    logger.info("NOUN_BUILD_STARTED", {
      caseId: caseId || null,
      projectId,
      evidenceRecordCount: artifactRecords.length,
      recordsWithContent: processedRecords,
      discoveredNounCount,
      sumThreshold
    });

    // Read existing state of both layers for content-hash minimization and
    // stale removal.
    const existingManifestSnap = await projectBase.collection("nounManifests").get().catch(() => null);
    const existingManifests = new Map((existingManifestSnap?.docs || []).map((d) => [d.id, d.data()]));
    const existingNounSnap = await projectBase.collection("nounSummaries").get().catch(() => null);
    const existingNounDocs = new Map((existingNounSnap?.docs || []).map((d) => [d.id, d.data()]));

    const operations = [];
    let firestoreWriteCount = 0;

    const queueSet = (ref, data) => {
      operations.push({ type: "set", ref, data });
      firestoreWriteCount++;
    };
    const queueDelete = (ref) => {
      operations.push({ type: "delete", ref });
      firestoreWriteCount++;
    };

    // Existence layer: write only shards whose deterministic content changed.
    for (const shard of shards) {
      const existingShard = existingManifests.get(shard.shard);
      if (existingShard?.contentHash === shard.hash) continue;
      queueSet(manifestRef(db, uid, projectId, shard.shard), {
        type: TYPE,
        shard: shard.shard,
        records: shard.payload.records,
        schemaVersion: MANIFEST_SCHEMA_VERSION,
        contentHash: shard.hash,
        updatedAt: new Date()
      });
    }
    const existingMeta = existingManifests.get("_meta");
    if (existingMeta?.contentHash !== meta.hash) {
      queueSet(manifestRef(db, uid, projectId, "_meta"), {
        type: TYPE,
        shards: meta.shards,
        schemaVersion: MANIFEST_SCHEMA_VERSION,
        contentHash: meta.hash,
        updatedAt: new Date()
      });
    }

    // Materialized layer: worthy nouns get full docs; demand-preserved nouns
    // stay while they exist; stale/auto-unworthy docs are deleted.
    const demandPreserved = [];
    const wantedMaterialized = new Set();
    const finalReasons = new Map();
    const now = new Date();
    for (const [normalizedNoun, info] of nouns) {
      const reasonList = reasons.get(normalizedNoun) || [];
      const existingDoc = existingNounDocs.get(normalizedNoun);
      const previousReasons = Array.isArray(existingDoc?.materializationReason) ? existingDoc.materializationReason : [];
      if (!reasonList.length && previousReasons.includes(REASON_DEMAND)) {
        reasonList.push(REASON_DEMAND);
        demandPreserved.push(normalizedNoun);
      }
      if (!reasonList.length) continue;
      finalReasons.set(normalizedNoun, reasonList);
      wantedMaterialized.add(normalizedNoun);
      // updatedAt is build metadata, never content: it must not participate
      // in the identity hash or identical rebuilds would rewrite every doc.
      const docData = {
        type: TYPE,
        noun: info.noun,
        normalizedNoun,
        occurrenceCount: info.occurrenceCount,
        evidenceCount: info.evidenceCount,
        sumScore: info.sumScore,
        novelScore: info.novelScore,
        evidenceRefs: info.evidenceRefs,
        materializationReason: reasonList,
        caseId: caseId || null,
        schemaVersion: NOUN_SCHEMA_VERSION
      };
      const hash = contentHash(docData);
      if (existingDoc?.contentHash === hash) continue;
      queueSet(nounRef(db, uid, projectId, normalizedNoun), { ...docData, contentHash: hash, updatedAt: now });
    }
    for (const [id] of existingNounDocs) {
      if (!nouns.has(id) || !wantedMaterialized.has(id)) {
        // Noun no longer exists in canonical evidence, or it exists but no
        // longer earns automatic materialization and was never demand-promoted.
        queueDelete(nounRef(db, uid, projectId, id));
      }
    }
    for (const id of existingManifests.keys()) {
      if (id === "_meta") continue;
      if (!shards.some((s) => s.shard === id)) {
        queueDelete(manifestRef(db, uid, projectId, id));
      }
    }

    let loggedBatches = 0;
    const writeStats = await writeBatchesBySize(db, operations, {
      onBatch: (progress) => {
        loggedBatches = progress.batchCount;
        if (progress.batchCount % 10 === 0) {
          logger.info("NOUN_BUILD_PROGRESS", {
            projectId,
            persistedNounCount: progress.opsCompleted,
            batchCount: progress.batchCount
          });
        }
      }
    });

    let automaticSumCount = 0;
    let automaticNovelCount = 0;
    for (const reasonList of finalReasons.values()) {
      if (reasonList.includes(REASON_SUM)) automaticSumCount++;
      if (reasonList.includes(REASON_NOVEL)) automaticNovelCount++;
    }
    const materializedNounCount = finalReasons.size;

    const completedAt = new Date();
    await stateRef(db, uid, projectId).set({
      status: STATUS_READY,
      processedRecords,
      evidenceRecords,
      discoveredNounCount,
      existenceNounCount,
      materializedNounCount,
      automaticSumMaterializedCount: automaticSumCount,
      automaticNovelMaterializedCount: automaticNovelCount,
      demandMaterializedPreservedCount: demandPreserved.length,
      manifestDocumentCount: shards.length + 1,
      totalOccurrences,
      maxOccurrence,
      sumThreshold,
      firestoreWriteCount,
      batchCount: writeStats.batchCount,
      buildStartedAt: startedAt ? new Date(startedAt) : null,
      completedAt,
      updatedAt: completedAt,
      durationMs: Date.now() - startedAt,
      uniqueNouns: FieldValue.delete(),
      uniqueNounsTotal: FieldValue.delete(),
      truncated: FieldValue.delete(),
      truncatedRecords: FieldValue.delete()
    }, { merge: true });

    logger.info("NOUN_BUILD_COMPLETE", {
      projectId,
      discoveredNounCount,
      existenceNounCount,
      materializedNounCount,
      automaticSumMaterializedCount: automaticSumCount,
      automaticNovelMaterializedCount: automaticNovelCount,
      demandMaterializedPreservedCount: demandPreserved.length,
      manifestDocumentCount: shards.length + 1,
      firestoreWriteCount,
      batchCount: writeStats.batchCount,
      durationMs: Date.now() - startedAt
    });

    return {
      started: true,
      status: STATUS_READY,
      processedRecords,
      discoveredNounCount,
      existenceNounCount,
      materializedNounCount,
      automaticSumMaterializedCount: automaticSumCount,
      automaticNovelMaterializedCount: automaticNovelCount,
      demandMaterializedPreservedCount: demandPreserved.length,
      manifestDocumentCount: shards.length + 1,
      firestoreWriteCount,
      totalOccurrences,
      durationMs: Date.now() - startedAt,
      batches: writeStats.batchCount
    };
  } catch (error) {
    await stateRef(db, uid, projectId).set({
      status: STATUS_FAILED,
      failureMessage: String(error.message || error).slice(0, 500),
      failedAt: new Date(),
      updatedAt: new Date()
    }, { merge: true }).catch(() => {});
    throw error;
  }
}

/**
 * Find a noun in the existence manifests. Reads the meta doc, binary-searches
 * the shard range, then reads exactly one shard.
 * Returns null when the noun is not represented.
 */
async function findNounInManifests(db, uid, projectId, normalizedNoun) {
  const metaSnap = await manifestRef(db, uid, projectId, "_meta").get().catch(() => null);
  if (!metaSnap?.exists) return null;
  const shards = Array.isArray(metaSnap.data().shards) ? metaSnap.data().shards : [];
  if (!shards.length) return null;

  let lo = 0;
  let hi = shards.length - 1;
  let shard = null;
  while (lo <= hi) {
    const mid = Math.floor((lo + hi) / 2);
    const candidate = shards[mid];
    if (normalizedNoun < candidate.first) hi = mid - 1;
    else if (normalizedNoun > candidate.last) lo = mid + 1;
    else { shard = candidate; break; }
  }
  if (!shard) return null;
  const shardSnap = await manifestRef(db, uid, projectId, shard.shard).get().catch(() => null);
  if (!shardSnap?.exists) return null;
  const records = Array.isArray(shardSnap.data().records) ? shardSnap.data().records : [];
  const record = records.find((r) => r.n === normalizedNoun);
  if (!record) return null;
  return {
    normalizedNoun,
    noun: record.d || normalizedNoun,
    occurrenceCount: record.o || 0,
    evidenceCount: record.e || 0,
    evidenceRefs: Array.isArray(record.r) ? record.r : []
  };
}

/**
 * Noun-layer retrieval surface for Ask Sherlock.
 *
 * ROUTING CONTRACT: direct noun-identity match outranks global frequency
 * rank. Materialization is NOT required for retrieval: an unmaterialized noun
 * is resolved from the existence manifests, gets its scores recomputed
 * deterministically from the state corpus stats, and is promoted on demand
 * (idempotent: the doc-id write is the single canonical materialized object).
 * Matches are attention-ordered by NOVEL desc then SUM desc — both weights
 * remain visible and independent; there is no combined importance score.
 */
async function lookupNounEvidence({ db = getFirestore(), uid, projectId, questionNouns = [], promote = true }) {
  const state = await readNounState(db, uid, projectId);
  if (!state || state.status !== STATUS_READY) {
    return { ready: false, status: state?.status || STATUS_NOT_STARTED, matches: [] };
  }
  const corpusStats = {
    N: Math.max(1, Number(state.evidenceRecords || state.processedRecords || 0)),
    maxOccurrence: Math.max(1, Number(state.maxOccurrence || 0))
  };
  const matches = [];
  const seen = new Set();
  const promoted = [];
  for (const candidate of questionNouns.slice(0, LOOKUP_NOUN_CAP)) {
    const normalized = String(candidate.normalizedNoun || candidate).toLowerCase();
    if (!normalized || seen.has(normalized)) continue;
    seen.add(normalized);

    const materializedSnap = await nounRef(db, uid, projectId, normalized).get().catch(() => null);
    if (materializedSnap?.exists) {
      const data = materializedSnap.data();
      matches.push({
        normalizedNoun: normalized,
        noun: data.noun || normalized,
        occurrenceCount: data.occurrenceCount || 0,
        evidenceCount: data.evidenceCount || 0,
        sumScore: typeof data.sumScore === "number" ? data.sumScore : null,
        novelScore: typeof data.novelScore === "number" ? data.novelScore : null,
        evidenceRefs: Array.isArray(data.evidenceRefs) ? data.evidenceRefs.slice(0, EVIDENCE_REF_CAP) : [],
        materialized: true,
        materializationReason: Array.isArray(data.materializationReason) ? data.materializationReason : [],
        promoted: false
      });
      continue;
    }

    // Existence-layer resolution — materialization is not required.
    const existence = await findNounInManifests(db, uid, projectId, normalized);
    if (!existence) continue;
    const sumScore = roundScore(
      0.5 * (existence.occurrenceCount / corpusStats.maxOccurrence) +
      0.5 * (existence.evidenceCount / corpusStats.N)
    );
    const novelScore = roundScore(Math.log((corpusStats.N + 1) / (existence.evidenceCount + 1)));
    matches.push({
      normalizedNoun: normalized,
      noun: existence.noun,
      occurrenceCount: existence.occurrenceCount,
      evidenceCount: existence.evidenceCount,
      sumScore,
      novelScore,
      evidenceRefs: existence.evidenceRefs,
      materialized: false,
      materializationReason: [],
      promoted: false
    });

    // Demand-driven promotion: the noun was actually requested, so it earns a
    // full routing object. Idempotent — the doc id is the canonical identity.
    if (promote) {
      const docData = {
        type: TYPE,
        noun: existence.noun,
        normalizedNoun: normalized,
        occurrenceCount: existence.occurrenceCount,
        evidenceCount: existence.evidenceCount,
        sumScore,
        novelScore,
        evidenceRefs: existence.evidenceRefs,
        materializationReason: [REASON_DEMAND],
        caseId: state.caseId || null,
        schemaVersion: NOUN_SCHEMA_VERSION,
        updatedAt: new Date()
      };
      await nounRef(db, uid, projectId, normalized).set({ ...docData, contentHash: contentHash(docData) }).catch(() => {});
      const last = matches[matches.length - 1];
      last.materialized = true;
      last.materializationReason = [REASON_DEMAND];
      last.promoted = true;
      promoted.push(normalized);
    }
  }
  matches.sort((a, b) =>
    (b.novelScore ?? -1) - (a.novelScore ?? -1) ||
    (b.sumScore ?? -1) - (a.sumScore ?? -1)
  );
  return { ready: true, status: STATUS_READY, matches, promoted };
}

module.exports = {
  TYPE,
  NOUN_SCHEMA_VERSION,
  STATUS_NOT_STARTED,
  STATUS_BUILDING,
  STATUS_READY,
  STATUS_FAILED,
  EVIDENCE_REF_CAP,
  MANIFEST_REF_CAP,
  MANIFEST_BYTE_BUDGET,
  LOOKUP_NOUN_CAP,
  SCORE_PRECISION,
  SUM_PERCENTILE,
  NOVEL_MIN_OCCURRENCE,
  NOVEL_CONCENTRATION_FACTOR,
  REASON_SUM,
  REASON_NOVEL,
  REASON_DEMAND,
  FUNCTION_WORDS,
  extractNouns,
  resolveQuestionNouns,
  aggregateNounSummary,
  classifyWorthiness,
  buildExistenceManifests,
  buildNounSummary,
  lookupNounEvidence,
  readNounState,
  findNounInManifests,
  roundScore,
  contentHash
};
