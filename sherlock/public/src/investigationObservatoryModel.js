import { claimMetrics } from "./claimModel.js";

export function toMillis(value) {
  if (!value) return 0;
  if (typeof value.toMillis === "function") return value.toMillis();
  if (typeof value.toDate === "function") return value.toDate().getTime();
  return new Date(value).getTime() || 0;
}

export function durationMs(start, end) {
  const a = toMillis(start); const b = toMillis(end);
  return a && b && b >= a ? b - a : null;
}

export function buildObservatoryEvents(data) {
  const events = [];
  const add = (kind, id, timestamp, status, specialist, detail, source) => {
    if (!timestamp) return;
    const phase = ["assignment", "task", "finding", "decision"].includes(kind) ? "specialist_execution" : ["llm", "report"].includes(kind) ? "synthesis" : ["question", "cycle"].includes(kind) ? "progressive" : kind === "investigation" ? "lifecycle" : "coordination";
    events.push({ observableId: `${kind}:${id}`, kind, phase, timestamp, status: status || "recorded", specialist: specialist || null, detail: detail || "", source });
  };
  const investigation = data.investigation || {};
  add("investigation", investigation.id, investigation.startedAt || investigation.createdAt, "started", "Mycroft", "Investigation started", investigation);
  add("investigation", investigation.id, investigation.completedAt, investigation.status, "SHERLOCK", "Investigation completed", investigation);

  // Progressive lifecycle phase
  if (investigation.progressivePhase) {
    add("phase", investigation.id, investigation.updatedAt || investigation.createdAt, investigation.progressivePhase, "Mycroft", `Phase: ${investigation.progressivePhase}`, investigation);
  }

  // Investigation depth
  if (investigation.investigationDepth) {
    add("depth", investigation.id, investigation.updatedAt, `depth_${investigation.investigationDepth}`, "Mycroft", `Depth: ${investigation.investigationDepth}`, investigation);
  }

  // Report revision
  if (investigation.reportRevision) {
    add("revision", investigation.id, investigation.updatedAt, `rev_${investigation.reportRevision}`, "SHERLOCK", `Report revision: ${investigation.reportRevision}`, investigation);
  }
  for (const item of data.telemetry || []) add("telemetry", item.id, item.ts || item.createdAt, item.code, item.agent, item.code, item);
  for (const item of data.assignments || []) {
    add("assignment", item.id, item.createdAt, "created", item.agent, item.type || "Specialist assignment", item);
    if (item.updatedAt && toMillis(item.updatedAt) !== toMillis(item.createdAt)) add("assignment", `${item.id}:updated`, item.updatedAt, item.status, item.agent, `${item.type || "Assignment"} ${item.status || "updated"}`, item);
  }
  for (const item of data.tasks || []) {
    add("task", item.id, item.claimedAt || item.createdAt, item.status === "pending" ? "pending" : "started", item.agent, item.type || "Specialist task", item);
    add("task", `${item.id}:complete`, item.completedAt, item.status, item.agent, `${item.type || "Task"} ${item.status}`, item);
  }
  for (const item of data.llmCalls || []) add("llm", item.id, item.startedAt, item.status, item.specialist, `${item.provider || "Unknown provider"} · ${item.model || "Unknown model"}`, item);
  for (const item of data.findings || []) add("finding", item.id, item.createdAt, item.status || "created", item.agent, item.summary || item.type || "Finding created", item);

  // Challenge queue
  for (const item of data.challengeQueue || []) {
    add("challenge", item.claimId, item.createdAt, item.challengeStatus || "pending", "reasoning_specialist", `Challenge queued: ${(item.statement || "").slice(0, 80)}`, item);
  }

  // Challenge sessions
  for (const item of data.challengeSessions || []) {
    add("challenge", item.claimId, item.createdAt, item.result?.passed ? "passed" : "attention", "reasoning_specialist", `Challenge: ${item.claimId}`, item);
  }

  // Stress tests
  for (const item of data.stressTests || []) {
    add("stress_test", item.claimId, item.createdAt, item.result?.challenge?.passed ? "passed" : "attention", "reasoning_specialist", `Stress test: ${item.claimId}`, item);
  }

  // Alternative hypotheses
  for (const item of data.hypotheses || []) {
    add("hypothesis", item.claimId, item.createdAt, "active", "reasoning_specialist", `Hypothesis: ${(item.hypothesis || "").slice(0, 80)} [${item.type}]`, item);
  }

  // Assumptions
  for (const item of data.assumptions || []) {
    add("assumption", item.claimId, item.createdAt, "active", "reasoning_specialist", `Assumption: ${(item.assumption || "").slice(0, 80)} [${item.type}]`, item);
  }

  // Reasoning sessions
  for (const item of data.reasoningSessions || []) {
    if (item.result?.combinedRecommendation) {
      add("recommendation", item.claimId, item.createdAt, "produced", "reasoning_specialist", `Recommendation: ${item.result.combinedRecommendation.type}`, item);
    }
  }

  // Knowledge claims
  for (const item of data.claims || []) {
    add("claim", item.claimId || item.id, item.createdAt, item.status || "unknown", "SHERLOCK", `Claim: ${(item.statement || "").slice(0, 120)}`, item);
    if (item.updatedAt && item.revisionCount > 1) {
      add("claim", `${item.claimId || item.id}:revised`, item.updatedAt, "revised", "SHERLOCK", `Claim revised: (v${item.revisionCount}) ${(item.statement || "").slice(0, 80)}`, item);
    }
  }

  // Progressive questions
  for (const item of data.questions || []) {
    add("question", item.id || item.questionId, item.createdAt, item.status || "unanswered", "SHERLOCK", `Question: ${(item.question || "").slice(0, 120)} [${item.category || "general"}]`, item);
    if (item.answeredAt) add("question", `${item.id || item.questionId}:answered`, item.answeredAt, "answered", "SHERLOCK", `Question answered: ${(item.question || "").slice(0, 120)}`, item);
  }

  // Cycle events
  for (const item of data.cycleEvents || []) {
    add("cycle", item.id, item.createdAt, item.eventType || "cycle", "SHERLOCK", `Cycle: ${item.eventType}`, item);
  }
  for (const item of data.decisions || []) add("decision", item.id, item.createdAt, "created", item.agent, item.decision || item.type || "Decision recorded", item);
  if (data.synthesis) add("report", data.synthesis.id || "latest", data.synthesis.createdAt, data.synthesis.status || "complete", "SHERLOCK", "Final report generated", data.synthesis);

  // Investigation session
  if (data.session) {
    add("session", investigation.id, data.session.completedAt, "recorded", "SHERLOCK", `Session recorded: ${data.session.totalFindings} findings, ${data.session.totalClaims} claims, ${(data.session.totalCostUsd || 0).toFixed(4)} USD`, data.session);
  }

  // Specialist performance entries
  for (const entry of data.specialistPerformance || []) {
    add("specialist_perf", entry.agent, entry.recordedAt, "recorded", entry.agent, `Performance: ${entry.agent} — ${entry.assignmentsComplete}/${entry.assignmentsTotal} assignments, ${entry.findingsProduced} findings`, entry);
  }

  // Trust metrics
  if (data.trustMetrics) {
    add("trust", investigation.id, data.trustMetrics.computedAt, data.trustMetrics.overallLabel?.toLowerCase() || "unknown", "SHERLOCK", `Trust score: ${data.trustMetrics.overallScore != null ? (data.trustMetrics.overallScore * 100).toFixed(0) + "%" : "N/A"} — ${data.trustMetrics.overallLabel || "Unknown"}`, data.trustMetrics);
  }

  // Learning recommendations
  for (const rec of data.learningRecommendations || []) {
    add("learning_rec", rec.id, rec.generatedAt, rec.status || "active", "SHERLOCK", `Learning: ${rec.type} — ${(rec.description || "").slice(0, 120)}`, rec);
  }

  return events.sort((a, b) => toMillis(a.timestamp) - toMillis(b.timestamp) || a.observableId.localeCompare(b.observableId));
}

