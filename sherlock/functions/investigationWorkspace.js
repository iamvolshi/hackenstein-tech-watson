const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { ensureInvestigationDoc } = require("./telemetryMirror");
const { normalizePlan } = require("./theco/normalizePlan");
const { validatePlan } = require("./theco/validatePlan");
const theco = require("./theco");
const { EVIDENCE_ASSOCIATION_SPECIALIST_ID } = require("./specialistIdentity");

const PLAN_SCHEMA_VERSION = 1;
const EDITABLE_FIELDS = new Set([
  "question", "title", "scope", "openQuestions", "exclusions", "evidenceTargets"
]);
const INVESTIGATION_STATUSES = Object.freeze([
  "draft", "ready_for_review", "approved", "queued", "active", "paused",
  "complete", "complete_with_warnings", "failed", "cancelled"
]);
const VALID_INVESTIGATION_TRANSITIONS = Object.freeze({
  draft: ["ready_for_review", "cancelled"],
  ready_for_review: ["draft", "approved", "cancelled"],
  approved: ["queued", "active", "cancelled"],
  queued: ["active", "failed"],
  active: ["paused", "complete", "complete_with_warnings", "failed"],
  paused: ["active"],
  complete: [],
  complete_with_warnings: [],
  failed: [],
  cancelled: []
});

function isValidInvestigationTransition(from, to) {
  return (VALID_INVESTIGATION_TRANSITIONS[from] || []).includes(to);
}

function boundedString(value, max, fallback = "") {
  const text = typeof value === "string" ? value.trim() : fallback;
  return text.slice(0, max);
}

function boundedStrings(value, maxItems, maxLength) {
  if (!Array.isArray(value)) return [];
  return [...new Set(value
    .filter((item) => typeof item === "string")
    .map((item) => item.trim().slice(0, maxLength))
    .filter(Boolean))].slice(0, maxItems);
}

function proposalAssignments(investigationId, evidenceIds) {
  const smithId = `asgn_smith_${investigationId}`;
  const structureId = `asgn_association_${investigationId}`;
  return [
    {
      assignmentId: smithId,
      agent: "smith",
      type: "integrity_scan",
      objective: "Verify evidence integrity and source quality.",
      evidenceIds,
      dependsOn: [],
      required: true
    },
    {
      assignmentId: structureId,
      agent: EVIDENCE_ASSOCIATION_SPECIALIST_ID,
      type: "conversation_structure_search",
      objective: "Identify related evidence structures and source groupings.",
      evidenceIds,
      dependsOn: [],
      required: true
    },
    {
      assignmentId: `asgn_watson_${investigationId}`,
      agent: "watson",
      type: "conversation_reconstruction",
      objective: "Reconstruct chronology and preserve temporal uncertainty.",
      evidenceIds,
      dependsOn: [smithId, structureId],
      required: true
    }
  ];
}

function validateEditablePlan(input = {}) {
  const unknown = Object.keys(input).filter((key) => !EDITABLE_FIELDS.has(key));
  if (unknown.length) {
    throw Object.assign(new Error("Plan contains fields that cannot be edited."), { code: "INVALID_PLAN_FIELDS" });
  }
  const plan = {
    question: boundedString(input.question, 2000),
    title: boundedString(input.title, 160),
    scope: boundedString(input.scope, 1000),
    openQuestions: boundedStrings(input.openQuestions, 12, 300),
    exclusions: boundedStrings(input.exclusions, 12, 300),
    evidenceTargets: boundedStrings(input.evidenceTargets, 30, 300)
  };
  if (!plan.question || !plan.title) {
    throw Object.assign(new Error("Question and title are required."), { code: "INVALID_PLAN_FIELDS" });
  }
  return plan;
}

