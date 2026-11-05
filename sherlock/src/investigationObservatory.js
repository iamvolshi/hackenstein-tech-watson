import { collection, doc, getDoc, getDocs, query, where } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { db } from "./firebaseClient.js";
import { buildObservatoryEvents, durationMs, filterEvents, findingLineage, investigationMetrics, toMillis } from "./investigationObservatoryModel.js";
import { specialistIdentity } from "./specialistIdentity.js";
import { claimStatusLabel, claimStatusColor, claimMetrics, filterClaims } from "./claimModel.js";

const COLLECTIONS = ["telemetry", "assignments", "tasks", "llmCalls", "evidence", "findings", "decisions", "questions", "cycleEvents", "claims"];
const INTELLIGENCE_DOCS = ["domainConfidence", "evidenceWeights", "priorityQueue", "informationGaps"];
const REASONING_COLLECTIONS = ["challengeQueue", "challengeSessions", "stressTests", "hypotheses", "assumptions", "reasoningResults"];
const PERFORMANCE_COLLECTIONS = ["session", "specialistPerformance", "trustMetrics", "learningRecommendations"];
function el(tag, className, text) { const node = document.createElement(tag); if (className) node.className = className; if (text !== undefined) node.textContent = text; return node; }
function time(value) { const ms = toMillis(value); return ms ? new Date(ms).toLocaleString() : "Not recorded"; }
function duration(value) { if (value === null || value === undefined) return "Not recorded"; if (value < 1000) return `${value} ms`; if (value < 60000) return `${(value / 1000).toFixed(1)} s`; return `${(value / 60000).toFixed(1)} min`; }
function field(label, value) { const item = el("div", "observatory-field"); item.append(el("span", "", label), el("strong", "", value ?? "Not recorded")); return item; }
function safeObject(value) { const blocked = new Set(["prompt", "messages", "systemInstruction", "apiKey", "rawResponse"]); return Object.fromEntries(Object.entries(value || {}).filter(([key]) => !blocked.has(key))); }

