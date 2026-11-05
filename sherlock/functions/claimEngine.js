const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const crypto = require("crypto");

const CLAIM_STATUSES = Object.freeze([
  "confirmed", "supported", "likely", "possible",
  "disputed", "contradicted", "unknown"
]);

const CLAIM_RELATIONSHIP_TYPES = Object.freeze([
  "supports", "contradicts", "depends_on", "derived_from",
  "duplicates", "refines", "supersedes"
]);

const CLAIM_REVISION_TYPES = Object.freeze([
  "created", "updated", "corrected", "merged", "retired"
]);

function db() {
  return getFirestore();
}

function claimsColl(investigationId) {
  return db()
    .collection("investigations")
    .doc(investigationId)
    .collection("claims");
}

function claimHistoryColl(investigationId, claimId) {
  return claimsColl(investigationId).doc(claimId).collection("history");
}

function claimRelationshipsColl(investigationId) {
  return db()
    .collection("investigations")
    .doc(investigationId)
    .collection("claimRelationships");
}

function claimId(text) {
  return `claim_${crypto.createHash("sha256").update(String(text || "").toLowerCase().trim()).digest("hex").slice(0, 16)}`;
}

/* ------------------------------------------------------------------ */
/*  Claim Creation                                                     */
/* ------------------------------------------------------------------ */

async function createClaim({
  investigationId,
  statement,
  confidence,
  findings = [],
  evidenceIds = [],
  questions = [],
  specialists = [],
  domain = "overall",
  metadata = {}
}) {
  if (!statement || statement.length < 10) {
    throw new Error("Claim statement must be at least 10 characters.");
  }

  const claimId_ = claimId(statement);
  const existing = await claimsColl(investigationId).doc(claimId_).get();
  if (existing.exists) {
    logger.info("CLAIM_EXISTS", { investigationId, claimId: claimId_ });
    return { id: claimId_, ...existing.data(), alreadyExisted: true };
  }

  const claim = {
    claimId: claimId_,
    statement: statement.trim(),
    confidence: confidence != null ? Math.max(0, Math.min(1, Number(confidence))) : 0.5,
    status: confidenceToStatus(confidence),
    domain: domain || "overall",
    findings: findings || [],
    evidenceIds: evidenceIds || [],
    questions: questions || [],
    specialists: specialists || [],
    metadata: metadata || {},
    revisionCount: 1,
    currentRevision: "created",
    createdAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp()
  };

  await claimsColl(investigationId).doc(claimId_).set(claim);

  // Record revision 1
  await claimHistoryColl(investigationId, claimId_).doc("rev_1").set({
    revision: 1,
    revisionType: "created",
    statement: claim.statement,
    confidence: claim.confidence,
    status: claim.status,
    findings: claim.findings,
    evidenceIds: claim.evidenceIds,
    questions: claim.questions,
    createdAt: FieldValue.serverTimestamp()
  });

  logger.info("CLAIM_CREATED", { investigationId, claimId: claimId_, statement: statement.slice(0, 80) });
  return { ...claim, alreadyExisted: false };
}

/* ------------------------------------------------------------------ */
/*  Claim Revision                                                     */
/* ------------------------------------------------------------------ */

async function updateClaim(investigationId, claimId, updates) {
  const ref = claimsColl(investigationId).doc(claimId);
  const existing = await ref.get();
  if (!existing.exists) throw new Error(`CLAIM_NOT_FOUND: ${claimId}`);

  const current = existing.data();
  const revision = (current.revisionCount || 0) + 1;

  // Determine revision type
  let revisionType = "updated";
  if (updates.retired === true) revisionType = "retired";
  else if (updates.mergeInto) revisionType = "merged";
  else if (updates.confidence != null && Number(updates.confidence) < Number(current.confidence)) revisionType = "corrected";

  const updated = {
    ...current,
    ...updates,
    revisionCount: revision,
    currentRevision: revisionType,
    updatedAt: FieldValue.serverTimestamp()
  };

  // Recompute status if confidence changed
  if (updates.confidence != null) {
    updated.confidence = Math.max(0, Math.min(1, Number(updates.confidence)));
    updated.status = confidenceToStatus(updated.confidence);
  }

  await ref.set(updated);

  // Record revision
  await claimHistoryColl(investigationId, claimId).doc(`rev_${revision}`).set({
    revision,
    revisionType,
    statement: updated.statement,
    confidence: updated.confidence,
    status: updated.status,
    findings: updated.findings || current.findings,
    evidenceIds: updated.evidenceIds || current.evidenceIds,
    questions: updated.questions || current.questions,
    previousConfidence: current.confidence,
    previousStatus: current.status,
    createdAt: FieldValue.serverTimestamp()
  });

  logger.info("CLAIM_UPDATED", { investigationId, claimId, revision, revisionType });
  return { ...updated, previousVersion: current };
}

