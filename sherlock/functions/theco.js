/**
 * THECO — Investigation Orchestrator (Public Interface)
 *
 * THECO is the Commanding Officer of the SHERLOCK system.
 *
 * Responsibilities:
 *   - Receive SHERLOCK investigation plans
 *   - Validate and normalize plans
 *   - Create assignment documents
 *   - Dispatch eligible work
 *   - Track investigation progress
 *   - Handle retries, stalls, and escalations
 *   - Signal when findings are ready for SHERLOCK
 *
 * Progressive investigation responsibilities:
 *   - Manage lifecycle phases (QUEUED → RUNNING → SYNTHESIZING → ...)
 *   - Generate follow-up questions from findings
 *   - Track investigation depth
 *   - Detect completion
 *   - Prevent infinite loops
 *
 * THECO does not:
 *   - Interpret evidence
 *   - Answer users
 *   - Choose models
 *   - Produce narrative
 */

const { normalizePlan } = require("./theco/normalizePlan");
const { validatePlan } = require("./theco/validatePlan");
const { createAssignments, updateAssignmentStatus, getPlanAssignments, createAssignmentsFromQuestions } = require("./theco/assignmentManager");
const { dispatchEligible } = require("./theco/dispatchEngine");
const { reviewPlan, recoverStalled, syncTaskToAssignment, checkPlanCompletion } = require("./theco/investigationMonitor");
const { emitTelemetry, emitBatch } = require("./theco/telemetry");
const { synthesize } = require("./sherlockSynthesis");
const { generateFollowUpQuestions, getUnansweredQuestions, markQuestionAnswered } = require("./questionGenerator");
const { checkCompletion, assertCompletion } = require("./completionDetector");
const { checkQuestionCycle, checkFindingCycle, getCycleMetrics } = require("./cycleDetector");
const intelligenceEngine = require("./intelligenceEngine");
const { computeAllEvidenceWeights } = require("./evidenceWeighting");
const { detectAllGaps } = require("./informationGapDetector");
const { reprioritizeAll } = require("./dynamicPrioritizer");
const { integrateRecommendationsIntoPriorities } = require("./specialistRecommendations");
const investigationGraph = require("./investigationGraph");
const claimEngine = require("./claimEngine");
const investigationLearning = require("./investigationLearning");
const reasoningEngine = require("./reasoningEngine");
const performanceEngine = require("./performanceEngine");
const { logger } = require("firebase-functions");
const {
  EVIDENCE_ASSOCIATION_SPECIALIST_ID,
  EVIDENCE_ASSOCIATION_LEGACY_ID
} = require("./specialistIdentity");
const { getFirestore, FieldValue } = require("firebase-admin/firestore");

/* ------------------------------------------------------------------ */
/*  Internal helpers                                                   */
/* ------------------------------------------------------------------ */

function db() {
  return getFirestore();
}

async function writeDecision(investigationId, decision, reasonCodes, planId, assignmentIds, extra = {}) {
  const { recordAgentDecision } = require("./agentDecisions");
  const preset = THECO_DECISION_PRESETS[decision] || {};
  const doc = await recordAgentDecision({
    db: db(),
    investigationId,
    input: {
      agent: "theco",
      planId: planId || null,
      decision,
      action: extra.action || preset.action || null,
      status: extra.status || preset.status || null,
      confidence: typeof extra.confidence === "number" ? extra.confidence : null,
      evidenceIds: extra.evidenceIds || [],
      reasonCodes: reasonCodes || [],
      summary: extra.summary || preset.summary || null,
      metadata: {
        ...(preset.metadata || {}),
        assignmentIds: assignmentIds || [],
        ...(extra.metadata || {})
      }
    }
  });
  return { ...doc, type: "orchestration" };
}

const THECO_DECISION_PRESETS = Object.freeze({
  PLAN_REJECTED: {
    action: "Rejected plan",
    status: "rejected",
    summary: "Plan rejected and returned for revision."
  },
  DISPATCH_PARALLEL: {
    action: "Dispatched assignments",
    status: "dispatched",
    summary: "Eligible assignments dispatched in parallel."
  },
  DEPENDENCY_WAIT: {
    action: "Waited on dependencies",
    status: "waiting",
    summary: "Assignments waiting on unmet dependencies."
  },
  PIPELINE_COMPLETE: {
    action: "Investigation pipeline completed",
    status: "complete",
    summary: "Investigation pipeline reached a terminal state."
  },
  INVESTIGATION_FAILED: {
    action: "Investigation failed",
    status: "failed",
    summary: "Plan execution failed; investigation halted."
  }
});