async function createInvestigationProposal({
  db = getFirestore(),
  userId,
  caseId,
  projectId,
  investigationId,
  question,
  evidenceWindows
}) {
  const sourceIds = [...new Set(evidenceWindows.map((item) => item.sourceId).filter(Boolean))];
  const artifactIds = [...new Set(evidenceWindows.map((item) => item.artifactId).filter(Boolean))];
  await ensureInvestigationDoc(investigationId, userId, projectId, {
    caseId,
    sourceIds,
    artifactIds,
    status: "ready_for_review"
  });
  const evidenceDocs = evidenceWindows.slice(0, 30).map((window, index) => ({
    evidenceId: `ev_${index}_${window.artifactId}`,
    artifactId: window.artifactId,
    sourceId: window.sourceId || null,
    title: boundedString(window.conversationTitle || window.artifactId, 300),
    contentPreview: boundedString(window.excerpt, 1000),
    extractedContent: boundedString(window.excerpt, 12000),
    matchedTerms: boundedStrings(window.matchedTerms, 30, 100),
    score: Number(window.score || 0)
  }));
  const evidenceIds = evidenceDocs.map((item) => item.evidenceId);
  const planId = "user_review";
  const editable = validateEditablePlan({
    question,
    title: boundedString(question, 90, "Investigation plan"),
    scope: "Current case and the canonical evidence matched to this question.",
    evidenceTargets: artifactIds.map((id) => `Canonical artifact ${id}`),
    openQuestions: [
      "What does the evidence establish directly?",
      "Which claims remain uncertain or contradicted?"
    ],
    exclusions: [
      "Do not infer motives without explicit evidence.",
      "Do not treat missing records as proof of absence."
    ]
  });
  const assignments = proposalAssignments(investigationId, evidenceIds);
  const normalized = normalizePlan({
    planId,
    investigationId,
    intent: `investigate: ${editable.question.slice(0, 200)}`,
    assignments
  });
  const validation = validatePlan(normalized);
  if (!validation.valid) throw new Error(validation.errors.join("; "));
  const investigationRef = db.collection("investigations").doc(investigationId);
  const planRef = investigationRef.collection("plans").doc(planId);
  const batch = db.batch();
  for (const evidence of evidenceDocs) {
    batch.set(investigationRef.collection("evidence").doc(evidence.evidenceId), {
      ...evidence,
      createdAt: FieldValue.serverTimestamp(),
      schemaVersion: PLAN_SCHEMA_VERSION
    });
  }
  batch.set(planRef, {
    ...normalized,
    ...editable,
    assignments: assignments.map((assignment) => ({ ...assignment })),
    status: "ready_for_review",
    planVersion: 1,
    evidenceCount: evidenceDocs.length,
    schemaVersion: PLAN_SCHEMA_VERSION,
    updatedAt: FieldValue.serverTimestamp()
  });
  batch.set(investigationRef, {
    question: editable.question,
    title: editable.title,
    status: "ready_for_review",
    currentPlanId: planId,
    terminal: false,
    findingCounts: { total: 0 },
    evidenceCounts: { total: evidenceDocs.length, canonicalArtifacts: artifactIds.length },
    contradictionCounts: { total: 0 },
    unresolvedCounts: { total: editable.openQuestions.length },
    briefStatus: "not_started",
    schemaVersion: PLAN_SCHEMA_VERSION,
    updatedAt: FieldValue.serverTimestamp()
  }, { merge: true });
  await batch.commit();
  return { investigationId, planId, status: "ready_for_review", plan: { ...editable, assignments, evidenceCount: evidenceDocs.length } };
}

async function updateInvestigationPlan({ db = getFirestore(), investigationId, planId, updates, saveAsDraft = false }) {
  const ref = db.collection("investigations").doc(investigationId).collection("plans").doc(planId);
  const snapshot = await ref.get();
  if (!snapshot.exists) return { updated: false, reason: "not_found" };
  if (!["draft", "ready_for_review"].includes(snapshot.data().status)) {
    return { updated: false, reason: "not_editable" };
  }
  const editable = validateEditablePlan({ ...Object.fromEntries([...EDITABLE_FIELDS].map((key) => [key, snapshot.data()[key]])), ...updates });
  await ref.update({
    ...editable,
    status: saveAsDraft ? "draft" : "ready_for_review",
    planVersion: Number(snapshot.data().planVersion || 1) + 1,
    updatedAt: FieldValue.serverTimestamp()
  });
  await db.collection("investigations").doc(investigationId).update({
    question: editable.question,
    title: editable.title,
    updatedAt: FieldValue.serverTimestamp()
  });
  return { updated: true, plan: editable };
}

