import { specialistIdentity } from "./specialistIdentity.js";
import { toMillis } from "./investigationObservatoryModel.js";
import { buildClaimEvents, claimStatusLabel } from "./claimModel.js";

const PURPOSES = {
  integrity_scan: "Checking whether the evidence can be trusted.",
  conversation_structure_search: "Looking for conversations that belong together.",
  structure_scan: "Looking for relationships between pieces of evidence.",
  timeline_anchor_search: "Looking for dates that establish the order of events.",
  reconstruction: "Reconstructing what happened and in what order.",
  conversation_reconstruction: "Reconstructing the conversation from available evidence.",
  timeline_reconstruction: "Building the evidence-backed timeline.",
  project_relationship_scan: "Identifying work that belongs to the same project.",
  investigation_synthesis: "Building the final investigative conclusion.",
  user_chat: "Answering a question using the investigation evidence.",
  question_investigation: "Investigating a follow-up question raised by previous findings.",
  timeline_analysis: "Analyzing temporal relationships between events.",
  identity_resolution: "Resolving whether different identities refer to the same entity.",
  communication_analysis: "Analyzing communication patterns and sentiment shifts.",
  relationship_discovery: "Discovering connections between entities or organizations.",
  contradiction_resolution: "Resolving conflicting information in the evidence.",
  evidence_deep_dive: "Performing deeper analysis of specific evidence items.",
  report_refinement: "Refining the investigation report with new findings."
};

function event(category, sourceType, source, timestamp, title, message, specialist = null, status = "recorded", technical = {}) {
  const eventName = title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  return { id: `${sourceType}:${source.id}:${eventName}`, category, timestamp, title, message, specialist, status, technical: { ...technical, requestId: source.callId || source.id } };
}

export function humanPurpose(type, fallback = "Advancing the investigation using the available evidence.") {
  return PURPOSES[type] || fallback;
}