export function filterEvents(events, filters = {}) {
  const search = String(filters.search || "").trim().toLowerCase();
  return events.filter((event) => {
    if (filters.specialist && event.specialist !== filters.specialist) return false;
    if (filters.kind && event.kind !== filters.kind) return false;
    if (filters.provider && event.source?.provider !== filters.provider) return false;
    if (filters.phase && event.phase !== filters.phase) return false;
    if (filters.status === "errors" && !/fail|error|cancel|escalat/i.test(event.status)) return false;
    if (filters.status === "warnings" && !/warn|wait|retry/i.test(event.status)) return false;
    if (!search) return true;
    return JSON.stringify({ id: event.observableId, kind: event.kind, status: event.status, specialist: event.specialist, detail: event.detail, source: event.source }).toLowerCase().includes(search);
  });
}

export function investigationMetrics(data) {
  const investigation = data.investigation || {};
  const calls = data.llmCalls || [];
  const tasks = data.tasks || [];
  const knownCosts = calls.filter((item) => item.estimatedCostUsd !== null && item.estimatedCostUsd !== undefined).map((item) => Number(item.estimatedCostUsd)).filter(Number.isFinite);
  const knownTokens = calls.filter((item) => item.totalTokens !== null && item.totalTokens !== undefined).map((item) => Number(item.totalTokens)).filter(Number.isFinite);
  const intelligence = data.intelligence || {};
  const domainConf = intelligence.domainConfidence || {};
  const domains = domainConf.domains || {};
  const gaps = intelligence.gaps || [];
  return {
    totalDurationMs: durationMs(investigation.startedAt || investigation.createdAt, investigation.completedAt || investigation.updatedAt),
    specialistRuntimeMs: tasks.reduce((sum, item) => sum + (durationMs(item.claimedAt || item.createdAt, item.completedAt) || 0), 0),
    llmLatencyMs: calls.reduce((sum, item) => sum + (Number(item.latencyMs) || 0), 0),
    deterministicProcessingMs: null,
    tokenUsage: knownTokens.length ? knownTokens.reduce((a, b) => a + b, 0) : null,
    estimatedCostUsd: knownCosts.length ? knownCosts.reduce((a, b) => a + b, 0) : null,
    findingCount: (data.findings || []).length,
    evidenceCount: (data.evidence || []).length,
    // Intelligence metrics
    domainConfidenceCount: Object.keys(domains).filter((d) => domains[d]?.score != null).length,
    domainConfidenceAverage: (() => {
      const scores = Object.values(domains).filter((d) => d?.score != null).map((d) => d.score);
      return scores.length ? Math.round(scores.reduce((a, b) => a + b, 0) / scores.length * 100) / 100 : null;
    })(),
    priorityQueueSize: (intelligence.priorityQueue || []).length,
    informationGapCount: gaps.length || 0,
    // Claim metrics
    claimMetrics: claimMetrics(data.claims || []),
    // Knowledge graph stats
    knowledgeGraph: data.knowledgeGraph || null,
    // Reasoning metrics
    challengeQueueSize: (data.challengeQueue || []).length,
    challengeSessions: (data.challengeSessions || []).length,
    stressTestsRun: (data.stressTests || []).length,
    hypothesesGenerated: (data.hypotheses || []).length,
    assumptionsDetected: (data.assumptions || []).length,
    reasoningRecommendations: (data.reasoningSessions || []).filter((s) => s.result?.combinedRecommendation).length,
    // Performance & trust metrics
    session: data.session || null,
    trustMetrics: data.trustMetrics || null,
    specialistPerformance: data.specialistPerformance || [],
    learningRecommendations: data.learningRecommendations || []
  };
}

export function findingLineage(finding, data) {
  const evidenceIds = [...new Set([...(finding.evidenceIds || []), ...(finding.artifactIds || [])])];
  const task = (data.tasks || []).find((item) => item.id === finding.taskId || item.taskId === finding.taskId) || null;
  const explicitCallIds = new Set(finding.llmCallIds || []);
  const calls = (data.llmCalls || []).filter((item) => explicitCallIds.has(item.id) || explicitCallIds.has(item.callId) || (item.findingIds || []).includes(finding.id));
  return { evidenceIds, task, calls, reportLinked: false };
}