/* ------------------------------------------------------------------ */
/*  Claim Retrieval                                                    */
/* ------------------------------------------------------------------ */

async function getClaim(investigationId, claimId) {
  const doc = await claimsColl(investigationId).doc(claimId).get();
  return doc.exists ? { id: doc.id, ...doc.data() } : null;
}

async function getClaims(investigationId, options = {}) {
  let query = claimsColl(investigationId);

  if (options.status) {
    query = query.where("status", "==", options.status);
  }
  if (options.domain) {
    query = query.where("domain", "==", options.domain);
  }

  if (options.limit) {
    query = query.limit(options.limit);
  }

  const snapshot = await query.orderBy("createdAt", "desc").get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function getClaimHistory(investigationId, claimId) {
  const snapshot = await claimHistoryColl(investigationId, claimId)
    .orderBy("revision", "asc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

/* ------------------------------------------------------------------ */
/*  Claim Relationships                                                */
/* ------------------------------------------------------------------ */

async function relateClaims(investigationId, sourceClaimId, targetClaimId, relationshipType, metadata = {}) {
  if (!CLAIM_RELATIONSHIP_TYPES.includes(relationshipType)) {
    throw new Error(`INVALID_RELATIONSHIP: "${relationshipType}". Valid: ${CLAIM_RELATIONSHIP_TYPES.join(", ")}`);
  }

  const edgeId = `${sourceClaimId}_${relationshipType}_${targetClaimId}`;
  const ref = claimRelationshipsColl(investigationId).doc(edgeId);
  const existing = await ref.get();
  if (existing.exists) return { id: edgeId, ...existing.data(), alreadyExisted: true };

  const edge = {
    edgeId,
    sourceClaimId,
    targetClaimId,
    relationshipType,
    metadata: metadata || {},
    createdAt: FieldValue.serverTimestamp()
  };

  await ref.set(edge);
  logger.info("CLAIM_RELATIONSHIP", { investigationId, sourceClaimId, targetClaimId, relationshipType });
  return edge;
}

async function getClaimRelationships(investigationId, claimId) {
  const [outgoing, incoming] = await Promise.all([
    claimRelationshipsColl(investigationId)
      .where("sourceClaimId", "==", claimId)
      .get(),
    claimRelationshipsColl(investigationId)
      .where("targetClaimId", "==", claimId)
      .get()
  ]);

  return {
    outgoing: outgoing.docs.map((d) => ({ id: d.id, ...d.data() })),
    incoming: incoming.docs.map((d) => ({ id: d.id, ...d.data() }))
  };
}

/* ------------------------------------------------------------------ */
/*  Claim Confidence                                                   */
/* ------------------------------------------------------------------ */

function confidenceToStatus(confidence) {
  if (confidence == null) return "unknown";
  if (confidence >= 0.85) return "confirmed";
  if (confidence >= 0.65) return "supported";
  if (confidence >= 0.45) return "likely";
  if (confidence >= 0.25) return "possible";
  return "unknown";
}

function statusToLabel(status) {
  const labels = {
    confirmed: "Confirmed",
    supported: "Supported",
    likely: "Likely",
    possible: "Possible",
    disputed: "Disputed",
    contradicted: "Contradicted",
    unknown: "Unknown"
  };
  return labels[status] || status;
}

async function computeClaimConfidence(investigationId, claimId, evidenceWeights) {
  const claim = await getClaim(investigationId, claimId);
  if (!claim) return null;

  const findings = claim.findings || [];
  const evidenceIds = claim.evidenceIds || [];
  if (findings.length === 0 && evidenceIds.length === 0) {
    return { score: 0.1, status: "unknown", factors: { reason: "No supporting findings or evidence" } };
  }

  // Gather evidence weights for supporting evidence
  const weights = Object.values(evidenceWeights || {}).filter((w) => w != null);
  const avgEvidenceWeight = weights.length > 0
    ? weights.reduce((a, b) => a + b, 0) / weights.length
    : 0.5;

  // Corroboration: more sources → higher confidence
  const sourceCount = new Set([...findings, ...evidenceIds]).size;
  const corroborationFactor = Math.min(sourceCount / 5, 1);

  // Contradiction penalty from relationships
  const rels = await getClaimRelationships(investigationId, claimId);
  const contradictionCount = [...rels.outgoing, ...rels.incoming]
    .filter((r) => r.relationshipType === "contradicts").length;
  const contradictionPenalty = Math.min(contradictionCount * 0.15, 0.45);

  // Source diversity
  const specialists = claim.specialists || [];
  const diversityFactor = Math.min(specialists.length / 3, 1);

  // Final score
  const baseScore = avgEvidenceWeight * 0.5 + corroborationFactor * 0.3 + diversityFactor * 0.2;
  const adjustedScore = Math.max(0.05, Math.min(0.98, baseScore - contradictionPenalty));

  const score = Math.round(adjustedScore * 100) / 100;
  const status = confidenceToStatus(score);

  return {
    score,
    status,
    statusLabel: statusToLabel(status),
    factors: {
      evidenceWeight: Math.round(avgEvidenceWeight * 100) / 100,
      corroboration: Math.round(corroborationFactor * 100) / 100,
      sourceDiversity: Math.round(diversityFactor * 100) / 100,
      contradictionPenalty: Math.round(contradictionPenalty * 100) / 100
    }
  };
}

async function recomputeAllClaimConfidence(investigationId) {
  const allClaims = await getClaims(investigationId);
  const weightsSnap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("evidenceWeights")
    .get();
  const evidenceWeights = weightsSnap.exists ? weightsSnap.data().weights || {} : {};

  let updated = 0;
  for (const claim of allClaims) {
    const result = await computeClaimConfidence(investigationId, claim.claimId || claim.id, evidenceWeights);
    if (result && result.score !== claim.confidence) {
      await updateClaim(investigationId, claim.claimId || claim.id, { confidence: result.score });
      updated++;
    }
  }

  logger.info("CLAIM_CONFIDENCE_RECOMPUTED", { investigationId, total: allClaims.length, updated });
  return { total: allClaims.length, updated };
}

/* ------------------------------------------------------------------ */
/*  Claim Discovery from Findings                                      */
/* ------------------------------------------------------------------ */

async function generateClaimsFromFindings(investigationId, findings) {
  const claimResults = [];
  for (const f of findings) {
    if (!f.summary || f.summary.length < 15) continue;

    try {
      const result = await createClaim({
        investigationId,
        statement: f.summary,
        confidence: f.confidence != null ? Number(f.confidence) : 0.5,
        findings: [f.id],
        evidenceIds: f.evidenceIds || [],
        questions: f.questionId ? [f.questionId] : [],
        specialists: f.agent ? [f.agent] : [],
        domain: f.domain || f.category || "overall"
      });
      claimResults.push(result);

      // Link claim back to investigation graph
      try {
        const graph = require("./investigationGraph");
        const existingNode = await graph.getNode(investigationId, result.claimId);
        if (!existingNode || !existingNode.alreadyExisted) {
          await graph.addNode(investigationId, result.claimId, "report", result.statement.slice(0, 80), {
            claimId: result.claimId,
            statement: result.statement,
            confidence: result.confidence,
            status: result.status
          });
          await graph.addEdge(investigationId, `edge_finding_${f.id}_claim`, f.id || `finding_${Date.now()}`, result.claimId, "feeds_into");
        }
      } catch (graphErr) {
        logger.warn("CLAIM_GRAPH_LINK_FAILED", { error: graphErr.message });
      }
    } catch (err) {
      logger.warn("CLAIM_GEN_SKIP", { findingId: f.id, error: err.message });
    }
  }
  return claimResults;
}

async function getClaimCount(investigationId) {
  const snapshot = await claimsColl(investigationId).get();
  return snapshot.size;
}

async function getClaimSummary(investigationId) {
  const all = await getClaims(investigationId);
  return {
    total: all.length,
    byStatus: all.reduce((acc, c) => {
      acc[c.status] = (acc[c.status] || 0) + 1;
      return acc;
    }, {}),
    byDomain: all.reduce((acc, c) => {
      acc[c.domain] = (acc[c.domain] || 0) + 1;
      return acc;
    }, {}),
    averageConfidence: all.length > 0
      ? Math.round(all.reduce((s, c) => s + (c.confidence || 0), 0) / all.length * 100) / 100
      : null
  };
}

module.exports = {
  createClaim,
  updateClaim,
  getClaim,
  getClaims,
  getClaimHistory,
  relateClaims,
  getClaimRelationships,
  computeClaimConfidence,
  recomputeAllClaimConfidence,
  generateClaimsFromFindings,
  getClaimCount,
  getClaimSummary,
  confidenceToStatus,
  statusToLabel,
  CLAIM_STATUSES,
  CLAIM_RELATIONSHIP_TYPES,
  CLAIM_REVISION_TYPES
};