export function createInvestigationObservatory({ root, openEvidence }) {
  const state = { user: null, investigations: [], selectedId: null, data: null, events: [], filters: {}, selectedObjectId: null, message: "Sign in to inspect investigations." };

  async function loadInvestigation(id) {
    state.selectedId = id; state.data = null; render();
    try {
      const rootRef = doc(db, "investigations", id);
      const intelRef = collection(rootRef, "intelligence");
      const [investigationSnapshot, synthesisSnapshot, ...snapshots] = await Promise.all([
        getDoc(rootRef), getDoc(doc(rootRef, "synthesis", "latest")),
        ...COLLECTIONS.map((name) => getDocs(collection(rootRef, name))),
        ...INTELLIGENCE_DOCS.map((name) => getDoc(doc(intelRef, name))),
        // Load reasoning collections from intelligence sub-collections
        ...REASONING_COLLECTIONS.map((name) => {
          const coll = collection(intelRef, name);
          if (name === "challengeQueue" || name === "reasoningResults") {
            return getDocs(collection(intelRef, name));
          }
          if (name === "challengeSessions") return getDocs(collection(intelRef, "challengeSessions").withConverter(null));
          if (name === "stressTests") return getDocs(collection(intelRef, "stressTests", "tests"));
          if (name === "hypotheses") return getDocs(collection(intelRef, "alternativeHypotheses", "hypotheses"));
          if (name === "assumptions") return getDocs(collection(intelRef, "assumptions", "entries"));
          return getDocs(coll);
        }),
        // Load performance collections
        getDoc(doc(intelRef, "investigationSession")),
        getDocs(collection(intelRef, "specialistPerformance", "entries")),
        getDoc(doc(intelRef, "trustMetrics"))
      ]);
      const intelOffset = COLLECTIONS.length + INTELLIGENCE_DOCS.length;
      const perfOffset = intelOffset + REASONING_COLLECTIONS.length;
      state.data = { investigation: { id, ...investigationSnapshot.data() }, synthesis: synthesisSnapshot.exists() ? { id: "latest", ...synthesisSnapshot.data() } : null };
      COLLECTIONS.forEach((name, index) => { state.data[name] = snapshots[index].docs.map((item) => ({ id: item.id, ...item.data() })); });
      // Load intelligence docs
      state.data.intelligence = {};
      INTELLIGENCE_DOCS.forEach((name, index) => {
        const snap = snapshots[COLLECTIONS.length + index];
        if (snap.exists) state.data.intelligence[name] = snap.data();
      });
      // Load reasoning collections
      REASONING_COLLECTIONS.forEach((name, index) => {
        const snap = snapshots[intelOffset + index];
        if (snap && snap.docs) {
          state.data[name] = snap.docs.map((d) => ({ id: d.id, ...d.data() }));
        }
      });
      // Load performance collections
      const sessionSnap = snapshots[perfOffset];
      const specPerfSnap = snapshots[perfOffset + 1];
      const trustSnap = snapshots[perfOffset + 2];
      if (sessionSnap.exists) state.data.session = sessionSnap.data();
      if (specPerfSnap) state.data.specialistPerformance = specPerfSnap.docs.map((d) => ({ id: d.id, ...d.data() }));
      if (trustSnap.exists) state.data.trustMetrics = trustSnap.data();
      state.events = buildObservatoryEvents(state.data);
      const requestedObject = new URLSearchParams(location.search).get("object");
      state.selectedObjectId = state.events.some((item) => item.observableId === requestedObject) ? requestedObject : null;
      const params = new URLSearchParams({ view: "observatory", investigation: id });
      if (state.selectedObjectId) params.set("object", state.selectedObjectId);
      history.replaceState(null, "", `${location.pathname}?${params}`);
    } catch (error) { state.message = `Investigation records could not be read: ${error.message}`; }
    render();
  }

  function renderMetrics(host) {
    const metrics = investigationMetrics(state.data);
    const grid = el("section", "observatory-metrics");
    grid.append(field("Total duration", duration(metrics.totalDurationMs)), field("Specialist runtime", duration(metrics.specialistRuntimeMs)), field("LLM latency", duration(metrics.llmLatencyMs)), field("Deterministic processing", duration(metrics.deterministicProcessingMs)), field("Token usage", metrics.tokenUsage?.toLocaleString() ?? "Not recorded"), field("Estimated cost", metrics.estimatedCostUsd === null ? "Not recorded" : `$${metrics.estimatedCostUsd.toFixed(4)}`), field("Findings", metrics.findingCount), field("Evidence", metrics.evidenceCount));
    host.append(grid);
  }

  function renderFilters(host) {
    const controls = el("div", "observatory-filters");
    const search = el("input"); search.type = "search"; search.placeholder = "Search IDs, specialists, timestamps, models…"; search.value = state.filters.search || "";
    const specialist = el("select");
    specialist.append(new Option("All specialists", ""));
    [...new Set(state.events.map((item) => item.specialist).filter(Boolean))].forEach((value) => {
      const option = new Option(); option.textContent = value; specialist.append(option);
    });
    specialist.value = state.filters.specialist || "";

    const kind = el("select");
    kind.append(new Option("All event types", ""));
    [...new Set(state.events.map((item) => item.kind))].forEach((value) => {
      const option = new Option(); option.textContent = value; kind.append(option);
    });
    kind.value = state.filters.kind || "";

    const provider = el("select");
    provider.append(new Option("All providers", ""));
    [...new Set(state.data.llmCalls.map((item) => item.provider).filter(Boolean))].forEach((value) => {
      const option = new Option(); option.textContent = value; provider.append(option);
    });
    provider.value = state.filters.provider || "";

    const phase = el("select");
    phase.append(new Option("All phases", ""));
    [...new Set(state.events.map((item) => item.phase))].forEach((value) => {
      const option = new Option(); option.textContent = value; phase.append(option);
    });
    phase.value = state.filters.phase || "";

    const status = el("select");
    status.innerHTML = '<option value="">All statuses</option><option value="errors">Errors</option><option value="warnings">Warnings</option>'; status.value = state.filters.status || "";
    const update = () => { state.filters = { search: search.value, specialist: specialist.value, kind: kind.value, provider: provider.value, phase: phase.value, status: status.value }; render(); };
    search.addEventListener("input", update); specialist.addEventListener("change", update); kind.addEventListener("change", update); provider.addEventListener("change", update); phase.addEventListener("change", update); status.addEventListener("change", update);
    controls.append(search, specialist, kind, provider, phase, status); host.append(controls);
  }

  function renderTimeline(host) {
    const section = el("section", "observatory-panel"); section.append(el("h2", "", "Investigation timeline"));
    const events = filterEvents(state.events, state.filters);
    if (!events.length) section.append(el("p", "observatory-muted", "No events match these filters."));
    events.forEach((event) => {
      const button = el("button", `observatory-event status-${String(event.status).toLowerCase()}`); button.type = "button"; button.id = `observable-${event.observableId.replace(/[^a-zA-Z0-9_-]/g, "-")}`;
      button.append(el("time", "", time(event.timestamp)), el("strong", "", event.detail), el("span", "", `${event.kind} · ${specialistIdentity(event.specialist || "").displayName || event.specialist || "System"} · ${event.status}`), el("code", "", event.observableId));
      button.addEventListener("click", () => { state.selectedObjectId = event.observableId; const params = new URLSearchParams(location.search); params.set("object", event.observableId); history.replaceState(null, "", `${location.pathname}?${params}`); render(); }); section.append(button);
    }); host.append(section);
  }

  function renderInspector(host) {
    if (!state.selectedObjectId) return;
    const event = state.events.find((item) => item.observableId === state.selectedObjectId);
    if (!event) return;
    const section = el("section", "observatory-panel observatory-inspector");
    section.append(el("h2", "", `Observable object — ${event.observableId}`), field("Timestamp", time(event.timestamp)), field("Type / phase", `${event.kind} / ${event.phase}`), field("Status", event.status), field("Specialist", specialistIdentity(event.specialist || "").displayName || "System"));
    const pre = el("pre", "", JSON.stringify(safeObject(event.source), null, 2)); section.append(pre); host.append(section);
  }

  function renderSpecialists(host) {
    const section = el("section", "observatory-panel"); section.append(el("h2", "", "Specialist activity"));
    (state.data.assignments || []).forEach((assignment) => {
      const task = (state.data.tasks || []).find((item) => item.id === assignment.taskId || item.taskId === assignment.taskId);
      const identity = specialistIdentity(assignment.agent); const card = el("article", "observatory-card");
      card.append(el("h3", "", `${identity.displayName} — ${identity.roleTitle}`), field("Purpose", assignment.type || identity.description), field("Started", time(task?.claimedAt || assignment.createdAt)), field("Completed", time(task?.completedAt)), field("Runtime", duration(durationMs(task?.claimedAt || assignment.createdAt, task?.completedAt))), field("Status", task?.status || assignment.status), field("Evidence consumed", (assignment.evidenceIds || task?.evidenceIds || []).join(", ") || "None recorded"), field("Artifacts produced", (state.data.findings || []).filter((item) => item.taskId === assignment.taskId).map((item) => item.id).join(", ") || "None recorded")); section.append(card);
    }); host.append(section);
  }

  function renderLlm(host) {
    const section = el("section", "observatory-panel"); section.append(el("h2", "", "LLM calls"));
    if (!(state.data.llmCalls || []).length) section.append(el("p", "observatory-muted", "No structured LLM call records exist for this investigation. Historical Cloud Logging entries are not exposed as Firestore audit records."));
    (state.data.llmCalls || []).forEach((call) => { const card = el("article", "observatory-card"); card.id = `observable-llm-${call.id}`; card.append(el("h3", "", call.purpose || "Model invocation"), field("Call ID", call.callId || call.id), field("Timestamp", time(call.startedAt)), field("Provider / model", `${call.provider || "Not recorded"} / ${call.model || "Not recorded"}`), field("Specialist", specialistIdentity(call.specialist).displayName), field("Prompt identifier", call.promptIdentifier || "Not recorded"), field("Tokens", call.totalTokens ?? "Not recorded"), field("Latency", duration(call.latencyMs)), field("Estimated cost", call.estimatedCostUsd ?? "Not recorded"), field("Retry count", call.retryCount ?? "Not recorded"), field("Status", call.status)); section.append(card); }); host.append(section);
  }

  function renderLineage(host) {
    const section = el("section", "observatory-panel"); section.append(el("h2", "", "Evidence and artifact lineage"));
    (state.data.findings || []).forEach((finding) => { const lineage = findingLineage(finding, state.data); const card = el("article", "observatory-card lineage-card"); card.id = `observable-finding-${finding.id}`; card.append(el("h3", "", finding.summary || finding.type || finding.id), field("Artifact type", "Finding"), field("Finding ID", finding.id), field("Created", time(finding.createdAt)), field("Evidence / artifacts", lineage.evidenceIds.join(", ") || "None recorded"), field("Creator", specialistIdentity(finding.agent).displayName), field("Task", lineage.task?.id || finding.taskId || "Not recorded"), field("Related LLM calls", lineage.calls.map((item) => item.callId || item.id).join(", ") || "None recorded"), field("Downstream report section", "Not explicitly recorded"));
      lineage.evidenceIds.forEach((id) => { const button = el("button", "pane-action-btn", `Open evidence ${id}`); button.addEventListener("click", () => openEvidence?.(id)); card.append(button); }); section.append(card); });
    (state.data.decisions || []).forEach((decision) => { const card = el("article", "observatory-card lineage-card"); card.append(el("h3", "", decision.decision || decision.type || decision.id), field("Artifact type", "Decision"), field("Artifact ID", decision.id), field("Creator", specialistIdentity(decision.agent).displayName), field("Created", time(decision.createdAt)), field("Source evidence", (decision.evidenceIds || decision.artifactIds || []).join(", ") || "None recorded"), field("Downstream consumers", "Not explicitly recorded")); section.append(card); });
    if (state.data.synthesis) { const report = el("article", "observatory-card lineage-card"); report.append(el("h3", "", "Final report"), field("Artifact type", "Report"), field("Artifact ID", state.data.synthesis.id), field("Creator", "SHERLOCK"), field("Created", time(state.data.synthesis.createdAt)), field("Source findings", "Aggregate relationship; finding IDs not explicitly recorded"), field("Downstream consumers", "Reports and completion notification")); section.append(report); }
    if (!(state.data.findings || []).length && !(state.data.decisions || []).length && !state.data.synthesis) section.append(el("p", "observatory-muted", "No artifact lineage records are available.")); host.append(section);
  }

  function renderDomainConfidence(host) {
    const intel = state.data.intelligence;
    if (!intel?.domainConfidence?.domains) return;
    const section = el("section", "observatory-panel observatory-confidence");
    section.append(el("h2", "", "Domain confidence"));
    const domains = intel.domainConfidence.domains;
    const grid = el("div", "observatory-confidence-grid");
    for (const [domain, data] of Object.entries(domains)) {
      const card = el("div", "confidence-card");
      const score = data.score != null ? data.score : null;
      const level = score === null ? "N/A" : score >= 0.7 ? "High" : score >= 0.4 ? "Medium" : "Low";
      card.append(el("strong", "", domain), el("span", `confidence-${level.toLowerCase()}`, level), el("small", "", score !== null ? `${(score * 100).toFixed(0)}%` : "No data"));
      if (data.evidenceCount) card.append(el("small", "", `${data.evidenceCount} items`));
      grid.append(card);
    }
    section.append(grid);
    host.append(section);
  }

  function renderPriorityQueue(host) {
    const intel = state.data.intelligence;
    if (!intel?.priorityQueue?.queue?.length) return;
    const section = el("section", "observatory-panel observatory-priority");
    section.append(el("h2", "", "Priority queue"));
    const queue = intel.priorityQueue.queue;
    const list = el("ul", "priority-queue-list");
    queue.slice(0, 10).forEach((item) => {
      const li = el("li", `priority-${item.priority || "low"}`);
      li.append(el("strong", "", `[${(item.priority || "low").toUpperCase()}]`), el("span", "", (item.question || "").slice(0, 120)), el("code", "", `score: ${item.score}`));
      if (item.explanation) li.append(el("small", "", item.explanation));
      list.append(li);
    });
    section.append(list);
    host.append(section);
  }

  function renderInformationGaps(host) {
    const intel = state.data.intelligence;
    if (!intel?.informationGaps?.gaps) return;
    const gaps = intel.informationGaps.gaps || intel.informationGaps;
    if (!Array.isArray(gaps) && typeof gaps === "object") {
      // Handle object format
      const gapArr = Object.values(gaps).filter((g) => g && g.type);
      if (!gapArr.length) return;
      const section = el("section", "observatory-panel observatory-gaps");
      section.append(el("h2", "", "Information gaps"));
      const list = el("ul", "gap-list");
      const severityOrder = { high: 0, medium: 1, low: 2 };
      gapArr.sort((a, b) => (severityOrder[a.severity] || 3) - (severityOrder[b.severity] || 3));
      gapArr.slice(0, 10).forEach((gap) => {
        const li = el("li", `gap-${gap.severity || "low"}`);
        li.append(el("strong", "", `[${(gap.severity || "low").toUpperCase()}]`), el("span", "", gap.description || ""));
        list.append(li);
      });
      section.append(list);
      host.append(section);
      return;
    }
    if (!Array.isArray(gaps) || !gaps.length) return;
    const section = el("section", "observatory-panel observatory-gaps");
    section.append(el("h2", "", "Information gaps"));
    const list = el("ul", "gap-list");
    const severityOrder = { high: 0, medium: 1, low: 2 };
    gaps.sort((a, b) => (severityOrder[a.severity] || 3) - (severityOrder[b.severity] || 3));
    gaps.slice(0, 10).forEach((gap) => {
      const li = el("li", `gap-${gap.severity || "low"}`);
      li.append(el("strong", "", `[${(gap.severity || "low").toUpperCase()}]`), el("span", "", gap.description || ""));
      list.append(li);
    });
    section.append(list);
    host.append(section);
  }

  function renderEvidenceWeights(host) {
    const intel = state.data.intelligence;
    if (!intel?.evidenceWeights?.weights) return;
    const weights = intel.evidenceWeights.weights;
    const values = Object.values(weights).filter((w) => w != null);
    if (!values.length) return;
    const avg = values.reduce((a, b) => a + b, 0) / values.length;
    const section = el("section", "observatory-panel observatory-weights");
    section.append(el("h2", "", "Evidence weighting"));
    section.append(field("Average weight", avg.toFixed(3)));
    section.append(field("Items weighted", String(values.length)));
    const strong = values.filter((w) => w >= 0.7).length;
    const moderate = values.filter((w) => w >= 0.4 && w < 0.7).length;
    const weak = values.filter((w) => w < 0.4).length;
    section.append(field("Strong evidence", String(strong)));
    section.append(field("Moderate evidence", String(moderate)));
    section.append(field("Weak evidence", String(weak)));
    host.append(section);
  }

  function renderClaims(host) {
    const claims = state.data.claims || [];
    if (!claims.length) return;
    const section = el("section", "observatory-panel observatory-claims");
    section.append(el("h2", "", "Knowledge claims"));

    const metrics = claimMetrics(claims);
    const grid = el("div", "observatory-claims-metrics");
    grid.append(field("Total claims", String(metrics.total)));
    grid.append(field("Avg confidence", metrics.averageConfidence !== null ? (metrics.averageConfidence * 100).toFixed(0) + "%" : "N/A"));
    grid.append(field("Confirmed", String(metrics.confirmedCount)));
    grid.append(field("Supported", String(metrics.supportedCount)));
    grid.append(field("Likely", String(metrics.likelyCount)));
    grid.append(field("Possible", String(metrics.possibleCount)));
    grid.append(field("Disputed", String(metrics.disputedCount)));
    section.append(grid);

    // Distribution by status
    const dist = el("div", "observatory-claims-dist");
    for (const [status, count] of Object.entries(metrics.byStatus)) {
      const bar = el("div", "claim-bar");
      const pct = metrics.total > 0 ? (count / metrics.total * 100).toFixed(0) : 0;
      bar.style.background = claimStatusColor(status);
      bar.style.width = `${pct}%`;
      bar.title = `${claimStatusLabel(status)}: ${count} (${pct}%)`;
      dist.append(bar);
    }
    if (Object.keys(metrics.byStatus).length > 0) section.append(dist);

    // Claim list
    const list = el("div", "observatory-claims-list");
    const sorted = [...claims].sort((a, b) => (b.confidence || 0) - (a.confidence || 0));
    for (const c of sorted) {
      const card = el("article", "observatory-card claim-card");
      const header = el("div", "claim-header");
      header.style.borderLeft = `4px solid ${claimStatusColor(c.status)}`;
      header.append(el("strong", "", claimStatusLabel(c.status)));
      if (c.confidence != null) header.append(el("span", "", ` ${(c.confidence * 100).toFixed(0)}%`));
      if (c.domain) header.append(el("code", "", c.domain));
      if (c.revisionCount > 1) header.append(el("small", "", `v${c.revisionCount}`));
      card.append(header);
      card.append(el("p", "claim-statement", (c.statement || "").slice(0, 240)));
      const meta = el("div", "claim-meta");
      if (c.findings?.length) meta.append(el("small", "", `${c.findings.length} finding(s)`));
      if (c.evidenceIds?.length) meta.append(el("small", "", `${c.evidenceIds.length} evidence item(s)`));
      if (c.specialists?.length) meta.append(el("small", "", c.specialists.join(", ")));
      card.append(meta);
      list.append(card);
    }
    section.append(list);
    host.append(section);
  }

  function renderKnowledgeGraph(host) {
    const section = el("section", "observatory-panel observatory-graph");
    section.append(el("h2", "", "Knowledge graph"));

    const claims = state.data.claims || [];
    const findings = state.data.findings || [];
    const evidence = state.data.evidence || [];
    const questions = state.data.questions || [];

    const claimNodes = claims.map((c) => ({
      id: c.claimId || c.id,
      type: "claim",
      label: (c.statement || "").slice(0, 60),
      confidence: c.confidence,
      status: c.status
    }));

    const graphContainer = el("div", "knowledge-graph-viz");
    const nodeCount = {
      evidence: evidence.length,
      questions: questions.length,
      findings: findings.length,
      claims: claimNodes.length
    };

    const grid = el("div", "graph-nodes");
    const renderNode = (label, count, type) => {
      if (!count) return;
      const node = el("div", `graph-node graph-${type}`);
      node.append(el("strong", "", label), el("span", "", `${count} item${count > 1 ? "s" : ""}`));
      grid.append(node);
    };
    renderNode("Evidence", nodeCount.evidence, "evidence");
    renderNode("Questions", nodeCount.questions, "question");
    renderNode("Findings", nodeCount.findings, "finding");
    renderNode("Claims", nodeCount.claims, "claim");

    // Show edges between node types
    const edgeInfo = el("div", "graph-edges");
    if (claimNodes.length > 0) {
      const claimFindingsEdges = claims.reduce((sum, c) => sum + (c.findings || []).length, 0);
      const claimEvidenceEdges = claims.reduce((sum, c) => sum + (c.evidenceIds || []).length, 0);
      edgeInfo.append(el("small", "", `${claimFindingsEdges} finding→claim edges, ${claimEvidenceEdges} evidence→claim edges`));
    }
    if (findings.length > 0 && questions.length > 0) {
      const qfEdges = findings.filter((f) => f.questionId).length;
      if (qfEdges > 0) edgeInfo.append(el("small", "", `${qfEdges} question→finding edges`));
    }

    if (!nodeCount.evidence && !nodeCount.questions && !nodeCount.findings && !nodeCount.claims) {
      grid.append(el("p", "observatory-muted", "Knowledge graph data not available."));
    } else {
      section.append(grid);
      if (edgeInfo.children.length) section.append(edgeInfo);
    }
    host.append(section);
  }

  function renderChallengeQueue(host) {
    const queue = state.data.challengeQueue || [];
    if (!queue.length) return;
    const section = el("section", "observatory-panel observatory-challenge");
    section.append(el("h2", "", "Challenge queue"));

    const byStatus = queue.reduce((acc, e) => {
      acc[e.challengeStatus] = (acc[e.challengeStatus] || 0) + 1;
      return acc;
    }, {});
    const grid = el("div", "observatory-challenge-stats");
    grid.append(field("Total", String(queue.length)));
    grid.append(field("Pending", String(byStatus.pending || 0)));
    grid.append(field("Challenging", String(byStatus.challenging || 0)));
    grid.append(field("Passed", String(byStatus.passed || 0)));
    grid.append(field("Failed", String(byStatus.failed || 0)));
    const avgP = queue.reduce((s, e) => s + (e.priority || 0), 0) / queue.length;
    grid.append(field("Avg priority", avgP.toFixed(2)));
    section.append(grid);

    const list = el("div", "observatory-challenge-list");
    const sorted = [...queue].sort((a, b) => (b.priority || 0) - (a.priority || 0));
    for (const entry of sorted.slice(0, 15)) {
      const card = el("article", "observatory-card challenge-entry");
      card.append(el("strong", "", `[${(entry.priority || 0).toFixed(2)}] ${entry.challengeStatus}`));
      card.append(el("p", "", (entry.statement || "").slice(0, 120)));
      const meta = el("div", "challenge-meta");
      meta.append(el("small", "", `confidence: ${entry.confidence ?? "N/A"} · domain: ${entry.domain || "overall"} · evidence: ${entry.evidenceCount || 0}`));
      if (entry.reasoningCount > 0) meta.append(el("small", "", `reasoned: ${entry.reasoningCount}x`));
      card.append(meta);
      list.append(card);
    }
    section.append(list);
    host.append(section);
  }

  function renderHypotheses(host) {
    const hypotheses = state.data.hypotheses || [];
    if (!hypotheses.length) return;
    const section = el("section", "observatory-panel observatory-hypotheses");
    section.append(el("h2", "", `Alternative hypotheses (${hypotheses.length})`));
    const list = el("div", "observatory-hypotheses-list");
    for (const h of hypotheses.slice(0, 10)) {
      const card = el("article", "observatory-card hypothesis-entry");
      card.append(el("strong", "", `[${h.type}] ${(h.confidence * 100).toFixed(0)}%`));
      card.append(el("p", "", (h.hypothesis || "").slice(0, 200)));
      card.append(el("small", "", `source: ${h.source || "unknown"} · claim: ${h.claimId || "unknown"}`));
      list.append(card);
    }
    section.append(list);
    host.append(section);
  }

  function renderAssumptions(host) {
    const assumptions = state.data.assumptions || [];
    if (!assumptions.length) return;
    const section = el("section", "observatory-panel observatory-assumptions");
    section.append(el("h2", "", `Hidden assumptions (${assumptions.length})`));
    const list = el("div", "observatory-assumptions-list");
    for (const a of assumptions.slice(0, 10)) {
      const card = el("article", "observatory-card assumption-entry");
      card.append(el("strong", "", `[${a.type}] ${(a.confidence * 100).toFixed(0)}%`));
      card.append(el("p", "", (a.assumption || "").slice(0, 200)));
      card.append(el("small", "", `claim: ${a.claimId || "unknown"}`));
      list.append(card);
    }
    section.append(list);
    host.append(section);
  }

  function renderReasoning(host) {
    const sessions = state.data.reasoningResults || [];
    if (!sessions.length) return;
    const section = el("section", "observatory-panel observatory-reasoning");
    section.append(el("h2", "", `Reasoning sessions (${sessions.length})`));

    const list = el("div", "observatory-reasoning-list");
    for (const s of sessions.slice(0, 10)) {
      const result = s.result || {};
      const rec = result.combinedRecommendation;
      const card = el("article", "observatory-card reasoning-entry");
      card.append(el("strong", "", `Claim: ${(result.claimStatement || s.claimId || "").slice(0, 60)}`));
      if (rec) {
        card.append(el("p", "", `Recommendation: ${rec.type} — ${(rec.description || "").slice(0, 120)}`));
        card.append(el("small", "", `confidence impact: ${rec.confidenceImpact || "unknown"}`));
      }
      if (result.combinedAlternatives?.length) {
        card.append(el("small", "", `alternatives: ${result.combinedAlternatives.length}`));
      }
      if (result.combinedAssumptions?.length) {
        card.append(el("small", "", `assumptions found: ${result.combinedAssumptions.length}`));
      }
      if (result.hadSemanticReasoning) {
        card.append(el("small", "", "LLM reasoning used"));
      }
      list.append(card);
    }
    section.append(list);
    host.append(section);
  }

  function renderStressTests(host) {
    const tests = state.data.stressTests || [];
    if (!tests.length) return;
    const section = el("section", "observatory-panel observatory-stress");
    section.append(el("h2", "", `Stress tests (${tests.length})`));
    const list = el("div", "observatory-stress-list");
    const sorted = [...tests].sort((a, b) => {
      const ta = a.result?.stressTestedAt || a.createdAt;
      const tb = b.result?.stressTestedAt || b.createdAt;
      return tb > ta ? 1 : -1;
    });
    for (const test of sorted.slice(0, 10)) {
      const r = test.result || {};
      const card = el("article", "observatory-card stress-entry");
      const passed = r.challenge?.passed;
      card.append(el("strong", "", passed ? "PASSED" : "ATTENTION"));
      card.append(el("p", "", (r.statement || "").slice(0, 120)));
      const meta = el("div", "stress-meta");
      meta.append(el("small", "", `original confidence: ${r.originalConfidence ?? "N/A"}`));
      meta.append(el("small", "", `hypotheses: ${r.challenge?.hypothesisCount || 0}`));
      meta.append(el("small", "", `assumptions: ${r.challenge?.assumptionCount || 0}`));
      if (r.circularDependencies?.length) {
        meta.append(el("small", "", `circular deps: ${r.circularDependencies.length}`));
      }
      card.append(meta);
      list.append(card);
    }
    section.append(list);
    host.append(section);
  }

  function renderProgressiveStatus(host) {
    const investigation = state.data.investigation;
    if (!investigation?.progressivePhase) return;
    const section = el("section", "observatory-panel observatory-progressive");
    section.append(el("h2", "", "Progressive investigation status"));
    const phase = investigation.progressivePhase;
    const phaseLabels = { queued: "Queued", running: "Running", synthesizing: "Synthesizing", generating_questions: "Generating questions", investigating: "Investigating", refining: "Refining", completed: "Completed" };
    const grid = el("div", "observatory-progressive-grid");
    const phases = ["queued", "running", "synthesizing", "generating_questions", "investigating", "refining", "completed"];
    phases.forEach((p) => {
      const item = el("div", `progressive-phase${p === phase ? " active" : ""}${phase === "completed" && p === "completed" ? " complete" : ""}`);
      item.textContent = phaseLabels[p] || p;
      grid.append(item);
    });
    section.append(grid);
    section.append(field("Current phase", phaseLabels[phase] || phase));
    section.append(field("Depth", String(investigation.investigationDepth || 0)));
    section.append(field("Report revision", String(investigation.reportRevision || 0)));
    host.append(section);
  }

  function renderGraph(host) {
    const section = el("section", "observatory-panel observatory-graph");
    section.append(el("h2", "", "Investigation graph"));
    const graphContainer = el("div", "investigation-graph-viz");
    const nodeCount = {
      evidence: (state.data.evidence || []).length,
      questions: (state.data.questions || []).length,
      assignments: (state.data.assignments || []).length,
      findings: (state.data.findings || []).length
    };
    const grid = el("div", "graph-nodes");
    const renderNode = (label, count, type) => {
      if (!count) return;
      const node = el("div", `graph-node graph-${type}`);
      node.append(el("strong", "", label), el("span", "", `${count} item${count > 1 ? "s" : ""}`));
      grid.append(node);
    };
    renderNode("Evidence", nodeCount.evidence, "evidence");
    renderNode("Questions", nodeCount.questions, "question");
    renderNode("Specialists", nodeCount.assignments, "specialist");
    renderNode("Findings", nodeCount.findings, "finding");
    const hasReport = !!(state.data.synthesis);
    renderNode("Report", hasReport ? 1 : 0, "report");
    if (!nodeCount.evidence && !nodeCount.questions && !nodeCount.assignments && !nodeCount.findings && !hasReport) {
      grid.append(el("p", "observatory-muted", "Graph data not available for this investigation."));
    }
    section.append(grid);
    host.append(section);
  }

  function renderSession(host) {
    const session = state.data.session;
    if (!session) return;
    const section = el("section", "observatory-panel observatory-session");
    section.append(el("h2", "", "Investigation session"));
    const grid = el("div", "observatory-metrics-grid");
    const m = [
      ["Total findings", session.totalFindings],
      ["Total claims", session.totalClaims],
      ["Total challenges", session.totalChallenges],
      ["Reasoning sessions", session.totalReasoningSessions],
      ["Total cost", `$${(session.totalCostUsd || 0).toFixed(4)}`],
      ["Total specialist calls", session.totalSpecialistCalls],
      ["Total tokens", session.totalTokens]
    ];
    for (const [label, value] of m) grid.append(field(label, String(value ?? "-")));
    if (session.challengeAnalytics) {
      grid.append(field("recommendations accepted", String(session.challengeAnalytics.recommendationsAccepted ?? 0)));
      grid.append(field("recommendations rejected", String(session.challengeAnalytics.recommendationsRejected ?? 0)));
    }
    section.append(grid); host.append(section);
  }

  function renderTrustMetrics(host) {
    const trust = state.data.trustMetrics;
    if (!trust) return;
    const section = el("section", "observatory-panel observatory-trust");
    section.append(el("h2", "", "Trust metrics"));
    const grid = el("div", "observatory-metrics-grid");
    grid.append(field("Overall", trust.overallScore != null ? `${(trust.overallScore * 100).toFixed(1)}% — ${trust.overallLabel || "Unknown"}` : "N/A"));
    const comp = trust.components || {};
    const compLabels = { evidenceCoverage: "Evidence coverage", claimCoverage: "Claim coverage", provenanceCompleteness: "Provenance completeness", contradictionResolution: "Contradiction resolution", reasoningValidationRate: "Reasoning validation rate", knowledgeReuse: "Knowledge reuse", auditCompleteness: "Audit completeness" };
    for (const [key, label] of Object.entries(compLabels)) {
      const val = comp[key];
      grid.append(field(label, val != null ? `${(val * 100).toFixed(1)}%` : "N/A"));
    }
    section.append(grid); host.append(section);
  }

  function renderSpecialistPerformance(host) {
    const entries = state.data.specialistPerformance || [];
    if (!entries.length) return;
    const section = el("section", "observatory-panel observatory-spec-perf");
    section.append(el("h2", "", `Specialist performance (${entries.length})`));
    const list = el("div", "observatory-spec-perf-list");
    for (const e of entries) {
      const card = el("article", "observatory-card spec-perf-entry");
      card.append(el("strong", "", e.agent || e.id));
      const meta = el("div", "spec-perf-meta");
      meta.append(el("small", "", `assignments: ${e.assignmentsComplete}/${e.assignmentsTotal}`));
      meta.append(el("small", "", `findings: ${e.findingsProduced}`));
      meta.append(el("small", "", `success rate: ${e.assignmentsTotal > 0 ? ((e.assignmentsComplete / e.assignmentsTotal) * 100).toFixed(0) : 0}%`));
      if (e.avgTokensPerAssignment != null) meta.append(el("small", "", `avg tokens: ${Math.round(e.avgTokensPerAssignment)}`));
      if (e.avgCostPerAssignment != null) meta.append(el("small", "", `avg cost: $${e.avgCostPerAssignment.toFixed(4)}`));
      card.append(meta); list.append(card);
    }
    section.append(list); host.append(section);
  }

  function renderLearningRecommendations(host) {
    const recs = state.data.learningRecommendations || [];
    if (!recs.length) return;
    const section = el("section", "observatory-panel observatory-learning");
    section.append(el("h2", "", `Learning recommendations (${recs.length})`));
    const list = el("div", "observatory-learning-list");
    for (const r of recs.slice(0, 10)) {
      const card = el("article", "observatory-card learning-entry");
      card.append(el("strong", "", `${r.type} — ${r.status || "active"}`));
      card.append(el("p", "", (r.description || "").slice(0, 200)));
      const meta = el("div", "learning-meta");
      if (r.effect) meta.append(el("small", "", `effect: ${r.effect}`));
      if (r.source) meta.append(el("small", "", `source: ${r.source}`));
      if (r.confidence != null) meta.append(el("small", "", `confidence: ${(r.confidence * 100).toFixed(0)}%`));
      card.append(meta); list.append(card);
    }
    section.append(list); host.append(section);
  }

  function renderStrategy(host) {
    // strategy is available via getInvestigationStrategy endpoint or from learningRec context
    // show placeholder for now — full strategy rendering can be added when data exists
  }

  function render() {
    if (!root) return; root.replaceChildren();
    if (!state.user) { root.append(el("p", "observatory-muted", state.message)); return; }
    const chooser = el("div", "observatory-chooser"); const select = el("select"); select.append(new Option("Select an investigation", "")); state.investigations.forEach((item) => select.append(new Option(item.title || item.question || item.id, item.id))); select.value = state.selectedId || ""; select.addEventListener("change", () => select.value && loadInvestigation(select.value)); chooser.append(select); root.append(chooser);
    if (!state.selectedId) { root.append(el("p", "observatory-muted", "Select an investigation to reconstruct its audit trail.")); return; }
    if (!state.data) { root.append(el("p", "observatory-muted", "Loading investigation records…")); return; }
    renderProgressiveStatus(root);
    renderGraph(root);
    renderKnowledgeGraph(root);
    renderChallengeQueue(root);
    renderClaims(root);
    renderHypotheses(root);
    renderAssumptions(root);
    renderReasoning(root);
    renderStressTests(root);
    renderDomainConfidence(root);
    renderPriorityQueue(root);
    renderInformationGaps(root);
    renderEvidenceWeights(root);
    renderSession(root);
    renderTrustMetrics(root);
    renderSpecialistPerformance(root);
    renderLearningRecommendations(root);
    renderStrategy(root);
    renderMetrics(root); renderFilters(root); renderTimeline(root); renderInspector(root); renderSpecialists(root); renderLlm(root); renderLineage(root);
  }

  async function setSession(user) {
    state.user = user || null; state.investigations = []; state.selectedId = null; state.data = null;
    if (!user) return render();
    try { const snapshot = await getDocs(query(collection(db, "investigations"), where("userId", "==", user.uid))); state.investigations = snapshot.docs.map((item) => ({ id: item.id, ...item.data() })).sort((a, b) => toMillis(b.createdAt) - toMillis(a.createdAt)); const requested = new URLSearchParams(location.search).get("investigation"); if (requested && state.investigations.some((item) => item.id === requested)) return loadInvestigation(requested); } catch (error) { state.message = error.message; }
    render();
  }
  render(); return { setSession, loadInvestigation };
}
