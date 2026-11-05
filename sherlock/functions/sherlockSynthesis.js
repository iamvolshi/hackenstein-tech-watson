/**
 * SHERLOCK — Investigation Synthesis
 *
 * Executes after THECO signals SHERLOCK_SYNTHESIS_READY.
 * Aggregates specialist findings, detects contradictions,
 * evaluates confidence, and produces a structured investigation
 * result suitable for the conversation panel.
 *
 * SHERLOCK does not perform specialist analysis.
 * SHERLOCK evaluates completed work and produces conclusions.
 */

const { getFirestore, FieldValue, Timestamp } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const modelRouter = require("./modelRouter");
const modelExecutor = require("./modelExecutor");
const {
  EVIDENCE_ASSOCIATION_SPECIALIST_ID,
  normalizeSpecialistId,
  specialistIdentity
} = require("./specialistIdentity");
const intelligenceEngine = require("./intelligenceEngine");
const { getEvidenceWeights, computeAggregateEvidenceQuality } = require("./evidenceWeighting");
const { getInformationGaps, getGapSummary } = require("./informationGapDetector");
const claimEngine = require("./claimEngine");

const SYNTHESIS_CAPABILITY = "balanced";
const SYNTHESIS_DOC_ID = "latest";

const SHERLOCK_SYNTHESIS_PROMPT = [
  "You are SHERLOCK, the Lead Detective evaluating a completed investigation.",
  "Your role is to aggregate specialist findings, resolve disagreements,",
  "rank evidence, determine overall confidence, and produce a final conclusion.",
  "",
  "You MUST return valid JSON only. No additional text, markdown, code fences, or explanation.",
  "",
  "Return format:",
  "{",
  '  "conclusion": "<3-5 sentence investigation conclusion answering the original request>",',
  '  "summary": "<1-2 sentence high-level summary of key findings>",',
  '  "keyFindings": ["<finding summary 1>", "<finding summary 2>"],',
  '  "contradictions": ["<description of any disagreement between specialists>"' +
    ']',
  '  "evidenceQuality": "<Strong | Moderate | Weak | Inconclusive>",',
  '  "recommendations": ["<follow-up action 1>", "<follow-up action 2>"],',
  '  "sectionConfidence": {',
  '    "<domain>": { "classification": "<Confirmed | Supported | Likely | Possible | Unknown>", "rationale": "<brief explanation>" }',
  "  }",
  "}",
  "",
  "Confidence classification meanings:",
  "- Confirmed: Multiple corroborating sources, no contradictions, high-weight evidence",
  "- Supported: Evidence supports this finding, minor uncertainties remain",
  "- Likely: Evidence suggests this is true but gaps exist",
  "- Possible: Some indications but insufficient evidence to conclude",
  "- Unknown: No evidence available or evidence is too contradictory",
  "",
  "Rules:",
  "- Present conclusions supported by evidence, not speculation.",
  "- If specialists disagree, describe the disagreement and how it impacts confidence.",
  "- Never invent facts, files, dates, or evidence not present in the findings.",
  "- If insufficient evidence exists, say so clearly.",
  "- When evidence and inference conflict, prefer evidence.",
  "- Never hide uncertainty.",
  "- Every domain must receive one of the five classification levels."
].join("\n");

/* ------------------------------------------------------------------ */
/*  Internal helpers                                                   */
/* ------------------------------------------------------------------ */

function db() {
  return getFirestore();
}

async function loadInvestigation(investigationId) {
  const snap = await db()
    .collection("investigations")
    .doc(investigationId)
    .get();
  return snap.exists ? { id: snap.id, ...snap.data() } : null;
}

async function loadPlan(investigationId, planId) {
  const snap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("plans")
    .doc(planId)
    .get();
  return snap.exists ? { id: snap.id, ...snap.data() } : null;
}

