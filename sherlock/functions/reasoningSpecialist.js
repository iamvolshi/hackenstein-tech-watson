const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const modelRouter = require("./modelRouter");
const modelExecutor = require("./modelExecutor");
const alternativeHypothesis = require("./alternativeHypothesis");
const assumptionDetection = require("./assumptionDetection");

const REASONING_CAPABILITY = "balanced";
const REASONING_SPECIALIST_ID = "reasoning_specialist";

const REASONING_SYSTEM_PROMPT = [
  "You are the SHERLOCK Reasoning Specialist, an AI responsible for critically evaluating knowledge claims.",
  "Your role is to challenge claims, find weaknesses, and suggest improvements.",
  "You do NOT produce new claims. You evaluate existing ones.",
  "",
  "You MUST return valid JSON only. No additional text, markdown, code fences, or explanation.",
  "",
  "Return format:",
  "{",
  '  "analysis": "<2-3 sentence analysis of the claim>",',
  '  "alternativeExplanations": ["<alternative explanation 1>", "<alternative explanation 2>"],',
  '  "hiddenAssumptions": ["<assumption 1>", "<assumption 2>"],',
  '  "weaknesses": ["<weakness 1>", "<weakness 2>"],',
  '  "recommendation": {',
  '    "type": "<recommendation_type>",',
  '    "description": "<what should be done>",',
  '    "rationale": "<why this recommendation>"',
  "  },",
  '  "confidenceImpact": "<increase | decrease | unchanged>",',
  '  "reasoning": "<step-by-step justification>"',
  "}",
  "",
  "Recommendation types: strengthen_claim | weaken_claim | split_claim | merge_claims | retire_claim | investigate_contradiction | gather_evidence | create_follow_up_question",
  "",
  "Rules:",
  "- Base analysis on the claim statement, evidence, and context provided.",
  "- Do not invent evidence. If evidence is insufficient, say so.",
  "- Alternative explanations must be plausible given available information.",
  "- Recommendations should be specific and actionable.",
  "- Never recommend increasing confidence without evidence.",
  "- Be honest about uncertainty."
].join("\n");

function db() {
  return getFirestore();
}

async function reasonAboutClaim(investigationId, claim, context = {}) {
  const claimId = claim.claimId || claim.id;
  logger.info("REASONING_START", { investigationId, claimId });

  // Phase 1: Deterministic analysis first
  const deterministicHypotheses = await alternativeHypothesis.generateDeterministicHypotheses(investigationId, claim);
  const deterministicAssumptions = await assumptionDetection.detectDeterministicAssumptions(investigationId, claim);

  // Phase 2: Semantic reasoning via LLM
  let semanticResult = null;
  try {
    const routePlan = modelRouter.resolve({
      capability: REASONING_CAPABILITY,
      purpose: "claim_reasoning",
      agent: REASONING_SPECIALIST_ID,
      investigationId,
      maxLatencyMs: 8000,
      allowFallback: true,
      priority: "normal"
    });

    if (routePlan.strategy !== "deny" && routePlan.strategy !== "escalate") {
      const prompt = buildReasoningPrompt(claim, context, deterministicHypotheses, deterministicAssumptions);
      const modelResponse = await modelExecutor.generate(routePlan, prompt, {
        systemInstruction: REASONING_SYSTEM_PROMPT
      });
      semanticResult = parseReasoningResponse(modelResponse);
    }
  } catch (err) {
    logger.warn("REASONING_MODEL_FAILED", { investigationId, claimId, error: err.message });
  }

  // Phase 3: Combine deterministic + semantic results
  const result = {
    claimId,
    claimStatement: (claim.statement || "").slice(0, 200),
    deterministic: {
      hypotheses: deterministicHypotheses,
      assumptions: deterministicAssumptions
    },
    semantic: semanticResult,
    combinedRecommendation: semanticResult?.recommendation || null,
    combinedWeaknesses: [
      ...deterministicHypotheses.map((h) => h.rationale),
      ...deterministicAssumptions.map((a) => a.rationale),
      ...(semanticResult?.weaknesses || [])
    ],
    combinedAlternatives: [
      ...deterministicHypotheses.map((h) => h.hypothesis),
      ...(semanticResult?.alternativeExplanations || [])
    ],
    combinedAssumptions: [
      ...deterministicAssumptions.map((a) => a.assumption),
      ...(semanticResult?.hiddenAssumptions || [])
    ],
    reasoningComplete: true,
    reasoningTimestamp: new Date().toISOString()
  };

  // Record results
  await recordReasoningResult(investigationId, claimId, result);

  logger.info("REASONING_COMPLETE", {
    investigationId,
    claimId,
    hasSemantic: !!semanticResult,
    hasRecommendation: !!result.combinedRecommendation
  });

  return result;
}