async function approveInvestigationPlan({ db = getFirestore(), investigationId, planId }) {
  const investigationRef = db.collection("investigations").doc(investigationId);
  const planRef = investigationRef.collection("plans").doc(planId);
  const claimed = await db.runTransaction(async (transaction) => {
    const [investigationSnapshot, planSnapshot] = await Promise.all([
      transaction.get(investigationRef),
      transaction.get(planRef)
    ]);
    if (!investigationSnapshot.exists || !planSnapshot.exists) return { approved: false, reason: "not_found" };
    const plan = planSnapshot.data();
    if (["approved", "queued", "active", "dispatched", "running", "ready", "complete"].includes(plan.status)) {
      return { approved: false, reason: "already_approved", status: plan.status };
    }
    if (plan.status !== "ready_for_review") return { approved: false, reason: "not_approvable", status: plan.status };
    transaction.update(planRef, {
      status: "approved",
      approvedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    });
    transaction.update(investigationRef, {
      status: "approved",
      approvedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    });
    return { approved: true, plan };
  });
  if (!claimed.approved) return claimed;
  const evidenceSnapshot = await investigationRef.collection("evidence").get();
  const evidenceDocs = evidenceSnapshot.docs.map((doc) => ({ evidenceId: doc.id, ...doc.data() }));
  await investigationRef.update({
    status: "active",
    startedAt: FieldValue.serverTimestamp(),
    briefStatus: "building",
    updatedAt: FieldValue.serverTimestamp()
  });
  const result = await theco.runSynchronousInvestigation(investigationId, {
    planId,
    investigationId,
    intent: `investigate: ${claimed.plan.question.slice(0, 200)}`,
    assignments: claimed.plan.assignments
  }, evidenceDocs);
  const synthesis = result.synthesis || null;
  await investigationRef.update({
    status: synthesis ? "complete" : "complete_with_warnings",
    terminal: true,
    completedAt: FieldValue.serverTimestamp(),
    briefStatus: synthesis ? "complete" : "failed",
    findingCounts: { total: result.findings?.length || 0 },
    contradictionCounts: { total: synthesis?.contradictions?.length || 0 },
    unresolvedCounts: { total: claimed.plan.openQuestions?.length || 0 },
    updatedAt: FieldValue.serverTimestamp()
  });
  return { approved: true, status: synthesis ? "complete" : "complete_with_warnings", findingsCount: result.findings?.length || 0 };
}

async function cancelInvestigationPlan({ db = getFirestore(), investigationId, planId }) {
  const investigationRef = db.collection("investigations").doc(investigationId);
  const planRef = investigationRef.collection("plans").doc(planId);
  return db.runTransaction(async (transaction) => {
    const planSnapshot = await transaction.get(planRef);
    if (!planSnapshot.exists) return { cancelled: false, reason: "not_found" };
    if (!["draft", "ready_for_review", "approved"].includes(planSnapshot.data().status)) {
      return { cancelled: false, reason: "not_cancellable" };
    }
    transaction.update(planRef, { status: "cancelled", updatedAt: FieldValue.serverTimestamp() });
    transaction.update(investigationRef, {
      status: "cancelled",
      terminal: true,
      updatedAt: FieldValue.serverTimestamp()
    });
    return { cancelled: true };
  });
}

module.exports = {
  EDITABLE_FIELDS,
  INVESTIGATION_STATUSES,
  VALID_INVESTIGATION_TRANSITIONS,
  isValidInvestigationTransition,
  validateEditablePlan,
  proposalAssignments,
  createInvestigationProposal,
  updateInvestigationPlan,
  approveInvestigationPlan,
  cancelInvestigationPlan
};
