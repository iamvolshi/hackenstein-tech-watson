const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

const INVESTIGATION_DOMAINS = Object.freeze([
  "timeline", "identity", "relationships", "communication",
  "organizations", "locations", "financial", "overall"
]);

const PRIORITY_LEVELS = Object.freeze(["critical", "high", "medium", "low", "deferred"]);

const PRIORITY_THRESHOLDS = Object.freeze({
  critical: { min: 0.8 },
  high: { min: 0.6 },
  medium: { min: 0.4 },
  low: { min: 0.2 },
  deferred: { min: 0 }
});

function db() {
  return getFirestore();
}

/* ------------------------------------------------------------------ */
/*  Domain Confidence Model                                            */
/* ------------------------------------------------------------------ */

function initializeDomainConfidence() {
  const domains = {};
  for (const domain of INVESTIGATION_DOMAINS) {
    domains[domain] = {
      score: null,
      evidenceCount: 0,
      contradictionCount: 0,
      updatedAt: null
    };
  }
  return domains;
}

function computeDomainConfidence(domain, findings, evidenceWeights) {
  if (!findings || findings.length === 0) return { score: null, evidenceCount: 0, contradictionCount: 0 };

  const relevantFindings = findings.filter((f) => {
    const fDomain = f.domain || f.category || "overall";
    return fDomain === domain || domain === "overall";
  });

  if (relevantFindings.length === 0) return { score: null, evidenceCount: 0, contradictionCount: 0 };

  let weightedSum = 0;
  let totalWeight = 0;
  let contradictionCount = 0;

  for (const f of relevantFindings) {
    const weight = (evidenceWeights && evidenceWeights[f.id]) || f.weight || 0.5;
    const confidence = f.confidence != null ? Number(f.confidence) : 0.5;

    if (f.contradictions && f.contradictions.length > 0) {
      contradictionCount += f.contradictions.length;
    }

    weightedSum += weight * confidence;
    totalWeight += weight;
  }

  if (totalWeight === 0) return { score: null, evidenceCount: relevantFindings.length, contradictionCount };

  const baseScore = weightedSum / totalWeight;
  const contradictionPenalty = Math.min(contradictionCount * 0.05, 0.3);
  const adjustedScore = Math.max(0, Math.min(1, baseScore - contradictionPenalty));

  return {
    score: Math.round(adjustedScore * 100) / 100,
    evidenceCount: relevantFindings.length,
    contradictionCount
  };
}

async function getDomainConfidence(investigationId) {
  const doc = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("domainConfidence")
    .get();
  return doc.exists ? doc.data() : initializeDomainConfidence();
}

async function updateDomainConfidence(investigationId, domain, confidenceData) {
  const path = `domains.${domain}`;
  await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("domainConfidence")
    .set({
      [path]: {
        ...confidenceData,
        updatedAt: FieldValue.serverTimestamp()
      }
    }, { merge: true });
}

async function computeAllDomainConfidence(investigationId) {
  const findingsSnap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("findings")
    .get();
  const findings = findingsSnap.docs.map((d) => ({ id: d.id, ...d.data() }));

  const weightsSnap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("evidenceWeights")
    .get();
  const evidenceWeights = weightsSnap.exists ? weightsSnap.data().weights || {} : {};

  const domains = {};
  for (const domain of INVESTIGATION_DOMAINS) {
    const result = computeDomainConfidence(domain, findings, evidenceWeights);
    domains[domain] = {
      ...result,
      updatedAt: FieldValue.serverTimestamp()
    };
  }

  await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("domainConfidence")
    .set({ domains, updatedAt: FieldValue.serverTimestamp() }, { merge: true });

  return domains;
}

/* ------------------------------------------------------------------ */
/*  Priority Scoring                                                   */
/* ------------------------------------------------------------------ */

function computePriorityScore(question, domainConfidence, evidenceWeights) {
  const factors = {};

  // Factor 1: Expected confidence improvement
  const domain = question.category || "overall";
  const domainConf = domainConfidence[domain] || { score: 0.5 };
  const currentConfidence = domainConf.score != null ? domainConf.score : 0.5;

  // Domains with low confidence have higher potential improvement
  const confidenceGap = 1 - currentConfidence;
  factors.confidenceGap = Math.round(confidenceGap * 100) / 100;

  // Factor 2: Supporting evidence amount
  const evidenceCount = (question.evidenceIds || []).length;
  const evidenceScore = Math.min(evidenceCount / 5, 1);
  factors.evidenceScore = Math.round(evidenceScore * 100) / 100;

  // Factor 3: Evidence quality
  let evidenceQuality = 0;
  if (evidenceWeights && question.evidenceIds) {
    const weights = question.evidenceIds.map((id) => evidenceWeights[id] || 0.5).filter(Boolean);
    evidenceQuality = weights.length > 0 ? weights.reduce((a, b) => a + b, 0) / weights.length : 0.5;
  } else {
    evidenceQuality = 0.5;
  }
  factors.evidenceQuality = Math.round(evidenceQuality * 100) / 100;

  // Factor 4: Relationship to unresolved findings
  const hasUnresolved = question.relatesToUnresolved === true ? 1 : 0;
  factors.unresolvedRelationship = hasUnresolved;

  // Factor 5: Computational cost (estimated)
  const costMap = {
    timeline: 0.3, identity: 0.6, communication: 0.7,
    relationship: 0.5, contradiction: 0.4, general: 0.5
  };
  const estimatedCost = costMap[domain] || 0.5;
  const costEfficiency = 1 - estimatedCost;
  factors.costEfficiency = Math.round(costEfficiency * 100) / 100;

  // Factor 6: Contradiction presence
  const hasContradiction = question.category === "contradiction" ? 1 : 0;
  factors.contradictionPresence = hasContradiction;

  // Weighted composite score
  const weights = {
    confidenceGap: 0.30,
    evidenceScore: 0.15,
    evidenceQuality: 0.20,
    unresolvedRelationship: 0.10,
    costEfficiency: 0.15,
    contradictionPresence: 0.10
  };

  const rawScore = (
    weights.confidenceGap * factors.confidenceGap +
    weights.evidenceScore * factors.evidenceScore +
    weights.evidenceQuality * factors.evidenceQuality +
    weights.unresolvedRelationship * factors.unresolvedRelationship +
    weights.costEfficiency * factors.costEfficiency +
    weights.contradictionPresence * factors.contradictionPresence
  );

  const score = Math.round(Math.max(0, Math.min(1, rawScore)) * 100) / 100;

  let priority = "low";
  for (const level of PRIORITY_LEVELS) {
    if (score >= (PRIORITY_THRESHOLDS[level]?.min || 0)) {
      priority = level;
      break;
    }
  }

  return {
    score,
    priority,
    factors,
    explanation: buildPriorityExplanation(score, priority, factors, domain)
  };
}

