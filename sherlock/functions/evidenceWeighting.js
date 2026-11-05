const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

const EVIDENCE_CLASSES = Object.freeze({
  primary: { baseWeight: 1.0, label: "Original user content" },
  secondary: { baseWeight: 0.6, label: "Derived artifacts" },
  system: { baseWeight: 0.1, label: "Operational files" }
});

const EVIDENCE_QUALITY_SIGNALS = Object.freeze({
  direct: { boost: 0.2, label: "Direct evidence" },
  corroborated: { boost: 0.15, label: "Corroborated by multiple sources" },
  repeated: { boost: 0.1, label: "Repeated observations" },
  inferred: { penalty: -0.1, label: "Inferred relationship" },
  contradictory: { penalty: -0.3, label: "Contradictory evidence" },
  historical: { boost: 0.05, label: "Historical reliability" }
});

function db() {
  return getFirestore();
}

function computeEvidenceWeight(artifact) {
  if (!artifact) return 0;

  let weight = 0.5; // default base

  // Base weight by evidence class
  const evidenceClass = artifact.evidenceClass || artifact.class || "secondary";
  const classWeight = EVIDENCE_CLASSES[evidenceClass];
  if (classWeight) {
    weight = classWeight.baseWeight;
  }

  // Boost: content length (indicates substance)
  const contentLength = (artifact.extractedContent || artifact.contentPreview || "").length;
  if (contentLength > 10000) weight += 0.1;
  else if (contentLength > 1000) weight += 0.05;

  // Boost: has multiple evidence windows
  if (artifact.windowCount && artifact.windowCount > 3) weight += 0.1;

  // Penalty: truncated content
  if (artifact.truncated) weight -= 0.1;

  // Boost: direct artifact (conversation, document)
  if (artifact.type === "conversation" || artifact.type === "document") weight += 0.1;

  // Boost: has timestamps
  if (artifact.createdAt || artifact.timestamp) weight += 0.05;

  // Normalize to 0-1
  return Math.max(0, Math.min(1, weight));
}

async function getEvidenceWeights(investigationId) {
  const doc = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("evidenceWeights")
    .get();
  return doc.exists ? (doc.data().weights || {}) : {};
}

async function setEvidenceWeight(investigationId, evidenceId, weight, reason) {
  const path = `weights.${evidenceId}`;
  await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("evidenceWeights")
    .set({
      [path]: weight,
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });
  logger.info("EVIDENCE_WEIGHT_SET", { investigationId, evidenceId, weight, reason });
}

async function computeAllEvidenceWeights(investigationId) {
  const evidenceSnap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("evidence")
    .get();

  const weights = {};
  for (const doc of evidenceSnap.docs) {
    const data = doc.data();
    weights[doc.id] = computeEvidenceWeight(data);
  }

  // Also consider findings as evidence
  const findingsSnap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("findings")
    .get();

  for (const doc of findingsSnap.docs) {
    const data = doc.data();
    const confidence = data.confidence != null ? Number(data.confidence) : 0.5;
    weights[doc.id] = confidence * 0.8;
  }

  await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("evidenceWeights")
    .set({ weights, updatedAt: FieldValue.serverTimestamp() }, { merge: true });

  return weights;
}

async function computeAggregateEvidenceQuality(investigationId) {
  const weights = await getEvidenceWeights(investigationId);
  const values = Object.values(weights).filter((w) => w != null);
  if (values.length === 0) return { average: null, count: 0, distribution: {} };

  const average = values.reduce((a, b) => a + b, 0) / values.length;
  const distribution = {
    strong: values.filter((w) => w >= 0.7).length,
    moderate: values.filter((w) => w >= 0.4 && w < 0.7).length,
    weak: values.filter((w) => w < 0.4).length
  };

  return {
    average: Math.round(average * 100) / 100,
    count: values.length,
    distribution
  };
}

module.exports = {
  EVIDENCE_CLASSES,
  EVIDENCE_QUALITY_SIGNALS,
  computeEvidenceWeight,
  getEvidenceWeights,
  setEvidenceWeight,
  computeAllEvidenceWeights,
  computeAggregateEvidenceQuality
};