function buildReasoningPrompt(claim, context, deterministicHypotheses, deterministicAssumptions) {
  const parts = ["=== CLAIM TO EVALUATE ==="];
  parts.push(`Claim: ${claim.statement || "No statement"}`);
  parts.push(`Confidence: ${claim.confidence ?? "N/A"}`);
  parts.push(`Status: ${claim.status || "unknown"}`);
  parts.push(`Domain: ${claim.domain || "overall"}`);
  parts.push(`Evidence count: ${(claim.evidenceIds || []).length}`);
  parts.push(`Finding count: ${(claim.findings || []).length}`);
  parts.push(`Specialists: ${(claim.specialists || []).join(", ") || "none"}`);

  if (claim.metadata?.sourceInvestigationId) {
    parts.push(`Source investigation: ${claim.metadata.sourceInvestigationId}`);
  }

  if (deterministicHypotheses.length > 0) {
    parts.push("");
    parts.push("=== DETERMINISTIC ALTERNATIVE HYPOTHESES ===");
    for (const h of deterministicHypotheses) {
      parts.push(`- [${h.type}] ${h.hypothesis} (confidence: ${h.confidence})`);
    }
  }

  if (deterministicAssumptions.length > 0) {
    parts.push("");
    parts.push("=== DETERMINISTIC ASSUMPTIONS ===");
    for (const a of deterministicAssumptions) {
      parts.push(`- [${a.type}] ${a.assumption} (confidence: ${a.confidence})`);
    }
  }

  if (context.findings && context.findings.length > 0) {
    parts.push("");
    parts.push("=== SUPPORTING FINDINGS ===");
    for (const f of context.findings.slice(0, 5)) {
      parts.push(`- ${f.summary || "No summary"} (confidence: ${f.confidence ?? "N/A"})`);
    }
  }

  if (context.evidence && context.evidence.length > 0) {
    parts.push("");
    parts.push("=== SUPPORTING EVIDENCE PREVIEWS ===");
    for (const e of context.evidence.slice(0, 3)) {
      parts.push(`- ${(e.contentPreview || e.extractedContent || "").slice(0, 200)}`);
    }
  }

  parts.push("");
  parts.push("Evaluate this claim critically. Consider whether it could be wrong, overstated, or based on insufficient evidence.");

  return parts.join("\n");
}

function parseReasoningResponse(raw) {
  if (!raw || typeof raw !== "string") return null;
  let cleaned = raw.trim();
  const jsonMatch = cleaned.match(/```(?:json)?\s*([\s\S]*?)```/);
  if (jsonMatch) cleaned = jsonMatch[1].trim();
  const start = cleaned.indexOf("{");
  const end = cleaned.lastIndexOf("}");
  if (start === -1 || end === -1 || end <= start) return null;
  cleaned = cleaned.slice(start, end + 1);
  try {
    return JSON.parse(cleaned);
  } catch {
    return null;
  }
}

async function recordReasoningResult(investigationId, claimId, result) {
  const ref = db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("reasoningResults")
    .collection("sessions")
    .doc();

  await ref.set({
    sessionId: ref.id,
    claimId,
    result,
    createdAt: FieldValue.serverTimestamp()
  });
}

async function getReasoningResults(investigationId, claimId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("reasoningResults")
    .collection("sessions")
    .where("claimId", "==", claimId)
    .orderBy("createdAt", "desc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function getAllReasoningSessions(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("reasoningResults")
    .collection("sessions")
    .orderBy("createdAt", "desc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

module.exports = {
  reasonAboutClaim,
  getReasoningResults,
  getAllReasoningSessions,
  REASONING_SPECIALIST_ID,
  REASONING_SYSTEM_PROMPT
};