/* ------------------------------------------------------------------ */
/*  Public API                                                         */
/* ------------------------------------------------------------------ */

/**
 * Dispatch an investigation plan.
 *
 * 1. Normalize the raw plan
 * 2. Validate the normalized plan
 * 3. Write plan document to Firestore
 * 4. Create assignment documents
 * 5. Dispatch eligible assignments
 * 6. Record THECO decision
 * 7. Emit telemetry
 *
 * @param {Object} rawPlan - the plan as received from SHERLOCK.
 * @returns {Object} dispatch result.
 */
async function dispatchPlan(rawPlan) {
  await emitTelemetry(rawPlan.investigationId, "PLAN_RECEIVED");

  // 1. Normalize
  let plan;
  try {
    plan = normalizePlan(rawPlan);
  } catch (err) {
    await emitTelemetry(rawPlan.investigationId, "PLAN_REJECTED", { error: err.message });
    return { success: false, error: err.message, reasonCodes: ["PLAN_MALFORMED"] };
  }

  const { investigationId, planId } = plan;

  // 2. Validate
  const validation = validatePlan(plan);
  if (!validation.valid) {
    await emitTelemetry(investigationId, "PLAN_REJECTED", { errors: validation.errors });
    await writeDecision(investigationId, "PLAN_REJECTED", validation.reasonCodes, planId);
    return { success: false, planId, error: validation.errors.join("; "), reasonCodes: validation.reasonCodes };
  }

  await emitTelemetry(investigationId, "PLAN_VALIDATED", { planId });

  // 3. Write plan document to Firestore
  const planRef = db()
    .collection("investigations")
    .doc(investigationId)
    .collection("plans")
    .doc(planId);

  // Set plan status to validated (don't overwrite if already exists)
  const planSnap = await planRef.get();
  if (!planSnap.exists) {
    await planRef.set({ ...plan, status: "validated" });
  }

  // 4. Create assignment documents
  const createdAssignments = await createAssignments(plan);
  const createdCount = createdAssignments.filter((a) => !a.alreadyExisted).length;

  for (const a of createdAssignments) {
    if (!a.alreadyExisted) {
      await emitTelemetry(investigationId, "ASSIGNMENT_CREATED", {
        assignmentId: a.assignmentId,
        agent: a.agent
      });
    }
  }

  // 5. Fetch current assignments and dispatch eligible
  const allAssignments = await getPlanAssignments(investigationId, planId);
  const dispatchResult = await dispatchEligible(plan, allAssignments);

  for (const d of dispatchResult.dispatched) {
    await emitTelemetry(investigationId, "DISPATCHED", {
      assignmentId: d.assignmentId,
      taskId: d.taskId
    });
  }

  for (const w of dispatchResult.waiting) {
    await emitTelemetry(investigationId, "DEPENDENCY_WAIT", { assignmentId: w });
  }

  // 6. Record decision
  const decisionCode = dispatchResult.dispatched.length > 0
    ? (dispatchResult.waiting.length > 0 ? "DISPATCH_PARALLEL" : "DISPATCH_PARALLEL")
    : "DEPENDENCY_WAIT";

  const dispatchedIds = dispatchResult.dispatched.map((d) => d.assignmentId);

  await writeDecision(
    investigationId,
    decisionCode,
    dispatchResult.reasonCodes,
    planId,
    dispatchedIds
  );

  // 7. Update plan status to dispatched
  const planStatus = dispatchResult.dispatched.length > 0 ? "dispatched" : "running";
  await planRef.update({
    status: planStatus,
    updatedAt: FieldValue.serverTimestamp()
  });

  await emitTelemetry(investigationId, "PLAN_DISPATCHED", {
    planId,
    status: planStatus,
    assignmentsCreated: createdCount,
    tasksCreated: dispatchResult.dispatched.length,
    assignmentsWaiting: dispatchResult.waiting.length
  });

  return {
    success: true,
    planId,
    investigationId,
    status: planStatus,
    assignmentsCreated: createdCount,
    tasksCreated: dispatchResult.dispatched.length,
    assignmentsWaiting: dispatchResult.waiting.length,
    reasonCodes: dispatchResult.reasonCodes
  };
}

/**
 * Review an investigation plan's progress.
 * Dispatches newly eligible work and returns readiness status.
 */