export function buildStudyEvents(data) {
  const events = [];
  const investigation = data.investigation;
  if (investigation?.startedAt || investigation?.createdAt) events.push(event("specialists", "investigation", investigation, investigation.startedAt || investigation.createdAt, "Investigation started", "SHERLOCK began organizing the evidence and preparing specialist work.", "sherlock", "started"));

  // Progressive lifecycle phase transitions
  if (investigation?.progressivePhase) {
    const phaseEventMap = {
      queued: { title: "Phase: Queued", message: "Investigation is queued and awaiting dispatch." },
      running: { title: "Phase: Investigating", message: "Specialists are actively processing evidence." },
      synthesizing: { title: "Phase: Synthesizing", message: "Aggregating specialist findings into a report." },
      generating_questions: { title: "Phase: Generating Questions", message: "Evaluating findings for new investigative leads." },
      investigating: { title: "Phase: Deepening", message: "Pursuing new questions raised by findings." },
      refining: { title: "Phase: Refining", message: "Updating the report with new evidence." },
      completed: { title: "Phase: Completed", message: "All meaningful investigative avenues exhausted." }
    };
    const phaseInfo = phaseEventMap[investigation.progressivePhase];
    if (phaseInfo && (investigation.updatedAt || investigation.createdAt)) {
      events.push(event("lifecycle", "investigation", investigation, investigation.updatedAt || investigation.createdAt, phaseInfo.title, phaseInfo.message, "sherlock", investigation.progressivePhase));
    }
  }

  // Investigation depth info
  if (investigation?.investigationDepth && investigation.investigationDepth > 0) {
    events.push(event("lifecycle", "investigation", investigation, investigation.updatedAt, `Investigation depth: ${investigation.investigationDepth}`, `The investigation has deepened ${investigation.investigationDepth} level${investigation.investigationDepth > 1 ? "s" : ""}.`, "sherlock", "depth", { depth: investigation.investigationDepth }));
  }

  // Report revision info
  if (investigation?.reportRevision && investigation.reportRevision > 0) {
    events.push(event("reports", "investigation", investigation, investigation.updatedAt, `Report Revision ${investigation.reportRevision}`, `The investigation report has been updated to revision ${investigation.reportRevision}.`, "sherlock", "revision", { revision: investigation.reportRevision }));
  }
  for (const plan of data.plans || []) {
    if (plan.question) events.push(event("questions", "plan", plan, plan.createdAt || plan.updatedAt, "Question", plan.question, "sherlock", plan.status, { promptVersion: plan.promptVersion, evidenceIds: plan.evidenceIds }));
  }

  // Prioritization events from intelligence
  if (data.intelligence?.priorityQueue) {
    for (const q of data.intelligence.priorityQueue) {
      if (q.priority) {
        const priorityLabel = String(q.priority).toUpperCase();
        events.push(event("findings", "priority", { id: q.questionId }, q.priorityUpdatedAt || Date.now(), `Priority: ${priorityLabel}`, `${q.question ? `"${q.question.slice(0, 120)}"` : "Question"} scored ${q.score} — ${priorityLabel} priority.`, "sherlock", q.priority, { score: q.score, priority: q.priority, explanation: q.explanation, questionId: q.questionId }));
      }
    }
  }

  // Reprioritization events
  if (data.reprioritizationEvents) {
    for (const event of data.reprioritizationEvents) {
      events.push(event("findings", "reprioritization", { id: event.eventId }, event.createdAt, "Priority changed", `Priority changed from ${event.oldPriority} to ${event.newPriority}: ${event.reason}`, "sherlock", event.newPriority, { questionId: event.questionId, oldPriority: event.oldPriority, newPriority: event.newPriority }));
    }
  }

  // Progressive investigation questions
  for (const q of data.questions || []) {
    const cat = q.category || "general";
    const priorityTag = q.priority ? ` [${q.priority.toUpperCase()}]` : "";
    const scoreTag = q.priorityScore != null ? ` (score: ${q.priorityScore})` : "";
    events.push(event("questions", "question", q, q.createdAt, `New ${cat} question${priorityTag}`, `${q.question || "Follow-up question generated."}${scoreTag}`, "sherlock", q.status || "unanswered", { questionId: q.questionId, category: cat, depth: q.depth, rationale: q.rationale, priority: q.priority, priorityScore: q.priorityScore, priorityExplanation: q.priorityExplanation }));
    if (q.status === "answered") {
      events.push(event("findings", "question", q, q.answeredAt || q.updatedAt, `Question answered`, `"${(q.question || "").slice(0, 120)}" has been answered.`, "sherlock", "answered", { questionId: q.questionId, answeredBy: q.answeredBy }));
    }
  }
  for (const evidence of data.evidence || []) {
    events.push(event("evidence", "evidence", evidence, evidence.createdAt || evidence.updatedAt, "Evidence selected", evidence.title || evidence.summary || "A source was selected because it may help answer the investigation question.", evidence.agent, "selected", { evidenceIds: [evidence.evidenceId || evidence.id], artifactIds: [evidence.artifactId].filter(Boolean), sourceIds: [evidence.sourceId].filter(Boolean) }));
  }
  const tasksById = new Map((data.tasks || []).map((task) => [task.id, task]));
  for (const assignment of data.assignments || []) {
    const identity = specialistIdentity(assignment.agent);
    const task = tasksById.get(assignment.taskId);
    const active = !["pending", "waiting"].includes(assignment.status);
    const startedAt = task?.claimedAt || task?.createdAt || assignment.createdAt;
    const completedAt = task?.completedAt || (["complete", "failed", "escalated"].includes(assignment.status) ? assignment.updatedAt : null);
    const runtimeMs = startedAt && completedAt ? Math.max(0, toMillis(completedAt) - toMillis(startedAt)) : null;
    events.push(event("specialists", "assignment", assignment, active ? startedAt : assignment.createdAt, `${identity.roleTitle} ${active ? "started" : "assigned"}`, humanPurpose(assignment.type, identity.description), assignment.agent, active ? "searching" : "waiting", { startedAt, completedAt, durationMs: runtimeMs, evidenceIds: assignment.evidenceIds || task?.evidenceIds, artifactIds: assignment.artifactIds, taskId: assignment.taskId }));
    if (completedAt) events.push(event(assignment.status === "complete" ? "specialists" : "errors", "assignment", assignment, completedAt, `${identity.roleTitle} ${assignment.status === "complete" ? "completed" : "encountered a problem"}`, assignment.status === "complete" ? "The specialist finished this part of the investigation." : "This specialist could not complete the assigned work.", assignment.agent, assignment.status, { startedAt, completedAt, durationMs: runtimeMs, evidenceIds: assignment.evidenceIds || task?.evidenceIds, taskId: assignment.taskId, retryCount: assignment.attempts }));
  }
  for (const call of data.llmCalls || []) {
    const technical = { specialist: call.specialist, provider: call.provider, model: call.model, durationMs: call.latencyMs, inputTokens: call.inputTokens, outputTokens: call.outputTokens, estimatedCostUsd: call.estimatedCostUsd, promptVersion: call.promptIdentifier, requestId: call.callId || call.id, retryCount: call.retryCount, evidenceIds: call.evidenceIds, artifactIds: call.artifactIds };
    events.push(event("llm", "llm", call, call.startedAt, "LLM request", humanPurpose(call.purpose, "Requesting model assistance for this investigation step."), call.specialist, call.status === "running" ? "waiting for response" : "sent", technical));
    if (call.completedAt) events.push(event(call.status === "failed" ? "errors" : "llm", "llm", call, call.completedAt, call.status === "failed" ? "LLM request failed" : "LLM response received", call.status === "failed" ? "The model could not complete this request." : "The model returned its response for this investigation step.", call.specialist, call.status, technical));
  }
  for (const finding of data.findings || []) events.push(event("findings", "finding", finding, finding.createdAt, "Finding", finding.summary || "The evidence supports a new finding.", finding.agent, finding.status || "recorded", { evidenceIds: finding.evidenceIds, artifactIds: finding.artifactIds, confidence: finding.confidence, taskId: finding.taskId }));
  for (const decision of data.decisions || []) {
    const hypothesis = /hypothesis/i.test(`${decision.type || ""} ${decision.decision || ""}`);
    events.push(event(hypothesis ? "findings" : "findings", "decision", decision, decision.createdAt, hypothesis ? "Hypothesis updated" : "Investigation decision", decision.summary || decision.decision || "The investigation recorded a supported decision.", decision.agent, "recorded", { evidenceIds: decision.evidenceIds, artifactIds: decision.artifactIds, reasonCodes: decision.reasonCodes }));
  }
  if (data.synthesis) {
    var synTech = { provider: data.synthesis.provider, model: data.synthesis.model, reportId: data.synthesis.id };
    var structuredFindings = Array.isArray(data.synthesis.structuredFindings) ? data.synthesis.structuredFindings : [];
    var allEvIds = [];
    for (var i = 0; i < structuredFindings.length; i++) {
      var sf = structuredFindings[i];
      if (sf && Array.isArray(sf.evidenceIds)) {
        for (var j = 0; j < sf.evidenceIds.length; j++) {
          if (allEvIds.indexOf(sf.evidenceIds[j]) === -1) allEvIds.push(sf.evidenceIds[j]);
        }
      }
    }
    if (allEvIds.length) synTech.evidenceIds = allEvIds;
    events.push(event("reports", "report", data.synthesis, data.synthesis.createdAt || data.synthesis.updatedAt, "Report updated", data.synthesis.summary || "SHERLOCK updated the investigative report.", "sherlock", data.synthesis.status || "complete", synTech));
  }

  // Knowledge claim events
  const claimEvents = buildClaimEvents(data.claims || []);
  events.push(...claimEvents);

  // Reasoning & Challenge events
  const challengeQueue = data.challengeQueue || [];
  for (const entry of challengeQueue) {
    events.push(event("findings", "challenge", entry, entry.createdAt || entry.updatedAt,
      `Challenge queued: ${claimStatusLabel(entry.status)}`,
      `Claim "${(entry.statement || "").slice(0, 100)}" entered the challenge queue (priority: ${entry.priority})`,
      "reasoning_specialist", entry.challengeStatus,
      { claimId: entry.claimId, priority: entry.priority, confidence: entry.confidence, domain: entry.domain }
    ));
  }

  const challengeSessions = data.challengeSessions || [];
  for (const session of challengeSessions) {
    const r = session.result || {};
    const ts = session.createdAt;
    if (ts) {
      events.push(event("findings", "challenge", session, ts,
        `Challenge ${r.passed ? "passed" : "identified issues"}`,
        `Claim challenged: ${r.hypothesisCount || 0} hypotheses, ${r.assumptionCount || 0} assumptions${r.hadSemanticReasoning ? ", semantic reasoning completed" : ""}`,
        "reasoning_specialist", r.passed ? "passed" : "attention",
        { claimId: session.claimId, hypotheses: r.hypothesisCount, assumptions: r.assumptionCount, hadSemantic: r.hadSemanticReasoning }
      ));
    }
  }

  const stressTests = data.stressTests || [];
  for (const test of stressTests) {
    const r = test.result || {};
    const ts = test.createdAt;
    if (ts) {
      events.push(event("findings", "stress-test", test, ts,
        "Stress test completed",
        `Claim "${(r.statement || "").slice(0, 80)}" stress tested: ${r.challenge?.passed ? "survived" : "weaknesses found"}`,
        "reasoning_specialist", r.challenge?.passed ? "passed" : "attention",
        { claimId: test.claimId, originalConfidence: r.originalConfidence, circularDeps: (r.circularDependencies || []).length }
      ));
    }
  }

  const hypotheses = data.hypotheses || [];
  for (const h of hypotheses) {
    events.push(event("findings", "hypothesis", h, h.createdAt,
      `Alternative hypothesis: ${h.type}`,
      (h.hypothesis || "").slice(0, 200),
      "reasoning_specialist", "active",
      { claimId: h.claimId, hypothesisType: h.type, confidence: h.confidence, source: h.source }
    ));
  }

  const assumptions = data.assumptions || [];
  for (const a of assumptions) {
    events.push(event("findings", "assumption", a, a.createdAt,
      `Assumption detected: ${a.type}`,
      (a.assumption || "").slice(0, 200),
      "reasoning_specialist", "active",
      { claimId: a.claimId, assumptionType: a.type, confidence: a.confidence }
    ));
  }

  const reasoningSessions = data.reasoningSessions || [];
  for (const rs of reasoningSessions) {
    const result = rs.result || {};
    const ts = rs.createdAt;
    if (ts && result.combinedRecommendation) {
      events.push(event("findings", "recommendation", rs, ts,
        `Recommendation: ${result.combinedRecommendation.type}`,
        `${result.combinedRecommendation.description || ""} — ${result.combinedRecommendation.rationale || ""}`,
        "reasoning_specialist", "produced",
        { claimId: rs.claimId, recommendationType: result.combinedRecommendation.type, confidenceImpact: result.combinedRecommendation.confidenceImpact }
      ));
    }
  }
  for (const telemetry of data.telemetry || []) {
    if (!/FAIL|ERROR|WARN|RETRY|ESCALAT/i.test(telemetry.code || "")) continue;
    const isError = /FAIL|ERROR|ESCALAT/i.test(telemetry.code || "");
    events.push(event(isError ? "errors" : "errors", "notice", telemetry, telemetry.ts || telemetry.createdAt, isError ? "Investigation problem" : "Investigation warning", isError ? "SHERLOCK encountered a problem while advancing the investigation." : "SHERLOCK is retrying or waiting before continuing.", telemetry.agent, isError ? "error" : "warning", { eventCode: telemetry.code, detail: telemetry.detail }));
  }
  if (investigation?.completedAt && investigation.status === "complete") events.push(event("reports", "investigation", investigation, investigation.completedAt, "Investigation completed", "SHERLOCK completed the investigation and the report is ready.", "sherlock", "complete"));

  // Performance & Trust engine events
  const session = data.session;
  if (session) {
    events.push(event("findings", "session", { id: investigation?.id || "unknown" }, session.completedAt || investigation?.completedAt, "Session recorded", `Session recorded: ${session.totalFindings} findings, ${session.totalClaims} claims, ${(session.totalCostUsd || 0).toFixed(4)} USD`, "sherlock", "complete", { totalFindings: session.totalFindings, totalClaims: session.totalClaims, totalCostUsd: session.totalCostUsd }));
  }
  const trustMetrics = data.trustMetrics;
  if (trustMetrics) {
    events.push(event("findings", "trust", { id: investigation?.id || "unknown" }, trustMetrics.computedAt || investigation?.completedAt, `Trust score: ${trustMetrics.overallScore != null ? (trustMetrics.overallScore * 100).toFixed(0) + "%" : "N/A"}`, `Overall: ${trustMetrics.overallLabel || "Unknown"} — evidence: ${trustMetrics.components?.evidenceCoverage != null ? (trustMetrics.components.evidenceCoverage * 100).toFixed(0) + "%" : "N/A"}`, "sherlock", trustMetrics.overallLabel?.toLowerCase() || "unknown", { overallScore: trustMetrics.overallScore, components: trustMetrics.components }));
  }
  const learningRecs = data.learningRecommendations || [];
  for (const rec of learningRecs) {
    events.push(event("findings", "learning", rec, rec.generatedAt || rec.createdAt, `Learning recommendation: ${rec.type}`, (rec.description || "").slice(0, 200), "sherlock", rec.status || "active", { recommendationType: rec.type, effect: rec.effect, source: rec.source }));
  }
  const specPerf = data.specialistPerformance || [];
  for (const sp of specPerf) {
    events.push(event("findings", "specialist_perf", sp, sp.recordedAt || sp.updatedAt, `Specialist performance: ${sp.agent}`, `${sp.assignmentsComplete}/${sp.assignmentsTotal} assignments complete, ${sp.findingsProduced} findings`, sp.agent, "recorded", { agent: sp.agent, successRate: sp.assignmentsTotal > 0 ? (sp.assignmentsComplete / sp.assignmentsTotal) : 0, findingsProduced: sp.findingsProduced }));
  }

  // Cycle events (safety)
  for (const ce of data.cycleEvents || []) {
    events.push(event("errors", "cycle", ce, ce.createdAt, "Cycle protection triggered", `A ${ce.eventType || "cycle"} event was recorded: ${JSON.stringify(ce.details || {})}.`, "sherlock", "warning", { eventType: ce.eventType, details: ce.details }));
  }

  return events.filter((item) => toMillis(item.timestamp)).sort((a, b) => toMillis(a.timestamp) - toMillis(b.timestamp) || a.id.localeCompare(b.id));
}

export function filterStudyEvents(events, { category = "all", search = "" } = {}) {
  const needle = search.trim().toLowerCase();
  return events.filter((item) => (category === "all" || item.category === category) && (!needle || JSON.stringify(item).toLowerCase().includes(needle)));
}
