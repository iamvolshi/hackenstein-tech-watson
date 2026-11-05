const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

/**
 * Find claims from completed investigations that are relevant to a new investigation.
 * Compares evidence IDs and query terms to find knowledge overlap.
 */
async function findRelevantExternalClaims(userId, investigationId, evidenceIds = [], query = "", maxResults = 10) {
  // Get all completed investigations for this user
  const invSnap = await db()
    .collection("investigations")
    .where("userId", "==", userId)
    .where("status", "==", "complete")
    .where("progressivePhase", "==", "completed")
    .get();

  const candidates = [];
  for (const doc of invSnap.docs) {
    if (doc.id === investigationId) continue; // Skip current investigation
    const data = doc.data();
    const completedAt = data.completedAt || data.updatedAt;
    candidates.push({ id: doc.id, completedAt });
  }

  if (candidates.length === 0) {
    return { claims: [], sourceCount: 0 };
  }

  // Search claims across candidate investigations
  const allClaims = [];
  for (const candidate of candidates) {
    const claimsSnap = await db()
      .collection("investigations")
      .doc(candidate.id)
      .collection("claims")
      .limit(50)
      .get();

    for (const claimDoc of claimsSnap.docs) {
      const claim = { id: claimDoc.id, ...claimDoc.data(), sourceInvestigationId: candidate.id };
      let score = 0;

      // Score by evidence ID overlap
      if (evidenceIds.length > 0 && claim.evidenceIds) {
        const overlap = claim.evidenceIds.filter((eid) => evidenceIds.includes(eid)).length;
        score += overlap / evidenceIds.length;
      }

      // Score by text similarity
      if (query && claim.statement) {
        const terms = query.toLowerCase().split(/\s+/).filter((t) => t.length > 3);
        const statement = claim.statement.toLowerCase();
        if (terms.length > 0) {
          const matches = terms.filter((t) => statement.includes(t)).length;
          score += (matches / terms.length) * 0.5;
        }
      }

      // Boost high-confidence claims
      if (claim.confidence > 0.7) score += 0.2;

      if (score > 0) {
        allClaims.push({ ...claim, relevanceScore: score });
      }
    }
  }

  allClaims.sort((a, b) => b.relevanceScore - a.relevanceScore);

  return {
    claims: allClaims.slice(0, maxResults),
    sourceCount: candidates.length
  };
}

/**
 * Import external claims into the current investigation.
 * Creates claim copies with provenance pointing back to the source investigation.
 */
async function importExternalClaims(investigationId, externalClaims) {
  const imported = [];
  const claimEngine = require("./claimEngine");

  for (const ext of externalClaims) {
    const result = await claimEngine.createClaim({
      investigationId,
      statement: `[Reused] ${ext.statement}`,
      confidence: ext.confidence * 0.9, // Slight discount for cross-investigation
      findings: ext.findings || [],
      evidenceIds: ext.evidenceIds || [],
      questions: ext.questions || [],
      specialists: ext.specialists || [],
      domain: ext.domain || "overall",
      metadata: {
        sourceInvestigationId: ext.sourceInvestigationId,
        sourceClaimId: ext.claimId || ext.id,
        originalConfidence: ext.confidence,
        importedAt: new Date().toISOString()
      }
    });

    // Record cross-reference
    await db()
      .collection("investigations")
      .doc(investigationId)
      .collection("intelligence")
      .doc("crossInvestigationReferences")
      .collection("references")
      .add({
        localClaimId: result.claimId,
        sourceInvestigationId: ext.sourceInvestigationId,
        sourceClaimId: ext.claimId || ext.id,
        statement: ext.statement,
        confidence: ext.confidence,
        importedAt: FieldValue.serverTimestamp()
      });

    imported.push(result);
  }

  logger.info("EXTERNAL_CLAIMS_IMPORTED", {
    investigationId,
    count: imported.length,
    sources: [...new Set(externalClaims.map((c) => c.sourceInvestigationId))]
  });

  return imported;
}

/**
 * Get cross-investigation reference count for an investigation.
 */
async function getCrossReferenceCount(investigationId) {
  const refsSnap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("crossInvestigationReferences")
    .collection("references")
    .get();

  return refsSnap.size;
}

/**
 * Get all claims that originated from other investigations.
 */
async function getExternalClaims(investigationId) {
  const allClaims = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("claims")
    .get();

  return allClaims.docs
    .map((d) => ({ id: d.id, ...d.data() }))
    .filter((c) => c.metadata?.sourceInvestigationId);
}

module.exports = {
  findRelevantExternalClaims,
  importExternalClaims,
  getCrossReferenceCount,
  getExternalClaims
};