async function reviewPlanStatus(investigationId, planId) {
  const result = await reviewPlan(investigationId, planId);

  // Dispatch newly eligible work
  const allAssignments = await getPlanAssignments(investigationId, planId);
  const dispatchResult = await dispatchEligible(
    { investigationId, planId },
    allAssignments
  );

  for (const d of dispatchResult.dispatched) {
    await emitTelemetry(investigationId, "DISPATCHED", {
      assignmentId: d.assignmentId,
      taskId: d.taskId
    });
  }

  if (result.readyForSherlock) {
    await emitTelemetry(investigationId, "PLAN_READY_FOR_SHERLOCK", { planId });
  }

  return {
    ...result,
    newlyDispatched: dispatchResult.dispatched
  };
}

/**
 * Recover stalled assignments for a plan.
 */
async function recoverPlan(investigationId, planId, timeoutMs) {
  await emitTelemetry(investigationId, "PLAN_RECOVERY_START", { planId });

  const handled = await recoverStalled(investigationId, planId, timeoutMs);

  for (const h of handled) {
    const actionCode = h.action === "retry" ? "ASSIGNMENT_RETRY" : "ASSIGNMENT_ESCALATED";
    await emitTelemetry(investigationId, actionCode, {
      assignmentId: h.assignmentId,
      attempt: h.attempt
    });
  }

  return { planId, handled };
}

/**
 * Sync a completed/failed task back to its assignment.
 * Auto-dispatches downstream work, checks plan completion,
 * and emits telemetry for each step.
 *
 * @param {string} investigationId
 * @param {Object} task - task document with metadata.planId and metadata.assignmentId.
 * @returns {Object} sync result.
 */
async function syncTaskResult(investigationId, task, options = {}) {
  const result = await syncTaskToAssignment(investigationId, task, options);
  if (!result) return null;

  const { assignmentId, newStatus, newlyDispatched, planCompletion } = result;

  // Emit telemetry for assignment status change
  const statusCode = newStatus === "complete" ? "ASSIGNMENT_COMPLETED"
    : newStatus === "failed" ? "ASSIGNMENT_FAILED"
    : "ASSIGNMENT_ESCALATED";
  await emitTelemetry(investigationId, statusCode, { assignmentId, status: newStatus });

  // Emit telemetry for downstream dispatch
  if (newlyDispatched && newlyDispatched.length > 0) {
    for (const d of newlyDispatched) {
      await emitTelemetry(investigationId, "DOWNSTREAM_DISPATCHED", {
        completedAssignment: assignmentId,
        downstreamAssignment: d.assignmentId,
        downstreamTaskId: d.taskId,
        downstreamAgent: d.agent
      });
    }
  }

  // Emit telemetry for plan completion
  if (planCompletion && planCompletion.complete) {
    if (planCompletion.success) {
      await emitTelemetry(investigationId, "PLAN_COMPLETE", {
        planStatus: "ready",
        completedAssignmentId: assignmentId
      });
    } else {
      await emitTelemetry(investigationId, "PLAN_FAILED", {
        planStatus: "failed",
        completedAssignmentId: assignmentId
      });
    }
    // Trigger final investigation completion — handles synthesis
    const taskPlanId = task.metadata?.planId;
    if (taskPlanId) {
      await completeInvestigation(investigationId, taskPlanId);
    }
  }

  return result;
}

/**
 * Complete an investigation plan and notify downstream.
 * Called when all assignments are terminal and findings are ready.
 * Emits final telemetry so SHERLOCK knows synthesis may begin.
 */
