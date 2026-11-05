/**
 * THECO — Assignment Manager
 *
 * Creates and manages assignment documents in Firestore.
 * Assignments describe orchestration intent.
 * Tasks describe execution.
 * This module bridges the two — creating assignment docs and
 * linking them to execution tasks created by taskManager.
 */

const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const taskManager = require("../taskManager");

/* ------------------------------------------------------------------ */
/*  Constants                                                          */
/* ------------------------------------------------------------------ */

const ASSIGNMENT_STATUSES = [
  "pending", "eligible", "dispatched", "waiting",
  "running", "complete", "failed", "escalated"
];

const VALID_AGENTS = ["smith", "47", "watson", "question_generator", "timeline_specialist", "identity_specialist", "communication_specialist", "relationship_specialist", "refinement_specialist"];

/* ------------------------------------------------------------------ */
/*  Internal helpers                                                   */
/* ------------------------------------------------------------------ */

function db() {
  return getFirestore();
}

function assignmentsColl(investigationId) {
  return db()
    .collection("investigations")
    .doc(investigationId)
    .collection("assignments");
}

/* ------------------------------------------------------------------ */
/*  Public API                                                         */
/* ------------------------------------------------------------------ */

/**
 * Create assignment documents in Firestore from a normalized plan.
 * Skips assignments that already exist (idempotent).
 *
 * @param {Object} plan - normalized investigation plan.
 * @returns {Array} created assignment docs.
 */
async function createAssignments(plan) {
  const { investigationId, planId, assignments } = plan;
  const collection = assignmentsColl(investigationId);
  const created = [];

  for (const asgn of assignments) {
    const ref = collection.doc(asgn.assignmentId);
    const existing = await ref.get();
    if (existing.exists) {
      created.push({ id: existing.id, ...existing.data(), alreadyExisted: true });
      continue;
    }

    // Determine initial status based on dependencies
    const status = (asgn.dependsOn && asgn.dependsOn.length > 0) ? "waiting" : "pending";

    const doc = {
      assignmentId: asgn.assignmentId,
      planId,
      agent: asgn.agent,
      type: asgn.type,
      status,
      dependsOn: asgn.dependsOn || [],
      taskId: null,
      required: asgn.required !== false,
      evidenceIds: asgn.evidenceIds || [],
      attempts: 0,
      maxAttempts: 3,
      createdAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    };

    await ref.set(doc);
    created.push({ ...doc, alreadyExisted: false });
  }

  return created;
}

/**
 * Update an assignment's status and optionally link a task ID.
 */
async function updateAssignmentStatus(investigationId, assignmentId, status, extra = {}) {
  if (!ASSIGNMENT_STATUSES.includes(status)) {
    throw new Error(`INVALID_ASSIGNMENT_STATUS: "${status}".`);
  }

  const update = {
    status,
    updatedAt: FieldValue.serverTimestamp(),
    ...extra
  };

  await assignmentsColl(investigationId).doc(assignmentId).update(update);
}

/**
 * Link an assignment to an execution task.
 */
async function linkTask(investigationId, assignmentId, taskId) {
  await assignmentsColl(investigationId).doc(assignmentId).update({
    taskId,
    status: "dispatched",
    updatedAt: FieldValue.serverTimestamp()
  });
}

/**
 * Increment attempt counter for an assignment.
 */
async function incrementAttempt(investigationId, assignmentId) {
  await assignmentsColl(investigationId).doc(assignmentId).update({
    attempts: FieldValue.increment(1),
    updatedAt: FieldValue.serverTimestamp()
  });
}

/**
 * Fetch a single assignment.
 */
async function getAssignment(investigationId, assignmentId) {
  const doc = await assignmentsColl(investigationId).doc(assignmentId).get();
  if (!doc.exists) return null;
  return { id: doc.id, ...doc.data() };
}

/**
 * Fetch all assignments for a plan, ordered by creation time.
 */
async function getPlanAssignments(investigationId, planId) {
  const snapshot = await assignmentsColl(investigationId)
    .where("planId", "==", planId)
    .orderBy("createdAt", "asc")
    .get();

  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

/**
 * Count assignments by status for a plan.
 */
async function countByStatus(investigationId, planId) {
  const all = await getPlanAssignments(investigationId, planId);
  const counts = { pending: 0, waiting: 0, eligible: 0, dispatched: 0, running: 0, complete: 0, failed: 0, escalated: 0 };

  for (const a of all) {
    const s = a.status || "pending";
    if (counts[s] !== undefined) counts[s]++;
  }

  return counts;
}

/**
 * Create assignments from unanswered questions.
 * Maps question categories to specialist agents.
 */
const QUESTION_AGENT_MAP = {
  timeline: "timeline_specialist",
  identity: "identity_specialist",
  communication: "communication_specialist",
  relationship: "relationship_specialist",
  contradiction: "contradiction_resolution",
  general: "watson"
};

const QUESTION_TYPE_MAP = {
  timeline: "timeline_analysis",
  identity: "identity_resolution",
  communication: "communication_analysis",
  relationship: "relationship_discovery",
  contradiction: "contradiction_resolution",
  general: "question_investigation"
};

async function createAssignmentsFromQuestions(investigationId, questions, planId = "progressive") {
  const assignments = [];
  for (const q of questions) {
    const agent = QUESTION_AGENT_MAP[q.category] || "watson";
    const type = QUESTION_TYPE_MAP[q.category] || "question_investigation";
    const assignmentId = `asgn_${q.questionId}_${agent}`;
    const existing = await assignmentsColl(investigationId).doc(assignmentId).get();
    if (existing.exists) {
      assignments.push({ id: assignmentId, ...existing.data(), alreadyExisted: true });
      continue;
    }
    const doc = {
      assignmentId,
      planId,
      agent,
      type,
      status: "pending",
      dependsOn: [],
      taskId: null,
      required: false,
      evidenceIds: [],
      questionId: q.questionId,
      question: q.question,
      category: q.category,
      attempts: 0,
      maxAttempts: 3,
      createdAt: new Date(),
      updatedAt: new Date()
    };
    await assignmentsColl(investigationId).doc(assignmentId).set(doc);
    assignments.push({ ...doc, alreadyExisted: false });
  }
  return assignments;
}

module.exports = {
  createAssignments,
  updateAssignmentStatus,
  linkTask,
  incrementAttempt,
  getAssignment,
  getPlanAssignments,
  countByStatus,
  createAssignmentsFromQuestions,
  ASSIGNMENT_STATUSES,
  VALID_AGENTS,
  QUESTION_AGENT_MAP,
  QUESTION_TYPE_MAP
};
