const { getFirestore } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

async function estimateClaimImpact(investigationId, claimId, proposedChanges = {}) {
  const ce = require("./claimEngine");
  const claim = await ce.getClaim(investigationId, claimId);
  if (!claim) return null;

  const deltaConfidence = proposedChanges.confidence != null
    ? Number(proposedChanges.confidence) - (claim.confidence || 0)
    : 0;

  const downstream = await findDownstreamClaims(investigationId, claimId);
  const upstream = await findUpstreamClaims(investigationId, claimId);
  const contradictions = await findContradictingClaims(investigationId, claimId);
  const relatedFindings = await findRelatedFindings(investigationId, claimId);

  const impact = {
    claimId,
    statement: (claim.statement || "").slice(0, 200),
    currentConfidence: claim.confidence,
    proposedConfidence: proposedChanges.confidence ?? claim.confidence,
    deltaConfidence,
    downstreamClaimCount: downstream.length,
    downstreamClaims: downstream.map((c) => ({
      claimId: c.claimId || c.id,
      statement: (c.statement || "").slice(0, 120),
      confidence: c.confidence
    })),
    upstreamClaimCount: upstream.length,
    upstreamClaims: upstream.map((c) => ({
      claimId: c.claimId || c.id,
      statement: (c.statement || "").slice(0, 120),
      confidence: c.confidence
    })),
    contradictionCount: contradictions.length,
    contradictions: contradictions.map((c) => ({
      claimId: c.claimId || c.id,
      statement: (c.statement || "").slice(0, 120),
      relationshipType: "contradicts"
    })),
    relatedFindingsCount: relatedFindings.length,
    relatedFindings: relatedFindings.map((f) => ({
      findingId: f.id,
      summary: (f.summary || "").slice(0, 120),
      agent: f.agent
    })),
    severity: deltaConfidence < -0.2 ? "high" : deltaConfidence < -0.1 ? "medium" : deltaConfidence > 0.2 ? "positive" : "low"
  };

  return impact;
}

async function findDownstreamClaims(investigationId, claimId) {
  const da = require("./deterministicAnalysis");
  return da.dependencyTraversal(investigationId, claimId, "downstream");
}

async function findUpstreamClaims(investigationId, claimId) {
  const da = require("./deterministicAnalysis");
  return da.dependencyTraversal(investigationId, claimId, "upstream");
}

async function findContradictingClaims(investigationId, claimId) {
  const da = require("./deterministicAnalysis");
  return da.detectContradictions(investigationId, claimId);
}

async function findRelatedFindings(investigationId, claimId) {
  const ce = require("./claimEngine");
  const claim = await ce.getClaim(investigationId, claimId);
  if (!claim) return [];

  const findingIds = claim.findings || [];
  if (findingIds.length === 0) return [];

  const snap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("findings")
    .where("__name__", "in", findingIds.slice(0, 30))
    .get();

  return snap.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function analyzeBulkImpact(investigationId, claimChanges) {
  const results = [];
  for (const change of claimChanges) {
    const impact = await estimateClaimImpact(investigationId, change.claimId, change.changes);
    if (impact) results.push(impact);
  }

  const totalDownstream = results.reduce((s, r) => s + r.downstreamClaimCount, 0);
  const totalContradictions = results.reduce((s, r) => s + r.contradictionCount, 0);
  const highSeverity = results.filter((r) => r.severity === "high").length;

  return {
    impacts: results,
    summary: {
      totalClaims: results.length,
      totalDownstream,
      totalContradictions,
      highSeverityChanges: highSeverity
    }
  };
}

module.exports = {
  estimateClaimImpact,
  findDownstreamClaims,
  findUpstreamClaims,
  findContradictingClaims,
  findRelatedFindings,
  analyzeBulkImpact
};