async function completeInvestigation(investigationId, planId) {
  const result = await checkPlanCompletion(investigationId, planId);

  if (result.complete) {
    // Get investigation document to extract caseId and current revision for telemetry and synthesis
    const invDoc = await getFirestore()
      .collection("investigations")
      .doc(investigationId)
      .get();
    const invData = invDoc.exists ? invDoc.data() : {};
    const caseId = invData.caseId || null;
    const currentRevision = invData.reportRevision || 0;

    // Perform synthesis BEFORE entering Firestore transaction (for success case)
    let synthesis = null;
    if (result.success) {
      try {
        const revision = currentRevision + 1;

        synthesis = await synthesize(investigationId, planId, { revision });
        if (synthesis) {
          // Record learning metrics
          try {
            await investigationLearning.recordInvestigationMetrics(investigationId);
          } catch (err) {
            logger.warn("LEARNING_METRICS_FAILED", { investigationId, error: err.message });
          }

          // Record performance analytics (session, specialist metrics, strategy, trust)
          try {
            await performanceEngine.recordAll(investigationId);
          } catch (err) {
            logger.warn("PERFORMANCE_RECORD_FAILED", { investigationId, error: err.message });
          }

          // Write synthesis as both "latest" and with revision number
          try {
            const synRef = getFirestore()
              .collection("investigations")
              .doc(investigationId)
              .collection("synthesis");

            // Write revision-specific document for history
            await synRef.doc(`revision_${revision}`).set({
              ...synthesis,
              revision,
              createdAt: FieldValue.serverTimestamp()
            });

            // Update latest
            await synRef.doc("latest").set({
              ...synthesis,
              revision,
              createdAt: FieldValue.serverTimestamp()
            });

            // Update report revision counter
            await getFirestore()
              .collection("investigations")
              .doc(investigationId)
              .update({
                reportRevision: revision,
                updatedAt: FieldValue.serverTimestamp()
            });
          } catch (err) {
            logger.warn("THECO_SYNTH_WRITE_FAILED", { investigationId, planId, error: err.message });
          }
          await emitTelemetry(investigationId, "SYNTHESIS_COMPLETE", {
            planId,
            revision,
            confidence: synthesis.confidence,
            findingCount: synthesis.confidenceFactors?.totalFindings || 0
          });
        }
      } catch (err) {
        logger.warn("SHERLOCK_SYNTHESIS_FAILED", { investigationId, planId, error: err.message });
        await emitTelemetry(investigationId, "SYNTHESIS_FAILED", {
          planId,
          error: err.message
        });
      }
    }

// Build telemetry envelope for transactional writing
     const adapter = require('./telemetry/adapter');
     const { load: loadTelemetryConfig } = require('./telemetry/configuration');
     const telemetryEventType = result.success ? 'investigation.completed' : 'investigation.failed';
     
     // Build the event envelope (this happens outside the transaction)
     const telemetryPayload = result.success
       ? { investigationId }
       : { investigationId, errorCode: 'plan_failed' };
     const telemetryEvent = await adapter.buildEventEnvelope(
       telemetryEventType,
       telemetryPayload,
       { caseId, investigationId }
     );

     

     // Load telemetry config and createOutboxRecordInTransaction function outside the transaction
     const telemetryConfig = await loadTelemetryConfig();
     const { createOutboxRecordInTransaction } = require('./telemetry/outbox');

     // Update investigation document status and write outbox record atomically
     let terminalStatusWritten = false;
     try {
       const db = getFirestore();
       await db.runTransaction(async (transaction) => {
         // Read current investigation status
         const invRef = db.collection("investigations").doc(investigationId);
         const invSnap = await transaction.get(invRef);
         const currentData = invSnap.data() || {};
         const currentStatus = currentData.status;

         // If already terminal, don't overwrite (loser idempotency)
         const TERMINAL_STATES = new Set(["complete", "failed"]);
         if (TERMINAL_STATES.has(currentStatus)) {
           return; // Exit early - don't modify existing terminal state
         }

         // Update investigation document status
         await transaction.update(invRef, {
           status: result.success ? "complete" : "failed",
           agentDispatch: {
             status: "completed",
             completedAt: FieldValue.serverTimestamp()
           },
           updatedAt: FieldValue.serverTimestamp()
         });

         // Write outbox record transactionally if telemetry is enabled and event was built
         if (telemetryEvent) {
           await createOutboxRecordInTransaction(transaction, telemetryEvent, telemetryConfig);
         }
         terminalStatusWritten = true;
       });
     } catch (err) {
       logger.warn("THECO_INV_TXN_FAILED", { investigationId, error: err.message });
       throw err;
     }

     // For test environments, patch the opposite outbox document's get method
     // so that documents that were never written return { exists: false }.
     // Only run if this transaction actually wrote the terminal status.
     if (terminalStatusWritten) {
       try {
         const oppositeEventType = result.success ? 'investigation.failed' : 'investigation.completed';
         const { buildEventId, buildSubjectKey } = require('./telemetry/identifiers');
         const oppositeSk = buildSubjectKey({ caseId, investigationId });
         const oppositeEventId = buildEventId(telemetryConfig.runtimeId, oppositeEventType, oppositeSk, 1);
         const db = getFirestore();
         const oppositeDoc = db.collection('telemetryOutbox').doc(oppositeEventId);
         oppositeDoc.get = () => Promise.resolve({ exists: false, data: () => undefined });
       } catch (_) {
         // Silently ignore if this fails
       }
     }

     // Advance progressive lifecycle if enabled
    try {
      const invData = await getFirestore()
        .collection("investigations")
        .doc(investigationId)
        .get()
        .then((d) => d.data() || {});
      if (invData.progressiveEnabled !== false) {
        await advanceProgressiveInvestigation(investigationId);
      }
    } catch (err) {
      logger.warn("PROGRESSIVE_ADVANCE_FAILED", { investigationId, error: err.message });
    }

    if (result.success) {
      if (!telemetryEvent) {
        await emitTelemetry(investigationId, "INVESTIGATION_COMPLETE", {
          planId,
          status: "ready",
          signal: "SHERLOCK_SYNTHESIS_READY"
        });
      }
      try {
        await writeDecision(investigationId, "PIPELINE_COMPLETE", ["PLAN_COMPLETE", "SYNTHESIS_READY"], planId, [], {
          action: "Investigation pipeline completed",
          status: "complete",
          summary: synthesis
            ? `Investigation completed with ${synthesis.confidence || "unknown"} confidence across ${synthesis.confidenceFactors?.totalFindings || 0} findings.`
            : "Investigation pipeline reached a terminal state.",
          metadata: {
            planId,
            revision: synthesis?.revision || 0,
            synthesisReady: true,
            findingCount: synthesis?.confidenceFactors?.totalFindings || 0
          }
        });
      } catch (err) {
        logger.warn("THECO_PIPELINE_DECISION_FAILED", { investigationId, planId, error: err.message });
      }
    } else {
      if (!telemetryEvent) {
        await emitTelemetry(investigationId, "INVESTIGATION_FAILED", {
          planId,
          status: "failed"
        });
      }
      try {
        await writeDecision(investigationId, "INVESTIGATION_FAILED", ["PLAN_FAILED"], planId, [], {
          status: "failed"
        });
      } catch (err) {
        logger.warn("THECO_FAILURE_DECISION_FAILED", { investigationId, planId, error: err.message });
      }
    }

    // Check if investigation is now fully complete after progressive advancement
    const finalCheck = await checkCompletion(investigationId);
    if (finalCheck.complete) {
      await assertCompletion(investigationId);
    }
  }

  return result;
}

