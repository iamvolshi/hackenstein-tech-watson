const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

/**
 * Get the full knowledge graph for an investigation.
 * Combines claims, claim relationships, findings, evidence, and questions.
 */
async function getKnowledgeGraph(investigationId) {
  const [claimsSnap, claimRelsSnap, findingsSnap, evidenceSnap, questionsSnap] = await Promise.all([
    db().collection("investigations").doc(investigationId).collection("claims").get(),
    db().collection("investigations").doc(investigationId).collection("claimRelationships").get(),
    db().collection("investigations").doc(investigationId).collection("findings").get(),
    db().collection("investigations").doc(investigationId).collection("evidence").get(),
    db().collection("investigations").doc(investigationId).collection("questions").get()
  ]);

  const claims = claimsSnap.docs.map((d) => ({ id: d.id, ...d.data() }));
  const claimRelationships = claimRelsSnap.docs.map((d) => ({ id: d.id, ...d.data() }));
  const findings = findingsSnap.docs.map((d) => ({ id: d.id, ...d.data() }));
  const evidence = evidenceSnap.docs.map((d) => ({ id: d.id, ...d.data() }));
  const questions = questionsSnap.docs.map((d) => ({ id: d.id, ...d.data() }));

  // Build node map
  const nodes = [];
  const edges = [];

  // Evidence nodes
  for (const e of evidence) {
    nodes.push({
      id: e.id || e.evidenceId,
      type: "evidence",
      label: e.fileName || e.evidenceId || "Evidence",
      confidence: null,
      status: null
    });
  }

  // Question nodes
  for (const q of questions) {
    nodes.push({
      id: q.questionId || q.id,
      type: "question",
      label: (q.question || "").slice(0, 80),
      confidence: null,
      status: q.status
    });
  }

  // Finding nodes
  for (const f of findings) {
    nodes.push({
      id: f.id,
      type: "finding",
      label: (f.summary || f.type || "Finding").slice(0, 80),
      confidence: f.confidence,
      status: f.status
    });
  }

  // Claim nodes
  for (const c of claims) {
    nodes.push({
      id: c.claimId || c.id,
      type: "claim",
      label: (c.statement || "Claim").slice(0, 80),
      confidence: c.confidence,
      status: c.status,
      domain: c.domain,
      revisionCount: c.revisionCount
    });
  }

  // Evidence → Question edges (from investigation graph)
  for (const q of questions) {
    const qId = q.questionId || q.id;
    for (const eid of (q.evidenceIds || [])) {
      if (nodes.some((n) => n.id === eid)) {
        edges.push({ source: eid, target: qId, type: "leads_to" });
      }
    }
  }

  // Question → Finding edges
  for (const f of findings) {
    const qId = f.questionId;
    if (qId && nodes.some((n) => n.id === qId)) {
      edges.push({ source: qId, target: f.id, type: "answered_by" });
    }
  }

  // Finding → Claim edges
  for (const c of claims) {
    for (const fid of (c.findings || [])) {
      if (nodes.some((n) => n.id === fid)) {
        edges.push({ source: fid, target: c.claimId || c.id, type: "feeds_into" });
      }
    }
  }

  // Claim relationship edges
  for (const r of claimRelationships) {
    if (nodes.some((n) => n.id === r.sourceClaimId) && nodes.some((n) => n.id === r.targetClaimId)) {
      edges.push({ source: r.sourceClaimId, target: r.targetClaimId, type: r.relationshipType });
    }
  }

  return { nodes, edges };
}

/**
 * Find all claims that are relevant to a given query or set of evidence.
 * Used for cross-investigation knowledge reuse.
 */
async function findRelevantClaims(investigationId, query = "", evidenceIds = [], maxResults = 10) {
  const allClaims = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("claims")
    .get();

  const claims = allClaims.docs.map((d) => ({ id: d.id, ...d.data() }));

  if (evidenceIds.length > 0) {
    // Score by overlap with evidence IDs
    const scored = claims.map((c) => {
      const overlap = (c.evidenceIds || []).filter((id) => evidenceIds.includes(id)).length;
      const findingOverlap = (c.findings || []).filter((id) => evidenceIds.includes(id)).length;
      return { ...c, relevanceScore: (overlap + findingOverlap) / Math.max(evidenceIds.length, 1) };
    });
    return scored.sort((a, b) => b.relevanceScore - a.relevanceScore).slice(0, maxResults);
  }

  if (query) {
    const terms = query.toLowerCase().split(/\s+/).filter((t) => t.length > 3);
    const scored = claims.map((c) => {
      const statement = (c.statement || "").toLowerCase();
      const matches = terms.filter((t) => statement.includes(t)).length;
      return { ...c, relevanceScore: terms.length > 0 ? matches / terms.length : 0 };
    });
    return scored.sort((a, b) => b.relevanceScore - a.relevanceScore).slice(0, maxResults);
  }

  return claims.slice(0, maxResults);
}

/**
 * Get knowledge graph statistics.
 */
async function getKnowledgeGraphStats(investigationId) {
  const graph = await getKnowledgeGraph(investigationId);
  const claimNodes = graph.nodes.filter((n) => n.type === "claim");
  const claimEdges = graph.edges.filter((e) => e.type !== "leads_to" && e.type !== "answered_by");

  return {
    totalNodes: graph.nodes.length,
    totalEdges: graph.edges.length,
    claimCount: claimNodes.length,
    claimRelationshipCount: claimEdges.length,
    nodeTypes: graph.nodes.reduce((acc, n) => {
      acc[n.type] = (acc[n.type] || 0) + 1;
      return acc;
    }, {}),
    edgeTypes: graph.edges.reduce((acc, e) => {
      acc[e.type] = (acc[e.type] || 0) + 1;
      return acc;
    }, {})
  };
}

module.exports = {
  getKnowledgeGraph,
  findRelevantClaims,
  getKnowledgeGraphStats
};