function buildPriorityExplanation(score, priority, factors, domain) {
  const parts = [];
  parts.push(`Priority: ${priority.toUpperCase()} (score: ${score})`);
  parts.push(`Domain: ${domain}`);
  if (factors.confidenceGap > 0.3) parts.push(`High confidence gap (${factors.confidenceGap}) — significant potential improvement`);
  if (factors.evidenceQuality > 0.7) parts.push(`Strong supporting evidence quality (${factors.evidenceQuality})`);
  if (factors.evidenceQuality < 0.3) parts.push(`Weak supporting evidence — investigation may clarify`);
  if (factors.contradictionPresence > 0) parts.push(`Contradiction detected — resolution would improve confidence`);
  if (factors.costEfficiency > 0.6) parts.push(`Low estimated computational cost relative to expected value`);
  return parts.join(". ");
}

/* ------------------------------------------------------------------ */
/*  Value Estimation                                                   */
/* ------------------------------------------------------------------ */

function estimateValue(question, domainConfidence, evidenceWeights) {
  const priorityResult = computePriorityScore(question, domainConfidence, evidenceWeights);

  const expectedConfidenceGain = priorityResult.factors.confidenceGap * 0.5;
  const evidenceReliability = priorityResult.factors.evidenceQuality;

  let valueLabel = "Low";
  if (priorityResult.priority === "critical" || priorityResult.priority === "high") {
    valueLabel = "High";
  } else if (priorityResult.priority === "medium") {
    valueLabel = "Medium";
  }

  let costLabel = "Medium";
  if (priorityResult.factors.costEfficiency > 0.6) costLabel = "Low";
  else if (priorityResult.factors.costEfficiency < 0.3) costLabel = "High";

  return {
    expectedConfidenceGain: Math.round(expectedConfidenceGain * 100) / 100,
    evidenceReliability: Math.round(evidenceReliability * 100) / 100,
    valueLabel,
    costLabel,
    priority: priorityResult.priority,
    score: priorityResult.score,
    explanation: priorityResult.explanation
  };
}

/* ------------------------------------------------------------------ */
/*  Reprioritization History                                           */
/* ------------------------------------------------------------------ */

async function recordReprioritization(investigationId, questionId, oldPriority, newPriority, reason) {
  const ref = db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("reprioritizationEvents")
    .collection("events")
    .doc();
  await ref.set({
    eventId: ref.id,
    questionId,
    oldPriority,
    newPriority,
    reason,
    createdAt: FieldValue.serverTimestamp()
  });
  logger.info("REPRIORITIZATION", { investigationId, questionId, oldPriority, newPriority, reason });
}

/* ------------------------------------------------------------------ */
/*  Public API                                                         */
/* ------------------------------------------------------------------ */

async function getIntelligenceState(investigationId) {
  const [confSnap, weightsSnap, questionsSnap] = await Promise.all([
    db().collection("investigations").doc(investigationId).collection("intelligence").doc("domainConfidence").get(),
    db().collection("investigations").doc(investigationId).collection("intelligence").doc("evidenceWeights").get(),
    db().collection("investigations").doc(investigationId).collection("questions").orderBy("priorityScore", "desc").get()
  ]);

  const domainConfidence = confSnap.exists ? confSnap.data() : { domains: initializeDomainConfidence() };
  const evidenceWeights = weightsSnap.exists ? weightsSnap.data() : { weights: {} };
  const questions = questionsSnap.docs.map((d) => ({ id: d.id, ...d.data() }));

  return {
    domainConfidence: domainConfidence.domains || initializeDomainConfidence(),
    evidenceWeights: evidenceWeights.weights || {},
    questionQueue: questions.map((q) => ({
      questionId: q.questionId || q.id,
      question: q.question,
      category: q.category,
      priority: q.priority,
      priorityScore: q.priorityScore,
      status: q.status,
      valueEstimate: estimateValue(q, domainConfidence.domains || {}, evidenceWeights.weights || {})
    }))
  };
}

module.exports = {
  INVESTIGATION_DOMAINS,
  PRIORITY_LEVELS,
  PRIORITY_THRESHOLDS,
  initializeDomainConfidence,
  computeDomainConfidence,
  getDomainConfidence,
  updateDomainConfidence,
  computeAllDomainConfidence,
  computePriorityScore,
  estimateValue,
  recordReprioritization,
  getIntelligenceState
};