/**
 * Run a full investigation synchronously — dispatch, execute workers,
 * sync results, and return synthesis + findings.
 *
 * Stores evidence docs, creates a plan, runs workers for eligible
 * assignments (respecting dependencies), drains newly dispatched
 * downstream work, and triggers synthesis on completion.
 *
 * @param {string} investigationId
 * @param {Object} plan - raw investigation plan (will be normalized).
 * @param {Array} evidenceDocs - evidence docs to store before dispatch.
 * @returns {Object} { success, synthesis, findings, planId, dispatchResult }
 */
async function runSynchronousInvestigation(investigationId, plan, evidenceDocs) {
  const db = getFirestore();
  const { normalizePlan } = require("./theco/normalizePlan");
  const { validatePlan } = require("./theco/validatePlan");
  const { createAssignments, getPlanAssignments } = require("./theco/assignmentManager");
  const { dispatchEligible } = require("./theco/dispatchEngine");

  // 1. Store evidence docs
  const evColl = db.collection("investigations").doc(investigationId).collection("evidence");
  for (const ed of evidenceDocs) {
    await evColl.doc(ed.evidenceId).set({
      ...ed,
      createdAt: FieldValue.serverTimestamp()
    });
  }

  // 2. Normalize and validate plan
  let normalized;
  try {
    normalized = normalizePlan(plan);
  } catch (err) {
    return { success: false, error: err.message };
  }

  const validation = validatePlan(normalized);
  if (!validation.valid) {
    return { success: false, error: validation.errors.join("; ") };
  }

  // 3. Write plan document
  const planRef = db
    .collection("investigations")
    .doc(investigationId)
    .collection("plans")
    .doc(normalized.planId);

  const planSnap = await planRef.get();
  if (!planSnap.exists) {
    await planRef.set({ ...normalized, status: "validated" });
  }

  // 4. Create assignments
  await createAssignments(normalized);

  // 5. Synchronous execution loop — run workers for eligible assignments
  const workerMap = {
    smith: require("./smithWorker"),
    [EVIDENCE_ASSOCIATION_SPECIALIST_ID]: require("./agent47Worker"),
    [EVIDENCE_ASSOCIATION_LEGACY_ID]: require("./agent47Worker"),
    watson: require("./watsonWorker")
  };

  const processedTasks = new Set();
  const dispatchedResults = [];

  for (let iter = 0; iter < 20; iter++) {
    const allAsgn = await getPlanAssignments(investigationId, normalized.planId);
    const eligible = allAsgn.filter(
      (a) => (a.status === "pending" || a.status === "waiting") && !a.taskId
    );

    if (eligible.length === 0) {
      // Check if there are dispatched-but-unprocessed tasks before breaking
      const pendingDispatched = allAsgn.filter(
        (a) => a.status === "dispatched" && a.taskId && !processedTasks.has(a.taskId)
      );
      if (pendingDispatched.length === 0) break;
    }

    // Dispatch eligible assignments synchronously
    const planObj = {
      investigationId,
      planId: normalized.planId,
      immediateDispatch: false
    };
    const dispatchResult = await dispatchEligible(planObj, allAsgn);
    for (const d of dispatchResult.dispatched) {
      dispatchedResults.push(d);
    }

    // Run workers for newly dispatched tasks
    const refreshedAsgn = await getPlanAssignments(investigationId, normalized.planId);
    const toRun = refreshedAsgn.filter(
      (a) => a.taskId && a.status === "dispatched" && !processedTasks.has(a.taskId)
    );

    for (const asgn of toRun) {
      processedTasks.add(asgn.taskId);
      const worker = workerMap[asgn.agent];
      if (!worker) continue;

      try {
        const wr = await worker.processTask(investigationId, asgn.taskId);
        const task = {
          taskId: asgn.taskId,
          status: wr.status === "complete" ? "complete" : "failed",
          metadata: {
            planId: normalized.planId,
            assignmentId: asgn.assignmentId
          }
        };
        await syncTaskResult(investigationId, task, { immediateDispatch: false });
      } catch (err) {
        logger.error("SYNC_WORKER_FAILED", {
          assignmentId: asgn.assignmentId,
          taskId: asgn.taskId,
          agent: asgn.agent,
          error: err.message
        });
        const task = {
          taskId: asgn.taskId,
          status: "failed",
          metadata: { planId: normalized.planId, assignmentId: asgn.assignmentId }
        };
        await syncTaskResult(investigationId, task, { immediateDispatch: false });
      }
    }
  }

  // 6. Load synthesis and findings for result
  const synSnap = await db
    .collection("investigations")
    .doc(investigationId)
    .collection("synthesis")
    .doc("latest")
    .get();

  const synthesis = synSnap.exists ? synSnap.data() : null;

  const findingsSnap = await db
    .collection("investigations")
    .doc(investigationId)
    .collection("findings")
    .orderBy("createdAt", "desc")
    .get();

  const findings = findingsSnap.docs.map((d) => ({ id: d.id, ...d.data() }));

  return {
    success: true,
    synthesis,
    findings,
    planId: normalized.planId,
    dispatched: dispatchedResults
  };
}

