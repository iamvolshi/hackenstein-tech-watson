const { getFirestore, FieldValue } = require("firebase-admin/firestore");

const NODE_TYPES = ["evidence", "question", "specialist_assignment", "finding", "report"];
const EDGE_TYPES = ["leads_to", "generates", "answered_by", "feeds_into", "updates"];

function db() {
  return getFirestore();
}

function graphRef(investigationId) {
  return db().collection("investigations").doc(investigationId).collection("graph");
}

function nodesRef(investigationId) {
  return graphRef(investigationId).collection("nodes");
}

function edgesRef(investigationId) {
  return graphRef(investigationId).collection("edges");
}

async function addNode(investigationId, nodeId, type, label, metadata = {}) {
  if (!NODE_TYPES.includes(type)) {
    throw new Error(`INVALID_NODE_TYPE: "${type}". Valid: ${NODE_TYPES.join(", ")}`);
  }
  const ref = nodesRef(investigationId).doc(nodeId);
  const existing = await ref.get();
  if (existing.exists) return { id: nodeId, ...existing.data(), alreadyExisted: true };
  const node = {
    nodeId,
    type,
    label: label || type,
    metadata: metadata || {},
    createdAt: FieldValue.serverTimestamp()
  };
  await ref.set(node);
  return { ...node, alreadyExisted: false };
}

async function addEdge(investigationId, edgeId, sourceNodeId, targetNodeId, type, metadata = {}) {
  if (!EDGE_TYPES.includes(type)) {
    throw new Error(`INVALID_EDGE_TYPE: "${type}". Valid: ${EDGE_TYPES.join(", ")}`);
  }
  const ref = edgesRef(investigationId).doc(edgeId);
  const existing = await ref.get();
  if (existing.exists) return { id: edgeId, ...existing.data(), alreadyExisted: true };
  const edge = {
    edgeId,
    source: sourceNodeId,
    target: targetNodeId,
    type,
    metadata: metadata || {},
    createdAt: FieldValue.serverTimestamp()
  };
  await ref.set(edge);
  return { ...edge, alreadyExisted: false };
}

async function getNode(investigationId, nodeId) {
  const doc = await nodesRef(investigationId).doc(nodeId).get();
  return doc.exists ? { id: doc.id, ...doc.data() } : null;
}

async function getEdge(investigationId, edgeId) {
  const doc = await edgesRef(investigationId).doc(edgeId).get();
  return doc.exists ? { id: doc.id, ...doc.data() } : null;
}

async function getOutgoingEdges(investigationId, nodeId) {
  const snapshot = await edgesRef(investigationId)
    .where("source", "==", nodeId)
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function getIncomingEdges(investigationId, nodeId) {
  const snapshot = await edgesRef(investigationId)
    .where("target", "==", nodeId)
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function getFullGraph(investigationId) {
  const [nodeSnap, edgeSnap] = await Promise.all([
    nodesRef(investigationId).get(),
    edgesRef(investigationId).get()
  ]);
  return {
    nodes: nodeSnap.docs.map((d) => ({ id: d.id, ...d.data() })),
    edges: edgeSnap.docs.map((d) => ({ id: d.id, ...d.data() }))
  };
}

async function detectCycle(investigationId, sourceNodeId, targetNodeId) {
  const visited = new Set();
  const stack = [targetNodeId];
  while (stack.length > 0) {
    const current = stack.pop();
    if (current === sourceNodeId) return true;
    if (visited.has(current)) continue;
    visited.add(current);
    const outgoing = await getOutgoingEdges(investigationId, current);
    for (const edge of outgoing) {
      stack.push(edge.target);
    }
  }
  return false;
}

async function findQuestionLineage(investigationId, questionId) {
  const lineage = { evidence: [], specialists: [], findings: [], reports: [] };
  const incoming = await getIncomingEdges(investigationId, questionId);
  for (const edge of incoming) {
    if (edge.type === "leads_to") {
      const node = await getNode(investigationId, edge.source);
      if (node && node.type === "evidence") lineage.evidence.push(node);
    }
    if (edge.type === "generates") {
      const node = await getNode(investigationId, edge.source);
      if (node && node.type === "finding") lineage.findings.push(node);
    }
  }
  const outgoing = await getOutgoingEdges(investigationId, questionId);
  for (const edge of outgoing) {
    if (edge.type === "answered_by") {
      const node = await getNode(investigationId, edge.target);
      if (node && node.type === "specialist_assignment") {
        lineage.specialists.push(node);
        const findingEdges = await getOutgoingEdges(investigationId, edge.target);
        for (const fe of findingEdges) {
          if (fe.type === "feeds_into") {
            const fn = await getNode(investigationId, fe.target);
            if (fn && fn.type === "finding") lineage.findings.push(fn);
          }
        }
      }
    }
  }
  const reportEdges = await getIncomingEdges(investigationId, "report_latest");
  for (const edge of reportEdges) {
    if (edge.type === "updates") {
      const node = await getNode(investigationId, edge.source);
      if (node) lineage.reports.push(node);
    }
  }
  return lineage;
}

async function recordEvidenceQuestion(investigationId, evidenceId, questionId, questionText) {
  await addNode(investigationId, evidenceId, "evidence", `Evidence: ${evidenceId.slice(0, 20)}`, { evidenceId });
  await addNode(investigationId, questionId, "question", questionText, { question: questionText });
  await addEdge(investigationId, `edge_${evidenceId}_${questionId}`, evidenceId, questionId, "leads_to");
}

async function recordQuestionAssignment(investigationId, questionId, assignmentId, agent) {
  await addNode(investigationId, assignmentId, "specialist_assignment", `Specialist: ${agent}`, { agent, assignmentId });
  await addEdge(investigationId, `edge_${questionId}_${assignmentId}`, questionId, assignmentId, "answered_by");
}

async function recordAssignmentFinding(investigationId, assignmentId, findingId, summary) {
  await addNode(investigationId, findingId, "finding", summary, { findingId, summary });
  await addEdge(investigationId, `edge_${assignmentId}_${findingId}`, assignmentId, findingId, "feeds_into");
}

async function recordFindingQuestion(investigationId, findingId, questionId, questionText) {
  await addNode(investigationId, questionId, "question", questionText, { question: questionText });
  await addEdge(investigationId, `edge_${findingId}_${questionId}`, findingId, questionId, "generates");
}

async function recordReportUpdate(investigationId, findingIds, reportRevision) {
  const reportNodeId = `report_revision_${reportRevision}`;
  await addNode(investigationId, reportNodeId, "report", `Report Revision ${reportRevision}`, { revision: reportRevision });
  for (const findingId of findingIds) {
    await addEdge(investigationId, `edge_${findingId}_${reportNodeId}`, findingId, reportNodeId, "updates");
  }
}

module.exports = {
  addNode, addEdge, getNode, getEdge,
  getOutgoingEdges, getIncomingEdges, getFullGraph,
  detectCycle, findQuestionLineage,
  recordEvidenceQuestion, recordQuestionAssignment,
  recordAssignmentFinding, recordFindingQuestion, recordReportUpdate,
  NODE_TYPES, EDGE_TYPES
};