async function loadFindings(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("findings")
    .orderBy("createdAt", "desc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function loadEvidence(investigationId, evidenceIds) {
  if (!evidenceIds || evidenceIds.length === 0) return [];
  const deduped = [...new Set(evidenceIds)];
  const results = [];
  for (const eid of deduped) {
    const snap = await db()
      .collection("investigations")
      .doc(investigationId)
      .collection("evidence")
      .doc(eid)
      .get();
    if (snap.exists) {
      results.push({ evidenceId: eid, ...snap.data() });
    }
  }
  return results;
}

async function loadDecisions(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("decisions")
    .orderBy("createdAt", "desc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

/* ------------------------------------------------------------------ */
/*  Aggregation logic                                                  */
/* ------------------------------------------------------------------ */

function groupFindingsByAgent(findings) {
  const groups = { smith: [], [EVIDENCE_ASSOCIATION_SPECIALIST_ID]: [], watson: [] };
  for (const f of findings) {
    const agent = normalizeSpecialistId(f.agent || "unknown");
    if (groups[agent]) {
      groups[agent].push(f);
    } else {
      groups[agent] = [f];
    }
  }
  return groups;
}

function computeAverageConfidence(findings) {
  const withConfidence = findings.filter((f) => f.confidence != null);
  if (withConfidence.length === 0) return null;
  const sum = withConfidence.reduce((acc, f) => acc + Number(f.confidence), 0);
  return Math.round((sum / withConfidence.length) * 100) / 100;
}

function detectContradictions(groups) {
  const contradictions = [];
  const allAgents = Object.keys(groups).filter((a) => groups[a].length > 0);
  if (allAgents.length < 2) return contradictions;

  const highConfFindings = [];
  for (const [agent, findings] of Object.entries(groups)) {
    for (const f of findings) {
      if (f.confidence != null && Number(f.confidence) >= 0.7) {
        highConfFindings.push({ agent, finding: f });
      }
    }
  }

  for (let i = 0; i < highConfFindings.length; i++) {
    for (let j = i + 1; j < highConfFindings.length; j++) {
      const a = highConfFindings[i];
      const b = highConfFindings[j];
      if (a.agent === b.agent) continue;
      const summaryA = (a.finding.summary || "").toLowerCase();
      const summaryB = (b.finding.summary || "").toLowerCase();
      const contradictionSignals = [
        "not found", "no evidence", "reject",
        "corrupt", "invalid", "untrustworthy"
      ];
      const signalsA = contradictionSignals.some((s) => summaryA.includes(s));
      const signalsB = contradictionSignals.some((s) => summaryB.includes(s));
      if (signalsA !== signalsB) {
        contradictions.push({
          description: `${a.agent} and ${b.agent} disagree on evidence quality`,
          agents: [a.agent, b.agent],
          impact: "reduces overall confidence"
        });
      }
    }
  }

  return contradictions;
}

function detectEvidenceContradictions(evidence) {
  const claims = evidence.flatMap((item) => {
    const content = String(item.extractedContent || item.contentPreview || "");
    return content.split(/\r?\n|(?<=[.!?])\s+/)
      .map((text) => text.trim())
      .filter(Boolean)
      .map((text) => {
        const lower = text.toLowerCase();
        const temporalPosition = /\b(before|prior to|earlier than)\b/.test(lower)
          ? "before"
          : /\b(after|following|later than|until after)\b/.test(lower)
            ? "after"
            : null;
        return temporalPosition ? { text, lower, temporalPosition } : null;
      })
      .filter(Boolean);
  });

  for (let i = 0; i < claims.length; i++) {
    for (let j = i + 1; j < claims.length; j++) {
      const a = claims[i];
      const b = claims[j];
      if (a.temporalPosition === b.temporalPosition) continue;
      const termsA = new Set(a.lower.match(/[a-z][a-z0-9-]{4,}/g) || []);
      const sharedTerms = (b.lower.match(/[a-z][a-z0-9-]{4,}/g) || [])
        .filter((term) => termsA.has(term) && !["before", "after", "until", "following", "earlier", "later"].includes(term));
      if (sharedTerms.length < 2) continue;
      return [`The evidence contains opposing temporal claims: "${a.text.slice(0, 240)}" and "${b.text.slice(0, 240)}".`];
    }
  }
  return [];
}

function determineOverallConfidence(groups, contradictions) {
  const agentConfidences = {};
  for (const [agent, findings] of Object.entries(groups)) {
    if (findings.length > 0) {
      agentConfidences[agent] = computeAverageConfidence(findings);
    }
  }

  const confidenceValues = Object.values(agentConfidences).filter((c) => c != null);
  if (confidenceValues.length === 0) return { level: "low", score: null };

  const averageConfidence = confidenceValues.reduce((a, b) => a + b, 0) / confidenceValues.length;
  const penalty = contradictions.length * 0.1;
  const adjusted = Math.max(0, averageConfidence - penalty);

  let level;
  if (adjusted >= 0.7) level = "high";
  else if (adjusted >= 0.4) level = "medium";
  else level = "low";

  return { level, score: Math.round(adjusted * 100) / 100 };
}

/**
 * Map a numeric confidence score to the 5-level classification.
 * Confirmed >= 0.85 | Supported >= 0.65 | Likely >= 0.45 | Possible >= 0.25 | Unknown < 0.25
 */
function confidenceToClassification(score) {
  if (score == null) return "Unknown";
  if (score >= 0.85) return "Confirmed";
  if (score >= 0.65) return "Supported";
  if (score >= 0.45) return "Likely";
  if (score >= 0.25) return "Possible";
  return "Unknown";
}

function classificationToLabel(classification) {
  const labels = {
    Confirmed: "Confirmed — multiple corroborating sources, no contradictions",
    Supported: "Supported — evidence supports this finding, minor uncertainties remain",
    Likely: "Likely — evidence suggests this is true but gaps exist",
    Possible: "Possible — some indications but insufficient evidence to conclude",
    Unknown: "Unknown — no evidence available or evidence is too contradictory"
  };
  return labels[classification] || classification;
}

function computeEvidenceQuality(evidence) {
  if (evidence.length === 0) return "Inconclusive";
  const withContent = evidence.filter((e) => e.contentPreview || e.extractedContent);
  if (withContent.length === 0) return "Weak";
  const ratio = withContent.length / evidence.length;
  if (ratio >= 0.8) return "Strong";
  if (ratio >= 0.5) return "Moderate";
  return "Weak";
}

function rankFindingsByConfidence(findings) {
  return [...findings]
    .filter((f) => f.confidence != null)
    .sort((a, b) => Number(b.confidence) - Number(a.confidence));
}

function buildSpecialistSummaries(groups) {
  const summaries = {};
  for (const [agent, findings] of Object.entries(groups)) {
    if (findings.length === 0) {
      summaries[agent] = { findingCount: 0, averageConfidence: null };
      continue;
    }
    const avgConf = computeAverageConfidence(findings);
    const topFinding = rankFindingsByConfidence(findings)[0] || null;
    summaries[agent] = {
      findingCount: findings.length,
      averageConfidence: avgConf,
      topSummary: topFinding ? topFinding.summary || null : null
    };
  }
  return summaries;
}

function cleanFirestoreValue(value) {
  if (Array.isArray(value)) return value.filter((v) => v !== undefined).map(cleanFirestoreValue);
  if (value && typeof value === "object" && !(value instanceof Date) && Object.getPrototypeOf(value) === Object.prototype) {
    return Object.fromEntries(Object.entries(value)
      .filter(([, v]) => v !== undefined)
      .map(([k, v]) => [k, cleanFirestoreValue(v)]));
  }
  return value;
}

/* ------------------------------------------------------------------ */
/*  Prompt builder                                                     */
/* ------------------------------------------------------------------ */

function buildSynthesisPrompt(investigation, plan, groups, contradictions, evidence, decisions, claimSummary) {
  const parts = ["=== ORIGINAL INVESTIGATION REQUEST ==="];

  if (investigation) {
    parts.push(`Investigation ID: ${investigation.investigationId || investigation.id}`);
  }
  if (plan) {
    parts.push(`Intent: ${plan.intent || "unknown"}`);
    parts.push(`Plan ID: ${plan.planId || plan.id}`);
    parts.push("---");
  }

  for (const [agent, findings] of Object.entries(groups)) {
    if (findings.length === 0) continue;
    parts.push(`=== ${agent.toUpperCase()} FINDINGS ===`);
    for (const f of findings) {
      parts.push(`- Confidence: ${f.confidence ?? "N/A"}`);
      parts.push(`  Summary: ${f.summary || "No summary"}`);
      if (f.flags && f.flags.length > 0) {
        parts.push(`  Flags: ${f.flags.join(", ")}`);
      }
      if (f.structures && f.structures.length > 0) {
        parts.push(`  Structures: ${f.structures.join(", ")}`);
      }
      if (f.relationships && f.relationships.length > 0) {
        parts.push(`  Relationships: ${f.relationships.join(", ")}`);
      }
      if (f.anchors && f.anchors.length > 0) {
        parts.push(`  Anchors: ${f.anchors.join(", ")}`);
      }
      if (f.sequences && f.sequences.length > 0) {
        parts.push(`  Sequences: ${f.sequences.join(", ")}`);
      }
      if (f.milestones && f.milestones.length > 0) {
        parts.push(`  Milestones: ${f.milestones.join(", ")}`);
      }
      if (f.mergedItems && f.mergedItems.length > 0) {
        parts.push(`  Merged Items: ${f.mergedItems.join(", ")}`);
      }
    }
  }

  if (contradictions.length > 0) {
    parts.push("=== CONTRADICTIONS DETECTED ===");
    for (const c of contradictions) {
      parts.push(`- ${c.description} (${c.agents.join(", ")}) — ${c.impact}`);
    }
  }

  if (evidence.length > 0) {
    parts.push("=== SUPPORTING EVIDENCE ===");
    for (const e of evidence.slice(0, 10)) {
      const preview = (e.contentPreview || e.extractedContent || "").slice(0, 200);
      parts.push(`- Evidence ${e.evidenceId}: ${preview}`);
    }
  }

  if (decisions.length > 0) {
    const workerDecisions = decisions.filter((d) => d.agent !== "theco").slice(0, 5);
    if (workerDecisions.length > 0) {
      parts.push("=== WORKER DECISIONS ===");
      for (const d of workerDecisions) {
        parts.push(`- ${d.agent}: ${d.decision || "unknown"} (confidence: ${d.confidence ?? "N/A"})`);
      }
    }
  }

  // Include claims summary if available
  if (claimSummary && claimSummary.total > 0) {
    parts.push("=== KNOWLEDGE CLAIMS ===");
    parts.push(`Total claims: ${claimSummary.total}`);
    parts.push(`By status: ${JSON.stringify(claimSummary.byStatus)}`);
    parts.push(`Average confidence: ${claimSummary.averageConfidence}`);
    if (claimSummary.byDomain) {
      parts.push(`By domain: ${JSON.stringify(claimSummary.byDomain)}`);
    }
  }

  parts.push("");
  parts.push("Based on the above findings, evidence, and knowledge claims, produce your investigation conclusion in JSON format.");

  return parts.join("\n");
}

/**
 * Build a synthesis prompt that includes previous revision context.
 */
function buildRevisionSynthesisPrompt(investigation, plan, groups, contradictions, evidence, decisions, previousSynthesis, revision, claimSummary) {
  const parts = [buildSynthesisPrompt(investigation, plan, groups, contradictions, evidence, decisions, claimSummary)];

  if (previousSynthesis && revision > 1) {
    parts.push("");
    parts.push("=== PREVIOUS SYNTHESIS (Revision " + (revision - 1) + ") ===");
    parts.push("Previous conclusion: " + (previousSynthesis.conclusion || "N/A"));
    parts.push("Previous confidence: " + (previousSynthesis.confidence || "N/A"));
    if (previousSynthesis.keyFindings && previousSynthesis.keyFindings.length > 0) {
      parts.push("Previous key findings:");
      for (const kf of previousSynthesis.keyFindings) {
        parts.push("- " + kf);
      }
    }
    if (previousSynthesis.recommendations && previousSynthesis.recommendations.length > 0) {
      parts.push("Previous recommendations:");
      for (const r of previousSynthesis.recommendations) {
        parts.push("- " + r);
      }
    }

    // Intelligence context from previous revision
    if (previousSynthesis.domainConfidence) {
      parts.push("Previous domain confidence:");
      const domains = previousSynthesis.domainConfidence.domains || previousSynthesis.domainConfidence;
      for (const [domain, data] of Object.entries(domains)) {
        if (data && data.score != null) {
          parts.push("- " + domain + ": " + data.score + " (" + data.evidenceCount + " evidence items)");
        }
      }
    }
    if (previousSynthesis.informationGaps && previousSynthesis.informationGaps.total > 0) {
      parts.push("Previous information gaps: " + previousSynthesis.informationGaps.total + " (high: " + previousSynthesis.informationGaps.bySeverity?.high + ")");
    }

    parts.push("");
    parts.push("This is Revision " + revision + ". Assess what has changed, what is newly resolved, what remains uncertain, and whether confidence has improved.");
  }

  return parts.join("\n");
}

/* ------------------------------------------------------------------ */
/*  Synthesis result writer                                            */
/* ------------------------------------------------------------------ */

async function writeSynthesis(investigationId, synthesis) {
  const ref = db()
    .collection("investigations")
    .doc(investigationId)
    .collection("synthesis")
    .doc(SYNTHESIS_DOC_ID);

  await ref.set(cleanFirestoreValue({
    ...synthesis,
    updatedAt: FieldValue.serverTimestamp()
  }));

  return synthesis;
}

function buildStructuredFindings(keyFindings, rankedFindings, groups, contradictions) {
  var structured = [];
  for (var i = 0; i < keyFindings.length; i++) {
    var match = rankedFindings[i] || null;
    structured.push({
      finding: keyFindings[i],
      evidenceIds: (match && match.evidenceIds) || [],
      confidence: match ? match.confidence : null,
      agent: match ? match.agent : null,
      index: i
    });
  }
  return structured;
}

function buildStructuredContradictions(contradictionsList, programmaticContradictions, groups) {
  var structured = [];
  for (var i = 0; i < contradictionsList.length; i++) {
    var prog = programmaticContradictions[i] || null;
    structured.push({
      description: contradictionsList[i],
      agents: prog ? prog.agents : [],
      evidenceIds: [],
      status: "unresolved"
    });
  }
  return structured;
}

function buildStructuredRecommendations(recommendations, findings, groups) {
  var structured = [];
  for (var i = 0; i < recommendations.length; i++) {
    structured.push({
      recommendation: recommendations[i],
      basis: "unknown",
      evidenceIds: [],
      specialist: null,
      index: i
    });
  }
  return structured;
}

/**
 * Synthesize a completed investigation into a structured result.
 * Gathers all specialist findings, evidence, and decisions,
 * performs programmatic aggregation, then uses the model to
 * generate a coherent conclusion.
 *
 * Supports revision tracking for progressive investigations.
 * Each revision appends to the finding set and may reference
 * previous synthesis context.
 *
 * @param {string} investigationId
 * @param {string} planId
 * @param {Object} [options] - synthesis options
 * @param {number} [options.revision=1] - report revision number
 * @returns {Object} synthesis result
 */
async function synthesize(investigationId, planId, options = {}) {
  const revision = options.revision || 1;
  logger.info("SHERLOCK_SYNTHESIS_START", { investigationId, planId, revision });

  // Load previous synthesis for context in progressive revisions
  let previousSynthesis = null;
  if (revision > 1) {
    try {
      const prevSnap = await db()
        .collection("investigations")
        .doc(investigationId)
        .collection("synthesis")
        .doc(`revision_${revision - 1}`)
        .get();
      if (prevSnap.exists) previousSynthesis = prevSnap.data();
    } catch (_) {}
  }

  const investigation = await loadInvestigation(investigationId);
  const plan = await loadPlan(investigationId, planId);

  if (!plan) {
    logger.warn("SHERLOCK_SYNTHESIS_SKIP", { investigationId, planId, reason: "plan_not_found" });
    return null;
  }

  const findings = await loadFindings(investigationId);
  const allEvidenceIds = [...new Set(findings.flatMap((f) => f.evidenceIds || []))];
  const evidence = await loadEvidence(investigationId, allEvidenceIds);
  const decisions = await loadDecisions(investigationId);

  const groups = groupFindingsByAgent(findings);
  const contradictions = detectContradictions(groups);
  const evidenceContradictions = detectEvidenceContradictions(evidence);
  const overallConfidence = determineOverallConfidence(groups, contradictions);
  const evidenceQuality = computeEvidenceQuality(evidence);
  const rankedFindings = rankFindingsByConfidence(findings);
  const specialistSummaries = buildSpecialistSummaries(groups);

  // Sherlock decision: evidence retrieval completed (auditable, no reasoning).
  try {
    const { recordAgentDecision } = require("./agentDecisions");
    await recordAgentDecision({
      db: db(),
      investigationId,
      input: {
        agent: "sherlock",
        taskId: null,
        planId: planId || null,
        decision: "RETRIEVAL_COMPLETE",
        action: "Evidence retrieval complete",
        status: "complete",
        confidence: overallConfidence.score != null ? overallConfidence.score : null,
        evidenceIds: allEvidenceIds.slice(0, 50),
        reasonCodes: [
          "FINDINGS_LOADED",
          "EVIDENCE_LOADED",
          contradictions.length ? "CONTRADICTIONS_DETECTED" : "NO_CONTRADICTIONS"
        ],
        summary: `${findings.length} findings and ${evidence.length} evidence items loaded for synthesis.`,
        metadata: {
          findingCount: findings.length,
          evidenceCount: evidence.length,
          contradictionCount: contradictions.length,
          revision
        }
      }
    });
  } catch (err) {
    logger.warn("SHERLOCK_RETRIEVAL_DECISION_FAILED", { investigationId, error: err.message });
  }

  // Generate claims from findings for the claim layer
  let claims = [];
  let claimSummary = null;
  try {
    claims = await claimEngine.generateClaimsFromFindings(investigationId, findings);
    claimSummary = await claimEngine.getClaimSummary(investigationId);
  } catch (err) {
    logger.warn("CLAIM_GENERATION_FAILED", { investigationId, error: err.message });
  }

  let conclusion = null;
  let summary = null;
  let keyFindings = [];
  let contradictionsList = [];
  let recommendations = [];

  try {
    const routePlan = modelRouter.resolve({
      capability: SYNTHESIS_CAPABILITY,
      purpose: "investigation_synthesis",
      agent: "sherlock",
      investigationId,
      maxLatencyMs: 5000,
      allowFallback: true,
      priority: "normal"
    });

    if (routePlan.strategy !== "deny" && routePlan.strategy !== "escalate") {
      const prompt = revision > 1 && previousSynthesis
        ? buildRevisionSynthesisPrompt(investigation, plan, groups, contradictions, evidence, decisions, previousSynthesis, revision, claimSummary)
        : buildSynthesisPrompt(investigation, plan, groups, contradictions, evidence, decisions, claimSummary);
      const modelResponse = await modelExecutor.generate(routePlan, prompt, {
        systemInstruction: SHERLOCK_SYNTHESIS_PROMPT
      });

      const parsed = parseSynthesisResponse(modelResponse);
      if (parsed) {
        conclusion = parsed.conclusion || null;
        summary = parsed.summary || null;
        keyFindings = parsed.keyFindings || [];
        contradictionsList = parsed.contradictions || [];
        recommendations = parsed.recommendations || [];
      }
    }
  } catch (err) {
    logger.warn("SHERLOCK_SYNTHESIS_MODEL_FAILED", {
      investigationId,
      planId,
      error: err.message
    });
  }

  // Load intelligence data for the report
  let domainConfidence = null;
  let evidenceQualityAgg = null;
  let informationGaps = [];
  let gapSummary = null;
  let specialistRecs = [];
  try {
    domainConfidence = await intelligenceEngine.getDomainConfidence(investigationId);
    evidenceQualityAgg = await computeAggregateEvidenceQuality(investigationId);
    gapSummary = await getGapSummary(investigationId);
    informationGaps = await getInformationGaps(investigationId);
    const { getActiveRecommendations } = require("./specialistRecommendations");
    specialistRecs = await getActiveRecommendations(investigationId);
  } catch (err) {
    logger.warn("INTELLIGENCE_LOAD_FAILED", { investigationId, error: err.message });
  }

  // Build section-level 5-classification confidence
  const sectionConfidence = {};
  const domConfData = domainConfidence?.domains || {};
  for (const [domain, data] of Object.entries(domConfData)) {
    if (data && data.score != null) {
      sectionConfidence[domain] = {
        classification: confidenceToClassification(data.score),
        rationale: `Evidence count: ${data.evidenceCount}, contradictions: ${data.contradictionCount}`,
        score: data.score
      };
    }
  }
  if (!sectionConfidence.overall && overallConfidence.score != null) {
    sectionConfidence.overall = {
      classification: confidenceToClassification(overallConfidence.score),
      rationale: `Aggregate of ${evidence.length} evidence items across specialist findings`,
      score: overallConfidence.score
    };
  }

  const structuredFindings = keyFindings.length > 0
    ? buildStructuredFindings(keyFindings, rankedFindings, groups, contradictions)
    : rankedFindings.slice(0, 5).map(function(f) {
        return { finding: f.summary || "No summary provided", evidenceIds: f.evidenceIds || [], confidence: f.confidence, agent: f.agent, index: 0 };
      });

  const structuredContradictions = buildStructuredContradictions(
    [...new Set([...contradictionsList, ...contradictions.map((c) => c.description), ...evidenceContradictions])],
    contradictions,
    groups
  );

  const structuredRecommendations = recommendations.length > 0
    ? buildStructuredRecommendations(recommendations, findings, groups)
    : [];

  const baseConfidenceFactors = {
    evidenceQuality,
    agentConfidenceAverages: Object.fromEntries(
      Object.entries(groups).map(([agent, fs]) => [agent, computeAverageConfidence(fs)])
    ),
    contradictoryFindings: contradictions.length > 0 || evidenceContradictions.length > 0,
    totalFindings: findings.length,
    totalEvidence: evidence.length
  };

  const result = {
    synthesisId: SYNTHESIS_DOC_ID,
    investigationId,
    planId,
    revision,
    status: "complete",
    summary: summary || generateFallbackSummary(plan, groups, overallConfidence),
    conclusion: conclusion || generateFallbackConclusion(plan, groups, overallConfidence),
    keyFindings: keyFindings.length > 0 ? keyFindings : rankedFindings.slice(0, 5).map((f) => f.summary || "No summary provided").filter(Boolean),
    contradictions: [...new Set([
      ...contradictionsList,
      ...contradictions.map((c) => c.description),
      ...evidenceContradictions
     ])],
    evidenceQualityLabel: evidenceQuality,
    confidence: overallConfidence.level,

    specialistSummaries,
    recommendations,

    // 5-level confidence classification per domain
    sectionConfidence,

    // Claim layer data
    claims: claimSummary || { total: 0, byStatus: {}, byDomain: {}, averageConfidence: null },
    claimCount: claimSummary?.total || 0,

    // Specialist recommendations
    specialistRecommendations: specialistRecs.slice(0, 10).map((rec) => ({
      specialist: rec.specialist,
      type: rec.type,
      targetDomain: rec.targetDomain,
      description: rec.description,
      rationale: rec.rationale,
      expectedValue: rec.expectedValue,
      estimatedCost: rec.estimatedCost,
      suggestedQuestion: rec.suggestedQuestion
    })),

    // Structured provenance alongside legacy string arrays
    structuredFindings,
    structuredContradictions,
    structuredRecommendations,
    structuredConclusion: {
      statement: conclusion || generateFallbackConclusion(plan, groups, overallConfidence),
      evidenceIds: allEvidenceIds.slice(0, 50),
      evidenceSufficiency: evidenceQuality === "Strong" ? "sufficient" : evidenceQuality === "Inconclusive" ? "insufficient" : "partial",
      unresolvedQuestions: recommendations.slice(0, 5)
    },

    // Intelligence engine data
    domainConfidence: domainConfidence ? {
      domains: domainConfidence.domains || domainConfidence,
      overall: (domainConfidence.domains && domainConfidence.domains.overall) || { score: overallConfidence.score }
    } : {
      domains: intelligenceEngine.initializeDomainConfidence(),
      overall: { score: overallConfidence.score }
    },
    evidenceQuality: evidenceQualityAgg || {
      average: overallConfidence.score,
      count: evidence.length,
      distribution: { strong: 0, moderate: 0, weak: 0 }
    },
    informationGaps: {
      total: gapSummary?.total || 0,
      bySeverity: gapSummary?.bySeverity || { high: 0, medium: 0, low: 0 },
      byType: gapSummary?.byType || {},
      gaps: informationGaps.slice(0, 10).map((g) => ({
        type: g.type,
        description: g.description,
        severity: g.severity
      }))
    },
    confidenceFactors: {
      ...baseConfidenceFactors,
      domainConfidenceAverages: domainConfidence?.domains
        ? Object.fromEntries(
            Object.entries(domainConfidence.domains).map(([domain, data]) => [domain, data.score])
          )
        : {},
      evidenceWeightAverage: evidenceQualityAgg?.average || null,
      informationGapCount: gapSummary?.total || 0
    },

    createdAt: FieldValue.serverTimestamp()
  };

  await writeSynthesis(investigationId, result);

  // Sherlock decision: synthesis completed (auditable, no reasoning).
  try {
    const { recordAgentDecision } = require("./agentDecisions");
    await recordAgentDecision({
      db: db(),
      investigationId,
      input: {
        agent: "sherlock",
        taskId: null,
        planId: planId || null,
        decision: "SYNTHESIS_COMPLETE",
        action: "Synthesis complete",
        status: "complete",
        confidence: overallConfidence.score != null ? overallConfidence.score : null,
        evidenceIds: allEvidenceIds.slice(0, 50),
        reasonCodes: [evidenceQuality, `confidence:${overallConfidence.level}`],
        summary: result.summary ? String(result.summary).slice(0, 240) : null,
        metadata: {
          planId,
          revision,
          findingCount: findings.length,
          evidenceCount: evidence.length,
          claimCount: claimSummary?.total || 0,
          contradictionCount: contradictions.length
        }
      }
    });
  } catch (err) {
    logger.warn("SHERLOCK_SYNTHESIS_DECISION_FAILED", { investigationId, error: err.message });
  }

  logger.info("SHERLOCK_SYNTHESIS_COMPLETE", {
    investigationId,
    planId,
    confidence: overallConfidence.level,
    findingCount: findings.length,
    evidenceCount: evidence.length,
    contradictionCount: contradictions.length,
    claimCount: claimSummary?.total || 0
  });

  return result;
}

/**
 * Parse a model synthesis response into structured fields.
 */
function parseSynthesisResponse(raw) {
  if (!raw || typeof raw !== "string") return null;

  let cleaned = raw.trim();
  const jsonMatch = cleaned.match(/```(?:json)?\s*([\s\S]*?)```/);
  if (jsonMatch) {
    cleaned = jsonMatch[1].trim();
  }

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

/**
 * Generate a fallback conclusion when the model is unavailable.
 */
function generateFallbackConclusion(plan, groups, overallConfidence) {
  const agentSummary = Object.entries(groups)
    .filter(([, fs]) => fs.length > 0)
    .map(([agent, fs]) => `${specialistIdentity(agent).displayName} (${fs.length} finding${fs.length !== 1 ? "s" : ""})`)
    .join(", ");

  const intent = plan ? plan.intent || "the investigation" : "the investigation";

  if (overallConfidence.level === "high") {
    return `Investigation of ${intent} completed with high confidence. ${agentSummary} produced consistent findings. The evidence supports a clear conclusion.`;
  }
  if (overallConfidence.level === "medium") {
    return `Investigation of ${intent} completed with moderate confidence. ${agentSummary} provided findings, though some uncertainties remain. Further analysis may be beneficial.`;
  }
  return `Investigation of ${intent} completed with low confidence. ${agentSummary} were unable to produce sufficiently reliable findings. The available evidence is inconclusive.`;
}

/**
 * Generate a fallback summary when the model is unavailable.
 */
function generateFallbackSummary(plan, groups, overallConfidence) {
  const totalFindings = Object.values(groups).reduce((sum, fs) => sum + fs.length, 0);
  const agents = Object.entries(groups)
    .filter(([, fs]) => fs.length > 0)
    .map(([agent]) => specialistIdentity(agent).displayName)
    .join(", ");
  const intent = plan ? plan.intent || "request" : "request";

  return `Investigation of "${intent}" produced ${totalFindings} finding${totalFindings !== 1 ? "s" : ""} across ${agents || "no specialists"} with ${overallConfidence.level} confidence.`;
}

module.exports = {
  synthesize,
  groupFindingsByAgent,
  computeAverageConfidence,
  detectContradictions,
  detectEvidenceContradictions,
  determineOverallConfidence,
  computeEvidenceQuality,
  rankFindingsByConfidence,
  buildSpecialistSummaries,
  cleanFirestoreValue,
  parseSynthesisResponse,
  generateFallbackConclusion,
  generateFallbackSummary,
  buildRevisionSynthesisPrompt,
  SYNTHESIS_DOC_ID,
  SHERLOCK_SYNTHESIS_PROMPT
};
