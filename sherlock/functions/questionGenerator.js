const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const modelRouter = require("./modelRouter");
const modelExecutor = require("./modelExecutor");
const investigationGraph = require("./investigationGraph");
const intelligenceEngine = require("./intelligenceEngine");

const QUESTION_CATEGORIES = [
  "timeline",
  "identity",
  "communication",
  "relationship",
  "contradiction"
];

const QUESTION_GENERATION_PROMPT = [
  "You are SHERLOCK, analyzing completed investigation findings to identify",
  "follow-up questions that would deepen the investigation.",
  "",
  "Given the findings below, generate 0-3 follow-up questions that would",
  "meaningfully advance the investigation.",
  "",
  "Categories of productive questions:",
  "- Timeline: 'Did these events overlap?'",
  "- Identity: 'Are John and Johnny the same person?'",
  "- Communication: 'Did sentiment change after this event?'",
  "- Relationship: 'Are these organizations connected?'",
  "- Contradiction: 'Can these conflicting dates be resolved?'",
  "",
  "Only generate questions that are:",
  "1. Directly supported by existing findings or evidence",
  "2. Answerable with available evidence",
  "3. Not already answered by existing findings",
  "4. Not repetitive of previous questions",
  "",
  "You MUST return valid JSON only:",
  '{ "questions": [{ "question": "...", "category": "...", "rationale": "..." }] }',
  "",
  "Return empty array if no meaningful follow-up questions exist."
].join("\n");

function db() {
  return getFirestore();
}

function generateQuestionId(investigationId, text) {
  const hash = require("crypto").createHash("sha256").update(text.toLowerCase().trim()).digest("hex").slice(0, 16);
  return `q_${hash}`;
}

function deduplicateQuestions(newQuestions, existingQuestions) {
  const existingSet = new Set(existingQuestions.map((q) => q.question.toLowerCase().trim()));
  return newQuestions.filter((q) => !existingSet.has(q.question.toLowerCase().trim()));
}

