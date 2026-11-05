const { getFirestore } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

async function loadClaimGraph(investigationId) {
  const ce = require("./claimEngine");
  const [allClaims, allRels] = await Promise.all([
    ce.getClaims(investigationId),
    db().collection("investigations").doc(investigationId).collection("claimRelationships").get()
  ]);
  const relationships = allRels.docs.map((d) => d.data());
  return { claims: allClaims, relationships };
}

async function detectContradictions(investigationId, claimId) {
  const { claims, relationships } = await loadClaimGraph(investigationId);
  const contradictions = [];

  for (const rel of relationships) {
    if (rel.relationshipType !== "contradicts") continue;
    if (rel.sourceClaimId !== claimId && rel.targetClaimId !== claimId) continue;
    const otherId = rel.sourceClaimId === claimId ? rel.targetClaimId : rel.sourceClaimId;
    const other = claims.find((c) => (c.claimId || c.id) === otherId);
    contradictions.push({
      claimId: otherId,
      statement: other ? (other.statement || "").slice(0, 200) : "unknown",
      relationshipId: rel.edgeId || rel.id,
      type: "direct"
    });
  }
  return contradictions;
}

async function detectCircularDependencies(investigationId) {
  const { claims, relationships } = await loadClaimGraph(investigationId);
  const dependsOnEdges = relationships.filter((r) => r.relationshipType === "depends_on");
  const adj = {};
  for (const e of dependsOnEdges) {
    if (!adj[e.sourceClaimId]) adj[e.sourceClaimId] = [];
    adj[e.sourceClaimId].push(e.targetClaimId);
  }

  const visited = new Set();
  const recStack = new Set();
  const cycles = [];

  function dfs(nodeId, path) {
    visited.add(nodeId);
    recStack.add(nodeId);
    for (const neighbor of (adj[nodeId] || [])) {
      if (!visited.has(neighbor)) {
        dfs(neighbor, [...path, neighbor]);
      } else if (recStack.has(neighbor)) {
        const cyclePath = [...path, neighbor];
        cycles.push(cyclePath);
      }
    }
    recStack.delete(nodeId);
  }

  for (const c of claims) {
    const cid = c.claimId || c.id;
    if (!visited.has(cid)) dfs(cid, [cid]);
  }

  return cycles.map((path) => ({
    cyclePath: path,
    length: path.length,
    description: `Circular dependency: ${path.join(" → ")}`
  }));
}

async function detectOrphanClaims(investigationId) {
  const { claims, relationships } = await loadClaimGraph(investigationId);
  const connectedIds = new Set();
  for (const r of relationships) {
    connectedIds.add(r.sourceClaimId);
    connectedIds.add(r.targetClaimId);
  }

  return claims.filter((c) => {
    const cid = c.claimId || c.id;
    return !connectedIds.has(cid) && (c.findings || []).length === 0 && (c.evidenceIds || []).length === 0;
  }).map((c) => ({
    claimId: c.claimId || c.id,
    statement: (c.statement || "").slice(0, 200),
    confidence: c.confidence
  }));
}

async function validateProvenance(investigationId, claimId) {
  const ce = require("./claimEngine");
  const claim = await ce.getClaim(investigationId, claimId);
  if (!claim) return { valid: false, errors: ["Claim not found"] };

  const errors = [];
  const warnings = [];

  if (!claim.statement || claim.statement.length < 10) {
    errors.push("Claim statement is missing or too short");
  }

  if ((claim.findings || []).length === 0 && (claim.evidenceIds || []).length === 0) {
    warnings.push("Claim has no supporting findings or evidence");
  }

  if ((claim.specialists || []).length === 0) {
    warnings.push("No specialist attribution recorded");
  }

  if (claim.confidence == null) {
    warnings.push("Confidence not set");
  }

  return {
    valid: errors.length === 0,
    errors,
    warnings,
    findingCount: (claim.findings || []).length,
    evidenceCount: (claim.evidenceIds || []).length,
    specialistCount: (claim.specialists || []).length,
    hasConfidence: claim.confidence != null,
    hasDomain: !!claim.domain,
    hasRevision: (claim.revisionCount || 0) > 0
  };
}

async function dependencyTraversal(investigationId, claimId, direction = "downstream") {
  const { claims, relationships } = await loadClaimGraph(investigationId);
  const dependsOnEdges = relationships.filter((r) => r.relationshipType === "depends_on");

  const graph = {};
  for (const c of claims) {
    const cid = c.claimId || c.id;
    if (!graph[cid]) graph[cid] = { claim: c, upstream: [], downstream: [] };
  }

  for (const e of dependsOnEdges) {
    if (graph[e.sourceClaimId]) graph[e.sourceClaimId].upstream.push(e.targetClaimId);
    if (graph[e.targetClaimId]) graph[e.targetClaimId].downstream.push(e.sourceClaimId);
  }

  const visited = new Set();
  const result = [];
  const queue = [claimId];

  while (queue.length > 0) {
    const current = queue.shift();
    if (visited.has(current)) continue;
    visited.add(current);
    if (current !== claimId && graph[current]) {
      result.push(graph[current].claim);
    }
    const neighbors = direction === "downstream"
      ? (graph[current]?.downstream || [])
      : (graph[current]?.upstream || []);
    for (const n of neighbors) {
      if (!visited.has(n)) queue.push(n);
    }
  }

  return result;
}

async function getAnalysisSummary(investigationId, claimId) {
  const ce = require("./claimEngine");
  const claim = await ce.getClaim(investigationId, claimId);
  if (!claim) return null;

  const [contradictions, provenance, downstream, upstream] = await Promise.all([
    detectContradictions(investigationId, claimId),
    validateProvenance(investigationId, claimId),
    dependencyTraversal(investigationId, claimId, "downstream"),
    dependencyTraversal(investigationId, claimId, "upstream")
  ]);

  return {
    claimId,
    contradictions,
    provenance,
    downstreamCount: downstream.length,
    upstreamCount: upstream.length,
    findingCount: (claim.findings || []).length,
    evidenceCount: (claim.evidenceIds || []).length,
    specialistCount: (claim.specialists || []).length,
    revisionCount: claim.revisionCount || 1
  };
}

module.exports = {
  detectContradictions,
  detectCircularDependencies,
  detectOrphanClaims,
  validateProvenance,
  dependencyTraversal,
  getAnalysisSummary,
  loadClaimGraph
};
