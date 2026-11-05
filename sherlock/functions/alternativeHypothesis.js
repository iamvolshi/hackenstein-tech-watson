const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

const HYPOTHESIS_TYPES = Object.freeze([
  "temporal_alternative",
  "identity_alternative",
  "causal_alternative",
  "evidentiary_alternative",
  "semantic_alternative"
]);

async function generateDeterministicHypotheses(investigationId, claim) {
  const hypotheses = [];
  const statement = (claim.statement || "").toLowerCase();

  // Temporal alternatives
  const temporalPatterns = [
    /\b(before|after|prior to|following|since|until)\b/i,
    /\b(in|on|at)\s+\d{4}\b/,
    /\b(early|late|mid)\s+\d{4}\b/
  ];
  if (temporalPatterns.some((p) => p.test(statement))) {
    hypotheses.push({
      type: "temporal_alternative",
      hypothesis: `The stated timeline may be incorrect. Evidence may support a different date range.`,
      confidence: 0.3,
      source: "deterministic",
      rationale: "Claim contains temporal assertions that could be misattributed"
    });
  }

  // Identity alternatives
  if (/\b(is|was|were|are)\s+(the|a|an)\s+\w+\b/.test(statement) && statement.length > 30) {
    hypotheses.push({
      type: "identity_alternative",
      hypothesis: `The identity referenced may be ambiguous. Different records may refer to different entities with similar names.`,
      confidence: 0.25,
      source: "deterministic",
      rationale: "Claim asserts identity without disambiguation"
    });
  }

  // Causal alternatives
  const causalPatterns = [
    /\b(because|caused|led to|resulted in|due to)\b/i,
    /\b(therefore|thus|hence|consequently)\b/i
  ];
  if (causalPatterns.some((p) => p.test(statement))) {
    hypotheses.push({
      type: "causal_alternative",
      hypothesis: `The causal relationship may be correlational rather than causal. Other factors may explain the observed relationship.`,
      confidence: 0.3,
      source: "deterministic",
      rationale: "Claim asserts causation which requires stronger evidence"
    });
  }

  // Low-evidence alternatives
  if ((claim.evidenceIds || []).length <= 1 && (claim.findings || []).length <= 1) {
    hypotheses.push({
      type: "evidentiary_alternative",
      hypothesis: `The evidence may be insufficient to support this claim. Additional sources could contradict the current conclusion.`,
      confidence: 0.4,
      source: "deterministic",
      rationale: "Claim has insufficient supporting evidence"
    });
  }

  // Semantic alternatives for claims that make absolute statements
  const absoluteTerms = ["always", "never", "all", "none", "every", "no one", "everyone", "certainly", "undoubtedly"];
  if (absoluteTerms.some((t) => statement.includes(t))) {
    hypotheses.push({
      type: "semantic_alternative",
      hypothesis: `The claim may overstate certainty. The evidence may support a more qualified statement.`,
      confidence: 0.35,
      source: "deterministic",
      rationale: "Claim contains absolute language that may overreach the evidence"
    });
  }

  return hypotheses;
}

async function recordHypotheses(investigationId, claimId, hypotheses) {
  if (hypotheses.length === 0) return [];
  const ref = db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("alternativeHypotheses")
    .collection("hypotheses");

  const results = [];
  for (const h of hypotheses) {
    const docRef = ref.doc();
    const entry = {
      hypothesisId: docRef.id,
      claimId,
      type: h.type,
      hypothesis: h.hypothesis,
      confidence: h.confidence,
      source: h.source,
      rationale: h.rationale,
      status: "active",
      createdAt: FieldValue.serverTimestamp()
    };
    await docRef.set(entry);
    results.push(entry);
  }
  logger.info("HYPOTHESES_RECORDED", { investigationId, claimId, count: hypotheses.length });
  return results;
}

async function getHypotheses(investigationId, claimId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("alternativeHypotheses")
    .collection("hypotheses")
    .where("claimId", "==", claimId)
    .orderBy("createdAt", "desc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function getAllHypotheses(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("alternativeHypotheses")
    .collection("hypotheses")
    .orderBy("createdAt", "desc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

module.exports = {
  generateDeterministicHypotheses,
  recordHypotheses,
  getHypotheses,
  getAllHypotheses,
  HYPOTHESIS_TYPES
};