async function loadExistingQuestions(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("questions")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function loadFindings(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("findings")
    .orderBy("createdAt", "desc")
    .limit(50)
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function loadSynthesis(investigationId) {
  const snap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("synthesis")
    .doc("latest")
    .get();
  return snap.exists ? snap.data() : null;
}

function buildGenerationPrompt(findings, synthesis, previousQuestions) {
  const parts = ["=== CURRENT FINDINGS ==="];
  for (const f of findings) {
    parts.push(`- [${f.agent || "unknown"}] ${f.summary || "No summary"} (confidence: ${f.confidence ?? "N/A"})`);
    if (f.flags && f.flags.length > 0) parts.push(`  Flags: ${f.flags.join(", ")}`);
    if (f.relationships && f.relationships.length > 0) parts.push(`  Relationships: ${f.relationships.join(", ")}`);
  }
  if (synthesis) {
    parts.push("=== CURRENT SYNTHESIS ===");
    parts.push(`Summary: ${synthesis.summary || "N/A"}`);
    if (synthesis.contradictions && synthesis.contradictions.length > 0) {
      parts.push(`Contradictions: ${synthesis.contradictions.join("; ")}`);
    }
    if (synthesis.recommendations && synthesis.recommendations.length > 0) {
      parts.push(`Recommendations: ${synthesis.recommendations.join("; ")}`);
    }
  }
  if (previousQuestions.length > 0) {
    parts.push("=== PREVIOUSLY ASKED QUESTIONS ===");
    for (const q of previousQuestions) {
      parts.push(`- ${q.question} [${q.category || "unknown"}] (${q.status || "unanswered"})`);
    }
  }
  parts.push("");
  parts.push("Based on these findings, what follow-up questions would meaningfully advance this investigation?");
  return parts.join("\n");
}

function parseQuestionResponse(raw) {
  if (!raw || typeof raw !== "string") return [];
  let cleaned = raw.trim();
  const jsonMatch = cleaned.match(/```(?:json)?\s*([\s\S]*?)```/);
  if (jsonMatch) cleaned = jsonMatch[1].trim();
  const start = cleaned.indexOf("{");
  const end = cleaned.lastIndexOf("}");
  if (start === -1 || end === -1 || end <= start) return [];
  try {
    const parsed = JSON.parse(cleaned.slice(start, end + 1));
    return Array.isArray(parsed.questions) ? parsed.questions : [];
  } catch {
    return [];
  }
}

async function generateFollowUpQuestions(investigationId, options = {}) {
  const { maxQuestions = 3, maxDepth = 5 } = options;

  const investigation = await db()
    .collection("investigations")
    .doc(investigationId)
    .get()
    .then((d) => d.exists ? { id: d.id, ...d.data() } : null);

  if (!investigation) {
    logger.warn("QUESTION_GEN_SKIP", { investigationId, reason: "investigation_not_found" });
    return { questions: [], phase: "completed" };
  }

  const currentDepth = investigation.investigationDepth || 0;
  if (currentDepth >= maxDepth) {
    logger.info("QUESTION_GEN_MAX_DEPTH", { investigationId, depth: currentDepth, maxDepth });
    return { questions: [], phase: "completed", reason: "max_depth_reached" };
  }

  const findings = await loadFindings(investigationId);
  if (findings.length === 0) {
    logger.info("QUESTION_GEN_SKIP", { investigationId, reason: "no_findings" });
    return { questions: [], phase: "completed", reason: "no_findings" };
  }

  const existingQuestions = await loadExistingQuestions(investigationId);
  const synthesis = await loadSynthesis(investigationId);

  let questions = [];
  try {
    const routePlan = modelRouter.resolve({
      capability: "balanced",
      purpose: "question_generation",
      agent: "sherlock",
      investigationId,
      maxLatencyMs: 8000,
      allowFallback: true,
      priority: "normal"
    });

    if (routePlan.strategy !== "deny" && routePlan.strategy !== "escalate") {
      const prompt = buildGenerationPrompt(findings, synthesis, existingQuestions);
      const modelResponse = await modelExecutor.generate(routePlan, prompt, {
        systemInstruction: QUESTION_GENERATION_PROMPT
      });
      questions = parseQuestionResponse(modelResponse);
    }
  } catch (err) {
    logger.warn("QUESTION_GEN_MODEL_FAILED", { investigationId, error: err.message });
  }

  const deduplicated = deduplicateQuestions(questions, existingQuestions)
    .slice(0, maxQuestions);

  // Load domain confidence for priority scoring
  let domainConfidence = intelligenceEngine.initializeDomainConfidence();
  try {
    const dc = await db()
      .collection("investigations")
      .doc(investigationId)
      .collection("intelligence")
      .doc("domainConfidence")
      .get();
    if (dc.exists) domainConfidence = dc.data().domains || domainConfidence;
  } catch (_) {}

  // Load evidence weights for priority scoring
  let evidenceWeights = {};
  try {
    const ew = await db()
      .collection("investigations")
      .doc(investigationId)
      .collection("intelligence")
      .doc("evidenceWeights")
      .get();
    if (ew.exists) evidenceWeights = ew.data().weights || {};
  } catch (_) {}

  const questionDocs = [];
  for (const q of deduplicated) {
    const questionId = generateQuestionId(investigationId, q.question);
    const category = QUESTION_CATEGORIES.includes(q.category) ? q.category : "general";

    // Compute priority score using the intelligence engine
    const questionObj = { category, evidenceIds: q.evidenceIds || [], relatesToUnresolved: q.relatesToUnresolved };
    const priorityResult = intelligenceEngine.computePriorityScore(questionObj, domainConfidence, evidenceWeights);

    const doc = {
      questionId,
      question: q.question,
      category,
      rationale: q.rationale || "",
      status: "unanswered",
      depth: currentDepth + 1,
      priority: priorityResult.priority,
      priorityScore: priorityResult.score,
      priorityFactors: priorityResult.factors,
      priorityExplanation: priorityResult.explanation,
      createdAt: FieldValue.serverTimestamp()
    };
    await db()
      .collection("investigations")
      .doc(investigationId)
      .collection("questions")
      .doc(questionId)
      .set(doc);
    questionDocs.push(doc);
    logger.info("QUESTION_GENERATED", {
      investigationId, questionId, question: q.question,
      priority: priorityResult.priority, score: priorityResult.score
    });
  }

  // Update investigation depth
  if (deduplicated.length > 0) {
    await db()
      .collection("investigations")
      .doc(investigationId)
      .update({
        investigationDepth: FieldValue.increment(1),
        updatedAt: FieldValue.serverTimestamp()
      });
  }

  const phase = deduplicated.length > 0 ? "investigating" : "completed";
  logger.info("QUESTION_GEN_COMPLETE", {
    investigationId,
    questionsGenerated: deduplicated.length,
    phase,
    depth: currentDepth + 1
  });

  return { questions: questionDocs, phase, depth: currentDepth + 1 };
}

async function getUnansweredQuestions(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("questions")
    .where("status", "==", "unanswered")
    .orderBy("createdAt", "asc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function markQuestionAnswered(investigationId, questionId, findingId) {
  await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("questions")
    .doc(questionId)
    .update({
      status: "answered",
      answeredBy: findingId,
      answeredAt: FieldValue.serverTimestamp()
    });
}

async function getInvestigationDepth(investigationId) {
  const doc = await db()
    .collection("investigations")
    .doc(investigationId)
    .get();
  return doc.exists ? (doc.data().investigationDepth || 0) : 0;
}

module.exports = {
  generateFollowUpQuestions,
  getUnansweredQuestions,
  markQuestionAnswered,
  getInvestigationDepth,
  QUESTION_CATEGORIES,
  QUESTION_GENERATION_PROMPT
};
