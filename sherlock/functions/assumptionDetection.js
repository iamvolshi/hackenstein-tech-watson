const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

const ASSUMPTION_TYPES = Object.freeze([
  "date_from_context",
  "identity_from_nickname",
  "relationship_inferred",
  "missing_evidence",
  "implied_chronology",
  "unstated_premise",
  "generalization",
  "source_reliability"
]);

async function detectDeterministicAssumptions(investigationId, claim) {
  const assumptions = [];
  const statement = (claim.statement || "").toLowerCase();

  // Date assumed from context (no explicit year)
  const datePatterns = [
    /\b(january|february|march|april|may|june|july|august|september|october|november|december)\b/
  ];
  if (datePatterns.some((p) => p.test(statement)) && !/\b\d{4}\b/.test(statement)) {
    assumptions.push({
      type: "date_from_context",
      assumption: "The date is inferred from surrounding context rather than explicitly stated.",
      confidence: 0.5,
      rationale: "Month name present but no year — the year is assumed from context"
    });
  }

  // Identity from nickname or partial name
  if (statement.length > 20 && statement.split(/\s+/).length <= 8) {
    // Very short statements about identity may assume naming conventions
    assumptions.push({
      type: "identity_from_nickname",
      assumption: "The identity may be inferred from a partial name, nickname, or alias.",
      confidence: 0.2,
      rationale: "Statement is short and identity-focused — may rely on name assumption"
    });
  }

  // Relationship inferred indirectly
  const relationshipTerms = [
    /\b(colleague|partner|associate|reported to|worked with|collaborated)\b/i
  ];
  if (relationshipTerms.some((p) => p.test(statement))) {
    assumptions.push({
      type: "relationship_inferred",
      assumption: "The relationship between entities is inferred from available evidence rather than explicitly documented.",
      confidence: 0.4,
      rationale: "Relationship language suggests inference from available records"
    });
  }

  // Missing supporting evidence
  if ((claim.evidenceIds || []).length === 0 && (claim.findings || []).length === 0) {
    assumptions.push({
      type: "missing_evidence",
      assumption: "This claim lacks direct supporting evidence and relies on inference or default assumptions.",
      confidence: 0.7,
      rationale: "No evidence or findings are directly associated with this claim"
    });
  }

  // Implied chronology
  if (/\b(before|after|earlier|later|then|subsequently)\b/i.test(statement) && !/\b\d{4}\b/.test(statement)) {
    assumptions.push({
      type: "implied_chronology",
      assumption: "The chronological relationship is implied rather than supported by explicit dates.",
      confidence: 0.45,
      rationale: "Temporal language used without explicit date references"
    });
  }

  // Unstated premise
  if (statement.includes("therefore") || statement.includes("so") || statement.includes("thus")) {
    assumptions.push({
      type: "unstated_premise",
      assumption: "The claim contains a logical conclusion that depends on unstated premises.",
      confidence: 0.35,
      rationale: "Conclusion language used — underlying premises are not explicitly documented"
    });
  }

  // Generalization
  const generalTerms = ["all", "every", "always", "never", "none", "everyone", "no one", "typically", "usually"];
  if (generalTerms.some((t) => statement.includes(t))) {
    assumptions.push({
      type: "generalization",
      assumption: "The claim makes a general assertion that may not hold in all cases.",
      confidence: 0.5,
      rationale: "Generalization language detected — claim may overreach specific evidence"
    });
  }

  return assumptions;
}

async function recordAssumptions(investigationId, claimId, assumptions) {
  if (assumptions.length === 0) return [];
  const ref = db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("assumptions")
    .collection("entries");

  const results = [];
  for (const a of assumptions) {
    const docRef = ref.doc();
    const entry = {
      assumptionId: docRef.id,
      claimId,
      type: a.type,
      assumption: a.assumption,
      confidence: a.confidence,
      rationale: a.rationale,
      status: "active",
      createdAt: FieldValue.serverTimestamp()
    };
    await docRef.set(entry);
    results.push(entry);
  }
  logger.info("ASSUMPTIONS_RECORDED", { investigationId, claimId, count: assumptions.length });
  return results;
}

async function getAssumptions(investigationId, claimId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("assumptions")
    .collection("entries")
    .where("claimId", "==", claimId)
    .orderBy("createdAt", "desc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function getAllAssumptions(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("assumptions")
    .collection("entries")
    .orderBy("createdAt", "desc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

module.exports = {
  detectDeterministicAssumptions,
  recordAssumptions,
  getAssumptions,
  getAllAssumptions,
  ASSUMPTION_TYPES
};
