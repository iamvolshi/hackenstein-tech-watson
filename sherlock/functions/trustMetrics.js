const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

async function computeTrustMetrics(investigationId) {
  const investigation = await db()
    .collection("investigations")
    .doc(investigationId)
    .get()
    .then((d) => d.exists ? d.data() : null);
  if (!investigation) return null;

  const [findingsSn, claimsSn, decisionsSn, evidenceSn, questionsSn] = await Promise.all([
    db().collection("investigations").doc(investigationId).collection("findings").get(),
    db().collection("investigations").doc(investigationId).collection("claims").get(),
    db().collection("investigations").doc(investigationId).collection("decisions").get(),
    db().collection("investigations").doc(investigationId).collection("evidence").get(),
    db().collection("investigations").doc(investigationId).collection("questions").get()
  ]);

  const findings = findingsSn.docs.map((d) => d.data());
  const claims = claimsSn.docs.map((d) => d.data());
  const decisions = decisionsSn.docs.map((d) => d.data());
  const evidence = evidenceSn.docs.map((d) => d.data());
  const questions = questionsSn.docs.map((d) => d.data());

  // 1. Evidence Coverage — what fraction of findings reference evidence
  const findingsWithEvidence = findings.filter((f) => (f.evidenceIds || []).length > 0).length;
  const evidenceCoverage = findings.length > 0 ? findingsWithEvidence / findings.length : null;

  // 2. Claim Coverage — what fraction of findings have corresponding claims
  const claimedFindingIds = new Set();
  for (const c of claims) {
    for (const fid of (c.findings || [])) claimedFindingIds.add(fid);
  }
  const claimCoverage = findings.length > 0 ? claimedFindingIds.size / findings.length : null;

  // 3. Provenance Completeness — how many claims have evidence + specialist attribution
  const claimsWithProvenance = claims.filter((c) =>
    (c.evidenceIds || []).length > 0 && (c.specialists || []).length > 0
  ).length;
  const provenanceCompleteness = claims.length > 0 ? claimsWithProvenance / claims.length : null;

  // 4. Contradiction Resolution — ratio of resolved contradictions
  const contradictoryClaims = claims.filter((c) =>
    ["disputed", "contradicted"].includes(c.status)
  ).length;
  const totalClaimsOfInterest = claims.filter((c) =>
    ["confirmed", "supported", "likely", "possible", "disputed", "contradicted"].includes(c.status)
  ).length;
  const contradictionResolution = totalClaimsOfInterest > 0
    ? 1 - (contradictoryClaims / totalClaimsOfInterest)
    : null;

  // 5. Reasoning Validation Rate
  let reasoningValidated = 0;
  let reasoningTotal = 0;
  try {
    const recSnap = await db()
      .collection("investigations").doc(investigationId)
      .collection("intelligence").doc("recommendationHistory")
      .collection("entries").get();
    reasoningTotal = recSnap.size;
    reasoningValidated = recSnap.docs.filter((d) => d.data().validation?.valid === true).length;
  } catch (_) {}
  const reasoningValidationRate = reasoningTotal > 0 ? reasoningValidated / reasoningTotal : null;

  // 6. Knowledge Reuse — cross-investigation claim references
  let knowledgeReuseCount = 0;
  try {
    const refSnap = await db()
      .collection("investigations").doc(investigationId)
      .collection("intelligence").doc("crossInvestigationReferences")
      .collection("references").get();
    knowledgeReuseCount = refSnap.size;
  } catch (_) {}
  const knowledgeReuse = Math.min(knowledgeReuseCount / 5, 1);

  // 7. Audit Completeness — decisions recorded for key events
  const auditCompleteness = Math.min(decisions.length / Math.max(findings.length, 1), 1);

  // Weighted trust score (0-1)
  const weights = {
    evidenceCoverage: 0.20,
    claimCoverage: 0.15,
    provenanceCompleteness: 0.20,
    contradictionResolution: 0.15,
    reasoningValidationRate: 0.10,
    knowledgeReuse: 0.10,
    auditCompleteness: 0.10
  };

  const scoreComponents = {
    evidenceCoverage,
    claimCoverage,
    provenanceCompleteness,
    contradictionResolution,
    reasoningValidationRate,
    knowledgeReuse,
    auditCompleteness
  };

  let overallScore = 0;
  let totalWeight = 0;
  for (const [key, weight] of Object.entries(weights)) {
    const val = scoreComponents[key];
    if (val != null) {
      overallScore += val * weight;
      totalWeight += weight;
    }
  }
  overallScore = totalWeight > 0 ? Math.round((overallScore / totalWeight) * 100) / 100 : null;

  const trust = {
    investigationId,
    overallScore,
    overallLabel: overallScore != null
      ? (overallScore >= 0.8 ? "High" : overallScore >= 0.5 ? "Moderate" : "Low")
      : "Insufficient data",
    components: scoreComponents,
    weights,
    findingCount: findings.length,
    claimCount: claims.length,
    evidenceCount: evidence.length,
    decisionCount: decisions.length,
    computedAt: FieldValue.serverTimestamp()
  };

  await db()
    .collection("investigations").doc(investigationId)
    .collection("intelligence").doc("trustMetrics")
    .set(trust, { merge: true });

  await db()
    .collection("investigationTrustMetrics")
    .doc(investigationId)
    .set(trust);

  logger.info("TRUST_METRICS_COMPUTED", {
    investigationId,
    overallScore,
    evidenceCoverage,
    provenanceCompleteness
  });

  return trust;
}

async function getTrustMetrics(investigationId) {
  const doc = await db()
    .collection("investigations").doc(investigationId)
    .collection("intelligence").doc("trustMetrics").get();
  return doc.exists ? doc.data() : null;
}

async function compareTrustAcrossInvestigations(userId) {
  const snap = await db()
    .collection("investigationTrustMetrics")
    .orderBy("computedAt", "desc")
    .limit(20)
    .get();
  return snap.docs.map((d) => ({ id: d.id, ...d.data() }));
}

module.exports = {
  computeTrustMetrics,
  getTrustMetrics,
  compareTrustAcrossInvestigations
};