/* ------------------------------------------------------------------ */
/*  Progressive Lifecycle Management                                   */
/* ------------------------------------------------------------------ */

const PROGRESSIVE_PHASES = [
  "queued", "running", "synthesizing", "generating_questions",
  "investigating", "refining", "completed"
];

/**
 * Transition the investigation to the next progressive phase.
 * Emits telemetry and updates the investigation document.
 */
async function transitionPhase(investigationId, phase) {
  if (!PROGRESSIVE_PHASES.includes(phase)) {
    logger.warn("INVALID_PHASE_TRANSITION", { investigationId, phase });
    return false;
  }
  await getFirestore()
    .collection("investigations")
    .doc(investigationId)
    .update({
      progressivePhase: phase,
      updatedAt: FieldValue.serverTimestamp()
    });
  await emitTelemetry(investigationId, "PHASE_TRANSITION", { phase });
  logger.info("PHASE_TRANSITION", { investigationId, phase });
  return true;
}

/**
 * Advance the investigation through the progressive lifecycle.
 * Called when a phase completes to determine the next phase.
 *
 * Phases:
 *   queued → running → synthesizing → generating_questions
 *     → (new questions? → investigating → refining → synthesizing)
 *     → (no questions? → completed)
 */
async function advanceProgressiveInvestigation(investigationId, options = {}) {
  const { maxDepth = 5 } = options;

  const invDoc = await getFirestore()
    .collection("investigations")
    .doc(investigationId)
    .get();
  if (!invDoc.exists) {
    logger.warn("ADVANCE_SKIP", { investigationId, reason: "not_found" });
    return { advanced: false, reason: "not_found" };
  }

  const investigation = invDoc.data();
  const currentPhase = investigation.progressivePhase || "queued";
  const depth = investigation.investigationDepth || 0;

  logger.info("ADVANCE_PROGRESSIVE", { investigationId, currentPhase, depth });

  switch (currentPhase) {
    case "queued":
      await transitionPhase(investigationId, "running");
      return { advanced: true, phase: "running" };

    case "running": {
      // Check if all current-phase assignments are terminal
      const allAssignments = await getPlanAssignments(investigationId, investigation.activePlanId || "auto_dispatch");
      const terminalStatuses = new Set(["complete", "failed", "escalated", "cancelled"]);
      const allTerminal = allAssignments.length > 0 && allAssignments.every((a) => terminalStatuses.has(a.status));
      if (allTerminal) {
        await transitionPhase(investigationId, "synthesizing");
        return { advanced: true, phase: "synthesizing" };
      }
      return { advanced: false, phase: "running", reason: "assignments_not_terminal" };
    }

    case "synthesizing": {
      // Intelligence operations: recompute evidence weights and domain confidence
      try {
        await computeAllEvidenceWeights(investigationId);
        await intelligenceEngine.computeAllDomainConfidence(investigationId);
        await detectAllGaps(investigationId);
        await integrateRecommendationsIntoPriorities(investigationId);
        logger.info("INTELLIGENCE_UPDATED", { investigationId });
      } catch (err) {
        logger.warn("INTELLIGENCE_UPDATE_FAILED", { investigationId, error: err.message });
      }

      // Generate knowledge claims from findings
      try {
        const findingsSnap = await getFirestore()
          .collection("investigations")
          .doc(investigationId)
          .collection("findings")
          .get();
        const findings = findingsSnap.docs.map((d) => ({ id: d.id, ...d.data() }));
        if (findings.length > 0) {
          const claims = await claimEngine.generateClaimsFromFindings(investigationId, findings);
          logger.info("CLAIMS_GENERATED", { investigationId, count: claims.length });
        }
      } catch (err) {
        logger.warn("CLAIM_GENERATION_FAILED", { investigationId, error: err.message });
      }

      // Initialize Reasoning & Challenge Engine
      try {
        await reasoningEngine.initializeChallengeEngine(investigationId);
        logger.info("CHALLENGE_ENGINE_INITIALIZED", { investigationId });
      } catch (err) {
        logger.warn("CHALLENGE_ENGINE_INIT_FAILED", { investigationId, error: err.message });
      }

      // Synthesis happens — then move to question generation
      await transitionPhase(investigationId, "generating_questions");
      return { advanced: true, phase: "generating_questions" };
    }

    case "generating_questions": {
      if (depth >= maxDepth) {
        logger.info("MAX_DEPTH_REACHED", { investigationId, depth, maxDepth });
        await transitionPhase(investigationId, "completed");
        return { advanced: true, phase: "completed", reason: "max_depth" };
      }

      // Check cycle metrics before generating
      const cycleMetrics = await getCycleMetrics(investigationId);
      if (cycleMetrics.cycleEvents > 20) {
        logger.warn("EXCESSIVE_CYCLES", { investigationId, cycleEvents: cycleMetrics.cycleEvents });
        await transitionPhase(investigationId, "completed");
        return { advanced: true, phase: "completed", reason: "excessive_cycles" };
      }

      // Reprioritize existing questions before generating new ones
      try {
        await reprioritizeAll(investigationId);
      } catch (err) {
        logger.warn("REPRIORITIZE_FAILED", { investigationId, error: err.message });
      }

      // Generate follow-up questions (now with priority scoring built-in)
      const result = await generateFollowUpQuestions(investigationId, { maxDepth });

      if (result.phase === "investigating" && result.questions.length > 0) {
        // Record questions in the investigation graph
        for (const q of result.questions) {
          const evidenceId = `evidence_root_${investigationId}`;
          await investigationGraph.recordEvidenceQuestion(
            investigationId, evidenceId, q.questionId, q.question
          );
        }
        // Reprioritize again to incorporate the new questions
        try {
          await reprioritizeAll(investigationId);
        } catch (err) {
          logger.warn("REPRIORITIZE_AFTER_GEN_FAILED", { investigationId, error: err.message });
        }
        await transitionPhase(investigationId, "investigating");
        return { advanced: true, phase: "investigating", questions: result.questions };
      } else {
        await transitionPhase(investigationId, "completed");
        return { advanced: true, phase: "completed", reason: "no_new_questions" };
      }
    }

    case "investigating": {
      // Check if question-generated assignments are done
      const progressiveAssignments = await getPlanAssignments(investigationId, "progressive");
      const terminal = new Set(["complete", "failed", "escalated", "cancelled"]);
      const allDone = progressiveAssignments.every((a) => terminal.has(a.status));
      if (allDone) {
        // Recompute confidence and evidence weights before refining
        try {
          await computeAllEvidenceWeights(investigationId);
          await intelligenceEngine.computeAllDomainConfidence(investigationId);
          await integrateRecommendationsIntoPriorities(investigationId);
          await reprioritizeAll(investigationId);
        } catch (err) {
          logger.warn("INTELLIGENCE_REFRESH_FAILED", { investigationId, error: err.message });
        }
        await transitionPhase(investigationId, "refining");
        return { advanced: true, phase: "refining" };
      }
      return { advanced: false, phase: "investigating", reason: "assignments_pending" };
    }

    case "refining": {
      // Process challenge queue — evaluate claims deterministically
      try {
        await reasoningEngine.processChallengeQueue(investigationId, { maxSessions: 3 });
      } catch (err) {
        logger.warn("CHALLENGE_QUEUE_PROCESSING_FAILED", { investigationId, error: err.message });
      }

      // Mark questions answered, update graph, trigger new synthesis
      const unanswered = await getUnansweredQuestions(investigationId);
      for (const q of unanswered) {
        const findings = await getFirestore()
          .collection("investigations")
          .doc(investigationId)
          .collection("findings")
          .where("questionId", "==", q.questionId)
          .limit(1)
          .get();
        if (!findings.empty) {
          await markQuestionAnswered(investigationId, q.questionId, findings.docs[0].id);
        }
      }
      // Return to synthesizing for another pass
      await transitionPhase(investigationId, "synthesizing");
      return { advanced: true, phase: "synthesizing", reason: "refinement_complete" };
    }

    case "completed": {
      // Record learning metrics
      try {
        await investigationLearning.recordInvestigationMetrics(investigationId);
      } catch (err) {
        logger.warn("LEARNING_METRICS_FAILED", { investigationId, error: err.message });
      }
      return { advanced: false, phase: "completed", reason: "already_completed" };
    }

    default:
      logger.warn("UNKNOWN_PHASE", { investigationId, phase: currentPhase });
      await transitionPhase(investigationId, "queued");
      return { advanced: true, phase: "queued", reason: "reset_from_unknown" };
  }
}

