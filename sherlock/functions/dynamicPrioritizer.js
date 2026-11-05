const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const intelligenceEngine = require("./intelligenceEngine");

function db() {
  return getFirestore();
}

async function getDomainConfidence(investigationId) {
  const doc = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("domainConfidence")
    .get();
  return doc.exists ? (doc.data().domains || intelligenceEngine.initializeDomainConfidence()) : intelligenceEngine.initializeDomainConfidence();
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

async function getUnansweredQuestions(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("questions")
    .where("status", "==", "unanswered")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function reprioritizeAll(investigationId) {
  const domainConfidence = await getDomainConfidence(investigationId);
  const evidenceWeights = await getEvidenceWeights(investigationId);
  const questions = await getUnansweredQuestions(investigationId);

  if (questions.length === 0) {
    logger.info("REPRIORITIZE_SKIP", { investigationId, reason: "no_unanswered_questions" });
    return { reprioritized: 0 };
  }

  const scored = questions.map((q) => {
    const result = intelligenceEngine.computePriorityScore(q, domainConfidence, evidenceWeights);
    return { question: q, ...result };
  });

  // Sort by score descending (highest priority first)
  scored.sort((a, b) => b.score - a.score);

  // Update each question's priority in Firestore
  let reprioritized = 0;
  for (let i = 0; i < scored.length; i++) {
    const { question, score, priority, factors, explanation } = scored[i];
    const questionId = question.questionId || question.id;

    const oldPriority = question.priority || "medium";
    const docRef = db()
      .collection("investigations")
      .doc(investigationId)
      .collection("questions")
      .doc(questionId);

    const currentDoc = await docRef.get();
    const currentPriority = currentDoc.exists ? currentDoc.data().priority : oldPriority;

    if (currentPriority !== priority || currentDoc.data()?.priorityScore !== score) {
      await docRef.update({
        priority,
        priorityScore: score,
        priorityFactors: factors,
        priorityExplanation: explanation,
        priorityUpdatedAt: FieldValue.serverTimestamp()
      });

      if (currentPriority !== priority) {
        await intelligenceEngine.recordReprioritization(
          investigationId, questionId, currentPriority, priority,
          `Score changed from ${currentDoc.data()?.priorityScore || "N/A"} to ${score}: ${explanation}`
        );
        reprioritized++;
      }
    }
  }

  // Store the full priority queue
  await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("priorityQueue")
    .set({
      queue: scored.map((s) => ({
        questionId: s.question.questionId || s.question.id,
        question: s.question.question,
        category: s.question.category,
        score: s.score,
        priority: s.priority,
        factors: s.factors,
        explanation: s.explanation
      })),
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });

  logger.info("REPRIORITIZED", { investigationId, total: scored.length, changed: reprioritized });

  return {
    reprioritized,
    total: scored.length,
    topQuestion: scored.length > 0 ? {
      question: scored[0].question.question,
      priority: scored[0].priority,
      score: scored[0].score,
      explanation: scored[0].explanation
    } : null
  };
}

async function getPriorityQueue(investigationId) {
  const doc = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("priorityQueue")
    .get();
  if (!doc.exists) return [];
  return doc.data().queue || [];
}

async function getNextHighestPriorityQuestion(investigationId) {
  const queue = await getPriorityQueue(investigationId);
  const unanswered = queue.filter((q) => q.priority !== "deferred" && q.priority !== "completed");
  if (unanswered.length === 0) return null;
  // Return highest score item
  return unanswered.reduce((best, current) => (current.score > best.score ? current : best), unanswered[0]);
}

async function hasHighPriorityWork(investigationId) {
  const queue = await getPriorityQueue(investigationId);
  return queue.some((q) => q.priority === "critical" || q.priority === "high");
}

module.exports = {
  reprioritizeAll,
  getPriorityQueue,
  getNextHighestPriorityQuestion,
  hasHighPriorityWork
};
