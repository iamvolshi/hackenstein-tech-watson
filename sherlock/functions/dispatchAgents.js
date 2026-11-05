const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const theco = require("./theco");
const { ensureInvestigationDoc } = require("./telemetryMirror");
const { sourceInvestigationId } = require("./identityRelationships");
const { EVIDENCE_ASSOCIATION_SPECIALIST_ID } = require("./specialistIdentity");
const { createAssignmentsFromQuestions } = require("./theco/assignmentManager");
const { getUnansweredQuestions } = require("./questionGenerator");

async function dispatchInvestigationAgents({ userId, caseId, projectId, sourceId, fileName, mimeType, scanData }) {
  const db = getFirestore();
  const investigationId = sourceInvestigationId({
    uid: userId,
    caseId,
    projectId,
    sourceId
  });

  const invSnap = await db.collection("investigations").doc(investigationId).get();
  if (invSnap.exists && invSnap.data().agentDispatch) {
    logger.info("INVESTIGATION_ALREADY_DISPATCHED", { investigationId, status: invSnap.data().agentDispatch.status });
    return { investigationId, skipped: true };
  }

  await ensureInvestigationDoc(investigationId, userId, projectId, {
    caseId,
    sourceIds: [sourceId],
    status: "processing"
  });
  await db.collection("investigations").doc(investigationId).update({
    sourceId,
    caseId,
    status: "processing",
    agentDispatch: { status: "running", startedAt: FieldValue.serverTimestamp() },
    updatedAt: FieldValue.serverTimestamp()
  });

  const content = scanData?.extractedContent || "";
  const MAX_EVIDENCE_CONTENT = 100000;
  await db.collection("investigations").doc(investigationId).collection("evidence").doc(sourceId).set({
    evidenceId: sourceId,
    fileName: fileName || scanData?.fileName || "unknown",
    mimeType: mimeType || scanData?.mimeType || "unknown",
    fileSize: scanData?.fileSize || null,
    charCount: content.length,
    wordCount: content.split(/\s+/).filter(Boolean).length,
    lineCount: content.split("\n").length,
    contentPreview: content.slice(0, 1000),
    extractedContent: content.slice(0, MAX_EVIDENCE_CONTENT),
    createdAt: FieldValue.serverTimestamp()
  });

  logger.info("investigation_resolved", { uid: userId, investigationId, sourceId });

  const smithAsgnId = `asgn_smith_${sourceId}`;
  const associationAsgnId = `asgn_association_${sourceId}`;
  const watsonAsgnId = `asgn_watson_${sourceId}`;

  const plan = {
    planId: "auto_dispatch",
    investigationId,
    intent: "investigate uploaded evidence",
    priority: "normal",
    assignments: [
      {
        assignmentId: smithAsgnId,
        agent: "smith",
        type: "integrity_scan",
        evidenceIds: [sourceId],
        dependsOn: [],
        required: true
      },
      {
        assignmentId: associationAsgnId,
        agent: EVIDENCE_ASSOCIATION_SPECIALIST_ID,
        type: "conversation_structure_search",
        evidenceIds: [sourceId],
        dependsOn: [],
        required: true
      },
      {
        assignmentId: watsonAsgnId,
        agent: "watson",
        type: "conversation_reconstruction",
        evidenceIds: [sourceId],
        dependsOn: [smithAsgnId, associationAsgnId],
        required: true
      }
    ]
  };

  const result = await theco.dispatchPlan(plan);

  if (result.success) {
    logger.info("THECO_PLAN_DISPATCHED", {
      investigationId,
      planId: plan.planId,
      dispatchedCount: result.dispatched ? result.dispatched.length : 0
    });
  } else {
    logger.error("THECO_PLAN_DISPATCH_FAILED", {
      investigationId,
      error: result.error,
      reasonCodes: result.reasonCodes
    });
  }

  return {
    investigationId,
    planId: plan.planId,
    skipped: false,
    dispatchResult: result
  };
}

/**
 * Dispatch assignments for unanswered progressive questions.
 * Called when the investigation enters the "investigating" phase.
 * Creates specialist assignments mapped from question categories.
 * Uses the priority queue to dispatch highest-value work first.
 */
async function dispatchProgressiveQuestions(investigationId) {
  const { getPriorityQueue, getNextHighestPriorityQuestion } = require("./dynamicPrioritizer");

  // Try to get the next highest priority question
  const topQuestion = await getNextHighestPriorityQuestion(investigationId);

  if (!topQuestion) {
    // Fall back to all unanswered questions
    const questions = await getUnansweredQuestions(investigationId);
    if (questions.length === 0) {
      logger.info("PROGRESSIVE_DISPATCH_SKIP", { investigationId, reason: "no_unanswered_questions" });
      return { dispatched: false, reason: "no_questions" };
    }

    // Sort by priority score descending
    questions.sort((a, b) => (b.priorityScore || 0) - (a.priorityScore || 0));
    const sortedQuestions = questions.slice(0, 3); // Top 3

    const assignments = await createAssignmentsFromQuestions(investigationId, sortedQuestions, "progressive");

    const { dispatchEligible } = require("./theco/dispatchEngine");
    const dispatchResult = await dispatchEligible(
      { investigationId, planId: "progressive" },
      assignments
    );

    for (const d of dispatchResult.dispatched) {
      logger.info("PROGRESSIVE_DISPATCHED", {
        investigationId,
        assignmentId: d.assignmentId,
        taskId: d.taskId,
        questionId: d.questionId,
        priority: sortedQuestions.find((q) => (q.questionId || q.id) === d.questionId)?.priority || "unknown"
      });
    }

    return {
      dispatched: dispatchResult.dispatched.length > 0,
      assignmentsCreated: assignments.length,
      tasksDispatched: dispatchResult.dispatched.length,
      tasksWaiting: dispatchResult.waiting.length
    };
  }

  // Dispatch just the top priority question
  const priorityQueue = await getPriorityQueue(investigationId);
  const topQuestions = priorityQueue
    .filter((q) => q.priority !== "deferred")
    .slice(0, 3);

  // Convert queue items to question format
  const fdb = getFirestore();
  const questionDocs = [];
  for (const qItem of topQuestions) {
    const doc = await fdb
      .collection("investigations")
      .doc(investigationId)
      .collection("questions")
      .doc(qItem.questionId)
      .get();
    if (doc.exists) questionDocs.push({ id: doc.id, ...doc.data() });
  }

  const assignments = await createAssignmentsFromQuestions(investigationId, questionDocs, "progressive");

  const { dispatchEligible } = require("./theco/dispatchEngine");
  const dispatchResult = await dispatchEligible(
    { investigationId, planId: "progressive" },
    assignments
  );

  for (const d of dispatchResult.dispatched) {
    logger.info("PROGRESSIVE_DISPATCHED_PRIORITY", {
      investigationId,
      assignmentId: d.assignmentId,
      taskId: d.taskId,
      questionId: d.questionId,
      priority: topQuestions.find((q) => q.questionId === d.questionId)?.priority || "unknown",
      score: topQuestions.find((q) => q.questionId === d.questionId)?.score || 0
    });
  }

  return {
    dispatched: dispatchResult.dispatched.length > 0,
    assignmentsCreated: assignments.length,
    tasksDispatched: dispatchResult.dispatched.length,
    tasksWaiting: dispatchResult.waiting.length,
    topPriority: topQuestions[0] || null
  };
}

module.exports = { dispatchInvestigationAgents, dispatchProgressiveQuestions };