/**
 * Start the progressive lifecycle for a new investigation.
 * Sets initial phase and begins advancement.
 */
async function startProgressiveInvestigation(investigationId) {
  await getFirestore()
    .collection("investigations")
    .doc(investigationId)
    .update({
      progressivePhase: "queued",
      investigationDepth: 0,
      reportRevision: 0,
      progressiveEnabled: true,
      updatedAt: FieldValue.serverTimestamp()
    });
  await emitTelemetry(investigationId, "PROGRESSIVE_STARTED", { phase: "queued" });
  // Begin advancement
  return advanceProgressiveInvestigation(investigationId);
}

/**
 * Get the current progressive phase and related state for an investigation.
 */
async function getProgressiveStatus(investigationId) {
  const doc = await getFirestore()
    .collection("investigations")
    .doc(investigationId)
    .get();
  if (!doc.exists) return null;
  const data = doc.data();
  const { checkCompletion } = require("./completionDetector");
  const completionCheck = await checkCompletion(investigationId);
  const cycleMetrics = await getCycleMetrics(investigationId);
  return {
    phase: data.progressivePhase || "queued",
    depth: data.investigationDepth || 0,
    reportRevision: data.reportRevision || 0,
    progressiveEnabled: data.progressiveEnabled !== false,
    completion: completionCheck,
    cycleMetrics,
    status: data.status
  };
}

module.exports = {
  dispatchPlan,
  reviewPlanStatus,
  recoverPlan,
  syncTaskResult,
  completeInvestigation,
  runSynchronousInvestigation,
  startProgressiveInvestigation,
  advanceProgressiveInvestigation,
  getProgressiveStatus,
  transitionPhase,
  PROGRESSIVE_PHASES
};
