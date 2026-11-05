const { getFirestore } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

async function explainInvestigation(investigationId) {
  const investigation = await db()
    .collection("investigations")
    .doc(investigationId)
    .get()
    .then((d) => d.exists ? { id: d.id, ...d.data() } : null);
  if (!investigation) return null;

  const [findingsSn, decisionsSn, claimsSn, questionsSn, synthesisSn, planSn] = await Promise.all([
    db().collection("investigations").doc(investigationId).collection("findings").get(),
    db().collection("investigations").doc(investigationId).collection("decisions").get(),
    db().collection("investigations").doc(investigationId).collection("claims").get(),
    db().collection("investigations").doc(investigationId).collection("questions").get(),
    db().collection("investigations").doc(investigationId).collection("synthesis").doc("latest").get(),
    db().collection("investigations").doc(investigationId).collection("plans").limit(1).get()
  ]);

  const findings = findingsSn.docs.map((d) => ({ id: d.id, ...d.data() }));
  const decisions = decisionsSn.docs.map((d) => ({ id: d.id, ...d.data() }));
  const claims = claimsSn.docs.map((d) => ({ id: d.id, ...d.data() }));
  const questions = questionsSn.docs.map((d) => ({ id: d.id, ...d.data() }));
  const synthesis = synthesisSn.exists ? synthesisSn.data() : null;
  const plan = planSn.docs[0]?.data() || null;

  const explanation = {
    investigationId,
    what: {
      question: investigation.question || plan?.intent || "Not recorded",
      status: investigation.status,
      depth: investigation.investigationDepth || 0,
      phase: investigation.progressivePhase || "unknown"
    },
    why: {
      triggeredBy: decisions.filter((d) => d.agent === "theco").slice(0, 5).map((d) => ({
        decision: d.decision,
        reasonCodes: d.reasonCodes || [],
        summary: d.summary || d.decision
      })),
      specialistSelections: decisions.filter((d) => d.agent !== "theco").slice(0, 10).map((d) => ({
        agent: d.agent,
        decision: d.decision,
        reasonCodes: d.reasonCodes || []
      }))
    },
    whatWasFound: {
      totalFindings: findings.length,
      topFindings: findings.sort((a, b) => (b.confidence || 0) - (a.confidence || 0)).slice(0, 5).map((f) => ({
        summary: f.summary,
        confidence: f.confidence,
        agent: f.agent
      })),
      totalClaims: claims.length,
      claimsByStatus: claims.reduce((acc, c) => {
        acc[c.status] = (acc[c.status] || 0) + 1;
        return acc;
      }, {})
    },
    howItWasFound: {
      questionsGenerated: questions.length,
      questionsAnswered: questions.filter((q) => q.status === "answered").length,
      decisionsCount: decisions.length,
      phasesTraversed: investigation.progressivePhase ? extractPhases(investigation) : []
    },
    whatWasConcluded: synthesis ? {
      summary: synthesis.summary,
      conclusion: synthesis.conclusion,
      confidence: synthesis.confidence,
      evidenceQuality: synthesis.evidenceQuality,
      keyFindings: (synthesis.keyFindings || []).slice(0, 5)
    } : null,
    traceability: {
      hasEvidence: findings.some((f) => (f.evidenceIds || []).length > 0),
      hasProvenance: claims.some((c) => (c.specialists || []).length > 0),
      hasDecisions: decisions.length > 0,
      hasQuestions: questions.length > 0,
      hasSynthesis: !!synthesis,
      claimToEvidenceLinks: claims.reduce((sum, c) => sum + (c.evidenceIds || []).length, 0),
      findingToClaimLinks: claims.reduce((sum, c) => sum + (c.findings || []).length, 0)
    }
  };

  return explanation;
}

async function explainDecision(investigationId, decisionId) {
  const decision = await db()
    .collection("investigations").doc(investigationId)
    .collection("decisions").doc(decisionId)
    .get()
    .then((d) => d.exists ? { id: d.id, ...d.data() } : null);
  if (!decision) return null;

  // Find related context
  const relatedFindings = decision.assignmentIds?.length > 0
    ? await db()
        .collection("investigations").doc(investigationId)
        .collection("findings")
        .where("assignmentId", "in", decision.assignmentIds.slice(0, 10))
        .get()
        .then((snap) => snap.docs.map((d) => ({ id: d.id, ...d.data() })))
    : [];

  return {
    decisionId: decision.id,
    agent: decision.agent,
    type: decision.type,
    decision: decision.decision,
    reasonCodes: decision.reasonCodes || [],
    summary: decision.summary || null,
    createdAt: decision.createdAt,
    context: {
      relatedFindingCount: relatedFindings.length,
      relatedFindings: relatedFindings.slice(0, 5).map((f) => ({
        id: f.id,
        summary: f.summary,
        confidence: f.confidence
      })),
      planId: decision.planId
    }
  };
}

async function explainClaim(investigationId, claimId) {
  const ce = require("./claimEngine");
  const da = require("./deterministicAnalysis");
  const ah = require("./alternativeHypothesis");
  const ad = require("./assumptionDetection");

  const [claim, history, relationships, hypotheses, assumptions, provenance] = await Promise.all([
    ce.getClaim(investigationId, claimId),
    ce.getClaimHistory(investigationId, claimId),
    ce.getClaimRelationships(investigationId, claimId),
    ah.getHypotheses(investigationId, claimId),
    ad.getAssumptions(investigationId, claimId),
    da.validateProvenance(investigationId, claimId)
  ]);

  if (!claim) return null;

  return {
    claimId,
    statement: claim.statement,
    status: claim.status,
    confidence: claim.confidence,
    domain: claim.domain,
    provenance,
    revisionCount: claim.revisionCount,
    currentRevision: claim.currentRevision,
    history: history.map((h) => ({
      revision: h.revision,
      revisionType: h.revisionType,
      statement: h.statement,
      confidence: h.confidence,
      status: h.status
    })),
    relationships: {
      outgoing: (relationships.outgoing || []).map((r) => ({
        target: r.targetClaimId,
        type: r.relationshipType
      })),
      incoming: (relationships.incoming || []).map((r) => ({
        source: r.sourceClaimId,
        type: r.relationshipType
      }))
    },
    supportingEvidence: (claim.evidenceIds || []).length,
    supportingFindings: (claim.findings || []).length,
    specialists: claim.specialists || [],
    alternativeHypotheses: hypotheses.map((h) => ({
      type: h.type,
      hypothesis: h.hypothesis,
      confidence: h.confidence,
      source: h.source
    })),
    hiddenAssumptions: assumptions.map((a) => ({
      type: a.type,
      assumption: a.assumption,
      confidence: a.confidence
    }))
  };
}

function extractPhases(investigation) {
  const phases = ["queued", "running", "synthesizing", "generating_questions", "investigating", "refining", "completed"];
  const idx = phases.indexOf(investigation.progressivePhase);
  return idx >= 0 ? phases.slice(0, idx + 1) : [investigation.progressivePhase].filter(Boolean);
}

module.exports = {
  explainInvestigation,
  explainDecision,
  explainClaim
};
